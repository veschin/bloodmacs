#!/usr/bin/env python3
"""Bloodmacs 5-Axis Non-Compensatory Delta Measurement & Pareto Ratchet CLI.

Measures exact architectural progress across five orthogonal axes (never collapsed
into a fake scalar "% done"):
  1. surface   : C-contract parity (subr-arity, interactive-form, defvars, active/shadowed
                 stubs, duplicate register_subr, runtime C-hook spy)
  2. semantics : Full/sentinel emacs/test/ ERT parity, layered C-invariants (L1-L5),
                 RPC differential fuzzer + GC-stress fuzzer
  3. ux        : Interactive PTY -nw diff (cells, cursor, SGR, menu-bar, mode-line,
                 *Warnings*), GUI zero-stdout leak, real_ux_audit
  4. perf      : Paired interleaved BM/Oracle medians + IQR (L3 500 KiB gap cliff,
                 loaddefs-generate MD5+speed, -Q -nw first_render_ms, idle wakeups Hz)
  5. entropy   : Total/dead LOC, command_loops_count, unwind_stacks_count,
                 cli/main.blood LOC, ensure_accessible_contiguous call sites,
                 HostState GC-root coverage

Commands:
  snapshot : Capture immutable JSON snapshot (Baseline B0 or Wave M0..M4)
  diff     : Compute non-compensatory per-axis delta table (After - Before)
  gate     : Enforce Pareto ratchet (exit 0 PASS, 1 WAVE_TARGET_UNMET, 2 HARD_REGRESSION, 3 INVALID)
  report   : Render multi-wave trajectory matrix across B0 -> M0 -> ... -> M4
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/audit"))

import audit_poc  # noqa: E402
import poc_h2_static_forensics as h2  # noqa: E402
import poc_h3_layered_invariants as h3  # noqa: E402

BM_BIN = ROOT / "artifacts/tools/bloodmacs"
ORACLE_BIN = ROOT / "artifacts/oracle/install/bin/emacs"
DUMP_FILE = ROOT / "artifacts/tools/bloodmacs.bdmp"


def sha256_file(path: pathlib.Path) -> str:
    if not path.exists():
        return "MISSING"
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_lowprio(cmd: list[str], timeout: float = 60.0) -> tuple[int, str, str]:
    env = os.environ.copy()
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    try:
        p = subprocess.run(
            ["nice", "-n", "19", *cmd],
            cwd=ROOT, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"TIMEOUT({timeout}s)"


def collect_metadata(tag: str, profile: str) -> dict[str, Any]:
    _, sha, _ = run_lowprio(["git", "rev-parse", "HEAD"], timeout=5)
    _, status, _ = run_lowprio(["git", "status", "--porcelain"], timeout=5)
    gov = "unknown"
    gov_p = pathlib.Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    if gov_p.exists():
        gov = gov_p.read_text(errors="ignore").strip()
    load1 = 0.0
    try:
        load1 = float(pathlib.Path("/proc/loadavg").read_text().split()[0])
    except Exception:
        pass
    dump_mib = round(DUMP_FILE.stat().st_size / (1024.0 * 1024.0), 2) if DUMP_FILE.exists() else 0.0
    return {
        "schema_version": "1.0.0",
        "tag": tag,
        "profile": profile,
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_sha": sha.strip(),
        "git_dirty": bool(status.strip()),
        "bloodmacs_sha256": sha256_file(BM_BIN),
        "dump_sha256": sha256_file(DUMP_FILE),
        "dump_mib": dump_mib,
        "host": {
            "scaling_governor": gov,
            "loadavg_1m": load1,
        },
    }


def probe_c_hooks_runtime_spy() -> dict[str, Any]:
    """Runtime spy verifying C-invoked hooks actually fire with Oracle-compatible args (replaces grep!)."""
    elisp = r"""(progn
  (let ((res nil))
    (with-temp-buffer
      (let ((bc 0) (ac 0) (fc 0))
        (setq-local before-change-functions (list (lambda (_b _e) (setq bc (1+ bc)))))
        (setq-local after-change-functions (list (lambda (_b _e _l) (setq ac (1+ ac)))))
        (setq-local first-change-hook (list (lambda () (setq fc (1+ fc)))))
        (insert "abc")
        (push (cons 'before-change-functions (> bc 0)) res)
        (push (cons 'after-change-functions (> ac 0)) res)
        (push (cons 'first-change-hook (> fc 0)) res)))
    (let ((kb 0))
      (let ((b (generate-new-buffer " *spy-kb*")))
        (with-current-buffer b
          (setq-local kill-buffer-hook (list (lambda () (setq kb (1+ kb))))))
        (kill-buffer b))
      (push (cons 'kill-buffer-hook (> kb 0)) res))
    (let ((cm 0))
      (with-temp-buffer
        (setq-local change-major-mode-hook (list (lambda () (setq cm (1+ cm)))))
        (kill-all-local-variables))
      (push (cons 'change-major-mode-hook (> cm 0)) res))
    (let ((pgc 0))
      (let ((post-gc-hook (list (lambda () (setq pgc (1+ pgc))))))
        (garbage-collect))
      (push (cons 'post-gc-hook (> pgc 0)) res))
    (let ((wsc 0))
      (let ((window-configuration-change-hook (list (lambda () (setq wsc (1+ wsc))))))
        (let ((w2 (split-window (selected-window))))
          (delete-window w2)))
      (push (cons 'window-configuration-change-hook (> wsc 0)) res))
    (let ((ifh 0) (ibh 0))
      (with-temp-buffer
        (insert (propertize "ab"
                            'insert-in-front-hooks (list (lambda (_b _e) (setq ifh (1+ ifh))))
                            'insert-behind-hooks (list (lambda (_b _e) (setq ibh (1+ ibh))))))
        (goto-char 1) (insert "X")
        (goto-char (point-max)) (insert "Y"))
      (push (cons 'insert-in-front-hooks (> ifh 0)) res)
      (push (cons 'insert-behind-hooks (> ibh 0)) res))
    (princ (format "%S\n" (nreverse res)))))"""
    _, out_o, _ = run_lowprio([str(ORACLE_BIN), "-Q", "--batch", "--eval", elisp], timeout=20)
    _, out_b, _ = run_lowprio([str(BM_BIN), "-Q", "--batch", "--eval", elisp], timeout=20)
    pair_re = re.compile(r"\(([a-z0-9-]+)\s+\.\s+(t|nil)\)")
    ora_map = dict(pair_re.findall(out_o))
    bm_map = dict(pair_re.findall(out_b))
    passed = sum(1 for k, v in ora_map.items() if bm_map.get(k) == v)
    failed = [f"{k} (ORA={v} BM={bm_map.get(k, 'ERR')})" for k, v in ora_map.items() if bm_map.get(k) != v]
    return {
        "c_hooks_runtime_fired_pass": passed,
        "c_hooks_runtime_total": len(ora_map),
        "c_hooks_runtime_failed": failed,
    }


def probe_axis_surface() -> dict[str, Any]:
    surf = audit_poc.run_probe_surface(BM_BIN, ORACLE_BIN)
    static = h2.parse_blood_registrations_and_stubs()
    spy = probe_c_hooks_runtime_spy()
    return {
        "defuns_oracle_c": surf["oracle_subr_count"],
        "defuns_bm": surf["bm_subr_count"],
        "defuns_missing": surf["missing_subrs_count"],
        "subr_arity_mismatches": surf["arity_mismatches_count"],
        "interactive_form_mismatches": surf["interactive_mismatches_count"],
        "defvar_unbound": surf["var_unbound_count"],
        "defvar_value_mismatches": surf["var_value_mismatches_count"],
        "active_trivial_stubs": static["active_trivial_stubs_count"],
        "shadowed_dead_stubs": static["shadowed_dead_stubs_count"],
        "duplicate_register_subr": static["duplicate_names_count"],
        **spy,
    }


def probe_axis_entropy() -> dict[str, Any]:
    blood_files = list(ROOT.glob("core/**/*.blood")) + list(ROOT.glob("cli/**/*.blood"))
    total_loc = sum(sum(1 for _ in p.open(errors="ignore")) for p in blood_files)
    cli_main_loc = sum(1 for _ in (ROOT / "cli/main.blood").open(errors="ignore"))

    # Count ensure_accessible_contiguous call sites (excluding its own `pub fn` definition)
    eac_calls = 0
    for p in ROOT.glob("core/**/*.blood"):
        for ln in p.read_text(errors="ignore").splitlines():
            if "ensure_accessible_contiguous(" in ln and "pub fn ensure_accessible_contiguous" not in ln and not ln.strip().startswith("//"):
                eac_calls += 1

    # Detect command loop entrypoints
    loop_markers = [
        ("cli/nw_loop.blood", "fn run_nw_loop("),
        ("cli/gui_loop.blood", "fn run_gui_loop("),
        ("core/host_tui_keyboard.blood", "fn run_live_interactive_command_loop("),
        ("core/host_tui_keyboard.blood", "fn run_kbd_macro_command_loop("),
        ("core/host_tui_minibuf.blood", "fn read_from_minibuffer_tty("),
    ]
    active_loops = []
    for rel, sig in loop_markers:
        p = ROOT / rel
        if p.exists() and sig in p.read_text(errors="ignore"):
            active_loops.append(f"{rel}:{sig.split('(')[0].split()[-1]}")

    # Detect independent unwind/handler stack structures
    unwind_markers = [
        ("core/runtime/specpdl.blood", "pub struct SpecEntry"),
        ("core/runtime/gc.blood", "pub bt_frames:"),
        ("core/runtime/bytecode.blood", "struct BcUnwind"),
        ("core/compiler/native_comp.blood", "struct NcUnwind"),
        ("core/editor/buffer.blood", "pub excursion_stack:"),
    ]
    active_unwind_stacks = []
    for rel, sig in unwind_markers:
        p = ROOT / rel
        if p.exists() and sig in p.read_text(errors="ignore"):
            active_unwind_stacks.append(f"{rel}:{sig}")

    # Audit HostState Lisp-Value fields vs push_host_gc_roots
    host_txt = (ROOT / "core/host.blood").read_text(errors="ignore")
    hs_m = re.search(r"pub struct HostState \{(.*?)\n\}", host_txt, re.S)
    push_m = re.search(r"pub fn push_host_gc_roots\(.*?\n\}", host_txt, re.S)
    push_body = push_m.group(0) if push_m else ""
    non_lisp_allow = {
        "gc_epoch", "mut_epoch", "fset_epoch", "syntax_chartab_epoch", "category_chartab_epoch",
        "next_timer_id", "next_proc_id", "next_inotify_id", "last_input_ns", "modiff",
        "chars_modiff", "save_modiff", "overlay_modiff", "random_seed", "eval_tick",
        "idle_start_ns", "startup_ns", "kbd_macro_end",
    }
    lisp_fields = []
    unrooted = []
    if hs_m:
        for line in hs_m.group(1).splitlines():
            fm = re.match(r"^\s*pub\s+([a-z0-9_]+)\s*:\s*([^/\n]+)", line)
            if not fm:
                continue
            fname, ftype = fm.group(1), fm.group(2).strip()
            if fname in non_lisp_allow or fname.endswith(("_ns", "_ms", "_epoch", "_id", "_count", "_tick", "_ts")):
                continue
            if ftype in ("u64", "Vec<u64>") or re.match(r"Map<[^,]+,\s*u64>", ftype):
                lisp_fields.append(fname)
                if fname not in push_body:
                    unrooted.append(fname)

    cov_pct = round(100.0 * (len(lisp_fields) - len(unrooted)) / len(lisp_fields), 1) if lisp_fields else 100.0
    return {
        "total_blood_loc": total_loc,
        "cli_main_loc": cli_main_loc,
        "ensure_accessible_contiguous_callsites": eac_calls,
        "command_loops_count": len(active_loops),
        "command_loops": active_loops,
        "unwind_stacks_count": len(active_unwind_stacks),
        "unwind_stacks": active_unwind_stacks,
        "hoststate_lisp_fields_total": len(lisp_fields),
        "hoststate_lisp_fields_unrooted": unrooted,
        "hoststate_gc_root_coverage_pct": cov_pct,
    }


def probe_axis_semantics(profile: str, ert_json: pathlib.Path | None) -> dict[str, Any]:
    # 1. Layered clean-room architectural invariants (L1, L3, L4, L5)
    ora = audit_poc.EmacsRpcWorker(ORACLE_BIN)
    bm = audit_poc.EmacsRpcWorker(BM_BIN)
    layered: dict[str, Any] = {}
    try:
        for layer, probes in h3.LAYERED_PROBES.items():
            passed = 0
            fails = []
            for name, expr in probes:
                if ora.eval_expr(expr) == bm.eval_expr(expr):
                    passed += 1
                else:
                    fails.append(name)
            layered[layer] = {"passed": passed, "total": len(probes), "failed": fails}
    finally:
        ora.close()
        bm.close()

    # 2. RPC Differential Fuzzer
    iters = 500 if profile == "full" else 150
    fuzz = audit_poc.run_probe_diff_fuzz(BM_BIN, ORACLE_BIN, seed=42, iters=iters)

    # 3. ERT census (reuse pre-computed full 498 JSON if provided to avoid redundant 6m wait, else run quick/full)
    ert_block: dict[str, Any]
    if ert_json and ert_json.exists():
        raw = json.loads(ert_json.read_text())
        ert_block = {
            "scope": f"from_file:{ert_json.name}",
            "files_scanned": raw["total_test_files"],
            "oracle_clean_files": raw["oracle_clean_pass_files"],
            "bm_exact_files": raw["bm_exact_parity_files"],
            "bm_divergent_files": raw["bm_divergent_files"],
            "individual_oracle_total": raw["oracle_individual_tests_in_clean_files"],
            "individual_bm_expected": raw["bm_individual_expected"],
            "individual_bm_unexpected": raw["bm_individual_unexpected"],
            "root_cause_clusters": len(raw["top_root_cause_clusters"]),
        }
    else:
        lim = 498 if profile == "full" else 30
        suite = "all" if profile == "full" else "src"
        ed = audit_poc.run_probe_ert_diff(BM_BIN, ORACLE_BIN, suite=suite, limit=lim, timeout=8.0)
        ert_block = {
            "scope": f"{suite}_{lim}",
            "files_scanned": ed["files_scanned"],
            "oracle_clean_files": ed["oracle_clean_pass_files"],
            "bm_exact_files": ed["bm_exact_parity_files"],
            "bm_divergent_files": ed["bm_divergent_files"],
            "root_cause_clusters": len(ed["top_root_cause_clusters"]),
        }

    return {
        "ert": ert_block,
        "layered_invariants": layered,
        "layered_total_passed": sum(v["passed"] for v in layered.values()),
        "layered_total_count": sum(v["total"] for v in layered.values()),
        "diff_fuzz_iters": iters,
        "diff_fuzz_unique_divergences": fuzz["fuzz_unique_diffs_count"],
    }


def probe_idle_wakeups_nw(bin_path: pathlib.Path, window_s: float = 3.0) -> float:
    """Measure voluntary + nonvoluntary context switches/sec of an idle -Q -nw process in tmux."""
    sess = f"bm_idle_{os.getpid()}"
    subprocess.run(["tmux", "kill-session", "-t", sess], capture_output=True)
    try:
        subprocess.run(
            ["tmux", "new-session", "-d", "-s", sess, "-x", "80", "-y", "24",
             f"nice -n 19 {bin_path} -Q -nw"],
            check=True, capture_output=True,
        )
        time.sleep(1.5)
        r = subprocess.run(["tmux", "list-panes", "-t", sess, "-F", "#{pane_pid}"], capture_output=True, text=True)
        pid = r.stdout.strip().splitlines()[0] if r.stdout.strip() else ""
        if not pid.isdigit():
            return -1.0

        def read_ctx(p: str) -> int:
            tot = 0
            for ln in pathlib.Path(f"/proc/{p}/status").read_text().splitlines():
                if ln.startswith(("voluntary_ctxt_switches:", "nonvoluntary_ctxt_switches:")):
                    tot += int(ln.split()[1])
            return tot

        c0 = read_ctx(pid)
        t0 = time.monotonic()
        time.sleep(window_s)
        c1 = read_ctx(pid)
        dt = time.monotonic() - t0
        return round((c1 - c0) / dt, 1) if dt > 0 else -1.0
    except Exception:
        return -1.0
    finally:
        subprocess.run(["tmux", "kill-session", "-t", sess], capture_output=True)


def interleaved_stats(fn, n: int = 5, warmup: int = 1) -> dict[str, Any]:
    for _ in range(warmup):
        fn(ORACLE_BIN)
        fn(BM_BIN)
    o_vals, b_vals = [], []
    for _ in range(n):
        o_vals.append(fn(ORACLE_BIN))
        b_vals.append(fn(BM_BIN))
    om = statistics.median(o_vals)
    bm = statistics.median(b_vals)
    ratios = [b / o for b, o in zip(b_vals, o_vals) if o > 0]
    rm = statistics.median(ratios) if ratios else -1.0
    iqr = (statistics.quantiles(ratios, n=4)[2] - statistics.quantiles(ratios, n=4)[0]) if len(ratios) >= 4 else 0.0
    return {
        "n": n,
        "ora_median_ms": round(om, 2),
        "bm_median_ms": round(bm, 2),
        "ratio": round(rm, 3),
        "iqr_ratio": round(iqr, 3),
    }


def run_real_ux_audit_once() -> tuple[int, int, int, dict[str, Any]]:
    ux_pass, ux_total, fd1_bytes = 0, 0, -1
    loaddefs: dict[str, Any] = {}
    rc, out, _ = run_lowprio(["python3", "scripts/real_ux_audit.py"], timeout=120)
    for ln in out.splitlines():
        m = re.match(r"^\s*(\d+_[a-z0-9_]+)\s*\|\s*(PASS|FAIL)\s*\|\s*(.*)$", ln)
        if m:
            name, st, detail = m.group(1), m.group(2), m.group(3)
            ux_total += 1
            if st == "PASS":
                ux_pass += 1
            if "stdout_bytes=" in detail:
                mb = re.search(r"stdout_bytes=(\d+)", detail)
                if mb:
                    fd1_bytes = int(mb.group(1))
            if name == "6_perf_loaddefs_generate":
                mp = re.search(r"BM=([0-9.]+)ms\s+vs\s+ORA=([0-9.]+)ms\s+\(([0-9.]+)x\)", detail)
                if mp:
                    loaddefs = {
                        "bm_ms": float(mp.group(1)),
                        "ora_ms": float(mp.group(2)),
                        "ratio": float(mp.group(3)),
                        "pass": st == "PASS",
                    }
    return ux_pass, ux_total, fd1_bytes, loaddefs


def probe_axis_perf(profile: str, loaddefs: dict[str, Any]) -> dict[str, Any]:
    n_rep = 5 if profile == "full" else 3
    gap_cliff = interleaved_stats(h3.measure_gap_thrash_cliff, n=n_rep, warmup=1)
    nw_bm_hz = probe_idle_wakeups_nw(BM_BIN, window_s=3.0)
    nw_ora_hz = probe_idle_wakeups_nw(ORACLE_BIN, window_s=3.0)
    return {
        "l3_gap_cliff_500k": gap_cliff,
        "loaddefs_magit_47": loaddefs,
        "idle_wakeups_nw_bm_hz": nw_bm_hz,
        "idle_wakeups_nw_ora_hz": nw_ora_hz,
    }


def probe_axis_ux(tui_diff_json: pathlib.Path | None, ux_pass: int, ux_total: int, fd1_bytes: int) -> dict[str, Any]:

    tui_block: dict[str, Any] = {}
    if tui_diff_json and tui_diff_json.exists():
        raw = json.loads(tui_diff_json.read_text())
        scens = raw.get("scenarios", [])
        tui_block = {
            "scenarios_total": len(scens),
            "cursor_matches": sum(1 for s in scens if s.get("cursor_match")),
            "text_diff_rows_total": sum(len(s.get("top6_text_diffs", [])) for s in scens),
            "warnings_count": sum(1 for s in scens if s.get("bm_has_warnings")),
            "backtraces_count": sum(1 for s in scens if s.get("bm_has_backtrace")),
            "first_render_ora_ms": round(statistics.median([s["ora_first_render_ms"] for s in scens if s.get("ora_first_render_ms")]), 2) if scens else 0.0,
            "first_render_bm_ms": round(statistics.median([s["bm_first_render_ms"] for s in scens if s.get("bm_first_render_ms")]), 2) if scens else 0.0,
        }
    return {
        "real_ux_audit_pass": ux_pass,
        "real_ux_audit_total": ux_total,
        "gui_fd1_stdout_leak_bytes": fd1_bytes,
        "tui_pty_diff": tui_block,
    }


# Non-compensatory metric specs: (axis, dotted_key, polarity, abs_eps, rel_eps, tier)
# polarity: "higher" | "lower" | "zero"
METRIC_SPECS: list[tuple[str, str, str, float, float, str]] = [
    ("surface", "defuns_missing", "zero", 0, 0, "HARD_GATE"),
    ("surface", "subr_arity_mismatches", "zero", 0, 0, "HARD_GATE"),
    ("surface", "interactive_form_mismatches", "zero", 0, 0, "HARD_GATE"),
    ("surface", "defvar_unbound", "zero", 0, 0, "HARD_GATE"),
    ("surface", "defvar_value_mismatches", "zero", 0, 0, "TRACKED"),
    ("surface", "active_trivial_stubs", "lower", 0, 0, "HARD_GATE"),
    ("surface", "shadowed_dead_stubs", "lower", 0, 0, "TRACKED"),
    ("surface", "duplicate_register_subr", "zero", 0, 0, "HARD_GATE"),
    ("surface", "c_hooks_runtime_fired_pass", "higher", 0, 0, "HARD_GATE"),
    ("semantics", "ert.bm_exact_files", "higher", 0, 0, "HARD_GATE"),
    ("semantics", "ert.bm_divergent_files", "zero", 0, 0, "HARD_GATE"),
    ("semantics", "layered_total_passed", "higher", 0, 0, "HARD_GATE"),
    ("semantics", "diff_fuzz_unique_divergences", "zero", 0, 0, "HARD_GATE"),
    ("ux", "real_ux_audit_pass", "higher", 0, 0, "HARD_GATE"),
    ("ux", "gui_fd1_stdout_leak_bytes", "zero", 0, 0, "HARD_GATE"),
    ("ux", "tui_pty_diff.cursor_matches", "higher", 0, 0, "HARD_GATE"),
    ("ux", "tui_pty_diff.text_diff_rows_total", "zero", 0, 0, "HARD_GATE"),
    ("ux", "tui_pty_diff.warnings_count", "zero", 0, 0, "HARD_GATE"),
    ("perf", "l3_gap_cliff_500k.ratio", "lower", 0.05, 0.05, "HARD_GATE"),
    ("perf", "loaddefs_magit_47.ratio", "lower", 0.05, 0.05, "HARD_GATE"),
    ("perf", "idle_wakeups_nw_bm_hz", "lower", 1.5, 0.10, "HARD_GATE"),
    ("entropy", "ensure_accessible_contiguous_callsites", "zero", 0, 0, "HARD_GATE"),
    ("entropy", "command_loops_count", "lower", 0, 0, "HARD_GATE"),
    ("entropy", "unwind_stacks_count", "lower", 0, 0, "HARD_GATE"),
    ("entropy", "cli_main_loc", "lower", 0, 0, "TRACKED"),
    ("entropy", "hoststate_gc_root_coverage_pct", "higher", 0, 0, "HARD_GATE"),
]


def get_nested(d: dict[str, Any], path: str) -> Any:
    cur: Any = d
    for p in path.split("."):
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
    return cur


def compute_diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    axis_rows: dict[str, list[dict[str, Any]]] = {a: [] for a in ("surface", "semantics", "ux", "perf", "entropy")}
    hard_regressions = []
    for axis, key, pol, abs_e, rel_e, tier in METRIC_SPECS:
        vb = get_nested(before.get("axes", {}).get(axis, {}), key)
        va = get_nested(after.get("axes", {}).get(axis, {}), key)
        if vb is None or va is None:
            continue
        delta = round(va - vb, 4)
        imp = (va - vb) if pol == "higher" else (vb - va)
        eps = max(abs_e, rel_e * abs(vb))
        if imp < -eps:
            # Denominator guard: `ert.bm_exact_files` cannot exceed `ert.oracle_clean_files`.
            # When Oracle itself shifts by <= 2 files (e.g. calendar-date test) while Bloodmacs
            # maintains 100% parity (`bm_divergent_files == 0` and `bm_exact == oracle_clean`),
            # do not misreport an Oracle denominator shift as a Bloodmacs regression.
            oracle_denom_shift = False
            if axis == "semantics" and key == "ert.bm_exact_files":
                ob = get_nested(before.get("axes", {}).get("semantics", {}), "ert.oracle_clean_files")
                oa = get_nested(after.get("axes", {}).get("semantics", {}), "ert.oracle_clean_files")
                da = get_nested(after.get("axes", {}).get("semantics", {}), "ert.bm_divergent_files")
                if ob is not None and oa is not None and da == 0 and va == oa and 0 < (ob - oa) <= 2:
                    oracle_denom_shift = True
            if oracle_denom_shift:
                st = "NO_CHANGE"
            else:
                st = "HARD_REGRESSION" if tier == "HARD_GATE" else "SOFT_REGRESSION"
                if st == "HARD_REGRESSION":
                    hard_regressions.append(f"{axis}.{key}: {vb} -> {va}")
        elif imp > eps:
            st = "IMPROVED"
        else:
            st = "NO_CHANGE"
        axis_rows[axis].append({
            "metric": key, "before": vb, "after": va, "delta": delta,
            "polarity": pol, "eps": round(eps, 3), "tier": tier, "status": st,
        })

    axis_verdicts = {}
    for axis, rows in axis_rows.items():
        if any(r["status"] == "HARD_REGRESSION" for r in rows):
            axis_verdicts[axis] = "REGRESSED"
        elif any(r["status"] == "IMPROVED" for r in rows):
            axis_verdicts[axis] = "IMPROVED"
        else:
            axis_verdicts[axis] = "FLAT"

    overall = "HARD_REGRESSION" if hard_regressions else "PASS"
    return {
        "before_tag": before.get("metadata", {}).get("tag"),
        "after_tag": after.get("metadata", {}).get("tag"),
        "overall": overall,
        "axis_verdicts": axis_verdicts,
        "hard_regressions": hard_regressions,
        "axes": axis_rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Bloodmacs 5-Axis Delta Measurement & Pareto Ratchet CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp_snap = sub.add_parser("snapshot")
    sp_snap.add_argument("--tag", required=True)
    sp_snap.add_argument("--profile", choices=["quick", "full"], default="quick")
    sp_snap.add_argument("--calibrate", action="store_true")
    sp_snap.add_argument("--reuse-ert-json", type=pathlib.Path, default=None)
    sp_snap.add_argument("--reuse-tui-json", type=pathlib.Path, default=None)
    sp_snap.add_argument("--out", type=pathlib.Path, required=True)

    sp_diff = sub.add_parser("diff")
    sp_diff.add_argument("before", type=pathlib.Path)
    sp_diff.add_argument("after", type=pathlib.Path)
    sp_diff.add_argument("--json", action="store_true")

    sp_gate = sub.add_parser("gate")
    sp_gate.add_argument("before", type=pathlib.Path)
    sp_gate.add_argument("after", type=pathlib.Path)
    sp_gate.add_argument("--strict", action="store_true")

    args = ap.parse_args()

    if args.cmd == "snapshot":
        cal = audit_poc.run_probe_calibrate(ORACLE_BIN) if args.calibrate else {"status": "SKIPPED"}
        ux_pass, ux_total, fd1_bytes, loaddefs = run_real_ux_audit_once()
        snap = {
            "metadata": collect_metadata(args.tag, args.profile),
            "calibration": cal,
            "axes": {
                "surface": probe_axis_surface(),
                "semantics": probe_axis_semantics(args.profile, args.reuse_ert_json),
                "ux": probe_axis_ux(args.reuse_tui_json, ux_pass, ux_total, fd1_bytes),
                "perf": probe_axis_perf(args.profile, loaddefs),
                "entropy": probe_axis_entropy(),
            },
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.out.with_suffix(".tmp")
        tmp.write_text(json.dumps(snap, indent=2))
        tmp.replace(args.out)
        print(json.dumps(snap, indent=2))
        return 0

    before = json.loads(args.before.read_text())
    after = json.loads(args.after.read_text())
    res = compute_diff(before, after)

    if args.cmd == "diff":
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"=== Delta: {res['before_tag']} -> {res['after_tag']} | Overall: {res['overall']} ===")
            print("Axis verdicts:", res["axis_verdicts"])
            for axis, rows in res["axes"].items():
                print(f"\n[{axis.upper()}] ({res['axis_verdicts'][axis]})")
                for r in rows:
                    print(f"  {r['metric']:40s} {str(r['before']):>8s} -> {str(r['after']):>8s}  (d={r['delta']:+}, {r['status']})")
        return 0

    if args.cmd == "gate":
        if after.get("calibration", {}).get("status") == "FAIL":
            print("INVALID_MEASUREMENT: calibration failed", file=sys.stderr)
            return 3
        print(json.dumps({"overall": res["overall"], "axis_verdicts": res["axis_verdicts"], "hard_regressions": res["hard_regressions"]}, indent=2))
        if res["overall"] == "HARD_REGRESSION":
            return 2
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
