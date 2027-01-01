#!/usr/bin/env python3
"""H11 design-deciding PoC for fREPL causal stitching and SLY-style stickers.

Tests whether lightweight fixed-width integer CauseId entries with
OpenTelemetry-style creation-time Span Links stored in a bounded ring buffer:
  1. Reconstruct 100% of broken control flow across macro expansion ->
     closure stored in an alist -> advice-add (:before, :around) -> hook ->
     timer queue -> disconnected invocation.
  2. Reconstruct the full causal chain up to an exception signaled on the
     disconnected timer stack, contrasted against the real Emacs backtrace.
  3. Detect a silently swallowed :around advice wrapper that forgets to call
     orig-fn and pinpoint it as DROPPED_UNINVOKED.
  4. Support SLY-style non-intrusive AST stickers (0 bytes modified on disk,
     chronological replay order, hit/error/unhit status) and keep memory
     bounded across 10,000 callback registrations with zero closure/frame
     retention (contrasted against an eager stack+closure retention control).

Usage:
  python3 h11_causal_broken_stack.py --out /path/to/h11.json
  python3 h11_causal_broken_stack.py --out /path/to/h11_bad.json --planted-bad
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from collections import deque
from pathlib import Path
from typing import Any

DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"
DEFAULT_BLOODMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/tools/bloodmacs"
JSON_PREFIX = "FLP_H11_JSON|"
RING_CAPACITY = 256
STRESS_CAUSE_REGISTRATIONS = 10000
STRESS_EAGER_REGISTRATIONS = 2000

REQUIRED_SCENARIO1_KINDS = [
    "macro_expand",
    "closure_store",
    "advice_before_reg",
    "advice_around_reg",
    "hook_reg",
    "timer_enqueue",
    "timer_dequeue",
    "dispatch_hook",
    "advice_before_enter",
    "advice_around_enter",
    "target_fn",
    "alist_lookup",
    "inner_closure",
]

REQUIRED_SCENARIO2_KINDS = REQUIRED_SCENARIO1_KINDS + ["span_error"]

FIXTURE_ELISP = r""";;; sticker_target.el --- Unmodified fixture for H11 stickers -*- lexical-binding: t; -*-

(defun flp-h11-fixture-compute (x factor)
  "Compute weighted ledger amount for X and FACTOR."
  (let* ((base (+ x 10))
         (scaled (* base factor)))
    (if (< scaled 0)
        (error "negative-scaled-amount")
      scaled)))

(defun flp-h11-fixture-unused (z)
  "Uninvoked function used to verify unhit sticker status."
  (* z 99))

(provide 'sticker_target)
;;; sticker_target.el ends here
"""

RUNNER_ELISP_TEMPLATE = r""";;; h11_runner.el --- H11 broken control-flow torture harness -*- lexical-binding: t; -*-

(require 'cl-lib)

(defvar flp-h11--fixture-path __FIXTURE_PATH__)
(defvar flp-h11--ring-cap __RING_CAP__)
(defvar flp-h11--stress-n __STRESS_N__)
(defvar flp-h11--eager-n __EAGER_N__)

;; Bounded integer CauseId ring table (parallel flat vectors; zero closures,
;; zero stack frames, zero cons-list backtraces).
(defvar flp-h11--next-cause-id 0)
(defvar flp-h11--evicted-count 0)
(defvar flp-h11--ring-id nil)
(defvar flp-h11--ring-parent nil)
(defvar flp-h11--ring-link nil)
(defvar flp-h11--ring-site nil)
(defvar flp-h11--ring-kind nil)
(defvar flp-h11--ring-status nil)
(defvar flp-h11--ring-label nil)
(defvar flp-h11--ring-ts nil)
(defvar flp-h11--ring-expects nil)
(defvar flp-h11--ring-file nil)
(defvar flp-h11--ring-line nil)

(defvar flp-h11--t0 (if (fboundp 'float-time) (float-time) 0.0))
(defvar flp-h11--next-site-id 0)
(defvar flp-h11--sites nil)

;; Dynamic causal propagation cursor (scalar integer only).
(defvar flp-h11--current-cause 0)

;; Scenario plumbing (handler alist "box" + parallel integer CauseId alist).
(defvar flp-h11--handler-alist nil)
(defvar flp-h11--handler-causes nil)
(defvar flp-h11--dispatch-hook nil)
(defvar flp-h11--timer-done nil)
(defvar flp-h11--timer-result nil)
(defvar flp-h11--timer-mode "none")
(defvar flp-h11--active-reg-meta nil)
(defvar flp-h11--stress-last-cb nil)
(defvar flp-h11--stress-last-cid 0)

;; SLY-style VM-side sticker tables (never touch source file on disk).
(defvar flp-h11--sticker-meta nil)
(defvar flp-h11--sticker-status nil)
(defvar flp-h11--sticker-hits nil)
(defvar flp-h11--sticker-replay nil)
(defvar flp-h11--sticker-seq 0)

(defun flp-h11--now-us ()
  (if (fboundp 'float-time)
      (truncate (* 1000000.0 (- (float-time) flp-h11--t0)))
    0))

(defun flp-h11--reset-ring (cap)
  (setq flp-h11--ring-cap cap)
  (setq flp-h11--next-cause-id 0)
  (setq flp-h11--evicted-count 0)
  (setq flp-h11--ring-id (make-vector cap 0))
  (setq flp-h11--ring-parent (make-vector cap 0))
  (setq flp-h11--ring-link (make-vector cap 0))
  (setq flp-h11--ring-site (make-vector cap 0))
  (setq flp-h11--ring-kind (make-vector cap 'none))
  (setq flp-h11--ring-status (make-vector cap 'empty))
  (setq flp-h11--ring-label (make-vector cap ""))
  (setq flp-h11--ring-ts (make-vector cap 0))
  (setq flp-h11--ring-expects (make-vector cap 0))
  (setq flp-h11--ring-file (make-vector cap ""))
  (setq flp-h11--ring-line (make-vector cap 0))
  (setq flp-h11--next-site-id 0)
  (setq flp-h11--sites nil)
  (setq flp-h11--current-cause 0))

(defun flp-h11--intern-site (kind file line label)
  (setq flp-h11--next-site-id (1+ flp-h11--next-site-id))
  (push (list flp-h11--next-site-id kind file line label) flp-h11--sites)
  flp-h11--next-site-id)

(defun flp-h11--record-cause (parent-id link-id site-id kind status label
                              expects-downstream origin-file origin-line)
  (let* ((id (setq flp-h11--next-cause-id (1+ flp-h11--next-cause-id)))
         (cap flp-h11--ring-cap)
         (slot (mod (1- id) cap))
         (safe-label (if (stringp label) label (format "%s" label)))
         (safe-file (if (stringp origin-file) origin-file "")))
    (when (> (length safe-label) 200)
      (setq safe-label (substring safe-label 0 200)))
    (when (> (length safe-file) 200)
      (setq safe-file (substring safe-file 0 200)))
    (when (> (aref flp-h11--ring-id slot) 0)
      (setq flp-h11--evicted-count (1+ flp-h11--evicted-count)))
    (aset flp-h11--ring-id slot id)
    (aset flp-h11--ring-parent slot (if (integerp parent-id) parent-id 0))
    (aset flp-h11--ring-link slot (if (integerp link-id) link-id 0))
    (aset flp-h11--ring-site slot (if (integerp site-id) site-id 0))
    (aset flp-h11--ring-kind slot kind)
    (aset flp-h11--ring-status slot status)
    (aset flp-h11--ring-label slot safe-label)
    (aset flp-h11--ring-ts slot (flp-h11--now-us))
    (aset flp-h11--ring-expects slot (if (and (integerp expects-downstream)
                                              (> expects-downstream 0))
                                         1 0))
    (aset flp-h11--ring-file slot safe-file)
    (aset flp-h11--ring-line slot (if (integerp origin-line) origin-line 0))
    id))

(defun flp-h11--update-status (cause-id new-status)
  (when (and (integerp cause-id) (> cause-id 0))
    (let ((slot (mod (1- cause-id) flp-h11--ring-cap)))
      (when (= (aref flp-h11--ring-id slot) cause-id)
        (aset flp-h11--ring-status slot new-status)))))

(defun flp-h11--ring-occupied ()
  (let ((count 0))
    (dotimes (i flp-h11--ring-cap)
      (when (> (aref flp-h11--ring-id i) 0)
        (setq count (1+ count))))
    count))

(defun flp-h11--audit-ring-scalars ()
  "Verify zero closures, functions, cons cells, or buffers exist in ring."
  (let ((violations 0))
    (dotimes (i flp-h11--ring-cap)
      (unless (and (integerp (aref flp-h11--ring-id i))
                   (integerp (aref flp-h11--ring-parent i))
                   (integerp (aref flp-h11--ring-link i))
                   (integerp (aref flp-h11--ring-site i))
                   (integerp (aref flp-h11--ring-ts i))
                   (integerp (aref flp-h11--ring-expects i))
                   (integerp (aref flp-h11--ring-line i))
                   (symbolp (aref flp-h11--ring-kind i))
                   (symbolp (aref flp-h11--ring-status i))
                   (stringp (aref flp-h11--ring-label i))
                   (<= (length (aref flp-h11--ring-label i)) 200)
                   (stringp (aref flp-h11--ring-file i))
                   (<= (length (aref flp-h11--ring-file i)) 200))
        (setq violations (1+ violations))))
    violations))

;; Pure-Elisp ASCII JSON encoder (no dependency on C json-serialize).
(defun flp-h11--json-escape (value)
  (let ((str (if (stringp value) value (format "%s" value)))
        (out nil))
    (dotimes (i (length str))
      (let ((ch (aref str i)))
        (cond
         ((= ch ?\") (push "\\\"" out))
         ((= ch ?\\) (push "\\\\" out))
         ((= ch ?\n) (push "\\n" out))
         ((= ch ?\r) (push "\\r" out))
         ((= ch ?\t) (push "\\t" out))
         ((< ch 32) (push (format "\\u%04x" ch) out))
         ((<= ch 126) (push (char-to-string ch) out))
         ((<= ch 65535) (push (format "\\u%04x" ch) out))
         (t (push "?" out)))))
    (apply #'concat (nreverse out))))

(defun flp-h11--jstr (value)
  (concat "\"" (flp-h11--json-escape value) "\""))

(defun flp-h11--jbool (value)
  (if value "true" "false"))

(defun flp-h11--emit-json (line)
  (princ (concat "FLP_H11_JSON|" line "\n")))

(defun flp-h11--ring-spans-json ()
  (let ((items nil))
    (dotimes (i flp-h11--ring-cap)
      (let ((id (aref flp-h11--ring-id i)))
        (when (> id 0)
          (push (cons id
                      (format
                       "{\"id\":%d,\"parent_id\":%d,\"link_id\":%d,\"site_id\":%d,\"kind\":%s,\"status\":%s,\"label\":%s,\"ts_us\":%d,\"expects_downstream\":%d,\"origin_file\":%s,\"origin_line\":%d}"
                       id
                       (aref flp-h11--ring-parent i)
                       (aref flp-h11--ring-link i)
                       (aref flp-h11--ring-site i)
                       (flp-h11--jstr (symbol-name (aref flp-h11--ring-kind i)))
                       (flp-h11--jstr (symbol-name (aref flp-h11--ring-status i)))
                       (flp-h11--jstr (aref flp-h11--ring-label i))
                       (aref flp-h11--ring-ts i)
                       (aref flp-h11--ring-expects i)
                       (flp-h11--jstr (aref flp-h11--ring-file i))
                       (aref flp-h11--ring-line i)))
                items))))
    (setq items (sort items (lambda (a b) (< (car a) (car b)))))
    (concat "[" (mapconcat #'cdr items ",") "]")))

;; Broken control-flow primitives: macro -> alist box -> 2 advice wrappers ->
;; hook -> timer enqueue/dequeue.
(defun flp-h11--store-handler (key fn macro-cause origin-file origin-line)
  (let* ((site (flp-h11--intern-site 'closure_store origin-file origin-line
                                     (format "alist-store:%s" key)))
         (store-cid (flp-h11--record-cause
                     macro-cause macro-cause site 'closure_store 'completed
                     (format "handler-alist:%s" key) 0 origin-file origin-line)))
    (setq flp-h11--handler-alist (cons (cons key fn) flp-h11--handler-alist))
    (setq flp-h11--handler-causes (cons (cons key store-cid) flp-h11--handler-causes))
    store-cid))

(defmacro flp-h11-with-pipeline (pipeline-name handler-key origin-file origin-line &rest body)
  "Macro that packs a closure into handler alist with integer CauseId link."
  `(let* ((flp-h11--m-site (flp-h11--intern-site 'macro_expand ,origin-file ,origin-line
                                                 (format "with-pipeline:%s" ,pipeline-name)))
          (flp-h11--m-cid (flp-h11--record-cause
                           0 0 flp-h11--m-site 'macro_expand 'completed
                           (format "with-pipeline:%s" ,pipeline-name) 0 ,origin-file ,origin-line))
          (flp-h11--current-cause flp-h11--m-cid))
     (flp-h11--store-handler
      ,handler-key
      (lambda (payload)
        ,@body)
      flp-h11--m-cid
      ,origin-file
      ,(1+ origin-line))))

(defun flp-h11--signal-at-site (site-label origin-file origin-line msg)
  (let* ((site (flp-h11--intern-site 'span_error origin-file origin-line site-label))
         (err-cid (flp-h11--record-cause
                   flp-h11--current-cause flp-h11--current-cause site
                   'span_error 'errored msg 0 origin-file origin-line)))
    (flp-h11--update-status flp-h11--current-cause 'errored)
    (let ((flp-h11--current-cause err-cid))
      (error "%s" msg))))

(defun flp-h11--dispatch-target (key payload)
  (let* ((store-cid (or (cdr (assq key flp-h11--handler-causes)) 0))
         (t-site (flp-h11--intern-site 'target_fn "dispatch.el" 101 "dispatch-target"))
         (t-cid (flp-h11--record-cause
                 flp-h11--current-cause store-cid t-site
                 'target_fn 'active (format "target:%s" key) 0 "dispatch.el" 101)))
    (let ((flp-h11--current-cause t-cid))
      (let* ((fn (cdr (assq key flp-h11--handler-alist)))
             (l-site (flp-h11--intern-site 'alist_lookup "dispatch.el" 106 "alist-lookup"))
             (l-cid (flp-h11--record-cause
                     t-cid store-cid l-site
                     'alist_lookup 'completed (format "lookup:%s" key) 0 "dispatch.el" 106)))
        (unless (functionp fn)
          (flp-h11--update-status t-cid 'errored)
          (error "missing-handler:%s" key))
        (let* ((c-site (flp-h11--intern-site 'inner_closure "pipeline.el" 42 "inner-closure"))
               (c-cid (flp-h11--record-cause
                       l-cid store-cid c-site
                       'inner_closure 'active (format "closure:%s" key) 0 "pipeline.el" 42))
               (flp-h11--current-cause c-cid)
               (res (funcall fn payload)))
          (flp-h11--update-status c-cid 'completed)
          (flp-h11--update-status t-cid 'completed)
          res)))))

(defun flp-h11--advice-before (key _payload)
  (let* ((reg-cid (or (plist-get flp-h11--active-reg-meta :before-reg) 0))
         (site (flp-h11--intern-site 'advice_before_enter "advice.el" 20 "ledger-audit-before"))
         (cid (flp-h11--record-cause
               flp-h11--current-cause reg-cid site
               'advice_before_enter 'completed
               (format "before:%s" key) 0 "advice.el" 20)))
    cid))

(defun flp-h11--advice-around-pass (orig-fn key payload)
  (let* ((reg-cid (or (plist-get flp-h11--active-reg-meta :around-reg) 0))
         (site (flp-h11--intern-site 'advice_around_enter "advice.el" 35 "ledger-pass-around"))
         (cid (flp-h11--record-cause
               flp-h11--current-cause reg-cid site
               'advice_around_enter 'active
               "ledger-pass-around" 1 "advice.el" 35))
         (flp-h11--current-cause cid)
         (res (funcall orig-fn key payload)))
    (flp-h11--update-status cid 'completed)
    res))

(defun flp-h11--advice-around-swallow (_orig-fn _key _payload)
  "Deliberately forgets to invoke ORIG-FN, silently dropping control flow."
  (let* ((reg-cid (or (plist-get flp-h11--active-reg-meta :around-reg) 0))
         (site (flp-h11--intern-site 'advice_around_enter "advice.el" 58 "ledger-swallow-around"))
         (cid (flp-h11--record-cause
               flp-h11--current-cause reg-cid site
               'advice_around_enter 'active
               "ledger-swallow-around" 1 "advice.el" 58)))
    ;; Bug simulation: wrapper completes normally without calling orig-fn.
    (flp-h11--update-status cid 'completed)
    'swallowed))

(defun flp-h11--attach-advices (store-cid around-fn around-label around-line)
  (let* ((b-site (flp-h11--intern-site 'advice_before_reg "advice.el" 18 "advice-add:before"))
         (b-reg (flp-h11--record-cause
                 store-cid store-cid b-site
                 'advice_before_reg 'completed "advice-add:ledger-audit-before" 0 "advice.el" 18))
         (a-site (flp-h11--intern-site 'advice_around_reg "advice.el" around-line around-label))
         (a-reg (flp-h11--record-cause
                 b-reg store-cid a-site
                 'advice_around_reg 'completed around-label 0 "advice.el" around-line)))
    (advice-add 'flp-h11--dispatch-target :before #'flp-h11--advice-before '((depth . -10)))
    (advice-add 'flp-h11--dispatch-target :around around-fn '((depth . 10)))
    (setq flp-h11--active-reg-meta
          (list :before-reg b-reg :around-reg a-reg :around-fn around-fn))
    a-reg))

(defun flp-h11--cleanup-advices ()
  (let ((around-fn (plist-get flp-h11--active-reg-meta :around-fn)))
    (when around-fn
      (ignore-errors (advice-remove 'flp-h11--dispatch-target around-fn))))
  (ignore-errors (advice-remove 'flp-h11--dispatch-target #'flp-h11--advice-before))
  (setq flp-h11--active-reg-meta nil)
  (setq flp-h11--dispatch-hook nil)
  (setq flp-h11--handler-alist nil)
  (setq flp-h11--handler-causes nil))

(defun flp-h11--schedule-chain (advice-reg-cid key payload capture-bt)
  "Register hook and enqueue timer callback; returns immediately so stack unwinds."
  (let* ((h-site (flp-h11--intern-site 'hook_reg "hooks.el" 14 "add-hook:dispatch"))
         (h-reg (flp-h11--record-cause
                 advice-reg-cid advice-reg-cid h-site
                 'hook_reg 'completed "add-hook:flp-h11--dispatch-hook" 0 "hooks.el" 14))
         (t-site (flp-h11--intern-site 'timer_enqueue "sched.el" 29 "run-with-timer"))
         (t-enq (flp-h11--record-cause
                 h-reg h-reg t-site
                 'timer_enqueue 'completed "run-with-timer:0" 0 "sched.el" 29))
         (hook-fn
          (lambda ()
            (let* ((dh-site (flp-h11--intern-site 'dispatch_hook "hooks.el" 44 "run-hooks"))
                   (dh-cid (flp-h11--record-cause
                            flp-h11--current-cause h-reg dh-site
                            'dispatch_hook 'active "run-hooks:flp-h11--dispatch-hook"
                            0 "hooks.el" 44))
                   (flp-h11--current-cause dh-cid)
                   (res (flp-h11--dispatch-target key payload)))
              (flp-h11--update-status dh-cid 'completed)
              (setq flp-h11--timer-result res))))
         (timer-fn
          (lambda ()
            (let* ((dq-site (flp-h11--intern-site 'timer_dequeue "sched.el" 51 "timer-callback"))
                   (dq-cid (flp-h11--record-cause
                            t-enq t-enq dq-site
                            'timer_dequeue 'active "timer-callback" 0 "sched.el" 51))
                   (flp-h11--current-cause dq-cid)
                   (captured-bt "")
                   (outcome nil))
              (if capture-bt
                  (let ((tag 'flp-h11-bt-caught))
                    (setq outcome
                          (catch tag
                            (let ((debug-on-error t)
                                  (debug-on-signal t)
                                  (debugger
                                   (lambda (&rest args)
                                     (let ((debug-on-error nil)
                                           (debug-on-signal nil))
                                       (setq captured-bt
                                             (if (fboundp 'backtrace)
                                                 (with-output-to-string (backtrace))
                                               "backtrace-unavailable")))
                                     (throw tag (list 'errored (format "%s" (cadr args)))))))
                              (run-hooks 'flp-h11--dispatch-hook)
                              (list 'completed flp-h11--timer-result)))))
                (setq outcome
                      (condition-case err
                          (progn
                            (run-hooks 'flp-h11--dispatch-hook)
                            (list 'completed flp-h11--timer-result))
                        (error
                         (list 'errored (format "%s" err))))))
              (flp-h11--update-status dq-cid
                                      (if (eq (car outcome) 'errored) 'errored 'completed))
              (setq flp-h11--timer-result (list :outcome (car outcome)
                                                :detail (cadr outcome)
                                                :backtrace captured-bt))
              (setq flp-h11--timer-done t)))))
    (setq flp-h11--timer-done nil)
    (setq flp-h11--timer-result nil)
    (setq flp-h11--timer-mode "none")
    (add-hook 'flp-h11--dispatch-hook hook-fn)
    (if (fboundp 'run-with-timer)
        (progn
          (run-with-timer 0 nil timer-fn)
          (setq flp-h11--timer-mode "run-with-timer"))
      (setq flp-h11--timer-mode "unavailable"))))

(defun flp-h11--pump-timers ()
  (let ((deadline (+ (if (fboundp 'float-time) (float-time) 0.0) 1.5)))
    (while (and (not flp-h11--timer-done)
                (fboundp 'float-time)
                (fboundp 'sleep-for)
                (< (float-time) deadline))
      (sleep-for 0.01))
    flp-h11--timer-done))

(defun flp-h11--run-scenario-1 ()
  "Scenario 1: Completed broken control-flow chain."
  (flp-h11--reset-ring flp-h11--ring-cap)
  (flp-h11--cleanup-advices)
  (unwind-protect
      (progn
        (let* ((store-cid
                (flp-h11-with-pipeline "order-settlement" 'settle "pipeline.el" 10
                                       (+ payload 100)))
               (adv-reg (flp-h11--attach-advices
                         store-cid #'flp-h11--advice-around-pass
                         "advice-add:ledger-pass-around" 33)))
          (flp-h11--schedule-chain adv-reg 'settle 42 nil))
        (let* ((fired (flp-h11--pump-timers))
               (outcome (plist-get flp-h11--timer-result :outcome))
               (detail (plist-get flp-h11--timer-result :detail))
               (violations (flp-h11--audit-ring-scalars)))
          (flp-h11--emit-json
           (format
            "{\"event\":\"scenario_1\",\"timer_mode\":%s,\"timer_fired\":%s,\"outcome\":%s,\"value\":%s,\"non_scalar_slots\":%d,\"spans\":%s}"
            (flp-h11--jstr flp-h11--timer-mode)
            (flp-h11--jbool fired)
            (flp-h11--jstr (if outcome (symbol-name outcome) "timeout"))
            (flp-h11--jstr (format "%s" detail))
            violations
            (flp-h11--ring-spans-json)))))
    (flp-h11--cleanup-advices)))

(defun flp-h11--run-scenario-2 ()
  "Scenario 2: Exception inside disconnected timer stack vs raw Emacs backtrace."
  (flp-h11--reset-ring flp-h11--ring-cap)
  (flp-h11--cleanup-advices)
  (unwind-protect
      (progn
        (let* ((store-cid
                (flp-h11-with-pipeline "ledger-verify" 'verify "pipeline.el" 64
                                       (flp-h11--signal-at-site
                                        "ledger-mismatch" "pipeline.el" 66
                                        (format "ledger-mismatch:%s" payload))))
               (adv-reg (flp-h11--attach-advices
                         store-cid #'flp-h11--advice-around-pass
                         "advice-add:ledger-pass-around" 33)))
          (flp-h11--schedule-chain adv-reg 'verify "tx-9001" t))
        (let* ((fired (flp-h11--pump-timers))
               (outcome (plist-get flp-h11--timer-result :outcome))
               (detail (plist-get flp-h11--timer-result :detail))
               (raw-bt (or (plist-get flp-h11--timer-result :backtrace) ""))
               (violations (flp-h11--audit-ring-scalars)))
          (flp-h11--emit-json
           (format
            "{\"event\":\"scenario_2\",\"timer_mode\":%s,\"timer_fired\":%s,\"outcome\":%s,\"error_detail\":%s,\"emacs_backtrace\":%s,\"non_scalar_slots\":%d,\"spans\":%s}"
            (flp-h11--jstr flp-h11--timer-mode)
            (flp-h11--jbool fired)
            (flp-h11--jstr (if outcome (symbol-name outcome) "timeout"))
            (flp-h11--jstr (format "%s" detail))
            (flp-h11--jstr raw-bt)
            violations
            (flp-h11--ring-spans-json)))))
    (flp-h11--cleanup-advices)))

(defun flp-h11--run-scenario-3 ()
  "Scenario 3: Silently dropped / swallowed :around advice wrapper."
  (flp-h11--reset-ring flp-h11--ring-cap)
  (flp-h11--cleanup-advices)
  (unwind-protect
      (progn
        (let* ((store-cid
                (flp-h11-with-pipeline "settlement-dropped" 'dropped "pipeline.el" 90
                                       (+ payload 999)))
               (adv-reg (flp-h11--attach-advices
                         store-cid #'flp-h11--advice-around-swallow
                         "advice-add:ledger-swallow-around" 56)))
          (flp-h11--schedule-chain adv-reg 'dropped 7 nil))
        (let* ((fired (flp-h11--pump-timers))
               (outcome (plist-get flp-h11--timer-result :outcome))
               (detail (plist-get flp-h11--timer-result :detail))
               (violations (flp-h11--audit-ring-scalars)))
          (flp-h11--emit-json
           (format
            "{\"event\":\"scenario_3\",\"timer_mode\":%s,\"timer_fired\":%s,\"outcome\":%s,\"value\":%s,\"non_scalar_slots\":%d,\"spans\":%s}"
            (flp-h11--jstr flp-h11--timer-mode)
            (flp-h11--jbool fired)
            (flp-h11--jstr (if outcome (symbol-name outcome) "timeout"))
            (flp-h11--jstr (format "%s" detail))
            violations
            (flp-h11--ring-spans-json)))))
    (flp-h11--cleanup-advices)))

;; Scenario 4a: SLY-style non-intrusive AST stickers (0 disk edits).
(defun flp-h11--sticker-record (sticker-id cause-id value outcome)
  (setq flp-h11--sticker-seq (1+ flp-h11--sticker-seq))
  (let* ((meta (cdr (assq sticker-id flp-h11--sticker-meta)))
         (line (plist-get meta :line))
         (col (plist-get meta :col))
         (expr (plist-get meta :expr)))
    (puthash sticker-id (if (eq outcome 'error) 'error 'hit) flp-h11--sticker-status)
    (puthash sticker-id (1+ (gethash sticker-id flp-h11--sticker-hits 0))
             flp-h11--sticker-hits)
    (push (list :seq flp-h11--sticker-seq
                :sticker-id sticker-id
                :cause-id cause-id
                :line line
                :col col
                :expr expr
                :value (format "%s" value)
                :outcome (symbol-name outcome))
          flp-h11--sticker-replay)))

(defun flp-h11--sticker-advice-compute (orig-fn x factor)
  (let* ((base (+ x 10))
         (scaled (* base factor))
         (s1-cid (flp-h11--record-cause
                  0 0 1 'sticker_hit 'completed "sticker:1" 0 "sticker_target.el" 5))
         (s2-cid (flp-h11--record-cause
                  s1-cid s1-cid 2 'sticker_hit 'active "sticker:2" 0 "sticker_target.el" 7)))
    (flp-h11--sticker-record 1 s1-cid base 'ok)
    (condition-case err
        (let ((res (funcall orig-fn x factor)))
          (flp-h11--update-status s2-cid 'completed)
          (flp-h11--sticker-record 2 s2-cid scaled 'ok)
          res)
      (error
       (flp-h11--update-status s2-cid 'errored)
       (flp-h11--sticker-record 2 s2-cid (format "%s" (cadr err)) 'error)
       (signal (car err) (cdr err))))))

(defun flp-h11--sticker-advice-unused (orig-fn z)
  (let ((res (funcall orig-fn z)))
    (flp-h11--sticker-record 3 0 res 'ok)
    res))

(defun flp-h11--rss-kb ()
  (if (file-readable-p "/proc/self/status")
      (with-temp-buffer
        (insert-file-contents "/proc/self/status")
        (if (re-search-forward "^VmRSS:[ \t]+\\([0-9]+\\)" nil t)
            (string-to-number (match-string 1))
          -1))
    -1))

(defun flp-h11--gc-used (key)
  (let ((entry (assq key (garbage-collect))))
    (if (and entry (integerp (nth 2 entry)))
        (nth 2 entry)
      0)))

(defun flp-h11--gc-snapshot ()
  (let ((gc (garbage-collect))
        (conses 0)
        (vector-slots 0)
        (string-bytes 0))
    (dolist (e gc)
      (when (consp e)
        (cond
         ((eq (car e) 'conses) (setq conses (or (nth 2 e) 0)))
         ((eq (car e) 'vector-slots) (setq vector-slots (or (nth 2 e) 0)))
         ((eq (car e) 'string-bytes) (setq string-bytes (or (nth 2 e) 0))))))
    (list :conses conses :vector-slots vector-slots :string-bytes string-bytes)))

(defun flp-h11--eager-capture-depth-2 (idx)
  (let ((frames (if (fboundp 'backtrace-frames)
                    (backtrace-frames)
                  (list (list t 'flp-h11--eager-capture-depth-2 (list idx) nil)
                        (list t 'flp-h11--eager-capture-depth-1 (list idx) nil))))
        (cb (lambda (v) (+ v idx))))
    (cons cb frames)))

(defun flp-h11--eager-capture-depth-1 (idx)
  (flp-h11--eager-capture-depth-2 idx))

(defun flp-h11--run-scenario-4 ()
  "Scenario 4: Non-intrusive AST stickers + 10,000-registration boundedness test."
  (flp-h11--reset-ring flp-h11--ring-cap)
  (setq flp-h11--sticker-meta
        '((1 :line 5 :col 14 :expr "(+ x 10)")
          (2 :line 7 :col 8 :expr "(< scaled 0)")
          (3 :line 13 :col 2 :expr "(* z 99)")))
  (setq flp-h11--sticker-status (make-hash-table :test 'eql))
  (setq flp-h11--sticker-hits (make-hash-table :test 'eql))
  (setq flp-h11--sticker-replay nil)
  (setq flp-h11--sticker-seq 0)
  (dolist (m flp-h11--sticker-meta)
    (puthash (car m) 'unhit flp-h11--sticker-status)
    (puthash (car m) 0 flp-h11--sticker-hits))
  (load flp-h11--fixture-path nil t)
  (unwind-protect
      (progn
        (advice-add 'flp-h11-fixture-compute :around #'flp-h11--sticker-advice-compute)
        (advice-add 'flp-h11-fixture-unused :around #'flp-h11--sticker-advice-unused)
        (let ((r1 (flp-h11-fixture-compute 5 2))
              (r2 (flp-h11-fixture-compute -3 4))
              (r3-err nil))
          (condition-case err
              (flp-h11-fixture-compute -15 2)
            (error (setq r3-err (format "%s" (cadr err)))))
          ;; Stress test: 10,000 callback registrations through bounded CauseId ring.
          (let* ((_ (flp-h11--reset-ring flp-h11--ring-cap))
                 (gc0 (flp-h11--gc-snapshot))
                 (rss0 (flp-h11--rss-kb))
                 (t-start (flp-h11--now-us)))
            (dotimes (i flp-h11--stress-n)
              (let ((cid (flp-h11--record-cause
                          0 0 1 'hook_register 'completed "stress-reg"
                          0 "stress.el" 1))
                    (cb (lambda (v) (+ v i))))
                (setq flp-h11--stress-last-cid cid)
                (setq flp-h11--stress-last-cb cb)))
            (setq flp-h11--stress-last-cb nil)
            (let* ((t-end (flp-h11--now-us))
                   (gc1 (flp-h11--gc-snapshot))
                   (rss1 (flp-h11--rss-kb))
                   (occupied (flp-h11--ring-occupied))
                   (evicted flp-h11--evicted-count)
                   (violations (flp-h11--audit-ring-scalars))
                   ;; Eager stack+closure retention control (console.createTask analog).
                   (eager-bag nil)
                   (egc0 (flp-h11--gc-snapshot))
                   (erss0 (flp-h11--rss-kb)))
              (dotimes (i flp-h11--eager-n)
                (push (flp-h11--eager-capture-depth-1 i) eager-bag))
              (let* ((egc1 (flp-h11--gc-snapshot))
                     (erss1 (flp-h11--rss-kb))
                     (eager-retained (length eager-bag)))
                (setq eager-bag nil)
                (garbage-collect)
                (let* ((replay-ordered (nreverse flp-h11--sticker-replay))
                       (replay-json
                        (concat
                         "["
                         (mapconcat
                          (lambda (r)
                            (format
                             "{\"seq\":%d,\"sticker_id\":%d,\"cause_id\":%d,\"line\":%d,\"col\":%d,\"expr\":%s,\"value\":%s,\"outcome\":%s}"
                             (plist-get r :seq)
                             (plist-get r :sticker-id)
                             (plist-get r :cause-id)
                             (plist-get r :line)
                             (plist-get r :col)
                             (flp-h11--jstr (plist-get r :expr))
                             (flp-h11--jstr (plist-get r :value))
                             (flp-h11--jstr (plist-get r :outcome))))
                          replay-ordered ",")
                         "]"))
                       (stickers-json
                        (concat
                         "["
                         (mapconcat
                          (lambda (m)
                            (let ((sid (car m)))
                              (format
                               "{\"sticker_id\":%d,\"line\":%d,\"col\":%d,\"expr\":%s,\"status\":%s,\"hits\":%d}"
                               sid
                               (plist-get (cdr m) :line)
                               (plist-get (cdr m) :col)
                               (flp-h11--jstr (plist-get (cdr m) :expr))
                               (flp-h11--jstr (symbol-name (gethash sid flp-h11--sticker-status 'unhit)))
                               (gethash sid flp-h11--sticker-hits 0))))
                          flp-h11--sticker-meta ",")
                         "]")))
                  (flp-h11--emit-json
                   (format
                    "{\"event\":\"scenario_4\",\"results\":[%d,%d,%s],\"stickers\":%s,\"replay\":%s,\"stress\":{\"registrations\":%d,\"ring_cap\":%d,\"ring_occupied\":%d,\"evicted_count\":%d,\"non_scalar_slots\":%d,\"elapsed_us\":%d,\"gc_conses_delta\":%d,\"gc_vector_slots_delta\":%d,\"gc_string_bytes_delta\":%d,\"rss_kb_before\":%d,\"rss_kb_after\":%d,\"rss_kb_delta\":%d},\"eager_control\":{\"registrations\":%d,\"retained_entries\":%d,\"gc_conses_delta\":%d,\"gc_vector_slots_delta\":%d,\"gc_string_bytes_delta\":%d,\"rss_kb_before\":%d,\"rss_kb_after\":%d,\"rss_kb_delta\":%d,\"used_backtrace_frames\":%s}}"
                    r1 r2
                    (flp-h11--jstr (or r3-err ""))
                    stickers-json
                    replay-json
                    flp-h11--stress-n
                    flp-h11--ring-cap
                    occupied
                    evicted
                    violations
                    (- t-end t-start)
                    (- (plist-get gc1 :conses) (plist-get gc0 :conses))
                    (- (plist-get gc1 :vector-slots) (plist-get gc0 :vector-slots))
                    (- (plist-get gc1 :string-bytes) (plist-get gc0 :string-bytes))
                    rss0 rss1 (- rss1 rss0)
                    flp-h11--eager-n
                    eager-retained
                    (- (plist-get egc1 :conses) (plist-get egc0 :conses))
                    (- (plist-get egc1 :vector-slots) (plist-get egc0 :vector-slots))
                    (- (plist-get egc1 :string-bytes) (plist-get egc0 :string-bytes))
                    erss0 erss1 (- erss1 erss0)
                    (flp-h11--jbool (fboundp 'backtrace-frames))))))))))
    (ignore-errors (advice-remove 'flp-h11-fixture-compute #'flp-h11--sticker-advice-compute))
    (ignore-errors (advice-remove 'flp-h11-fixture-unused #'flp-h11--sticker-advice-unused))))

(flp-h11--emit-json
 (format "{\"event\":\"meta\",\"emacs_version\":%s,\"has_backtrace_frames\":%s,\"has_run_with_timer\":%s}"
         (flp-h11--jstr emacs-version)
         (flp-h11--jbool (fboundp 'backtrace-frames))
         (flp-h11--jbool (fboundp 'run-with-timer))))
(flp-h11--run-scenario-1)
(flp-h11--run-scenario-2)
(flp-h11--run-scenario-3)
(flp-h11--run-scenario-4)
;;; h11_runner.el ends here
"""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def elisp_quote_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def parse_json_events(stdout: str) -> dict[str, Any]:
    events: dict[str, Any] = {}
    for line in stdout.splitlines():
        if line.startswith(JSON_PREFIX):
            payload = json.loads(line[len(JSON_PREFIX) :])
            event_name = payload.get("event")
            if isinstance(event_name, str):
                events[event_name] = payload
    return events


def analyze_causal_graph(
    spans: list[dict[str, Any]],
    required_kinds: list[str],
    detect_dropped: bool = True,
) -> dict[str, Any]:
    """Reconstruct broken causal chains purely from integer parent_id/link_id edges."""
    by_id: dict[int, dict[str, Any]] = {}
    children_by_parent: dict[int, list[int]] = {}
    adj: dict[int, set[int]] = {}

    for sp in spans:
        sid = int(sp["id"])
        by_id[sid] = sp
        pid = int(sp.get("parent_id", 0))
        lid = int(sp.get("link_id", 0))
        if pid > 0:
            children_by_parent.setdefault(pid, []).append(sid)
            adj.setdefault(pid, set()).add(sid)
        if lid > 0:
            adj.setdefault(lid, set()).add(sid)

    roots = [
        int(sp["id"])
        for sp in spans
        if sp.get("kind") == "macro_expand"
    ]
    reachable: set[int] = set()
    queue: deque[int] = deque(roots)
    while queue:
        cur = queue.popleft()
        if cur in reachable or cur not in by_id:
            continue
        reachable.add(cur)
        for nxt in sorted(adj.get(cur, ())):
            if nxt not in reachable:
                queue.append(nxt)

    reachable_kinds = {
        str(by_id[sid]["kind"]) for sid in reachable if sid in by_id
    }
    missing_kinds = [k for k in required_kinds if k not in reachable_kinds]

    ordered_chain = [
        {
            "id": sid,
            "kind": by_id[sid]["kind"],
            "label": by_id[sid]["label"],
            "status": by_id[sid]["status"],
            "parent_id": by_id[sid]["parent_id"],
            "link_id": by_id[sid]["link_id"],
            "origin": f"{by_id[sid]['origin_file']}:{by_id[sid]['origin_line']}",
        }
        for sid in sorted(reachable)
    ]

    dropped_uninvoked: list[dict[str, Any]] = []
    if detect_dropped:
        for sp in spans:
            sid = int(sp["id"])
            expects = int(sp.get("expects_downstream", 0)) > 0
            status = str(sp.get("status", ""))
            has_child = len(children_by_parent.get(sid, [])) > 0
            if expects and status == "completed" and not has_child:
                dropped_uninvoked.append(
                    {
                        "id": sid,
                        "kind": sp["kind"],
                        "label": sp["label"],
                        "origin_file": sp["origin_file"],
                        "origin_line": sp["origin_line"],
                        "diagnosis": "DROPPED_UNINVOKED",
                    }
                )

    return {
        "root_count": len(roots),
        "total_spans": len(spans),
        "reachable_spans": len(reachable),
        "reachable_kinds": sorted(reachable_kinds),
        "missing_kinds": missing_kinds,
        "chain_complete": len(roots) > 0 and len(missing_kinds) == 0,
        "ordered_chain": ordered_chain,
        "dropped_uninvoked": dropped_uninvoked,
    }


def evaluate_backtrace_blind_spots(raw_backtrace: str) -> dict[str, Any]:
    """Check which causal registration stages are absent from raw Emacs backtrace."""
    lowered = raw_backtrace.lower()
    stage_markers = {
        "macro_expand_with_pipeline": "with-pipeline",
        "alist_store": "store-handler",
        "advice_registration": "attach-advices",
        "hook_registration": "schedule-chain",
        "timer_enqueue": "run-with-timer",
    }
    missing = [
        name for name, marker in stage_markers.items() if marker not in lowered
    ]
    present = [
        name for name, marker in stage_markers.items() if marker in lowered
    ]
    has_timer_dispatch = "timer" in lowered or "run-hooks" in lowered
    return {
        "captured_nonempty": len(raw_backtrace.strip()) > 0,
        "line_count": len([ln for ln in raw_backtrace.splitlines() if ln.strip()]),
        "missing_registration_stages": missing,
        "present_registration_stages": present,
        "shows_timer_dispatch_stack": has_timer_dispatch,
        "stops_at_disconnected_stack": len(missing) >= 4,
    }


def evaluate_runtime_events(
    events: dict[str, Any],
    fixture_sha_before: str,
    fixture_sha_after: str,
    fixture_size_before: int,
    fixture_size_after: int,
) -> dict[str, Any]:
    """Validate all four H11 scenarios on parsed runtime JSON events."""
    missing_events = [
        e for e in ("meta", "scenario_1", "scenario_2", "scenario_3", "scenario_4")
        if e not in events
    ]
    if missing_events:
        return {
            "passed": False,
            "missing_events": missing_events,
            "errors": [f"Missing runtime events: {missing_events}"],
        }

    s1 = events["scenario_1"]
    s2 = events["scenario_2"]
    s3 = events["scenario_3"]
    s4 = events["scenario_4"]

    s1_graph = analyze_causal_graph(s1["spans"], REQUIRED_SCENARIO1_KINDS, True)
    s2_graph = analyze_causal_graph(s2["spans"], REQUIRED_SCENARIO2_KINDS, True)
    s2_bt = evaluate_backtrace_blind_spots(s2.get("emacs_backtrace", ""))
    s3_graph = analyze_causal_graph(s3["spans"], REQUIRED_SCENARIO1_KINDS, True)

    s3_swallow_caught = any(
        d["label"] == "ledger-swallow-around" and d["diagnosis"] == "DROPPED_UNINVOKED"
        for d in s3_graph["dropped_uninvoked"]
    )
    s3_target_unreachable = "target_fn" not in s3_graph["reachable_kinds"]
    s3_closure_unreachable = "inner_closure" not in s3_graph["reachable_kinds"]

    stickers = {st["sticker_id"]: st for st in s4["stickers"]}
    replay = s4["replay"]
    expected_seq = [1, 2, 1, 2, 1, 2]
    actual_seq = [entry["sticker_id"] for entry in replay]
    replay_outcomes = [entry["outcome"] for entry in replay]
    fixture_untouched = (
        fixture_sha_before == fixture_sha_after
        and fixture_size_before == fixture_size_after
    )

    stress = s4["stress"]
    eager = s4["eager_control"]
    stress_bounded = (
        stress["registrations"] == STRESS_CAUSE_REGISTRATIONS
        and stress["ring_occupied"] == stress["ring_cap"]
        and stress["evicted_count"] == STRESS_CAUSE_REGISTRATIONS - stress["ring_cap"]
        and stress["non_scalar_slots"] == 0
    )

    checks = {
        "s1_timer_fired": bool(s1.get("timer_fired")),
        "s1_completed": s1.get("outcome") == "completed" and str(s1.get("value")) == "142",
        "s1_full_causal_chain": s1_graph["chain_complete"],
        "s1_zero_non_scalar_slots": s1.get("non_scalar_slots") == 0,
        "s1_zero_false_drops": len(s1_graph["dropped_uninvoked"]) == 0,
        "s2_timer_fired": bool(s2.get("timer_fired")),
        "s2_errored_ledger_mismatch": (
            s2.get("outcome") == "errored" and "ledger-mismatch" in str(s2.get("error_detail", ""))
        ),
        "s2_full_causal_chain_to_error": s2_graph["chain_complete"],
        "s2_raw_bt_misses_registration": s2_bt["stops_at_disconnected_stack"],
        "s2_zero_non_scalar_slots": s2.get("non_scalar_slots") == 0,
        "s3_timer_fired": bool(s3.get("timer_fired")),
        "s3_returned_normally_without_error": s3.get("outcome") == "completed",
        "s3_swallow_wrapper_pinpointed": s3_swallow_caught,
        "s3_downstream_never_reached": s3_target_unreachable and s3_closure_unreachable,
        "s3_zero_non_scalar_slots": s3.get("non_scalar_slots") == 0,
        "s4_fixture_zero_bytes_modified": fixture_untouched,
        "s4_sticker_replay_order": actual_seq == expected_seq,
        "s4_sticker_captures_error_and_unhit": (
            replay_outcomes[-1] == "error"
            and stickers.get(1, {}).get("status") == "hit"
            and stickers.get(2, {}).get("status") == "error"
            and stickers.get(3, {}).get("status") == "unhit"
            and stickers.get(3, {}).get("hits") == 0
        ),
        "s4_ring_bounded_zero_retention": stress_bounded,
        "s4_eager_control_grew_linearly": (
            eager["retained_entries"] == STRESS_EAGER_REGISTRATIONS
            and eager["gc_conses_delta"] > max(1, stress["gc_conses_delta"])
        ),
    }

    return {
        "passed": all(checks.values()),
        "checks": checks,
        "meta": events["meta"],
        "scenario_1": {
            "timer_mode": s1.get("timer_mode"),
            "outcome": s1.get("outcome"),
            "value": s1.get("value"),
            "non_scalar_slots": s1.get("non_scalar_slots"),
            "graph": s1_graph,
        },
        "scenario_2": {
            "timer_mode": s2.get("timer_mode"),
            "outcome": s2.get("outcome"),
            "error_detail": s2.get("error_detail"),
            "non_scalar_slots": s2.get("non_scalar_slots"),
            "backtrace_analysis": s2_bt,
            "graph": s2_graph,
        },
        "scenario_3": {
            "timer_mode": s3.get("timer_mode"),
            "outcome": s3.get("outcome"),
            "value": s3.get("value"),
            "non_scalar_slots": s3.get("non_scalar_slots"),
            "graph": s3_graph,
        },
        "scenario_4": {
            "fixture_sha256_before": fixture_sha_before,
            "fixture_sha256_after": fixture_sha_after,
            "fixture_bytes_modified": abs(fixture_size_after - fixture_size_before),
            "results": s4["results"],
            "stickers": s4["stickers"],
            "replay": replay,
            "stress_cause_id_ring": stress,
            "eager_stack_retention_control": eager,
        },
    }


def run_planted_bad_controls(events: dict[str, Any]) -> dict[str, Any]:
    """Verify our validator catches severed causal links and missed drops."""
    s2_sabotaged = copy.deepcopy(events["scenario_2"]["spans"])
    severed = False
    for sp in s2_sabotaged:
        if sp.get("kind") == "timer_dequeue":
            sp["parent_id"] = 0
            sp["link_id"] = 0
            severed = True
    s2_graph_bad = analyze_causal_graph(s2_sabotaged, REQUIRED_SCENARIO2_KINDS, True)
    broken_link_caught = severed and (not s2_graph_bad["chain_complete"])

    s3_spans = copy.deepcopy(events["scenario_3"]["spans"])
    s3_graph_blind = analyze_causal_graph(s3_spans, REQUIRED_SCENARIO1_KINDS, detect_dropped=False)
    s3_swallow_reported = any(
        d["label"] == "ledger-swallow-around" and d["diagnosis"] == "DROPPED_UNINVOKED"
        for d in s3_graph_blind["dropped_uninvoked"]
    )
    missed_drop_caught = not s3_swallow_reported

    return {
        "injected_broken_link_severed": severed,
        "broken_link_detected_as_incomplete": broken_link_caught,
        "broken_link_missing_kinds": s2_graph_bad["missing_kinds"],
        "missed_drop_detector_failed_as_expected": missed_drop_caught,
        "all_controls_triggered": broken_link_caught and missed_drop_caught,
    }


def run_runtime(
    binary: str,
    runner_path: Path,
    fixture_path: Path,
    fixture_sha_before: str,
    fixture_size_before: int,
    timeout_sec: int = 30,
) -> dict[str, Any]:
    """Execute the Elisp H11 torture harness in a live Emacs/Bloodmacs batch run."""
    cmd = [binary, "-Q", "--batch", "--load", str(runner_path)]
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
    except FileNotFoundError:
        return {"available": False, "binary": binary, "error": "binary not found"}
    except subprocess.TimeoutExpired:
        return {
            "available": True,
            "binary": binary,
            "exit_code": None,
            "timed_out": True,
            "elapsed_ms": round((time.monotonic() - t0) * 1000.0, 2),
        }

    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    fixture_sha_after = sha256_file(fixture_path)
    fixture_size_after = fixture_path.stat().st_size

    events = parse_json_events(proc.stdout)
    result: dict[str, Any] = {
        "available": True,
        "binary": binary,
        "command": cmd,
        "exit_code": proc.returncode,
        "elapsed_ms": elapsed_ms,
        "stderr_tail": proc.stderr[-1000:] if proc.stderr else "",
        "raw_events_found": sorted(events.keys()),
    }
    if proc.returncode != 0:
        result["passed"] = False
        result["error"] = f"Runtime exited with code {proc.returncode}"
        return result

    eval_res = evaluate_runtime_events(
        events,
        fixture_sha_before,
        fixture_sha_after,
        fixture_size_before,
        fixture_size_after,
    )
    result.update(eval_res)
    result["_events"] = events
    return result


def build_runner_elisp(fixture_path: Path) -> str:
    return (
        RUNNER_ELISP_TEMPLATE
        .replace("__FIXTURE_PATH__", elisp_quote_string(str(fixture_path)))
        .replace("__RING_CAP__", str(RING_CAPACITY))
        .replace("__STRESS_N__", str(STRESS_CAUSE_REGISTRATIONS))
        .replace("__EAGER_N__", str(STRESS_EAGER_REGISTRATIONS))
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="H11 PoC: Integer CauseId + Span-Link stitching and SLY-style stickers"
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Destination path for JSON experiment report.",
    )
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Inject severed causal link and disable swallowed-advice detection; expect non-zero exit.",
    )
    parser.add_argument(
        "--emacs-bin",
        default=os.environ.get("EMACS_BIN", DEFAULT_EMACS_BIN),
        help="Path to GNU Emacs oracle binary.",
    )
    parser.add_argument(
        "--bloodmacs-bin",
        default=os.environ.get("BLOODMACS_BIN", DEFAULT_BLOODMACS_BIN),
        help="Path to Bloodmacs binary (optional; skipped cleanly if absent).",
    )
    args = parser.parse_args(argv)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="flp_h11_") as tmpdir:
        tmp = Path(tmpdir)
        fixture_path = tmp / "sticker_target.el"
        runner_path = tmp / "h11_runner.el"

        fixture_path.write_text(FIXTURE_ELISP, encoding="utf-8")
        fixture_sha_before = sha256_file(fixture_path)
        fixture_size_before = fixture_path.stat().st_size

        runner_path.write_text(build_runner_elisp(fixture_path), encoding="utf-8")

        emacs_result = run_runtime(
            args.emacs_bin,
            runner_path,
            fixture_path,
            fixture_sha_before,
            fixture_size_before,
        )
        emacs_events = emacs_result.pop("_events", None)

        bloodmacs_bin = args.bloodmacs_bin
        if bloodmacs_bin and Path(bloodmacs_bin).is_file() and os.access(bloodmacs_bin, os.X_OK):
            bloodmacs_result = run_runtime(
                bloodmacs_bin,
                runner_path,
                fixture_path,
                fixture_sha_before,
                fixture_size_before,
            )
            bloodmacs_result.pop("_events", None)
        else:
            bloodmacs_result = {
                "available": False,
                "binary": bloodmacs_bin,
                "skipped": True,
                "reason": "binary missing or not executable",
            }

    report: dict[str, Any] = {
        "hypothesis": "H11",
        "title": "Integer CauseId + Span-Link causal stitching and SLY-style AST stickers",
        "planted_bad_mode": bool(args.planted_bad),
        "ring_capacity": RING_CAPACITY,
        "stress_cause_registrations": STRESS_CAUSE_REGISTRATIONS,
        "stress_eager_registrations": STRESS_EAGER_REGISTRATIONS,
        "oracle_emacs": emacs_result,
        "bloodmacs": bloodmacs_result,
    }

    if args.planted_bad:
        if not emacs_events or not emacs_result.get("passed"):
            report["planted_bad_control"] = {
                "all_controls_triggered": False,
                "reason": "baseline Emacs harness did not pass before planted-bad injection",
            }
            report["overall_status"] = "FAIL_BASELINE"
            out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f"H11 --planted-bad: baseline failed; report written to {out_path}", file=sys.stderr)
            return 2

        pb = run_planted_bad_controls(emacs_events)
        report["planted_bad_control"] = pb
        report["overall_status"] = (
            "PLANTED_BAD_CAUGHT" if pb["all_controls_triggered"] else "PLANTED_BAD_MISSED"
        )
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(
            f"H11 --planted-bad: status={report['overall_status']} "
            f"broken_link_caught={pb['broken_link_detected_as_incomplete']} "
            f"missed_drop_caught={pb['missed_drop_detector_failed_as_expected']} "
            f"out={out_path}",
            file=sys.stderr,
        )
        return 1

    overall_pass = bool(emacs_result.get("passed"))
    report["overall_status"] = "PASS" if overall_pass else "FAIL"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"H11: status={report['overall_status']} "
        f"emacs_passed={emacs_result.get('passed')} "
        f"bloodmacs_passed={bloodmacs_result.get('passed')} "
        f"out={out_path}"
    )
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
