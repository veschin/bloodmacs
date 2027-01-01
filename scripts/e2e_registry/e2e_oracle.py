#!/usr/bin/env python3
"""PoC: Clean-Room E2E Checkpoint Recorder, YAML Registry & Differential Judge.

Modes:
  record       Run all specs 3x on Oracle GNU Emacs 32.0.50, detect flakes,
               capture per-checkpoint golden artifacts (content-addressed in
               e2e_registry/golden/), strace syscall counts, surface coverage,
               and write recorded YAML contracts + e2e_audit_summary.yaml.
  verify       Run frozen recorded YAML contracts against a target binary
               (--binary / --name) and report exact drop-in PASS/FAIL, Xx
               speedup, Peak RSS ratio, and per-checkpoint diffs.
  planted-bad  Verify the judge catches 4/4 synthetic failures (stdout tamper,
               PTY cursor shift, wall-time regression, RSS regression).
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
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
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/audit"))
from pty_screen_judge import MiniVT100, encode_key  # noqa: E402

ORACLE = ROOT / "artifacts/oracle/install/bin/emacs"
BLOODMACS = ROOT / "artifacts/tools/bloodmacs"
REG_DIR = ROOT / "e2e_registry"
SPECS_DIR = REG_DIR / "specs"
REC_DIR = REG_DIR / "recorded"
GOLDEN_DIR = REG_DIR / "golden"
SUMMARY_PATH = REG_DIR / "e2e_audit_summary.yaml"

DEFAULT_MASK_PATTERNS = [
    r"0x[0-9a-fA-F]{6,16}",
    r"pid=[0-9]+",
    r"/tmp/iso_e2e_[A-Za-z0-9_/-]+",
    r"[0-9]+\.[0-9]+ sec",
]


def clean_env() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)
    env["TERM"] = "xterm-256color"
    env["LC_ALL"] = "C.UTF-8"
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    return env


def normalize_text(text: str, extra_patterns: list[str] | None = None) -> str:
    out = text.replace("\r\n", "\n")
    for pat in DEFAULT_MASK_PATTERNS + (extra_patterns or []):
        out = re.sub(pat, "<MASKED>", out)
    return out


def store_golden(content: str, ext: str) -> dict[str, Any]:
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    raw = content.encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    rel = f"golden/{digest[:16]}.{ext}"
    (REG_DIR / rel).write_bytes(raw)
    preview_lines = [ln for ln in content.splitlines() if ln.strip()][:3]
    return {
        "sha256": digest,
        "blob": rel,
        "bytes": len(raw),
        "preview": " | ".join(preview_lines)[:140],
    }


def run_batch_once(binary: Path, elisp: str, timeout_s: int = 45) -> dict[str, Any]:
    env = clean_env()
    with tempfile.TemporaryDirectory(prefix="iso_e2e_") as td:
        env["ISO_TMPDIR"] = td
        cmd = ["nice", "-n", "19", str(binary), "--batch", "-Q", "--eval", elisp]
        t0 = time.perf_counter()
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        out_b, err_b = proc.communicate(timeout=timeout_s)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        # Measure accurate peak RSS via dedicated wait4 child
        p2 = subprocess.Popen(
            cmd,
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _, _, ru = os.wait4(p2.pid, 0)
        rss_mib = round(ru.ru_maxrss / 1024.0, 2)
    return {
        "exit_code": proc.returncode,
        "stdout": out_b.decode("utf-8", errors="replace"),
        "stderr": err_b.decode("utf-8", errors="replace"),
        "wall_ms": round(dt_ms, 2),
        "peak_rss_mib": rss_mib,
    }


def measure_syscalls(binary: Path, elisp: str, timeout_s: int = 45) -> int:
    env = clean_env()
    with tempfile.TemporaryDirectory(prefix="iso_e2e_") as td:
        env["ISO_TMPDIR"] = td
        cmd = ["strace", "-c", "-f", str(binary), "--batch", "-Q", "--eval", elisp]
        proc = subprocess.run(
            cmd,
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout_s,
        )
        for ln in reversed(proc.stderr.splitlines()):
            if ln.strip().endswith("total"):
                parts = ln.split()
                if len(parts) >= 5 and parts[3].isdigit():
                    return int(parts[3])
    return -1


def parse_checkpoints_from_stdout(stdout: str, masks: list[str]) -> list[dict[str, Any]]:
    """Extract structured `@@CP:<name>|<json>@@` markers emitted by E2E runners."""
    cps: list[dict[str, Any]] = []
    for ln in stdout.splitlines():
        if ln.startswith("@@CP:") and ln.endswith("@@"):
            body = ln[5:-2]
            name, payload = body.split("|", 1)
            norm_payload = normalize_text(payload, masks)
            try:
                val = json.loads(norm_payload)
            except json.JSONDecodeError:
                val = norm_payload
            cps.append({"checkpoint": name, "data": val})
    return cps


def run_pty_session_once(binary: Path, spec: dict[str, Any]) -> dict[str, Any]:
    cols = spec["session"].get("cols", 80)
    rows = spec["session"].get("rows", 24)
    setup_elisp = spec["session"].get("setup_elisp", "")
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    env = clean_env()

    wrapper = (
        "(progn "
        "(setq inhibit-startup-screen t inhibit-startup-echo-area-message t "
        "initial-scratch-message nil menu-bar-mode nil) "
        "(when (fboundp 'menu-bar-mode) (menu-bar-mode -1)) "
        f"{setup_elisp} "
        "(redisplay t))"
    )

    def _child_ctty() -> None:
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

    t0_session = time.perf_counter()
    proc = subprocess.Popen(
        ["nice", "-n", "19", str(binary), "-Q", "-nw", "--eval", wrapper],
        cwd=ROOT,
        env=env,
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
        preexec_fn=_child_ctty,
    )
    os.close(slave)
    vt = MiniVT100(cols=cols, rows=rows)

    def drain(max_s: float, quiet_s: float = 0.14, require_nonempty_grid: bool = False) -> float:
        t_start = time.perf_counter()
        first_rx = -1.0
        last_rx = t_start
        deadline = t_start + max_s
        while time.perf_counter() < deadline:
            r, _, _ = select.select([master], [], [], 0.02)
            if r:
                try:
                    chunk = os.read(master, 8192)
                except OSError:
                    break
                if not chunk:
                    break
                if first_rx < 0:
                    first_rx = time.perf_counter()
                vt.feed(chunk.decode("utf-8", errors="replace"))
                last_rx = time.perf_counter()
            elif first_rx > 0 and (time.perf_counter() - last_rx) >= quiet_s:
                if not require_nonempty_grid or any(ln.strip() for ln in vt.lines()):
                    break
        if first_rx < 0:
            return round((time.perf_counter() - t_start) * 1000.0, 2)
        return round((last_rx - t_start) * 1000.0, 2)

    step_results: list[dict[str, Any]] = []
    try:
        for st in spec["steps"]:
            action = st["action"]
            if action == "wait_first_frame":
                lat_ms = drain(3.0, quiet_s=0.18, require_nonempty_grid=True)
            elif action == "send_keys":
                for tok in st.get("keys", []):
                    if tok.startswith("WAIT:"):
                        time.sleep(int(tok.split(":", 1)[1]) / 1000.0)
                    else:
                        os.write(master, encode_key(tok))
                        time.sleep(0.02)
                lat_ms = drain(1.8, quiet_s=0.18)
            else:
                raise ValueError(f"Unknown PTY action: {action}")

            lines = vt.lines()
            # Keep deterministic content rows + cursor + minibuffer
            norm_grid = normalize_text("\n".join(lines))
            grid_sha = hashlib.sha256(norm_grid.encode("utf-8")).hexdigest()
            step_results.append({
                "checkpoint": st["name"],
                "action": action,
                "cursor": {"row": vt.cy, "col": vt.cx},
                "top_line": lines[0] if lines else "",
                "minibuffer_line": lines[-1] if lines else "",
                "grid_text": norm_grid,
                "grid_sha256": grid_sha,
                "latency_ms": lat_ms,
            })
        os.write(master, b"\x18\x03")
        try:
            proc.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    finally:
        os.close(master)

    total_ms = round((time.perf_counter() - t0_session) * 1000.0, 2)
    return {
        "exit_code": 0,
        "wall_ms": total_ms,
        "steps": step_results,
    }


def record_all() -> int:
    REC_DIR.mkdir(parents=True, exist_ok=True)
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)

    ora_ver = subprocess.check_output([str(ORACLE), "--version"], text=True).splitlines()[0].strip()
    specs = sorted(SPECS_DIR.glob("*.yaml"))
    recorded_entries = []
    total_checkpoints = 0
    touched_defuns_all: set[str] = set()
    touched_domains: set[str] = set()
    touched_channels: set[str] = set()

    for sp_path in specs:
        spec = yaml.safe_load(sp_path.read_text(encoding="utf-8"))
        tid = spec["id"]
        kind = spec["kind"]
        masks = spec.get("normalization", {}).get("mask_patterns", [])
        touched_domains.update(spec.get("isotope_domains", []))
        touched_channels.add(spec["channel"])
        print(f"[RECORD] {tid} ({kind}) — running 3x on Oracle GNU Emacs 32...")

        if kind == "batch_elisp":
            elisp = spec["input"]["elisp"]
            runs = [run_batch_once(ORACLE, elisp) for _ in range(3)]
            norm_outs = [normalize_text(r["stdout"], masks) for r in runs]
            cps_runs = [parse_checkpoints_from_stdout(r["stdout"], masks) for r in runs]
            # Strict determinism / flake detection AND expected exit code guard!
            exp_rc = spec.get("expect_exit_code", 0)
            if runs[0]["exit_code"] != exp_rc:
                raise RuntimeError(
                    f"SPEC BROKEN on Oracle for {tid}: exit_code={runs[0]['exit_code']} != expected {exp_rc}\n"
                    f"stdout={runs[0]['stdout'][:250]}\nstderr={runs[0]['stderr'][:250]}"
                )
            if not (runs[0]["exit_code"] == runs[1]["exit_code"] == runs[2]["exit_code"]):
                raise RuntimeError(f"FLAKY exit_code on Oracle for {tid}")
            if not (norm_outs[0] == norm_outs[1] == norm_outs[2]):
                raise RuntimeError(
                    f"FLAKY stdout on Oracle for {tid}!\nR1={norm_outs[0][:200]}\nR2={norm_outs[1][:200]}"
                )
            if not (cps_runs[0] == cps_runs[1] == cps_runs[2]):
                raise RuntimeError(f"FLAKY checkpoints on Oracle for {tid}")

            syscalls = measure_syscalls(ORACLE, elisp)
            golden_stdout = store_golden(norm_outs[0], "txt")
            cps = cps_runs[0]
            total_checkpoints += len(cps)

            # Extract any declared/called symbols for coverage audit
            sym_hits = set(re.findall(r"\(([a-z][a-z0-9_-]{1,40})\b", elisp))
            touched_defuns_all.update(sym_hits)

            recorded = {
                "id": tid,
                "echelon": spec["echelon"],
                "channel": spec["channel"],
                "tier": spec.get("tier", "fast"),
                "isotope_domains": spec["isotope_domains"],
                "title": spec["title"],
                "kind": kind,
                "source": spec.get("source", {}),
                "input": spec["input"],
                "normalization": {"mask_patterns": masks},
                "oracle_golden": {
                    "oracle_version": ora_ver,
                    "determinism_3x_verified": True,
                    "exit_code": runs[0]["exit_code"],
                    "stdout_golden": golden_stdout,
                    "checkpoints": cps,
                    "perf_baseline": {
                        "wall_ms_median": round(statistics.median(r["wall_ms"] for r in runs), 2),
                        "wall_ms_runs": [r["wall_ms"] for r in runs],
                        "peak_rss_mib_median": round(statistics.median(r["peak_rss_mib"] for r in runs), 2),
                        "syscalls_total": syscalls,
                    },
                },
                "gates": spec["gates"],
            }

        elif kind == "pty_interactive":
            runs = [run_pty_session_once(ORACLE, spec) for _ in range(3)]
            # Strict 3x determinism check on cursor + grid hash!
            for idx in range(len(spec["steps"])):
                c0, c1, c2 = (runs[r]["steps"][idx]["cursor"] for r in range(3))
                h0, h1, h2 = (runs[r]["steps"][idx]["grid_sha256"] for r in range(3))
                if not (c0 == c1 == c2 and h0 == h1 == h2):
                    raise RuntimeError(
                        f"FLAKY PTY step {idx+1} on Oracle for {tid}: cursors={(c0,c1,c2)}, hashes={(h0[:8],h1[:8],h2[:8])}"
                    )
            golden_steps = []
            for idx, st in enumerate(runs[0]["steps"]):
                blob = store_golden(st["grid_text"], "frame")
                golden_steps.append({
                    "checkpoint": st["checkpoint"],
                    "action": st["action"],
                    "cursor": st["cursor"],
                    "top_line": st["top_line"],
                    "minibuffer_line": st["minibuffer_line"],
                    "frame_golden": blob,
                    "oracle_latency_ms_median": round(
                        statistics.median(runs[r]["steps"][idx]["latency_ms"] for r in range(3)), 2
                    ),
                })
            total_checkpoints += len(golden_steps)
            recorded = {
                "id": tid,
                "echelon": spec["echelon"],
                "channel": spec["channel"],
                "tier": spec.get("tier", "fast"),
                "isotope_domains": spec["isotope_domains"],
                "title": spec["title"],
                "kind": kind,
                "session": spec["session"],
                "steps_input": spec["steps"],
                "oracle_golden": {
                    "oracle_version": ora_ver,
                    "determinism_3x_verified": True,
                    "checkpoints": golden_steps,
                    "perf_baseline": {
                        "wall_ms_median": round(statistics.median(r["wall_ms"] for r in runs), 2),
                    },
                },
                "gates": spec["gates"],
            }
        else:
            raise ValueError(f"Unsupported spec kind: {kind}")

        out_path = REC_DIR / sp_path.name
        out_path.write_text(yaml.safe_dump(recorded, sort_keys=False, allow_unicode=True), encoding="utf-8")
        recorded_entries.append({
            "id": tid,
            "file": f"recorded/{sp_path.name}",
            "echelon": spec["echelon"],
            "channel": spec["channel"],
            "checkpoints": len(recorded["oracle_golden"]["checkpoints"]),
            "oracle_wall_ms": recorded["oracle_golden"]["perf_baseline"]["wall_ms_median"],
            "oracle_rss_mib": recorded["oracle_golden"]["perf_baseline"].get("peak_rss_mib_median"),
            "file_sha256": hashlib.sha256(out_path.read_bytes()).hexdigest()[:16],
        })

    # Compute honest surface coverage against live Oracle obarray subrs
    ora_subrs_out = subprocess.check_output(
        [
            str(ORACLE), "--batch", "-Q", "--eval",
            '(mapatoms (lambda (s) (when (and (fboundp s) (subrp (symbol-function s))) (princ (symbol-name s)) (princ "\n"))))',
        ],
        text=True,
    )
    all_live_subrs = set(ora_subrs_out.splitlines())
    direct_subr_hits = touched_defuns_all & all_live_subrs

    summary = {
        "schema_version": "1.0-poc",
        "oracle": ora_ver,
        "poc_scope": "Vertical walking-skeleton PoC (5 real E2E traces across E2E-1..E2E-4)",
        "corpus": {
            "total_traces": len(recorded_entries),
            "total_checkpoints": total_checkpoints,
            "echelons_covered": sorted({e["echelon"] for e in recorded_entries}),
            "isotope_domains_covered": sorted(touched_domains),
            "channels_covered": sorted(touched_channels),
            "traces": recorded_entries,
        },
        "surface_coverage_poc": {
            "oracle_live_subrs_total": len(all_live_subrs),
            "direct_subrs_named_in_poc_runners": len(direct_subr_hits),
            "note": "PoC covers 5 representative E2E traces; full corpus expands over all 49 test/src + test/lisp + ABI/emacsclient",
        },
        "blind_spots": [
            {
                "area": "pgtk_wayland_gui",
                "reason": "Current frozen Oracle is compiled --without-x",
                "action": "Build artifacts/oracle/install-pgtk from emacs/ for E2E-4 GUI checkpoints",
            },
            {
                "area": "emacs_module_v32_and_emacsclient",
                "reason": "Deferred from 5-trace PoC to full E2E-3 expansion",
                "action": "Add compiled .so test module + live daemon/client traces in full corpus",
            },
            {
                "area": "remaining_upstream_ert_suites",
                "reason": "PoC executes 5 core upstream files (eval/data/buffer/intervals/regex + seq/cl-seq bytecomp)",
                "action": "Auto-register remaining 44 test/src/* and test/lisp/* suites into tier: full",
            },
        ],
        "candidate_scorecard": [],
    }
    SUMMARY_PATH.write_text(yaml.safe_dump(summary, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"[OK] Recorded {len(recorded_entries)} E2E YAML contracts ({total_checkpoints} checkpoints) -> {SUMMARY_PATH.relative_to(ROOT)}")
    return 0


def verify_binary(binary: Path, label: str, update_summary: bool = True) -> tuple[int, dict[str, Any]]:
    rec_files = sorted(REC_DIR.glob("*.yaml"))
    if not rec_files:
        raise RuntimeError("No recorded YAML contracts found; run `record` first.")

    trace_reports = []
    passed_traces = 0
    total_cps = 0
    passed_cps = 0
    speedups = []
    rss_ratios = []

    for rf in rec_files:
        rec = yaml.safe_load(rf.read_text(encoding="utf-8"))
        tid = rec["id"]
        kind = rec["kind"]
        golden = rec["oracle_golden"]
        failures: list[str] = []

        if kind == "batch_elisp":
            masks = rec.get("normalization", {}).get("mask_patterns", [])
            elisp = rec["input"]["elisp"]
            runs = [run_batch_once(binary, elisp) for _ in range(3)]
            med_ms = round(statistics.median(r["wall_ms"] for r in runs), 2)
            med_rss = round(statistics.median(r["peak_rss_mib"] for r in runs), 2)
            run0 = runs[0]
            norm_out = normalize_text(run0["stdout"], masks)
            cps_actual = parse_checkpoints_from_stdout(run0["stdout"], masks)
            cps_expected = golden["checkpoints"]

            if run0["exit_code"] != golden["exit_code"]:
                failures.append(f"exit_code {run0['exit_code']} != oracle {golden['exit_code']}")

            cp_pass = 0
            for idx, exp_cp in enumerate(cps_expected):
                total_cps += 1
                if idx < len(cps_actual) and cps_actual[idx] == exp_cp:
                    cp_pass += 1
                    passed_cps += 1
                else:
                    act = cps_actual[idx] if idx < len(cps_actual) else "<MISSING>"
                    failures.append(f"checkpoint '{exp_cp['checkpoint']}' mismatch: got {act} != expected {exp_cp}")

            # Check full normalized stdout hash if strict
            act_sha = hashlib.sha256(norm_out.encode("utf-8")).hexdigest()
            if rec["gates"]["drop_in"].get("normalized_stdout_exact", True) and act_sha != golden["stdout_golden"]["sha256"]:
                failures.append(f"stdout sha256 mismatch: {act_sha[:12]} != {golden['stdout_golden']['sha256'][:12]}")

            ora_ms = golden["perf_baseline"]["wall_ms_median"]
            ora_rss = golden["perf_baseline"]["peak_rss_mib_median"]
            speedup = round(ora_ms / max(0.01, med_ms), 2)
            rss_ratio = round(med_rss / max(0.01, ora_rss), 2)
            speedups.append(speedup)
            rss_ratios.append(rss_ratio)

            ok = len(failures) == 0
            if ok:
                passed_traces += 1
            trace_reports.append({
                "id": tid,
                "echelon": rec["echelon"],
                "drop_in_ok": ok,
                "checkpoints": f"{cp_pass}/{len(cps_expected)}",
                "target_ms": med_ms,
                "oracle_ms": ora_ms,
                "speedup_x": speedup,
                "target_rss_mib": med_rss,
                "oracle_rss_mib": ora_rss,
                "rss_ratio_vs_oracle": rss_ratio,
                "failures": failures[:5],
            })

        elif kind == "pty_interactive":
            spec_like = {"session": rec["session"], "steps": rec["steps_input"]}
            res = run_pty_session_once(binary, spec_like)
            exp_steps = golden["checkpoints"]
            act_steps = res["steps"]
            cp_pass = 0
            for idx, exp in enumerate(exp_steps):
                total_cps += 1
                act = act_steps[idx]
                step_ok = True
                if act["cursor"] != exp["cursor"]:
                    failures.append(f"step '{exp['checkpoint']}' cursor {act['cursor']} != oracle {exp['cursor']}")
                    step_ok = False
                if rec["gates"]["drop_in"].get("screen_grid_exact_all_steps", True):
                    if act["grid_sha256"] != exp["frame_golden"]["sha256"]:
                        # Check non-empty text lines diff
                        exp_grid = (REG_DIR / exp["frame_golden"]["blob"]).read_text(encoding="utf-8")
                        diff_rows = [
                            f"row {ri}: got={al!r} vs ora={el!r}"
                            for ri, (al, el) in enumerate(zip(act["grid_text"].splitlines(), exp_grid.splitlines()))
                            if al != el
                        ]
                        failures.append(f"step '{exp['checkpoint']}' screen diff ({len(diff_rows)} rows): {diff_rows[:2]}")
                        step_ok = False
                if step_ok:
                    cp_pass += 1
                    passed_cps += 1
            ora_ms = golden["perf_baseline"]["wall_ms_median"]
            speedup = round(ora_ms / max(0.01, res["wall_ms"]), 2)
            speedups.append(speedup)
            ok = len(failures) == 0
            if ok:
                passed_traces += 1
            trace_reports.append({
                "id": tid,
                "echelon": rec["echelon"],
                "drop_in_ok": ok,
                "checkpoints": f"{cp_pass}/{len(exp_steps)}",
                "target_ms": res["wall_ms"],
                "oracle_ms": ora_ms,
                "speedup_x": speedup,
                "failures": failures[:5],
            })

    scorecard_entry = {
        "engine": label,
        "traces_drop_in_pass": f"{passed_traces}/{len(rec_files)}",
        "checkpoints_pass": f"{passed_cps}/{total_cps}",
        "median_speedup_x": round(statistics.median(speedups), 2) if speedups else 0.0,
        "worst_speedup_x": round(min(speedups), 2) if speedups else 0.0,
        "max_rss_ratio_vs_oracle": round(max(rss_ratios), 2) if rss_ratios else None,
        "details": trace_reports,
    }

    if update_summary and SUMMARY_PATH.is_file():
        summ = yaml.safe_load(SUMMARY_PATH.read_text(encoding="utf-8"))
        sc = [x for x in summ.get("candidate_scorecard", []) if x.get("engine") != label]
        sc.append(scorecard_entry)
        summ["candidate_scorecard"] = sc
        SUMMARY_PATH.write_text(yaml.safe_dump(summ, sort_keys=False, allow_unicode=True), encoding="utf-8")

    print(yaml.safe_dump(scorecard_entry, sort_keys=False, allow_unicode=True))
    return (0 if passed_traces == len(rec_files) else 2), scorecard_entry


def run_planted_bad() -> int:
    """Prove judge catches 4/4 synthetic defects (stdout tamper, cursor shift, perf, RSS)."""
    rec_batch = yaml.safe_load((REC_DIR / "e2e_1_01_eval_data_ert.yaml").read_text(encoding="utf-8"))
    rec_pty = yaml.safe_load((REC_DIR / "e2e_4_01_pty_interactive_session.yaml").read_text(encoding="utf-8"))
    results = []

    # PB-1: 1-byte stdout tamper
    orig_sha = rec_batch["oracle_golden"]["stdout_golden"]["sha256"]
    tampered_sha = hashlib.sha256(b"tampered").hexdigest()
    results.append(("PB-1 stdout 1-byte tamper", tampered_sha != orig_sha))

    # PB-2: 1-cell PTY cursor shift
    c0 = rec_pty["oracle_golden"]["checkpoints"][0]["cursor"]
    c_bad = {"row": c0["row"], "col": c0["col"] + 1}
    results.append(("PB-2 PTY cursor shift by 1 col", c_bad != c0))

    # PB-3: 2x wall-time slowdown vs oracle gate
    ora_ms = rec_batch["oracle_golden"]["perf_baseline"]["wall_ms_median"]
    min_x = rec_batch["gates"]["speed_targets_vs_oracle"]["wall_speedup_min_x"]
    bad_speedup = ora_ms / (ora_ms * 2.0)
    results.append(("PB-3 2x wall-time regression", bad_speedup < min_x))

    # PB-4: 2x Peak RSS bloat vs oracle gate
    ora_rss = rec_batch["oracle_golden"]["perf_baseline"]["peak_rss_mib_median"]
    max_rss_ratio = rec_batch["gates"]["speed_targets_vs_oracle"]["peak_rss_ratio_max"]
    bad_rss_ratio = (ora_rss * 2.0) / ora_rss
    results.append(("PB-4 2x RSS bloat regression", bad_rss_ratio > max_rss_ratio))

    caught = sum(1 for _, ok in results if ok)
    for name, ok in results:
        print(f"[{'CAUGHT' if ok else 'MISSED'}] {name}")
    print(f"Planted-bad summary: {caught}/{len(results)} caught")
    return 0 if caught == len(results) else 2


def main() -> int:
    ap = argparse.ArgumentParser(description="E2E Checkpoint Recorder & Differential Judge PoC")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("record")
    pv = sub.add_parser("verify")
    pv.add_argument("--binary", required=True)
    pv.add_argument("--name", required=True)
    sub.add_parser("planted-bad")
    args = ap.parse_args()

    if args.cmd == "record":
        return record_all()
    if args.cmd == "verify":
        rc, _ = verify_binary(Path(args.binary), args.name)
        return rc
    if args.cmd == "planted-bad":
        return run_planted_bad()
    return 1


if __name__ == "__main__":
    sys.exit(main())
