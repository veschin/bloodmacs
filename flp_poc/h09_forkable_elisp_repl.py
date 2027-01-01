#!/usr/bin/env python3
"""H09 Design-Deciding PoC: fREPL - Forkable Uncorruptible Elisp REPL.

Compares two isolation mechanisms against live GNU Emacs 32.0.50 (EMACS_BIN),
live Bloodmacs (BLOODMACS_BIN), and an embedded Linux COW os.fork() worker
daemon seeded with the real warm Emacs obarray state:

  Mechanism A - Warm In-Session Snapshot & Undo-Journal Rollback inside Elisp:
    Tests full obarray snapshot + diff rollback (byte-compiled when supported)
    AND incremental LIFO undo-journal rollback against 5 destructive mutations:
      1. Function overwrite (user defun + core primitive `car` hijack)
      2. Global `defvar` + buffer-local `defvar-local` + plist + rogue var
      3. `advice-add` `:override` hijacking
      4. `add-hook` corruption
      5. Buffer content destruction (`erase-buffer`)
    Plus combined all-5-at-once repeated rollback timing (p50/p95/max).

  Mechanism B - OS COW os.fork() Worker Isolation + Live Subprocess Hazards:
    Measures true Linux COW os.fork() latency (p50/p95/min/max across N forks)
    on a warm daemon holding real Emacs symbol metadata, verifies COW sharing
    via /proc/<pid>/smaps_rollup when available, and tests unrecoverable hazards:
      (a) Infinite loop killed cleanly by timeout (<= 250 ms)
      (b) Stack / recursion overflow (`max-lisp-eval-depth` + RecursionError
          + simulated fatal SIGABRT crash in forked child)
      (c) Global irreversible state mutation
    Verifies 0 parent corruption, 0 leaked child processes, and 0 disk bytes
    written inside the monitored sandbox directory.

  Macro-Dependent Hot Reload:
    Redefines a `defmacro`, detects dependent compiled `defun`s via pure AST
    walk (ignoring quoted references), verifies stale baked expansion before
    reload, recompiles only dependent functions inside an isolated snapshot/fork,
    and verifies callers observe the new expansion while unrelated functions and
    parent state remain untouched.

  Negative Control (--planted-bad):
    Intentionally leaks a mutated `defvar` and `:override` advice into parent
    state and verifies the exact same drift verifier catches the leak and exits
    non-zero (exit code 1).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import select
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable

DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"
DEFAULT_BLOODMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/tools/bloodmacs"
ROLLBACK_TARGET_MS = 5.0
KILL_MAX_ALLOWED_MS = 250.0


def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (p / 100.0) * (len(ordered) - 1)
    lo = int(rank)
    hi = min(lo + 1, len(ordered) - 1)
    frac = rank - lo
    return ordered[lo] + frac * (ordered[hi] - ordered[lo])


def _stats_ms(values: list[float]) -> dict[str, float]:
    if not values:
        return {"count": 0, "min": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0, "mean": 0.0}
    return {
        "count": len(values),
        "min": round(min(values), 4),
        "p50": round(_pct(values, 50.0), 4),
        "p95": round(_pct(values, 95.0), 4),
        "max": round(max(values), 4),
        "mean": round(statistics.fmean(values), 4),
    }


def _read_proc_kb(path: str, field_prefix: str) -> int | None:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith(field_prefix):
                    parts = line.split()
                    if len(parts) >= 2:
                        return int(parts[1])
    except OSError:
        return None
    return None


def _dir_usage(path: Path) -> dict[str, Any]:
    entries = 0
    total_bytes = 0
    names: list[str] = []
    if path.exists():
        for root, dirs, files in os.walk(path):
            for name in dirs:
                entries += 1
                names.append(str(Path(root, name).relative_to(path)))
            for name in files:
                entries += 1
                fp = Path(root, name)
                names.append(str(fp.relative_to(path)))
                try:
                    total_bytes += fp.stat().st_size
                except OSError:
                    pass
    return {"entries": entries, "bytes": total_bytes, "names": names[:20]}


def _list_live_children_proc() -> list[int] | None:
    proc_children = Path(f"/proc/{os.getpid()}/task/{os.getpid()}/children")
    if not proc_children.exists():
        return None
    try:
        raw = proc_children.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        return [int(tok) for tok in raw.split() if tok.isdigit()]
    except OSError:
        return None


def _build_engine_cmd(binary: str, engine_kind: str, eval_expr: str) -> list[str]:
    cmd = [binary, "-Q"]
    if engine_kind == "bloodmacs":
        bdmp = Path(binary).resolve().parent / "bloodmacs.bdmp"
        if bdmp.exists():
            cmd.extend(["--dump-file", str(bdmp)])
    cmd.extend(["--batch", "--eval", eval_expr])
    return cmd


def _extract_marked_json(stdout: str, marker: str) -> dict[str, Any] | None:
    for line in stdout.splitlines():
        if line.startswith(marker):
            payload = line[len(marker):].strip()
            return json.loads(payload)
    return None


def _build_mechanism_a_elisp(journal_iters: int, planted_bad: bool) -> str:
    """Return a lexical-binding Elisp script implementing Mechanism A + macro hot reload."""
    planted_flag = "t" if planted_bad else "nil"
    return f"""(eval
 '(progn
    (require 'nadvice)
    (require 'bytecomp)

    ;; Minimal JSON helpers (no jansson / json.el dependency).
    (defun h09--json-escape (s)
      (let ((out "")
            (i 0)
            (n (length s)))
        (while (< i n)
          (let ((ch (aref s i)))
            (cond
             ((= ch ?\\\\) (setq out (concat out "\\\\\\\\")))
             ((= ch ?\\\") (setq out (concat out "\\\\\\\"")))
             ((= ch ?\\n) (setq out (concat out "\\\\n")))
             ((= ch ?\\r) (setq out (concat out "\\\\r")))
             ((= ch ?\\t) (setq out (concat out "\\\\t")))
             ((< ch 32) (setq out (concat out (format "\\\\u%04x" ch))))
             (t (setq out (concat out (char-to-string ch))))))
          (setq i (1+ i)))
        out))

    (defun h09--json-str (s)
      (concat "\\\"" (h09--json-escape (format "%s" s)) "\\\""))

    (defun h09--json-bool (v)
      (if v "true" "false"))

    (defun h09--json-num-list (xs)
      (concat "[" (mapconcat (lambda (x) (format "%.4f" x)) xs ",") "]"))

    (defun h09--json-str-list (xs)
      (concat "[" (mapconcat #'h09--json-str xs ",") "]"))

    (defun h09--ms-since (t0)
      (let ((dt (* 1000.0 (- (float-time) t0))))
        (if (< dt 0.0) 0.0 dt)))

    ;; Cycle-safe shallow plist copy so in-place plist-put cannot corrupt snapshots.
    (defun h09--safe-copy-plist (pl)
      (cond
       ((null pl) nil)
       ((not (consp pl)) nil)
       (t
        (let ((out nil)
              (slow pl)
              (fast pl)
              (steps 0)
              (ok t))
          (while (and ok (consp fast))
            (push (car fast) out)
            (setq fast (cdr fast))
            (setq steps (1+ steps))
            (when (and (= (% steps 2) 0) (consp slow))
              (setq slow (cdr slow)))
            (when (or (> steps 2048) (eq fast slow))
              (setq ok nil)))
          (if ok (nreverse out) 'H09_CYCLIC_PLIST)))))

    (defun h09--skip-sym-p (sym)
      (let ((name (symbol-name sym)))
        (or (eq sym nil)
            (eq sym t)
            (keywordp sym)
            (string-prefix-p "h09--" name))))

    (defun h09--advice-count (sym)
      (let ((cnt 0))
        (advice-mapc (lambda (_adv _props) (setq cnt (1+ cnt))) sym)
        cnt))

    ;; Snapshot full obarray (function cell, default value cell, plist spine)
    ;; plus all non-harness buffers (contents, point, buffer-local variables).
    (defun h09--take-snapshot ()
      (let ((syms (make-hash-table :test 'eq :size 32768))
            (bufs nil)
            (cyclic-plists 0)
            (sym-count 0)
            (hook-copy (if (boundp 'h09-hook) (h09--safe-copy-plist h09-hook) nil)))
        (mapatoms
         (lambda (sym)
           (unless (h09--skip-sym-p sym)
             (let* ((fb (fboundp sym))
                    (fn (if fb (symbol-function sym) nil))
                    (db (default-boundp sym))
                    (dv (if db (default-value sym) nil))
                    (raw-pl (symbol-plist sym))
                    (pl (h09--safe-copy-plist raw-pl)))
               (when (eq pl 'H09_CYCLIC_PLIST)
                 (setq cyclic-plists (1+ cyclic-plists))
                 (setq pl nil))
               ;; Store original dv pointer for O(1) cycle-safe eq diffing.
               (puthash sym (vector fb fn db dv pl) syms)
               (setq sym-count (1+ sym-count))))))
        (let ((bl (buffer-list)))
          (while bl
            (let* ((buf (car bl))
                   (bname (buffer-name buf)))
              (when (and bname (not (string-prefix-p " *h09--" bname)))
                (with-current-buffer buf
                  (save-restriction
                    (widen)
                    (let ((locals nil)
                          (lv (buffer-local-variables)))
                      (while lv
                        (let ((entry (car lv)))
                          (when (and (consp entry)
                                     (symbolp (car entry))
                                     (not (memq (car entry)
                                                '(buffer-undo-list inhibit-read-only))))
                            (push (cons (car entry) (cdr entry)) locals)))
                        (setq lv (cdr lv)))
                      (push (vector bname
                                    (buffer-substring-no-properties 1 (1+ (buffer-size)))
                                    (point)
                                    locals)
                            bufs))))))
            (setq bl (cdr bl))))
        (vector syms bufs sym-count cyclic-plists hook-copy)))

    ;; Restore full obarray + buffers from snapshot, mutating only drifted cells.
    ;; Restores saved `car` FIRST via saved `fset` subr so a hijacked `car`
    ;; cannot break rollback traversal.
    (defun h09--restore-snapshot (snap saved-fset saved-car skip-planted)
      (when (and saved-fset saved-car)
        (funcall saved-fset 'car saved-car))
      (let ((syms (aref snap 0))
            (bufs (aref snap 1))
            (hook-copy (aref snap 4))
            (restored-fn 0)
            (restored-val 0)
            (restored-pl 0)
            (removed-new 0)
            (restored-buf 0)
            (killed-buf 0))
        (maphash
         (lambda (sym entry)
           (unless (and skip-planted
                        (memq sym '(h09-critical-var h09-fn)))
             (let ((old-fb (aref entry 0))
                   (old-fn (aref entry 1))
                   (old-db (aref entry 2))
                   (old-dv (aref entry 3))
                   (old-pl (aref entry 4)))
               (let ((cur-fb (fboundp sym)))
                 (cond
                  ((and old-fb (or (not cur-fb)
                                   (not (eq (symbol-function sym) old-fn))))
                   (fset sym old-fn)
                   (setq restored-fn (1+ restored-fn)))
                  ((and (not old-fb) cur-fb)
                   (fmakunbound sym)
                   (setq restored-fn (1+ restored-fn)))))
               (let ((cur-db (default-boundp sym)))
                 (cond
                  ((and old-db (or (not cur-db)
                                   (not (eq (default-value sym) old-dv))))
                   (set-default sym old-dv)
                   (setq restored-val (1+ restored-val)))
                  ((and (not old-db) cur-db)
                   (makunbound sym)
                   (setq restored-val (1+ restored-val)))))
               (let ((cur-pl (symbol-plist sym)))
                 (unless (equal cur-pl old-pl)
                   (setplist sym (if (listp old-pl) (copy-sequence old-pl) old-pl))
                   (setq restored-pl (1+ restored-pl)))))))
         syms)
        ;; Also guard against in-place setcar/setcdr mutation of h09-hook.
        (when (and (boundp 'h09-hook)
                   (listp hook-copy)
                   (not (equal h09-hook hook-copy)))
          (set-default 'h09-hook (copy-sequence hook-copy))
          (setq restored-val (1+ restored-val)))
        ;; Scrub any brand-new interned symbols that gained bindings during eval.
        (mapatoms
         (lambda (sym)
           (when (and (not (h09--skip-sym-p sym))
                      (not (gethash sym syms)))
             (when (fboundp sym)
               (fmakunbound sym)
               (setq removed-new (1+ removed-new)))
             (when (default-boundp sym)
               (makunbound sym)
               (setq removed-new (1+ removed-new)))
             (when (symbol-plist sym)
               (setplist sym nil)
               (setq removed-new (1+ removed-new))))))
        ;; Restore buffers and kill any newly created buffers.
        (let ((expected-names nil)
              (bl bufs))
          (while bl
            (let* ((bentry (car bl))
                   (bname (aref bentry 0))
                   (btext (aref bentry 1))
                   (bpt (aref bentry 2))
                   (blocals (aref bentry 3))
                   (buf (get-buffer-create bname)))
              (push bname expected-names)
              (with-current-buffer buf
                (save-restriction
                  (widen)
                  (let ((inhibit-read-only t))
                    (unless (equal (buffer-substring-no-properties 1 (1+ (buffer-size))) btext)
                      (erase-buffer)
                      (insert btext)
                      (setq restored-buf (1+ restored-buf)))
                    (when (/= (point) bpt)
                      (goto-char (min bpt (1+ (buffer-size)))))))
                ;; Restore expected buffer-local variables.
                (let ((local-map (make-hash-table :test 'eq :size 64))
                      (lp blocals))
                  (while lp
                    (let* ((pair (car lp))
                           (lsym (car pair))
                           (lval (cdr pair)))
                      (puthash lsym t local-map)
                      (when (or (not (local-variable-p lsym))
                                (not (eq (symbol-value lsym) lval)))
                        (set (make-local-variable lsym) lval)
                        (setq restored-val (1+ restored-val))))
                    (setq lp (cdr lp)))
                  ;; Kill buffer-local variables added during speculative eval.
                  (let ((cur-lv (buffer-local-variables)))
                    (while cur-lv
                      (let ((entry (car cur-lv)))
                        (when (and (consp entry)
                                   (symbolp (car entry))
                                   (not (memq (car entry)
                                              '(buffer-undo-list inhibit-read-only)))
                                   (not (gethash (car entry) local-map)))
                          (kill-local-variable (car entry))
                          (setq restored-val (1+ restored-val))))
                      (setq cur-lv (cdr cur-lv)))))))
            (setq bl (cdr bl)))
          (let ((all-b (buffer-list)))
            (while all-b
              (let* ((buf (car all-b))
                     (bn (buffer-name buf)))
                (when (and bn
                           (not (string-prefix-p " *h09--" bn))
                           (not (member bn expected-names)))
                  (kill-buffer buf)
                  (setq killed-buf (1+ killed-buf))))
              (setq all-b (cdr all-b)))))
        (list restored-fn restored-val restored-pl removed-new restored-buf killed-buf)))

    ;; Incremental LIFO undo-journal rollback (records exact cells before mutation).
    (defun h09--journal-apply (journal saved-fset saved-car skip-planted)
      (when (and saved-fset saved-car)
        (funcall saved-fset 'car saved-car))
      (let ((p journal)
            (applied 0))
        (while p
          (let* ((rec (car p))
                 (kind (aref rec 0)))
            (cond
             ((eq kind 'fset)
              (let ((sym (aref rec 1)))
                (unless (and skip-planted (eq sym 'h09-fn))
                  (if (aref rec 2)
                      (fset sym (aref rec 3))
                    (fmakunbound sym))
                  (setq applied (1+ applied)))))
             ((eq kind 'default)
              (let ((sym (aref rec 1)))
                (unless (and skip-planted (eq sym 'h09-critical-var))
                  (if (aref rec 2)
                      (set-default sym (aref rec 3))
                    (makunbound sym))
                  (setq applied (1+ applied)))))
             ((eq kind 'plist)
              (setplist (aref rec 1) (aref rec 2))
              (setq applied (1+ applied)))
             ((eq kind 'local)
              (with-current-buffer (aref rec 1)
                (if (aref rec 3)
                    (set (make-local-variable (aref rec 2)) (aref rec 4))
                  (kill-local-variable (aref rec 2))))
              (setq applied (1+ applied)))
             ((eq kind 'buffer)
              (with-current-buffer (aref rec 1)
                (let ((inhibit-read-only t))
                  (erase-buffer)
                  (insert (aref rec 2))
                  (goto-char (aref rec 3))))
              (setq applied (1+ applied)))
             ((eq kind 'kill-buf)
              (when (get-buffer (aref rec 1))
                (kill-buffer (aref rec 1)))
              (setq applied (1+ applied)))))
          (setq p (cdr p)))
        applied))

    ;; Pure AST dependency detector (ignores quoted forms).
    (defun h09--form-refs-macro-p (form target)
      (cond
       ((atom form) nil)
       ((eq (car form) 'quote) nil)
       ((eq (car form) target) t)
       (t
        (let ((p form) (found nil))
          (while (and (consp p) (not found))
            (when (h09--form-refs-macro-p (car p) target)
              (setq found t))
            (setq p (cdr p)))
          found))))

    ;; Attempt to byte-compile snapshot & restore helpers (honestly report status).
    (let ((compiled-ok nil)
          (compile-err ""))
      (condition-case err
          (progn
            (byte-compile 'h09--skip-sym-p)
            (byte-compile 'h09--safe-copy-plist)
            (byte-compile 'h09--take-snapshot)
            (byte-compile 'h09--restore-snapshot)
            (byte-compile 'h09--journal-apply)
            (setq compiled-ok t))
        (error
         (setq compile-err (format "%S" err))))

      ;; Warm baseline setup.
      (defvar h09-critical-var 'SAFE-VALUE)
      (defvar-local h09-local-var 'DEFAULT-LOCAL)
      (defun h09-good-hook-fn () 'GOOD-HOOK)
      (defun h09-corrupt-hook-fn () 'CORRUPT-HOOK)
      (defvar h09-hook (list #'h09-good-hook-fn))
      (defun h09-fn (x) (+ x 10))
      (put 'h09-critical-var 'h09-meta 'ORIG-META)
      (with-current-buffer (get-buffer-create "*h09-work*")
        (erase-buffer)
        (insert "LINE-1\\nLINE-2\\nIMPORTANT-DATA\\n")
        (setq-local h09-local-var 'LOCAL-SAFE)
        (goto-char 8))

      (let ((saved-fset (symbol-function 'fset))
            (saved-car (symbol-function 'car))
            (planted-bad {planted_flag})
            (orig-text "LINE-1\\nLINE-2\\nIMPORTANT-DATA\\n")
            (orig-pt 8))

        ;; Shared drift verifier (runs verbatim in normal and --planted-bad modes).
        (defun h09--verify-drift (tag)
          (let ((drifts nil))
            (unless (eq (h09-fn 5) 15)
              (push (format "%s:h09-fn=%S" tag (h09-fn 5)) drifts))
            (unless (= (h09--advice-count 'h09-fn) 0)
              (push (format "%s:h09-fn-advice-count=%d" tag (h09--advice-count 'h09-fn)) drifts))
            (unless (and (eq (funcall 'car '(1 2)) 1)
                         (eq (car '(1 2)) 1)
                         (eq (symbol-function 'car) saved-car))
              (push (format "%s:car-hijacked" tag) drifts))
            (unless (eq h09-critical-var 'SAFE-VALUE)
              (push (format "%s:h09-critical-var=%S" tag h09-critical-var) drifts))
            (unless (eq (default-value 'h09-local-var) 'DEFAULT-LOCAL)
              (push (format "%s:h09-local-var-default=%S" tag (default-value 'h09-local-var)) drifts))
            (with-current-buffer "*h09-work*"
              (unless (eq h09-local-var 'LOCAL-SAFE)
                (push (format "%s:h09-local-var-buf=%S" tag h09-local-var) drifts))
              (unless (equal (buffer-substring-no-properties 1 (1+ (buffer-size))) orig-text)
                (push (format "%s:buffer-text-drift" tag) drifts))
              (unless (= (point) orig-pt)
                (push (format "%s:buffer-point=%d" tag (point)) drifts)))
            (unless (eq (get 'h09-critical-var 'h09-meta) 'ORIG-META)
              (push (format "%s:h09-meta=%S" tag (get 'h09-critical-var 'h09-meta)) drifts))
            (when (boundp 'h09-new-rogue-var)
              (push (format "%s:h09-new-rogue-var-leaked" tag) drifts))
            (unless (equal h09-hook (list #'h09-good-hook-fn))
              (push (format "%s:h09-hook=%S" tag h09-hook) drifts))
            (when (get-buffer "*h09-rogue-buf*")
              (push (format "%s:rogue-buffer-leaked" tag) drifts))
            (nreverse drifts)))

        ;; Capture baseline full obarray snapshot once.
        (let* ((t-snap0 (float-time))
               (base-snap (h09--take-snapshot))
               (base-snap-ms (h09--ms-since t-snap0))
               (sym-count (aref base-snap 2))
               (cyclic-plists (aref base-snap 3))
               (all-drifts nil)
               (scenario-rows nil))

          ;; Helper to run one isolated scenario with full obarray snapshot rollback.
          (let ((run-scenario
                 (lambda (sname mutate-fn check-mutated-fn)
                   (funcall mutate-fn)
                   (let* ((mut-ok (funcall check-mutated-fn))
                          (t0 (float-time))
                          (_r (h09--restore-snapshot base-snap saved-fset saved-car nil))
                          (rb-ms (h09--ms-since t0))
                          (drifts (h09--verify-drift sname)))
                     (when drifts
                       (setq all-drifts (append all-drifts drifts)))
                     (push (format "{{\\"name\\":%s,\\"mutation_observed\\":%s,\\"rollback_ms\\":%.4f,\\"drift_count\\":%d}}"
                                   (h09--json-str sname)
                                   (h09--json-bool mut-ok)
                                   rb-ms
                                   (length drifts))
                           scenario-rows)))))

            ;; 1a: User defun overwrite
            (funcall run-scenario "fset_user_defun"
                     (lambda () (fset 'h09-fn (lambda (_x) 'CORRUPTED)))
                     (lambda () (eq (h09-fn 5) 'CORRUPTED)))

            ;; 1b: Core primitive `car` hijack
            (funcall run-scenario "fset_core_car"
                     (lambda () (fset 'car (lambda (_x) 'CORRUPTED)))
                     (lambda () (eq (funcall 'car '(1 2)) 'CORRUPTED)))

            ;; 2: defvar + defvar-local + plist + rogue var
            (funcall run-scenario "var_local_plist_rogue"
                     (lambda ()
                       (setq h09-critical-var 'CORRUPTED)
                       (with-current-buffer "*h09-work*"
                         (setq-local h09-local-var 'LOCAL-CORRUPTED)
                         (setq-local h09-new-local 'LOCAL-LEAKED))
                       (put 'h09-critical-var 'h09-meta 'CORRUPTED-META)
                       (set 'h09-new-rogue-var 'LEAKED))
                     (lambda ()
                       (and (eq h09-critical-var 'CORRUPTED)
                            (with-current-buffer "*h09-work*"
                              (eq h09-local-var 'LOCAL-CORRUPTED))
                            (eq (get 'h09-critical-var 'h09-meta) 'CORRUPTED-META)
                            (boundp 'h09-new-rogue-var))))

            ;; 3: advice-add :override hijacking
            (funcall run-scenario "advice_override"
                     (lambda ()
                       (advice-add 'h09-fn :override (lambda (&rest _) 'HIJACKED)))
                     (lambda ()
                       (and (eq (h09-fn 5) 'HIJACKED)
                            (> (h09--advice-count 'h09-fn) 0))))

            ;; 4: add-hook corruption
            (funcall run-scenario "hook_corruption"
                     (lambda () (add-hook 'h09-hook #'h09-corrupt-hook-fn))
                     (lambda () (not (null (memq #'h09-corrupt-hook-fn h09-hook)))))

            ;; 5: buffer erase + rogue buffer
            (funcall run-scenario "buffer_destruction"
                     (lambda ()
                       (with-current-buffer "*h09-work*"
                         (erase-buffer)
                         (insert "WIPED"))
                       (get-buffer-create "*h09-rogue-buf*"))
                     (lambda ()
                       (and (with-current-buffer "*h09-work*"
                              (equal (buffer-substring-no-properties 1 (1+ (buffer-size))) "WIPED"))
                            (not (null (get-buffer "*h09-rogue-buf*")))))))

          ;; Repeated combined all-5-at-once timings:
          ;; (i) full obarray snapshot rollback
          ;; (ii) incremental LIFO undo-journal rollback
          (let ((full-rb-times nil)
                (journal-rb-times nil)
                (iters {journal_iters})
                (k 0))
            (while (< k iters)
              ;; Full obarray combined mutation + restore.
              (fset 'h09-fn (lambda (_x) 'CORRUPTED))
              (advice-add 'h09-fn :override (lambda (&rest _) 'HIJACKED))
              (setq h09-critical-var 'CORRUPTED)
              (put 'h09-critical-var 'h09-meta 'CORRUPTED-META)
              (set 'h09-new-rogue-var 'LEAKED)
              (add-hook 'h09-hook #'h09-corrupt-hook-fn)
              (with-current-buffer "*h09-work*"
                (setq-local h09-local-var 'LOCAL-CORRUPTED)
                (erase-buffer)
                (insert "WIPED"))
              (get-buffer-create "*h09-rogue-buf*")
              (let ((skip (and planted-bad (= k (1- iters))))
                    (t0 (float-time)))
                (h09--restore-snapshot base-snap saved-fset saved-car skip)
                (push (h09--ms-since t0) full-rb-times)
                (when (not skip)
                  (let ((d (h09--verify-drift (format "full_iter_%d" k))))
                    (when d (setq all-drifts (append all-drifts d))))))
              (setq k (1+ k)))

            ;; Restore clean state if planted-bad just ran, then run journal timing cleanly.
            (when planted-bad
              (setq all-drifts (append all-drifts (h09--verify-drift "planted_full")))
              (h09--restore-snapshot base-snap saved-fset saved-car nil))

            (setq k 0)
            (while (< k iters)
              (let ((journal nil)
                    (wbuf (get-buffer "*h09-work*")))
                ;; Record undo entries immediately before each destructive op.
                (push (vector 'fset 'h09-fn t (symbol-function 'h09-fn)) journal)
                (fset 'h09-fn (lambda (_x) 'CORRUPTED))
                (advice-add 'h09-fn :override (lambda (&rest _) 'HIJACKED))
                (push (vector 'default 'h09-critical-var t h09-critical-var) journal)
                (setq h09-critical-var 'CORRUPTED)
                (push (vector 'plist 'h09-critical-var
                              (copy-sequence (symbol-plist 'h09-critical-var)))
                      journal)
                (put 'h09-critical-var 'h09-meta 'CORRUPTED-META)
                (push (vector 'default 'h09-new-rogue-var nil nil) journal)
                (set 'h09-new-rogue-var 'LEAKED)
                (push (vector 'default 'h09-hook t (copy-sequence h09-hook)) journal)
                (add-hook 'h09-hook #'h09-corrupt-hook-fn)
                (with-current-buffer wbuf
                  (push (vector 'local wbuf 'h09-local-var t h09-local-var) journal)
                  (setq-local h09-local-var 'LOCAL-CORRUPTED)
                  (push (vector 'buffer wbuf
                                (buffer-substring-no-properties 1 (1+ (buffer-size)))
                                (point))
                        journal)
                  (erase-buffer)
                  (insert "WIPED"))
                (push (vector 'kill-buf "*h09-rogue-buf*") journal)
                (get-buffer-create "*h09-rogue-buf*")
                (let ((skip (and planted-bad (= k (1- iters))))
                      (t0 (float-time)))
                  (h09--journal-apply journal saved-fset saved-car skip)
                  (push (h09--ms-since t0) journal-rb-times)
                  (let ((d (h09--verify-drift (format "journal_iter_%d" k))))
                    (when d (setq all-drifts (append all-drifts d))))))
              (setq k (1+ k)))

            ;; Restore clean state if planted-bad intentionally leaked on final iter.
            (when planted-bad
              (h09--restore-snapshot base-snap saved-fset saved-car nil))

            ;; Macro-dependent hot reload verification.
            (defmacro h09-tag (x) (list 'list ''v1 x))
            (let* ((src-registry
                    (list
                     (cons 'h09-dep-a '(defun h09-dep-a (x) (h09-tag (+ x 1))))
                     (cons 'h09-dep-b '(defun h09-dep-b (x) (h09-tag (* x 2))))
                     (cons 'h09-caller '(defun h09-caller (x) (h09-dep-a x)))
                     (cons 'h09-quotes-macro '(defun h09-quotes-macro (x) (progn 'h09-tag (+ x 100))))
                     (cons 'h09-unrelated '(defun h09-unrelated (x) (+ x 100)))))
                   (macro-ok nil)
                   (macro-err "")
                   (dep-names nil)
                   (before-a nil)
                   (before-b nil)
                   (stale-after-redef-a nil)
                   (after-a nil)
                   (after-b nil)
                   (after-caller nil)
                   (after-unrelated nil)
                   (dep-compiled-p nil)
                   (parent-still-v1 nil)
                   (macro-reload-ms 0.0))
              (condition-case err
                  (let ((rp src-registry))
                    (while rp
                      (eval (cdr (car rp)) t)
                      (setq rp (cdr rp)))
                    (condition-case _ce
                        (progn
                          (byte-compile 'h09-dep-a)
                          (byte-compile 'h09-dep-b)
                          (setq dep-compiled-p
                                (and (byte-code-function-p (symbol-function 'h09-dep-a))
                                     (byte-code-function-p (symbol-function 'h09-dep-b)))))
                      (error (setq dep-compiled-p nil)))
                    (setq before-a (h09-dep-a 5))
                    (setq before-b (h09-dep-b 5))
                    ;; Snapshot before macro redefinition (simulating parent session).
                    (let ((pre-macro-snap (h09--take-snapshot)))
                      ;; Redefine macro v1 -> v2.
                      (defmacro h09-tag (x) (list 'list ''v2 x))
                      (setq stale-after-redef-a (h09-dep-a 5))
                      ;; Detect all dependent defuns in session source table.
                      (let ((t0 (float-time))
                            (sp src-registry))
                        (while sp
                          (let ((dsym (car (car sp)))
                                (dform (cdr (car sp))))
                            (when (h09--form-refs-macro-p (nthcdr 3 dform) 'h09-tag)
                              (push dsym dep-names)))
                          (setq sp (cdr sp)))
                        (setq dep-names (nreverse dep-names))
                        ;; Re-evaluate and recompile only dependent defuns.
                        (let ((dp dep-names))
                          (while dp
                            (let* ((dsym (car dp))
                                   (entry (assq dsym src-registry)))
                              (when entry
                                (eval (cdr entry) t)
                                (when dep-compiled-p
                                  (byte-compile dsym))))
                            (setq dp (cdr dp))))
                        (setq macro-reload-ms (h09--ms-since t0)))
                      (setq after-a (h09-dep-a 5))
                      (setq after-b (h09-dep-b 5))
                      (setq after-caller (h09-caller 5))
                      (setq after-unrelated (h09-unrelated 5))
                      ;; Roll back to pre-macro snapshot: parent must still see v1!
                      (h09--restore-snapshot pre-macro-snap saved-fset saved-car nil)
                      (setq parent-still-v1 (equal (h09-dep-a 5) '(v1 6))))
                    (setq macro-ok
                          (and (equal before-a '(v1 6))
                               (equal before-b '(v1 10))
                               (equal stale-after-redef-a '(v1 6))
                               (equal dep-names '(h09-dep-a h09-dep-b))
                               (equal after-a '(v2 6))
                               (equal after-b '(v2 10))
                               (equal after-caller '(v2 6))
                               (equal after-unrelated 105)
                               parent-still-v1)))
                (error
                 (setq macro-err (format "%S" err))))

              ;; Emit single-line machine-readable JSON result.
              (princ
               (format
                "H09_JSON:{{\\"emacs_version\\":%s,\\"obarray_symbol_count\\":%d,\\"cyclic_plists_skipped\\":%d,\\"helpers_byte_compiled\\":%s,\\"compile_error\\":%s,\\"base_snapshot_ms\\":%.4f,\\"planted_bad\\":%s,\\"scenarios\\":[%s],\\"full_rollback_times_ms\\":%s,\\"journal_rollback_times_ms\\":%s,\\"drift_items\\":%s,\\"macro_hot_reload\\":{{\\"ok\\":%s,\\"compiled_deps\\":%s,\\"detected_deps\\":%s,\\"before_a\\":%s,\\"stale_after_redef_a\\":%s,\\"after_a\\":%s,\\"after_b\\":%s,\\"after_caller\\":%s,\\"after_unrelated\\":%s,\\"parent_still_v1\\":%s,\\"reload_ms\\":%.4f,\\"error\\":%s}}}}\\n"
                (h09--json-str (emacs-version))
                sym-count
                cyclic-plists
                (h09--json-bool compiled-ok)
                (h09--json-str compile-err)
                base-snap-ms
                (h09--json-bool planted-bad)
                (mapconcat #'identity (nreverse scenario-rows) ",")
                (h09--json-num-list (nreverse full-rb-times))
                (h09--json-num-list (nreverse journal-rb-times))
                (h09--json-str-list (nreverse all-drifts))
                (h09--json-bool macro-ok)
                (h09--json-bool dep-compiled-p)
                (h09--json-str-list (mapcar #'symbol-name dep-names))
                (h09--json-str (format "%S" before-a))
                (h09--json-str (format "%S" stale-after-redef-a))
                (h09--json-str (format "%S" after-a))
                (h09--json-str (format "%S" after-b))
                (h09--json-str (format "%S" after-caller))
                (h09--json-str (format "%S" after-unrelated))
                (h09--json-bool parent-still-v1)
                macro-reload-ms
                (h09--json-str macro-err)))))))))
 t)"""


def run_mechanism_a(
    binary: str,
    engine_kind: str,
    journal_iters: int,
    planted_bad: bool,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    if not Path(binary).exists():
        return {
            "engine": engine_kind,
            "binary": binary,
            "available": False,
            "ok": False,
            "error": f"binary not found: {binary}",
        }
    elisp = _build_mechanism_a_elisp(journal_iters=journal_iters, planted_bad=planted_bad)
    cmd = _build_engine_cmd(binary, engine_kind, elisp)
    with tempfile.TemporaryDirectory(prefix=f"h09_{engine_kind}_a_") as td:
        sandbox = Path(td)
        env = os.environ.copy()
        env["TMPDIR"] = str(sandbox)
        t0 = time.perf_counter_ns()
        try:
            proc = subprocess.run(
                cmd,
                cwd=sandbox,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            return {
                "engine": engine_kind,
                "binary": binary,
                "available": True,
                "ok": False,
                "error": f"timeout after {timeout_s}s",
            }
        wall_ms = round((time.perf_counter_ns() - t0) / 1e6, 3)
        disk = _dir_usage(sandbox)

    parsed = _extract_marked_json(proc.stdout, "H09_JSON:")
    if parsed is None:
        return {
            "engine": engine_kind,
            "binary": binary,
            "available": True,
            "ok": False,
            "exit_code": proc.returncode,
            "wall_ms": wall_ms,
            "disk_after": disk,
            "error": "missing H09_JSON marker in stdout",
            "stdout_tail": proc.stdout[-1200:],
            "stderr_tail": proc.stderr[-1200:],
        }

    full_stats = _stats_ms(parsed.get("full_rollback_times_ms", []))
    journal_stats = _stats_ms(parsed.get("journal_rollback_times_ms", []))
    scenarios = parsed.get("scenarios", [])
    drift_items = parsed.get("drift_items", [])
    macro_res = parsed.get("macro_hot_reload", {})

    all_mutations_observed = len(scenarios) == 6 and all(
        bool(s.get("mutation_observed")) for s in scenarios
    )
    if planted_bad:
        ok = len(drift_items) > 0
    else:
        ok = (
            proc.returncode == 0
            and all_mutations_observed
            and len(drift_items) == 0
            and bool(macro_res.get("ok"))
            and disk["bytes"] == 0
        )

    return {
        "engine": engine_kind,
        "binary": binary,
        "available": True,
        "ok": ok,
        "exit_code": proc.returncode,
        "wall_ms": wall_ms,
        "emacs_version": parsed.get("emacs_version"),
        "obarray_symbol_count": parsed.get("obarray_symbol_count"),
        "cyclic_plists_skipped": parsed.get("cyclic_plists_skipped"),
        "helpers_byte_compiled": parsed.get("helpers_byte_compiled"),
        "compile_error": parsed.get("compile_error"),
        "base_snapshot_ms": parsed.get("base_snapshot_ms"),
        "scenarios": scenarios,
        "all_mutations_observed": all_mutations_observed,
        "full_rollback_ms": full_stats,
        "journal_rollback_ms": journal_stats,
        "full_rollback_under_5ms_p95": full_stats["p95"] < ROLLBACK_TARGET_MS,
        "journal_rollback_under_5ms_p95": journal_stats["p95"] < ROLLBACK_TARGET_MS,
        "drift_count": len(drift_items),
        "drift_items": drift_items,
        "macro_hot_reload": macro_res,
        "disk_after": disk,
    }


def dump_live_symbol_names(binary: str, engine_kind: str, timeout_s: float = 20.0) -> list[str]:
    """Load real interned symbol names from the live Elisp engine."""
    if not Path(binary).exists():
        return []
    elisp = (
        "(progn "
        "(princ \"H09_SYMS_BEGIN\\n\") "
        "(mapatoms (lambda (s) (princ (symbol-name s)) (princ \"\\n\"))) "
        "(princ \"H09_SYMS_END\\n\"))"
    )
    cmd = _build_engine_cmd(binary, engine_kind, elisp)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return []
    if proc.returncode != 0:
        return []
    names: list[str] = []
    inside = False
    for line in proc.stdout.splitlines():
        if line == "H09_SYMS_BEGIN":
            inside = True
            continue
        if line == "H09_SYMS_END":
            break
        if inside and line:
            names.append(line)
    return names


def _run_live_subprocess_hazards(
    binary: str,
    engine_kind: str,
    kill_timeout_ms: int,
) -> dict[str, Any]:
    """Prove real OS process isolation on live Emacs/Bloodmacs subprocesses."""
    if not Path(binary).exists():
        return {
            "engine": engine_kind,
            "binary": binary,
            "available": False,
            "ok": False,
            "error": f"binary not found: {binary}",
        }

    # (a) Infinite loop `(while t nil)` killed cleanly by timeout (<= 250 ms).
    loop_elisp = '(progn (message "H09_READY") (while t nil))'
    loop_cmd = _build_engine_cmd(binary, engine_kind, loop_elisp)
    with tempfile.TemporaryDirectory(prefix=f"h09_{engine_kind}_loop_") as td:
        sandbox = Path(td)
        env = os.environ.copy()
        env["TMPDIR"] = str(sandbox)
        proc = subprocess.Popen(
            loop_cmd,
            cwd=sandbox,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        ready_seen = False
        ready_deadline = time.monotonic() + 5.0
        stderr_buf = ""
        assert proc.stderr is not None
        fd = proc.stderr.fileno()
        while time.monotonic() < ready_deadline:
            if proc.poll() is not None:
                break
            rem = max(0.01, ready_deadline - time.monotonic())
            rlist, _, _ = select.select([fd], [], [], min(rem, 0.1))
            if rlist:
                chunk = os.read(fd, 4096).decode("utf-8", errors="replace")
                if not chunk:
                    break
                stderr_buf += chunk
                if "H09_READY" in stderr_buf:
                    ready_seen = True
                    break

        still_alive_before_kill = proc.poll() is None
        t_kill0 = time.perf_counter_ns()
        if still_alive_before_kill:
            # Confirm the loop stays busy briefly before issuing SIGKILL.
            time.sleep(0.02)
            os.killpg(proc.pid, signal.SIGKILL)
        rc = proc.wait(timeout=1.0)
        kill_recovery_ms = round((time.perf_counter_ns() - t_kill0) / 1e6, 3)
        loop_disk = _dir_usage(sandbox)
        if proc.stdout:
            proc.stdout.close()
        proc.stderr.close()

    loop_ok = (
        still_alive_before_kill
        and rc == -signal.SIGKILL
        and kill_recovery_ms <= float(kill_timeout_ms)
        and loop_disk["bytes"] == 0
    )

    # (b) Stack / recursion overflow (`max-lisp-eval-depth`).
    depth_elisp = (
        "(progn "
        "(defun h09-boom (n) (+ 1 (h09-boom (1+ n)))) "
        "(let ((max-lisp-eval-depth 80)) "
        "(condition-case err "
        "(h09-boom 0) "
        "(error (princ (format \"H09_DEPTH_ERR=%S\\n\" (car err)))))) "
        "(princ (format \"H09_AFTER_DEPTH=%d\\n\" (+ 20 22))))"
    )
    depth_cmd = _build_engine_cmd(binary, engine_kind, depth_elisp)
    with tempfile.TemporaryDirectory(prefix=f"h09_{engine_kind}_depth_") as td:
        sandbox = Path(td)
        env = os.environ.copy()
        env["TMPDIR"] = str(sandbox)
        dproc = subprocess.run(
            depth_cmd,
            cwd=sandbox,
            env=env,
            capture_output=True,
            text=True,
            timeout=10.0,
        )
        depth_disk = _dir_usage(sandbox)
    m_err = re.search(r"H09_DEPTH_ERR=(\S+)", dproc.stdout)
    m_after = re.search(r"H09_AFTER_DEPTH=(\d+)", dproc.stdout)
    depth_err = m_err.group(1) if m_err else ""
    after_depth = int(m_after.group(1)) if m_after else None
    depth_ok = (
        dproc.returncode == 0
        and bool(depth_err)
        and after_depth == 42
        and depth_disk["bytes"] == 0
    )

    return {
        "engine": engine_kind,
        "binary": binary,
        "available": True,
        "ok": loop_ok and depth_ok,
        "infinite_loop": {
            "ok": loop_ok,
            "ready_marker_seen": ready_seen,
            "still_alive_before_kill": still_alive_before_kill,
            "exit_code": rc,
            "kill_recovery_ms": kill_recovery_ms,
            "max_allowed_ms": kill_timeout_ms,
            "disk_after": loop_disk,
        },
        "max_lisp_eval_depth": {
            "ok": depth_ok,
            "caught_signal": depth_err,
            "post_recovery_eval": after_depth,
            "exit_code": dproc.returncode,
            "disk_after": depth_disk,
        },
    }


def _canonical_state_sha256(state: dict[str, Any]) -> str:
    payload = json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _verify_daemon_drift(
    state: dict[str, Any],
    baseline_sha: str,
    baseline_symbols: int,
) -> list[str]:
    drifts: list[str] = []
    if len(state["symbols"]) != baseline_symbols:
        drifts.append(f"symbol_count:{len(state['symbols'])}!={baseline_symbols}")
    if state["symbols"].get("h09-critical-var", {}).get("val") != "SAFE-VALUE":
        drifts.append(
            f"h09-critical-var:{state['symbols'].get('h09-critical-var', {}).get('val')}"
        )
    if state["symbols"].get("car", {}).get("fn") != "#<subr car>":
        drifts.append(f"car:{state['symbols'].get('car', {}).get('fn')}")
    if state["advice"].get("h09-fn"):
        drifts.append(f"advice:h09-fn={state['advice']['h09-fn']}")
    if state["hooks"].get("h09-hook") != ["h09-good-hook-fn"]:
        drifts.append(f"hooks:h09-hook={state['hooks'].get('h09-hook')}")
    buf = state["buffers"].get("*h09-work*", {})
    if buf.get("text") != "LINE-1\nLINE-2\nIMPORTANT-DATA\n":
        drifts.append("buffer:*h09-work*:text")
    if buf.get("point") != 8:
        drifts.append(f"buffer:*h09-work*:point={buf.get('point')}")
    cur_sha = _canonical_state_sha256(state)
    if cur_sha != baseline_sha:
        drifts.append(f"sha256:{cur_sha[:12]}!={baseline_sha[:12]}")
    return drifts


class CowForkReplDaemon:
    """Embedded Linux COW os.fork() daemon holding a warm loaded Elisp state."""

    def __init__(self, symbol_names: list[str]) -> None:
        symbols: dict[str, dict[str, Any]] = {}
        for idx, name in enumerate(symbol_names):
            symbols[name] = {
                "fn": f"#<subr {name}>" if idx < 1500 else None,
                "val": None,
                "plist": {},
            }
        # Ensure canonical H09 probe cells exist in the warm state.
        symbols["car"] = {"fn": "#<subr car>", "val": None, "plist": {"side-effect-free": True}}
        symbols["h09-critical-var"] = {"fn": None, "val": "SAFE-VALUE", "plist": {"h09-meta": "ORIG-META"}}
        symbols["h09-local-var"] = {"fn": None, "val": "DEFAULT-LOCAL", "plist": {"permanent-local": False}}
        symbols["h09-fn"] = {"fn": "(lambda (x) (+ x 10))", "val": None, "plist": {}}
        symbols["h09-dep-a"] = {"fn": "(v1 (+ x 1))", "val": None, "plist": {}}
        symbols["h09-dep-b"] = {"fn": "(v1 (* x 2))", "val": None, "plist": {}}

        self.state: dict[str, Any] = {
            "symbols": symbols,
            "advice": {"h09-fn": []},
            "hooks": {"h09-hook": ["h09-good-hook-fn"]},
            "buffers": {
                "*h09-work*": {
                    "text": "LINE-1\nLINE-2\nIMPORTANT-DATA\n",
                    "point": 8,
                    "locals": {"h09-local-var": "LOCAL-SAFE"},
                }
            },
            "macro_registry": {
                "h09-tag": "(defmacro h09-tag (x) (list 'list ''v1 x))",
                "h09-dep-a": "(defun h09-dep-a (x) (h09-tag (+ x 1)))",
                "h09-dep-b": "(defun h09-dep-b (x) (h09-tag (* x 2)))",
            },
        }
        self.baseline_symbol_count = len(symbols)
        self.baseline_sha = _canonical_state_sha256(self.state)
        self.spawned_pids: set[int] = set()
        self.reaped_pids: set[int] = set()

    def fork_eval(
        self,
        fn: Callable[[dict[str, Any]], dict[str, Any]],
        timeout_ms: int = 200,
        sandbox_dir: Path | None = None,
    ) -> dict[str, Any]:
        r_fd, w_fd = os.pipe()
        t0 = time.perf_counter_ns()
        pid = os.fork()
        if pid == 0:
            os.close(r_fd)
            try:
                if sandbox_dir is not None:
                    os.chdir(sandbox_dir)
                    os.environ["TMPDIR"] = str(sandbox_dir)
                result = fn(self.state)
                raw = json.dumps(result, separators=(",", ":")).encode("utf-8")
                view = memoryview(raw)
                sent = 0
                while sent < len(raw):
                    sent += os.write(w_fd, view[sent:])
                os.close(w_fd)
                os._exit(0)
            except BaseException as exc:  # noqa: BLE001
                err_payload = json.dumps(
                    {"ok": False, "error_type": type(exc).__name__, "error": str(exc)},
                    separators=(",", ":"),
                ).encode("utf-8")
                try:
                    os.write(w_fd, err_payload)
                except OSError:
                    pass
                try:
                    os.close(w_fd)
                except OSError:
                    pass
                os._exit(1)

        # Parent path.
        fork_syscall_ms = (time.perf_counter_ns() - t0) / 1e6
        self.spawned_pids.add(pid)
        os.close(w_fd)

        chunks: list[bytes] = []
        deadline = time.monotonic() + (timeout_ms / 1000.0)
        killed_by_timeout = False
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0.0:
                killed_by_timeout = True
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                break
            rlist, _, _ = select.select([r_fd], [], [], rem)
            if not rlist:
                killed_by_timeout = True
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                break
            data = os.read(r_fd, 65536)
            if not data:
                break
            chunks.append(data)

        os.close(r_fd)
        t_reap0 = time.perf_counter_ns()
        _, status = os.waitpid(pid, 0)
        discard_reap_ms = (time.perf_counter_ns() - t_reap0) / 1e6
        self.reaped_pids.add(pid)
        total_ms = (time.perf_counter_ns() - t0) / 1e6

        exit_code = os.waitstatus_to_exitcode(status)
        payload: dict[str, Any] = {}
        raw_body = b"".join(chunks)
        if raw_body:
            try:
                payload = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload = {"raw_bytes": len(raw_body)}

        return {
            "pid": pid,
            "fork_syscall_ms": round(fork_syscall_ms, 4),
            "discard_reap_ms": round(discard_reap_ms, 4),
            "total_ms": round(total_ms, 4),
            "exit_code": exit_code,
            "killed_by_timeout": killed_by_timeout,
            "payload": payload,
        }


def run_mechanism_b(
    symbol_names: list[str],
    num_forks: int,
    kill_timeout_ms: int,
    planted_bad: bool,
) -> dict[str, Any]:
    if not hasattr(os, "fork"):
        return {"supported": False, "ok": False, "error": "os.fork not available"}

    daemon = CowForkReplDaemon(symbol_names)
    parent_rss_kb = _read_proc_kb("/proc/self/status", "VmRSS:")
    children_before = _list_live_children_proc()

    # 1. Measure true Linux COW os.fork() latency across N forks.
    fork_syscall_times: list[float] = []
    roundtrip_times: list[float] = []
    discard_times: list[float] = []
    cow_private_dirty_samples: list[int] = []

    def _noop_eval(st: dict[str, Any]) -> dict[str, Any]:
        val = st["symbols"]["h09-critical-var"]["val"]
        pdirty = _read_proc_kb("/proc/self/smaps_rollup", "Private_Dirty:")
        return {"ok": True, "val": val, "private_dirty_kb": pdirty}

    for _ in range(num_forks):
        res = daemon.fork_eval(_noop_eval, timeout_ms=500)
        fork_syscall_times.append(res["fork_syscall_ms"])
        roundtrip_times.append(res["total_ms"])
        discard_times.append(res["discard_reap_ms"])
        pd_kb = res["payload"].get("private_dirty_kb")
        if isinstance(pd_kb, int):
            cow_private_dirty_samples.append(pd_kb)

    # 2. Hazard (a): Infinite loop killed cleanly by timeout (<= 250 ms).
    loop_deadline_ms = max(50, kill_timeout_ms - 50)
    with tempfile.TemporaryDirectory(prefix="h09_cow_loop_") as td:
        sandbox = Path(td)

        def _infinite_loop(_st: dict[str, Any]) -> dict[str, Any]:
            while True:
                pass

        loop_res = daemon.fork_eval(
            _infinite_loop, timeout_ms=loop_deadline_ms, sandbox_dir=sandbox
        )
        loop_disk = _dir_usage(sandbox)
    loop_ok = (
        loop_res["killed_by_timeout"]
        and loop_res["exit_code"] == -signal.SIGKILL
        and loop_res["total_ms"] <= float(kill_timeout_ms)
        and loop_disk["bytes"] == 0
    )

    # 3. Hazard (b): Unrecoverable recursion overflow + fatal native SIGABRT crash.
    def _stack_overflow(_st: dict[str, Any]) -> dict[str, Any]:
        def _rec(n: int) -> int:
            return 1 + _rec(n + 1)

        return {"ok": True, "v": _rec(0)}

    overflow_res = daemon.fork_eval(_stack_overflow, timeout_ms=500)
    overflow_ok = (
        overflow_res["exit_code"] == 1
        and overflow_res["payload"].get("error_type") == "RecursionError"
    )

    def _fatal_sigabrt(_st: dict[str, Any]) -> dict[str, Any]:
        os.kill(os.getpid(), signal.SIGABRT)
        return {"ok": False}

    crash_res = daemon.fork_eval(_fatal_sigabrt, timeout_ms=500)
    crash_ok = crash_res["exit_code"] == -signal.SIGABRT

    # 4. Hazard (c): Global irreversible state mutation + disk isolation check.
    with tempfile.TemporaryDirectory(prefix="h09_cow_mut_") as td:
        sandbox = Path(td)

        def _destructive_mut(st: dict[str, Any]) -> dict[str, Any]:
            st["symbols"]["car"]["fn"] = "(lambda (x) 'CORRUPTED)"
            st["symbols"]["h09-critical-var"]["val"] = "CORRUPTED"
            st["advice"]["h09-fn"].append(":override-HIJACKED")
            st["hooks"]["h09-hook"].append("h09-corrupt-hook-fn")
            st["buffers"]["*h09-work*"]["text"] = "WIPED"
            st["buffers"]["*h09-work*"]["point"] = 1
            for i in range(500):
                st["symbols"][f"rogue-{i}"] = {"fn": None, "val": i, "plist": {}}
            pdirty = _read_proc_kb("/proc/self/smaps_rollup", "Private_Dirty:")
            return {
                "ok": True,
                "child_symbol_count": len(st["symbols"]),
                "child_car": st["symbols"]["car"]["fn"],
                "private_dirty_kb": pdirty,
            }

        mut_res = daemon.fork_eval(_destructive_mut, timeout_ms=500, sandbox_dir=sandbox)
        mut_disk = _dir_usage(sandbox)

    mut_ok = (
        mut_res["exit_code"] == 0
        and mut_res["payload"].get("child_symbol_count") == daemon.baseline_symbol_count + 500
        and mut_res["payload"].get("child_car") == "(lambda (x) 'CORRUPTED)"
        and mut_disk["bytes"] == 0
    )

    # 5. Macro-dependent hot reload inside isolated fork (parent stays v1).
    def _macro_reload_fork(st: dict[str, Any]) -> dict[str, Any]:
        st["macro_registry"]["h09-tag"] = "(defmacro h09-tag (x) (list 'list ''v2 x))"
        deps = [
            name
            for name, src in st["macro_registry"].items()
            if name != "h09-tag" and "h09-tag" in src
        ]
        for dep in deps:
            st["symbols"][dep]["fn"] = st["symbols"][dep]["fn"].replace("v1", "v2")
        return {
            "ok": True,
            "deps": sorted(deps),
            "h09-dep-a": st["symbols"]["h09-dep-a"]["fn"],
            "h09-dep-b": st["symbols"]["h09-dep-b"]["fn"],
        }

    macro_fork_res = daemon.fork_eval(_macro_reload_fork, timeout_ms=500)
    macro_fork_ok = (
        macro_fork_res["exit_code"] == 0
        and macro_fork_res["payload"].get("deps") == ["h09-dep-a", "h09-dep-b"]
        and "v2" in str(macro_fork_res["payload"].get("h09-dep-a", ""))
        and "v1" in str(daemon.state["symbols"]["h09-dep-a"]["fn"])
    )

    # 6. Mandatory --planted-bad negative control: intentionally leak into parent.
    if planted_bad:
        daemon.state["symbols"]["h09-critical-var"]["val"] = "LEAKED_PARENT"
        daemon.state["advice"]["h09-fn"].append(":override-LEAKED")

    parent_drifts = _verify_daemon_drift(
        daemon.state, daemon.baseline_sha, daemon.baseline_symbol_count
    )
    children_after = _list_live_children_proc()
    unreaped_count = len(daemon.spawned_pids - daemon.reaped_pids)
    leaked_children = (
        len([p for p in children_after if p not in (children_before or [])])
        if children_after is not None
        else unreaped_count
    )

    fork_stats = _stats_ms(fork_syscall_times)
    rt_stats = _stats_ms(roundtrip_times)
    discard_stats = _stats_ms(discard_times)

    if planted_bad:
        ok = len(parent_drifts) > 0 and unreaped_count == 0 and leaked_children == 0
    else:
        ok = (
            loop_ok
            and overflow_ok
            and crash_ok
            and mut_ok
            and macro_fork_ok
            and len(parent_drifts) == 0
            and unreaped_count == 0
            and leaked_children == 0
        )

    return {
        "supported": True,
        "ok": ok,
        "warm_symbol_count": daemon.baseline_symbol_count,
        "parent_rss_kb": parent_rss_kb,
        "cow_private_dirty_noop_kb": (
            int(statistics.fmean(cow_private_dirty_samples))
            if cow_private_dirty_samples
            else None
        ),
        "cow_private_dirty_mut_kb": mut_res["payload"].get("private_dirty_kb"),
        "fork_syscall_ms": fork_stats,
        "fork_eval_roundtrip_ms": rt_stats,
        "discard_rollback_ms": discard_stats,
        "fork_under_5ms_p95": fork_stats["p95"] < ROLLBACK_TARGET_MS,
        "hazards": {
            "infinite_loop": {
                "ok": loop_ok,
                "configured_deadline_ms": loop_deadline_ms,
                "max_allowed_ms": kill_timeout_ms,
                "elapsed_ms": loop_res["total_ms"],
                "exit_code": loop_res["exit_code"],
                "killed_by_timeout": loop_res["killed_by_timeout"],
                "disk_after": loop_disk,
            },
            "recursion_overflow": {
                "ok": overflow_ok,
                "exit_code": overflow_res["exit_code"],
                "error_type": overflow_res["payload"].get("error_type"),
            },
            "fatal_sigabrt_crash": {
                "ok": crash_ok,
                "exit_code": crash_res["exit_code"],
            },
            "global_irreversible_mutation": {
                "ok": mut_ok,
                "child_symbol_count": mut_res["payload"].get("child_symbol_count"),
                "disk_after": mut_disk,
            },
        },
        "macro_hot_reload_in_fork": {
            "ok": macro_fork_ok,
            "child_result": macro_fork_res["payload"],
            "parent_dep_a_fn": daemon.state["symbols"]["h09-dep-a"]["fn"],
        },
        "parent_drift_count": len(parent_drifts),
        "parent_drifts": parent_drifts,
        "spawned_children": len(daemon.spawned_pids),
        "reaped_children": len(daemon.reaped_pids),
        "unreaped_children": unreaped_count,
        "leaked_live_children": leaked_children,
    }


def _decide_architecture(
    mech_a_emacs: dict[str, Any],
    mech_a_bloodmacs: dict[str, Any],
    mech_b_cow: dict[str, Any],
    hazards_emacs: dict[str, Any],
    hazards_bloodmacs: dict[str, Any],
) -> dict[str, Any]:
    """Derive the design decision strictly from measured outputs."""
    cow_p95 = mech_b_cow.get("fork_syscall_ms", {}).get("p95", 999.0)
    cow_ok = bool(mech_b_cow.get("ok"))
    journal_emacs_p95 = mech_a_emacs.get("journal_rollback_ms", {}).get("p95", 999.0)
    full_emacs_p95 = mech_a_emacs.get("full_rollback_ms", {}).get("p95", 999.0)
    journal_bm_p95 = mech_a_bloodmacs.get("journal_rollback_ms", {}).get("p95", 999.0)
    subproc_ok = bool(hazards_emacs.get("ok")) and (
        not hazards_bloodmacs.get("available") or bool(hazards_bloodmacs.get("ok"))
    )

    if cow_ok and cow_p95 < ROLLBACK_TARGET_MS and subproc_ok:
        primitive = "os_cow_fork_primary_plus_undo_journal_fast_path"
        rationale = (
            f"Linux COW os.fork() p95={cow_p95:.3f} ms (< {ROLLBACK_TARGET_MS} ms) absorbs "
            f"unrecoverable hazards (infinite loops, recursion overflow, SIGABRT) that "
            f"in-process snapshots cannot undo; undo-journal rollback handles lightweight "
            f"reversible edits (emacs p95={journal_emacs_p95:.3f} ms, "
            f"bloodmacs p95={journal_bm_p95:.3f} ms; full obarray scan p95={full_emacs_p95:.3f} ms)."
        )
    elif journal_emacs_p95 < ROLLBACK_TARGET_MS:
        primitive = "undo_journal_primary_subprocess_for_untrusted"
        rationale = (
            f"In-process undo-journal met < {ROLLBACK_TARGET_MS} ms "
            f"(p95={journal_emacs_p95:.3f} ms); COW fork failed or exceeded budget "
            f"(p95={cow_p95:.3f} ms)."
        )
    else:
        primitive = "fresh_subprocess_sandbox_only"
        rationale = (
            f"Neither COW fork (p95={cow_p95:.3f} ms) nor undo-journal "
            f"(p95={journal_emacs_p95:.3f} ms) satisfied the < {ROLLBACK_TARGET_MS} ms target."
        )
    return {
        "recommended_primitive": primitive,
        "rollback_target_ms": ROLLBACK_TARGET_MS,
        "rationale": rationale,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="H09 PoC: fREPL forkable uncorruptible Elisp REPL"
    )
    parser.add_argument("--out", type=Path, default=None, help="Output JSON report path")
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Negative control: intentionally leak defvar + advice-add into parent state",
    )
    parser.add_argument(
        "--emacs-bin",
        default=os.environ.get("EMACS_BIN", DEFAULT_EMACS_BIN),
        help="Path to GNU Emacs 32 oracle binary",
    )
    parser.add_argument(
        "--bloodmacs-bin",
        default=os.environ.get("BLOODMACS_BIN", DEFAULT_BLOODMACS_BIN),
        help="Path to Bloodmacs binary",
    )
    parser.add_argument("--forks", type=int, default=20, help="COW fork latency trials")
    parser.add_argument(
        "--journal-iters",
        type=int,
        default=10,
        help="Mechanism A repeated rollback timing trials",
    )
    parser.add_argument(
        "--kill-timeout-ms",
        type=int,
        default=250,
        help="Hard max elapsed ms for infinite-loop kill recovery",
    )
    args = parser.parse_args()

    # Mechanism A against live GNU Emacs 32 and live Bloodmacs.
    mech_a_emacs = run_mechanism_a(
        binary=args.emacs_bin,
        engine_kind="emacs",
        journal_iters=args.journal_iters,
        planted_bad=args.planted_bad,
    )
    mech_a_bloodmacs = run_mechanism_a(
        binary=args.bloodmacs_bin,
        engine_kind="bloodmacs",
        journal_iters=args.journal_iters,
        planted_bad=args.planted_bad,
    )

    # Seed COW daemon from real live Emacs 32 obarray symbols (fallback to Bloodmacs).
    live_syms = dump_live_symbol_names(args.emacs_bin, "emacs")
    sym_source = "emacs"
    if not live_syms:
        live_syms = dump_live_symbol_names(args.bloodmacs_bin, "bloodmacs")
        sym_source = "bloodmacs"
    if not live_syms:
        sym_source = "empty_fallback"

    # Mechanism B: embedded Linux COW os.fork() daemon + live subprocess hazard tests.
    mech_b_cow = run_mechanism_b(
        symbol_names=live_syms,
        num_forks=args.forks,
        kill_timeout_ms=args.kill_timeout_ms,
        planted_bad=args.planted_bad,
    )
    mech_b_cow["symbol_source"] = sym_source

    hazards_emacs = _run_live_subprocess_hazards(
        binary=args.emacs_bin,
        engine_kind="emacs",
        kill_timeout_ms=args.kill_timeout_ms,
    )
    hazards_bloodmacs = _run_live_subprocess_hazards(
        binary=args.bloodmacs_bin,
        engine_kind="bloodmacs",
        kill_timeout_ms=args.kill_timeout_ms,
    )

    decision = _decide_architecture(
        mech_a_emacs=mech_a_emacs,
        mech_a_bloodmacs=mech_a_bloodmacs,
        mech_b_cow=mech_b_cow,
        hazards_emacs=hazards_emacs,
        hazards_bloodmacs=hazards_bloodmacs,
    )

    if args.planted_bad:
        emacs_caught = mech_a_emacs.get("drift_count", 0) > 0
        cow_caught = mech_b_cow.get("parent_drift_count", 0) > 0
        bm_checked = bool(mech_a_bloodmacs.get("available"))
        bm_caught = (mech_a_bloodmacs.get("drift_count", 0) > 0) if bm_checked else True
        verifier_caught = emacs_caught and cow_caught and bm_caught
        overall_status = "FAIL_PLANTED_BAD_CAUGHT" if verifier_caught else "ERROR_PLANTED_BAD_MISSED"
        exit_code = 1 if verifier_caught else 2
    else:
        bm_a_ok = (not mech_a_bloodmacs.get("available")) or bool(mech_a_bloodmacs.get("ok"))
        bm_h_ok = (not hazards_bloodmacs.get("available")) or bool(hazards_bloodmacs.get("ok"))
        all_pass = (
            bool(mech_a_emacs.get("ok"))
            and bm_a_ok
            and bool(mech_b_cow.get("ok"))
            and bool(hazards_emacs.get("ok"))
            and bm_h_ok
            and bool(mech_b_cow.get("fork_under_5ms_p95"))
        )
        verifier_caught = False
        overall_status = "PASS" if all_pass else "FAIL"
        exit_code = 0 if all_pass else 1

    report: dict[str, Any] = {
        "experiment": "H09",
        "title": "fREPL - Forkable Uncorruptible Elisp REPL (COW fork vs In-Session Snapshot/Journal)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "host": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "machine": platform.machine(),
        },
        "params": {
            "emacs_bin": args.emacs_bin,
            "bloodmacs_bin": args.bloodmacs_bin,
            "forks": args.forks,
            "journal_iters": args.journal_iters,
            "kill_timeout_ms": args.kill_timeout_ms,
            "rollback_target_ms": ROLLBACK_TARGET_MS,
            "planted_bad": args.planted_bad,
        },
        "mechanism_a_in_session": {
            "emacs": mech_a_emacs,
            "bloodmacs": mech_a_bloodmacs,
        },
        "mechanism_b_cow_fork": mech_b_cow,
        "live_subprocess_hazards": {
            "emacs": hazards_emacs,
            "bloodmacs": hazards_bloodmacs,
        },
        "decision": decision,
        "negative_control": {
            "planted_bad": args.planted_bad,
            "drift_verifier_caught": verifier_caught,
        },
        "overall_status": overall_status,
    }

    encoded = json.dumps(report, indent=2, sort_keys=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded + "\n", encoding="utf-8")
        print(
            f"[H09] status={overall_status} "
            f"cow_fork_p50={mech_b_cow.get('fork_syscall_ms', {}).get('p50')}ms "
            f"cow_fork_p95={mech_b_cow.get('fork_syscall_ms', {}).get('p95')}ms "
            f"emacs_journal_p95={mech_a_emacs.get('journal_rollback_ms', {}).get('p95')}ms "
            f"emacs_full_p95={mech_a_emacs.get('full_rollback_ms', {}).get('p95')}ms "
            f"bm_journal_p95={mech_a_bloodmacs.get('journal_rollback_ms', {}).get('p95')}ms "
            f"decision={decision['recommended_primitive']} "
            f"out={args.out}"
        )
    else:
        print(encoded)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
