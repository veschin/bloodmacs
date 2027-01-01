#!/usr/bin/env python3
"""Production live --daemon+emacsclient, C-ABI v32 + threads, and .el/.elc/.eln parity suite.

Task 19 (W0 Stage 6) — closes BS-04 Cells C2+C3 and META-05 on pinned GNU Emacs 32.0.50.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
ORACLE_CLIENT = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacsclient"
ORACLE_INCLUDE = REPO_ROOT / "artifacts" / "oracle" / "install" / "include"
COV_BIN_DEFAULT = REPO_ROOT / "artifacts" / "benchmarks" / "oracle_cov_build" / "src" / "emacs"

PROBE_SRC = REPO_ROOT / "scripts" / "e2e_xray" / "c_abi_probe" / "isotope_abi_probe.c"
PROBE_SO = REPO_ROOT / "artifacts" / "benchmarks" / "isotope_abi_probe.so"
OUT_JSON = REPO_ROOT / "e2e_xray_out" / "nonbatch_daemon_cabi_suite.json"
PROFRAW_DIR = REPO_ROOT / "e2e_xray_out" / "cov_profraw"

MARKER = "@@ISOTOPE_JSON@@"

CABI_THREADS_EL = r""";;; cabi_threads.el --- C-ABI v32 & threads probe -*- lexical-binding: t; -*-
(require 'json)
(require 'cl-lib)

(defun isotope-make-uptrs-once (n)
  "Create N user_ptr values in a nested frame so none stay pinned by locals."
  (let ((all-valid t))
    (dotimes (i n)
      (let ((u (isotope-abi-user-ptr-create (+ 100 i))))
        (unless (eq (type-of u) 'user-ptr)
          (setq all-valid nil))))
    all-valid))

(let* ((so-path (getenv "ISOTOPE_PROBE_SO"))
       (_loaded (module-load so-path))
       (feat-ok (not (null (featurep 'isotope-abi-probe))))
       (abi-ver (isotope-abi-version))
       (upper-hello (isotope-abi-str-upper "Hello, Isotope v32!"))
       (upper-empty (isotope-abi-str-upper ""))
       (vec (vector 2 -3 5 7))
       (vec-sum (isotope-abi-vec-sum-and-scale vec 4))
       (fin-before (isotope-abi-finalizer-count))
       (uptrs-valid (isotope-make-uptrs-once 5))
       (_gc1 (progn (make-vector 1024 nil) (garbage-collect)))
       (_gc2 (garbage-collect))
       (fin-after (isotope-abi-finalizer-count))
       (fin-delta (- fin-after fin-before))
       (sig-err (condition-case err
                    (progn (isotope-abi-signal-error "isotope-boom") 'no-error)
                  (error (list (symbol-name (car err)) (cadr err)))))
       (sig-type-str (condition-case err
                         (progn (isotope-abi-str-upper 123) 'no-error)
                       (wrong-type-argument (symbol-name (car err)))))
       (sig-type-vec (condition-case err
                         (progn (isotope-abi-vec-sum-and-scale [1 "bad"] 2) 'no-error)
                       (wrong-type-argument (symbol-name (car err)))))
       (pipe-out "")
       (pipe-bytes 0)
       (_pipe (let ((proc (make-pipe-process
                           :name "iso-abi-pipe"
                           :noquery t
                           :coding 'utf-8-unix
                           :filter (lambda (_p chunk)
                                     (setq pipe-out (concat pipe-out chunk))))))
                (unwind-protect
                    (progn
                      (setq pipe-bytes (isotope-abi-open-channel proc))
                      (let ((iters 0))
                        (while (and (< iters 20)
                                    (not (string-match-p "ISOTOPE_PIPE_OK\n" pipe-out))
                                    (process-live-p proc))
                          (accept-process-output proc 0.2)
                          (setq iters (1+ iters)))
                        ;; Drain any trailing buffered bytes after EOF.
                        (accept-process-output proc 0.1)))
                  (when (process-live-p proc)
                    (delete-process proc)))))
       (mtx (make-mutex "iso-mtx"))
       (cv (make-condition-variable mtx "iso-cv"))
       (turn 0)
       (counter 0)
       (order nil)
       (threads
        (mapcar
         (lambda (id)
           (make-thread
            (lambda ()
              (dotimes (r 3)
                (with-mutex mtx
                  (while (/= (% turn 4) id)
                    (condition-wait cv))
                  (setq counter (+ counter (+ (* r 10) id 1)))
                  (push id order)
                  (setq turn (1+ turn))
                  (condition-notify cv t))
                (thread-yield))
              (+ 100 id))
            (format "iso-worker-%d" id)))
         '(0 1 2 3)))
       (join-results (mapcar #'thread-join threads))
       (payload
        `((feature_loaded . ,(if feat-ok t :false))
          (abi_version . ,abi-ver)
          (str_upper_hello . ,upper-hello)
          (str_upper_empty . ,upper-empty)
          (vec_sum_original . ,vec-sum)
          (vec_scaled . ,(vconcat vec))
          (user_ptr_valid . ,(if uptrs-valid t :false))
          (finalizer_before . ,fin-before)
          (finalizer_after . ,fin-after)
          (finalizer_delta . ,fin-delta)
          (signal_error . ,(vconcat sig-err))
          (signal_str_wrong_type . ,sig-type-str)
          (signal_vec_wrong_type . ,sig-type-vec)
          (pipe_bytes_written . ,pipe-bytes)
          (pipe_output . ,pipe-out)
          (thread_turn_final . ,turn)
          (thread_counter . ,counter)
          (thread_order . ,(vconcat (nreverse order)))
          (thread_join_results . ,(vconcat join-results)))))
  (princ (concat "@@ISOTOPE_JSON@@" (json-serialize payload) "\n")))
"""

PARITY_MODULE_EL = r""";;; isotope_parity_mod.el --- META-05 .el/.elc/.eln parity test -*- lexical-binding: t; -*-

(require 'cl-lib)

(defvar isotope-parity--dyn 10)

(defun isotope-parity--make-counter (start step)
  (let ((acc start))
    (lambda (extra)
      (setq acc (+ acc step extra))
      acc)))

(defun isotope-parity--curry-mul (k)
  (lambda (x) (* k x)))

(defun isotope-parity-run ()
  "Exercise closures, cl-loop, dynamic binding, unwind-protect, errors, buffers, regex, and hash-tables."
  (let* (;; 1. Lexical closures & higher-order functions
         (ctr (isotope-parity--make-counter 5 3))
         (c1 (funcall ctr 1))
         (c2 (funcall ctr 4))
         (mul7 (isotope-parity--curry-mul 7))
         (mapped (mapcar mul7 '(1 2 3 4)))
         (reduced (cl-reduce #'+ mapped :initial-value 0))
         ;; 2. cl-loop
         (loop-sum (cl-loop for i from 1 to 10
                            when (cl-oddp i)
                            sum (* i i)))
         (loop-evens (cl-loop for i from 0 to 12 by 2
                              if (= (% i 4) 0)
                              collect i))
         (loop-max (cl-loop for x in '(4 19 -3 27 8) maximize x))
         ;; 3. Dynamic binding vs lexical capture
         (lex-val 100)
         (lex-fn (lambda () lex-val))
         (dyn-fn (lambda () isotope-parity--dyn))
         (dyn-res (let ((lex-val 999)
                        (isotope-parity--dyn 42))
                    (list (funcall lex-fn)
                          (funcall dyn-fn)
                          (+ lex-val isotope-parity--dyn))))
         (dyn-after isotope-parity--dyn)
         ;; 4. unwind-protect (normal + error exit)
         (uwp-log nil)
         (uwp-normal (unwind-protect
                         (progn (push "body-ok" uwp-log) 'ok)
                       (push "clean-ok" uwp-log)))
         (uwp-err (condition-case err
                      (unwind-protect
                          (progn
                            (push "body-err" uwp-log)
                            (signal 'error '("uwp-boom")))
                        (push "clean-err" uwp-log))
                    (error (list (symbol-name (car err)) (cadr err)))))
         ;; 5. condition-case (arith-error + custom error)
         (cc-arith (condition-case err
                       (/ 1 0)
                     (arith-error (symbol-name (car err)))))
         (cc-custom (condition-case err
                        (error "fmt-%d-%s" 32 "ok")
                      (error (list (symbol-name (car err)) (cadr err)))))
         ;; 6. Buffer narrowing & edits
         (buf-res (with-temp-buffer
                    (insert "alpha=1\nbeta=2\ngamma=3\n")
                    (goto-char (point-min))
                    (search-forward "beta=2")
                    (let ((beg (match-beginning 0))
                          (end (match-end 0)))
                      (let ((narrow-pair
                             (save-restriction
                               (narrow-to-region beg end)
                               (goto-char (point-min))
                               (let ((narrow-txt (buffer-string)))
                                 (while (re-search-forward "[0-9]+" nil t)
                                   (replace-match "200"))
                                 (list narrow-txt (buffer-string))))))
                        (goto-char (point-min))
                        (forward-line 2)
                        (delete-region (point) (point-max))
                        `((narrow . ,(vconcat narrow-pair))
                          (widened . ,(buffer-string)))))))
         ;; 7. Regex matching & replacement
         (rx-sample "item-42:alpha, item-7:beta")
         (rx-match (when (string-match "item-\\([0-9]+\\):\\([a-z]+\\)" rx-sample)
                     (list (match-string 0 rx-sample)
                           (match-string 1 rx-sample)
                           (match-string 2 rx-sample))))
         (rx-replaced (replace-regexp-in-string
                       "item-\\([0-9]+\\)"
                       (lambda (m)
                         (format "ID[%d]" (* 2 (string-to-number (match-string 1 m)))))
                       rx-sample))
         ;; 8. Hash tables
         (ht (make-hash-table :test 'equal))
         (_ht-ops (progn
                    (puthash "k1" 10 ht)
                    (puthash "k2" 20 ht)
                    (puthash "k3" 30 ht)
                    (remhash "k2" ht)
                    (puthash "k1" (+ (gethash "k1" ht) 5) ht)))
         (ht-pairs nil)
         (_ht-map (maphash (lambda (k v) (push (cons k v) ht-pairs)) ht))
         (ht-sorted (sort ht-pairs (lambda (a b) (string< (car a) (car b))))))
    `((closures . ((c1 . ,c1)
                   (c2 . ,c2)
                   (mapped . ,(vconcat mapped))
                   (reduced . ,reduced)))
      (cl_loop . ((sum . ,loop-sum)
                  (evens . ,(vconcat loop-evens))
                  (max . ,loop-max)))
      (dynamic . ((inside . ,(vconcat dyn-res))
                  (after . ,dyn-after)))
      (unwind_protect . ((normal . ,(symbol-name uwp-normal))
                         (err . ,(vconcat uwp-err))
                         (log . ,(vconcat (nreverse uwp-log)))))
      (condition_case . ((arith . ,cc-arith)
                         (custom . ,(vconcat cc-custom))))
      (buffer . ,buf-res)
      (regex . ((match . ,(vconcat rx-match))
                (replaced . ,rx-replaced)))
      (hash_table . ((count . ,(hash-table-count ht))
                     (missing . ,(if (gethash "k2" ht) t :false))
                     (entries . ,(vconcat (mapcar (lambda (p) (vector (car p) (cdr p)))
                                                  ht-sorted))))))))
"""


def make_isolated_env(home_dir: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    for key in (
        "DISPLAY",
        "WAYLAND_DISPLAY",
        "DBUS_SESSION_BUS_ADDRESS",
        "EMACS_SOCKET_NAME",
        "SERVER_NAME",
        "INSIDE_EMACS",
        "LLVM_PROFILE_FILE",
    ):
        env.pop(key, None)
    (home_dir / ".config").mkdir(parents=True, exist_ok=True)
    (home_dir / ".cache").mkdir(parents=True, exist_ok=True)
    (home_dir / ".local" / "share").mkdir(parents=True, exist_ok=True)
    env["HOME"] = str(home_dir)
    env["XDG_CONFIG_HOME"] = str(home_dir / ".config")
    env["XDG_CACHE_HOME"] = str(home_dir / ".cache")
    env["XDG_DATA_HOME"] = str(home_dir / ".local" / "share")
    env["TERM"] = "dumb"
    if extra:
        env.update(extra)
    return env


def run_cmd(
    cmd: list[str],
    env: dict[str, str],
    timeout: float = 60.0,
) -> dict[str, Any]:
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        return {
            "rc": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "wall_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return {
            "rc": 124,
            "stdout": out,
            "stderr": err,
            "wall_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "timed_out": True,
        }


def parse_marked_json(stdout: str) -> dict[str, Any]:
    for line in stdout.splitlines():
        if line.startswith(MARKER):
            return json.loads(line[len(MARKER) :])
    raise ValueError(f"Missing {MARKER} line in stdout (len={len(stdout)})")


def compile_probe_so() -> dict[str, Any]:
    if not PROBE_SRC.is_file():
        raise FileNotFoundError(f"Missing probe source: {PROBE_SRC}")
    if not (ORACLE_INCLUDE / "emacs-module.h").is_file():
        raise FileNotFoundError(f"Missing oracle header: {ORACLE_INCLUDE / 'emacs-module.h'}")
    PROBE_SO.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "gcc",
        "-O2",
        "-shared",
        "-fPIC",
        "-Wall",
        "-Wextra",
        "-Werror",
        f"-I{ORACLE_INCLUDE}",
        str(PROBE_SRC),
        "-o",
        str(PROBE_SO),
    ]
    res = run_cmd(cmd, os.environ.copy(), timeout=60.0)
    ok = res["rc"] == 0 and PROBE_SO.is_file() and PROBE_SO.stat().st_size > 0
    return {
        "passed": ok,
        "cmd": cmd,
        "rc": res["rc"],
        "stderr": res["stderr"].strip(),
        "so_path": str(PROBE_SO.relative_to(REPO_ROOT)),
        "so_bytes": PROBE_SO.stat().st_size if PROBE_SO.is_file() else 0,
        "wall_ms": res["wall_ms"],
    }


def _kill_process_group(proc: subprocess.Popen[bytes], sig: int) -> None:
    try:
        os.killpg(proc.pid, sig)
    except ProcessLookupError:
        pass
    except PermissionError:
        try:
            proc.send_signal(sig)
        except ProcessLookupError:
            pass


def run_daemon_emacsclient(
    emacs_bin: Path,
    client_bin: Path,
    extra_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Sub-suite 1: isolated --fg-daemon + 4 sequential emacsclient stateful calls + clean shutdown."""
    t0 = time.monotonic()
    calls: dict[str, Any] = {}
    errors: list[str] = []
    daemon_rc: int | None = None
    sock_removed = False
    forced_kill = False

    with tempfile.TemporaryDirectory(prefix="iso_d_", dir="/tmp") as td:
        td_path = Path(td)
        sock_path = td_path / "srv"
        home_dir = td_path / "home"
        env = make_isolated_env(home_dir, extra_env)

        with tempfile.TemporaryFile() as f_out, tempfile.TemporaryFile() as f_err:
            proc = subprocess.Popen(
                [str(emacs_bin), "-Q", f"--fg-daemon={sock_path}"],
                cwd=str(REPO_ROOT),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=f_out,
                stderr=f_err,
                start_new_session=True,
            )
            try:
                deadline = time.monotonic() + 25.0
                while not sock_path.exists():
                    if proc.poll() is not None:
                        raise RuntimeError(f"Daemon exited early with rc={proc.returncode}")
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"Daemon socket did not appear within 25s: {sock_path}")
                    time.sleep(0.05)

                expr1 = (
                    "(progn "
                    "(defvar isotope-daemon-counter 10) "
                    "(defvar isotope-daemon-timer-fired nil) "
                    "(with-current-buffer (get-buffer-create \"*isotope-daemon*\") "
                    "(erase-buffer) (insert \"step1\")) "
                    "(run-at-time 0.05 nil "
                    "(lambda () "
                    "(setq isotope-daemon-timer-fired t) "
                    "(setq isotope-daemon-counter (+ isotope-daemon-counter 100)) "
                    "(with-current-buffer (get-buffer-create \"*isotope-daemon*\") "
                    "(goto-char (point-max)) (insert \":timer\")))) "
                    "(list (not (null (daemonp))) isotope-daemon-counter "
                    "(with-current-buffer \"*isotope-daemon*\" "
                    "(buffer-substring-no-properties (point-min) (point-max)))))"
                )
                r1 = run_cmd([str(client_bin), "-s", str(sock_path), "--eval", expr1], env, timeout=20.0)
                calls["call1"] = {"rc": r1["rc"], "out": r1["stdout"].strip(), "err": r1["stderr"].strip()}
                if r1["rc"] != 0:
                    errors.append(f"call1 rc={r1['rc']}: {r1['stderr'].strip()}")

                expr2 = (
                    "(progn "
                    "(let ((deadline (+ (float-time) 3.0))) "
                    "(while (and (not isotope-daemon-timer-fired) (< (float-time) deadline)) "
                    "(accept-process-output nil 0.02))) "
                    "(setq isotope-daemon-counter (+ isotope-daemon-counter 7)) "
                    "(with-current-buffer \"*isotope-daemon*\" "
                    "(goto-char (point-max)) (insert \":step2\")) "
                    "(list isotope-daemon-timer-fired isotope-daemon-counter "
                    "(with-current-buffer \"*isotope-daemon*\" "
                    "(buffer-substring-no-properties (point-min) (point-max)))))"
                )
                r2 = run_cmd([str(client_bin), "-s", str(sock_path), "--eval", expr2], env, timeout=20.0)
                calls["call2"] = {"rc": r2["rc"], "out": r2["stdout"].strip(), "err": r2["stderr"].strip()}
                if r2["rc"] != 0:
                    errors.append(f"call2 rc={r2['rc']}: {r2['stderr'].strip()}")

                expr3 = (
                    "(progn "
                    "(setq isotope-daemon-counter (* isotope-daemon-counter 2)) "
                    "(with-current-buffer \"*isotope-daemon*\" "
                    "(goto-char (point-max)) (insert \":step3\")) "
                    "(list isotope-daemon-counter "
                    "(with-current-buffer \"*isotope-daemon*\" "
                    "(buffer-substring-no-properties (point-min) (point-max)))))"
                )
                r3 = run_cmd([str(client_bin), "-s", str(sock_path), "--eval", expr3], env, timeout=20.0)
                calls["call3"] = {"rc": r3["rc"], "out": r3["stdout"].strip(), "err": r3["stderr"].strip()}
                if r3["rc"] != 0:
                    errors.append(f"call3 rc={r3['rc']}: {r3['stderr'].strip()}")

                # kill-emacs terminates the daemon synchronously; emacsclient may report disconnect.
                r4 = run_cmd([str(client_bin), "-s", str(sock_path), "--eval", "(kill-emacs 0)"], env, timeout=15.0)
                calls["call4_shutdown"] = {"rc": r4["rc"], "out": r4["stdout"].strip(), "err": r4["stderr"].strip()}

                try:
                    daemon_rc = proc.wait(timeout=15.0)
                except subprocess.TimeoutExpired:
                    errors.append("daemon did not exit within 15s after (kill-emacs 0)")
                    forced_kill = True
                    _kill_process_group(proc, signal.SIGTERM)
                    try:
                        daemon_rc = proc.wait(timeout=3.0)
                    except subprocess.TimeoutExpired:
                        _kill_process_group(proc, signal.SIGKILL)
                        daemon_rc = proc.wait(timeout=5.0)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{type(exc).__name__}: {exc}")
            finally:
                if proc.poll() is None:
                    forced_kill = True
                    _kill_process_group(proc, signal.SIGTERM)
                    try:
                        daemon_rc = proc.wait(timeout=3.0)
                    except subprocess.TimeoutExpired:
                        _kill_process_group(proc, signal.SIGKILL)
                        daemon_rc = proc.wait(timeout=5.0)
                else:
                    daemon_rc = proc.returncode
                sock_removed = not sock_path.exists()
                f_err.seek(0)
                daemon_stderr = f_err.read().decode("utf-8", errors="replace").strip()

    contract = {
        "call1": calls.get("call1", {}).get("out"),
        "call2": calls.get("call2", {}).get("out"),
        "call3": calls.get("call3", {}).get("out"),
        "daemon_exit_code": daemon_rc,
        "socket_removed": sock_removed,
        "forced_kill": forced_kill,
    }
    expected = {
        "call1": '(t 10 "step1")',
        "call2": '(t 117 "step1:timer:step2")',
        "call3": '(234 "step1:timer:step2:step3")',
        "daemon_exit_code": 0,
        "socket_removed": True,
        "forced_kill": False,
    }
    passed = (not errors) and (contract == expected)
    return {
        "passed": passed,
        "contract": contract,
        "expected": expected,
        "calls": calls,
        "errors": errors,
        "daemon_stderr": daemon_stderr[:1000],
        "wall_ms": round((time.monotonic() - t0) * 1000.0, 2),
    }


def run_cabi_v32_and_threads(
    emacs_bin: Path,
    extra_env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Sub-suite 2: load isotope_abi_probe.so, verify all C-ABI v32 functions + 4 concurrent threads."""
    t0 = time.monotonic()
    errors: list[str] = []
    contract: dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="iso_cabi_", dir="/tmp") as td:
        td_path = Path(td)
        home_dir = td_path / "home"
        el_path = td_path / "cabi_threads.el"
        el_path.write_text(CABI_THREADS_EL, encoding="utf-8")

        env_extra = dict(extra_env or {})
        env_extra["ISOTOPE_PROBE_SO"] = str(PROBE_SO)
        env = make_isolated_env(home_dir, env_extra)

        res = run_cmd([str(emacs_bin), "-Q", "--batch", "-l", str(el_path)], env, timeout=60.0)
        if res["rc"] != 0:
            errors.append(f"emacs rc={res['rc']}: {res['stderr'].strip()[:800]}")
        else:
            try:
                contract = parse_marked_json(res["stdout"])
            except Exception as exc:  # noqa: BLE001
                errors.append(f"parse error: {exc}; stderr={res['stderr'].strip()[:500]}")

    expected = {
        "feature_loaded": True,
        "abi_version": 32,
        "str_upper_hello": "HELLO, ISOTOPE V32!",
        "str_upper_empty": "",
        "vec_sum_original": 11,
        "vec_scaled": [8, -12, 20, 28],
        "user_ptr_valid": True,
        "finalizer_before": 0,
        "finalizer_after": 5,
        "finalizer_delta": 5,
        "signal_error": ["error", "isotope-boom"],
        "signal_str_wrong_type": "wrong-type-argument",
        "signal_vec_wrong_type": "wrong-type-argument",
        "pipe_bytes_written": 16,
        "pipe_output": "ISOTOPE_PIPE_OK\n",
        "thread_turn_final": 12,
        "thread_counter": 150,
        "thread_order": [0, 1, 2, 3, 0, 1, 2, 3, 0, 1, 2, 3],
        "thread_join_results": [100, 101, 102, 103],
    }

    if contract:
        # Exact match for everything; also allow finalizer_delta >= 1? No, assert exact 5 first.
        if contract != expected:
            for k, exp_v in expected.items():
                got_v = contract.get(k)
                if got_v != exp_v:
                    errors.append(f"mismatch {k}: got={got_v!r} expected={exp_v!r}")

    passed = (not errors) and (contract == expected)
    return {
        "passed": passed,
        "contract": contract,
        "expected": expected,
        "errors": errors,
        "wall_ms": round((time.monotonic() - t0) * 1000.0, 2),
    }


def _run_parity_mode(
    emacs_bin: Path,
    env: dict[str, str],
    load_path: Path,
    expected_kind: str,
    timeout: float = 60.0,
) -> tuple[dict[str, Any] | None, str | None]:
    pred_check = {
        "interpreted": "(and (not (byte-code-function-p fn)) (not (native-comp-function-p fn)))",
        "elc": "(byte-code-function-p fn)",
        "eln": "(native-comp-function-p fn)",
    }[expected_kind]
    eval_expr = (
        f"(progn "
        f"(require 'json) "
        f"(setq native-comp-jit-compilation nil) "
        f"(load {json.dumps(str(load_path))} nil t t) "
        f"(let* ((fn (symbol-function 'isotope-parity-run)) "
        f"(kind-ok {pred_check}) "
        f"(res (isotope-parity-run))) "
        f"(unless kind-ok (error \"Unexpected function kind for {expected_kind}: %S\" (type-of fn))) "
        f"(princ (concat \"{MARKER}\" (json-serialize res) \"\\n\"))))"
    )
    res = run_cmd([str(emacs_bin), "-Q", "--batch", "--eval", eval_expr], env, timeout=timeout)
    if res["rc"] != 0:
        return None, f"{expected_kind} rc={res['rc']}: {res['stderr'].strip()[:800]}"
    try:
        return parse_marked_json(res["stdout"]), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{expected_kind} parse error: {exc}; stderr={res['stderr'].strip()[:500]}"


def run_elc_eln_parity(
    emacs_bin: Path,
    extra_env: dict[str, str] | None = None,
    allow_missing_native_comp: bool = False,
) -> dict[str, Any]:
    """Sub-suite 3 (META-05): compare interpreted .el, byte-compiled .elc, and native-compiled .eln."""
    t0 = time.monotonic()
    errors: list[str] = []
    mode_results: dict[str, dict[str, Any] | None] = {"el": None, "elc": None, "eln": None}
    eln_skipped_reason: str | None = None

    with tempfile.TemporaryDirectory(prefix="iso_parity_", dir="/tmp") as td:
        td_path = Path(td)
        home_dir = td_path / "home"
        el_path = td_path / "isotope_parity_mod.el"
        elc_path = td_path / "isotope_parity_mod.elc"
        eln_path = td_path / "isotope_parity_mod.eln"
        el_path.write_text(PARITY_MODULE_EL, encoding="utf-8")

        env = make_isolated_env(home_dir, extra_env)

        # Mode A: interpreted .el (run BEFORE creating .elc/.eln)
        el_data, err = _run_parity_mode(emacs_bin, env, el_path, "interpreted", timeout=60.0)
        mode_results["el"] = el_data
        if err:
            errors.append(err)

        # Compile and run Mode B: byte-compiled .elc
        bc_expr = (
            f"(progn "
            f"(setq native-comp-jit-compilation nil) "
            f"(let ((ok (byte-compile-file {json.dumps(str(el_path))}))) "
            f"(unless ok (error \"byte-compile-file failed\"))))"
        )
        bc_res = run_cmd([str(emacs_bin), "-Q", "--batch", "--eval", bc_expr], env, timeout=60.0)
        if bc_res["rc"] != 0 or not elc_path.is_file():
            errors.append(f"byte-compile failed rc={bc_res['rc']}: {bc_res['stderr'].strip()[:800]}")
        else:
            elc_data, err = _run_parity_mode(emacs_bin, env, elc_path, "elc", timeout=60.0)
            mode_results["elc"] = elc_data
            if err:
                errors.append(err)

        # Check native-comp availability and run Mode C: native-compiled .eln
        nc_chk = run_cmd(
            [str(emacs_bin), "-Q", "--batch", "--eval", "(princ (if (and (fboundp 'native-comp-available-p) (native-comp-available-p)) \"YES\" \"NO\"))"],
            env,
            timeout=30.0,
        )
        has_native_comp = nc_chk["rc"] == 0 and nc_chk["stdout"].strip() == "YES"
        if not has_native_comp:
            if allow_missing_native_comp:
                eln_skipped_reason = "native-comp-available-p returned nil on coverage binary"
            else:
                errors.append("native-comp-available-p returned nil on pinned oracle")
        else:
            nc_expr = (
                f"(progn "
                f"(setq native-comp-jit-compilation nil) "
                f"(setq native-comp-async-report-warnings-errors 'silent) "
                f"(native-compile {json.dumps(str(el_path))} {json.dumps(str(eln_path))}))"
            )
            nc_res = run_cmd([str(emacs_bin), "-Q", "--batch", "--eval", nc_expr], env, timeout=120.0)
            if nc_res["rc"] != 0 or not eln_path.is_file():
                errors.append(f"native-compile failed rc={nc_res['rc']}: {nc_res['stderr'].strip()[:800]}")
            else:
                eln_data, err = _run_parity_mode(emacs_bin, env, eln_path, "eln", timeout=60.0)
                mode_results["eln"] = eln_data
                if err:
                    errors.append(err)

    el_ok = mode_results["el"] is not None
    elc_ok = mode_results["elc"] is not None
    eln_ok = mode_results["eln"] is not None

    el_eq_elc = el_ok and elc_ok and (mode_results["el"] == mode_results["elc"])
    el_eq_eln = el_ok and eln_ok and (mode_results["el"] == mode_results["eln"])

    if el_ok and elc_ok and not el_eq_elc:
        errors.append("mismatch between interpreted .el and byte-compiled .elc")
    if el_ok and eln_ok and not el_eq_eln:
        errors.append("mismatch between interpreted .el and native-compiled .eln")

    if allow_missing_native_comp and eln_skipped_reason:
        passed = (not errors) and el_eq_elc
    else:
        passed = (not errors) and el_eq_elc and el_eq_eln

    return {
        "passed": passed,
        "el_eq_elc": el_eq_elc,
        "el_eq_eln": el_eq_eln,
        "eln_skipped_reason": eln_skipped_reason,
        "contract": mode_results["el"] if el_ok else {},
        "modes_present": {"el": el_ok, "elc": elc_ok, "eln": eln_ok},
        "errors": errors,
        "wall_ms": round((time.monotonic() - t0) * 1000.0, 2),
    }


def run_coverage_pass(cov_bin: Path) -> dict[str, Any]:
    """Run all 3 sub-suites against instrumented oracle binary and emit .profraw files."""
    if not cov_bin.is_file():
        return {"available": False, "passed": False, "reason": f"coverage binary not found: {cov_bin}"}

    PROFRAW_DIR.mkdir(parents=True, exist_ok=True)
    for stale in PROFRAW_DIR.glob("daemon_cabi_*.profraw"):
        stale.unlink()

    d_res = run_daemon_emacsclient(
        cov_bin,
        ORACLE_CLIENT,
        extra_env={"LLVM_PROFILE_FILE": str(PROFRAW_DIR / "daemon_cabi_daemon_%p.profraw")},
    )
    c_res = run_cabi_v32_and_threads(
        cov_bin,
        extra_env={"LLVM_PROFILE_FILE": str(PROFRAW_DIR / "daemon_cabi_cabi_%p.profraw")},
    )
    p_res = run_elc_eln_parity(
        cov_bin,
        extra_env={"LLVM_PROFILE_FILE": str(PROFRAW_DIR / "daemon_cabi_elc_eln_%p.profraw")},
        allow_missing_native_comp=True,
    )

    profraws = sorted(PROFRAW_DIR.glob("daemon_cabi_*.profraw"))
    profraw_entries = [
        {"file": str(p.relative_to(REPO_ROOT)), "bytes": p.stat().st_size}
        for p in profraws
        if p.stat().st_size > 0
    ]

    passed = bool(d_res["passed"] and c_res["passed"] and p_res["passed"] and len(profraw_entries) > 0)
    return {
        "available": True,
        "passed": passed,
        "cov_bin": str(cov_bin.relative_to(REPO_ROOT)) if cov_bin.is_relative_to(REPO_ROOT) else str(cov_bin),
        "profraw_count": len(profraw_entries),
        "profraw_files": profraw_entries,
        "subsuites": {
            "daemon": {"passed": d_res["passed"], "errors": d_res["errors"], "wall_ms": d_res["wall_ms"]},
            "cabi_threads": {"passed": c_res["passed"], "errors": c_res["errors"], "wall_ms": c_res["wall_ms"]},
            "elc_eln_parity": {
                "passed": p_res["passed"],
                "eln_skipped_reason": p_res["eln_skipped_reason"],
                "errors": p_res["errors"],
                "wall_ms": p_res["wall_ms"],
            },
        },
    }


def cmd_run(cov_bin: Path) -> int:
    if not ORACLE_BIN.is_file():
        print(f"ERROR: missing pinned oracle binary: {ORACLE_BIN}", file=sys.stderr)
        return 1
    if not ORACLE_CLIENT.is_file():
        print(f"ERROR: missing pinned emacsclient binary: {ORACLE_CLIENT}", file=sys.stderr)
        return 1

    compile_info = compile_probe_so()
    if not compile_info["passed"]:
        print(f"ERROR: failed to compile {PROBE_SRC}: {compile_info['stderr']}", file=sys.stderr)
        return 1

    # Run 2x on pinned oracle for strict determinism verification.
    d1 = run_daemon_emacsclient(ORACLE_BIN, ORACLE_CLIENT)
    d2 = run_daemon_emacsclient(ORACLE_BIN, ORACLE_CLIENT)
    daemon_det = bool(d1["passed"] and d2["passed"] and d1["contract"] == d2["contract"])

    c1 = run_cabi_v32_and_threads(ORACLE_BIN)
    c2 = run_cabi_v32_and_threads(ORACLE_BIN)
    cabi_det = bool(c1["passed"] and c2["passed"] and c1["contract"] == c2["contract"])

    p1 = run_elc_eln_parity(ORACLE_BIN)
    p2 = run_elc_eln_parity(ORACLE_BIN)
    parity_det = bool(p1["passed"] and p2["passed"] and p1["contract"] == p2["contract"])

    cov_info = run_coverage_pass(cov_bin)

    daemon_passed = bool(d1["passed"] and d2["passed"])
    cabi_passed = bool(c1["passed"] and c2["passed"])
    parity_passed = bool(p1["passed"] and p2["passed"])
    deterministic = bool(daemon_det and cabi_det and parity_det)
    all_passed = bool(
        compile_info["passed"]
        and daemon_passed
        and cabi_passed
        and parity_passed
        and deterministic
        and (cov_info["passed"] if cov_info.get("available") else True)
    )

    report = {
        "schema_version": 1,
        "suite": "nonbatch_daemon_cabi_suite",
        "oracle_bin": str(ORACLE_BIN.relative_to(REPO_ROOT)),
        "emacsclient_bin": str(ORACLE_CLIENT.relative_to(REPO_ROOT)),
        "probe_compile": compile_info,
        "passed": all_passed,
        "daemon_passed": daemon_passed,
        "cabi_threads_passed": cabi_passed,
        "elc_eln_parity_passed": parity_passed,
        "deterministic": deterministic,
        "determinism_by_contour": {
            "daemon": daemon_det,
            "cabi_threads": cabi_det,
            "elc_eln_parity": parity_det,
        },
        "contours": {
            "daemon": d1,
            "cabi_threads": c1,
            "elc_eln_parity": p1,
        },
        "meta_05": {
            "passed": parity_passed and parity_det,
            "el_eq_elc": p1["el_eq_elc"],
            "el_eq_eln": p1["el_eq_eln"],
        },
        "coverage_pass": cov_info,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(
        f"daemon={daemon_passed}(det={daemon_det}) "
        f"cabi_threads={cabi_passed}(det={cabi_det}) "
        f"elc_eln_parity={parity_passed}(det={parity_det}) "
        f"cov_profraws={cov_info.get('profraw_count', 0)} "
        f"passed={all_passed} -> {OUT_JSON.relative_to(REPO_ROOT)}"
    )
    if not all_passed:
        for name, sub in (("daemon_r1", d1), ("daemon_r2", d2), ("cabi_r1", c1), ("cabi_r2", c2), ("parity_r1", p1), ("parity_r2", p2)):
            if sub["errors"]:
                print(f"  [{name}] {sub['errors']}", file=sys.stderr)
        if cov_info.get("available") and not cov_info.get("passed"):
            print(f"  [coverage] {cov_info.get('subsuites')}", file=sys.stderr)
    return 0 if all_passed else 1


def cmd_verify() -> int:
    if not OUT_JSON.is_file() or OUT_JSON.stat().st_size == 0:
        print(f"FAIL: missing or empty report: {OUT_JSON}", file=sys.stderr)
        return 1
    try:
        report = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL: invalid JSON in {OUT_JSON}: {exc}", file=sys.stderr)
        return 1

    failures: list[str] = []
    for key in (
        "passed",
        "daemon_passed",
        "cabi_threads_passed",
        "elc_eln_parity_passed",
        "deterministic",
    ):
        if report.get(key) is not True:
            failures.append(f"top-level {key!r} is {report.get(key)!r}, expected True")

    contours = report.get("contours")
    if not isinstance(contours, dict):
        failures.append("missing 'contours' dict")
    else:
        for name in ("daemon", "cabi_threads", "elc_eln_parity"):
            node = contours.get(name)
            if not isinstance(node, dict) or node.get("passed") is not True:
                failures.append(f"contours.{name}.passed is not True")
            elif not isinstance(node.get("contract"), dict) or not node["contract"]:
                failures.append(f"contours.{name}.contract is missing or empty")

    daemon_c = (contours or {}).get("daemon", {}).get("contract", {}) if isinstance(contours, dict) else {}
    if daemon_c.get("socket_removed") is not True:
        failures.append("daemon socket was not removed cleanly")
    if daemon_c.get("daemon_exit_code") != 0:
        failures.append(f"daemon_exit_code={daemon_c.get('daemon_exit_code')!r}, expected 0")

    cabi_c = (contours or {}).get("cabi_threads", {}).get("contract", {}) if isinstance(contours, dict) else {}
    if cabi_c.get("finalizer_delta", 0) < 1:
        failures.append(f"cabi finalizer_delta={cabi_c.get('finalizer_delta')!r}, expected >= 1")
    if cabi_c.get("signal_error") != ["error", "isotope-boom"]:
        failures.append(f"cabi signal_error={cabi_c.get('signal_error')!r}, expected ['error', 'isotope-boom']")
    if cabi_c.get("pipe_output") != "ISOTOPE_PIPE_OK\n":
        failures.append(f"cabi pipe_output={cabi_c.get('pipe_output')!r}")

    meta05 = report.get("meta_05")
    if not isinstance(meta05, dict) or meta05.get("passed") is not True:
        failures.append("meta_05.passed is not True")
    elif not (meta05.get("el_eq_elc") is True and meta05.get("el_eq_eln") is True):
        failures.append("meta_05 parity flags el_eq_elc/el_eq_eln are not both True")

    if not PROBE_SO.is_file() or PROBE_SO.stat().st_size == 0:
        failures.append(f"compiled probe missing or empty: {PROBE_SO}")

    if failures:
        for msg in failures:
            print(f"FAIL: {msg}", file=sys.stderr)
        return 1

    print(
        f"OK: {OUT_JSON.relative_to(REPO_ROOT)} verified "
        f"(daemon=PASS, cabi_threads=PASS, elc_eln_parity=PASS, deterministic=True)"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run", action="store_true", help="Compile probe .so, run all suites 2x + coverage pass, write JSON report")
    group.add_argument("--verify", action="store_true", help="Validate e2e_xray_out/nonbatch_daemon_cabi_suite.json")
    parser.add_argument(
        "--cov-bin",
        type=Path,
        default=COV_BIN_DEFAULT,
        help="Path to LLVM-instrumented Oracle Emacs binary for .profraw generation",
    )
    args = parser.parse_args()
    if args.run:
        return cmd_run(args.cov_bin)
    return cmd_verify()


if __name__ == "__main__":
    raise SystemExit(main())
