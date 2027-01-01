#!/usr/bin/env python3
"""Live E2E Trace Recorder, Architecture Analyzer, and Differential Scorecard."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import pty
import re
import select
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import tempfile
import termios
import time
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "audit"))
from pty_screen_judge import MiniVT100, encode_key  # noqa: E402

ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
BLOODMACS_BIN = REPO_ROOT / "artifacts" / "tools" / "bloodmacs"
SCENARIO_DIR = REPO_ROOT / "scripts" / "e2e_analyzer"
OUT_ROOT = REPO_ROOT / "e2e_traces"

BATCH_SCENARIOS = [
    {
        "id": "S01_large_c_edit_highlight",
        "title": "Large C file editing, syntax highlighting, markers, narrowing & save (xdisp.c, 1.3 MiB)",
        "script": SCENARIO_DIR / "s01_large_c_edit_highlight.el",
        "domains": ["document_regex", "syntax_fontlock", "gc_memory", "os_vfs_io"],
    },
    {
        "id": "S02_package_byte_compile",
        "title": "Real package byte-compilation & execution (seq.el + cc-mode.el)",
        "script": SCENARIO_DIR / "s02_package_byte_compile.el",
        "domains": ["compiler_reader", "execution_eval", "gc_memory", "os_vfs_io"],
    },
    {
        "id": "S03_large_doc_overlays_rawbytes",
        "title": "Large document scan, 2,000 overlays, bulk sort/filter & raw non-UTF-8 byte edit (org.el, 874 KiB)",
        "script": SCENARIO_DIR / "s03_large_doc_overlays_rawbytes.el",
        "domains": ["document_regex", "gc_memory", "os_vfs_io"],
    },
]

PTY_SCENARIO = {
    "id": "S04_interactive_pty_session",
    "title": "Interactive 80x24 terminal session on seq.el (boot -> isearch -> split+edit -> M-x+C-g)",
    "domains": ["scene_redisplay", "document_regex", "execution_eval", "os_vfs_io"],
}


def run_wait4(cmd: list[str], env: dict[str, str], timeout: float = 120.0) -> tuple[int, str, str, float, float]:
    """Run subprocess and return (rc, stdout, stderr, wall_ms, peak_rss_mb)."""
    t0 = time.monotonic()
    with tempfile.TemporaryFile() as f_out, tempfile.TemporaryFile() as f_err:
        proc = subprocess.Popen(
            cmd,
            cwd=str(REPO_ROOT),
            env=env,
            stdout=f_out,
            stderr=f_err,
        )
        try:
            _, status, rusage = os.wait4(proc.pid, 0)
        except Exception:
            proc.kill()
            proc.wait()
            raise
        wall_ms = (time.monotonic() - t0) * 1000.0
        rc = os.waitstatus_to_exitcode(status)
        peak_rss_mb = round(rusage.ru_maxrss / 1024.0, 2)
        f_out.seek(0)
        f_err.seek(0)
        out = f_out.read().decode("utf-8", errors="replace")
        err = f_err.read().decode("utf-8", errors="replace")
        return rc, out, err, round(wall_ms, 2), peak_rss_mb


def run_strace_summary(cmd: list[str], env: dict[str, str]) -> dict[str, Any]:
    """Collect OS syscall counts via strace -c."""
    strace_bin = shutil.which("strace")
    if not strace_bin:
        return {"available": False}
    with tempfile.TemporaryDirectory(prefix="iso_strace_") as td:
        out_file = Path(td) / "strace.txt"
        scmd = [strace_bin, "-c", "-o", str(out_file)] + cmd
        proc = subprocess.run(
            scmd, cwd=str(REPO_ROOT), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180
        )
        if not out_file.exists():
            return {"available": False, "rc": proc.returncode}
        text = out_file.read_text(errors="replace")
        cats = {"io_read_write": 0, "fs_meta_open": 0, "mem_mmap_brk": 0, "poll_wait": 0, "other": 0}
        total = 0
        for line in text.splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[0].replace(".", "").isdigit():
                try:
                    calls = int(parts[3])
                except ValueError:
                    continue
                sc = parts[-1]
                total += calls
                if sc in ("read", "write", "pread64", "pwrite64", "writev", "readv"):
                    cats["io_read_write"] += calls
                elif sc in ("openat", "close", "newfstatat", "statx", "fstat", "lstat", "stat", "access", "getdents64", "readlink"):
                    cats["fs_meta_open"] += calls
                elif sc in ("mmap", "munmap", "brk", "mprotect", "mremap", "madvise"):
                    cats["mem_mmap_brk"] += calls
                elif sc in ("poll", "ppoll", "pselect6", "select", "epoll_wait", "futex"):
                    cats["poll_wait"] += calls
                else:
                    cats["other"] += calls
        return {"available": True, "total_syscalls": total, "by_category": cats}


def parse_steps(stdout: str) -> list[dict[str, Any]]:
    steps = []
    for line in stdout.splitlines():
        if line.startswith("@@STEP@@"):
            steps.append(json.loads(line[len("@@STEP@@"):]))
    return steps


def run_batch_scenario(binary: Path, scen: dict[str, Any], runs: int = 3, do_profile: bool = True) -> dict[str, Any]:
    """Run a batch E2E scenario N clean times + optional profiled/strace run."""
    clean_runs = []
    base_env = os.environ.copy()
    base_env["LC_ALL"] = "C.UTF-8"
    base_env["LANG"] = "C.UTF-8"
    base_env.pop("DISPLAY", None)
    base_env.pop("WAYLAND_DISPLAY", None)

    for r in range(runs):
        with tempfile.TemporaryDirectory(prefix=f"iso_{scen['id']}_r{r}_") as td:
            env = base_env.copy()
            env["ISOTOPE_TMPDIR"] = td
            env["ISOTOPE_PROFILE"] = "0"
            cmd = [str(binary), "-Q", "--batch", "-l", str(scen["script"])]
            rc, out, err, wall_ms, peak_rss_mb = run_wait4(cmd, env)
            steps = parse_steps(out)
            clean_runs.append({
                "rc": rc,
                "wall_ms": wall_ms,
                "peak_rss_mb": peak_rss_mb,
                "steps": steps,
                "stderr_tail": err.strip()[-400:] if err.strip() else "",
            })

    # Verify determinism across clean runs
    flaky_fields = []
    if len(clean_runs) > 1 and all(r["rc"] == 0 for r in clean_runs):
        ref_contracts = [s.get("contract") for s in clean_runs[0]["steps"]]
        for idx in range(1, len(clean_runs)):
            cur_contracts = [s.get("contract") for s in clean_runs[idx]["steps"]]
            if cur_contracts != ref_contracts:
                flaky_fields.append(f"run_{idx}_contract_drift")

    # Median run selection by wall_ms
    sorted_runs = sorted(clean_runs, key=lambda x: x["wall_ms"])
    med_run = sorted_runs[len(sorted_runs) // 2]

    # Compute per-step median wall_ms across runs
    merged_steps = []
    n_steps = len(med_run["steps"])
    for si in range(n_steps):
        st = json.loads(json.dumps(med_run["steps"][si]))
        step_walls = [r["steps"][si]["cost"]["wall_ms"] for r in clean_runs if len(r["steps"]) > si]
        if step_walls:
            st["cost"]["wall_ms"] = round(statistics.median(step_walls), 2)
            st["cost"]["wall_ms_min"] = round(min(step_walls), 2)
            st["cost"]["wall_ms_max"] = round(max(step_walls), 2)
        merged_steps.append(st)

    # Profiled run (Oracle only) for CPU/Memory domain breakdown + strace
    syscalls = {"available": False}
    if do_profile and med_run["rc"] == 0:
        with tempfile.TemporaryDirectory(prefix=f"iso_{scen['id']}_prof_") as td:
            env = base_env.copy()
            env["ISOTOPE_TMPDIR"] = td
            env["ISOTOPE_PROFILE"] = "1"
            cmd = [str(binary), "-Q", "--batch", "-l", str(scen["script"])]
            prc, pout, _perr, _pwall, _prss = run_wait4(cmd, env)
            if prc == 0:
                psteps = parse_steps(pout)
                for si in range(min(len(merged_steps), len(psteps))):
                    if "cpu_profile" in psteps[si]["cost"]:
                        merged_steps[si]["cost"]["cpu_profile"] = psteps[si]["cost"]["cpu_profile"]
                    if "mem_profile" in psteps[si]["cost"]:
                        merged_steps[si]["cost"]["mem_profile"] = psteps[si]["cost"]["mem_profile"]
        with tempfile.TemporaryDirectory(prefix=f"iso_{scen['id']}_strace_") as td:
            env = base_env.copy()
            env["ISOTOPE_TMPDIR"] = td
            env["ISOTOPE_PROFILE"] = "0"
            cmd = [str(binary), "-Q", "--batch", "-l", str(scen["script"])]
            syscalls = run_strace_summary(cmd, env)

    return {
        "scenario_id": scen["id"],
        "title": scen["title"],
        "kind": "batch_workflow",
        "exit_code": med_run["rc"],
        "deterministic": len(flaky_fields) == 0,
        "flaky_notes": flaky_fields,
        "total_wall_ms": round(statistics.median([r["wall_ms"] for r in clean_runs]), 2),
        "peak_rss_mb": round(statistics.median([r["peak_rss_mb"] for r in clean_runs]), 2),
        "syscalls": syscalls,
        "stderr_tail": med_run["stderr_tail"],
        "steps": merged_steps,
    }


def _pty_drain(fd: int, vt: MiniVT100, quiet_s: float = 0.25, max_s: float = 6.0, wait_substr: str | None = None) -> tuple[int, float]:
    t0 = time.monotonic()
    last_rx = t0
    total_bytes = 0
    while True:
        now = time.monotonic()
        if now - t0 >= max_s:
            break
        screen_txt = "\n".join("".join(row) for row in vt.grid)
        screen_ready = (wait_substr is None) or (wait_substr in screen_txt)
        if total_bytes > 0 and screen_ready and (now - last_rx) >= quiet_s:
            break
        rlist, _, _ = select.select([fd], [], [], 0.05)
        if rlist:
            try:
                chunk = os.read(fd, 16384)
            except OSError:
                break
            if not chunk:
                break
            total_bytes += len(chunk)
            vt.feed(chunk.decode("utf-8", errors="replace"))
            last_rx = time.monotonic()
    elapsed_ms = round((last_rx - t0) * 1000.0 if total_bytes > 0 else (time.monotonic() - t0) * 1000.0, 2)
    return total_bytes, elapsed_ms


def _pty_snapshot(vt: MiniVT100) -> dict[str, Any]:
    lines = ["".join(row).rstrip() for row in vt.grid]
    non_empty = [(idx, ln) for idx, ln in enumerate(lines) if ln]
    mode_lines = [ln for ln in lines if "seq.el" in ln and ("Top" in ln or "All" in ln or "%" in ln or "Bot" in ln)]
    return {
        "cursor": [vt.cy, vt.cx],
        "non_empty_rows": len(non_empty),
        "mode_lines": mode_lines,
        "echo_area": lines[-1] if lines else "",
        "first_3_code_lines": [ln for ln in lines[1:4]],
        "window_split_detected": len(mode_lines) >= 2,
        "screen_rows": lines,
    }


def run_pty_once(binary: Path) -> dict[str, Any]:
    """Run real interactive 80x24 PTY session on a temp copy of seq.el."""
    with tempfile.TemporaryDirectory(prefix="iso_pty_") as td:
        target_file = Path(td) / "seq.el"
        shutil.copyfile(REPO_ROOT / "emacs" / "lisp" / "emacs-lisp" / "seq.el", target_file)
        master_fd, slave_fd = pty.openpty()
        winsize = struct.pack("HHHH", 24, 80, 0, 0)
        fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, winsize)

        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env["LC_ALL"] = "C.UTF-8"
        env["LANG"] = "C.UTF-8"
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)

        def _preexec():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)

        cmd = [str(binary), "-Q", "-nw", str(target_file)]
        t_start = time.monotonic()
        proc = subprocess.Popen(
            cmd,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            cwd=str(REPO_ROOT),
            env=env,
            preexec_fn=_preexec,
            close_fds=True,
        )
        os.close(slave_fd)
        vt = MiniVT100(cols=80, rows=24)
        steps = []

        try:
            # Step 1: Boot and draw seq.el
            b1, ms1 = _pty_drain(master_fd, vt, quiet_s=0.35, max_s=8.0, wait_substr="seq.el")
            snap1 = _pty_snapshot(vt)
            steps.append({
                "step_id": "step_1_boot_and_render",
                "cost": {"wall_ms": ms1, "pty_bytes_out": b1},
                "allocations": {},
                "data_shape": {"terminal_cols": 80, "terminal_rows": 24, "ansi_bytes_emitted": b1},
                "invariants": {"tty_redisplay": True, "file_open_interactive": True},
                "contract": snap1,
            })

            # Step 2: C-s seq-partition RET (incremental search + viewport jump)
            t2 = time.monotonic()
            os.write(master_fd, encode_key("C-s") + b"seq-partition" + encode_key("RET"))
            b2, ms2 = _pty_drain(master_fd, vt, quiet_s=0.30, max_s=4.0)
            snap2 = _pty_snapshot(vt)
            steps.append({
                "step_id": "step_2_isearch_jump",
                "cost": {"wall_ms": ms2, "pty_bytes_out": b2},
                "allocations": {},
                "data_shape": {"ansi_bytes_emitted": b2},
                "invariants": {"incremental_search": True, "minibuffer_active": True, "tty_redisplay": True},
                "contract": snap2,
            })

            # Step 3: C-x 2 (split window) + insert edit
            os.write(master_fd, encode_key("C-x") + b"2")
            _pty_drain(master_fd, vt, quiet_s=0.25, max_s=3.0)
            os.write(master_fd, encode_key("C-a") + b";; isotope-edit ")
            b3, ms3 = _pty_drain(master_fd, vt, quiet_s=0.30, max_s=3.0)
            snap3 = _pty_snapshot(vt)
            steps.append({
                "step_id": "step_3_split_and_edit",
                "cost": {"wall_ms": ms3, "pty_bytes_out": b3},
                "allocations": {},
                "data_shape": {"ansi_bytes_emitted": b3},
                "invariants": {"multi_window_split": True, "buffer_modified_in_both_windows": True, "tty_redisplay": True},
                "contract": snap3,
            })

            # Step 4: M-x forward-char + C-g (minibuffer cancel, zero hang)
            os.write(master_fd, encode_key("M-x") + b"forward-char")
            _pty_drain(master_fd, vt, quiet_s=0.20, max_s=2.0)
            os.write(master_fd, encode_key("C-g"))
            b4, ms4 = _pty_drain(master_fd, vt, quiet_s=0.30, max_s=3.0)
            snap4 = _pty_snapshot(vt)
            steps.append({
                "step_id": "step_4_mx_and_cancel_cg",
                "cost": {"wall_ms": ms4, "pty_bytes_out": b4},
                "allocations": {},
                "data_shape": {"ansi_bytes_emitted": b4},
                "invariants": {"recursive_edit_minibuffer": True, "c_g_quit_interrupt": True, "tty_redisplay": True},
                "contract": snap4,
            })

            # Clean exit (C-x C-c + n to discard unsaved edit)
            os.write(master_fd, encode_key("C-x") + encode_key("C-c"))
            _pty_drain(master_fd, vt, quiet_s=0.15, max_s=1.0)
            os.write(master_fd, b"n")
            _pty_drain(master_fd, vt, quiet_s=0.15, max_s=1.0)
            os.write(master_fd, b"yes\r")
            time.sleep(0.2)
        finally:
            try:
                os.close(master_fd)
            except OSError:
                pass
            if proc.poll() is None:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                except OSError:
                    proc.terminate()
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()

        total_ms = round((time.monotonic() - t_start) * 1000.0, 2)
        return {
            "rc": 0,
            "total_wall_ms": total_ms,
            "steps": steps,
        }


def run_pty_scenario(binary: Path, runs: int = 3) -> dict[str, Any]:
    results = [run_pty_once(binary) for _ in range(runs)]
    med = sorted(results, key=lambda x: x["total_wall_ms"])[len(results) // 2]
    # Check determinism on cursor + mode_lines + echo_area across runs
    flaky = []
    for si in range(len(med["steps"])):
        c0 = results[0]["steps"][si]["contract"]
        for r in results[1:]:
            ci = r["steps"][si]["contract"]
            if c0["cursor"] != ci["cursor"] or c0["mode_lines"] != ci["mode_lines"]:
                flaky.append(f"{med['steps'][si]['step_id']}_drift")
                break
        med["steps"][si]["cost"]["wall_ms"] = round(
            statistics.median([r["steps"][si]["cost"]["wall_ms"] for r in results]), 2
        )
    return {
        "scenario_id": PTY_SCENARIO["id"],
        "title": PTY_SCENARIO["title"],
        "kind": "interactive_pty",
        "exit_code": 0,
        "deterministic": len(flaky) == 0,
        "flaky_notes": flaky,
        "total_wall_ms": round(statistics.median([r["total_wall_ms"] for r in results]), 2),
        "peak_rss_mb": None,
        "syscalls": {"available": False},
        "stderr_tail": "",
        "steps": med["steps"],
    }


def cmd_record() -> None:
    oracle_dir = OUT_ROOT / "oracle"
    oracle_dir.mkdir(parents=True, exist_ok=True)
    traces = []
    for scen in BATCH_SCENARIOS:
        print(f"[record] Oracle GNU Emacs 32 -> {scen['id']} ...", flush=True)
        tr = run_batch_scenario(ORACLE_BIN, scen, runs=3, do_profile=True)
        (oracle_dir / f"{scen['id']}.yaml").write_text(yaml.safe_dump(tr, sort_keys=False, allow_unicode=True))
        traces.append(tr)
        print(f"         rc={tr['exit_code']} det={tr['deterministic']} wall={tr['total_wall_ms']}ms rss={tr['peak_rss_mb']}MiB steps={len(tr['steps'])}", flush=True)

    print(f"[record] Oracle GNU Emacs 32 -> {PTY_SCENARIO['id']} ...", flush=True)
    tr_pty = run_pty_scenario(ORACLE_BIN, runs=3)
    (oracle_dir / f"{PTY_SCENARIO['id']}.yaml").write_text(yaml.safe_dump(tr_pty, sort_keys=False, allow_unicode=True))
    traces.append(tr_pty)
    print(f"         rc={tr_pty['exit_code']} det={tr_pty['deterministic']} wall={tr_pty['total_wall_ms']}ms steps={len(tr_pty['steps'])}", flush=True)


def cmd_analyze() -> dict[str, Any]:
    oracle_dir = OUT_ROOT / "oracle"
    traces = [yaml.safe_load(p.read_text()) for p in sorted(oracle_dir.glob("*.yaml"))]

    total_wall = 0.0
    total_gc_ms = 0.0
    total_gc_runs = 0
    alloc_totals = {"conses": 0, "strings": 0, "string_bytes": 0, "vector_slots": 0, "symbols": 0, "intervals": 0, "floats": 0}
    dom_weighted_ms: dict[str, float] = {}
    dom_mem_weighted: dict[str, float] = {}
    inv_counts: dict[str, int] = {}
    total_steps = 0
    batch_steps = 0
    ascii_weighted_sum = 0.0
    utf8_weighted_sum = 0.0
    raw_total_count = 0
    sampled_chars_total = 0
    step_hotspots = []

    for tr in traces:
        for st in tr["steps"]:
            total_steps += 1
            c = st.get("cost", {})
            w = float(c.get("wall_ms", 0.0))
            if tr["kind"] == "batch_workflow":
                batch_steps += 1
                total_wall += w
                total_gc_ms += float(c.get("gc_time_ms", 0.0))
                total_gc_runs += int(c.get("gc_runs", 0))
                step_hotspots.append({
                    "scenario": tr["scenario_id"],
                    "step": st["step_id"],
                    "wall_ms": w,
                    "gc_share_pct": c.get("gc_share_pct", 0.0),
                    "top_cpu_fn": (c.get("cpu_profile", {}).get("top_hotspots") or [{}])[0].get("fn", "n/a"),
                })

                # Domain CPU attribution weighted by step wall_ms
                cp = c.get("cpu_profile", {}).get("by_domain_pct", {})
                if cp:
                    for dom, pct in cp.items():
                        dom_weighted_ms[dom] = dom_weighted_ms.get(dom, 0.0) + w * (float(pct) / 100.0)
                else:
                    dom_weighted_ms["unattributed_short_step"] = dom_weighted_ms.get("unattributed_short_step", 0.0) + w

                mp = c.get("mem_profile", {}).get("by_domain_pct", {})
                st_alloc_bytes = st.get("allocations", {}).get("string_bytes", 0) + st.get("allocations", {}).get("conses", 0) * 16 + st.get("allocations", {}).get("vector_slots", 0) * 8
                if mp and st_alloc_bytes > 0:
                    for dom, pct in mp.items():
                        dom_mem_weighted[dom] = dom_mem_weighted.get(dom, 0.0) + st_alloc_bytes * (float(pct) / 100.0)

            al = st.get("allocations", {})
            for k in alloc_totals:
                alloc_totals[k] += int(al.get(k, 0))

            ds = st.get("data_shape", {})
            sc = int(ds.get("sampled_chars", 0))
            if sc > 0:
                sampled_chars_total += sc
                ascii_weighted_sum += sc * float(ds.get("ascii_pct", 0.0))
                utf8_weighted_sum += sc * float(ds.get("utf8_non_ascii_pct", 0.0))
                raw_total_count += int(ds.get("raw_non_utf8_count", 0))

            for ik, iv in st.get("invariants", {}).items():
                active = (iv is True) or (isinstance(iv, int) and not isinstance(iv, bool) and iv > 0)
                if active:
                    inv_counts[ik] = inv_counts.get(ik, 0) + 1

    dom_cpu_pct = {
        k: round((v / total_wall) * 100.0, 1) if total_wall > 0 else 0.0
        for k, v in sorted(dom_weighted_ms.items(), key=lambda x: -x[1])
    }
    mem_sum = sum(dom_mem_weighted.values())
    dom_mem_pct = {
        k: round((v / mem_sum) * 100.0, 1) if mem_sum > 0 else 0.0
        for k, v in sorted(dom_mem_weighted.items(), key=lambda x: -x[1])
    }
    avg_str_len = round(alloc_totals["string_bytes"] / alloc_totals["strings"], 1) if alloc_totals["strings"] > 0 else 0.0
    step_hotspots.sort(key=lambda x: -x["wall_ms"])

    rare_tricky_invariants = {
        "raw_bytes_present",
        "narrowing_active",
        "after_change_hooks_fired",
        "file_name_handlers_fired",
        "markers_with_insertion_type",
        "overlays_active",
        "overlay_priority_used",
        "c_g_quit_interrupt",
        "recursive_edit_minibuffer",
    }
    inv_rows = []
    for k, v in sorted(inv_counts.items(), key=lambda x: -x[1]):
        share = round((v / total_steps) * 100.0, 1)
        is_tricky = k in rare_tricky_invariants
        inv_rows.append({
            "invariant": k,
            "kind": "emacs_semantic_edge" if is_tricky else "core_capability",
            "active_steps": v,
            "share_of_steps_pct": share,
            "recommended_tier": "guarded_cold_escape" if (is_tricky and share < 20.0) else "fast_path",
        })

    insights = {
        "corpus_summary": {
            "scenarios": len(traces),
            "total_steps": total_steps,
            "batch_compute_wall_ms": round(total_wall, 2),
            "total_gc_runs": total_gc_runs,
            "total_gc_time_ms": round(total_gc_ms, 2),
            "gc_share_of_compute_pct": round((total_gc_ms / total_wall) * 100.0, 1) if total_wall > 0 else 0.0,
        },
        "domain_cpu_breakdown_pct": dom_cpu_pct,
        "domain_mem_breakdown_pct": dom_mem_pct,
        "allocation_anatomy": {
            **alloc_totals,
            "weighted_avg_string_bytes": avg_str_len,
            "conses_per_ms": round(alloc_totals["conses"] / total_wall, 1) if total_wall > 0 else 0.0,
        },
        "text_encoding_anatomy": {
            "total_sampled_chars": sampled_chars_total,
            "ascii_pct": round(ascii_weighted_sum / sampled_chars_total, 3) if sampled_chars_total > 0 else 100.0,
            "utf8_non_ascii_pct": round(utf8_weighted_sum / sampled_chars_total, 3) if sampled_chars_total > 0 else 0.0,
            "raw_non_utf8_bytes_observed": raw_total_count,
        },
        "invariant_activation_matrix": inv_rows,
        "top_5_slowest_steps": step_hotspots[:5],
    }
    (OUT_ROOT / "architecture_insights.yaml").write_text(yaml.safe_dump(insights, sort_keys=False, allow_unicode=True))
    print(yaml.safe_dump(insights, sort_keys=False, allow_unicode=True))
    return insights


def diff_contracts(oracle_c: dict[str, Any], cand_c: dict[str, Any], kind: str) -> list[str]:
    """Produce human-readable diffs (no opaque hashes unless text itself differs)."""
    diffs = []
    if kind == "interactive_pty":
        if oracle_c.get("cursor") != cand_c.get("cursor"):
            diffs.append(f"cursor: expected {oracle_c.get('cursor')}, got {cand_c.get('cursor')}")
        if oracle_c.get("window_split_detected") != cand_c.get("window_split_detected"):
            diffs.append(f"window_split: expected {oracle_c.get('window_split_detected')}, got {cand_c.get('window_split_detected')}")
        if oracle_c.get("mode_lines") != cand_c.get("mode_lines"):
            diffs.append(f"mode_line: expected {oracle_c.get('mode_lines')}, got {cand_c.get('mode_lines')}")
        if oracle_c.get("echo_area") != cand_c.get("echo_area"):
            diffs.append(f"echo_area: expected {oracle_c.get('echo_area')!r}, got {cand_c.get('echo_area')!r}")
        if oracle_c.get("first_3_code_lines") != cand_c.get("first_3_code_lines"):
            diffs.append(f"visible_code_top3: expected {oracle_c.get('first_3_code_lines')}, got {cand_c.get('first_3_code_lines')}")
        return diffs

    for k, ov in oracle_c.items():
        cv = cand_c.get(k)
        if ov != cv:
            if k == "visible_faces_sample":
                o_faces = [(x.get("text"), x.get("face")) for x in (ov or [])[:4]]
                c_faces = [(x.get("text"), x.get("face")) for x in (cv or [])[:4]]
                if o_faces != c_faces:
                    diffs.append(f"font_lock_faces: expected {o_faces}, got {c_faces}")
            elif k in ("content_sha256", "saved_raw_sha256"):
                diffs.append(f"{k}: byte mismatch (oracle={str(ov)[:12]}.. vs cand={str(cv)[:12]}..)")
            else:
                diffs.append(f"{k}: expected {ov!r}, got {cv!r}")
    return diffs


def cmd_compare(cand_name: str, cand_bin: Path) -> None:
    oracle_dir = OUT_ROOT / "oracle"
    cand_dir = OUT_ROOT / cand_name
    cand_dir.mkdir(parents=True, exist_ok=True)

    scorecard_scenarios = []
    step_perf_rows = []
    steps_total = 0
    steps_passed = 0

    all_scens = [(s, "batch") for s in BATCH_SCENARIOS] + [(PTY_SCENARIO, "pty")]
    for scen, mode in all_scens:
        print(f"[compare:{cand_name}] -> {scen['id']} ...", flush=True)
        oracle_tr = yaml.safe_load((oracle_dir / f"{scen['id']}.yaml").read_text())
        if mode == "batch":
            cand_tr = run_batch_scenario(cand_bin, scen, runs=3, do_profile=False)
        else:
            cand_tr = run_pty_scenario(cand_bin, runs=3)
        (cand_dir / f"{scen['id']}.yaml").write_text(yaml.safe_dump(cand_tr, sort_keys=False, allow_unicode=True))

        step_results = []
        o_steps = oracle_tr["steps"]
        c_steps = {s["step_id"]: s for s in cand_tr["steps"]}
        for ost in o_steps:
            steps_total += 1
            sid = ost["step_id"]
            cst = c_steps.get(sid)
            if cst is None:
                diffs = [f"step_missing_or_crashed (exit_code={cand_tr['exit_code']}, stderr={cand_tr['stderr_tail'][:120]})"]
                ow = ost["cost"]["wall_ms"]
                cw = None
                speedup = None
            else:
                diffs = diff_contracts(ost["contract"], cst["contract"], oracle_tr["kind"])
                ow = ost["cost"]["wall_ms"]
                cw = cst["cost"]["wall_ms"]
                speedup = round(ow / cw, 2) if (cw and cw > 0) else None

            passed = len(diffs) == 0 and cand_tr["exit_code"] == 0
            if passed:
                steps_passed += 1
            step_results.append({
                "step_id": sid,
                "status": "PASS" if passed else "FAIL",
                "oracle_ms": ow,
                "candidate_ms": cw,
                "speedup_x": speedup,
                "diffs": diffs,
            })
            if speedup is not None and mode == "batch":
                step_perf_rows.append({
                    "scenario": scen["id"],
                    "step": sid,
                    "oracle_ms": ow,
                    "candidate_ms": cw,
                    "speedup_x": speedup,
                    "status": "PASS" if passed else "FAIL",
                })

        rss_ratio = (
            round(cand_tr["peak_rss_mb"] / oracle_tr["peak_rss_mb"], 2)
            if (cand_tr.get("peak_rss_mb") and oracle_tr.get("peak_rss_mb"))
            else None
        )
        wall_speedup = (
            round(oracle_tr["total_wall_ms"] / cand_tr["total_wall_ms"], 2)
            if (cand_tr.get("total_wall_ms") and cand_tr["total_wall_ms"] > 0)
            else None
        )
        scorecard_scenarios.append({
            "scenario_id": scen["id"],
            "title": scen["title"],
            "status": "PASS" if all(s["status"] == "PASS" for s in step_results) else "FAIL",
            "steps_passed": f"{sum(1 for s in step_results if s['status'] == 'PASS')}/{len(step_results)}",
            "oracle_wall_ms": oracle_tr["total_wall_ms"],
            "candidate_wall_ms": cand_tr["total_wall_ms"],
            "speedup_x": wall_speedup,
            "oracle_rss_mb": oracle_tr.get("peak_rss_mb"),
            "candidate_rss_mb": cand_tr.get("peak_rss_mb"),
            "rss_ratio_x": rss_ratio,
            "steps": step_results,
        })

    step_perf_rows.sort(key=lambda x: -x["speedup_x"])
    scorecard = {
        "candidate": cand_name,
        "summary": {
            "scenarios_passed": f"{sum(1 for s in scorecard_scenarios if s['status'] == 'PASS')}/{len(scorecard_scenarios)}",
            "steps_passed": f"{steps_passed}/{steps_total}",
            "top_wins": step_perf_rows[:3],
            "worst_regressions": list(reversed(step_perf_rows[-3:])),
        },
        "scenarios": scorecard_scenarios,
    }
    out_path = OUT_ROOT / f"scorecard_{cand_name}.yaml"
    out_path.write_text(yaml.safe_dump(scorecard, sort_keys=False, allow_unicode=True))
    print(yaml.safe_dump(scorecard, sort_keys=False, allow_unicode=True))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["record", "analyze", "compare"])
    ap.add_argument("--candidate", default="bloodmacs_v1")
    ap.add_argument("--binary", default=str(BLOODMACS_BIN))
    args = ap.parse_args()
    if args.cmd == "record":
        cmd_record()
    elif args.cmd == "analyze":
        cmd_analyze()
    elif args.cmd == "compare":
        cmd_compare(args.candidate, Path(args.binary))


if __name__ == "__main__":
    main()
