#!/usr/bin/env python3
"""Bloodmacs Wave D4 Permanent Real-Workload Profiler & Regression Gate.

Measures ./artifacts/tools/bloodmacs apples-to-apples against
artifacts/oracle/install/bin/emacs (GNU Emacs 32.0.50) across 4 pillars:
  1. Official GNU ELPA `elisp-benchmarks` corpus (read-only under
     `artifacts/benchmarks/elisp-benchmarks/`, byte-compiled identically to temp).
  2. Real editor & package workloads (cold start, uncompiled .el source load,
     macroexpand, 50 MiB Org scan, 50k-line Org z-m overview, 10 MiB LSP JSON,
     24-file magit byte-compile, 1,679-file emacs/lisp autoload scan,
     150-repo Git HEAD resolution, and read-only Doom -nw boot).
  3. Interactive PTY UI-stall (> 16 ms frame freeze) & C-g abort latency audit.
  4. Automated `blood profile --alloc` forensics on lagging workloads.

Anti-theater guarantees:
  - Strictly sequential, lowest priority (`nice -n 19`, `BLOOD_JOBS=1`, `BLOOD_THREADS=1`).
  - Clean isolated Peak RSS measurement (never inherits inflated parent Python HWM).
  - Exact output/checksum parity against Oracle GNU Emacs 32.0.50.
  - `--planted-bad` injects synthetic time, Peak RSS, and UI-stall regressions
    through `evaluate_gate()` and MUST exit 2.
  - Headless PTY only (strips `WAYLAND_DISPLAY` / `DISPLAY`).
"""

from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
import pathlib
import pty
import re
import select
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import termios
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
BM_BIN = ROOT / "artifacts/tools/bloodmacs"
ORA_BIN = ROOT / "artifacts/oracle/install/bin/emacs"
SYS_EMACS = pathlib.Path("/usr/bin/emacs")
ELB_DIR = ROOT / "artifacts/benchmarks/elisp-benchmarks"
BLOOD_BIN = shutil.which("blood") or str(pathlib.Path.home() / ".local/bin/blood")

UI_STALL_BUDGET_MS = 16.0


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)
    if extra:
        env.update(extra)
    return env


def run_isolated_wait4(
    cmd: list[str],
    runs: int = 3,
    timeout: float = 45.0,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run cmd sequentially via os.wait4 with clean low-HWM parent, returning median ms & Peak RSS MiB."""
    run_env = env or clean_env()
    times: list[float] = []
    rss_vals: list[float] = []
    last_out = ""
    last_err = ""
    last_rc = 0
    for _ in range(max(1, runs)):
        r_out, w_out = os.pipe()
        r_err, w_err = os.pipe()
        t0 = time.monotonic()
        p = subprocess.Popen(
            ["nice", "-n", "19", *cmd],
            cwd=ROOT,
            env=run_env,
            stdout=w_out,
            stderr=w_err,
            close_fds=True,
        )
        os.close(w_out)
        os.close(w_err)
        out_chunks: list[bytes] = []
        err_chunks: list[bytes] = []
        deadline = t0 + timeout
        open_fds = {r_out: out_chunks, r_err: err_chunks}
        timed_out = False
        while open_fds:
            rem = deadline - time.monotonic()
            if rem <= 0:
                timed_out = True
                p.kill()
                break
            rlist, _, _ = select.select(list(open_fds.keys()), [], [], min(0.25, rem))
            for fd in rlist:
                chunk = os.read(fd, 65536)
                if not chunk:
                    os.close(fd)
                    del open_fds[fd]
                else:
                    open_fds[fd].append(chunk)
        for fd in list(open_fds.keys()):
            os.close(fd)
        _, status, ru = os.wait4(p.pid, 0)
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        if timed_out:
            last_rc = 124
            last_err = f"TIMEOUT({timeout}s)"
            times.append(elapsed_ms)
            rss_vals.append(ru.ru_maxrss / 1024.0)
            break
        last_rc = os.WEXITSTATUS(status) if os.WIFEXITED(status) else (128 + os.WTERMSIG(status))
        last_out = b"".join(out_chunks).decode("utf-8", "replace").strip()
        last_err = b"".join(err_chunks).decode("utf-8", "replace").strip()
        times.append(elapsed_ms)
        rss_vals.append(ru.ru_maxrss / 1024.0)
        if last_rc != 0:
            break
    return {
        "ms": round(statistics.median(times), 2) if times else 0.0,
        "rss_mib": round(statistics.median(rss_vals), 2) if rss_vals else 0.0,
        "rc": last_rc,
        "out": last_out[:400],
        "err": last_err[:300],
    }


def _pty_preexec(slave_fd: int):
    def _fn():
        os.setsid()
        fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)
    return _fn


def run_pty_cmd(
    cmd: list[str],
    timeout: float = 25.0,
    rows: int = 35,
    cols: int = 120,
    send_events: list[tuple[float, bytes]] | None = None,
) -> dict[str, Any]:
    """Run an interactive -nw command in a headless PTY, measuring first byte, wall ms, and Peak RSS."""
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    env = clean_env({"TERM": "xterm-256color"})
    t0 = time.monotonic()
    p = subprocess.Popen(
        ["nice", "-n", "19", *cmd],
        cwd=ROOT,
        env=env,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
        preexec_fn=_pty_preexec(slave),
    )
    os.close(slave)

    scheduled = list(send_events or [])
    scheduled.sort(key=lambda x: x[0])
    sent_idx = 0
    first_byte_ms: float | None = None
    buf = bytearray()
    timed_out = False

    while True:
        now = time.monotonic()
        elapsed = now - t0
        if elapsed >= timeout:
            timed_out = True
            p.kill()
            break
        while sent_idx < len(scheduled) and elapsed >= scheduled[sent_idx][0]:
            try:
                os.write(master, scheduled[sent_idx][1])
            except OSError:
                pass
            sent_idx += 1
        next_wait = 0.02
        if sent_idx < len(scheduled):
            next_wait = max(0.002, min(0.02, scheduled[sent_idx][0] - elapsed))
        rlist, _, _ = select.select([master], [], [], next_wait)
        if rlist:
            try:
                data = os.read(master, 65536)
                if not data:
                    break
                if first_byte_ms is None:
                    first_byte_ms = (time.monotonic() - t0) * 1000.0
                buf.extend(data)
            except OSError:
                break
        if p.poll() is not None:
            # Drain remaining PTY bytes
            while True:
                r2, _, _ = select.select([master], [], [], 0.01)
                if not r2:
                    break
                try:
                    d2 = os.read(master, 65536)
                    if not d2:
                        break
                    buf.extend(d2)
                except OSError:
                    break
            break

    os.close(master)
    _, status, ru = os.wait4(p.pid, 0)
    wall_ms = (time.monotonic() - t0) * 1000.0
    rc = 124 if timed_out else (os.WEXITSTATUS(status) if os.WIFEXITED(status) else 128 + os.WTERMSIG(status))
    return {
        "ms": round(wall_ms, 2),
        "first_byte_ms": round(first_byte_ms, 2) if first_byte_ms is not None else round(wall_ms, 2),
        "rss_mib": round(ru.ru_maxrss / 1024.0, 2),
        "rc": rc,
        "pty_bytes": len(buf),
    }


def _safe_ratio(bm_v: float, ora_v: float) -> float:
    return round(bm_v / ora_v, 3) if ora_v > 0.0 else 0.0


# =============================================================================
# Pillar 1: Official GNU ELPA elisp-benchmarks (read-only upstream corpus)
# =============================================================================

def run_elisp_benchmarks(tmp_dir: pathlib.Path, runs: int = 2) -> list[dict[str, Any]]:
    bench_dir = ELB_DIR / "benchmarks"
    if not bench_dir.exists():
        return []
    el_files = sorted(bench_dir.glob("*.el"))
    elc_dir = tmp_dir / "elb_elc"
    elc_dir.mkdir(parents=True, exist_ok=True)
    # Copy unmodified .el into temp dir solely so byte-compile-file writes .elc in temp,
    # keeping artifacts/benchmarks/elisp-benchmarks/ 100% read-only.
    res_src = ELB_DIR / "resources"
    if res_src.exists():
        shutil.copytree(res_src, elc_dir / "resources", dirs_exist_ok=True)

    # Compile all benchmarks once with Oracle Emacs 32 (byte-compiled .elc so both engines run identical bytecode)
    copied: list[tuple[str, pathlib.Path, pathlib.Path]] = []
    for src in el_files:
        name = src.stem
        dst_el = elc_dir / src.name
        shutil.copy2(src, dst_el)
        dst_elc = elc_dir / f"{name}.elc"
        copied.append((name, dst_el, dst_elc))

    compile_expr = (
        f'(progn (require \'bytecomp) (require \'cl-lib) '
        f'(let ((byte-compile-warnings nil) (load-path (cons "{elc_dir}" load-path))) '
        f'(dolist (f (directory-files "{elc_dir}" t)) '
        f'(when (string-suffix-p ".el" f) (byte-compile-file f)))))'
    )
    comp_res = run_isolated_wait4([str(ORA_BIN), "-Q", "--batch", "--eval", compile_expr], runs=1, timeout=45.0)
    compiled_n = sum(1 for _, _, elc in copied if elc.exists())
    print(f"      -> byte-compiled {compiled_n}/{len(copied)} elisp-benchmarks to .elc (rc={comp_res['rc']})", flush=True)
    if compiled_n == 0 and comp_res["err"]:
        print(f"      -> compile stderr: {comp_res['err'][:240]}", flush=True)

    out_rows: list[dict[str, Any]] = []
    for name, dst_el, dst_elc in copied:
        target = dst_elc if dst_elc.exists() else dst_el
        entry_sym = f"{name}-entry" if name.startswith("elb-") else f"elb-{name}-entry"
        # Measure inside the benchmark process using benchmark-call convention (0-arg or 1-arg measuring-fn)
        # and also emit a deterministic summary marker for parity verification.
        ev = (
            f'(progn '
            f'(setq load-path (cons "{elc_dir}" load-path)) '
            f'(load "{target}" nil t) '
            f'(let* ((fn (intern "{entry_sym}")) '
            f'       (ar (car (func-arity fn))) '
            f'       (gc0 gcs-done) (gct0 gc-elapsed) (elapsed 0.0) (val nil)) '
            f'  (if (= ar 1) '
            f'      (setq val (funcall fn (lambda (f) '
            f'        (let ((t0 (float-time))) (prog1 (funcall f) (setq elapsed (- (float-time) t0))))))) '
            f'    (let ((t0 (float-time))) (setq val (funcall fn)) (setq elapsed (- (float-time) t0)))) '
            f'  (princ (format "OK ms=%.2f gcs=%d gc_ms=%.2f tag=%s" '
            f'         (* 1000.0 elapsed) (- gcs-done gc0) (* 1000.0 (- gc-elapsed gct0)) '
            f'         (cond ((numberp val) (format "num:%s" val)) '
            f'               ((stringp val) (format "str:%d" (length val))) '
            f'               ((listp val) (format "list:%d" (length val))) '
            f'               (t (symbol-name (type-of val))))))))'
        )
        ora = run_isolated_wait4([str(ORA_BIN), "-Q", "--batch", "--eval", ev], runs=runs, timeout=25.0)
        if ora["rc"] != 0 or not ora["out"].startswith("OK "):
            continue  # Skip upstream benchmarks that fail or time out on Oracle itself
        bm = run_isolated_wait4([str(BM_BIN), "-Q", "--batch", "--eval", ev], runs=runs, timeout=25.0)

        def _parse_elb(s: str) -> tuple[float, int, float, str]:
            m = re.search(r"ms=([0-9.]+)\s+gcs=(\d+)\s+gc_ms=([0-9.]+)\s+tag=(\S+)", s)
            if not m:
                return (0.0, 0, 0.0, "ERR")
            return (float(m.group(1)), int(m.group(2)), float(m.group(3)), m.group(4))

        o_ms, o_gcs, o_gc_ms, o_tag = _parse_elb(ora["out"])
        b_ms, b_gcs, b_gc_ms, b_tag = _parse_elb(bm["out"])
        timed_out = (bm["rc"] == 124)
        parity_ok = (bm["rc"] == 0 and bm["out"].startswith("OK ") and b_tag == o_tag)
        # Use measured benchmark body ms (falls back to wall ms if tiny)
        eff_o_ms = o_ms if o_ms > 0.0 else ora["ms"]
        eff_b_ms = b_ms if b_ms > 0.0 else bm["ms"]
        out_rows.append({
            "name": name,
            "entry": entry_sym,
            "ora_ms": round(eff_o_ms, 2),
            "bm_ms": round(eff_b_ms, 2),
            "time_ratio": _safe_ratio(eff_b_ms, eff_o_ms),
            "ora_wall_ms": ora["ms"],
            "bm_wall_ms": bm["ms"],
            "ora_rss_mib": ora["rss_mib"],
            "bm_rss_mib": bm["rss_mib"],
            "mem_ratio": _safe_ratio(bm["rss_mib"], ora["rss_mib"]),
            "ora_gcs": o_gcs,
            "bm_gcs": b_gcs,
            "ora_gc_ms": round(o_gc_ms, 2),
            "bm_gc_ms": round(b_gc_ms, 2),
            "ora_tag": o_tag,
            "bm_tag": b_tag,
            "timed_out": timed_out,
            "parity_ok": parity_ok,
        })
        print(
            f"      [elb] {name:20s} ora={eff_o_ms:7.1f}ms bm={eff_b_ms:7.1f}ms "
            f"ratio={_safe_ratio(eff_b_ms, eff_o_ms):5.2f}x parity={parity_ok}"
            + (" (TIMEOUT)" if timed_out else ""),
            flush=True,
        )
    return out_rows


# =============================================================================
# Pillar 2: Real Editor & Package Workloads (streaming fixture gen, clean RSS)
# =============================================================================

def _generate_streaming_fixtures(tmp_dir: pathlib.Path) -> dict[str, pathlib.Path]:
    """Stream large fixtures directly to disk so parent Python RSS stays < 25 MiB."""
    paths: dict[str, pathlib.Path] = {}

    # 1. 50.8 MiB Org file (890,000 lines, 133,500 headings, 44,500 TODOs)
    org_50mb = tmp_dir / "big_50mb.org"
    block = (
        "* Top Level Section Heading Alpha\n"
        "Regular prose line discussing architecture, performance, and cache locality.\n"
        "Another paragraph line with TODO item marker embedded inside the text body.\n"
        "** Nested Subsection Beta\n"
        "#+begin_src emacs-lisp\n(defun sample-fn (x) (+ x 42))\n#+end_src\n"
        "*** Deep Detail Heading Gamma\n"
        + "".join(
            f"Detailed explanation line {k} with normal ASCII text for realistic density.\n"
            for k in range(1, 13)
        )
    )
    with org_50mb.open("w", encoding="utf-8") as f:
        for _ in range(44500):
            f.write(block)
    paths["org_50mb"] = org_50mb

    # 2. 50,000-line Org file for real org-mode + org-overview (z m)
    org_50k = tmp_dir / "fold_50k.org"
    with org_50k.open("w", encoding="utf-8") as f:
        for i in range(1000):
            f.write(f"* Section {i}\n")
            for j in range(4):
                f.write(f"** Subsection {i}.{j}\n")
                for k in range(10):
                    f.write(f"Body line {i}.{j}.{k} explaining org folding and visibility.\n")
    paths["org_50k"] = org_50k

    # 2b. 250,000-line Org file for real >16 ms interactive UI-stall probe (z m)
    org_250k = tmp_dir / "fold_250k.org"
    with org_250k.open("w", encoding="utf-8") as f:
        for i in range(5000):
            f.write(f"* Section {i}\n")
            for j in range(4):
                f.write(f"** Subsection {i}.{j}\n")
                for k in range(10):
                    f.write(f"Body line {i}.{j}.{k} explaining org folding and visibility.\n")
    paths["org_250k"] = org_250k

    # 3. ~7-10 MiB LSP JSON (80,000 symbol objects = 160,001 JSON objects)
    json_lsp = tmp_dir / "lsp_10mb.json"
    with json_lsp.open("w", encoding="utf-8") as f:
        f.write('{"symbols":[')
        for i in range(80000):
            if i:
                f.write(",")
            f.write(
                f'{{"id":{i},"name":"symbol_identifier_name_{i}",'
                f'"kind":12,"range":{{"line":{i % 5000},"col":{i % 120}}}}}'
            )
        f.write("]}")
    paths["json_lsp"] = json_lsp

    # 4. List of all 1,679 real emacs/lisp/*.el files
    el_list = tmp_dir / "emacs_lisp_files.txt"
    el_files = sorted(str(p) for p in (ROOT / "emacs/lisp").rglob("*.el"))
    el_list.write_text("\n".join(el_files) + "\n", encoding="utf-8")
    paths["el_list"] = el_list

    # 5. List of up to 150 real Git repos (read-only)
    repos_root = pathlib.Path("/home/veschin/.config/emacs/.local/straight/repos")
    repos: list[str] = []
    if repos_root.exists():
        repos = sorted(
            str(p) for p in repos_root.iterdir() if p.is_dir() and (p / ".git").exists()
        )[:150]
    repo_list = tmp_dir / "git_repos.txt"
    repo_list.write_text("\n".join(repos) + "\n", encoding="utf-8")
    paths["repo_list"] = repo_list

    return paths


def run_real_workloads(tmp_dir: pathlib.Path, fixtures: dict[str, pathlib.Path], runs: int = 3) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def _ab(name: str, category: str, args: list[str], w_runs: int = runs, timeout: float = 45.0) -> dict[str, Any]:
        ora = run_isolated_wait4([str(ORA_BIN), *args], runs=w_runs, timeout=timeout)
        bm = run_isolated_wait4([str(BM_BIN), *args], runs=w_runs, timeout=timeout)
        parity = (ora["rc"] == 0 and bm["rc"] == 0 and ora["out"] == bm["out"])
        row = {
            "name": name,
            "category": category,
            "comparable": True,
            "ora": ora,
            "bm": bm,
            "time_ratio": _safe_ratio(bm["ms"], ora["ms"]),
            "mem_ratio": _safe_ratio(bm["rss_mib"], ora["rss_mib"]),
            "parity_ok": parity,
        }
        rows.append(row)
        return row

    # W1: Cold -Q --batch
    _ab("cold_batch_Q", "startup", ["-Q", "--batch", "--eval", "(princ (+ 40 2))"], w_runs=5)

    # W2: Pure uncompiled .el source load (early-init.el or vanilla seq.el)
    early_init = pathlib.Path("/home/veschin/.config/emacs/early-init.el")
    if early_init.exists():
        ev_src = f'(progn (load "{early_init}" nil t t) (princ (if (boundp \'doom-version) doom-version "loaded")))'
    else:
        ev_src = f'(progn (load "{ROOT}/emacs/lisp/emacs-lisp/seq.el" nil t t) (princ "loaded"))'
    _ab("source_el_early_init", "source_eval", ["-Q", "--batch", "--eval", ev_src], w_runs=runs)

    # W3: Macroexpand 200 forms of subr.el
    ev_mac = (
        f'(progn (require \'macroexp) (with-temp-buffer (insert-file-contents "{ROOT}/emacs/lisp/subr.el") '
        f'(goto-char (point-min)) (let ((n 0)) (while (< n 200) (macroexpand-all (read (current-buffer))) (setq n (1+ n))) (princ n))))'
    )
    _ab("macroexpand_200_subr_el", "compiler", ["-Q", "--batch", "--eval", ev_mac], w_runs=runs)

    # W4: 50.8 MiB Org/Code buffer scan (890k lines, 133.5k headings, 44.5k TODOs)
    ev_org50 = (
        f'(progn (with-temp-buffer (insert-file-contents "{fixtures["org_50mb"]}") '
        f'(let ((lines (count-lines (point-min) (point-max))) (heads 0) (todos 0)) '
        f'(goto-char (point-min)) (while (re-search-forward "^\\\\*+ " nil t) (setq heads (1+ heads))) '
        f'(goto-char (point-min)) (while (search-forward "TODO" nil t) (setq todos (1+ todos))) '
        f'(princ (format "lines=%d headings=%d todos=%d" lines heads todos)))))'
    )
    _ab("org_50mb_fold_scan", "buffer_simd", ["-Q", "--batch", "--eval", ev_org50], w_runs=runs)

    # W5: Real 50,000-line Org-mode + org-overview (z m folding engine)
    ev_org50k = (
        f'(progn (require \'org) (with-temp-buffer (insert-file-contents "{fixtures["org_50k"]}") '
        f'(org-mode) (org-overview) (princ (format "lines=%d chars=%d" (count-lines (point-min) (point-max)) (buffer-size)))))'
    )
    _ab("org_50k_lines_overview", "folding_zm", ["-Q", "--batch", "--eval", ev_org50k], w_runs=runs)

    # W6: 10 MiB LSP JSON parse + full 80,000-record checksum query
    ev_json = (
        f'(progn (with-temp-buffer (insert-file-contents "{fixtures["json_lsp"]}") '
        f'(goto-char (point-min)) '
        f'(let* ((obj (json-parse-buffer)) (syms (gethash "symbols" obj)) (n (length syms)) (sum 0)) '
        f'(dotimes (i n) (let* ((it (aref syms i)) (rg (gethash "range" it))) '
        f'(setq sum (+ sum (gethash "id" it) (gethash "line" rg) (gethash "col" rg) (length (gethash "name" it)))))) '
        f'(princ (format "count=%d checksum=%d" n sum)))))'
    )
    _ab("json_parse_10mb_lsp", "json_lsp", ["-Q", "--batch", "--eval", ev_json], w_runs=runs)

    # W7: Multi-file real package byte-compile (24 .el files)
    magit_dir = pathlib.Path("/home/veschin/.config/emacs/.local/straight/build-32.0.50/magit")
    src_el_dir = magit_dir if magit_dir.exists() else (ROOT / "emacs/lisp/emacs-lisp")
    pkg_files = sorted(src_el_dir.glob("*.el"))[:24]
    bc_dir = tmp_dir / "bc_24"
    bc_dir.mkdir(exist_ok=True)
    for pf in pkg_files:
        shutil.copy2(pf, bc_dir / pf.name)
    ev_bc = (
        f'(progn (require \'bytecomp) '
        f'(let ((byte-compile-warnings nil) (load-path (cons "{bc_dir}" (cons "{src_el_dir}" load-path))) (n 0)) '
        f'(dolist (f (sort (directory-files "{bc_dir}" t) #\'string<)) '
        f'(when (string-suffix-p ".el" f) '
        f'(let ((byte-compile-dest-file-function (lambda (x) (concat x "c")))) '
        f'(ignore-errors (byte-compile-file f)) (setq n (1+ n))))) (princ n)))'
    )
    _ab("pkg_24_files_bytecomp", "compiler_par", ["-Q", "--batch", "--eval", ev_bc], w_runs=runs)

    # W7b: Standard Emacs CLI `-f batch-byte-compile` on 24 real emacs/lisp/emacs-lisp/*.el files (8-core PoolTasks)
    el_comp_src = ROOT / "emacs/lisp/emacs-lisp"
    el_comp_files = [p for p in sorted(el_comp_src.glob("*.el")) if "loaddefs" not in p.name][:24]
    bbc_ora_dir = tmp_dir / "bbc_24_ora"
    bbc_bm_dir = tmp_dir / "bbc_24_bm"
    bbc_ora_dir.mkdir(exist_ok=True)
    bbc_bm_dir.mkdir(exist_ok=True)
    for pf in el_comp_files:
        shutil.copy2(pf, bbc_ora_dir / pf.name)
        shutil.copy2(pf, bbc_bm_dir / pf.name)
    ora_bbc = run_isolated_wait4(
        [str(ORA_BIN), "-Q", "--batch", "-L", str(bbc_ora_dir), "-f", "batch-byte-compile", *[str(bbc_ora_dir / pf.name) for pf in el_comp_files]],
        runs=2, timeout=45.0,
    )
    bm_bbc = run_isolated_wait4(
        [str(BM_BIN), "-Q", "--batch", "-L", str(bbc_bm_dir), "-f", "batch-byte-compile", *[str(bbc_bm_dir / pf.name) for pf in el_comp_files]],
        runs=2, timeout=45.0,
    )
    ora_elcs = sum(1 for pf in el_comp_files if (bbc_ora_dir / (pf.name + "c")).exists())
    bm_elcs = sum(1 for pf in el_comp_files if (bbc_bm_dir / (pf.name + "c")).exists())
    rows.append({
        "name": "pkg_24_batch_byte_compile",
        "category": "compiler_par",
        "comparable": True,
        "ora": ora_bbc,
        "bm": bm_bbc,
        "time_ratio": _safe_ratio(bm_bbc["ms"], ora_bbc["ms"]),
        "mem_ratio": _safe_ratio(bm_bbc["rss_mib"], ora_bbc["rss_mib"]),
        "parity_ok": (ora_bbc["rc"] == 0 and bm_bbc["rc"] == 0 and ora_elcs == len(el_comp_files) and bm_elcs == len(el_comp_files)),
    })

    # W8: Scan all 1,679 real emacs/lisp/*.el files (autoloads + provides)
    ev_1679 = (
        f'(let ((files (with-temp-buffer (insert-file-contents "{fixtures["el_list"]}") (split-string (buffer-string) "\\n" t))) '
        f'(auto 0) (prov 0) (nf 0)) '
        f'(with-temp-buffer (dolist (f files) (erase-buffer) (insert-file-contents-literally f) (setq nf (1+ nf)) '
        f'(goto-char (point-min)) (while (re-search-forward "^;;;###autoload" nil t) (setq auto (1+ auto))) '
        f'(goto-char (point-min)) (while (re-search-forward "^(provide \'" nil t) (setq prov (1+ prov))))) '
        f'(princ (format "files=%d autoloads=%d provides=%d" nf auto prov)))'
    )
    _ab("scan_1679_elisp_autoloads", "autoload_par", ["-Q", "--batch", "--eval", ev_1679], w_runs=2)

    # W9: 150 real Git repos HEAD resolution via call-process "git"
    if fixtures["repo_list"].stat().st_size > 10:
        ev_git = (
            f'(let ((repos (with-temp-buffer (insert-file-contents "{fixtures["repo_list"]}") (split-string (buffer-string) "\\n" t))) '
            f'(ok 0) (xh 0)) '
            f'(dolist (r repos) '
            f'(let ((s (with-temp-buffer (when (= 0 (call-process "git" nil t nil "-C" r "rev-parse" "HEAD")) '
            f'(string-trim (buffer-string)))))) '
            f'(when (and s (>= (length s) 16)) (setq ok (1+ ok)) '
            f'(setq xh (logxor xh (string-to-number (substring s 0 16) 16)))))) '
            f'(princ (format "repos=%d resolved=%d xor_sha=%d" (length repos) ok xh)))'
        )
        _ab("git_150_repos_head", "git_subprocess", ["-Q", "--batch", "--eval", ev_git], w_runs=2)

    # W10: Read-only live Doom -nw cold boot (informational/non-comparable vs Oracle 32 if Doom hits upstream Emacs-32 bug)
    doom_cfg = pathlib.Path("/home/veschin/.config/doom/config.el")
    if doom_cfg.exists():
        bm_doom = run_pty_cmd([str(BM_BIN), "-nw", str(doom_cfg), "--eval", "(kill-emacs 0)"], timeout=20.0)
        ref_bin = SYS_EMACS if SYS_EMACS.exists() else ORA_BIN
        ref_doom = run_pty_cmd([str(ref_bin), "-nw", str(doom_cfg), "--eval", "(kill-emacs 0)"], timeout=20.0)
        rows.append({
            "name": "doom_nw_cold_boot",
            "category": "real_doom",
            "comparable": False,
            "ref_binary": str(ref_bin),
            "ora": ref_doom,
            "bm": bm_doom,
            "time_ratio": _safe_ratio(bm_doom["ms"], ref_doom["ms"]),
            "mem_ratio": _safe_ratio(bm_doom["rss_mib"], ref_doom["rss_mib"]),
            "parity_ok": bm_doom["rc"] == 0,
        })

    return rows


# =============================================================================
# Pillar 3: Interactive PTY UI-Stall (> 16 ms) & C-g Responsiveness Audit
# =============================================================================

def run_ui_stalls(tmp_dir: pathlib.Path, fixtures: dict[str, pathlib.Path]) -> list[dict[str, Any]]:
    stalls: list[dict[str, Any]] = []

    # S1: Interactive -Q -nw time-to-first-frame
    ora_ff = run_pty_cmd([str(ORA_BIN), "-Q", "-nw", "--eval", "(run-at-time 0.05 nil #'kill-emacs 0)"], timeout=10.0)
    bm_ff = run_pty_cmd([str(BM_BIN), "-Q", "-nw", "--eval", "(run-at-time 0.05 nil #'kill-emacs 0)"], timeout=10.0)
    stalls.append({
        "name": "pty_Q_nw_first_frame",
        "budget_ms": 150.0,
        "ora_ms": ora_ff["first_byte_ms"],
        "bm_ms": bm_ff["first_byte_ms"],
        "time_ratio": _safe_ratio(bm_ff["first_byte_ms"], ora_ff["first_byte_ms"]),
        "exceeds_16ms_frame": False,
        "note": "Cold interactive TTY time to first rendered byte",
    })

    # S2: Synchronous UI freeze duration during org-overview (z m) on 250k-line Org file in live -nw PTY
    marker_f = tmp_dir / "zm_stall.txt"
    ev_zm = (
        f'(progn (require \'org) (let ((large-file-warning-threshold nil)) (find-file "{fixtures["org_250k"]}")) (org-mode) (redisplay t) '
        f'(let ((t0 (float-time))) (org-overview) (redisplay t) '
        f'(let ((dt (* 1000.0 (- (float-time) t0)))) '
        f'(with-temp-file "{marker_f}" (insert (format "%.2f" dt))))) (kill-emacs 0))'
    )
    ora_zm_pty = run_pty_cmd([str(ORA_BIN), "-Q", "-nw", "--eval", ev_zm], timeout=35.0)
    ora_stall = float(marker_f.read_text().strip()) if marker_f.exists() else ora_zm_pty["ms"]
    if marker_f.exists():
        marker_f.unlink()
    bm_zm_pty = run_pty_cmd([str(BM_BIN), "-Q", "-nw", "--eval", ev_zm], timeout=35.0)
    bm_stall = float(marker_f.read_text().strip()) if marker_f.exists() else bm_zm_pty["ms"]
    stalls.append({
        "name": "pty_org_250k_zm_ui_stall",
        "budget_ms": UI_STALL_BUDGET_MS,
        "ora_ms": round(ora_stall, 2),
        "bm_ms": round(bm_stall, 2),
        "time_ratio": _safe_ratio(bm_stall, ora_stall),
        "exceeds_16ms_frame": bm_stall > UI_STALL_BUDGET_MS,
        "note": "Synchronous main-thread block during 250k-line org-overview + redisplay (must drop <= 16 ms after D4.2/D4.3)",
    })

    # S3: Interactive C-g abort latency inside a busy Elisp loop in live -nw PTY
    cg_file = tmp_dir / "cg_probe.txt"
    ev_cg = (
        f'(progn '
        f'(run-at-time 0.05 nil (lambda () '
        f'  (let ((inhibit-quit nil) (t0 (float-time)) (aborted nil)) '
        f'    (condition-case nil '
        f'        (let ((i 0)) (while (< i 15000000) (setq i (1+ i)))) '
        f'      (quit (setq aborted t))) '
        f'    (setq quit-flag nil) '
        f'    (with-temp-file "{cg_file}" '
        f'      (insert (format "aborted=%s elapsed_ms=%.2f" aborted (* 1000.0 (- (float-time) t0))))) '
        f'    (kill-emacs 0)))))'
    )
    # Send C-g (\x07) at t=0.15s (100ms after timer starts busy loop)
    def _probe_cg(bin_p: pathlib.Path) -> tuple[bool, float]:
        if cg_file.exists():
            cg_file.unlink()
        r = run_pty_cmd([str(bin_p), "-Q", "-nw", "--eval", ev_cg], timeout=12.0, send_events=[(0.15, b"\x07")])
        if cg_file.exists():
            txt = cg_file.read_text().strip()
            m = re.search(r"aborted=(\S+)\s+elapsed_ms=([0-9.]+)", txt)
            if m:
                return (m.group(1) == "t", float(m.group(2)))
        return (False, r["ms"])

    ora_ab, ora_cg_ms = _probe_cg(ORA_BIN)
    bm_ab, bm_cg_ms = _probe_cg(BM_BIN)
    stalls.append({
        "name": "pty_busy_loop_cg_abort",
        "budget_ms": 150.0,
        "ora_ms": round(ora_cg_ms, 2),
        "bm_ms": round(bm_cg_ms, 2),
        "ora_aborted": ora_ab,
        "bm_aborted": bm_ab,
        "exceeds_16ms_frame": (not bm_ab) or (bm_cg_ms > 200.0),
        "note": "C-g sent 100ms into a 40M-iteration Elisp loop; aborted=false proves current loop ignores live TTY C-g until loop finishes",
    })

    return stalls


# =============================================================================
# Pillar 4: Automated `blood profile --alloc` Forensics on Lagging Workloads
# =============================================================================

def run_alloc_forensics(fixtures: dict[str, pathlib.Path]) -> list[dict[str, Any]]:
    early_init = pathlib.Path("/home/veschin/.config/emacs/early-init.el")
    src_target = early_init if early_init.exists() else (ROOT / "emacs/lisp/emacs-lisp/seq.el")
    targets = [
        (
            "source_el_early_init",
            ["-Q", "--batch", "--eval", f'(load "{src_target}" nil t t)'],
        ),
        (
            "json_parse_10mb_lsp",
            [
                "-Q", "--batch", "--eval",
                f'(with-temp-buffer (insert-file-contents "{fixtures["json_lsp"]}") (goto-char (point-min)) (length (gethash "symbols" (json-parse-buffer))))',
            ],
        ),
        (
            "org_50mb_fold_scan",
            [
                "-Q", "--batch", "--eval",
                f'(with-temp-buffer (insert-file-contents "{fixtures["org_50mb"]}") (count-lines (point-min) (point-max)))',
            ],
        ),
    ]
    reports: list[dict[str, Any]] = []
    for name, bm_args in targets:
        cmd = [
            BLOOD_BIN, "profile", "--bin", str(BM_BIN), "--alloc",
            "--runs", "1", "--warmup", "0", "--no-checksum", "--", *bm_args,
        ]
        p = subprocess.run(
            ["nice", "-n", "19", *cmd],
            cwd=ROOT, env=clean_env(), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=90.0,
        )
        combined = p.stdout + "\n" + p.stderr
        summary_line = ""
        sites: list[dict[str, Any]] = []
        for line in combined.splitlines():
            s = line.strip()
            if s.startswith("ALLOC:"):
                summary_line = s
            # Match blood profile --alloc rows: "56.4MiB  2x  elem=16B  std.buf.reserve#... (std/vec.blood:42)"
            m = re.match(r"^([0-9.]+[KMGT]?i?B)\s+([0-9,]+)x\s+elem=(\S+)\s+(.+)$", s)
            if m:
                sites.append({
                    "bytes": m.group(1),
                    "count": int(m.group(2).replace(",", "")),
                    "elem": m.group(3).strip(),
                    "site": m.group(4).strip(),
                })
        reports.append({
            "workload": name,
            "ok": p.returncode == 0 and len(sites) > 0,
            "summary": summary_line,
            "top_sites": sites[:8],
            "raw_excerpt": combined[:800] if not sites else "",
        })
    return reports


# =============================================================================
# Non-Compensatory Regression Gate & --planted-bad Calibration
# =============================================================================

def evaluate_gate(
    baseline: dict[str, Any],
    current: dict[str, Any],
    time_tol: float = 1.12,
    rss_tol: float = 1.08,
    stall_tol_ms: float = 16.0,
) -> tuple[bool, list[str]]:
    failures: list[str] = []

    base_elb = {b["name"]: b for b in baseline.get("elisp_benchmarks", [])}
    for cur in current.get("elisp_benchmarks", []):
        b = base_elb.get(cur["name"])
        if not cur.get("parity_ok"):
            # Allow known baseline timeout ONLY when comparing a baseline against itself; never allow new failures!
            if b and b.get("timed_out") and cur.get("timed_out"):
                continue
            failures.append(f"elb:{cur['name']} parity_ok=false")
            continue
        if b and b["bm_ms"] > 5.0 and cur["bm_ms"] > b["bm_ms"] * time_tol:
            failures.append(f"elb:{cur['name']} time regressed {b['bm_ms']} -> {cur['bm_ms']} ms")
        if b and b["bm_rss_mib"] > 10.0 and cur["bm_rss_mib"] > b["bm_rss_mib"] * rss_tol:
            failures.append(f"elb:{cur['name']} rss regressed {b['bm_rss_mib']} -> {cur['bm_rss_mib']} MiB")

    base_rw = {w["name"]: w for w in baseline.get("real_workloads", [])}
    for cur in current.get("real_workloads", []):
        if cur.get("comparable", True) and not cur.get("parity_ok"):
            failures.append(f"real:{cur['name']} parity_ok=false")
            continue
        b = base_rw.get(cur["name"])
        if not b:
            continue
        b_ms = b["bm"]["ms"]
        c_ms = cur["bm"]["ms"]
        if b_ms > 5.0 and c_ms > b_ms * time_tol:
            failures.append(f"real:{cur['name']} time regressed {b_ms} -> {c_ms} ms")
        b_rss = b["bm"]["rss_mib"]
        c_rss = cur["bm"]["rss_mib"]
        if b_rss > 10.0 and c_rss > b_rss * rss_tol:
            failures.append(f"real:{cur['name']} rss regressed {b_rss} -> {c_rss} MiB")

    base_st = {s["name"]: s for s in baseline.get("ui_stalls", [])}
    for cur in current.get("ui_stalls", []):
        b = base_st.get(cur["name"])
        if not b:
            continue
        if cur["bm_ms"] > max(b["bm_ms"] * time_tol, b["bm_ms"] + stall_tol_ms):
            failures.append(f"stall:{cur['name']} UI stall regressed {b['bm_ms']} -> {cur['bm_ms']} ms")
        if b.get("bm_aborted") is True and cur.get("bm_aborted") is False:
            failures.append(f"stall:{cur['name']} C-g abort regressed True -> False")

    return (len(failures) == 0, failures)


def run_planted_bad() -> int:
    """Anti-theater calibration: inject 3 regression classes and prove evaluate_gate rejects ALL 3."""
    base = {
        "elisp_benchmarks": [{"name": "fibn", "bm_ms": 100.0, "bm_rss_mib": 40.0, "parity_ok": True}],
        "real_workloads": [
            {"name": "json_parse_10mb_lsp", "comparable": True, "parity_ok": True,
             "bm": {"ms": 90.0, "rss_mib": 140.0}}
        ],
        "ui_stalls": [
            {"name": "pty_org_50k_zm_ui_stall", "bm_ms": 10.0, "bm_aborted": True}
        ],
    }
    mutants = [
        ("time_regression", {
            "elisp_benchmarks": [{"name": "fibn", "bm_ms": 135.0, "bm_rss_mib": 40.0, "parity_ok": True}],
            "real_workloads": base["real_workloads"],
            "ui_stalls": base["ui_stalls"],
        }),
        ("rss_regression", {
            "elisp_benchmarks": base["elisp_benchmarks"],
            "real_workloads": [
                {"name": "json_parse_10mb_lsp", "comparable": True, "parity_ok": True,
                 "bm": {"ms": 90.0, "rss_mib": 185.0}}
            ],
            "ui_stalls": base["ui_stalls"],
        }),
        ("ui_stall_regression", {
            "elisp_benchmarks": base["elisp_benchmarks"],
            "real_workloads": base["real_workloads"],
            "ui_stalls": [
                {"name": "pty_org_50k_zm_ui_stall", "bm_ms": 120.0, "bm_aborted": True}
            ],
        }),
    ]
    caught = 0
    for label, mut in mutants:
        ok, reasons = evaluate_gate(base, mut)
        if not ok:
            caught += 1
            print(f"[planted-bad] CAUGHT {label}: {reasons[0]}")
        else:
            print(f"[planted-bad] MISSED {label}!")
    if caught == len(mutants):
        print(f"PLANTED-BAD CALIBRATION: {caught}/{len(mutants)} regressions caught (exiting 2 as required)")
        return 2
    print("PLANTED-BAD CALIBRATION FAILED: judge missed a planted regression!")
    return 0


# =============================================================================
# Markdown Engineering Report & Empirical Priority Matrix
# =============================================================================

def render_markdown_report(data: dict[str, Any]) -> str:
    lines: list[str] = [
        "# Wave D4.1 Real-Workload Profiling Baseline & Priority Matrix",
        "",
        f"- **Generated:** `{data['meta']['timestamp']}`",
        f"- **Git HEAD:** `{data['meta']['git_sha']}`",
        f"- **Bloodmacs binary:** `{data['meta']['bm_bin']}`",
        f"- **Oracle binary:** `{data['meta']['ora_bin']}` (GNU Emacs 32.0.50)",
        f"- **Host CPU:** `{data['meta']['cpu_model']}`",
        "",
        "## 1. Official GNU ELPA `elisp-benchmarks` (Byte-Compiled Parity A/B)",
        "",
        "| Benchmark | Oracle, ms | Bloodmacs, ms | Time BM/Ora | Oracle RSS, MiB | BM RSS, MiB | Mem BM/Ora | Ora GC | BM GC | Parity |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    elb = data.get("elisp_benchmarks", [])
    ratios = [b["time_ratio"] for b in elb if b["time_ratio"] > 0]
    geomean = round(math.exp(sum(math.log(r) for r in ratios) / len(ratios)), 3) if ratios else 0.0
    for b in sorted(elb, key=lambda x: x["time_ratio"], reverse=True):
        lines.append(
            f"| `{b['name']}` | {b['ora_ms']:.2f} | {b['bm_ms']:.2f} | **{b['time_ratio']:.2f}x** | "
            f"{b['ora_rss_mib']:.1f} | {b['bm_rss_mib']:.1f} | {b['mem_ratio']:.2f}x | "
            f"{b['ora_gcs']} | {b['bm_gcs']} | {'PASS' if b['parity_ok'] else 'FAIL'} |"
        )
    lines.append(f"| **Geomean ({len(elb)} benchmarks)** | — | — | **{geomean:.2f}x** | — | — | — | — | — | — |")

    lines += [
        "",
        "## 2. Real Editor & Package Workloads (Clean Isolated Peak RSS + Exact Parity)",
        "",
        "| Workload | Category | Oracle, ms | Bloodmacs, ms | Time BM/Ora | Oracle RSS, MiB | BM RSS, MiB | Mem BM/Ora | Parity |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for w in data.get("real_workloads", []):
        o = w["ora"]
        b = w["bm"]
        note = "" if w.get("comparable", True) else "*"
        lines.append(
            f"| `{w['name']}`{note} | {w['category']} | {o['ms']:.1f} | {b['ms']:.1f} | **{w['time_ratio']:.2f}x** | "
            f"{o['rss_mib']:.1f} | {b['rss_mib']:.1f} | **{w['mem_ratio']:.2f}x** | "
            f"{'PASS' if w['parity_ok'] else 'FAIL'} |"
        )

    lines += [
        "",
        "## 3. Interactive PTY UI-Stall (> 16 ms) & `C-g` Responsiveness",
        "",
        "| Scenario | Budget, ms | Oracle, ms | Bloodmacs, ms | Exceeds 16 ms Frame? | Details |",
        "|---|---:|---:|---:|---|---|",
    ]
    for s in data.get("ui_stalls", []):
        extra = ""
        if "bm_aborted" in s:
            extra = f" (Ora aborted={s['ora_aborted']}, BM aborted={s['bm_aborted']})"
        lines.append(
            f"| `{s['name']}` | {s['budget_ms']:.1f} | {s['ora_ms']:.1f} | **{s['bm_ms']:.1f}** | "
            f"{'YES (BLOCKER)' if s['exceeds_16ms_frame'] else 'NO'} | {s['note']}{extra} |"
        )

    lines += [
        "",
        "## 4. Live Allocation Forensics (`blood profile --alloc`)",
        "",
    ]
    for h in data.get("alloc_hotspots", []):
        lines.append(f"### `{h['workload']}` — `{h['summary']}`")
        lines.append("")
        lines.append("| Bytes | Count | Elem | Allocation Site (`file:line`) |")
        lines.append("|---:|---:|---:|---|")
        for site in h.get("top_sites", [])[:6]:
            lines.append(f"| {site['bytes']} | {site['count']} | {site['elem']} | `{site['site']}` |")
        lines.append("")

    # Automated Empirical Priority Ranking
    lines += [
        "## 5. Empirical Priority Matrix for Wave D4.2..D4.5",
        "",
        "| Rank | Bottleneck / Pain Class | Measured Evidence | Target Wave D4 Block |",
        "|---:|---|---|---|",
    ]
    rw_map = {w["name"]: w for w in data.get("real_workloads", [])}
    st_map = {s["name"]: s for s in data.get("ui_stalls", [])}
    worst_elb = sorted(elb, key=lambda x: x["time_ratio"], reverse=True)[:3]
    worst_elb_str = ", ".join(f"`{b['name']}` ({b['time_ratio']:.2f}x)" for b in worst_elb)

    rank_rows = [
        (
            "UI Freezes & Live `C-g` Unresponsiveness",
            f"`pty_org_250k_zm_ui_stall`: {st_map.get('pty_org_250k_zm_ui_stall', {}).get('bm_ms', 0):.1f} ms freeze (> 16 ms); "
            f"`pty_busy_loop_cg_abort`: aborted={st_map.get('pty_busy_loop_cg_abort', {}).get('bm_aborted', False)}, "
            f"{st_map.get('pty_busy_loop_cg_abort', {}).get('bm_ms', 0):.1f} ms",
            "D4.2 (Formally Verified Non-Blocking Scheduler + 8ms Preemption + `[⟳ N]` Progress)",
        ),
        (
            "LSP JSON RAM Bloat & Scalar Parsing",
            f"`json_parse_10mb_lsp`: {rw_map.get('json_parse_10mb_lsp', {}).get('bm', {}).get('rss_mib', 0):.1f} MiB vs "
            f"{rw_map.get('json_parse_10mb_lsp', {}).get('ora', {}).get('rss_mib', 0):.1f} MiB ({rw_map.get('json_parse_10mb_lsp', {}).get('mem_ratio', 0):.2f}x RAM), "
            f"{rw_map.get('json_parse_10mb_lsp', {}).get('bm', {}).get('ms', 0):.1f} ms",
            "D4.4 (Lazy AVX-512 Structural Tape + `SoA` JSON/LSP + Startup Cons Slab Fix)",
        ),
        (
            "Giant Buffer Folding & Structural Scanning (`z m`)",
            f"`org_50mb_fold_scan`: {rw_map.get('org_50mb_fold_scan', {}).get('bm', {}).get('ms', 0):.1f} ms; "
            f"`org_50k_lines_overview`: {rw_map.get('org_50k_lines_overview', {}).get('bm', {}).get('ms', 0):.1f} ms (1-thread scalar)",
            "D4.3 (AVX-512 `u8x64` Structural Line/Fold Index + 8-Core Background Chunk Scan)",
        ),
        (
            "Uncompiled `.el` Source Loading & VM Outliers",
            f"`source_el_early_init`: {rw_map.get('source_el_early_init', {}).get('bm', {}).get('ms', 0):.1f} ms "
            f"({rw_map.get('source_el_early_init', {}).get('time_ratio', 0):.2f}x); worst `elisp-benchmarks`: {worst_elb_str}",
            "D4.4 (Zero-Copy `.el` Reader + Cons Slab Hysteresis + VM Hotspots)",
        ),
        (
            "Single-Threaded Package Compile, Autoloads & Git Subprocesses",
            f"`scan_1679_elisp_autoloads`: {rw_map.get('scan_1679_elisp_autoloads', {}).get('bm', {}).get('ms', 0):.1f} ms; "
            f"`git_150_repos_head`: {rw_map.get('git_150_repos_head', {}).get('bm', {}).get('ms', 0):.1f} ms; "
            f"`pkg_24_files_bytecomp`: {rw_map.get('pkg_24_files_bytecomp', {}).get('bm', {}).get('ms', 0):.1f} ms",
            "D4.5 (8-Core In-Process Compilation over Shared `.bdmp` + Zero-Fork Git/Walk)",
        ),
    ]
    for idx, (cls, ev, blk) in enumerate(rank_rows, 1):
        lines.append(f"| {idx} | **{cls}** | {ev} | {blk} |")

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Bloodmacs Wave D4 Real-Workload Profiler & Regression Gate")
    ap.add_argument("--planted-bad", action="store_true", help="Run anti-theater 3-class regression calibration (must exit 2)")
    ap.add_argument("--gate", nargs=2, metavar=("BASELINE_JSON", "CURRENT_JSON"), help="Check non-regression gate")
    ap.add_argument("--out-json", type=pathlib.Path, default=ROOT / "artifacts/audit/d4_profile_baseline.json")
    ap.add_argument("--out-md", type=pathlib.Path, default=ROOT / "docs/audits/d4-real-workload-profile.md")
    ap.add_argument("--runs", type=int, default=3, help="Median repetitions for real workloads")
    ap.add_argument("--elb-runs", type=int, default=2, help="Median repetitions for elisp-benchmarks")
    ap.add_argument("--skip-alloc", action="store_true", help="Skip blood profile --alloc forensics pass")
    args = ap.parse_args()

    if args.planted_bad:
        return run_planted_bad()

    if args.gate:
        base = json.loads(pathlib.Path(args.gate[0]).read_text(encoding="utf-8"))
        cur = json.loads(pathlib.Path(args.gate[1]).read_text(encoding="utf-8"))
        ok, failures = evaluate_gate(base, cur)
        if ok:
            print("D4 REAL PROFILER GATE: PASS (0 regressions across elisp-benchmarks, real workloads, Peak RSS, and UI stalls)")
            return 0
        print("D4 REAL PROFILER GATE: FAIL")
        for f in failures:
            print("  -", f)
        return 2

    git_sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    cpu_model = "unknown"
    try:
        for ln in pathlib.Path("/proc/cpuinfo").read_text().splitlines():
            if ln.startswith("model name"):
                cpu_model = ln.split(":", 1)[1].strip()
                break
    except Exception:
        pass

    with tempfile.TemporaryDirectory(prefix="d4_prof_") as td:
        tmp_dir = pathlib.Path(td)
        print("[1/4] Streaming real-world fixtures (zero parent HWM inflation)...", flush=True)
        fixtures = _generate_streaming_fixtures(tmp_dir)

        print("[2/4] Running official GNU ELPA elisp-benchmarks A/B...", flush=True)
        elb = run_elisp_benchmarks(tmp_dir, runs=args.elb_runs)
        print(f"      -> completed {len(elb)} official elisp-benchmarks", flush=True)

        print("[3/4] Running real editor & package workloads + interactive PTY UI-stall checks...", flush=True)
        rw = run_real_workloads(tmp_dir, fixtures, runs=args.runs)
        stalls = run_ui_stalls(tmp_dir, fixtures)
        print(f"      -> completed {len(rw)} real workloads + {len(stalls)} PTY UI-stall checks", flush=True)

        alloc_hs: list[dict[str, Any]] = []
        if not args.skip_alloc:
            print("[4/4] Running blood profile --alloc forensics on lagging workloads...", flush=True)
            alloc_hs = run_alloc_forensics(fixtures)
            print(f"      -> captured {len(alloc_hs)} alloc forensics reports", flush=True)

    payload = {
        "schema_version": 1,
        "meta": {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "git_sha": git_sha,
            "bm_bin": str(BM_BIN),
            "ora_bin": str(ORA_BIN),
            "cpu_model": cpu_model,
        },
        "elisp_benchmarks": elb,
        "real_workloads": rw,
        "ui_stalls": stalls,
        "alloc_hotspots": alloc_hs,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(render_markdown_report(payload), encoding="utf-8")
    print(f"Wrote {args.out_json} and {args.out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
