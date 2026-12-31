#!/usr/bin/env python3
"""PoC-H6: Real Daily Workflow End-to-End Audit (Bloodmacs vs Oracle GNU Emacs 32.0.50).

Verifies 6 real daily workflows deterministically with zero hacks and strict
headless isolation (all GUI runs use `env -u WAYLAND_DISPLAY GDK_BACKEND=x11 xvfb-run -a`):
  1. 1_heavy_json_open_fold_nav_edit      : 28.75 MiB formatted JSON open/nav/edit/hs-hide-block/hs-show-block
  2. 2_magit_47_loaddefs_md5              : loaddefs-generate over magit (47 files) with MD5 parity vs Oracle
  3. 3_native_eln_recursive_and_multifile : 2-file recursive + helper .eln compile/load/execute parity
  4. 4_async_subprocess_pipe_and_timer    : real async subprocess chunk stream + run-at-time + sentinel parity
  5. 5_tui_nw_pty_edit_and_quit           : real PTY -Q -nw visit .el, font-lock SGR, mode-line, edit, C-x C-s, C-x C-c
  6. 6_gui_xvfb_headless_zero_stdout_leak : headless Xvfb GUI frame creation, window-system=pgtk, 0 stdout leak, clean exit

Usage:
  nice -n 19 python3 scripts/audit/poc_h6_daily_workflow.py --strict
  nice -n 19 python3 scripts/audit/poc_h6_daily_workflow.py --json
"""

from __future__ import annotations

import argparse
import fcntl
import glob
import hashlib
import json
import os
import pathlib
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DEFAULT_BM = ROOT / "artifacts/tools/bloodmacs"
DEFAULT_ORACLE = ROOT / "artifacts/oracle/install/bin/emacs"
MAGIT_LISP_DIR = pathlib.Path("/home/veschin/.config/emacs/.local/straight/repos/magit/lisp")
SGR_COLOR_RE = re.compile(
    r"\x1b\[(?:[0-9;]*;)?(?:3[0-7]|4[0-7]|9[0-7]|10[0-7]|38;[25];[0-9;]+|48;[25];[0-9;]+)(?:;[0-9;]*)*m"
)
ANSI_STRIP_RE = re.compile(r"\x1b(?:\[[0-9;?]*[A-Za-z]|\][^\x07]*\x07|\([A-Za-z0-9]|=|>|[78])")


def _lowprio_env(*, strip_gui: bool = False, x11_headless: bool = False) -> dict[str, str]:
    env = os.environ.copy()
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    if strip_gui or x11_headless:
        env.pop("WAYLAND_DISPLAY", None)
    if x11_headless:
        env["GDK_BACKEND"] = "x11"
    return env


def _run(
    cmd: list[str],
    *,
    env: dict[str, str] | None = None,
    timeout: float = 30.0,
) -> tuple[int, str, str, float]:
    t0 = time.monotonic()
    p = subprocess.run(
        ["nice", "-n", "19", *cmd],
        cwd=ROOT,
        env=env if env is not None else _lowprio_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    dt_ms = (time.monotonic() - t0) * 1000.0
    return p.returncode, p.stdout, p.stderr, dt_ms


def _elisp_quote_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def check_1_heavy_json(bm: pathlib.Path, ora: pathlib.Path) -> dict[str, Any]:
    target = int(28.75 * 1024 * 1024)
    chunk = (
        "  {\n"
        '    "id": 1000,\n'
        '    "name": "bloodmacs-daily-record",\n'
        '    "active": true,\n'
        '    "tags": ["alpha", "beta", "gamma"],\n'
        '    "payload": {"x": 123, "y": 456, "msg": "hello world"}\n'
        "  },\n"
    )
    t_total0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="bm_h6_json_") as td:
        jp = os.path.join(td, "heavy.json")
        with open(jp, "w", encoding="utf-8") as f:
            f.write("[\n")
            written = 2
            while written + len(chunk) + 4 < target:
                f.write(chunk)
                written += len(chunk)
            f.write('  {"id": -1, "tail": true}\n]\n')
        size_bytes = os.path.getsize(jp)
        jp_q = _elisp_quote_str(jp)
        elisp = (
            "(progn "
            "(setq large-file-warning-threshold nil) "
            f"(let* ((t0 (float-time)) (buf (find-file-noselect {jp_q})) "
            "(open-ms (* 1000.0 (- (float-time) t0)))) "
            "(with-current-buffer buf "
            "(let* ((orig (buffer-size)) "
            "(mode major-mode) "
            "(_1 (goto-char (/ orig 2))) (mid (point)) "
            "(_2 (goto-char (point-max))) (end (point)) "
            "(_3 (goto-char 1)) "
            "(_4 (require 'hideshow)) "
            "(_5 (hs-minor-mode 1)) "
            "(tf (float-time)) "
            "(_6 (hs-hide-block)) "
            "(fold-ms (* 1000.0 (- (float-time) tf))) "
            "(ovs-hidden (length (overlays-in 1 128))) "
            "(_7 (hs-show-block)) "
            "(ovs-shown (length (overlays-in 1 128))) "
            "(_8 (goto-char 1)) "
            "(_9 (insert \"X\")) "
            "(edited-head (buffer-substring-no-properties 1 3)) "
            "(_10 (delete-char -1)) "
            "(final-size (buffer-size)) "
            "(final-head (buffer-substring-no-properties 1 3))) "
            '(princ (format "%S|%d|%d|%d|%d|%d|%d|%S|%S|%.1f|%.1f" '
            "mode orig mid end ovs-hidden ovs-shown final-size "
            "edited-head final-head open-ms fold-ms)))) "
            "(kill-buffer buf)))"
        )
        rc_b, out_b, err_b, ms_b = _run([str(bm), "-Q", "--batch", "--eval", elisp], timeout=25.0)
        rc_o, out_o, err_o, ms_o = _run([str(ora), "-Q", "--batch", "--eval", elisp], timeout=25.0)
        total_s = time.monotonic() - t_total0
        b_parts = out_b.strip().split("|")
        o_parts = out_o.strip().split("|")
        # Compare semantic fields (everything except trailing open-ms/fold-ms)
        sem_ok = (
            rc_b == 0
            and rc_o == 0
            and len(b_parts) == 11
            and len(o_parts) == 11
            and b_parts[:9] == o_parts[:9]
            and b_parts[1] == b_parts[6]
            and int(b_parts[4]) >= 1
            and int(b_parts[5]) == 0
        )
        ok = sem_ok and ms_b < 15000.0
        detail = (
            f"{size_bytes / (1024 * 1024):.2f} MiB "
            f"bm={ms_b:.1f}ms (open={b_parts[9] if len(b_parts) == 11 else '?'}ms "
            f"fold={b_parts[10] if len(b_parts) == 11 else '?'}ms) "
            f"ora={ms_o:.1f}ms (open={o_parts[9] if len(o_parts) == 11 else '?'}ms "
            f"fold={o_parts[10] if len(o_parts) == 11 else '?'}ms) "
            f"mode={b_parts[0] if b_parts else '?'}"
        )
        if not ok:
            detail += f" FAIL(rc_b={rc_b},rc_o={rc_o},b={out_b[:120]!r},o={out_o[:120]!r},err_b={err_b[:120]!r})"
        return {
            "name": "1_heavy_json_open_fold_nav_edit",
            "pass": ok,
            "bm_ms": round(ms_b, 1),
            "oracle_ms": round(ms_o, 1),
            "total_s": round(total_s, 3),
            "size_bytes": size_bytes,
            "detail": detail,
        }


def check_2_magit_loaddefs_md5(bm: pathlib.Path, ora: pathlib.Path) -> dict[str, Any]:
    target_dir = MAGIT_LISP_DIR if MAGIT_LISP_DIR.is_dir() else (ROOT / "emacs/lisp/emacs-lisp")
    if not target_dir.is_dir():
        return {
            "name": "2_magit_47_loaddefs_md5",
            "pass": False,
            "bm_ms": 0.0,
            "oracle_ms": 0.0,
            "detail": f"source directory missing: {target_dir}",
        }
    el_count = len(glob.glob(str(target_dir / "*.el")))
    dir_q = _elisp_quote_str(str(target_dir))
    hashes: dict[str, str] = {}
    times: dict[str, float] = {}
    rcs: dict[str, int] = {}
    errs: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="bm_h6_ld_") as td:
        for key, bin_p in (("bm", bm), ("ora", ora)):
            sub_td = os.path.join(td, key)
            os.makedirs(sub_td, exist_ok=True)
            out_el = os.path.join(sub_td, "magit-autoloads.el")
            out_q = _elisp_quote_str(out_el)
            elisp = f"(progn (require 'loaddefs-gen) (loaddefs-generate {dir_q} {out_q}))"
            rc, _out, err, ms = _run([str(bin_p), "--batch", "--eval", elisp], timeout=30.0)
            rcs[key] = rc
            times[key] = ms
            errs[key] = err
            if os.path.exists(out_el):
                hashes[key] = hashlib.md5(pathlib.Path(out_el).read_bytes()).hexdigest()
            else:
                hashes[key] = "MISSING"
    ok = (
        rcs["bm"] == 0
        and rcs["ora"] == 0
        and hashes["bm"] != "MISSING"
        and hashes["bm"] == hashes["ora"]
    )
    label = "magit" if target_dir == MAGIT_LISP_DIR else "emacs-lisp"
    detail = f"{label}({el_count} .el) md5={hashes['bm']} bm={times['bm']:.1f}ms ora={times['ora']:.1f}ms"
    if not ok:
        detail += f" FAIL(rcs={rcs}, hashes={hashes}, err_bm={errs['bm'][:120]!r})"
    return {
        "name": "2_magit_47_loaddefs_md5",
        "pass": ok,
        "bm_ms": round(times["bm"], 1),
        "oracle_ms": round(times["ora"], 1),
        "files": el_count,
        "md5_bm": hashes["bm"],
        "md5_oracle": hashes["ora"],
        "detail": detail,
    }


def check_3_native_eln_multifile(bm: pathlib.Path, ora: pathlib.Path) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="bm_h6_eln_") as td:
        fa = os.path.join(td, "bm-h6-a.el")
        fb = os.path.join(td, "bm-h6-b.el")
        pathlib.Path(fa).write_text(
            ";;; bm-h6-a.el --- helper -*- lexical-binding: t; -*-\n"
            "(defun bm-h6-fib (n)\n"
            "  (if (< n 2) n (+ (bm-h6-fib (- n 1)) (bm-h6-fib (- n 2)))))\n"
            "(defun bm-h6-mul (a b) (* a b))\n"
            "(provide 'bm-h6-a)\n",
            encoding="utf-8",
        )
        pathlib.Path(fb).write_text(
            ";;; bm-h6-b.el --- caller -*- lexical-binding: t; -*-\n"
            "(require 'bm-h6-a)\n"
            "(defun bm-h6-run (n)\n"
            "  (let ((acc 0) (i 0))\n"
            "    (while (< i n)\n"
            "      (setq acc (+ acc (bm-h6-mul i 3)))\n"
            "      (setq i (1+ i)))\n"
            "    (list (bm-h6-fib 20) acc)))\n"
            "(provide 'bm-h6-b)\n",
            encoding="utf-8",
        )
        td_q = _elisp_quote_str(td)
        fa_q = _elisp_quote_str(fa)
        fb_q = _elisp_quote_str(fb)
        outs: dict[str, str] = {}
        times: dict[str, float] = {}
        rcs: dict[str, int] = {}
        errs: dict[str, str] = {}
        for key, bin_p in (("bm", bm), ("ora", ora)):
            ea_q = _elisp_quote_str(os.path.join(td, f"{key}-a.eln"))
            eb_q = _elisp_quote_str(os.path.join(td, f"{key}-b.eln"))
            elisp = (
                "(progn "
                f"(push {td_q} load-path) "
                f"(native-compile {fa_q} {ea_q}) "
                f"(native-compile {fb_q} {eb_q}) "
                f"(native-elisp-load {ea_q}) "
                f"(native-elisp-load {eb_q}) "
                '(princ (format "%S|%S|%S|%S" '
                "(subr-native-elisp-p (symbol-function 'bm-h6-fib)) "
                "(subr-native-elisp-p (symbol-function 'bm-h6-mul)) "
                "(subr-native-elisp-p (symbol-function 'bm-h6-run)) "
                "(bm-h6-run 100))))"
            )
            rc, out, err, ms = _run([str(bin_p), "-Q", "--batch", "--eval", elisp], timeout=60.0)
            rcs[key] = rc
            outs[key] = out.strip()
            times[key] = ms
            errs[key] = err
        expected = "t|t|t|(6765 14850)"
        ok = (
            rcs["bm"] == 0
            and rcs["ora"] == 0
            and outs["bm"] == expected
            and outs["ora"] == expected
            and "fiber" not in errs["bm"].lower()
        )
        detail = f"out={outs['bm']} bm={times['bm']:.1f}ms ora={times['ora']:.1f}ms"
        if not ok:
            detail += f" FAIL(rcs={rcs}, outs={outs}, err_bm={errs['bm'][:160]!r})"
        return {
            "name": "3_native_eln_recursive_and_multifile",
            "pass": ok,
            "bm_ms": round(times["bm"], 1),
            "oracle_ms": round(times["ora"], 1),
            "detail": detail,
        }


def check_4_async_subprocess_and_timer(bm: pathlib.Path, ora: pathlib.Path) -> dict[str, Any]:
    elisp = r"""(progn
  (let ((chunks nil) (sentinel-msg nil) (timer-fired nil) (done nil))
    (run-at-time 0.05 nil (lambda () (setq timer-fired t)))
    (let ((p (make-process
               :name "h6-proc"
               :command (list "python3" "-c" "import sys,time; [sys.stdout.write(f\"chunk-{i}\\n\") or sys.stdout.flush() or time.sleep(0.03) for i in range(4)]")
               :filter (lambda (_p s) (push s chunks))
               :sentinel (lambda (_p ev) (setq sentinel-msg ev done t)))))
      (let ((deadline (+ (float-time) 5.0)))
        (while (and (not done) (< (float-time) deadline))
          (accept-process-output p 0.1)))
      (let ((deadline (+ (float-time) 1.0)))
        (while (and (not timer-fired) (< (float-time) deadline))
          (accept-process-output nil 0.05)))
      (princ (format "%S|%S|%S"
                     (apply 'concat (nreverse chunks))
                     sentinel-msg
                     timer-fired)))))"""
    rc_b, out_b, err_b, ms_b = _run([str(bm), "-Q", "--batch", "--eval", elisp], timeout=15.0)
    rc_o, out_o, err_o, ms_o = _run([str(ora), "-Q", "--batch", "--eval", elisp], timeout=15.0)
    expected = '"chunk-0\nchunk-1\nchunk-2\nchunk-3\n"|"finished\n"|t'
    ok = (
        rc_b == 0
        and rc_o == 0
        and out_b == expected
        and out_o == expected
    )
    detail = f"bm={ms_b:.1f}ms ora={ms_o:.1f}ms match={out_b == out_o}"
    if not ok:
        detail += f" FAIL(rc_b={rc_b},rc_o={rc_o},b={out_b!r},o={out_o!r},err_b={err_b[:120]!r})"
    return {
        "name": "4_async_subprocess_pipe_and_timer",
        "pass": ok,
        "bm_ms": round(ms_b, 1),
        "oracle_ms": round(ms_o, 1),
        "detail": detail,
    }


def _pty_drain(master_fd: int, buf: bytearray, wait_s: float) -> None:
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        rem = max(0.01, min(0.1, deadline - time.monotonic()))
        r, _, _ = select.select([master_fd], [], [], rem)
        if not r:
            continue
        try:
            chunk = os.read(master_fd, 65536)
        except OSError:
            break
        if not chunk:
            break
        buf.extend(chunk)


def check_5_tui_nw_pty_edit_and_quit(bm: pathlib.Path) -> dict[str, Any]:
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="bm_h6_tui_") as td:
        sample = pathlib.Path(td) / "sample.el"
        original = (
            ";; Bloodmacs H6 TUI check\n"
            "(defun h6-add (a b)\n"
            '  "Add A and B."\n'
            "  (+ a b))\n"
        )
        sample.write_text(original, encoding="utf-8")
        master_fd, slave_fd = pty.openpty()
        fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        env = _lowprio_env(strip_gui=True)
        env["TERM"] = "xterm-256color"
        env["LINES"] = "24"
        env["COLUMNS"] = "80"
        proc = subprocess.Popen(
            ["nice", "-n", "19", str(bm), "-Q", "-nw", str(sample)],
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            env=env,
            cwd=ROOT,
            start_new_session=True,
            close_fds=True,
        )
        os.close(slave_fd)
        raw = bytearray()
        rc = -1
        try:
            # Wait for initial render containing file text and mode-line
            wait_deadline = time.monotonic() + 8.0
            while time.monotonic() < wait_deadline:
                _pty_drain(master_fd, raw, 0.25)
                plain_now = ANSI_STRIP_RE.sub("", raw.decode("utf-8", errors="replace"))
                if "h6-add" in plain_now and "sample.el" in plain_now:
                    break
            _pty_drain(master_fd, raw, 0.4)
            initial_ansi = raw.decode("utf-8", errors="replace")
            initial_plain = ANSI_STRIP_RE.sub("", initial_ansi)
            has_text = "h6-add" in initial_plain and "Bloodmacs H6 TUI check" in initial_plain
            has_modeline = "sample.el" in initial_plain
            has_fontlock_sgr = len(SGR_COLOR_RE.findall(initial_ansi)) >= 2

            # Edit at point (start of buffer): insert comment line, save (C-x C-s), quit (C-x C-c)
            os.write(master_fd, b";; edited-by-h6\r")
            _pty_drain(master_fd, raw, 0.35)
            os.write(master_fd, b"\x18\x13")  # C-x C-s
            _pty_drain(master_fd, raw, 0.6)
            os.write(master_fd, b"\x18\x03")  # C-x C-c
            try:
                rc = proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                rc = proc.wait(timeout=2.0)
        finally:
            try:
                os.close(master_fd)
            except OSError:
                pass
            if proc.poll() is None:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except OSError:
                    pass
                proc.wait(timeout=2.0)
        saved = sample.read_text(encoding="utf-8")
        expected_saved = ";; edited-by-h6\n" + original
        content_ok = saved == expected_saved
        ms = (time.monotonic() - t0) * 1000.0
        ok = rc == 0 and has_text and has_modeline and has_fontlock_sgr and content_ok
        detail = (
            f"rc={rc} text={has_text} modeline={has_modeline} "
            f"sgr_color={has_fontlock_sgr} saved_exact={content_ok} bm={ms:.1f}ms"
        )
        if not ok:
            detail += f" FAIL(saved={saved[:80]!r})"
        return {
            "name": "5_tui_nw_pty_edit_and_quit",
            "pass": ok,
            "bm_ms": round(ms, 1),
            "oracle_ms": None,
            "detail": detail,
        }


def check_6_gui_xvfb_headless(bm: pathlib.Path) -> dict[str, Any]:
    if not shutil.which("xvfb-run"):
        return {
            "name": "6_gui_xvfb_headless_zero_stdout_leak",
            "pass": False,
            "bm_ms": 0.0,
            "oracle_ms": None,
            "detail": "xvfb-run not installed",
        }
    with tempfile.TemporaryDirectory(prefix="bm_h6_gui_") as td:
        res_file = os.path.join(td, "gui_probe.txt")
        res_q = _elisp_quote_str(res_file)
        elisp = (
            "(progn "
            '(let ((out (format "%S|%S|%S|%S|%d" '
            "window-system (display-graphic-p) (framep (selected-frame)) "
            "(frame-parameter (selected-frame) 'font) (frame-width)))) "
            f"(write-region out nil {res_q} nil 'silent)) "
            "(kill-emacs 0))"
        )
        env = _lowprio_env(x11_headless=True)
        env["BLOODMACS_GUI_EVAL"] = elisp
        t0 = time.monotonic()
        p = subprocess.run(
            ["nice", "-n", "19", "xvfb-run", "-a", str(bm), "-Q"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            timeout=25.0,
        )
        ms = (time.monotonic() - t0) * 1000.0
        stdout_bytes = len(p.stdout)
        probe = pathlib.Path(res_file).read_text(encoding="utf-8") if os.path.exists(res_file) else ""
        parts = probe.split("|")
        ok = (
            p.returncode == 0
            and stdout_bytes == 0
            and len(parts) == 5
            and parts[0] == "pgtk"
            and parts[1] == "t"
            and parts[2] == "pgtk"
            and parts[3] not in ("", "nil")
            and parts[4].isdigit()
            and int(parts[4]) > 0
        )
        detail = f"rc={p.returncode} stdout_bytes={stdout_bytes} probe={probe!r} bm={ms:.1f}ms"
        if not ok:
            detail += f" FAIL(stderr={p.stderr[:160]!r})"
        return {
            "name": "6_gui_xvfb_headless_zero_stdout_leak",
            "pass": ok,
            "bm_ms": round(ms, 1),
            "oracle_ms": None,
            "stdout_bytes": stdout_bytes,
            "detail": detail,
        }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any workflow fails")
    ap.add_argument("--json", action="store_true", help="Print JSON report to stdout")
    ap.add_argument("--out", help="Optional path to write JSON report")
    ap.add_argument("--bm", type=pathlib.Path, default=DEFAULT_BM, help="Path to Bloodmacs binary")
    ap.add_argument("--oracle", type=pathlib.Path, default=DEFAULT_ORACLE, help="Path to Oracle Emacs binary")
    ns = ap.parse_args()

    if not ns.bm.exists():
        print(f"ERROR: Bloodmacs binary not found: {ns.bm}", file=sys.stderr)
        return 2
    if not ns.oracle.exists():
        print(f"ERROR: Oracle Emacs binary not found: {ns.oracle}", file=sys.stderr)
        return 2

    checks = [
        check_1_heavy_json(ns.bm, ns.oracle),
        check_2_magit_loaddefs_md5(ns.bm, ns.oracle),
        check_3_native_eln_multifile(ns.bm, ns.oracle),
        check_4_async_subprocess_and_timer(ns.bm, ns.oracle),
        check_5_tui_nw_pty_edit_and_quit(ns.bm),
        check_6_gui_xvfb_headless(ns.bm),
    ]
    passed = sum(1 for c in checks if c["pass"])
    total = len(checks)
    payload = {
        "schema_version": "1.0.0",
        "bm_bin": str(ns.bm),
        "oracle_bin": str(ns.oracle),
        "passed": passed,
        "total": total,
        "all_pass": passed == total,
        "checks": checks,
    }

    if ns.out:
        out_p = pathlib.Path(ns.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if ns.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"{'Workflow':<40s} {'Status':<6s} Detail")
        print("-" * 100)
        for c in checks:
            st = "PASS" if c["pass"] else "FAIL"
            print(f"{c['name']:<40s} {st:<6s} {c['detail']}")
        print("-" * 100)
        print(f"SUMMARY: {passed}/{total} PASS")

    if ns.strict and passed != total:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
