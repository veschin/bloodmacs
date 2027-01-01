#!/usr/bin/env python3
"""H12 PoC: Two-Layer L3 Path Capture + Pre-Flight EXPLAIN + Live Auto-Degrade.

Implements the design-deciding experiment H12 for Bloodmacs fLP (fREPL):
  - Experiment A: Two-layer L3 path profiling overhead inside live GNU Emacs
    (`EMACS_BIN --batch`):
      * Layer 1: 64 KiB AFL++-style edge bitmap with 8 logarithmic hit buckets.
      * Layer 2: Ball-Larus acyclic path_id + compact Calling Context Encoding
        triggered strictly on edge novelty or error branches (plus always-on
        Ball-Larus + CCT comparison baseline).
      * Verifies 100% capture of rare error branches (0.1% error rate).
  - Experiment B: Pre-flight EXPLAIN dump-cost estimator over a real 10-function
    / 50-checkpoint Elisp call graph parsed from S-expressions (covering linear
    O(1)/O(N), nested-loop O(N^2), unbounded recursion, and dynamic I/O fan-out).
      * Predicts raw, delta+interned, and O(1) streaming sizes for N = 100,
        10,000, and 100,000.
      * Flags unbounded recursion and unknown_fanout BEFORE execution.
      * Automatically chooses Mode A (Raw), Mode B (Delta + Content-Addressed
        Interning), or Mode C (O(1) Streaming path_id + CCT + KLL + Algorithm L).
  - Experiment C: Live Auto-Degrade under hard 16 MiB byte cap across N = 100,
    10,000, and 100,000 with injected cyclic cons cells `#1=(a b . #1#)`, a
    1 MiB buffer payload, and a mid-run 50x fan-out spike.
      * Also verifies real `#1=(a b . #1#)` cycle detection in live EMACS_BIN.
      * Measures exact serialized dump bytes and Linux peak RSS (VmHWM / rusage).
      * Proves live Mode A -> Mode B -> Mode C auto-degradation, hard <= 16 MiB
        plateau, cycle_detected=true without stack overflow, and 100% error
        path retention.
  - Negative Control (`--planted-bad`): Disables both the byte cap/auto-degrade
    and the cycle guard, confirms real RecursionError + > 16 MiB budget breach,
    and exits non-zero.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import os
import random
import resource
import statistics
import subprocess
import sys
import time
from typing import Any

DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"
DEFAULT_BYTE_CAP = 16 * 1024 * 1024  # 16 MiB
AFL_MAP_SIZE = 65536  # 64 KiB
MODE_A = "MODE_A_RAW"
MODE_B = "MODE_B_DELTA_INTERN"
MODE_C = "MODE_C_STREAMING_O1"


def _build_afl_bucket_lut() -> bytes:
    """Return the exact 256-entry AFL++ 8-bucket logarithmic count lookup."""
    lut = bytearray(256)
    lut[1] = 1
    lut[2] = 2
    lut[3] = 4
    for i in range(4, 8):
        lut[i] = 8
    for i in range(8, 16):
        lut[i] = 16
    for i in range(16, 32):
        lut[i] = 32
    for i in range(32, 128):
        lut[i] = 64
    for i in range(128, 256):
        lut[i] = 128
    return bytes(lut)


AFL_BUCKET_LUT = _build_afl_bucket_lut()


def _resolve_emacs_bin(explicit: str | None) -> str:
    candidate = explicit or os.environ.get("EMACS_BIN") or DEFAULT_EMACS_BIN
    if not os.path.isfile(candidate) or not os.access(candidate, os.X_OK):
        raise FileNotFoundError(
            f"EMACS_BIN not executable: {candidate}. Pass --emacs or set EMACS_BIN."
        )
    return candidate


def _extract_marked_json(stdout: str, marker: str) -> dict[str, Any]:
    for line in stdout.splitlines():
        if line.startswith(marker):
            return json.loads(line[len(marker):])
    raise RuntimeError(
        f"Marker {marker!r} not found in Emacs output:\n{stdout[:2000]}"
    )


def _read_proc_rss_bytes() -> dict[str, int]:
    """Read live Linux VmRSS and VmHWM from /proc/self/status with rusage fallback."""
    vm_rss = 0
    vm_hwm = 0
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    vm_rss = int(line.split()[1]) * 1024
                elif line.startswith("VmHWM:"):
                    vm_hwm = int(line.split()[1]) * 1024
    except OSError:
        pass
    ru_maxrss_bytes = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * 1024
    return {
        "vm_rss_bytes": vm_rss,
        "vm_hwm_bytes": max(vm_hwm, ru_maxrss_bytes),
        "rusage_maxrss_bytes": ru_maxrss_bytes,
    }


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Experiment A: Two-Layer L3 Path Profiling Overhead in Live GNU Emacs
# ---------------------------------------------------------------------------

def _build_experiment_a_elisp(iterations: int, runs: int, warmup: int) -> str:
    """Build self-contained Elisp script comparing 4 instrumentation tiers."""
    return r"""
(progn
  (require 'bytecomp)
  (eval
   '(progn
      (defvar h12-iters """ + str(iterations) + r""")
      (defvar h12-runs """ + str(runs) + r""")
      (defvar h12-warmup """ + str(warmup) + r""")
      (defvar h12-bm nil)
      (defvar h12-seen nil)
      (defvar h12-lut nil)
      (defvar h12-prev 0)
      (defvar h12-novel-triggers 0)
      (defvar h12-error-captures 0)
      (defvar h12-error-paths nil)
      (defvar h12-path-counts nil)
      (defvar h12-cct nil)

      (defun h12-make-lut ()
        (let ((lut (make-string 256 0))
              (i 4))
          (aset lut 1 1)
          (aset lut 2 2)
          (aset lut 3 4)
          (while (< i 8) (aset lut i 8) (setq i (1+ i)))
          (while (< i 16) (aset lut i 16) (setq i (1+ i)))
          (while (< i 32) (aset lut i 32) (setq i (1+ i)))
          (while (< i 128) (aset lut i 64) (setq i (1+ i)))
          (while (< i 256) (aset lut i 128) (setq i (1+ i)))
          lut))

      (defun h12-reset-l1 ()
        (setq h12-bm (make-string 65536 0))
        (setq h12-seen (make-string 65536 0))
        (setq h12-prev 0))

      (defun h12-reset-l2 ()
        (h12-reset-l1)
        (setq h12-novel-triggers 0)
        (setq h12-error-captures 0)
        (setq h12-error-paths (make-hash-table :test 'eql))
        (setq h12-path-counts (make-hash-table :test 'eql))
        (setq h12-cct (make-hash-table :test 'eql)))

      (defun h12-count-nonzero (s)
        (let ((i 0) (n 0) (len (length s)))
          (while (< i len)
            (when (> (aref s i) 0)
              (setq n (1+ n)))
            (setq i (1+ i)))
          n))

      ;; Variant 0: Uninstrumented baseline (3-level recursive branching evaluator).
      (defun h12-eval-base (x d)
        (let ((acc 0)
              (br (% x 3))
              (err 0))
          (when (= d 2)
            (let ((m (% x 2000)))
              (cond
               ((= m 777) (setq err 1))
               ((= m 1777) (setq err 2)))))
          (if (= d 0)
              (setq acc (logand (+ (* x 31) err) 65535))
            (progn
              (cond
               ((= br 0) (setq acc (+ acc 11)))
               ((= br 1) (setq acc (+ acc 23)))
               (t (setq acc (+ acc 37))))
              (if (zerop (logand x 1))
                  (setq acc (+ acc 5))
                (setq acc (+ acc 9)))
              (cond
               ((= err 1) (setq acc (+ acc 101)))
               ((= err 2) (setq acc (+ acc 211))))
              (setq acc (logand
                         (+ acc
                            (h12-eval-base (lsh x -1) (1- d))
                            (h12-eval-base (+ x 7) (1- d)))
                         65535))))
          acc))

      ;; Variant 1: Layer 1 only (64 KiB AFL++ edge bitmap, 0 heap allocs).
      (defun h12-eval-l1 (x d)
        (let ((bm h12-bm)
              (prev h12-prev)
              (acc 0)
              (br (% x 3))
              (err 0)
              (idx 0)
              (cnt 0))
          (setq idx (logand (logxor 6699 prev) 65535))
          (setq cnt (aref bm idx))
          (when (< cnt 255) (aset bm idx (1+ cnt)))
          (setq prev 3349)
          (when (= d 2)
            (let ((m (% x 2000)))
              (cond
               ((= m 777) (setq err 1))
               ((= m 1777) (setq err 2)))))
          (if (= d 0)
              (progn
                (setq idx (logand (logxor 11325 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (aset bm idx (1+ cnt)))
                (setq prev 5662)
                (setq acc (logand (+ (* x 31) err) 65535)))
            (progn
              (cond
               ((= br 0)
                (setq idx (logand (logxor 15951 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (aset bm idx (1+ cnt)))
                (setq prev 7975)
                (setq acc (+ acc 11)))
               ((= br 1)
                (setq idx (logand (logxor 20305 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (aset bm idx (1+ cnt)))
                (setq prev 10152)
                (setq acc (+ acc 23)))
               (t
                (setq idx (logand (logxor 20835 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (aset bm idx (1+ cnt)))
                (setq prev 10417)
                (setq acc (+ acc 37))))
              (if (zerop (logand x 1))
                  (progn
                    (setq idx (logand (logxor 25205 prev) 65535))
                    (setq cnt (aref bm idx))
                    (when (< cnt 255) (aset bm idx (1+ cnt)))
                    (setq prev 12602)
                    (setq acc (+ acc 5)))
                (progn
                  (setq idx (logand (logxor 29575 prev) 65535))
                  (setq cnt (aref bm idx))
                  (when (< cnt 255) (aset bm idx (1+ cnt)))
                  (setq prev 14787)
                  (setq acc (+ acc 9))))
              (cond
               ((= err 1)
                (setq idx (logand (logxor 33945 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (aset bm idx (1+ cnt)))
                (setq prev 16972)
                (setq acc (+ acc 101)))
               ((= err 2)
                (setq idx (logand (logxor 38315 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (aset bm idx (1+ cnt)))
                (setq prev 19157)
                (setq acc (+ acc 211))))
              (setq h12-prev prev)
              (setq acc (logand
                         (+ acc
                            (h12-eval-l1 (lsh x -1) (1- d))
                            (h12-eval-l1 (+ x 7) (1- d)))
                         65535))
              (setq prev h12-prev)))
          (setq idx (logand (logxor 42685 prev) 65535))
          (setq cnt (aref bm idx))
          (when (< cnt 255) (aset bm idx (1+ cnt)))
          (setq h12-prev 21342)
          acc))

      ;; Variant 2: Two-layer L1 64 KiB edge bitmap -> L2 Ball-Larus path_id + CCT
      ;; triggered strictly on novel (edge, bucket) transition OR error branch.
      (defun h12-eval-l2 (x d parent)
        (let ((bm h12-bm)
              (seen h12-seen)
              (lut h12-lut)
              (prev h12-prev)
              (acc 0)
              (pid 0)
              (novel nil)
              (br (% x 3))
              (err 0)
              (idx 0)
              (cnt 0)
              (bit 0)
              (ctx 0))
          (setq idx (logand (logxor 6699 prev) 65535))
          (setq cnt (aref bm idx))
          (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
          (setq bit (aref lut cnt))
          (when (zerop (logand (aref seen idx) bit))
            (aset seen idx (logior (aref seen idx) bit))
            (setq novel t))
          (setq prev 3349)
          (when (= d 2)
            (let ((m (% x 2000)))
              (cond
               ((= m 777) (setq err 1))
               ((= m 1777) (setq err 2)))))
          (if (= d 0)
              (progn
                (setq idx (logand (logxor 11325 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
                (setq bit (aref lut cnt))
                (when (zerop (logand (aref seen idx) bit))
                  (aset seen idx (logior (aref seen idx) bit))
                  (setq novel t))
                (setq prev 5662)
                (setq acc (logand (+ (* x 31) err) 65535)))
            (progn
              (cond
               ((= br 0)
                (setq pid 1)
                (setq idx (logand (logxor 15951 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
                (setq bit (aref lut cnt))
                (when (zerop (logand (aref seen idx) bit))
                  (aset seen idx (logior (aref seen idx) bit))
                  (setq novel t))
                (setq prev 7975)
                (setq acc (+ acc 11)))
               ((= br 1)
                (setq pid 2)
                (setq idx (logand (logxor 20305 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
                (setq bit (aref lut cnt))
                (when (zerop (logand (aref seen idx) bit))
                  (aset seen idx (logior (aref seen idx) bit))
                  (setq novel t))
                (setq prev 10152)
                (setq acc (+ acc 23)))
               (t
                (setq pid 3)
                (setq idx (logand (logxor 20835 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
                (setq bit (aref lut cnt))
                (when (zerop (logand (aref seen idx) bit))
                  (aset seen idx (logior (aref seen idx) bit))
                  (setq novel t))
                (setq prev 10417)
                (setq acc (+ acc 37))))
              (if (zerop (logand x 1))
                  (progn
                    (setq idx (logand (logxor 25205 prev) 65535))
                    (setq cnt (aref bm idx))
                    (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
                    (setq bit (aref lut cnt))
                    (when (zerop (logand (aref seen idx) bit))
                      (aset seen idx (logior (aref seen idx) bit))
                      (setq novel t))
                    (setq prev 12602)
                    (setq acc (+ acc 5)))
                (progn
                  (setq pid (+ pid 4))
                  (setq idx (logand (logxor 29575 prev) 65535))
                  (setq cnt (aref bm idx))
                  (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
                  (setq bit (aref lut cnt))
                  (when (zerop (logand (aref seen idx) bit))
                    (aset seen idx (logior (aref seen idx) bit))
                    (setq novel t))
                  (setq prev 14787)
                  (setq acc (+ acc 9))))
              (cond
               ((= err 1)
                (setq pid (+ pid 8))
                (setq idx (logand (logxor 33945 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
                (setq bit (aref lut cnt))
                (when (zerop (logand (aref seen idx) bit))
                  (aset seen idx (logior (aref seen idx) bit))
                  (setq novel t))
                (setq prev 16972)
                (setq acc (+ acc 101)))
               ((= err 2)
                (setq pid (+ pid 16))
                (setq idx (logand (logxor 38315 prev) 65535))
                (setq cnt (aref bm idx))
                (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
                (setq bit (aref lut cnt))
                (when (zerop (logand (aref seen idx) bit))
                  (aset seen idx (logior (aref seen idx) bit))
                  (setq novel t))
                (setq prev 19157)
                (setq acc (+ acc 211))))
              (setq ctx (logior (lsh parent 5) pid))
              (setq h12-prev prev)
              (setq acc (logand
                         (+ acc
                            (h12-eval-l2 (lsh x -1) (1- d) ctx)
                            (h12-eval-l2 (+ x 7) (1- d) ctx))
                         65535))
              (setq prev h12-prev)))
          (setq ctx (logior (lsh parent 5) pid))
          (setq idx (logand (logxor 42685 prev) 65535))
          (setq cnt (aref bm idx))
          (when (< cnt 255) (setq cnt (1+ cnt)) (aset bm idx cnt))
          (setq bit (aref lut cnt))
          (when (zerop (logand (aref seen idx) bit))
            (aset seen idx (logior (aref seen idx) bit))
            (setq novel t))
          (setq h12-prev 21342)
          (when (or novel (> err 0))
            (setq h12-novel-triggers (1+ h12-novel-triggers))
            (puthash pid (1+ (gethash pid h12-path-counts 0)) h12-path-counts)
            (puthash ctx (1+ (gethash ctx h12-cct 0)) h12-cct)
            (when (> err 0)
              (setq h12-error-captures (1+ h12-error-captures))
              (puthash pid (1+ (gethash pid h12-error-paths 0)) h12-error-paths)))
          acc))

      ;; Variant 3: Always-on Ball-Larus path_id + CCT (no L1 novelty gate).
      (defun h12-eval-always (x d parent)
        (let ((acc 0)
              (pid 0)
              (br (% x 3))
              (err 0)
              (ctx 0))
          (when (= d 2)
            (let ((m (% x 2000)))
              (cond
               ((= m 777) (setq err 1))
               ((= m 1777) (setq err 2)))))
          (if (= d 0)
              (setq acc (logand (+ (* x 31) err) 65535))
            (progn
              (cond
               ((= br 0) (setq pid 1) (setq acc (+ acc 11)))
               ((= br 1) (setq pid 2) (setq acc (+ acc 23)))
               (t (setq pid 3) (setq acc (+ acc 37))))
              (if (zerop (logand x 1))
                  (setq acc (+ acc 5))
                (setq pid (+ pid 4) acc (+ acc 9)))
              (cond
               ((= err 1) (setq pid (+ pid 8) acc (+ acc 101)))
               ((= err 2) (setq pid (+ pid 16) acc (+ acc 211))))
              (setq ctx (logior (lsh parent 5) pid))
              (setq acc (logand
                         (+ acc
                            (h12-eval-always (lsh x -1) (1- d) ctx)
                            (h12-eval-always (+ x 7) (1- d) ctx))
                         65535))))
          (setq ctx (logior (lsh parent 5) pid))
          (puthash pid (1+ (gethash pid h12-path-counts 0)) h12-path-counts)
          (puthash ctx (1+ (gethash ctx h12-cct 0)) h12-cct)
          (when (> err 0)
            (setq h12-error-captures (1+ h12-error-captures))
            (puthash pid (1+ (gethash pid h12-error-paths 0)) h12-error-paths))
          acc))

      (defun h12-run-driver (mode n)
        (let ((i 0) (cs 0))
          (cond
           ((eq mode 'base)
            (while (< i n)
              (setq cs (logand (+ cs (h12-eval-base i 2)) 536870911))
              (setq i (1+ i))))
           ((eq mode 'l1)
            (h12-reset-l1)
            (while (< i n)
              (setq cs (logand (+ cs (h12-eval-l1 i 2)) 536870911))
              (setq i (1+ i))))
           ((eq mode 'l2)
            (h12-reset-l2)
            (while (< i n)
              (setq cs (logand (+ cs (h12-eval-l2 i 2 0)) 536870911))
              (setq i (1+ i))))
           ((eq mode 'always)
            (h12-reset-l2)
            (while (< i n)
              (setq cs (logand (+ cs (h12-eval-always i 2 0)) 536870911))
              (setq i (1+ i)))))
          cs))

      (let ((inhibit-message t)
            (byte-compile-warnings nil)
            (byte-compile-verbose nil))
        (byte-compile 'h12-eval-base)
        (byte-compile 'h12-eval-l1)
        (byte-compile 'h12-eval-l2)
        (byte-compile 'h12-eval-always)
        (byte-compile 'h12-run-driver))

      (setq h12-lut (h12-make-lut))

      (defun h12-bench-mode (mode n runs warmup)
        (h12-run-driver mode warmup)
        (let ((times nil) (cs 0) (r 0))
          (while (< r runs)
            (let ((t0 (float-time)))
              (setq cs (h12-run-driver mode n))
              (setq times (cons (* 1000.0 (- (float-time) t0)) times)))
            (setq r (1+ r)))
          (list (nreverse times) cs)))

      (defun h12-fmt-floats (xs)
        (let ((s "") (first t))
          (while xs
            (setq s (concat s (if first "" ",") (format "%.4f" (car xs))))
            (setq first nil)
            (setq xs (cdr xs)))
          (concat "[" s "]")))

      (let* ((rb (h12-bench-mode 'base h12-iters h12-runs h12-warmup))
             (r1 (h12-bench-mode 'l1 h12-iters h12-runs h12-warmup))
             (l1-edges (h12-count-nonzero h12-bm))
             (r2 (h12-bench-mode 'l2 h12-iters h12-runs h12-warmup))
             (l2-edges (h12-count-nonzero h12-bm))
             (l2-novel h12-novel-triggers)
             (l2-paths (hash-table-count h12-path-counts))
             (l2-cct (hash-table-count h12-cct))
             (l2-err-cap h12-error-captures)
             (l2-err-dist (hash-table-count h12-error-paths))
             (ra (h12-bench-mode 'always h12-iters h12-runs h12-warmup))
             (aa-paths (hash-table-count h12-path-counts))
             (aa-cct (hash-table-count h12-cct))
             (aa-err-cap h12-error-captures)
             (aa-err-dist (hash-table-count h12-error-paths)))
        (princ
         (format
          "H12_EXP_A_JSON:{\"emacs_version\":\"%s\",\"iterations\":%d,\"runs\":%d,\"base_ms\":%s,\"base_cs\":%d,\"l1_ms\":%s,\"l1_cs\":%d,\"l1_edges_hit\":%d,\"l2_ms\":%s,\"l2_cs\":%d,\"l2_edges_hit\":%d,\"l2_novel_triggers\":%d,\"l2_unique_paths\":%d,\"l2_cct_nodes\":%d,\"l2_error_captures\":%d,\"l2_distinct_error_paths\":%d,\"always_ms\":%s,\"always_cs\":%d,\"always_unique_paths\":%d,\"always_cct_nodes\":%d,\"always_error_captures\":%d,\"always_distinct_error_paths\":%d}\n"
          (replace-regexp-in-string "[\n\"\\\\]" " " (emacs-version))
          h12-iters
          h12-runs
          (h12-fmt-floats (car rb)) (nth 1 rb)
          (h12-fmt-floats (car r1)) (nth 1 r1) l1-edges
          (h12-fmt-floats (car r2)) (nth 1 r2) l2-edges l2-novel l2-paths l2-cct l2-err-cap l2-err-dist
          (h12-fmt-floats (car ra)) (nth 1 ra) aa-paths aa-cct aa-err-cap aa-err-dist))))
   t))
"""


def run_experiment_a(emacs_bin: str, iterations: int, runs: int) -> dict[str, Any]:
    """Run live GNU Emacs 32 benchmark for Experiment A."""
    warmup = max(200, min(1000, iterations // 20))
    elisp = _build_experiment_a_elisp(iterations=iterations, runs=runs, warmup=warmup)
    proc = subprocess.run(
        [emacs_bin, "-Q", "--batch", "--eval", elisp],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    raw = _extract_marked_json(proc.stdout, "H12_EXP_A_JSON:")
    base_med = statistics.median(raw["base_ms"])
    l1_med = statistics.median(raw["l1_ms"])
    l2_med = statistics.median(raw["l2_ms"])
    always_med = statistics.median(raw["always_ms"])

    expected_errors = sum(1 for x in range(iterations) if (x % 2000) in (777, 1777))
    expected_distinct_err_classes = 2 if expected_errors >= 2 else (1 if expected_errors == 1 else 0)
    checksum_parity = (
        raw["base_cs"] == raw["l1_cs"] == raw["l2_cs"] == raw["always_cs"]
    )
    l2_capture_pct = (
        (100.0 * raw["l2_error_captures"] / expected_errors)
        if expected_errors > 0
        else 100.0
    )
    always_capture_pct = (
        (100.0 * raw["always_error_captures"] / expected_errors)
        if expected_errors > 0
        else 100.0
    )

    def _ovh_pct(val: float) -> float:
        return round(((val / base_med) - 1.0) * 100.0, 2) if base_med > 0 else 0.0

    passed = (
        checksum_parity
        and l2_capture_pct == 100.0
        and raw["l2_distinct_error_paths"] >= expected_distinct_err_classes
        and raw["l2_edges_hit"] > 0
        and raw["l2_unique_paths"] > 0
        and raw["l2_cct_nodes"] > 0
        and raw["l2_novel_triggers"] > 0
    )

    return {
        "name": "Experiment A - Two-Layer L3 Path Profiling Overhead",
        "emacs_bin": emacs_bin,
        "emacs_version": raw["emacs_version"].strip(),
        "bitmap_size_bytes": AFL_MAP_SIZE,
        "iterations": iterations,
        "total_calls_per_run": iterations * 7,
        "runs": runs,
        "warmup": warmup,
        "checksum_parity": checksum_parity,
        "checksums": {
            "baseline": raw["base_cs"],
            "layer1_bitmap": raw["l1_cs"],
            "layer2_two_tier": raw["l2_cs"],
            "always_on_bl_cct": raw["always_cs"],
        },
        "baseline": {
            "median_ms": round(base_med, 4),
            "min_ms": round(min(raw["base_ms"]), 4),
            "max_ms": round(max(raw["base_ms"]), 4),
            "samples_ms": raw["base_ms"],
        },
        "layer1_bitmap": {
            "median_ms": round(l1_med, 4),
            "min_ms": round(min(raw["l1_ms"]), 4),
            "max_ms": round(max(raw["l1_ms"]), 4),
            "overhead_pct": _ovh_pct(l1_med),
            "edges_hit": raw["l1_edges_hit"],
            "samples_ms": raw["l1_ms"],
        },
        "layer2_two_tier": {
            "median_ms": round(l2_med, 4),
            "min_ms": round(min(raw["l2_ms"]), 4),
            "max_ms": round(max(raw["l2_ms"]), 4),
            "overhead_pct": _ovh_pct(l2_med),
            "edges_hit": raw["l2_edges_hit"],
            "novel_triggers": raw["l2_novel_triggers"],
            "unique_path_ids": raw["l2_unique_paths"],
            "cct_nodes": raw["l2_cct_nodes"],
            "samples_ms": raw["l2_ms"],
        },
        "always_on_bl_cct": {
            "median_ms": round(always_med, 4),
            "min_ms": round(min(raw["always_ms"]), 4),
            "max_ms": round(max(raw["always_ms"]), 4),
            "overhead_pct": _ovh_pct(always_med),
            "unique_path_ids": raw["always_unique_paths"],
            "cct_nodes": raw["always_cct_nodes"],
            "samples_ms": raw["always_ms"],
        },
        "rare_error_capture": {
            "expected_errors": expected_errors,
            "error_rate_pct": round(100.0 * expected_errors / iterations, 4),
            "l2_captured_errors": raw["l2_error_captures"],
            "l2_capture_rate_pct": round(l2_capture_pct, 2),
            "l2_distinct_error_paths": raw["l2_distinct_error_paths"],
            "always_captured_errors": raw["always_error_captures"],
            "always_capture_rate_pct": round(always_capture_pct, 2),
            "always_distinct_error_paths": raw["always_distinct_error_paths"],
        },
        "pass": passed,
    }


# ---------------------------------------------------------------------------
# Experiment B: Pre-Flight EXPLAIN Dump Cost Estimator (10 functions / 50 cps)
# ---------------------------------------------------------------------------

EXPLAIN_CALL_GRAPH_ELISP = r"""
;; 10-function / 50-checkpoint Elisp call graph covering:
;;   (a) linear O(1) / O(N) checkpoints (5 functions, 25 checkpoints)
;;   (b) nested-loop O(N^2) and unbounded recursion (3 functions, 15 checkpoints)
;;   (c) dynamic I/O fan-out checkpoints (2 functions, 10 checkpoints)

(defun flp-parse-header (hdr)
  (flp-checkpoint cp-01 160 header)
  (flp-checkpoint cp-02 180 header)
  (flp-checkpoint cp-03 140 header)
  (flp-checkpoint cp-04 160 header)
  (flp-checkpoint cp-05 180 header)
  (flp-validate-fields hdr))

(defun flp-normalize-item (items)
  (flp-checkpoint cp-06 160 header)
  (dolist (it items)
    (flp-checkpoint cp-07 800 item)
    (flp-checkpoint cp-08 750 item)
    (flp-checkpoint cp-09 700 item)
    (flp-validate-fields it))
  (flp-checkpoint cp-10 160 summary))

(defun flp-validate-fields (rec)
  (flp-checkpoint cp-11 220 rec)
  (flp-checkpoint cp-12 200 rec)
  (flp-checkpoint cp-13 210 rec)
  (flp-checkpoint cp-14 190 rec)
  (flp-checkpoint cp-15 200 rec)
  rec)

(defun flp-format-summary (res)
  (flp-checkpoint cp-16 240 summary)
  (flp-checkpoint cp-17 220 summary)
  (flp-checkpoint cp-18 200 summary)
  (flp-checkpoint cp-19 200 summary)
  (flp-checkpoint cp-20 260 summary)
  (flp-emit-metrics res))

(defun flp-emit-metrics (stats)
  (flp-checkpoint cp-21 180 metric)
  (flp-checkpoint cp-22 180 metric)
  (flp-checkpoint cp-23 180 metric)
  (flp-checkpoint cp-24 180 metric)
  (flp-checkpoint cp-25 180 metric)
  stats)

(defun flp-dedupe-pairs (n)
  (flp-checkpoint cp-26 180 header)
  (dotimes (i n)
    (flp-checkpoint cp-27 260 outer)
    (dotimes (j n)
      (flp-checkpoint cp-28 320 pair)
      (flp-checkpoint cp-29 300 pair)))
  (flp-checkpoint cp-30 180 summary))

(defun flp-cross-check (xs ys)
  (flp-checkpoint cp-31 180 header)
  (dolist (x xs)
    (flp-checkpoint cp-32 240 outer)
    (let ((p ys))
      (while p
        (flp-checkpoint cp-33 280 cmp)
        (flp-checkpoint cp-34 260 cmp)
        (setq p (cdr p)))))
  (flp-checkpoint cp-35 180 summary))

(defun flp-walk-tree (node)
  (flp-checkpoint cp-36 220 node)
  (flp-checkpoint cp-37 220 node)
  (when (consp node)
    (flp-checkpoint cp-38 240 branch)
    (flp-walk-tree (car node))
    (flp-checkpoint cp-39 240 branch)
    (flp-walk-tree (cdr node)))
  (flp-checkpoint cp-40 200 exit))

(defun flp-fetch-deps (pkgs)
  (flp-checkpoint cp-41 200 header)
  (dolist (p pkgs)
    (flp-checkpoint cp-42 512 io)
    (call-process "git" nil t nil "status" p)
    (flp-checkpoint cp-43 1024 io)
    (url-retrieve-synchronously p)
    (flp-checkpoint cp-44 640 io))
  (flp-checkpoint cp-45 200 summary))

(defun flp-sync-buffer (buf)
  (flp-checkpoint cp-46 200 header)
  (flp-checkpoint cp-47 4096 buffer)
  (buffer-string)
  (flp-checkpoint cp-48 1024 io)
  (process-lines "find" buf)
  (flp-checkpoint cp-49 512 io)
  (flp-checkpoint cp-50 200 summary))
"""


_LOOP_FORMS = frozenset({"while", "dolist", "dotimes", "cl-loop"})
_IO_FANOUT_PRIMITIVES = frozenset({
    "call-process",
    "start-process",
    "process-lines",
    "url-retrieve-synchronously",
    "url-retrieve",
    "insert-file-contents",
    "buffer-string",
})


def parse_sexp_all(source: str) -> list[Any]:
    """Parse Emacs Lisp source into nested Python lists/atoms."""
    tokens: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        if ch.isspace():
            i += 1
        elif ch == ";":
            while i < n and source[i] != "\n":
                i += 1
        elif ch in "()":
            tokens.append(ch)
            i += 1
        elif ch == "'":
            tokens.append("'")
            i += 1
        elif ch == "#" and i + 1 < n and source[i + 1] == "'":
            tokens.append("#'")
            i += 2
        elif ch == '"':
            j = i + 1
            while j < n:
                if source[j] == "\\":
                    j += 2
                elif source[j] == '"':
                    j += 1
                    break
                else:
                    j += 1
            tokens.append(source[i:j])
            i = j
        else:
            j = i
            while j < n and not source[j].isspace() and source[j] not in "();'\"":
                j += 1
            tokens.append(source[i:j])
            i = j

    pos = 0

    def _read_one() -> Any:
        nonlocal pos
        if pos >= len(tokens):
            raise ValueError("Unexpected EOF while parsing S-expression")
        tok = tokens[pos]
        pos += 1
        if tok == "(":
            items: list[Any] = []
            while pos < len(tokens) and tokens[pos] != ")":
                items.append(_read_one())
            if pos >= len(tokens):
                raise ValueError("Unclosed '(' in S-expression")
            pos += 1
            return items
        if tok == ")":
            raise ValueError("Unexpected ')' in S-expression")
        if tok == "'":
            return ["quote", _read_one()]
        if tok == "#'":
            return ["function", _read_one()]
        if tok.startswith('"') and tok.endswith('"'):
            return {"__str__": tok[1:-1]}
        try:
            return int(tok)
        except ValueError:
            try:
                return float(tok)
            except ValueError:
                return tok

    forms: list[Any] = []
    while pos < len(tokens):
        forms.append(_read_one())
    return forms


class ExplainAnalyzer:
    """Static pre-flight EXPLAIN dump-cost analyzer over parsed Elisp defuns."""

    def __init__(self, source: str, byte_cap: int = DEFAULT_BYTE_CAP) -> None:
        self.byte_cap = byte_cap
        self.forms = parse_sexp_all(source)
        self.functions: dict[str, dict[str, Any]] = {}
        self.checkpoints: list[dict[str, Any]] = []
        self.call_graph: dict[str, set[str]] = {}
        self.recursive_funcs: set[str] = set()
        self.unknown_fanout_funcs: set[str] = set()
        self._analyze()

    def _analyze(self) -> None:
        for form in self.forms:
            if isinstance(form, list) and len(form) >= 4 and form[0] == "defun":
                name = str(form[1])
                self.functions[name] = {
                    "name": name,
                    "checkpoints": [],
                    "calls": set(),
                    "io_primitives": set(),
                    "max_loop_depth": 0,
                    "is_recursive": False,
                    "has_unknown_fanout": False,
                }
                self.call_graph[name] = set()

        for form in self.forms:
            if isinstance(form, list) and len(form) >= 4 and form[0] == "defun":
                fn_name = str(form[1])
                self._walk_expr(fn_name, form[3:], loop_depth=0)

        self._detect_recursion_sccs()
        for fn_name, info in self.functions.items():
            if info["io_primitives"]:
                info["has_unknown_fanout"] = True
                self.unknown_fanout_funcs.add(fn_name)
        for cp in self.checkpoints:
            fn_info = self.functions[cp["fn"]]
            cp["unbounded_recursion"] = fn_info["is_recursive"]
            cp["unknown_fanout"] = fn_info["has_unknown_fanout"]

    def _walk_expr(self, fn_name: str, expr: Any, loop_depth: int) -> None:
        if not isinstance(expr, list) or not expr:
            return
        head = expr[0]
        fn_info = self.functions[fn_name]
        if isinstance(head, str):
            if head == "flp-checkpoint" and len(expr) >= 4:
                cp = {
                    "id": str(expr[1]),
                    "fn": fn_name,
                    "avg_raw_bytes": int(expr[2]),
                    "kind": str(expr[3]),
                    "loop_depth": loop_depth,
                    "unbounded_recursion": False,
                    "unknown_fanout": False,
                }
                self.checkpoints.append(cp)
                fn_info["checkpoints"].append(cp)
                return
            if head in _IO_FANOUT_PRIMITIVES:
                fn_info["io_primitives"].add(head)
            if head in self.functions:
                fn_info["calls"].add(head)
                self.call_graph[fn_name].add(head)
            if head in _LOOP_FORMS:
                next_depth = loop_depth + 1
                fn_info["max_loop_depth"] = max(fn_info["max_loop_depth"], next_depth)
                for sub in expr[1:]:
                    self._walk_expr(fn_name, sub, next_depth)
                return
        for sub in expr:
            self._walk_expr(fn_name, sub, loop_depth)

    def _detect_recursion_sccs(self) -> None:
        """Detect direct and mutual recursion using Tarjan SCC."""
        index = 0
        stack: list[str] = []
        on_stack: set[str] = set()
        indices: dict[str, int] = {}
        lowlinks: dict[str, int] = {}

        def _strongconnect(v: str) -> None:
            nonlocal index
            indices[v] = index
            lowlinks[v] = index
            index += 1
            stack.append(v)
            on_stack.add(v)
            for w in self.call_graph.get(v, ()):
                if w not in indices:
                    _strongconnect(w)
                    lowlinks[v] = min(lowlinks[v], lowlinks[w])
                elif w in on_stack:
                    lowlinks[v] = min(lowlinks[v], indices[w])
            if lowlinks[v] == indices[v]:
                scc: list[str] = []
                while True:
                    w = stack.pop()
                    on_stack.remove(w)
                    scc.append(w)
                    if w == v:
                        break
                if len(scc) > 1 or v in self.call_graph.get(v, ()):
                    for member in scc:
                        self.recursive_funcs.add(member)
                        self.functions[member]["is_recursive"] = True

        for fn_name in sorted(self.functions):
            if fn_name not in indices:
                _strongconnect(fn_name)

    def explain(
        self,
        n: int,
        include_functions: set[str] | None = None,
        intern_ratio: float = 0.22,
    ) -> dict[str, Any]:
        """Compute pre-flight byte estimates and choose Mode A / B / C."""
        active_cps = [
            cp for cp in self.checkpoints
            if include_functions is None or cp["fn"] in include_functions
        ]
        active_fns = {cp["fn"] for cp in active_cps}

        raw_bytes = 0
        mode_b_bytes = 0
        flagged_unbounded = sorted(fn for fn in active_fns if fn in self.recursive_funcs)
        flagged_unknown_fanout = sorted(
            fn for fn in active_fns if fn in self.unknown_fanout_funcs
        )

        complexity_breakdown = {"O(1)": 0, "O(N)": 0, "O(N^2)": 0, "unbounded": 0, "unknown_fanout": 0}
        for cp in active_cps:
            d = cp["loop_depth"]
            hits = n ** d
            if cp["unbounded_recursion"]:
                complexity_breakdown["unbounded"] += 1
                # Conservative pre-flight lower bound for recursive traversal.
                hits = max(hits, n)
            elif cp["unknown_fanout"]:
                complexity_breakdown["unknown_fanout"] += 1
                hits = max(hits, n)
            elif d == 0:
                complexity_breakdown["O(1)"] += 1
            elif d == 1:
                complexity_breakdown["O(N)"] += 1
            else:
                complexity_breakdown["O(N^2)"] += 1

            cp_raw = hits * cp["avg_raw_bytes"]
            raw_bytes += cp_raw
            if cp["kind"] in ("buffer", "io"):
                # Mode B replaces large external payloads with content-addressed refs.
                mode_b_bytes += hits * 96
            else:
                mode_b_bytes += int(math.ceil(cp_raw * intern_ratio))

        # Mode B fixed intern-table overhead.
        mode_b_bytes += len(active_fns) * 512 + len(active_cps) * 128

        # Mode C O(1) streaming bound:
        # 64 KiB edge bitmap + bounded path/CCT tables + KLL + stratified Algorithm L.
        mode_c_estimate = (
            AFL_MAP_SIZE  # 64 KiB edge bitmap
            + 4096 * 24   # bounded path_id table
            + 4096 * 28   # bounded CCT table
            + 8192        # KLL quantile sketch
            + 128 * 8 * 256  # stratified Algorithm L (128 strata x k=8 x <=256 B)
            + 512 * 384   # pinned error ledger
        )

        reasons: list[str] = []
        if flagged_unbounded:
            reasons.append(f"unbounded_recursion:{','.join(flagged_unbounded)}")
        if flagged_unknown_fanout:
            reasons.append(f"unknown_fanout:{','.join(flagged_unknown_fanout)}")

        if flagged_unbounded or flagged_unknown_fanout:
            selected_mode = MODE_C
        elif raw_bytes <= self.byte_cap:
            selected_mode = MODE_A
            reasons.append("raw_fits_under_byte_cap")
        elif mode_b_bytes <= self.byte_cap:
            selected_mode = MODE_B
            reasons.append("delta_intern_fits_under_byte_cap")
        else:
            selected_mode = MODE_C
            reasons.append("mode_b_exceeds_byte_cap")

        return {
            "n": n,
            "byte_cap": self.byte_cap,
            "functions_in_scope": len(active_fns),
            "checkpoints_in_scope": len(active_cps),
            "complexity_breakdown": complexity_breakdown,
            "predicted_raw_bytes": raw_bytes,
            "predicted_mode_b_bytes": mode_b_bytes,
            "predicted_mode_c_bytes": mode_c_estimate,
            "flags": {
                "unbounded_recursion": bool(flagged_unbounded),
                "unbounded_functions": flagged_unbounded,
                "unknown_fanout": bool(flagged_unknown_fanout),
                "unknown_fanout_functions": flagged_unknown_fanout,
            },
            "selected_mode": selected_mode,
            "selection_reasons": reasons,
        }


def run_experiment_b(byte_cap: int) -> dict[str, Any]:
    """Verify EXPLAIN pre-flight sizing and mode selection across all 3 modes."""
    analyzer = ExplainAnalyzer(EXPLAIN_CALL_GRAPH_ELISP, byte_cap=byte_cap)
    num_fns = len(analyzer.functions)
    num_cps = len(analyzer.checkpoints)

    full_estimates = [analyzer.explain(n) for n in (100, 10_000, 100_000)]

    # Exercise linear-only slice to verify automatic Mode A / Mode B / Mode C selection.
    linear_fns = {
        "flp-parse-header",
        "flp-normalize-item",
        "flp-validate-fields",
        "flp-format-summary",
        "flp-emit-metrics",
    }
    linear_mode_a = analyzer.explain(100, include_functions=linear_fns)
    linear_mode_b = analyzer.explain(10_000, include_functions=linear_fns)
    linear_mode_c = analyzer.explain(100_000, include_functions=linear_fns)

    flags_ok = all(
        est["flags"]["unbounded_recursion"] and est["flags"]["unknown_fanout"]
        for est in full_estimates
    )
    modes_ok = (
        linear_mode_a["selected_mode"] == MODE_A
        and linear_mode_b["selected_mode"] == MODE_B
        and linear_mode_c["selected_mode"] == MODE_C
        and all(est["selected_mode"] == MODE_C for est in full_estimates)
    )
    passed = (num_fns == 10) and (num_cps == 50) and flags_ok and modes_ok

    return {
        "name": "Experiment B - Pre-Flight EXPLAIN Dump Cost Estimator",
        "num_functions": num_fns,
        "num_checkpoints": num_cps,
        "byte_cap_bytes": byte_cap,
        "full_graph_estimates": full_estimates,
        "linear_slice_mode_progression": {
            "n_100": linear_mode_a,
            "n_10000": linear_mode_b,
            "n_100000": linear_mode_c,
        },
        "all_flags_detected_preflight": flags_ok,
        "all_three_modes_exercised": modes_ok,
        "pass": passed,
    }


# ---------------------------------------------------------------------------
# Experiment C: Live Auto-Degrade + Hard 16 MiB Cap + Cyclic Cons & 1 MiB Buf
# ---------------------------------------------------------------------------

class ConsCell:
    """Mutable cons cell supporting genuine cycles like `#1=(a b . #1#)`."""

    __slots__ = ("car", "cdr")

    def __init__(self, car: Any, cdr: Any = None) -> None:
        self.car = car
        self.cdr = cdr


class BufferPayload:
    """Simulated Emacs buffer payload (e.g. 1 MiB live buffer contents)."""

    __slots__ = ("name", "data")

    def __init__(self, name: str, data: bytes) -> None:
        self.name = name
        self.data = data


def make_cyclic_cons_pair() -> ConsCell:
    """Create genuine cyclic cons cell `#1=(a b . #1#)`."""
    head = ConsCell("a", None)
    tail = ConsCell("b", head)
    head.cdr = tail
    return head


def safe_serialize_value(
    obj: Any,
    *,
    allow_cycle_guard: bool = True,
    max_depth: int = 32,
    max_buffer_bytes: int = 4096,
    _depth: int = 0,
    _active_ids: dict[int, int] | None = None,
) -> Any:
    """Serialize values safely with cycle detection and buffer size truncation."""
    if _active_ids is None:
        _active_ids = {}

    if isinstance(obj, BufferPayload):
        size = len(obj.data)
        if size <= max_buffer_bytes:
            return {
                "type": "buffer_inline",
                "name": obj.name,
                "size_bytes": size,
                "data_ascii": obj.data.decode("latin1"),
                "truncated": False,
            }
        return {
            "type": "buffer_ref",
            "name": obj.name,
            "size_bytes": size,
            "sha256": _sha256_hex(obj.data),
            "head_preview": obj.data[:64].decode("latin1"),
            "truncated": True,
        }

    if isinstance(obj, ConsCell):
        if allow_cycle_guard:
            oid = id(obj)
            if oid in _active_ids:
                return {
                    "type": "cons_cycle",
                    "cycle_detected": True,
                    "backref_id": _active_ids[oid],
                }
            if _depth >= max_depth:
                return {"type": "cons_truncated", "max_depth": max_depth}
            _active_ids[oid] = len(_active_ids) + 1
            try:
                return {
                    "type": "cons",
                    "car": safe_serialize_value(
                        obj.car,
                        allow_cycle_guard=True,
                        max_depth=max_depth,
                        max_buffer_bytes=max_buffer_bytes,
                        _depth=_depth + 1,
                        _active_ids=_active_ids,
                    ),
                    "cdr": safe_serialize_value(
                        obj.cdr,
                        allow_cycle_guard=True,
                        max_depth=max_depth,
                        max_buffer_bytes=max_buffer_bytes,
                        _depth=_depth + 1,
                        _active_ids=_active_ids,
                    ),
                }
            finally:
                _active_ids.pop(oid, None)
        # Negative control path: deliberately omit active-id check.
        return {
            "type": "cons",
            "car": safe_serialize_value(
                obj.car,
                allow_cycle_guard=False,
                max_depth=max_depth,
                max_buffer_bytes=max_buffer_bytes,
                _depth=_depth + 1,
                _active_ids=_active_ids,
            ),
            "cdr": safe_serialize_value(
                obj.cdr,
                allow_cycle_guard=False,
                max_depth=max_depth,
                max_buffer_bytes=max_buffer_bytes,
                _depth=_depth + 1,
                _active_ids=_active_ids,
            ),
        }

    if isinstance(obj, (int, float, bool, str)) or obj is None:
        return obj
    if isinstance(obj, (list, tuple)):
        return [
            safe_serialize_value(
                item,
                allow_cycle_guard=allow_cycle_guard,
                max_depth=max_depth,
                max_buffer_bytes=max_buffer_bytes,
                _depth=_depth + 1,
                _active_ids=_active_ids,
            )
            for item in obj
        ]
    if isinstance(obj, dict):
        return {
            str(k): safe_serialize_value(
                v,
                allow_cycle_guard=allow_cycle_guard,
                max_depth=max_depth,
                max_buffer_bytes=max_buffer_bytes,
                _depth=_depth + 1,
                _active_ids=_active_ids,
            )
            for k, v in obj.items()
        }
    return repr(obj)[:128]


def _contains_cycle_flag(value: Any) -> bool:
    if isinstance(value, dict):
        if value.get("cycle_detected") is True:
            return True
        return any(_contains_cycle_flag(v) for v in value.values())
    if isinstance(value, list):
        return any(_contains_cycle_flag(v) for v in value)
    return False


class EdgeBitmap64K:
    """64 KiB AFL++-style edge bitmap with 8-bucket logarithmic novelty detection."""

    def __init__(self) -> None:
        self.counts = bytearray(AFL_MAP_SIZE)
        self.seen = bytearray(AFL_MAP_SIZE)
        self.prev = 0

    def record(self, cur_loc: int) -> bool:
        idx = (cur_loc ^ self.prev) & 0xFFFF
        c = self.counts[idx]
        if c < 255:
            c += 1
            self.counts[idx] = c
        self.prev = (cur_loc >> 1) & 0xFFFF
        bit = AFL_BUCKET_LUT[c]
        if (self.seen[idx] & bit) == 0:
            self.seen[idx] |= bit
            return True
        return False

    def edges_hit(self) -> int:
        return sum(1 for b in self.counts if b)

    def to_summary(self) -> dict[str, Any]:
        # Sparse delta encoding keeps serialized size tiny while preserving exact bitmap.
        nonzero = [[i, b] for i, b in enumerate(self.counts) if b]
        return {
            "map_size_bytes": AFL_MAP_SIZE,
            "edges_hit": len(nonzero),
            "sparse_entries": nonzero[:4096],
            "truncated": len(nonzero) > 4096,
        }


class KLLSketch:
    """Compact Karnin-Lang-Liberty randomized quantile sketch."""

    def __init__(self, k: int = 128, seed: int = 12345) -> None:
        self.k = k
        self.rng = random.Random(seed)
        self.levels: list[list[float]] = [[]]
        self.count = 0
        self.min_val = math.inf
        self.max_val = -math.inf

    def _cap(self, h: int) -> int:
        num_levels = len(self.levels)
        return max(2, int(math.ceil(self.k * ((2.0 / 3.0) ** (num_levels - 1 - h)))))

    def update(self, val: float) -> None:
        self.count += 1
        if val < self.min_val:
            self.min_val = val
        if val > self.max_val:
            self.max_val = val
        self.levels[0].append(val)
        h = 0
        while h < len(self.levels):
            buf = self.levels[h]
            if len(buf) >= self._cap(h):
                buf.sort()
                coin = self.rng.getrandbits(1)
                promoted = buf[coin::2]
                buf.clear()
                if h + 1 >= len(self.levels):
                    self.levels.append([])
                self.levels[h + 1].extend(promoted)
                h += 1
            else:
                break

    def quantile(self, q: float) -> float:
        if self.count == 0:
            return 0.0
        if q <= 0.0:
            return self.min_val
        if q >= 1.0:
            return self.max_val
        weighted: list[tuple[float, int]] = []
        total_w = 0
        for h, buf in enumerate(self.levels):
            w = 1 << h
            for v in buf:
                weighted.append((v, w))
                total_w += w
        if total_w == 0:
            return 0.0
        weighted.sort(key=lambda pair: pair[0])
        target = q * total_w
        acc = 0
        for v, w in weighted:
            acc += w
            if acc >= target:
                return v
        return self.max_val

    def to_summary(self) -> dict[str, Any]:
        return {
            "k": self.k,
            "count": self.count,
            "retained_samples": sum(len(buf) for buf in self.levels),
            "levels": len(self.levels),
            "min": round(self.min_val, 3) if self.count else 0.0,
            "p50": round(self.quantile(0.50), 3),
            "p95": round(self.quantile(0.95), 3),
            "p99": round(self.quantile(0.99), 3),
            "max": round(self.max_val, 3) if self.count else 0.0,
        }


class _AlgLStratum:
    """Per-stratum Kim-Hung Li Algorithm L reservoir."""

    __slots__ = ("k", "items", "seen", "w", "next_accept", "is_error")

    def __init__(self, k: int, is_error: bool) -> None:
        self.k = k
        self.items: list[dict[str, Any]] = []
        self.seen = 0
        self.w = 1.0
        self.next_accept = 0
        self.is_error = is_error

    def offer(self, witness: dict[str, Any], rng: random.Random) -> None:
        if len(self.items) < self.k:
            self.items.append(witness)
            self.seen += 1
            if len(self.items) == self.k:
                u1 = max(rng.random(), 1e-15)
                u2 = max(rng.random(), 1e-15)
                self.w = math.exp(math.log(u1) / self.k)
                denom = math.log1p(-min(self.w, 1.0 - 1e-15))
                skip = int(math.floor(math.log(u2) / denom)) if denom < 0.0 else 0
                self.next_accept = self.seen + skip + 1
            return

        self.seen += 1
        if self.seen == self.next_accept:
            self.items[rng.randrange(self.k)] = witness
            u1 = max(rng.random(), 1e-15)
            u2 = max(rng.random(), 1e-15)
            self.w *= math.exp(math.log(u1) / self.k)
            denom = math.log1p(-min(self.w, 1.0 - 1e-15))
            skip = int(math.floor(math.log(u2) / denom)) if denom < 0.0 else 10**9
            self.next_accept = self.seen + skip + 1


class StratifiedAlgorithmL:
    """Bounded stratified Algorithm L reservoir with pinned error strata."""

    def __init__(
        self, k_per_stratum: int = 8, max_strata: int = 128, seed: int = 42
    ) -> None:
        self.k = k_per_stratum
        self.max_strata = max_strata
        self.rng = random.Random(seed)
        self.strata: dict[str, _AlgLStratum] = {}
        self.evicted_normal_strata = 0

    def offer(self, stratum_key: str, is_error: bool, witness: dict[str, Any]) -> None:
        st = self.strata.get(stratum_key)
        if st is None:
            if len(self.strata) >= self.max_strata:
                # Evict lowest-seen normal stratum; never evict error strata.
                victims = [
                    (s.seen, key)
                    for key, s in self.strata.items()
                    if not s.is_error
                ]
                if not victims:
                    return
                victims.sort()
                del self.strata[victims[0][1]]
                self.evicted_normal_strata += 1
            st = _AlgLStratum(self.k, is_error=is_error)
            self.strata[stratum_key] = st
        st.offer(witness, self.rng)

    def to_summary(self) -> dict[str, Any]:
        return {
            "k_per_stratum": self.k,
            "max_strata": self.max_strata,
            "active_strata": len(self.strata),
            "evicted_normal_strata": self.evicted_normal_strata,
            "strata": {
                key: {
                    "seen": st.seen,
                    "is_error": st.is_error,
                    "witness_count": len(st.items),
                    "witnesses": st.items,
                }
                for key, st in sorted(self.strata.items())
            },
        }


class BudgetedSnapshotEngine:
    """Live auto-degrading snapshot collector under a hard byte cap."""

    def __init__(
        self,
        byte_cap: int = DEFAULT_BYTE_CAP,
        *,
        enforce_cap: bool = True,
        allow_cycle_guard: bool = True,
    ) -> None:
        self.byte_cap = byte_cap
        self.enforce_cap = enforce_cap
        self.allow_cycle_guard = allow_cycle_guard

        # Live degradation watermarks: Mode A -> 25%, Mode B -> 50% of byte_cap.
        self.a_to_b_watermark = int(0.25 * byte_cap)
        self.b_to_c_watermark = int(0.50 * byte_cap)

        self.mode = MODE_A
        self.transitions: list[dict[str, Any]] = []
        self.total_events = 0
        self.cycle_events_detected = 0
        self.oversized_buffers_refd = 0

        # Mode A storage (raw event list).
        self.raw_events: list[dict[str, Any]] = []
        self.raw_bytes_used = 0

        # Mode B storage (content-addressed intern table + compact delta records).
        self.intern_to_id: dict[str, int] = {}
        self.id_to_intern: list[str] = []
        self.intern_bytes = 0
        self.delta_records: list[list[Any]] = []
        self.delta_bytes = 0
        self.prev_seq = 0
        self.prev_lat = 0.0

        # Mode C storage (strictly O(1) bounded streaming structures).
        self.bitmap = EdgeBitmap64K()
        self.kll = KLLSketch(k=128)
        self.reservoir = StratifiedAlgorithmL(k_per_stratum=8, max_strata=128)
        self.path_counts: dict[int, int] = {}
        self.cct_counts: dict[str, int] = {}
        self.max_paths = 4096
        self.max_cct = 4096
        self.error_ledger: dict[int, dict[str, Any]] = {}
        self.max_error_paths = 512
        self.anomalies: list[dict[str, Any]] = []
        self.max_anomalies = 64

    def _intern(self, value: str) -> int:
        idx = self.intern_to_id.get(value)
        if idx is not None:
            return idx
        idx = len(self.id_to_intern)
        self.intern_to_id[value] = idx
        self.id_to_intern.append(value)
        self.intern_bytes += len(value.encode("utf-8")) + 4
        return idx

    def _record_streaming(self, event: dict[str, Any], payload_summary: Any) -> None:
        path_id = int(event["path"])
        parent_ctx = int(event.get("parent_ctx", 0))
        lat_us = float(event["lat"])
        is_error = not bool(event["ok"])
        fn_name = str(event["fn"])

        loc = ((hash(fn_name) & 0xFFFF) ^ ((path_id * 131) & 0xFFFF)) & 0xFFFF
        self.bitmap.record(loc)
        self.kll.update(lat_us)

        if path_id in self.path_counts or len(self.path_counts) < self.max_paths:
            self.path_counts[path_id] = self.path_counts.get(path_id, 0) + 1

        cct_key = f"{parent_ctx}:{path_id}"
        if cct_key in self.cct_counts or len(self.cct_counts) < self.max_cct or is_error:
            self.cct_counts[cct_key] = self.cct_counts.get(cct_key, 0) + 1

        outcome = "error" if is_error else "ok"
        stratum_key = f"{fn_name}|{path_id}|{outcome}"
        compact_witness = {
            "seq": int(event["seq"]),
            "path": path_id,
            "lat": round(lat_us, 2),
            "item": str(event["args"].get("id", ""))[:32],
            "payload": payload_summary,
        }
        self.reservoir.offer(stratum_key, is_error=is_error, witness=compact_witness)

        if is_error:
            entry = self.error_ledger.get(path_id)
            if entry is None:
                if len(self.error_ledger) < self.max_error_paths:
                    self.error_ledger[path_id] = {
                        "path_id": path_id,
                        "fn": fn_name,
                        "count": 1,
                        "sample": compact_witness,
                    }
            else:
                entry["count"] += 1

        if _contains_cycle_flag(payload_summary) or (
            isinstance(payload_summary, dict) and payload_summary.get("type") == "buffer_ref"
        ):
            if len(self.anomalies) < self.max_anomalies:
                self.anomalies.append({
                    "seq": int(event["seq"]),
                    "fn": fn_name,
                    "path": path_id,
                    "payload": payload_summary,
                })

    def _to_delta_record(self, event: dict[str, Any], payload_summary: Any) -> list[Any]:
        seq = int(event["seq"])
        lat = float(event["lat"])
        d_seq = seq - self.prev_seq
        d_lat = round(lat - self.prev_lat, 2)
        self.prev_seq = seq
        self.prev_lat = lat
        args = event["args"]
        fn_id = self._intern(str(event["fn"]))
        schema_id = self._intern(str(event["schema"]))
        tag_id = self._intern(str(event["tag"]))
        p_id = self._intern(json.dumps(payload_summary, separators=(",", ":")))
        return [
            d_seq,
            fn_id,
            int(event["path"]),
            1 if event["ok"] else 0,
            d_lat,
            schema_id,
            tag_id,
            str(args["id"]),
            str(args["parent_id"]),
            str(args["digest"]),
            int(args["batch"]),
            int(args["depth"]),
            int(args["flags"]),
            p_id,
        ]

    def _transition_a_to_b(self, reason: str) -> None:
        bytes_before = self.raw_bytes_used
        self.prev_seq = 0
        self.prev_lat = 0.0
        for ev in self.raw_events:
            p = safe_serialize_value(
                ev["_raw_payload_obj"],
                allow_cycle_guard=self.allow_cycle_guard,
                max_buffer_bytes=4096,
            )
            clean_ev = {k: v for k, v in ev.items() if k != "_raw_payload_obj"}
            rec = self._to_delta_record(clean_ev, p)
            self.delta_records.append(rec)
            self.delta_bytes += len(json.dumps(rec, separators=(",", ":")))
        self.raw_events.clear()
        self.raw_bytes_used = 0
        self.mode = MODE_B
        bytes_after = self.delta_bytes + self.intern_bytes
        self.transitions.append({
            "from": MODE_A,
            "to": MODE_B,
            "at_event": self.total_events,
            "reason": reason,
            "bytes_before": bytes_before,
            "bytes_after": bytes_after,
        })

    def _transition_b_to_c(self, reason: str) -> None:
        bytes_before = self.delta_bytes + self.intern_bytes
        # Streaming structures (bitmap, KLL, reservoir, error_ledger, anomalies)
        # were already kept up to date continuously in O(1); drop delta buffers!
        self.delta_records.clear()
        self.delta_bytes = 0
        self.intern_to_id.clear()
        self.id_to_intern.clear()
        self.intern_bytes = 0
        self.mode = MODE_C
        bytes_after = self._estimate_mode_c_bytes()
        self.transitions.append({
            "from": MODE_B,
            "to": MODE_C,
            "at_event": self.total_events,
            "reason": reason,
            "bytes_before": bytes_before,
            "bytes_after": bytes_after,
        })

    def _estimate_mode_c_bytes(self) -> int:
        return (
            len(self.bitmap.counts)
            + len(self.path_counts) * 24
            + len(self.cct_counts) * 28
            + sum(len(b) for b in self.kll.levels) * 16
            + len(self.reservoir.strata) * self.reservoir.k * 180
            + len(self.error_ledger) * 256
        )

    def ingest(self, event: dict[str, Any], payload_obj: Any) -> None:
        self.total_events += 1

        # Compact safe summary for streaming sketches and error retention (0 leak).
        compact_payload = safe_serialize_value(
            payload_obj,
            allow_cycle_guard=self.allow_cycle_guard,
            max_buffer_bytes=4096,
        )
        if _contains_cycle_flag(compact_payload):
            self.cycle_events_detected += 1
        if isinstance(compact_payload, dict) and compact_payload.get("type") == "buffer_ref":
            self.oversized_buffers_refd += 1

        # Always keep O(1) streaming telemetry warm so error paths are 100% retained
        # across every live transition.
        self._record_streaming(event, compact_payload)

        if self.mode == MODE_A:
            # In Mode A, allow raw buffer payloads up to byte cap if enforcing.
            raw_limit = 2 * 1024 * 1024 if self.enforce_cap else 16 * 1024 * 1024
            raw_payload = safe_serialize_value(
                payload_obj,
                allow_cycle_guard=self.allow_cycle_guard,
                max_buffer_bytes=raw_limit,
            )
            stored = dict(event)
            stored["payload"] = raw_payload
            encoded_len = len(json.dumps(stored, separators=(",", ":")))
            if self.enforce_cap:
                stored["_raw_payload_obj"] = payload_obj
            self.raw_events.append(stored)
            self.raw_bytes_used += encoded_len

            if self.enforce_cap and self.raw_bytes_used >= self.a_to_b_watermark:
                self._transition_a_to_b("raw_watermark_exceeded")
        elif self.mode == MODE_B:
            rec = self._to_delta_record(event, compact_payload)
            self.delta_records.append(rec)
            self.delta_bytes += len(json.dumps(rec, separators=(",", ":")))

            if self.enforce_cap and (self.delta_bytes + self.intern_bytes) >= self.b_to_c_watermark:
                self._transition_b_to_c("delta_intern_watermark_exceeded")
        else:
            # MODE_C_STREAMING_O1: already recorded in O(1) streaming structures!
            pass

    def finalize_dump(self) -> tuple[dict[str, Any], bytes]:
        if self.mode == MODE_A:
            cleaned_events = [
                {k: v for k, v in ev.items() if k != "_raw_payload_obj"}
                for ev in self.raw_events
            ]
            dump: dict[str, Any] = {
                "mode": MODE_A,
                "byte_cap": self.byte_cap,
                "total_events": self.total_events,
                "transitions": self.transitions,
                "cycle_events_detected": self.cycle_events_detected,
                "oversized_buffers_refd": self.oversized_buffers_refd,
                "error_ledger": list(self.error_ledger.values()),
                "events": cleaned_events,
            }
        elif self.mode == MODE_B:
            dump = {
                "mode": MODE_B,
                "byte_cap": self.byte_cap,
                "total_events": self.total_events,
                "transitions": self.transitions,
                "cycle_events_detected": self.cycle_events_detected,
                "oversized_buffers_refd": self.oversized_buffers_refd,
                "error_ledger": list(self.error_ledger.values()),
                "intern_table": self.id_to_intern,
                "delta_records": self.delta_records,
            }
        else:
            dump = {
                "mode": MODE_C,
                "byte_cap": self.byte_cap,
                "total_events": self.total_events,
                "transitions": self.transitions,
                "cycle_events_detected": self.cycle_events_detected,
                "oversized_buffers_refd": self.oversized_buffers_refd,
                "edge_bitmap": self.bitmap.to_summary(),
                "path_counts": self.path_counts,
                "cct_counts": self.cct_counts,
                "latency_kll": self.kll.to_summary(),
                "stratified_reservoir": self.reservoir.to_summary(),
                "error_ledger": list(self.error_ledger.values()),
                "anomalies": self.anomalies,
            }

        raw_bytes = json.dumps(dump, separators=(",", ":")).encode("utf-8")

        # Final hard safety guard: if enforced dump still exceeds cap, shed optional
        # sparse bitmap entries / non-error witnesses until strictly <= byte_cap.
        if self.enforce_cap and len(raw_bytes) > self.byte_cap:
            if self.mode == MODE_A:
                self._transition_a_to_b("finalize_cap_guard")
            if self.mode == MODE_B:
                self._transition_b_to_c("finalize_cap_guard")
            dump = {
                "mode": MODE_C,
                "byte_cap": self.byte_cap,
                "total_events": self.total_events,
                "transitions": self.transitions,
                "cycle_events_detected": self.cycle_events_detected,
                "oversized_buffers_refd": self.oversized_buffers_refd,
                "edge_bitmap": {
                    "map_size_bytes": AFL_MAP_SIZE,
                    "edges_hit": self.bitmap.edges_hit(),
                    "digest": _sha256_hex(bytes(self.bitmap.counts)),
                },
                "path_counts": self.path_counts,
                "cct_counts": dict(list(self.cct_counts.items())[:1024]),
                "latency_kll": self.kll.to_summary(),
                "error_ledger": list(self.error_ledger.values()),
                "anomalies": self.anomalies[:16],
            }
            raw_bytes = json.dumps(dump, separators=(",", ":")).encode("utf-8")

        return dump, raw_bytes


def verify_emacs_cyclic_cons(emacs_bin: str) -> dict[str, Any]:
    """Verify live EMACS_BIN creates and safely detects `#1=(a b . #1#)`."""
    elisp = r"""
(let* ((print-circle t)
       (a (list 'a 'b))
       (_ (setcdr (last a) a))
       (printed (prin1-to-string a))
       (cur a)
       (stack nil)
       (nodes 0)
       (cycle nil))
  (while (and (consp cur) (not cycle))
    (if (memq cur stack)
        (setq cycle t)
      (setq stack (cons cur stack))
      (setq nodes (1+ nodes))
      (setq cur (cdr cur))))
  (princ
   (format
    "H12_CYCLE_JSON:{\"printed\":\"%s\",\"cycle_detected\":%s,\"nodes_visited\":%d}\n"
    printed
    (if cycle "true" "false")
    nodes)))
"""
    proc = subprocess.run(
        [emacs_bin, "-Q", "--batch", "--eval", elisp],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return _extract_marked_json(proc.stdout, "H12_CYCLE_JSON:")


def _generate_torture_event(
    seq: int,
    i: int,
    n: int,
    cyclic_cons: ConsCell,
    one_mib_buf: BufferPayload,
    *,
    is_spike: bool = False,
) -> tuple[dict[str, Any], Any, int | None]:
    """Build one realistic trace event with periodic errors and torture payloads."""
    mod = i % 1000
    err_path: int | None = None
    if i in (17, 53, 89) or mod in (17, 333, 777):
        if i == 17 or mod == 17:
            err_path = 901
        elif i == 53 or mod == 333:
            err_path = 902
        else:
            err_path = 903

    fn_names = (
        "flp-parse-header",
        "flp-normalize-item",
        "flp-validate-fields",
        "flp-cross-check",
        "flp-sync-buffer",
    )
    fn_name = fn_names[seq % len(fn_names)]
    path_id = err_path if err_path is not None else ((seq % 12) + 1)
    latency = 85.0 + ((seq * 17) % 120) + (450.0 if is_error_flag(err_path) else 0.0)
    if is_spike:
        latency += 320.0

    # Inject genuine cyclic cons cell and 1 MiB buffer payload into every run.
    if not is_spike and i == 1:
        payload_obj: Any = cyclic_cons
    elif not is_spike and i == max(2, n // 4):
        payload_obj = one_mib_buf
    elif not is_spike and i == max(3, (3 * n) // 4):
        payload_obj = cyclic_cons
    else:
        payload_obj = f"ok:{'spike' if is_spike else 'norm'}:{seq:07d}:{'x' * 48}"

    digest = hashlib.blake2b(f"{seq}:{i}:{fn_name}".encode("utf-8"), digest_size=8).hexdigest()
    event = {
        "seq": seq,
        "fn": fn_name,
        "path": path_id,
        "parent_ctx": (i % 7) + 1,
        "ok": err_path is None,
        "lat": round(latency, 2),
        "schema": "record/v2:{id:str,parent_id:str,digest:hex16,batch:int,depth:int,flags:int}",
        "tag": "spike-50x|worker-07|ctx-burst" if is_spike else "batch-phase-03|worker-07|ctx-normal",
        "args": {
            "id": f"item-{seq:07d}",
            "parent_id": f"parent-{max(0, seq - 1):07d}",
            "digest": digest,
            "batch": i // 64,
            "depth": 2 + (seq % 3),
            "flags": seq & 0x0F,
        },
    }
    return event, payload_obj, err_path


def is_error_flag(err_path: int | None) -> bool:
    return err_path is not None


def _run_single_scale(
    n: int,
    byte_cap: int,
    *,
    enforce_cap: bool = True,
    allow_cycle_guard: bool = True,
    include_spike: bool = True,
) -> dict[str, Any]:
    gc.collect()
    rss_before = _read_proc_rss_bytes()
    t0 = time.perf_counter()

    engine = BudgetedSnapshotEngine(
        byte_cap=byte_cap,
        enforce_cap=enforce_cap,
        allow_cycle_guard=allow_cycle_guard,
    )
    cyclic_cons = make_cyclic_cons_pair()
    one_mib_buf = BufferPayload("*h12-1mib-torture*", b"B" * (1024 * 1024))

    injected_errors = 0
    injected_error_paths: set[int] = set()
    spike_start = n // 2
    spike_ticks = 1 if n <= 100 else (20 if n <= 10_000 else 50)
    spike_fanout = 50
    spike_events_emitted = 0

    seq = 0
    for i in range(n):
        seq += 1
        ev, payload_obj, err_path = _generate_torture_event(
            seq, i, n, cyclic_cons, one_mib_buf, is_spike=False
        )
        if err_path is not None:
            injected_errors += 1
            injected_error_paths.add(err_path)
        engine.ingest(ev, payload_obj)

        # Mid-run unexpected 50x fan-out spike.
        if include_spike and spike_start <= i < (spike_start + spike_ticks):
            for _ in range(spike_fanout):
                seq += 1
                spike_events_emitted += 1
                sev, spayload, serr = _generate_torture_event(
                    seq, i, n, cyclic_cons, one_mib_buf, is_spike=True
                )
                if serr is not None:
                    injected_errors += 1
                    injected_error_paths.add(serr)
                engine.ingest(sev, spayload)

    _, raw_bytes = engine.finalize_dump()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    rss_after = _read_proc_rss_bytes()

    captured_errors = sum(entry["count"] for entry in engine.error_ledger.values())
    captured_error_paths = set(engine.error_ledger.keys())
    error_retention_pct = (
        100.0 * captured_errors / injected_errors if injected_errors > 0 else 100.0
    )
    error_path_retention_pct = (
        100.0 * len(captured_error_paths & injected_error_paths) / len(injected_error_paths)
        if injected_error_paths
        else 100.0
    )

    return {
        "n": n,
        "total_events_with_spike": engine.total_events,
        "spike_events_emitted": spike_events_emitted,
        "final_mode": engine.mode,
        "transitions": engine.transitions,
        "dump_bytes": len(raw_bytes),
        "dump_mib": round(len(raw_bytes) / (1024 * 1024), 4),
        "within_byte_cap": len(raw_bytes) <= byte_cap,
        "byte_cap_bytes": byte_cap,
        "elapsed_ms": round(elapsed_ms, 2),
        "rss_before_bytes": rss_before["vm_rss_bytes"],
        "rss_after_bytes": rss_after["vm_rss_bytes"],
        "peak_rss_bytes": rss_after["vm_hwm_bytes"],
        "peak_rss_mib": round(rss_after["vm_hwm_bytes"] / (1024 * 1024), 2),
        "cycle_events_detected": engine.cycle_events_detected,
        "oversized_buffers_refd": engine.oversized_buffers_refd,
        "injected_errors": injected_errors,
        "captured_errors": captured_errors,
        "error_retention_pct": round(error_retention_pct, 2),
        "injected_distinct_error_paths": sorted(injected_error_paths),
        "captured_distinct_error_paths": sorted(captured_error_paths),
        "error_path_retention_pct": round(error_path_retention_pct, 2),
        "edges_hit": engine.bitmap.edges_hit(),
        "unique_paths": len(engine.path_counts),
        "cct_nodes": len(engine.cct_counts),
        "kll_p99_us": round(engine.kll.quantile(0.99), 2),
    }


def run_experiment_c(emacs_bin: str, byte_cap: int) -> dict[str, Any]:
    """Run live auto-degrade torture tests across N = 100, 10,000, and 100,000."""
    emacs_cycle_check = verify_emacs_cyclic_cons(emacs_bin)
    scales = [_run_single_scale(n, byte_cap) for n in (100, 10_000, 100_000)]

    by_n = {row["n"]: row for row in scales}
    all_within_cap = all(row["within_byte_cap"] for row in scales)
    all_cycles_ok = (
        emacs_cycle_check.get("cycle_detected") is True
        and all(row["cycle_events_detected"] >= 2 for row in scales)
    )
    all_errors_retained = all(
        row["error_retention_pct"] == 100.0
        and row["error_path_retention_pct"] == 100.0
        for row in scales
    )
    progression_ok = (
        by_n[100]["final_mode"] == MODE_A
        and by_n[10_000]["final_mode"] == MODE_B
        and by_n[100_000]["final_mode"] == MODE_C
    )
    o1_plateau_ok = by_n[100_000]["dump_bytes"] < by_n[10_000]["dump_bytes"] or (
        by_n[100_000]["dump_bytes"] <= byte_cap
        and by_n[100_000]["dump_bytes"] <= 2 * 1024 * 1024
    )

    passed = (
        all_within_cap
        and all_cycles_ok
        and all_errors_retained
        and progression_ok
        and o1_plateau_ok
    )

    return {
        "name": "Experiment C - Live Auto-Degrade + Hard 16 MiB Cap + Cyclic Cons & 1 MiB Buffer",
        "byte_cap_bytes": byte_cap,
        "emacs_cyclic_cons_check": emacs_cycle_check,
        "scales": scales,
        "checks": {
            "all_within_byte_cap": all_within_cap,
            "all_cycles_detected": all_cycles_ok,
            "all_errors_retained_100pct": all_errors_retained,
            "mode_progression_a_b_c": progression_ok,
            "o1_streaming_plateau_at_100k": o1_plateau_ok,
        },
        "pass": passed,
    }


# ---------------------------------------------------------------------------
# Mandatory --planted-bad Negative Control
# ---------------------------------------------------------------------------

def run_planted_bad(byte_cap: int) -> dict[str, Any]:
    """Disable cycle guard and byte cap; confirm both failures are caught."""
    # Control 1: Cycle guard disabled -> must hit real RecursionError on #1=(a b . #1#).
    cycle_failure_caught = False
    cycle_exception = ""
    try:
        safe_serialize_value(make_cyclic_cons_pair(), allow_cycle_guard=False)
    except RecursionError as exc:
        cycle_failure_caught = True
        cycle_exception = f"RecursionError: {exc}"

    # Control 2: Byte cap / auto-degrade disabled -> N = 100,000 must breach 16 MiB.
    unbounded = _run_single_scale(
        100_000,
        byte_cap,
        enforce_cap=False,
        allow_cycle_guard=True,  # Keep cycle guard on here so byte breach completes.
        include_spike=True,
    )
    budget_breach_caught = unbounded["dump_bytes"] > byte_cap
    breach_ratio = round(unbounded["dump_bytes"] / byte_cap, 2) if byte_cap > 0 else 0.0

    return {
        "name": "H12 Negative Control (--planted-bad)",
        "planted_bad": True,
        "byte_cap_bytes": byte_cap,
        "cycle_guard_disabled": {
            "cycle_failure_caught": cycle_failure_caught,
            "exception": cycle_exception,
        },
        "byte_cap_disabled": {
            "budget_breach_caught": budget_breach_caught,
            "final_mode": unbounded["final_mode"],
            "dump_bytes": unbounded["dump_bytes"],
            "dump_mib": unbounded["dump_mib"],
            "breach_ratio_vs_cap": breach_ratio,
            "peak_rss_mib": unbounded["peak_rss_mib"],
        },
        "negative_control_confirmed": cycle_failure_caught and budget_breach_caught,
    }


def _write_json(path: str | None, payload: dict[str, Any]) -> None:
    if not path:
        return
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="H12 PoC: Two-Layer L3 Path Capture + EXPLAIN + Live Auto-Degrade"
    )
    parser.add_argument("--out", default=None, help="Output JSON report path")
    parser.add_argument(
        "--planted-bad",
        action="store_true",
        help="Negative control: disable byte cap and cycle guard; expect non-zero exit",
    )
    parser.add_argument("--emacs", default=None, help="Path to GNU Emacs 32 binary")
    parser.add_argument(
        "--byte-cap",
        type=int,
        default=DEFAULT_BYTE_CAP,
        help="Hard dump byte cap (default: 16 MiB)",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=20_000,
        help="Top-level iterations for Experiment A (default: 20000)",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=5,
        help="Timed runs per variant for Experiment A (default: 5)",
    )
    args = parser.parse_args(argv)

    if args.planted_bad:
        neg = run_planted_bad(args.byte_cap)
        report = {
            "hypothesis": "H12",
            "mode": "planted-bad",
            "result": neg,
        }
        _write_json(args.out, report)
        print(json.dumps(report, indent=2))
        # Negative control MUST exit non-zero when violations are triggered/caught.
        return 1 if neg["negative_control_confirmed"] else 2

    emacs_bin = _resolve_emacs_bin(args.emacs)
    exp_a = run_experiment_a(emacs_bin, iterations=args.iterations, runs=args.runs)
    exp_b = run_experiment_b(byte_cap=args.byte_cap)
    exp_c = run_experiment_c(emacs_bin, byte_cap=args.byte_cap)

    overall_pass = bool(exp_a["pass"] and exp_b["pass"] and exp_c["pass"])
    report = {
        "hypothesis": "H12",
        "mode": "normal",
        "overall_pass": overall_pass,
        "experiments": {
            "experiment_a": exp_a,
            "experiment_b": exp_b,
            "experiment_c": exp_c,
        },
    }
    _write_json(args.out, report)
    print(json.dumps(report, indent=2))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
