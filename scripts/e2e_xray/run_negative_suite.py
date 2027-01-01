#!/usr/bin/env python3
"""W0 Stage 6 negative, durability, and adversarial fault-injection suite.

Executes 7 deterministic probes (neg_01..neg_07) against the pinned GNU Emacs
32.0.50 oracle, verifies 2x determinism across all probe contracts, and runs a
coverage pass under the LLVM-instrumented oracle build saving .profraw files to
e2e_xray_out/cov_profraw/negative_*.profraw.

Every probe asserts both:
  (a) the exact expected GNU Emacs 32.0.50 error symbol or edge invariant, and
  (b) clean post-fault recovery on subsequent healthy Elisp/buffer operations.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
DEFAULT_COV_BIN = REPO_ROOT / "artifacts" / "benchmarks" / "oracle_cov_build" / "src" / "emacs"
DEFAULT_OUT_JSON = REPO_ROOT / "e2e_xray_out" / "nonbatch_negative_suite.json"
DEFAULT_PROFRAW_DIR = REPO_ROOT / "e2e_xray_out" / "cov_profraw"

RESULT_PREFIX = "@@NEG_RESULT@@"
EXPECTED_PROBES = [
    "neg_01_readonly_fs_eacces",
    "neg_02_raw_non_utf8_bytes",
    "neg_03_sigkill_subprocess_sentinel",
    "neg_04_recursion_specpdl_overflow",
    "neg_05_corrupt_truncated_elc",
    "neg_06_narrow_markers_reentrant_hooks",
    "neg_07_file_name_handler_and_quit",
]

SEED_EL = """\
;;; neg05_seed.el --- Seed library for corrupt/truncated .elc probe -*- lexical-binding: t; -*-

(defconst neg05-seed-banner
  "Deterministic payload string used to ensure truncated .elc cuts inside bytecode."
  "Banner string lengthening the compiled bytecode object vector.")

(defun neg05-seed-helper (x y)
  "Compute deterministic intermediate value from X and Y."
  (let ((acc 0)
        (i 0))
    (while (< i 6)
      (setq acc (+ acc (* (+ x i) (if (zerop (% i 2)) 1 2))))
      (setq i (1+ i)))
    (+ acc y)))

(defun neg05-healthy-fn ()
  "Return 42 after exercising helper computation and banner check."
  (let* ((base (neg05-seed-helper 1 0))
         (len (length neg05-seed-banner)))
    (if (and (> base 0) (> len 20))
        42
      -1)))

(provide 'neg05-seed)
;;; neg05_seed.el ends here
"""

DRIVER_EL = """\
;;; neg_suite_driver.el --- 7 deterministic negative/durability probes -*- lexical-binding: t; -*-

(require 'json)

(defvar neg04--dyn 'sentinel-orig)
(defvar neg06--reent-depth 0)
(defvar neg06--reent-events nil)
(defvar neg07--ops nil)

(defun neg--bool (v)
  (if v t :json-false))

(defun neg07-vfs-handler (operation &rest args)
  (push (symbol-name operation) neg07--ops)
  (cond
   ((eq operation 'file-exists-p)
    (string= (car args) "/isotope-vfs:/ok"))
   ((eq operation 'expand-file-name)
    (let ((name (car args)))
      (if (string-prefix-p "/isotope-vfs:" name)
          name
        (concat "/isotope-vfs:/" (replace-regexp-in-string "\\\\`/" "" name)))))
   ((eq operation 'insert-file-contents)
    (let ((filename (car args))
          (payload "VFS-CONTENT-42"))
      (insert payload)
      (list filename (length payload))))
   (t
    (let ((inhibit-file-name-handlers
           (cons 'neg07-vfs-handler
                 (and (eq inhibit-file-name-operation operation)
                      inhibit-file-name-handlers)))
          (inhibit-file-name-operation operation))
      (apply operation args)))))

;; Probe 1: read-only filesystem write failure (chmod 0444 file, 0555 dir)
(defun neg-01-readonly-fs ()
  (let* ((ro-file (getenv "NEG_RO_FILE"))
         (ro-new-file (getenv "NEG_RO_NEW_FILE"))
         (rw-file (getenv "NEG_RW_FILE"))
         (non-root (string= (getenv "NEG_NON_ROOT") "1"))
         (err-existing nil)
         (err-existing-perm nil)
         (err-new nil)
         (err-new-perm nil)
         (ro-intact nil)
         (new-absent nil)
         (recovered nil))
    (when non-root
      (let ((case-fold-search t))
        (condition-case err
            (write-region "mutated\\n" nil ro-file nil 'silent)
          (file-error
           (setq err-existing (car err))
           (setq err-existing-perm
                 (or (eq err-existing 'permission-denied)
                     (not (null (string-match-p
                                 "permission\\\\|denied\\\\|read-only"
                                 (error-message-string err))))))))
        (condition-case err
            (write-region "created\\n" nil ro-new-file nil 'silent)
          (file-error
           (setq err-new (car err))
           (setq err-new-perm
                 (or (eq err-new 'permission-denied)
                     (not (null (string-match-p
                                 "permission\\\\|denied\\\\|read-only"
                                 (error-message-string err)))))))))
      (setq ro-intact
            (with-temp-buffer
              (insert-file-contents ro-file)
              (string= (buffer-string) "initial\\n")))
      (setq new-absent (not (file-exists-p ro-new-file))))
    ;; Post-fault recovery: write and read back on writable file.
    (write-region "recovered-ok\\n" nil rw-file nil 'silent)
    (setq recovered
          (with-temp-buffer
            (insert-file-contents rw-file)
            (string= (buffer-string) "recovered-ok\\n")))
    (let* ((allowed-syms '(file-error permission-denied file-already-exists))
           (fault-ok (if non-root
                         (and (memq err-existing allowed-syms)
                              (memq err-new allowed-syms)
                              err-existing-perm
                              err-new-perm
                              ro-intact
                              new-absent)
                       t))
           (passed (and fault-ok recovered)))
      (list
       (cons 'passed (neg--bool passed))
       (cons 'contract
             (list
              (cons 'non_root_checked (neg--bool non-root))
              (cons 'existing_err_sym (if err-existing (symbol-name err-existing) :null))
              (cons 'existing_perm_error (neg--bool (if non-root err-existing-perm nil)))
              (cons 'new_err_sym (if err-new (symbol-name err-new) :null))
              (cons 'new_perm_error (neg--bool (if non-root err-new-perm nil)))
              (cons 'ro_file_intact (neg--bool (if non-root ro-intact nil)))
              (cons 'ro_new_absent (neg--bool (if non-root new-absent nil)))
              (cons 'post_fault_recovered (neg--bool recovered))))))))

;; Probe 2: raw non-UTF-8 bytes #x3FFF80, #x3FFF81, #x3FFFFF mixed with UTF-8
(defun neg-02-raw-non-utf8 ()
  (let* ((pure-file (getenv "NEG_RAW_PURE_FILE"))
         (mixed-file (getenv "NEG_RAW_MIXED_FILE"))
         (pure-chars (list #x3FFF80 #x3FFF81 #x3FFFFF))
         (pure-bytes nil)
         (pure-mb nil)
         (pure-has-fffd nil)
         (pure-re-mb nil)
         (pure-re-uni nil)
         (mixed-chars (list ?A #x3FFF80 ?- #x3FFF81 ?- #x042F ?- #x3FFFFF ?Z))
         (mixed-expected-bytes (list #x41 #x80 #x2D #x81 #x2D #xD0 #xAF #x2D #xFF #x5A))
         (mixed-bytes nil)
         (mixed-mb nil)
         (mixed-has-fffd nil)
         (mixed-re-1 nil)
         (mixed-re-2 nil)
         (recovered nil))
    ;; Sub-probe 2a: pure raw bytes via no-conversion.
    (with-temp-buffer
      (set-buffer-multibyte t)
      (dolist (ch pure-chars) (insert-char ch 1))
      (let ((coding-system-for-write 'no-conversion))
        (write-region (point-min) (point-max) pure-file nil 'silent)))
    (with-temp-buffer
      (set-buffer-multibyte nil)
      (insert-file-contents-literally pure-file)
      (setq pure-bytes (append (buffer-string) nil))
      (goto-char (point-min))
      (let ((case-fold-search nil))
        (setq pure-re-uni
              (and (re-search-forward (unibyte-string #x80 #x81) nil t)
                   (= (match-beginning 0) 1)
                   (= (match-end 0) 3)))))
    (with-temp-buffer
      (set-buffer-multibyte t)
      (let ((coding-system-for-read 'no-conversion))
        (insert-file-contents pure-file))
      (setq pure-mb (append (buffer-string) nil))
      (dolist (ch pure-mb)
        (when (= ch #xFFFD) (setq pure-has-fffd t)))
      (goto-char (point-min))
      (let ((case-fold-search nil))
        (setq pure-re-mb
              (and (re-search-forward (string #x3FFF80 #x3FFF81) nil t)
                   (= (match-beginning 0) 1)
                   (= (match-end 0) 3)
                   (not (null (re-search-forward (string #x3FFFFF) nil t)))))))
    ;; Sub-probe 2b: mixed valid UTF-8 + raw bytes across no-conversion write & utf-8 read.
    (with-temp-buffer
      (set-buffer-multibyte t)
      (dolist (ch mixed-chars) (insert-char ch 1))
      (let ((coding-system-for-write 'no-conversion))
        (write-region (point-min) (point-max) mixed-file nil 'silent)))
    (with-temp-buffer
      (set-buffer-multibyte nil)
      (insert-file-contents-literally mixed-file)
      (setq mixed-bytes (append (buffer-string) nil)))
    (with-temp-buffer
      (set-buffer-multibyte t)
      (let ((coding-system-for-read 'utf-8))
        (insert-file-contents mixed-file))
      (setq mixed-mb (append (buffer-string) nil))
      (dolist (ch mixed-mb)
        (when (= ch #xFFFD) (setq mixed-has-fffd t)))
      (goto-char (point-min))
      (let ((case-fold-search nil))
        (setq mixed-re-1 (not (null (re-search-forward (string #x3FFF81 ?- #x042F) nil t))))
        (setq mixed-re-2 (not (null (re-search-forward (string #x3FFFFF ?Z) nil t))))))
    ;; Recovery: healthy UTF-8 buffer insert and regex match.
    (setq recovered
          (with-temp-buffer
            (set-buffer-multibyte t)
            (insert "ok-")
            (insert-char #x042F 1)
            (insert "-")
            (insert-char #x4E2D 1)
            (goto-char (point-min))
            (let ((case-fold-search nil))
              (not (null (re-search-forward (string #x042F ?- #x4E2D) nil t))))))
    (let* ((pure-ok (and (equal pure-bytes '(#x80 #x81 #xFF))
                         (equal pure-mb pure-chars)
                         (not pure-has-fffd)
                         pure-re-mb
                         pure-re-uni))
           (mixed-ok (and (equal mixed-bytes mixed-expected-bytes)
                          (equal mixed-mb mixed-chars)
                          (not mixed-has-fffd)
                          mixed-re-1
                          mixed-re-2))
           (passed (and pure-ok mixed-ok recovered)))
      (list
       (cons 'passed (neg--bool passed))
       (cons 'contract
             (list
              (cons 'pure_bytes pure-bytes)
              (cons 'pure_chars pure-mb)
              (cons 'pure_has_fffd (neg--bool pure-has-fffd))
              (cons 'pure_regex_multibyte_ok (neg--bool pure-re-mb))
              (cons 'pure_regex_unibyte_ok (neg--bool pure-re-uni))
              (cons 'mixed_bytes mixed-bytes)
              (cons 'mixed_chars mixed-mb)
              (cons 'mixed_has_fffd (neg--bool mixed-has-fffd))
              (cons 'mixed_regex_ok (neg--bool (and mixed-re-1 mixed-re-2)))
              (cons 'post_fault_recovered (neg--bool recovered))))))))

;; Probe 3: async start-process SIGKILL + sentinel verification + healthy call-process recovery
(defun neg-03-sigkill-subprocess ()
  (let ((sentinel-events nil)
        (proc nil)
        (live nil)
        (status nil)
        (exit-code nil)
        (sentinel-seen nil)
        (sentinel-killed nil)
        (recovery-true-rc nil)
        (recovery-echo nil))
    (unwind-protect
        (progn
          (setq proc (start-process "neg03-sleeper" nil "sleep" "30"))
          (set-process-sentinel
           proc
           (lambda (_p event)
             (push (downcase event) sentinel-events)))
          (signal-process proc 'KILL)
          (let ((deadline (+ (float-time) 3.0)))
            (while (and (process-live-p proc) (< (float-time) deadline))
              (accept-process-output proc 0.05)))
          (let ((deadline (+ (float-time) 1.0)))
            (while (and (null sentinel-events) (< (float-time) deadline))
              (accept-process-output nil 0.05)))
          (setq live (process-live-p proc))
          (setq status (process-status proc))
          (setq exit-code (process-exit-status proc))
          (setq sentinel-seen (not (null sentinel-events)))
          (dolist (ev sentinel-events)
            (when (string-match-p "killed" ev)
              (setq sentinel-killed t))))
      (when (and proc (process-live-p proc))
        (ignore-errors (delete-process proc))))
    ;; Recovery: healthy synchronous subprocesses succeed cleanly.
    (setq recovery-true-rc (call-process "true" nil nil nil))
    (setq recovery-echo
          (with-temp-buffer
            (call-process "echo" nil t nil "neg03-ok")
            (string= (buffer-string) "neg03-ok\\n")))
    (let* ((recovered (and (equal recovery-true-rc 0) recovery-echo))
           (passed (and (not live)
                        (eq status 'signal)
                        (equal exit-code 9)
                        sentinel-seen
                        sentinel-killed
                        recovered)))
      (list
       (cons 'passed (neg--bool passed))
       (cons 'contract
             (list
              (cons 'process_live (neg--bool live))
              (cons 'process_status (if status (symbol-name status) :null))
              (cons 'signal_exit_code exit-code)
              (cons 'sentinel_seen (neg--bool sentinel-seen))
              (cons 'sentinel_matched_killed (neg--bool sentinel-killed))
              (cons 'recovery_true_rc recovery-true-rc)
              (cons 'recovery_echo_ok (neg--bool recovery-echo))
              (cons 'post_fault_recovered (neg--bool recovered))))))))

;; Probe 4: max-lisp-eval-depth & max-specpdl-size (obsolete in Emacs 29.1+/32.0.50) + unwind-protect
(defun neg-04-recursion-specpdl ()
  (let ((depth-err-sym nil)
        (depth-msg-ok nil)
        (depth-cleanup 0)
        (spec-err-sym nil)
        (spec-msg-ok nil)
        (spec-cleanup 0)
        (spec-obsolete (not (null (get 'max-specpdl-size 'byte-obsolete-variable))))
        (dyn-restored nil)
        (recovered nil))
    ;; Sub-probe 4a: max-lisp-eval-depth overflow with unwind-protect cleanup.
    (let ((max-lisp-eval-depth 120)
          (rec nil))
      (setq rec
            (lambda (self n)
              (unwind-protect
                  (funcall self self (1+ n))
                (setq depth-cleanup (1+ depth-cleanup)))))
      (condition-case err
          (funcall rec rec 0)
        (error
         (setq depth-err-sym (car err))
         (setq depth-msg-ok
               (not (null (string-match-p
                           "Lisp nesting exceeds"
                           (error-message-string err))))))))
    ;; Sub-probe 4b: deep dynamic let binding with max-specpdl-size set low.
    ;; In GNU Emacs 29.1+/32.0.50 (subr.el:2229-2235), max-specpdl-size is obsolete
    ;; and without effect; max-lisp-eval-depth indirectly bounds specpdl growth.
    (setq neg04--dyn 'sentinel-orig)
    (let ((max-lisp-eval-depth 120)
          (max-specpdl-size 160)
          (rec-dyn nil))
      (setq rec-dyn
            (lambda (self n)
              (let ((neg04--dyn n))
                (unwind-protect
                    (funcall self self (1+ n))
                  (setq spec-cleanup (1+ spec-cleanup))))))
      (condition-case err
          (funcall rec-dyn rec-dyn 0)
        (error
         (setq spec-err-sym (car err))
         (setq spec-msg-ok
               (not (null (string-match-p
                           "Lisp nesting exceeds"
                           (error-message-string err))))))))
    (setq dyn-restored (eq neg04--dyn 'sentinel-orig))
    ;; Recovery: bounded recursion with unwind-protect & normal eval succeed.
    (let ((ok-cleanup 0)
          (ok-rec nil)
          (ok-val nil))
      (setq ok-rec
            (lambda (self n)
              (unwind-protect
                  (if (<= n 0)
                      42
                    (funcall self self (1- n)))
                (setq ok-cleanup (1+ ok-cleanup)))))
      (setq ok-val (funcall ok-rec ok-rec 10))
      (setq recovered (and (equal ok-val 42) (= ok-cleanup 11))))
    (let ((passed (and (eq depth-err-sym 'excessive-lisp-nesting)
                       depth-msg-ok
                       (> depth-cleanup 0)
                       (eq spec-err-sym 'excessive-lisp-nesting)
                       spec-msg-ok
                       (> spec-cleanup 0)
                       spec-obsolete
                       dyn-restored
                       recovered)))
      (list
       (cons 'passed (neg--bool passed))
       (cons 'contract
             (list
              (cons 'depth_err_sym (if depth-err-sym (symbol-name depth-err-sym) :null))
              (cons 'depth_msg_matched (neg--bool depth-msg-ok))
              (cons 'depth_cleanup_ran (neg--bool (> depth-cleanup 0)))
              (cons 'spec_err_sym (if spec-err-sym (symbol-name spec-err-sym) :null))
              (cons 'spec_msg_matched (neg--bool spec-msg-ok))
              (cons 'spec_cleanup_ran (neg--bool (> spec-cleanup 0)))
              (cons 'max_specpdl_size_obsolete (neg--bool spec-obsolete))
              (cons 'dynamic_var_restored (neg--bool dyn-restored))
              (cons 'post_fault_recovered (neg--bool recovered))))
       (cons 'details
             (list
              (cons 'depth_cleanup_count depth-cleanup)
              (cons 'spec_cleanup_count spec-cleanup)))))))

;; Probe 5: truncated (55%) & garbage-header .elc load failure + intact .elc recovery
(defun neg-05-corrupt-elc ()
  (let* ((valid-elc (getenv "NEG_ELC_VALID"))
         (trunc-elc (getenv "NEG_ELC_TRUNC"))
         (garbage-elc (getenv "NEG_ELC_GARBAGE"))
         (trunc-err-sym nil)
         (garbage-err-sym nil)
         (clean-after-corrupt nil)
         (valid-loaded nil)
         (healthy-val nil)
         (feature-loaded nil))
    (condition-case err
        (load trunc-elc nil t t)
      (error (setq trunc-err-sym (car err))))
    (condition-case err
        (load garbage-elc nil t t)
      (error (setq garbage-err-sym (car err))))
    (setq clean-after-corrupt (not (fboundp 'neg05-healthy-fn)))
    ;; Recovery: load the intact byte-compiled .elc and invoke its function.
    (setq valid-loaded (load valid-elc nil t t))
    (when (fboundp 'neg05-healthy-fn)
      (setq healthy-val (neg05-healthy-fn)))
    (setq feature-loaded (featurep 'neg05-seed))
    (let* ((recovered (and (not (null valid-loaded))
                           (equal healthy-val 42)
                           feature-loaded))
           (passed (and (not (null trunc-err-sym))
                        (not (null garbage-err-sym))
                        clean-after-corrupt
                        recovered)))
      (list
       (cons 'passed (neg--bool passed))
       (cons 'contract
             (list
              (cons 'trunc_caught (neg--bool (not (null trunc-err-sym))))
              (cons 'trunc_err_sym (if trunc-err-sym (symbol-name trunc-err-sym) :null))
              (cons 'garbage_caught (neg--bool (not (null garbage-err-sym))))
              (cons 'garbage_err_sym (if garbage-err-sym (symbol-name garbage-err-sym) :null))
              (cons 'clean_after_corrupt (neg--bool clean-after-corrupt))
              (cons 'valid_elc_return healthy-val)
              (cons 'feature_provided (neg--bool feature-loaded))
              (cons 'post_fault_recovered (neg--bool recovered))))))))

;; Probe 6: narrow-to-region + marker insertion-type (nil vs t) + re-entrant/erroring after-change-functions
(defun neg-06-narrow-markers-hooks ()
  (let ((marker-ok nil)
        (narrow-bounds-ok nil)
        (widened-text nil)
        (marker-positions nil)
        (hook-calls-default 0)
        (hook-text-default nil)
        (hook-reent-events nil)
        (hook-reent-text nil)
        (hook-err-sym nil)
        (hook-reset-on-error nil)
        (recovery-text nil))
    ;; Sub-probe 6a: narrow-to-region with paired markers at same position (insertion-type nil vs t).
    (with-temp-buffer
      (insert "abcdefghij")
      (narrow-to-region 4 8)
      (let ((b-nil (copy-marker 4 nil))
            (b-t (copy-marker 4 t))
            (m-nil (copy-marker 5 nil))
            (m-t (copy-marker 5 t)))
        (goto-char 5)
        (insert "XX")
        (goto-char 4)
        (insert "!")
        (setq narrow-bounds-ok (and (= (point-min) 4) (= (point-max) 11)))
        (widen)
        (setq widened-text (buffer-string))
        (setq marker-positions
              (list (marker-position b-nil)
                    (marker-position b-t)
                    (marker-position m-nil)
                    (marker-position m-t)))
        (setq marker-ok
              (and narrow-bounds-ok
                   (string= widened-text "abc!dXXefghij")
                   (equal marker-positions '(4 5 6 8))
                   (= (point-min) 1)
                   (= (point-max) 14)))))
    ;; Sub-probe 6b-1: default after-change-functions inhibits nested hook recursion.
    (with-temp-buffer
      (insert "hello")
      (setq-local after-change-functions
                  (list (lambda (_beg _end _len)
                          (setq hook-calls-default (1+ hook-calls-default))
                          (save-excursion
                            (goto-char (point-max))
                            (insert "[h]")))))
      (goto-char (point-max))
      (insert "X")
      (setq hook-text-default (buffer-string)))
    ;; Sub-probe 6b-2: explicit guarded re-entrant after-change-functions edit.
    (with-temp-buffer
      (insert "base")
      (setq neg06--reent-depth 0)
      (setq neg06--reent-events nil)
      (setq-local after-change-functions
                  (list (lambda (_beg _end _len)
                          (push neg06--reent-depth neg06--reent-events)
                          (when (= neg06--reent-depth 0)
                            (setq neg06--reent-depth (1+ neg06--reent-depth))
                            (let ((inhibit-modification-hooks nil))
                              (save-excursion
                                (goto-char (point-max))
                                (insert "+")))))))
      (goto-char (point-max))
      (insert "!")
      (setq hook-reent-events (nreverse neg06--reent-events))
      (setq hook-reent-text (buffer-string)))
    ;; Sub-probe 6b-3: erroring after-change-functions resets hook list (insdel.c:2436) & recovers.
    (with-temp-buffer
      (insert "safe")
      (setq-local after-change-functions
                  (list (lambda (_beg _end _len)
                          (signal 'user-error '("neg06-hook-boom")))))
      (goto-char (point-max))
      (condition-case err
          (insert "!")
        (user-error
         (setq hook-err-sym (car err))))
      (setq hook-reset-on-error (null after-change-functions))
      (insert " OK")
      (setq recovery-text (buffer-string)))
    (let* ((default-hook-ok (and (= hook-calls-default 1)
                                 (string= hook-text-default "helloX[h]")))
           (reent-ok (and (equal hook-reent-events '(0 1))
                          (string= hook-reent-text "base!+")))
           (recovered (and (eq hook-err-sym 'user-error)
                           hook-reset-on-error
                           (string= recovery-text "safe! OK")))
           (passed (and marker-ok default-hook-ok reent-ok recovered)))
      (list
       (cons 'passed (neg--bool passed))
       (cons 'contract
             (list
              (cons 'narrow_bounds_ok (neg--bool narrow-bounds-ok))
              (cons 'marker_positions marker-positions)
              (cons 'widened_text widened-text)
              (cons 'default_hook_calls hook-calls-default)
              (cons 'default_hook_text hook-text-default)
              (cons 'reentrant_hook_depths hook-reent-events)
              (cons 'reentrant_hook_text hook-reent-text)
              (cons 'hook_err_sym (if hook-err-sym (symbol-name hook-err-sym) :null))
              (cons 'hook_reset_on_error (neg--bool hook-reset-on-error))
              (cons 'recovery_text recovery-text)
              (cons 'post_fault_recovered (neg--bool recovered))))))))

;; Probe 7: custom file-name-handler-alist + dynamic binding + quit-flag/with-local-quit/inhibit-quit
(defun neg-07-vfs-and-quit ()
  (let ((vfs-exists-ok nil)
        (vfs-missing-nil nil)
        (vfs-expanded nil)
        (vfs-content nil)
        (vfs-ops nil)
        (vfs-restored nil)
        (vfs-ops-unchanged nil)
        (inhibited-result 'not-run)
        (inhibited-iters 0)
        (inhibited-flag-deferred nil)
        (inhibited-work-val nil)
        (deferred-quit-fired nil)
        (direct-iters 0)
        (direct-quit-propagated nil)
        (recovered nil))
    ;; Sub-probe 7a: custom file-name-handler-alist with dynamic binding & unwind-protect verification.
    (let ((orig-alist file-name-handler-alist)
          (ops-count-after 0))
      (setq neg07--ops nil)
      (unwind-protect
          (let ((file-name-handler-alist
                 (cons '("\\\\`/isotope-vfs:" . neg07-vfs-handler)
                       file-name-handler-alist)))
            (setq vfs-exists-ok (file-exists-p "/isotope-vfs:/ok"))
            (setq vfs-missing-nil (not (file-exists-p "/isotope-vfs:/missing")))
            (setq vfs-expanded (expand-file-name "ok" "/isotope-vfs:/"))
            (setq vfs-content
                  (with-temp-buffer
                    (insert-file-contents "/isotope-vfs:/ok")
                    (buffer-string))))
        (setq vfs-restored (equal file-name-handler-alist orig-alist))
        (setq vfs-ops (nreverse neg07--ops))
        (setq ops-count-after (length neg07--ops)))
      (let ((post-exists (file-exists-p "/isotope-vfs:/ok")))
        (setq vfs-ops-unchanged (and (not post-exists) (= (length neg07--ops) ops-count-after)))))
    ;; Sub-probe 7b-1: with-local-quit inside inhibit-quit=t returns nil and defers quit-flag until exit.
    (condition-case nil
        (progn
          (let ((inhibit-quit t))
            (setq quit-flag nil)
            (setq inhibited-result
                  (with-local-quit
                    (while (< inhibited-iters 50000)
                      (setq inhibited-iters (1+ inhibited-iters))
                      (when (= inhibited-iters 500)
                        (setq quit-flag t)))
                    'completed))
            (setq inhibited-flag-deferred (not (null quit-flag)))
            (setq inhibited-work-val (+ 20 22)))
          (let ((guard 0))
            (while (< guard 10)
              (setq guard (1+ guard))
              (eval '(ignore nil) t))))
      (quit (setq deferred-quit-fired t)))
    (setq quit-flag nil)
    ;; Sub-probe 7b-2: with-local-quit with inhibit-quit=nil interrupts mid-loop and re-signals quit.
    (let ((inhibit-quit nil))
      (condition-case nil
          (with-local-quit
            (while (< direct-iters 50000)
              (setq direct-iters (1+ direct-iters))
              (when (= direct-iters 250)
                (setq quit-flag t))))
        (quit (setq direct-quit-propagated t))))
    (setq quit-flag nil)
    ;; Recovery: clean quit state, arithmetic, and buffer edit succeed.
    (setq recovered
          (and (null quit-flag)
               (null inhibit-quit)
               (= (+ 40 2) 42)
               (with-temp-buffer
                 (insert "quit-recovered")
                 (string= (buffer-string) "quit-recovered"))))
    (let* ((vfs-ok (and vfs-exists-ok
                        vfs-missing-nil
                        (string= vfs-expanded "/isotope-vfs:/ok")
                        (string= vfs-content "VFS-CONTENT-42")
                        (member "file-exists-p" vfs-ops)
                        (member "expand-file-name" vfs-ops)
                        (member "insert-file-contents" vfs-ops)
                        vfs-restored
                        vfs-ops-unchanged))
           (quit-ok (and (null inhibited-result)
                         (> inhibited-iters 0)
                         (< inhibited-iters 50000)
                         inhibited-flag-deferred
                         (equal inhibited-work-val 42)
                         deferred-quit-fired
                         (> direct-iters 0)
                         (< direct-iters 50000)
                         direct-quit-propagated))
           (passed (and vfs-ok quit-ok recovered)))
      (list
       (cons 'passed (neg--bool passed))
       (cons 'contract
             (list
              (cons 'vfs_exists_ok (neg--bool vfs-exists-ok))
              (cons 'vfs_missing_nil (neg--bool vfs-missing-nil))
              (cons 'vfs_expanded vfs-expanded)
              (cons 'vfs_content vfs-content)
              (cons 'vfs_intercepted_ops vfs-ops)
              (cons 'vfs_alist_restored (neg--bool vfs-restored))
              (cons 'vfs_inactive_after_exit (neg--bool vfs-ops-unchanged))
              (cons 'inhibited_return_nil (neg--bool (null inhibited-result)))
              (cons 'inhibited_interrupted_midloop
                    (neg--bool (and (> inhibited-iters 0) (< inhibited-iters 50000))))
              (cons 'inhibited_flag_deferred (neg--bool inhibited-flag-deferred))
              (cons 'inhibited_work_val inhibited-work-val)
              (cons 'deferred_quit_fired (neg--bool deferred-quit-fired))
              (cons 'direct_interrupted_midloop
                    (neg--bool (and (> direct-iters 0) (< direct-iters 50000))))
              (cons 'direct_quit_propagated (neg--bool direct-quit-propagated))
              (cons 'post_fault_recovered (neg--bool recovered))))
       (cons 'details
             (list
              (cons 'inhibited_iters inhibited-iters)
              (cons 'direct_iters direct-iters)))))))

(let ((report
       (list
        (cons 'neg_01_readonly_fs_eacces (neg-01-readonly-fs))
        (cons 'neg_02_raw_non_utf8_bytes (neg-02-raw-non-utf8))
        (cons 'neg_03_sigkill_subprocess_sentinel (neg-03-sigkill-subprocess))
        (cons 'neg_04_recursion_specpdl_overflow (neg-04-recursion-specpdl))
        (cons 'neg_05_corrupt_truncated_elc (neg-05-corrupt-elc))
        (cons 'neg_06_narrow_markers_reentrant_hooks (neg-06-narrow-markers-hooks))
        (cons 'neg_07_file_name_handler_and_quit (neg-07-vfs-and-quit)))))
  (let ((json-null :null)
        (json-false :json-false))
    (princ (concat "@@NEG_RESULT@@" (json-encode report) "\\n"))))
;;; neg_suite_driver.el ends here
"""


def _emacs_version(binary: Path) -> str:
    proc = subprocess.run(
        ["nice", "-n", "19", str(binary), "--version"],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        timeout=15,
        check=False,
    )
    first = proc.stdout.splitlines()[0].strip() if proc.stdout else "unknown"
    return first


def _compile_seed_elc(oracle_bin: Path, work_dir: Path) -> tuple[Path, Path, Path]:
    seed_el = work_dir / "neg05_seed.el"
    seed_el.write_text(SEED_EL, encoding="utf-8")
    proc = subprocess.run(
        ["nice", "-n", "19", str(oracle_bin), "-Q", "--batch", "-f", "batch-byte-compile", str(seed_el)],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
        check=False,
    )
    valid_elc = work_dir / "neg05_seed.elc"
    if proc.returncode != 0 or not valid_elc.exists():
        raise RuntimeError(f"Failed to byte-compile neg05_seed.el (rc={proc.returncode}): {proc.stderr.strip()}")
    raw = valid_elc.read_bytes()
    trunc_len = max(1, int(len(raw) * 0.55))
    trunc_elc = work_dir / "neg05_truncated.elc"
    trunc_elc.write_bytes(raw[:trunc_len])
    garbage_elc = work_dir / "neg05_garbage.elc"
    garbage_elc.write_bytes(b";ELC\x17\x00\x00\x00\xff\xfe\xfdINVALID_BYTECODE_GARBAGE\x00\x01\x02")
    return valid_elc, trunc_elc, garbage_elc


def _parse_probe_payload(stdout: str) -> dict[str, Any]:
    for line in stdout.splitlines():
        if line.startswith(RESULT_PREFIX):
            raw = line[len(RESULT_PREFIX):]
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object in @@NEG_RESULT@@ payload")
            return data
    raise ValueError("Missing @@NEG_RESULT@@ line in Emacs stdout")


def _execute_once(
    binary: Path,
    driver_el: Path,
    valid_elc: Path,
    trunc_elc: Path,
    garbage_elc: Path,
    extra_env: dict[str, str] | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    non_root = os.geteuid() != 0
    with tempfile.TemporaryDirectory(prefix="bloodmacs_neg_") as td:
        root = Path(td)
        ro_dir = root / "ro_dir"
        rw_dir = root / "rw_dir"
        ro_dir.mkdir(mode=0o700)
        rw_dir.mkdir(mode=0o700)
        ro_file = ro_dir / "locked.txt"
        ro_new_file = ro_dir / "cannot_create.txt"
        rw_file = rw_dir / "writable.txt"
        ro_file.write_text("initial\n", encoding="utf-8")
        raw_pure = rw_dir / "raw_pure.bin"
        raw_mixed = rw_dir / "raw_mixed.bin"

        try:
            if non_root:
                os.chmod(ro_file, 0o444)
                os.chmod(ro_dir, 0o555)

            env = os.environ.copy()
            env["NEG_RO_FILE"] = str(ro_file)
            env["NEG_RO_NEW_FILE"] = str(ro_new_file)
            env["NEG_RW_FILE"] = str(rw_file)
            env["NEG_NON_ROOT"] = "1" if non_root else "0"
            env["NEG_RAW_PURE_FILE"] = str(raw_pure)
            env["NEG_RAW_MIXED_FILE"] = str(raw_mixed)
            env["NEG_ELC_VALID"] = str(valid_elc)
            env["NEG_ELC_TRUNC"] = str(trunc_elc)
            env["NEG_ELC_GARBAGE"] = str(garbage_elc)
            if extra_env:
                env.update(extra_env)

            cmd = ["nice", "-n", "19", str(binary), "-Q", "--batch", "-l", str(driver_el)]
            t0 = time.monotonic()
            proc = subprocess.run(
                cmd,
                cwd=str(REPO_ROOT),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
                check=False,
            )
            wall_ms = round((time.monotonic() - t0) * 1000.0, 2)
        finally:
            if ro_dir.exists():
                os.chmod(ro_dir, 0o700)
            if ro_file.exists():
                os.chmod(ro_file, 0o600)

    probes: dict[str, Any] = {}
    parse_error: str | None = None
    if proc.returncode == 0:
        try:
            probes = _parse_probe_payload(proc.stdout)
        except Exception as exc:  # noqa: BLE001
            parse_error = str(exc)

    probes_passed = sum(
        1 for name in EXPECTED_PROBES if isinstance(probes.get(name), dict) and probes[name].get("passed") is True
    )
    return {
        "rc": proc.returncode,
        "wall_ms": wall_ms,
        "parse_error": parse_error,
        "stderr": proc.stderr.strip()[:2000],
        "probes_passed": probes_passed,
        "probes_total": len(EXPECTED_PROBES),
        "passed": proc.returncode == 0 and parse_error is None and probes_passed == len(EXPECTED_PROBES),
        "probes": probes,
    }


def _diff_contracts(run1: dict[str, Any], run2: dict[str, Any]) -> list[dict[str, Any]]:
    diffs: list[dict[str, Any]] = []
    for name in EXPECTED_PROBES:
        c1 = (run1.get("probes", {}).get(name) or {}).get("contract")
        c2 = (run2.get("probes", {}).get(name) or {}).get("contract")
        if c1 != c2:
            diffs.append({"probe": name, "run1": c1, "run2": c2})
    return diffs


def run_suite(
    oracle_bin: Path,
    cov_bin: Path,
    out_json: Path,
    profraw_dir: Path,
    skip_cov: bool = False,
) -> int:
    if not oracle_bin.exists():
        print(f"ERROR: oracle binary not found: {oracle_bin}", file=sys.stderr)
        return 2
    if not skip_cov and not cov_bin.exists():
        print(f"ERROR: coverage binary not found: {cov_bin}", file=sys.stderr)
        return 2

    oracle_ver = _emacs_version(oracle_bin)
    with tempfile.TemporaryDirectory(prefix="bloodmacs_neg_seed_") as seed_td:
        seed_dir = Path(seed_td)
        driver_el = seed_dir / "neg_suite_driver.el"
        driver_el.write_text(DRIVER_EL, encoding="utf-8")
        valid_elc, trunc_elc, garbage_elc = _compile_seed_elc(oracle_bin, seed_dir)

        # Run 1 (fast-fail on non-zero exit).
        run1 = _execute_once(oracle_bin, driver_el, valid_elc, trunc_elc, garbage_elc)
        if run1["rc"] != 0 or run1["parse_error"] is not None:
            report = _build_report(oracle_bin, oracle_ver, cov_bin, run1, None, [], None, skip_cov)
            _write_json(out_json, report)
            print(f"FAIL run1 rc={run1['rc']} parse_error={run1['parse_error']} stderr={run1['stderr']}", file=sys.stderr)
            return 1

        # Run 2 (determinism check).
        run2 = _execute_once(oracle_bin, driver_el, valid_elc, trunc_elc, garbage_elc)
        diffs = _diff_contracts(run1, run2) if run2["rc"] == 0 and run2["parse_error"] is None else [{"probe": "__run2__", "rc": run2["rc"], "parse_error": run2["parse_error"]}]

        # Coverage pass under LLVM-cov instrumented oracle build.
        cov_info: dict[str, Any]
        if skip_cov:
            cov_info = {"ran": False, "skipped": True, "profraw_count": 0, "profraw_files": []}
        else:
            profraw_dir.mkdir(parents=True, exist_ok=True)
            for stale in profraw_dir.glob("negative_*.profraw"):
                stale.unlink()
            prof_pattern = str(profraw_dir / "negative_%p.profraw")
            cov_res = _execute_once(
                cov_bin,
                driver_el,
                valid_elc,
                trunc_elc,
                garbage_elc,
                extra_env={"LLVM_PROFILE_FILE": prof_pattern},
                timeout=120.0,
            )
            prof_files = sorted(
                str(p.relative_to(REPO_ROOT)) if p.is_relative_to(REPO_ROOT) else str(p)
                for p in profraw_dir.glob("negative_*.profraw")
                if p.stat().st_size > 0
            )
            cov_info = {
                "ran": True,
                "rc": cov_res["rc"],
                "wall_ms": cov_res["wall_ms"],
                "passed": cov_res["passed"],
                "probes_passed": cov_res["probes_passed"],
                "profraw_count": len(prof_files),
                "profraw_files": prof_files,
                "stderr": cov_res["stderr"] if not cov_res["passed"] else "",
            }

    report = _build_report(oracle_bin, oracle_ver, cov_bin, run1, run2, diffs, cov_info, skip_cov)
    _write_json(out_json, report)

    status = "PASS" if report["passed"] else "FAIL"
    print(
        f"[{status}] negative suite: {report['probes_passed']}/{report['probes_total']} probes, "
        f"deterministic={report['deterministic']}, cov_profraw={cov_info.get('profraw_count', 0)}"
    )
    if not report["passed"]:
        for name in EXPECTED_PROBES:
            if not (report["probes"].get(name) or {}).get("passed"):
                print(f"  FAIL probe: {name}", file=sys.stderr)
        if diffs:
            print(f"  Determinism diffs: {json.dumps(diffs)}", file=sys.stderr)
        if not skip_cov and (not cov_info.get("passed") or cov_info.get("profraw_count", 0) == 0):
            print(f"  Coverage pass issue: {json.dumps(cov_info)}", file=sys.stderr)
        return 1
    return 0


def _rel(path: Path) -> str:
    return str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path)


def _build_report(
    oracle_bin: Path,
    oracle_ver: str,
    cov_bin: Path,
    run1: dict[str, Any],
    run2: dict[str, Any] | None,
    diffs: list[dict[str, Any]],
    cov_info: dict[str, Any] | None,
    skip_cov: bool,
) -> dict[str, Any]:
    deterministic = bool(run2 is not None and run2["passed"] and len(diffs) == 0)
    cov_ok = True if skip_cov else bool(
        cov_info is not None
        and cov_info.get("ran") is True
        and cov_info.get("rc") == 0
        and cov_info.get("passed") is True
        and cov_info.get("profraw_count", 0) > 0
    )
    all_passed = bool(run1["passed"] and deterministic and cov_ok)
    runs_summary = [
        {
            "run": 1,
            "rc": run1["rc"],
            "wall_ms": run1["wall_ms"],
            "passed": run1["passed"],
            "probes_passed": run1["probes_passed"],
            "parse_error": run1["parse_error"],
        }
    ]
    if run2 is not None:
        runs_summary.append(
            {
                "run": 2,
                "rc": run2["rc"],
                "wall_ms": run2["wall_ms"],
                "passed": run2["passed"],
                "probes_passed": run2["probes_passed"],
                "parse_error": run2["parse_error"],
            }
        )
    return {
        "schema_version": 1,
        "suite": "nonbatch_negative_durability",
        "passed": all_passed,
        "probes_passed": run1["probes_passed"],
        "probes_total": len(EXPECTED_PROBES),
        "deterministic": deterministic,
        "non_root_uid": os.geteuid() != 0,
        "oracle_bin": _rel(oracle_bin),
        "oracle_version": oracle_ver,
        "coverage_bin": _rel(cov_bin),
        "cov_profraw_files": (cov_info or {}).get("profraw_files", []),
        "runs": runs_summary,
        "determinism_diff": diffs,
        "coverage_pass": cov_info or {"ran": False, "profraw_count": 0, "profraw_files": []},
        "probes": run1["probes"],
    }


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def verify_report(out_json: Path, profraw_dir: Path, require_cov: bool = True) -> int:
    errors: list[str] = []
    if not out_json.exists():
        print(f"FAIL: missing report {out_json}", file=sys.stderr)
        return 1
    try:
        data = json.loads(out_json.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL: invalid JSON in {out_json}: {exc}", file=sys.stderr)
        return 1

    if not isinstance(data, dict):
        print(f"FAIL: expected top-level JSON object in {out_json}", file=sys.stderr)
        return 1
    if data.get("passed") is not True:
        errors.append(f"passed={data.get('passed')!r} (expected True)")
    if data.get("probes_passed") != len(EXPECTED_PROBES):
        errors.append(f"probes_passed={data.get('probes_passed')!r} (expected {len(EXPECTED_PROBES)})")
    if data.get("probes_total") != len(EXPECTED_PROBES):
        errors.append(f"probes_total={data.get('probes_total')!r} (expected {len(EXPECTED_PROBES)})")
    if data.get("deterministic") is not True:
        errors.append(f"deterministic={data.get('deterministic')!r} (expected True)")
    if data.get("determinism_diff"):
        errors.append(f"determinism_diff is non-empty: {len(data['determinism_diff'])}")

    probes = data.get("probes")
    if not isinstance(probes, dict):
        errors.append("probes field missing or not an object")
    else:
        for name in EXPECTED_PROBES:
            node = probes.get(name)
            if not isinstance(node, dict):
                errors.append(f"missing probe: {name}")
            elif node.get("passed") is not True:
                errors.append(f"probe failed: {name}")
            elif not isinstance(node.get("contract"), dict):
                errors.append(f"probe missing contract: {name}")

    if require_cov:
        cov = data.get("coverage_pass")
        if not isinstance(cov, dict) or cov.get("ran") is not True or cov.get("passed") is not True:
            errors.append("coverage_pass missing or did not pass")
        raws = sorted(p for p in profraw_dir.glob("negative_*.profraw") if p.stat().st_size > 0) if profraw_dir.exists() else []
        if not raws:
            errors.append(f"no non-empty negative_*.profraw found in {profraw_dir}")

    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1

    print(
        f"[VERIFY PASS] {out_json}: {data['probes_passed']}/{data['probes_total']} probes, "
        f"deterministic=True, cov_profraw={len(data.get('cov_profraw_files', []))}"
    )
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run or verify the 7-probe GNU Emacs 32.0.50 negative & durability suite."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true", help="Run 2x determinism + coverage pass and emit JSON report.")
    mode.add_argument("--verify", action="store_true", help="Verify existing negative suite JSON report.")
    parser.add_argument("--oracle-bin", type=Path, default=DEFAULT_ORACLE_BIN, help="Pinned Oracle Emacs binary.")
    parser.add_argument("--cov-bin", type=Path, default=DEFAULT_COV_BIN, help="LLVM-cov instrumented Oracle Emacs binary.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_JSON, help="Output JSON report path.")
    parser.add_argument("--profraw-dir", type=Path, default=DEFAULT_PROFRAW_DIR, help="Directory for negative_*.profraw outputs.")
    parser.add_argument("--skip-cov", action="store_true", help="Skip the --cov-bin coverage pass.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.run:
        return run_suite(args.oracle_bin, args.cov_bin, args.out, args.profraw_dir, skip_cov=args.skip_cov)
    return verify_report(args.out, args.profraw_dir, require_cov=not args.skip_cov)


if __name__ == "__main__":
    raise SystemExit(main())
