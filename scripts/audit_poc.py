#!/usr/bin/env python3
"""Bloodmacs Differential Oracle Audit Engine — Proof of Concept (PoC).

Proves four core audit hypotheses on the live circuit against frozen GNU Emacs 32.0.50:
  1. surface   : Deep contract & stub audit (live subr-arity, interactive-form, defvar
                 value parity + static Blood SubrId stub/constant-return/no-op scanner).
  2. diff-fuzz : Persistent dual-worker RPC differential fuzzer + targeted C-invariant
                 battery + canonical State Digest comparison + delta-debug shrinker.
  3. ert-diff  : Unmodified upstream emacs/test/ differential runner (Oracle PASS vs
                 Bloodmacs FAIL/ERROR/TIMEOUT) with automatic root-cause clustering.
  4. calibrate : Anti-theater proof: (Oracle vs Oracle) == 0 diffs AND
                 (Oracle vs Planted-Bug) catches 100% of planted divergences.

Usage:
  python3 scripts/audit_poc.py surface
  python3 scripts/audit_poc.py diff-fuzz --seed 42 --iters 120
  python3 scripts/audit_poc.py ert-diff --suite src --limit 46
  python3 scripts/audit_poc.py ert-diff --suite lisp --limit 40
  python3 scripts/audit_poc.py calibrate
  python3 scripts/audit_poc.py all --json /tmp/audit_poc_report.json
"""

from __future__ import annotations

import argparse
import collections
import dataclasses
import hashlib
import json
import os
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
BM_BIN = ROOT / "artifacts/tools/bloodmacs"
ORACLE_BIN = ROOT / "artifacts/oracle/install/bin/emacs"
EMACS_SRC = ROOT / "emacs/src"
EMACS_TEST = ROOT / "emacs/test"

VOLATILE_VAR_PREFIXES = (
    "load-", "command-line", "emacs-", "system-", "invocation-", "exec-",
    "data-", "doc-", "source-", "shared-", "initial-", "default-directory",
    "process-environment", "features", "current-load", "native-comp",
    "comp-", "byte-compile", "gc-", "internal--", "before-init-", "after-init-",
    "user-", "temporary-file-", "small-temporary-", "recent-messages",
    "message-log-", "inhibit-startup-", "package-user-dir", "locate-user-",
    "emacs-build-", "emacs-repository-", "system-name", "system-time-",
    "installation-directory", "configure-info-directory", "Info-default-",
    "exec-path", "load-path", "obarray", "values", "standard-output",
    "command-line-args", "noninteractive", "purify-flag", "dump-mode",
)


def lowprio_env() -> dict[str, str]:
    env = os.environ.copy()
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    env["EMACS_TEST_DIRECTORY"] = str(EMACS_TEST)
    return env


def run_cmd(cmd: list[str], timeout: float = 30.0) -> tuple[int, str, str]:
    full = ["nice", "-n", "19", *cmd]
    try:
        p = subprocess.run(
            full, cwd=ROOT, env=lowprio_env(),
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
        )
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"TIMEOUT({timeout}s)"


# =============================================================================
# PROBE 1: DEEP SURFACE CONTRACT & STATIC BLOOD STUB SCANNER
# =============================================================================

SURFACE_ELISP = r"""(progn
  (let ((subrs nil) (vars nil))
    (mapatoms (lambda (s)
      (when (and (fboundp s)
                 (subrp (symbol-function s))
                 (not (and (fboundp 'subr-native-elisp-p)
                           (subr-native-elisp-p (symbol-function s)))))
        (let* ((fn (symbol-function s))
               (ar (condition-case nil (subr-arity fn) (error 'err)))
               (iform (condition-case nil (interactive-form fn) (error nil)))
               (has-i (if iform "1" "0"))
               (ispec (if (and (consp iform) (stringp (cadr iform))) (cadr iform) "")))
          (push (format "%s\t%S\t%s\t%S" (symbol-name s) ar has-i ispec) subrs)))
      (when (default-boundp s)
        (let* ((v (default-value s))
               (repr (cond
                      ((null v) "nil")
                      ((eq v t) "t")
                      ((integerp v) (format "int:%d" v))
                      ((floatp v) (format "flt:%.6g" v))
                      ((stringp v) (if (< (length v) 80) (format "str:%S" v) (format "str-len:%d" (length v))))
                      ((symbolp v) (format "sym:%s" (symbol-name v)))
                      ((consp v) (format "cons:%d" (safe-length v)))
                      ((vectorp v) (format "vec:%d" (length v)))
                      ((hash-table-p v) (format "ht:%d" (hash-table-count v)))
                      ((char-table-p v) "char-table")
                      (t (format "type:%S" (type-of v))))))
          (push (format "%s\t%s" (symbol-name s) repr) vars)))))
    (princ "===SUBRS===\n")
    (dolist (x (sort subrs #'string<)) (princ x) (princ "\n"))
    (princ "===VARS===\n")
    (dolist (x (sort vars #'string<)) (princ x) (princ "\n"))))"""


def parse_surface_dump(out: str) -> tuple[dict[str, tuple[str, str, str]], dict[str, str]]:
    subrs: dict[str, tuple[str, str, str]] = {}
    vars_: dict[str, str] = {}
    mode = ""
    for line in out.splitlines():
        if line == "===SUBRS===":
            mode = "subrs"
            continue
        if line == "===VARS===":
            mode = "vars"
            continue
        parts = line.split("\t")
        if mode == "subrs" and len(parts) >= 4:
            subrs[parts[0]] = (parts[1], parts[2], parts[3])
        elif mode == "vars" and len(parts) >= 2:
            vars_[parts[0]] = parts[1]
    return subrs, vars_


def scan_blood_stubs() -> dict[str, Any]:
    """Static scanner over core/*.blood detecting:
      1. Duplicate/shadowed register_subr() registrations (dead code + hidden overrides)
      2. Active SubrId handlers / helpers that trivially return constants or no-op
    """
    reg_re = re.compile(r'register_subr\s*\([^,]+,\s*"([^"]+)"\s*,\s*(\d+)\s*\)')
    id_to_names: dict[int, list[str]] = collections.defaultdict(list)
    name_regs: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    blood_files = sorted((ROOT / "core").rglob("*.blood"))
    for bf in blood_files:
        rel = str(bf.relative_to(ROOT))
        for lineno, line in enumerate(bf.read_text(errors="ignore").splitlines(), 1):
            for name, sid_s in reg_re.findall(line):
                sid = int(sid_s)
                id_to_names[sid].append(name)
                name_regs[name].append({"subr_id": sid, "location": f"{rel}:{lineno}"})

    duplicates = [
        {"name": nm, "count": len(regs), "registrations": regs}
        for nm, regs in sorted(name_regs.items())
        if len(regs) > 1
    ]

    # Collect helper function bodies (up to 16 lines) that only return a constant or echo an arg
    trivial_fns: dict[str, tuple[str, str]] = {}
    fn_start_re = re.compile(r"^\s*(?:pub|priv)\s+fn\s+([a-zA-Z0-9_]+)\s*\(")
    const_ret_re = re.compile(
        r"^(?:return\s+)?\.Ok\s*\(\s*(?:(?:core\.runtime\.value\.|runtime\.value\.)?(?:V_NIL|V_T)|(?:runtime\.value\.)?make_fixnum\(\s*-?\d+\s*\)|vm\.intern\([^)]+\)|vm\.alloc_string\([^)]+\)|args\[\d+\]|vm\.arg_stack\[[^\]]+\])\s*\)$"
    )
    arity_guard_re = re.compile(r"^if\s+(?:arg_len|argc)\b.*wrong_arity")
    for bf in blood_files:
        rel = str(bf.relative_to(ROOT))
        if not (rel.startswith("core/host") or rel.startswith("core/runtime/")):
            continue
        lines = bf.read_text(errors="ignore").splitlines()
        i = 0
        while i < len(lines):
            m = fn_start_re.match(lines[i])
            if not m:
                i += 1
                continue
            fname = m.group(1)
            start_ln = i + 1
            depth = 0
            body_lines = []
            j = i
            while j < len(lines):
                ln = lines[j]
                depth += ln.count("{") - ln.count("}")
                if j > i:
                    code_only = re.sub(r"//.*$", "", ln).strip()
                    if code_only and code_only != "}" and code_only != "{":
                        body_lines.append(code_only)
                j += 1
                if depth <= 0 and j > i and "{" in "".join(lines[i:j]):
                    break
                if j - i > 18:
                    break
            if 1 <= len(body_lines) <= 5:
                last = body_lines[-1].rstrip(",")
                # Strip trivial `let _ = ...` lines
                substantive = [l for l in body_lines if not l.startswith("let _ =") and not arity_guard_re.match(l)]
                joined = " ".join(substantive)
                if (
                    substantive
                    and len(substantive) <= 2
                    and const_ret_re.match(last)
                    and "vm.host" not in joined
                    and "vm.syms" not in joined
                    and "std.sys" not in joined
                    and "abi." not in joined
                    and "if " not in joined
                    and "while " not in joined
                    and "match " not in joined
                ):
                    trivial_fns[fname] = (f"{rel}:{start_ln}", " ; ".join(substantive))
            i = max(i + 1, j)

    # Scan match arms (both single-line and short `{ ... }` blocks)
    arm_re = re.compile(r"^\s*(\d+(?:\s*\|\s*\d+)*)\s*=>\s*(.*)$")
    trivial_arm_re = re.compile(
        r"^(?:\{\s*)?(?:return\s+)?\.Ok\s*\(\s*(?:(?:core\.runtime\.value\.|runtime\.value\.)?(?:V_NIL|V_T)|(?:runtime\.value\.)?make_fixnum\(\s*-?\d+\s*\)|vm\.intern\([^)]+\)|vm\.alloc_string\([^)]+\)|vm\.arg_stack\[[^\]]+\])\s*\)(?:\s*\})?$"
    )
    fn_call_re = re.compile(r"^([a-zA-Z0-9_.]+)\s*\(")
    stubs: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for bf in blood_files:
        rel = str(bf.relative_to(ROOT))
        if not (rel.startswith("core/host") or rel.startswith("core/runtime/")):
            continue
        lines = bf.read_text(errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            m = arm_re.match(line)
            if not m:
                continue
            ids_str, rest = m.group(1), m.group(2).strip()
            body_clean = re.sub(r"//.*$", "", rest).strip().rstrip(",")
            if body_clean == "{" and idx + 1 < len(lines):
                # Inspect up to 4 lines inside block
                blk = []
                for k in range(idx + 1, min(len(lines), idx + 6)):
                    c = re.sub(r"//.*$", "", lines[k]).strip()
                    if c == "}" or c == "},":
                        break
                    if c and not c.startswith("let _ =") and not arity_guard_re.match(c):
                        blk.append(c)
                if len(blk) == 1:
                    body_clean = blk[0].rstrip(",")
            matched_kind = ""
            matched_detail = body_clean
            if trivial_arm_re.match(body_clean):
                matched_kind = "inline_const"
            else:
                cm = fn_call_re.match(body_clean)
                if cm:
                    callee = cm.group(1).split(".")[-1]
                    if callee in trivial_fns:
                        matched_kind = "trivial_helper"
                        matched_detail = f"{callee} -> {trivial_fns[callee][1]} ({trivial_fns[callee][0]})"
            if matched_kind:
                for tok in ids_str.split("|"):
                    sid = int(tok.strip())
                    if sid in id_to_names and sid not in seen_ids:
                        seen_ids.add(sid)
                        stubs.append({
                            "subr_id": sid,
                            "names": sorted(set(id_to_names[sid])),
                            "kind": matched_kind,
                            "location": f"{rel}:{idx + 1}",
                            "body": matched_detail,
                        })
    return {
        "duplicate_subr_registrations_count": len(duplicates),
        "duplicate_subr_registrations_sample": duplicates[:25],
        "trivial_const_stubs_count": len(stubs),
        "trivial_const_stubs_sample": sorted(stubs, key=lambda x: x["subr_id"])[:50],
    }


def run_probe_surface(bm_bin: pathlib.Path, oracle_bin: pathlib.Path) -> dict[str, Any]:
    rc_o, out_o, err_o = run_cmd([str(oracle_bin), "-Q", "--batch", "--eval", SURFACE_ELISP], timeout=30)
    rc_b, out_b, err_b = run_cmd([str(bm_bin), "-Q", "--batch", "--eval", SURFACE_ELISP], timeout=30)
    if rc_o != 0 or rc_b != 0:
        raise RuntimeError(f"surface dump failed: ora_rc={rc_o} ({err_o[:200]}) bm_rc={rc_b} ({err_b[:200]})")

    o_subrs, o_vars = parse_surface_dump(out_o)
    b_subrs, b_vars = parse_surface_dump(out_b)

    arity_mismatches = []
    interactive_mismatches = []
    missing_subrs = []
    for name, (o_ar, o_hi, o_ispec) in sorted(o_subrs.items()):
        if name not in b_subrs:
            missing_subrs.append(name)
            continue
        b_ar, b_hi, b_ispec = b_subrs[name]
        if o_ar != b_ar:
            arity_mismatches.append({"name": name, "oracle": o_ar, "bloodmacs": b_ar})
        if o_hi != b_hi or (o_hi == "1" and o_ispec and o_ispec != b_ispec):
            interactive_mismatches.append({
                "name": name,
                "oracle": f"{o_hi}:{o_ispec}",
                "bloodmacs": f"{b_hi}:{b_ispec}",
            })

    var_value_mismatches = []
    var_unbound = []
    for name, o_val in sorted(o_vars.items()):
        if name.startswith(VOLATILE_VAR_PREFIXES) or name.startswith(":"):
            continue
        if name not in b_vars:
            var_unbound.append({"name": name, "oracle": o_val})
        elif b_vars[name] != o_val:
            # Ignore exact cons lengths on dynamic hooks/alists unless one is nil and other is cons
            if o_val.startswith("cons:") and b_vars[name].startswith("cons:"):
                continue
            if o_val.startswith("ht:") and b_vars[name].startswith("ht:"):
                continue
            var_value_mismatches.append({"name": name, "oracle": o_val, "bloodmacs": b_vars[name]})

    static_scan = scan_blood_stubs()
    return {
        "oracle_subr_count": len(o_subrs),
        "bm_subr_count": len(b_subrs),
        "missing_subrs_count": len(missing_subrs),
        "missing_subrs_sample": missing_subrs[:20],
        "arity_mismatches_count": len(arity_mismatches),
        "arity_mismatches_sample": arity_mismatches[:25],
        "interactive_mismatches_count": len(interactive_mismatches),
        "interactive_mismatches_sample": interactive_mismatches[:25],
        "var_unbound_count": len(var_unbound),
        "var_unbound_sample": var_unbound[:20],
        "var_value_mismatches_count": len(var_value_mismatches),
        "var_value_mismatches_sample": var_value_mismatches[:25],
        "duplicate_subr_registrations_count": static_scan["duplicate_subr_registrations_count"],
        "duplicate_subr_registrations_sample": static_scan["duplicate_subr_registrations_sample"],
        "static_trivial_stubs_count": static_scan["trivial_const_stubs_count"],
        "static_trivial_stubs_sample": static_scan["trivial_const_stubs_sample"],
    }


# =============================================================================
# PROBE 2: PERSISTENT DUAL-WORKER RPC DIFFERENTIAL FUZZER + SHRINKER
# =============================================================================

WORKER_ELISP = r"""
(progn
  (setq print-escape-newlines t
        print-escape-nonascii t
        print-level nil
        print-length nil)
  (defun bm-audit--props-digest ()
    (let ((p (point-min)) (mx (point-max)) (acc nil) (n 0))
      (while (and (< p mx) (< n 200))
        (let ((pr (text-properties-at p)))
          (when pr
            ;; canonicalize plist by key name
            (let ((pairs nil) (cur pr))
              (while cur
                (push (cons (format "%S" (car cur)) (format "%S" (cadr cur))) pairs)
                (setq cur (cddr cur)))
              (setq pairs (sort pairs (lambda (a b) (string< (car a) (car b)))))
              (push (list p pairs) acc))))
        (setq p (or (next-property-change p nil mx) mx))
        (setq n (1+ n)))
      (nreverse acc)))
  (defun bm-audit--overlays-digest ()
    (let ((ovs (overlays-in (point-min) (point-max))) (acc nil))
      (dolist (ov ovs)
        (let ((pairs nil) (cur (overlay-properties ov)))
          (while cur
            (push (cons (format "%S" (car cur)) (format "%S" (cadr cur))) pairs)
            (setq cur (cddr cur)))
          (setq pairs (sort pairs (lambda (a b) (string< (car a) (car b)))))
          (push (list (overlay-start ov) (overlay-end ov) pairs) acc)))
      (sort acc (lambda (a b)
                  (if (/= (car a) (car b)) (< (car a) (car b))
                    (if (/= (cadr a) (cadr b)) (< (cadr a) (cadr b))
                      (string< (format "%S" (nth 2 a)) (format "%S" (nth 2 b)))))))))
  (defun bm-audit--digest (status val)
    (format "%S"
            (list
             status
             (if (eq status 'ok) (format "%S" val) (format "%S" (car-safe val)))
             (buffer-substring-no-properties (point-min) (point-max))
             (point)
             (point-min)
             (point-max)
             (bm-audit--props-digest)
             (bm-audit--overlays-digest))))
  (defun bm-audit--eval-one (code-str)
    (with-temp-buffer
      (condition-case err
          (let ((val (eval (read code-str) t)))
            (bm-audit--digest 'ok val))
        (error
         (bm-audit--digest 'err err)))))
  (princ "READY\n")
  (let ((line nil))
    (while (setq line (ignore-errors (read-from-minibuffer "")))
      (when (string= line "__QUIT__")
        (kill-emacs 0))
      (let ((res (condition-case e
                     (bm-audit--eval-one line)
                   (error (format "(worker-err %S)" e)))))
        (princ "RES:")
        (princ res)
        (princ "\n")))))
"""


class EmacsRpcWorker:
    def __init__(self, bin_path: pathlib.Path, planted_bug: bool = False):
        self.bin_path = bin_path
        self.planted_bug = planted_bug
        self.proc: subprocess.Popen[str] | None = None
        self._start()

    def _start(self) -> None:
        self.close()
        script = WORKER_ELISP
        if self.planted_bug:
            # Deliberately plant a realistic C-semantic bug: strip rear-nonsticky & drop a char on insert "abc"
            script = script.replace(
                "(princ \"READY\\n\")",
                "(advice-add 'field-beginning :override (lambda (&rest _) (point-min)))\n  (princ \"READY\\n\")",
            )
        self.proc = subprocess.Popen(
            ["nice", "-n", "19", str(self.bin_path), "-Q", "--batch", "--eval", script],
            cwd=ROOT,
            env=lowprio_env(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        assert self.proc.stdout is not None
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            line = self.proc.stdout.readline()
            if not line:
                err = self.proc.stderr.read() if self.proc.stderr else ""
                raise RuntimeError(f"Worker {self.bin_path} exited before READY: {err[:300]}")
            if line.strip() == "READY":
                return
        raise RuntimeError(f"Worker {self.bin_path} timed out waiting for READY")

    def eval_expr(self, expr_oneline: str) -> str:
        if self.proc is None or self.proc.poll() is not None:
            self._start()
        assert self.proc is not None and self.proc.stdin is not None and self.proc.stdout is not None
        clean = " ".join(expr_oneline.splitlines())
        try:
            self.proc.stdin.write(clean + "\n")
            self.proc.stdin.flush()
            while True:
                line = self.proc.stdout.readline()
                if not line:
                    self._start()
                    return "CRASH_EOF"
                if line.startswith("RES:"):
                    return line[4:].rstrip("\n")
        except Exception as e:
            self._start()
            return f"RPC_ERR:{e}"

    def close(self) -> None:
        if self.proc is not None:
            try:
                if self.proc.stdin and self.proc.poll() is None:
                    self.proc.stdin.write("__QUIT__\n")
                    self.proc.stdin.flush()
                self.proc.wait(timeout=2)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None


TARGETED_C_INVARIANTS: list[tuple[str, str]] = [
    (
        "textprop_front_rear_stickiness",
        "(progn (insert (propertize \"AB\" 'face 'bold 'front-sticky '(face) 'rear-nonsticky '(face))) (goto-char 1) (insert \"x\") (goto-char (point-max)) (insert \"y\") (list (get-text-property 1 'face) (get-text-property 2 'face) (get-text-property 4 'face)))",
    ),
    (
        "permanent_local_hook_filtering",
        "(progn (let ((v 'bm-audit--plh)) (put v 'permanent-local 'permanent-local-hook) (setq-local bm-audit--plh (list (lambda () 1) (let ((s 'bm-audit--keep)) (put s 'permanent-local-hook t) s))) (kill-all-local-variables) (symbol-value v)))",
    ),
    (
        "indirect_buffer_shared_text_own_narrowing",
        "(let* ((b1 (generate-new-buffer \" *i1*\")) (b2 (make-indirect-buffer b1 \" *i2*\"))) (unwind-protect (progn (with-current-buffer b1 (insert \"0123456789\") (narrow-to-region 2 8)) (with-current-buffer b2 (goto-char 1) (insert \"Z\") (list (buffer-string) (point-min) (point-max))) (list (with-current-buffer b1 (list (buffer-string) (point-min) (point-max))) (with-current-buffer b2 (list (buffer-string) (point-min) (point-max))))) (kill-buffer b2) (kill-buffer b1)))",
    ),
    (
        "defvaralias_plus_variable_watcher",
        "(let ((log nil)) (defvar bm-audit--base 10) (defvaralias 'bm-audit--alias 'bm-audit--base) (let ((w (lambda (sym val op where) (push (list sym val op) log)))) (add-variable-watcher 'bm-audit--base w) (unwind-protect (progn (setq bm-audit--alias 42) (list bm-audit--base bm-audit--alias log)) (remove-variable-watcher 'bm-audit--base w))))",
    ),
    (
        "marker_insertion_type_on_insert",
        "(progn (insert \"abcd\") (let ((m1 (copy-marker 3 nil)) (m2 (copy-marker 3 t))) (goto-char 3) (insert \"XX\") (list (marker-position m1) (marker-position m2))))",
    ),
    (
        "before_after_change_functions_args",
        "(let ((ev nil)) (setq-local before-change-functions (list (lambda (b e) (push (list 'bef b e) ev)))) (setq-local after-change-functions (list (lambda (b e l) (push (list 'aft b e l) ev)))) (insert \"hello\") (delete-region 2 4) (nreverse ev))",
    ),
    (
        "modification_hooks_on_text_property",
        "(let ((ev nil)) (insert (propertize \"abcd\" 'modification-hooks (list (lambda (b e) (push (list b e) ev))))) (goto-char 3) (insert \"Z\") (nreverse ev))",
    ),
    (
        "insert_in_front_hooks_and_behind_hooks",
        "(let ((ev nil)) (insert (propertize \"ab\" 'insert-in-front-hooks (list (lambda (b e) (push (list 'front b e) ev))) 'insert-behind-hooks (list (lambda (b e) (push (list 'behind b e) ev))))) (goto-char 1) (insert \"X\") (goto-char (point-max)) (insert \"Y\") (nreverse ev))",
    ),
    (
        "raw_unibyte_bytes_in_multibyte_buffer",
        "(progn (set-buffer-multibyte t) (insert (string-to-multibyte \"\\377\\200abc\")) (list (multibyte-string-p (buffer-string)) (length (buffer-string)) (aref (buffer-string) 0) (aref (buffer-string) 1) (position-bytes (point-max))))",
    ),
    (
        "overlay_evaporate_and_priority",
        "(progn (insert \"abcdef\") (let ((o1 (make-overlay 2 5)) (o2 (make-overlay 2 5))) (overlay-put o1 'face 'bold) (overlay-put o1 'priority 10) (overlay-put o2 'face 'italic) (overlay-put o2 'priority 20) (overlay-put o1 'evaporate t) (let ((before (get-char-property 3 'face))) (delete-region 2 5) (list before (overlay-buffer o1) (overlay-buffer o2)))))",
    ),
    (
        "narrow_save_restriction_and_excursion",
        "(progn (insert \"0123456789\") (goto-char 5) (narrow-to-region 3 8) (save-restriction (widen) (save-excursion (goto-char 1) (insert \"AA\"))) (list (point) (point-min) (point-max) (buffer-string)))",
    ),
    (
        "specpdl_unwind_protect_and_condition_case",
        "(let ((log nil) (x 1)) (condition-case e (let ((x 2)) (unwind-protect (progn (push (list 'in x) log) (signal 'user-error '(\"boom\"))) (push (list 'unwind x) log))) (user-error (push (list 'caught x (cadr e)) log))) (nreverse log))",
    ),
    (
        "keymap_parent_and_remapping",
        "(let ((p (make-sparse-keymap)) (c (make-sparse-keymap))) (define-key p [remap forward-char] 'next-line) (define-key p \"a\" 'forward-char) (set-keymap-parent c p) (list (lookup-key c \"a\") (command-remapping 'forward-char nil (list c))))",
    ),
    (
        "syntax_property_override_with_regex",
        "(progn (insert \"a-b\") (put-text-property 2 3 'syntax-table (string-to-syntax \"w\")) (let ((parse-sexp-lookup-properties t)) (goto-char 1) (list (re-search-forward \"\\\\<a-b\\\\>\" nil t) (match-string 0))))",
    ),
    (
        "char_table_parent_and_extra_slots",
        "(let* ((p (make-char-table 'generic 'defp)) (c (make-char-table 'generic nil))) (set-char-table-parent c p) (set-char-table-range c '(?a . ?c) 'hit) (list (aref c ?b) (aref c ?z) (char-table-parent c)))",
    ),
    (
        "buffer_local_let_binding_switch_buffer",
        "(let ((b1 (generate-new-buffer \" *bl1*\")) (b2 (generate-new-buffer \" *bl2*\"))) (unwind-protect (progn (defvar bm-audit--blv 'global) (make-variable-buffer-local 'bm-audit--blv) (with-current-buffer b1 (setq bm-audit--blv 'v1)) (with-current-buffer b2 (setq bm-audit--blv 'v2)) (with-current-buffer b1 (let ((bm-audit--blv 'let1)) (list bm-audit--blv (with-current-buffer b2 bm-audit--blv))))) (kill-buffer b1) (kill-buffer b2)))",
    ),
    (
        "field_boundaries_minibuffer_style",
        "(progn (insert (propertize \"Prompt: \" 'field t 'rear-nonsticky t) \"hello world\") (goto-char (point-max)) (list (field-beginning) (field-end) (constrain-to-field 1 (point-max))))",
    ),
    (
        "read_only_and_inhibit_read_only",
        "(progn (insert (propertize \"ro\" 'read-only t) \"ok\") (goto-char 2) (let ((e1 (condition-case e (progn (insert \"x\") 'noerr) (error (car e)))) (e2 (let ((inhibit-read-only t)) (insert \"y\") 'ok))) (list e1 e2 (buffer-string))))",
    ),
    (
        "undo_boundary_and_primitive_undo",
        "(progn (buffer-enable-undo) (setq buffer-undo-list nil) (insert \"abc\") (undo-boundary) (insert \"def\") (undo-boundary) (let ((tail (primitive-undo 1 buffer-undo-list))) (list (buffer-string) (consp tail))))",
    ),
    (
        "window_split_and_frame_root_window",
        "(let* ((f (selected-frame)) (rw (frame-root-window f)) (w1 (selected-window)) (w2 (split-window w1))) (unwind-protect (list (windowp rw) (eq (frame-root-window w2) (frame-root-window f)) (>= (length (window-list f)) 2)) (delete-window w2)))",
    ),
    # --- Clean-room architectural trapdoor probes (from independent Emacs src audits) ---
    (
        "let_shadows_buffer_binding_p",
        "(progn (defvar bm-audit--lsbb 'glob) (make-variable-buffer-local 'bm-audit--lsbb) (let ((bm-audit--lsbb 'tmp)) (setq bm-audit--lsbb 'mut)) (list (local-variable-p 'bm-audit--lsbb) bm-audit--lsbb))",
    ),
    (
        "defvar_inside_let_mutates_specpdl_old_value",
        "(progn (makunbound 'bm-audit--dvil) (let ((bm-audit--dvil 'inner)) (eval '(defvar bm-audit--dvil 'toplevel)) (list bm-audit--dvil (default-toplevel-value 'bm-audit--dvil))) (list (boundp 'bm-audit--dvil) (symbol-value 'bm-audit--dvil)))",
    ),
    (
        "handler_bind_non_unwinding_and_skip_conditions",
        "(let ((seen nil)) (condition-case e (handler-bind ((user-error (lambda (err) (push (list 'hb1 (car err)) seen))) (error (lambda (err) (push (list 'hb2 (car err)) seen)))) (signal 'user-error '(\"x\"))) (user-error (push (list 'cc (car e)) seen))) (nreverse seen))",
    ),
    (
        "condition_case_success_clause",
        "(condition-case e (+ 20 22) (error 'bad) (:success (* e 2)))",
    ),
    (
        "symbols_with_pos_transparent_eq",
        "(let* ((symbols-with-pos-enabled t) (swp (position-symbol 'foo 12))) (list (symbolp swp) (bare-symbol-p swp) (symbol-with-pos-p swp) (eq 'foo swp) (symbol-with-pos-pos swp)))",
    ),
    (
        "keyword_self_set_and_custom_obarray_mutability",
        "(let* ((ob (obarray-make 7)) (k (intern \":custom-k\" ob))) (set :audit-kw :audit-kw) (set k 99) (list (symbol-value :audit-kw) (condition-case e (set :audit-kw 1) (error (car e))) (symbol-value k)))",
    ),
    (
        "quit_flag_masked_inside_unwind_protect",
        "(let ((ran nil)) (let ((inhibit-quit t)) (setq quit-flag t) (unwind-protect nil (setq ran (list 'inside quit-flag))) (list ran quit-flag (progn (setq quit-flag nil) 'cleared))))",
    ),
    (
        "substitute_command_keys_real_expansion",
        "(let ((s (substitute-command-keys \"\\\\[forward-char]\"))) (list (stringp s) (not (string= s \"\\\\[forward-char]\")) s))",
    ),
    (
        "backtrace_frame_non_nil_inside_call",
        "(let ((res (funcall (lambda () (consp (backtrace-frame 0)))))) res)",
    ),
    (
        "face_attributes_as_vector_respects_plist",
        "(let ((v (face-attributes-as-vector '(:weight bold :height 140)))) (list (vectorp v) (aref v 5) (aref v 4)))",
    ),
    (
        "internal_copy_lisp_face_copies_attributes",
        "(progn (make-face 'bm-audit--fsrc) (make-face 'bm-audit--fdst) (set-face-attribute 'bm-audit--fsrc nil :weight 'bold :slant 'italic) (internal-copy-lisp-face 'bm-audit--fsrc 'bm-audit--fdst nil nil) (list (face-attribute 'bm-audit--fdst :weight) (face-attribute 'bm-audit--fdst :slant)))",
    ),
    (
        "text_property_default_nonsticky_and_category_alias",
        "(progn (put 'bm-audit--cat 'my-prop 'from-cat) (insert (propertize \"ab\" 'category 'bm-audit--cat 'display \"X\")) (goto-char (point-max)) (insert \"c\") (list (get-text-property 1 'my-prop) (get-text-property 3 'display)))",
    ),
    (
        "inhibit_read_only_list_and_text_prop_hole",
        "(progn (setq buffer-read-only t) (let ((inhibit-read-only t)) (insert (propertize \"hole\" 'inhibit-read-only t) \"wall\")) (goto-char 2) (let ((r1 (condition-case e (progn (insert \"!\") 'ok) (error (car e))))) (goto-char 6) (let ((r2 (condition-case e (progn (insert \"?\") 'ok) (error (car e))))) (list r1 r2 (buffer-string)))))",
    ),
    (
        "labeled_with_restriction_prevents_widen",
        "(progn (insert \"0123456789\") (with-restriction 3 8 :label 'bm-lbl (widen) (list (point-min) (point-max) (buffer-string))))",
    ),
    (
        "modify_category_entry_live_in_regex",
        "(let ((ct (copy-category-table))) (define-category ?Q \"audit-q\" ct) (modify-category-entry ?z ?Q ct) (with-category-table ct (insert \"abzcd\") (goto-char 1) (list (re-search-forward \"\\\\cQ\" nil t) (match-string 0))))",
    ),
    (
        "after_change_functions_error_resets_hook",
        "(let ((err-sym nil)) (setq-local after-change-functions (list (lambda (_b _e _l) (error \"boom-hook\")))) (condition-case e (insert \"x\") (error (setq err-sym (car e)))) (list err-sym after-change-functions))",
    ),
    (
        "keymap_menu_item_filter_fallthrough",
        "(let ((parent (make-sparse-keymap)) (child (make-sparse-keymap))) (define-key parent \"x\" 'parent-cmd) (define-key child \"x\" '(menu-item \"\" child-cmd :filter (lambda (_) nil))) (set-keymap-parent child parent) (lookup-key child \"x\"))",
    ),
    (
        "composed_prefix_keymap_merges_minor_and_local",
        "(let ((m1 (make-sparse-keymap)) (m2 (make-sparse-keymap))) (define-key m1 (kbd \"C-c a\") 'cmd-a) (define-key m2 (kbd \"C-c b\") 'cmd-b) (use-local-map m1) (let ((minor-mode-map-alist (list (cons t m2)))) (list (key-binding (kbd \"C-c a\")) (key-binding (kbd \"C-c b\")))))",
    ),
    (
        "get_pos_property_respects_stickiness_and_overlay",
        "(progn (insert (propertize \"ab\" 'foo 1 'rear-nonsticky '(foo)) \"cd\") (let ((ov (make-overlay 3 5 nil nil t))) (overlay-put ov 'bar 2) (list (get-pos-property 3 'foo) (get-pos-property 5 'bar))))",
    ),
    (
        "combine_after_change_calls_coalesces",
        "(let ((calls 0)) (setq-local after-change-functions (list (lambda (_b _e _l) (setq calls (1+ calls))))) (combine-after-change-calls (insert \"a\") (insert \"b\") (insert \"c\")) calls)",
    ),
]


def gen_random_step(rng: random.Random) -> str:
    choice = rng.randrange(14)
    if choice == 0:
        s = rng.choice(["abc", "x", "1234", "αβγ", "a\nb", ""])
        return f'(insert "{s}")'
    if choice == 1:
        s = rng.choice(["P", "Q1", "rr"])
        prop = rng.choice(["'face 'bold", "'read-only t", "'field t", "'foo 42"])
        sticky = rng.choice(["", " 'rear-nonsticky t", " 'front-sticky t", " 'front-sticky '(face) 'rear-nonsticky '(face)"])
        return f'(insert (propertize "{s}" {prop}{sticky}))'
    if choice == 2:
        delta = rng.choice([-3, -1, 0, 1, 2, 5])
        return f"(goto-char (max (point-min) (min (point-max) (+ (point) {delta}))))"
    if choice == 3:
        return "(when (> (point-max) (point-min)) (let ((a (point-min)) (b (min (point-max) (+ (point-min) 2)))) (delete-region a b)))"
    if choice == 4:
        return "(when (> (- (point-max) (point-min)) 2) (narrow-to-region (+ (point-min) 1) (- (point-max) 1)))"
    if choice == 5:
        return "(widen)"
    if choice == 6:
        prop = rng.choice(["'face 'italic", "'priority 5", "'evaporate t", "'before-string \"*\""])
        return f"(when (> (point-max) (point-min)) (let ((ov (make-overlay (point-min) (point-max)))) (overlay-put ov {prop})))"
    if choice == 7:
        return "(when (> (point-max) (point-min)) (put-text-property (point-min) (point-max) 'tag 'v1))"
    if choice == 8:
        return "(when (> (point-max) (point-min)) (remove-text-properties (point-min) (point-max) '(tag nil face nil)))"
    if choice == 9:
        return "(let ((m (copy-marker (point) t))) (insert \"M\") (marker-position m))"
    if choice == 10:
        pat = rng.choice(["a", "[0-9]+", "α", "^.*$"])
        return f'(save-excursion (goto-char (point-min)) (list (re-search-forward "{pat}" nil t) (match-beginning 0) (match-end 0)))'
    if choice == 11:
        return "(let ((inhibit-read-only t)) (insert \"!\"))"
    if choice == 12:
        return "(field-beginning (point))"
    return "(buffer-substring (point-min) (point-max))"


def shrink_steps(steps: list[str], ora: EmacsRpcWorker, bm: EmacsRpcWorker) -> list[str]:
    """Delta-debugging shrinker: reduces a failing sequence of Elisp steps to a minimal repro."""
    cur = list(steps)
    changed = True
    while changed and len(cur) > 1:
        changed = False
        for i in range(len(cur)):
            cand = cur[:i] + cur[i + 1 :]
            expr = "(progn " + " ".join(cand) + ")"
            if ora.eval_expr(expr) != bm.eval_expr(expr):
                cur = cand
                changed = True
                break
    return cur


def run_probe_diff_fuzz(
    bm_bin: pathlib.Path,
    oracle_bin: pathlib.Path,
    seed: int = 42,
    iters: int = 120,
    planted_bug: bool = False,
) -> dict[str, Any]:
    ora = EmacsRpcWorker(oracle_bin, planted_bug=False)
    bm = EmacsRpcWorker(bm_bin, planted_bug=planted_bug)
    try:
        targeted_results = []
        targeted_diffs = []
        for name, expr in TARGETED_C_INVARIANTS:
            ro = ora.eval_expr(expr)
            rb = bm.eval_expr(expr)
            ok = ro == rb
            targeted_results.append({"name": name, "match": ok})
            if not ok:
                targeted_diffs.append({
                    "name": name,
                    "expr": expr,
                    "oracle": ro[:400],
                    "bloodmacs": rb[:400],
                })

        rng = random.Random(seed)
        fuzz_diffs = []
        seen_signatures: set[str] = set()
        t0 = time.monotonic()
        for idx in range(iters):
            n_steps = rng.randint(3, 8)
            steps = [gen_random_step(rng) for _ in range(n_steps)]
            expr = "(progn " + " ".join(steps) + ")"
            ro = ora.eval_expr(expr)
            rb = bm.eval_expr(expr)
            if ro != rb:
                shrunk = shrink_steps(steps, ora, bm)
                shrunk_expr = "(progn " + " ".join(shrunk) + ")"
                ro_s = ora.eval_expr(shrunk_expr)
                rb_s = bm.eval_expr(shrunk_expr)
                sig = hashlib.sha1((shrunk_expr + "|" + ro_s[:120] + "|" + rb_s[:120]).encode()).hexdigest()[:12]
                if sig not in seen_signatures:
                    seen_signatures.add(sig)
                    fuzz_diffs.append({
                        "iter": idx,
                        "orig_steps": len(steps),
                        "shrunk_steps": len(shrunk),
                        "repro": shrunk_expr,
                        "oracle": ro_s[:350],
                        "bloodmacs": rb_s[:350],
                    })
        elapsed = time.monotonic() - t0
        return {
            "targeted_total": len(TARGETED_C_INVARIANTS),
            "targeted_pass": sum(1 for r in targeted_results if r["match"]),
            "targeted_diffs": targeted_diffs,
            "fuzz_iters": iters,
            "fuzz_elapsed_s": round(elapsed, 2),
            "fuzz_unique_diffs_count": len(fuzz_diffs),
            "fuzz_unique_diffs": fuzz_diffs[:15],
        }
    finally:
        ora.close()
        bm.close()


# =============================================================================
# PROBE 3: UPSTREAM EMACS/TEST DIFFERENTIAL RUNNER + ROOT-CAUSE CLUSTERER
# =============================================================================

ERT_FAIL_RE = re.compile(r"^\s*FAILED\s+\d+/\d+\s+(\S+)", re.M)
ERT_ERR_SIG_RE = re.compile(r"\((?:ert-test-failed|void-function|void-variable|wrong-type-argument|wrong-number-of-arguments|invalid-function|file-missing|error|args-out-of-range|setting-constant|invalid-read-syntax)[^\n]{0,120}")
ERT_SUMMARY_RE = re.compile(r"Ran\s+(\d+)\s+tests,\s+(\d+)\s+results as expected,\s+(\d+)\s+unexpected")


def run_single_ert_file(bin_path: pathlib.Path, test_file: pathlib.Path, timeout: float = 12.0) -> dict[str, Any]:
    cmd = [
        str(bin_path), "-Q", "--batch",
        "-L", str(EMACS_TEST),
        "-L", str(test_file.parent),
        "-l", str(test_file),
        "-f", "ert-run-tests-batch-and-exit",
    ]
    rc, out, err = run_cmd(cmd, timeout=timeout)
    combined = (out + "\n" + err).strip()
    m = ERT_SUMMARY_RE.search(combined)
    ran, exp, unx = (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else (0, 0, 0)
    failed_tests = ERT_FAIL_RE.findall(combined)
    # Extract a root-cause signature for clustering
    if rc == 124:
        root_sig = "TIMEOUT"
    elif rc == 0 and unx == 0:
        root_sig = "PASS"
    else:
        sig_m = ERT_ERR_SIG_RE.search(combined)
        if sig_m:
            # Normalize noisy addresses/numbers for clustering
            root_sig = re.sub(r"0x[0-9a-fA-F]+", "0xADDR", sig_m.group(0)).strip()
            root_sig = re.sub(r"\s+", " ", root_sig)[:100]
        else:
            last_lines = [l.strip() for l in combined.splitlines() if l.strip()]
            root_sig = (last_lines[-1][:100] if last_lines else f"EXIT_{rc}")
    return {
        "rc": rc,
        "ran": ran,
        "expected": exp,
        "unexpected": unx,
        "failed_tests": failed_tests[:20],
        "root_sig": root_sig,
    }


def run_probe_ert_diff(
    bm_bin: pathlib.Path,
    oracle_bin: pathlib.Path,
    suite: str = "lisp",
    limit: int = 30,
    timeout: float = 12.0,
) -> dict[str, Any]:
    if suite == "src":
        files = sorted((EMACS_TEST / "src").glob("*-tests.el"))
    elif suite == "lisp":
        # Prioritize high-signal core Elisp / real-package libraries under emacs/test/lisp/
        priority_dirs = [
            EMACS_TEST / "lisp/minibuffer-tests.el",
            EMACS_TEST / "lisp/window-tests.el",
            EMACS_TEST / "lisp/simple-tests.el",
            EMACS_TEST / "lisp/subr-tests.el",
            EMACS_TEST / "lisp/files-tests.el",
            EMACS_TEST / "lisp/faces-tests.el",
            EMACS_TEST / "lisp/font-lock-tests.el",
            EMACS_TEST / "lisp/replace-tests.el",
            EMACS_TEST / "lisp/isearch-tests.el",
            EMACS_TEST / "lisp/dired-tests.el",
            EMACS_TEST / "lisp/tab-bar-tests.el",
            EMACS_TEST / "lisp/frame-tests.el",
            EMACS_TEST / "lisp/emacs-lisp",
            EMACS_TEST / "lisp/progmodes",
            EMACS_TEST / "lisp/textmodes",
        ]
        chosen: list[pathlib.Path] = []
        seen: set[pathlib.Path] = set()
        for item in priority_dirs:
            if item.is_file() and item not in seen:
                chosen.append(item)
                seen.add(item)
            elif item.is_dir():
                for f in sorted(item.glob("*-tests.el")):
                    if f not in seen:
                        chosen.append(f)
                        seen.add(f)
        for f in sorted((EMACS_TEST / "lisp").rglob("*-tests.el")):
            if f not in seen:
                chosen.append(f)
                seen.add(f)
        files = chosen
    elif suite == "lisp-editor":
        files = sorted((EMACS_TEST / "lisp").glob("*-tests.el"))
        for sub in ("progmodes", "textmodes", "vc", "net"):
            d = EMACS_TEST / "lisp" / sub
            if d.is_dir():
                files.extend(sorted(d.glob("*-tests.el")))

    else:
        files = sorted(EMACS_TEST.rglob("*-tests.el"))

    files = files[:limit]
    oracle_pass = 0
    bm_match_pass = 0
    divergences = []
    clusters: dict[str, list[str]] = collections.defaultdict(list)
    t0 = time.monotonic()

    for f in files:
        rel = str(f.relative_to(EMACS_TEST))
        ro = run_single_ert_file(oracle_bin, f, timeout=timeout)
        if ro["rc"] != 0 or ro["unexpected"] > 0 or ro["ran"] == 0:
            # Skip tests that don't cleanly pass on Oracle itself
            continue
        oracle_pass += 1
        rb = run_single_ert_file(bm_bin, f, timeout=timeout)
        if rb["rc"] == 0 and rb["unexpected"] == 0 and rb["ran"] == ro["ran"]:
            bm_match_pass += 1
        else:
            cluster_key = rb["root_sig"]
            if rb["rc"] == 0 and rb["ran"] != ro["ran"]:
                cluster_key = f"TEST_COUNT_MISMATCH (ora={ro['ran']} bm={rb['ran']})"
            clusters[cluster_key].append(rel)
            divergences.append({
                "file": rel,
                "oracle_ran": ro["ran"],
                "bm_rc": rb["rc"],
                "bm_ran": rb["ran"],
                "bm_expected": rb["expected"],
                "bm_unexpected": rb["unexpected"],
                "root_sig": cluster_key,
                "failed_sample": rb["failed_tests"][:5],
            })

    ranked_clusters = [
        {"root_sig": k, "affected_files_count": len(v), "files": v[:10]}
        for k, v in sorted(clusters.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]
    return {
        "suite": suite,
        "files_scanned": len(files),
        "oracle_clean_pass_files": oracle_pass,
        "bm_exact_parity_files": bm_match_pass,
        "bm_divergent_files": len(divergences),
        "elapsed_s": round(time.monotonic() - t0, 2),
        "top_root_cause_clusters": ranked_clusters[:15],
        "divergences": divergences[:30],
    }


# =============================================================================
# PROBE 4: ANTI-THEATER CALIBRATION (Oracle vs Oracle == 0, Planted-Bug > 0)
# =============================================================================

def run_probe_calibrate(oracle_bin: pathlib.Path) -> dict[str, Any]:
    o_vs_o = run_probe_diff_fuzz(oracle_bin, oracle_bin, seed=7, iters=30, planted_bug=False)
    o_vs_bug = run_probe_diff_fuzz(oracle_bin, oracle_bin, seed=7, iters=30, planted_bug=True)
    zero_fp = (
        o_vs_o["targeted_pass"] == o_vs_o["targeted_total"]
        and o_vs_o["fuzz_unique_diffs_count"] == 0
    )
    caught_planted = (
        o_vs_bug["targeted_pass"] < o_vs_bug["targeted_total"]
        or o_vs_bug["fuzz_unique_diffs_count"] > 0
    )
    return {
        "oracle_vs_oracle_zero_false_positives": zero_fp,
        "oracle_vs_oracle_targeted": f"{o_vs_o['targeted_pass']}/{o_vs_o['targeted_total']}",
        "oracle_vs_oracle_fuzz_diffs": o_vs_o["fuzz_unique_diffs_count"],
        "planted_bug_caught": caught_planted,
        "planted_bug_fuzz_diffs": o_vs_bug["fuzz_unique_diffs_count"],
        "status": "PASS" if (zero_fp and caught_planted) else "FAIL",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Bloodmacs Differential Oracle Audit Engine PoC")
    ap.add_argument("cmd", choices=["surface", "diff-fuzz", "ert-diff", "calibrate", "all"])
    ap.add_argument("--bm", type=pathlib.Path, default=BM_BIN)
    ap.add_argument("--oracle", type=pathlib.Path, default=ORACLE_BIN)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--iters", type=int, default=120)
    ap.add_argument("--suite", choices=["src", "lisp", "lisp-editor", "all"], default="lisp")
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--timeout", type=float, default=12.0)
    ap.add_argument("--json", type=pathlib.Path, default=None)
    args = ap.parse_args()

    report: dict[str, Any] = {}
    if args.cmd in ("calibrate", "all"):
        print("=== [Probe 4] Anti-Theater Calibration ===", flush=True)
        report["calibrate"] = run_probe_calibrate(args.oracle)
        print(json.dumps(report["calibrate"], indent=2), flush=True)

    if args.cmd in ("surface", "all"):
        print("\n=== [Probe 1] Deep Surface Contract & Static Stub Scanner ===", flush=True)
        report["surface"] = run_probe_surface(args.bm, args.oracle)
        s = report["surface"]
        print(
            f"Subrs: ORA={s['oracle_subr_count']} BM={s['bm_subr_count']} "
            f"missing={s['missing_subrs_count']} arity_diff={s['arity_mismatches_count']} "
            f"interactive_diff={s['interactive_mismatches_count']}",
            flush=True,
        )
        print(
            f"Defvars: unbound={s['var_unbound_count']} value_diff={s['var_value_mismatches_count']} "
            f"| Duplicate subrs={s['duplicate_subr_registrations_count']} "
            f"| Static trivial Blood stubs={s['static_trivial_stubs_count']}",
            flush=True,
        )

    if args.cmd in ("diff-fuzz", "all"):
        print(f"\n=== [Probe 2] Persistent RPC Differential Fuzzer (iters={args.iters}) ===", flush=True)
        report["diff_fuzz"] = run_probe_diff_fuzz(args.bm, args.oracle, seed=args.seed, iters=args.iters)
        df = report["diff_fuzz"]
        print(
            f"Targeted C-Invariants: {df['targeted_pass']}/{df['targeted_total']} match | "
            f"Random fuzz ({df['fuzz_iters']} iters in {df['fuzz_elapsed_s']}s): "
            f"{df['fuzz_unique_diffs_count']} unique shrunk divergences",
            flush=True,
        )

    if args.cmd in ("ert-diff", "all"):
        print(f"\n=== [Probe 3] Upstream emacs/test/ Differential Runner (suite={args.suite}, limit={args.limit}) ===", flush=True)
        report["ert_diff"] = run_probe_ert_diff(args.bm, args.oracle, suite=args.suite, limit=args.limit, timeout=args.timeout)
        ed = report["ert_diff"]
        print(
            f"Scanned={ed['files_scanned']} OracleCleanPass={ed['oracle_clean_pass_files']} "
            f"BMExactParity={ed['bm_exact_parity_files']} Divergent={ed['bm_divergent_files']} "
            f"({ed['elapsed_s']}s)",
            flush=True,
        )

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2))
        print(f"\nWrote JSON report to {args.json}", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
