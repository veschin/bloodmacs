#!/usr/bin/env python3
"""Sequential Blood 0.0.22 Bake-Off Judge with Hard Drop-In Disqualification.

Enforces Zero Fantasy Points for Isotope V5 bake-offs:
  - Strictly sequential, lowest-priority Blood 0.0.22 builds:
      ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build ...
  - Isolated per-candidate temp staging dir (copies shared rnd/isotope_bakeoff/common/harness.blood
    when absent; zero repo .blood/ pollution; zero cross-candidate workspace contamination).
  - Multi-run measurements (default 3x clean runs): median wall_ms, peak ru_maxrss (KiB),
    optional strace -c syscall count, and tracer OFF vs ON overhead verification.
  - Hard Drop-In Disqualification Law: any build failure, crash/non-zero exit, timeout,
    missing/invalid @@BAKEOFF@@ JSON contract, Open parity mismatch, Holdout parity mismatch,
    or tracer overhead violation (OFF > 1% when uninstrumented baseline exists, ON > 15%)
    immediately marks qualified=false (FAIL) with explicit machine-readable reasons.

CLI modes:
  1. Calibration:
       python3 scripts/bakeoff/judge.py --planted-bad
  2. Reusable W1/W2/W3 domain bake-off:
       python3 scripts/bakeoff/judge.py --domain <module_id> --candidates <d1> <d2> ... --out-yaml <verdict.yaml>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

REPO_ROOT = Path(__file__).resolve().parents[2]
COMMON_DIR = REPO_ROOT / "rnd" / "isotope_bakeoff" / "common"
HARNESS_FILE = COMMON_DIR / "harness.blood"
CALIB_DIR = COMMON_DIR / "calibration"
CONTRACT_PREFIX = "@@BAKEOFF@@"

MASK_64 = (1 << 64) - 1
FNV_OFFSET_64 = 14695981039346656037
FNV_PRIME_64 = 1099511628211
LCG_A_64 = 6364136223846793005
LCG_C_64 = 1442695040888963407

DEFAULT_BUILD_TIMEOUT_S = 180.0
DEFAULT_RUN_TIMEOUT_S = 60.0
DEFAULT_RUNS = 3
DEFAULT_TRACE_OFF_BUDGET_PCT = 1.0
DEFAULT_TRACE_ON_BUDGET_PCT = 15.0


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fnv1a_64(data: bytes) -> int:
    h = FNV_OFFSET_64
    for b in data:
        h = ((h ^ b) * FNV_PRIME_64) & MASK_64
    return h


def lcg_jump_ahead_64(state: int, n: int) -> int:
    """Brown (1994) O(log n) jump-ahead for s = s * A + C (mod 2^64)."""
    acc_mult = 1
    acc_plus = 0
    cur_mult = LCG_A_64
    cur_plus = LCG_C_64
    delta = n
    while delta > 0:
        if delta & 1:
            acc_mult = (acc_mult * cur_mult) & MASK_64
            acc_plus = (acc_plus * cur_mult + cur_plus) & MASK_64
        cur_plus = ((cur_mult + 1) * cur_plus) & MASK_64
        cur_mult = (cur_mult * cur_mult) & MASK_64
        delta >>= 1
    return (acc_mult * (state & MASK_64) + acc_plus) & MASK_64


def expected_calib_digest(seed: int, rounds: int, payload: str) -> str:
    init = fnv1a_64(payload.encode("utf-8")) ^ (seed & MASK_64)
    return f"{lcg_jump_ahead_64(init, rounds):016x}"


def _parse_entry_from_manifest(manifest_text: str) -> str:
    m = re.search(r'\bentry\s*:\s*"([^"]+)"', manifest_text)
    if m:
        return m.group(1)
    m_name = re.search(r'\bname\s*:\s*"([^"]+)"', manifest_text)
    if m_name:
        return f"{m_name.group(1)}.main"
    return "bakeoff.main"


def _rewrite_relative_path_deps(manifest_text: str, orig_dir: Path) -> str:
    def repl(match: re.Match[str]) -> str:
        raw = match.group(1)
        p = Path(raw)
        if p.is_absolute():
            return match.group(0)
        resolved = (orig_dir / p).resolve()
        return f'path: "{resolved}"'

    return re.sub(r'path\s*:\s*"([^"]+)"', repl, manifest_text)


def stage_candidate(cand_dir: Path, stage_dir: Path) -> str:
    """Copy candidate sources and shared harness.blood into an isolated temp dir."""
    if not cand_dir.is_dir():
        raise FileNotFoundError(f"candidate directory not found: {cand_dir}")

    for src in cand_dir.rglob("*"):
        rel = src.relative_to(cand_dir)
        if ".blood" in rel.parts or "__pycache__" in rel.parts:
            continue
        dst = stage_dir / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    if HARNESS_FILE.is_file() and not (stage_dir / "harness.blood").exists():
        shutil.copy2(HARNESS_FILE, stage_dir / "harness.blood")

    manifest_path = stage_dir / "package.blood"
    if manifest_path.is_file():
        text = manifest_path.read_text(encoding="utf-8")
        rewritten = _rewrite_relative_path_deps(text, cand_dir)
        if rewritten != text:
            manifest_path.write_text(rewritten, encoding="utf-8")
        entry = _parse_entry_from_manifest(rewritten)
    else:
        default_manifest = (
            'Package {\n'
            '    name: "bakeoff"\n'
            '    version: "0.1.0"\n'
            '    entry: "bakeoff.main"\n'
            '    src: "."\n'
            '    caps: [.Fs, .Env, .Stdio, .Clock]\n'
            '}\n'
        )
        manifest_path.write_text(default_manifest, encoding="utf-8")
        entry = "bakeoff.main"
    return entry


def build_candidate_blood(
    cand_dir: Path,
    stage_dir: Path,
    out_bin: Path,
    build_timeout_s: float = DEFAULT_BUILD_TIMEOUT_S,
) -> dict[str, Any]:
    """Build a Blood 0.0.22 candidate strictly sequentially at lowest priority."""
    entry = stage_candidate(cand_dir, stage_dir)
    env = os.environ.copy()
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    env["BLOOD_CPU"] = "native"

    cmd = [
        "bash",
        "-c",
        'ulimit -s 8192 && exec nice -n 19 blood build "$1" --opt 3 -o "$2"',
        "--",
        entry,
        str(out_bin),
    ]
    t0 = time.perf_counter_ns()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(stage_dir),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=build_timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        wall_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "ok": False,
            "entry": entry,
            "exit_code": None,
            "timed_out": True,
            "build_ms": round(wall_ms, 3),
            "stdout_tail": (exc.stdout or "")[-1000:] if isinstance(exc.stdout, str) else "",
            "stderr_tail": (exc.stderr or "")[-1000:] if isinstance(exc.stderr, str) else "",
        }
    wall_ms = (time.perf_counter_ns() - t0) / 1e6
    ok = proc.returncode == 0 and out_bin.is_file()
    return {
        "ok": ok,
        "entry": entry,
        "exit_code": proc.returncode,
        "timed_out": False,
        "build_ms": round(wall_ms, 3),
        "stdout_tail": proc.stdout[-1500:],
        "stderr_tail": proc.stderr[-1500:],
    }


def _wait4_with_timeout(proc: subprocess.Popen[bytes], timeout_s: float) -> tuple[int | None, int, bool]:
    """Wait on child via os.wait4 to capture exact per-process peak RSS (KiB)."""
    deadline = time.monotonic() + timeout_s
    while True:
        pid, status, rusage = os.wait4(proc.pid, os.WNOHANG)
        if pid == proc.pid:
            exit_code = os.waitstatus_to_exitcode(status)
            proc.returncode = exit_code
            return exit_code, int(rusage.ru_maxrss), False
        if time.monotonic() >= deadline:
            try:
                os.kill(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            _, status, rusage = os.wait4(proc.pid, 0)
            exit_code = os.waitstatus_to_exitcode(status)
            proc.returncode = exit_code
            return exit_code, int(rusage.ru_maxrss), True
        time.sleep(0.001)


RUSAGE_EXEC_SRC = REPO_ROOT / "scripts" / "bakeoff" / "rusage_exec.c"
RUSAGE_EXEC_BIN = REPO_ROOT / "artifacts" / "benchmarks" / "rusage_exec"


def ensure_rusage_exec() -> Path | None:
    """Compile tiny ~2 MiB POSIX wait4/CLOCK_MONOTONIC wrapper so child ru_maxrss avoids Python's ~28 MiB fork floor."""
    if not RUSAGE_EXEC_SRC.is_file():
        return None
    RUSAGE_EXEC_BIN.parent.mkdir(parents=True, exist_ok=True)
    need_build = (not RUSAGE_EXEC_BIN.is_file()) or (
        RUSAGE_EXEC_SRC.stat().st_mtime > RUSAGE_EXEC_BIN.stat().st_mtime
    )
    if need_build:
        cc = shutil.which("clang") or shutil.which("gcc") or "cc"
        subprocess.run(
            [cc, "-O2", str(RUSAGE_EXEC_SRC), "-o", str(RUSAGE_EXEC_BIN)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
    return RUSAGE_EXEC_BIN


def run_once(
    cmd: list[str],
    cwd: Path,
    timeout_s: float = DEFAULT_RUN_TIMEOUT_S,
) -> dict[str, Any]:
    """Execute one subprocess cleanly with closed stdin, wall timer, and true per-process child RSS."""
    wrapper = ensure_rusage_exec()
    with tempfile.TemporaryFile() as out_f, tempfile.TemporaryFile() as err_f:
        metrics_path: Path | None = None
        actual_cmd = cmd
        if wrapper is not None:
            fd, mpath_s = tempfile.mkstemp(prefix="bm_rusage_", suffix=".txt")
            os.close(fd)
            metrics_path = Path(mpath_s)
            actual_cmd = [str(wrapper), str(metrics_path), *cmd]
        try:
            t0 = time.perf_counter_ns()
            proc = subprocess.Popen(
                actual_cmd,
                cwd=str(cwd),
                stdin=subprocess.DEVNULL,
                stdout=out_f,
                stderr=err_f,
                close_fds=True,
            )
            exit_code, peak_rss_kib, timed_out = _wait4_with_timeout(proc, timeout_s)
            wall_ms = (time.perf_counter_ns() - t0) / 1e6
            if metrics_path is not None and (not timed_out) and metrics_path.is_file():
                raw_m = metrics_path.read_text(encoding="utf-8").strip().split()
                if len(raw_m) >= 2:
                    peak_rss_kib = int(raw_m[0])
                    wall_ms = float(raw_m[1])
        finally:
            if metrics_path is not None and metrics_path.exists():
                metrics_path.unlink()
        out_f.seek(0)
        err_f.seek(0)
        stdout = out_f.read().decode("utf-8", errors="replace")
        stderr = err_f.read().decode("utf-8", errors="replace")
    return {
        "exit_code": exit_code,
        "timed_out": timed_out,
        "wall_ms": round(wall_ms, 4),
        "peak_rss_kib": peak_rss_kib,
        "stdout": stdout,
        "stderr": stderr,
    }


def parse_contract(stdout: str) -> tuple[dict[str, Any] | None, str | None]:
    """Extract and validate the single-line @@BAKEOFF@@{...} JSON marker."""
    marker_line: str | None = None
    for line in stdout.splitlines():
        if line.startswith(CONTRACT_PREFIX):
            marker_line = line[len(CONTRACT_PREFIX):].strip()
    if marker_line is None:
        return None, "missing_contract_marker"
    try:
        obj = json.loads(marker_line)
    except json.JSONDecodeError as exc:
        return None, f"invalid_contract_json:{exc.msg}"
    if not isinstance(obj, dict):
        return None, "contract_not_object"
    if obj.get("status") != "ok":
        return None, f"contract_status_not_ok:{obj.get('status')}"
    if not isinstance(obj.get("digest"), str) or not obj["digest"]:
        return None, "contract_missing_digest"
    return obj, None


def count_syscalls_strace(binary: Path, fixture_path: Path, cwd: Path, timeout_s: float) -> int | None:
    strace = shutil.which("strace")
    if not strace:
        return None
    proc = subprocess.run(
        [strace, "-c", str(binary), "--fixture", str(fixture_path)],
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    total = 0
    found = False
    for line in proc.stderr.splitlines():
        parts = line.split()
        if parts and parts[-1] == "total" and len(parts) >= 5 and parts[3].isdigit():
            # strace -c total line: "%time seconds usecs/call calls [errors] total"
            total = int(parts[3])
            found = True
    return total if found else None


def check_contract_parity(contract: dict[str, Any], fixture: dict[str, Any]) -> tuple[bool, str | None]:
    exp_digest = fixture.get("expected_digest")
    if exp_digest is not None and contract.get("digest") != str(exp_digest):
        return False, f"digest_mismatch:got={contract.get('digest')},expected={exp_digest}"
    exp_ops = fixture.get("expected_ops")
    if exp_ops is not None and contract.get("ops") != exp_ops:
        return False, f"ops_mismatch:got={contract.get('ops')},expected={exp_ops}"
    return True, None


def evaluate_fixture_set(
    binary: Path,
    fixtures: list[dict[str, Any]],
    split_name: str,
    runs: int,
    run_timeout_s: float,
    trace_on: bool,
    with_strace: bool,
) -> dict[str, Any]:
    """Run candidate across all fixtures in a split (open or holdout) strictly sequentially."""
    results: list[dict[str, Any]] = []
    reasons: list[str] = []
    parity_ok = True
    all_medians: list[float] = []
    max_rss_kib = 0

    for fx in fixtures:
        fx_path = Path(fx["path"])
        cmd = ["nice", "-n", "19", str(binary), "--fixture", str(fx_path)]
        if trace_on:
            cmd.append("--trace-on")

        run_samples: list[dict[str, Any]] = []
        last_contract: dict[str, Any] | None = None
        fx_reasons: list[str] = []
        fx_parity_ok = True

        for r_idx in range(runs):
            res = run_once(cmd, cwd=fx_path.parent, timeout_s=run_timeout_s)
            run_samples.append({
                "run": r_idx + 1,
                "exit_code": res["exit_code"],
                "timed_out": res["timed_out"],
                "wall_ms": res["wall_ms"],
                "peak_rss_kib": res["peak_rss_kib"],
            })
            max_rss_kib = max(max_rss_kib, res["peak_rss_kib"])

            if res["timed_out"]:
                fx_reasons.append("runtime_timeout")
                fx_parity_ok = False
                break
            if res["exit_code"] != 0:
                fx_reasons.append("runtime_crash_or_nonzero")
                fx_parity_ok = False
                break

            contract, c_err = parse_contract(res["stdout"])
            if contract is None:
                fx_reasons.append("missing_or_invalid_contract")
                fx_parity_ok = False
                break

            last_contract = contract
            ok, p_err = check_contract_parity(contract, fx)
            if not ok:
                fx_reasons.append(f"parity_{split_name}_mismatch")
                fx_parity_ok = False
                # Keep the detail for diagnostics; stop repeating on failed parity.
                run_samples[-1]["parity_error"] = p_err
                break

        walls = [s["wall_ms"] for s in run_samples if not s["timed_out"]]
        med_ms = round(float(statistics.median(walls)), 4) if walls else 0.0
        if fx_parity_ok:
            all_medians.append(med_ms)
        else:
            parity_ok = False
            for r in fx_reasons:
                if r not in reasons:
                    reasons.append(r)

        syscalls = None
        if with_strace and fx_parity_ok and not trace_on:
            syscalls = count_syscalls_strace(binary, fx_path, cwd=fx_path.parent, timeout_s=run_timeout_s)

        results.append({
            "id": fx["id"],
            "sha256": fx["sha256"],
            "trace_on": trace_on,
            "parity_ok": fx_parity_ok,
            "median_wall_ms": med_ms,
            "peak_rss_kib": max((s["peak_rss_kib"] for s in run_samples), default=0),
            "syscalls": syscalls,
            "contract": last_contract,
            "reasons": fx_reasons,
            "runs": run_samples,
        })

    return {
        "split": split_name,
        "trace_on": trace_on,
        "ok": parity_ok,
        "reasons": reasons,
        "median_total_wall_ms": round(sum(all_medians), 4) if parity_ok else None,
        "peak_rss_kib": max_rss_kib,
        "fixtures": results,
    }


def evaluate_candidate(
    cand_id: str,
    cand_dir: Path,
    open_fixtures: list[dict[str, Any]],
    holdout_fixtures: list[dict[str, Any]],
    runs: int = DEFAULT_RUNS,
    build_timeout_s: float = DEFAULT_BUILD_TIMEOUT_S,
    run_timeout_s: float = DEFAULT_RUN_TIMEOUT_S,
    trace_off_budget_pct: float = DEFAULT_TRACE_OFF_BUDGET_PCT,
    trace_on_budget_pct: float = DEFAULT_TRACE_ON_BUDGET_PCT,
    off_baseline_ms: float | None = None,
    with_strace: bool = False,
) -> dict[str, Any]:
    """Build, execute, verify parity on Open+Holdout, check tracer overhead, and emit verdict."""
    disqualified: list[str] = []

    def add_reason(reason: str) -> None:
        if reason not in disqualified:
            disqualified.append(reason)

    with tempfile.TemporaryDirectory(prefix=f"bloodmacs_bakeoff_{cand_id}_") as tmp:
        stage_dir = Path(tmp) / "src"
        stage_dir.mkdir(parents=True, exist_ok=True)
        out_bin = Path(tmp) / f"{cand_id}.bin"

        build_res = build_candidate_blood(cand_dir, stage_dir, out_bin, build_timeout_s=build_timeout_s)
        if not build_res["ok"]:
            add_reason("build_failed")
            return {
                "id": cand_id,
                "dir": str(cand_dir),
                "qualified": False,
                "verdict": "FAIL",
                "disqualified_reasons": disqualified,
                "disqualified_tags": [f"DISQUALIFIED:{r}" for r in disqualified],
                "build": build_res,
                "open_off": None,
                "holdout_off": None,
                "open_on": None,
                "median_total_wall_ms": None,
                "peak_rss_kib": 0,
                "trace_off_overhead_pct": None,
                "trace_on_overhead_pct": None,
            }

        open_off = evaluate_fixture_set(
            out_bin, open_fixtures, "open", runs=runs, run_timeout_s=run_timeout_s,
            trace_on=False, with_strace=with_strace,
        )
        for r in open_off["reasons"]:
            add_reason(r)

        # Always run Holdout too (unless Open crashed/timed out with zero contract?) —
        # running Holdout even after Open parity mismatch preserves full diagnostic clarity.
        holdout_off = evaluate_fixture_set(
            out_bin, holdout_fixtures, "holdout", runs=runs, run_timeout_s=run_timeout_s,
            trace_on=False, with_strace=False,
        )
        for r in holdout_off["reasons"]:
            add_reason(r)

        open_on: dict[str, Any] | None = None
        trace_off_overhead_pct: float | None = None
        trace_off_mode = "single_binary_self_baseline"
        trace_on_overhead_pct: float | None = None

        if open_off["ok"]:
            off_ms = float(open_off["median_total_wall_ms"] or 0.0)
            if off_baseline_ms is not None and off_baseline_ms > 0.0:
                trace_off_mode = "external_uninstrumented_baseline"
                trace_off_overhead_pct = round(((off_ms - off_baseline_ms) / off_baseline_ms) * 100.0, 3)
                if trace_off_overhead_pct > trace_off_budget_pct:
                    add_reason("tracer_overhead_exceeded")

            open_on = evaluate_fixture_set(
                out_bin, open_fixtures, "open", runs=runs, run_timeout_s=run_timeout_s,
                trace_on=True, with_strace=False,
            )
            for r in open_on["reasons"]:
                add_reason(r)

            if open_on["ok"] and off_ms > 0.0:
                on_ms = float(open_on["median_total_wall_ms"] or 0.0)
                trace_on_overhead_pct = round(((on_ms - off_ms) / off_ms) * 100.0, 3)
                if trace_on_overhead_pct > trace_on_budget_pct:
                    add_reason("tracer_overhead_exceeded")

        qualified = len(disqualified) == 0
        total_ms = None
        if open_off["median_total_wall_ms"] is not None and holdout_off["median_total_wall_ms"] is not None:
            total_ms = round(float(open_off["median_total_wall_ms"]) + float(holdout_off["median_total_wall_ms"]), 4)
        peak_rss = max(
            int(open_off["peak_rss_kib"]),
            int(holdout_off["peak_rss_kib"]),
            int(open_on["peak_rss_kib"]) if open_on else 0,
        )

        return {
            "id": cand_id,
            "dir": str(cand_dir),
            "qualified": qualified,
            "verdict": "PASS" if qualified else "FAIL",
            "disqualified_reasons": disqualified,
            "disqualified_tags": [f"DISQUALIFIED:{r}" for r in disqualified],
            "build": build_res,
            "open_off": open_off,
            "holdout_off": holdout_off,
            "open_on": open_on,
            "median_total_wall_ms": total_ms,
            "peak_rss_kib": peak_rss,
            "trace_off_mode": trace_off_mode,
            "trace_off_overhead_pct": trace_off_overhead_pct,
            "trace_on_overhead_pct": trace_on_overhead_pct,
        }


def assert_disjoint_fixtures(open_fixtures: list[dict[str, Any]], holdout_fixtures: list[dict[str, Any]]) -> None:
    open_names = {Path(fx["path"]).name for fx in open_fixtures}
    holdout_names = {Path(fx["path"]).name for fx in holdout_fixtures}
    name_overlap = open_names & holdout_names
    if name_overlap:
        raise ValueError(f"Open/Holdout filename overlap detected: {sorted(name_overlap)}")

    open_hashes = {fx["sha256"] for fx in open_fixtures}
    holdout_hashes = {fx["sha256"] for fx in holdout_fixtures}
    hash_overlap = open_hashes & holdout_hashes
    if hash_overlap:
        raise ValueError(f"Open/Holdout SHA-256 overlap detected: {sorted(hash_overlap)}")


def _make_calibration_fixtures(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    open_dir = root / "open"
    holdout_dir = root / "holdout"
    open_dir.mkdir(parents=True, exist_ok=True)
    holdout_dir.mkdir(parents=True, exist_ok=True)

    open_spec = {
        "id": "calib_open_01",
        "seed": 104729,
        "rounds": 250_000_000,
        "payload": "isotope-bakeoff-open-calibration-v1",
    }
    holdout_spec = {
        "id": "calib_holdout_01",
        "seed": 224737,
        "rounds": 260_000_000,
        "payload": "isotope-bakeoff-holdout-calibration-v1",
    }

    open_path = open_dir / "calib_open_01.json"
    holdout_path = holdout_dir / "calib_holdout_01.json"
    open_path.write_text(json.dumps(open_spec, indent=2) + "\n", encoding="utf-8")
    holdout_path.write_text(json.dumps(holdout_spec, indent=2) + "\n", encoding="utf-8")

    open_fx = [{
        "id": open_spec["id"],
        "path": str(open_path),
        "sha256": sha256_file(open_path),
        "expected_digest": expected_calib_digest(open_spec["seed"], open_spec["rounds"], open_spec["payload"]),
        "expected_ops": open_spec["rounds"],
    }]
    holdout_fx = [{
        "id": holdout_spec["id"],
        "path": str(holdout_path),
        "sha256": sha256_file(holdout_path),
        "expected_digest": expected_calib_digest(holdout_spec["seed"], holdout_spec["rounds"], holdout_spec["payload"]),
        "expected_ops": holdout_spec["rounds"],
    }]
    assert_disjoint_fixtures(open_fx, holdout_fx)
    return open_fx, holdout_fx


def run_planted_bad_calibration(
    runs: int,
    build_timeout_s: float,
    run_timeout_s: float,
    out_json: Path,
    with_strace: bool,
) -> int:
    expectations = [
        ("ref_good", True, None, None, None),
        ("bad_01_wrong_output", False, "parity_open_mismatch", False, None),
        ("bad_02_holdout_overfit", False, "parity_holdout_mismatch", True, False),
        ("bad_03_build_fail", False, "build_failed", None, None),
        ("bad_04_nonzero_crash", False, "runtime_crash_or_nonzero", False, None),
        ("bad_05_tracer_overhead", False, "tracer_overhead_exceeded", True, True),
    ]

    with tempfile.TemporaryDirectory(prefix="bloodmacs_judge_calib_") as tmp:
        open_fx, holdout_fx = _make_calibration_fixtures(Path(tmp))
        records: list[dict[str, Any]] = []
        failures: list[str] = []
        bad_caught = 0
        bad_total = 0

        for name, exp_qualified, exp_reason, exp_open_ok, exp_holdout_ok in expectations:
            cand_dir = CALIB_DIR / name
            res = evaluate_candidate(
                cand_id=name,
                cand_dir=cand_dir,
                open_fixtures=open_fx,
                holdout_fixtures=holdout_fx,
                runs=runs,
                build_timeout_s=build_timeout_s,
                run_timeout_s=run_timeout_s,
                with_strace=with_strace,
            )
            res["expected_qualified"] = exp_qualified
            res["expected_reason"] = exp_reason
            records.append(res)

            open_ok = res["open_off"]["ok"] if res["open_off"] is not None else None
            holdout_ok = res["holdout_off"]["ok"] if res["holdout_off"] is not None else None

            if exp_qualified:
                if not res["qualified"]:
                    failures.append(f"{name}: expected PASS, got {res['disqualified_tags']}")
            else:
                bad_total += 1
                reason_ok = exp_reason in res["disqualified_reasons"]
                open_check = exp_open_ok is None or open_ok == exp_open_ok
                holdout_check = exp_holdout_ok is None or holdout_ok == exp_holdout_ok
                if (not res["qualified"]) and reason_ok and open_check and holdout_check:
                    bad_caught += 1
                else:
                    failures.append(
                        f"{name}: expected FAIL with {exp_reason} (open_ok={exp_open_ok}, holdout_ok={exp_holdout_ok}), "
                        f"got qualified={res['qualified']} reasons={res['disqualified_reasons']} "
                        f"(open_ok={open_ok}, holdout_ok={holdout_ok})"
                    )

        report = {
            "schema": "bloodmacs.bakeoff.judge_calibration.v1",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "blood_compiler": "0.0.22",
            "runs_per_fixture": runs,
            "trace_off_budget_pct": DEFAULT_TRACE_OFF_BUDGET_PCT,
            "trace_on_budget_pct": DEFAULT_TRACE_ON_BUDGET_PCT,
            "fixtures": {
                "open": open_fx,
                "holdout": holdout_fx,
            },
            "planted_bad_caught": bad_caught,
            "planted_bad_total": bad_total,
            "ref_good_passed": bool(records[0]["qualified"]) if records else False,
            "ok": len(failures) == 0 and bad_caught == bad_total,
            "failures": failures,
            "candidates": records,
        }

        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        for rec in records:
            tag = "PASS" if rec["qualified"] else ",".join(rec["disqualified_tags"])
            on_ov = rec["trace_on_overhead_pct"]
            on_str = f"{on_ov:+.2f}%" if on_ov is not None else "n/a"
            print(
                f"  [{rec['id']}] {tag} "
                f"wall_ms={rec['median_total_wall_ms']} rss_kib={rec['peak_rss_kib']} trace_on_overhead={on_str}"
            )

        if report["ok"]:
            print(f"JUDGE_PLANTED_BAD_OK {bad_caught}/{bad_total}")
            return 0

        for msg in failures:
            print(f"JUDGE_CALIBRATION_FAIL: {msg}", file=sys.stderr)
        return 1


def _load_fixture_record(path: Path, entry: dict[str, Any] | None = None) -> dict[str, Any]:
    actual_sha = sha256_file(path)
    meta: dict[str, Any] = {}
    if path.suffix == ".json":
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta = loaded
        except json.JSONDecodeError:
            pass

    rec: dict[str, Any] = {
        "id": (entry or {}).get("id") or meta.get("id") or path.stem,
        "path": str(path.resolve()),
        "sha256": actual_sha,
        "expected_digest": None,
        "expected_ops": None,
    }
    if entry:
        exp_sha = entry.get("sha256")
        if exp_sha and exp_sha != actual_sha:
            raise ValueError(f"SHA-256 mismatch for fixture {path}: expected {exp_sha}, got {actual_sha}")
        if "expected_digest" in entry:
            rec["expected_digest"] = entry["expected_digest"]
        elif isinstance(entry.get("contract"), dict) and "digest" in entry["contract"]:
            rec["expected_digest"] = entry["contract"]["digest"]
        if "expected_ops" in entry:
            rec["expected_ops"] = entry["expected_ops"]
        elif isinstance(entry.get("contract"), dict) and "ops" in entry["contract"]:
            rec["expected_ops"] = entry["contract"]["ops"]

    if rec["expected_digest"] is None and "expected_digest" in meta:
        rec["expected_digest"] = meta["expected_digest"]
    if rec["expected_ops"] is None and "expected_ops" in meta:
        rec["expected_ops"] = meta["expected_ops"]
    if rec["expected_digest"] is None:
        raise ValueError(f"Fixture {path} is missing expected_digest contract")
    return rec


def load_domain_fixtures(
    fixtures_root: Path,
    domain: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    manifest_path = fixtures_root / "manifest.json"
    open_list: list[dict[str, Any]] = []
    holdout_list: list[dict[str, Any]] = []

    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        modules = manifest.get("modules", manifest)
        mod_entry = modules.get(domain) if isinstance(modules, dict) else None
        if isinstance(mod_entry, dict) and ("open" in mod_entry or "holdout" in mod_entry):
            for e in mod_entry.get("open", []):
                p = Path(e["path"])
                if not p.is_absolute():
                    p = (REPO_ROOT / p) if (REPO_ROOT / p).exists() else (fixtures_root / p)
                open_list.append(_load_fixture_record(p, e))
            for e in mod_entry.get("holdout", []):
                p = Path(e["path"])
                if not p.is_absolute():
                    p = (REPO_ROOT / p) if (REPO_ROOT / p).exists() else (fixtures_root / p)
                holdout_list.append(_load_fixture_record(p, e))
            if open_list and holdout_list:
                assert_disjoint_fixtures(open_list, holdout_list)
                return open_list, holdout_list

    open_dir = fixtures_root / "open" / domain
    holdout_dir = fixtures_root / "holdout" / domain
    if not open_dir.is_dir() or not holdout_dir.is_dir():
        raise FileNotFoundError(
            f"Missing open/holdout fixture directories for domain '{domain}': {open_dir}, {holdout_dir}"
        )
    for p in sorted(open_dir.glob("*.json")):
        open_list.append(_load_fixture_record(p))
    for p in sorted(holdout_dir.glob("*.json")):
        holdout_list.append(_load_fixture_record(p))
    if not open_list or not holdout_list:
        raise ValueError(f"Domain '{domain}' requires non-empty open and holdout fixture sets")
    assert_disjoint_fixtures(open_list, holdout_list)
    return open_list, holdout_list


def _write_verdict_yaml(out_path: Path, payload: dict[str, Any]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if yaml is not None:
        text = yaml.safe_dump(payload, sort_keys=False, allow_unicode=False)
    else:  # JSON is valid YAML 1.2
        text = json.dumps(payload, indent=2) + "\n"
    out_path.write_text(text, encoding="utf-8")


def run_domain_bakeoff(args: argparse.Namespace) -> int:
    fixtures_root = Path(args.fixtures_root)
    if args.domain == "glue":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import glue_gates

        open_fx, holdout_fx = glue_gates.load_glue_manifest_fixtures(fixtures_root)
        results = []
        for raw_dir in args.candidates:
            cand_dir = Path(raw_dir).resolve()
            res = glue_gates.evaluate_glue_candidate(
                cand_id=cand_dir.name,
                cand_dir=cand_dir,
                open_fixtures=open_fx,
                holdout_fixtures=holdout_fx,
                runs=args.runs,
                build_timeout_s=args.build_timeout,
                run_timeout_s=args.run_timeout,
                trace_off_budget_pct=args.trace_off_budget_pct,
                trace_on_budget_pct=args.trace_on_budget_pct,
                with_strace=args.with_strace,
                min_core_packages=args.min_core_packages,
                eval_set_fn=evaluate_fixture_set,
                run_once_fn=run_once,
                parse_contract_fn=parse_contract,
            )
            results.append(res)

        qualified = [r for r in results if r["qualified"]]
        qualified.sort(
            key=lambda r: (
                float(r["median_total_wall_ms"] or 0.0),
                int(r["peak_rss_kib"]),
                float(r["trace_on_overhead_pct"] or 0.0),
                float(r["build_traced_ms"] or 0.0),
                r["id"],
            )
        )
        winner = qualified[0]["id"] if qualified else None
        verdict = {
            "schema": "bloodmacs.bakeoff.glue_verdict.v1",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "domain": "glue",
            "blood_compiler": "0.0.22",
            "runs_per_fixture": args.runs,
            "trace_off_budget_pct": args.trace_off_budget_pct,
            "trace_on_budget_pct": args.trace_on_budget_pct,
            "min_core_packages": args.min_core_packages,
            "open_fixture_count": len(open_fx),
            "holdout_fixture_count": len(holdout_fx),
            "qualified_count": len(qualified),
            "candidate_count": len(results),
            "winner": winner,
            "ranking": [r["id"] for r in qualified],
            "candidates": results,
        }
        _write_verdict_yaml(Path(args.out_yaml), verdict)

        for r in results:
            tag = "PASS" if r["qualified"] else ",".join(r["disqualified_tags"])
            off_s = f"{r['trace_off_overhead_pct']:+.2f}%" if r.get("trace_off_overhead_pct") is not None else "n/a"
            on_s = f"{r['trace_on_overhead_pct']:+.2f}%" if r.get("trace_on_overhead_pct") is not None else "n/a"
            print(
                f"  [{r['id']}] {tag} total_ms={r['median_total_wall_ms']} rss_kib={r['peak_rss_kib']} "
                f"off_ov={off_s} on_ov={on_s} build_ms={r.get('build_traced_ms')}"
            )
        print(f"BAKEOFF_VERDICT domain=glue winner={winner or 'NONE'} qualified={len(qualified)}/{len(results)}")
        if args.require_winner and winner is None:
            return 1
        return 0

    # W2 Executable Real-Emacs-32 Module Bake-Off path (O2_typed_bop1_eln_dual_driver)
    if (fixtures_root / "module_manifest.json").is_file():
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import glue_gates
        import module_gates

        mod_runs = args.runs if args.runs is not None else module_gates.DEFAULT_MOD_RUNS
        mmeta, open_fx, hold_fx, meta_fx = module_gates.load_module_manifest_fixtures(fixtures_root, args.domain)
        target_pkg = mmeta["target_pkg"]
        allow_ffi_pkgs = set(mmeta.get("allow_ffi_packages", []))

        frozen_pkgs: dict[str, dict[str, str]] | None = None
        expected_app_hashes: dict[str, str] | None = None
        frozen_files: dict[str, str] | None = None
        if args.reference_dir:
            ref_path = Path(args.reference_dir).resolve()
            all_non_target = [
                p for p in (list(mmeta.get("pure_packages", [])) + list((mmeta.get("allow_caps_packages") or {}).keys()))
                if p != target_pkg and (ref_path / p).is_dir()
            ]
            if all_non_target:
                frozen_pkgs = {p: glue_gates.hash_tree(ref_path, [p]) for p in all_non_target}
            if (ref_path / "app").is_dir():
                expected_app_hashes = glue_gates.hash_tree(ref_path, ["app"])
            # Lock shared glue/manifest files even inside target_pkg (e.g. pkg_l0_core/glue_core.blood).
            # FFI-enabled target packages may customize their own Ffi { symbols, libs, c_sources } in
            # target_pkg/package.blood (still audited by positive allow_caps/allow_ffi/Dep gates).
            ff: dict[str, str] = {}
            freeze_rels = [f"{target_pkg}/glue_core.blood", f"{target_pkg}/include/emacs-module.h", "workspace.blood"]
            if target_pkg not in allow_ffi_pkgs:
                freeze_rels.append(f"{target_pkg}/package.blood")
            for rel_f in freeze_rels:
                if (ref_path / rel_f).is_file():
                    ff[rel_f] = module_gates.sha256_file(ref_path / rel_f)
            if ff:
                frozen_files = ff

        results = []
        for raw_dir in args.candidates:
            cand_dir = Path(raw_dir).resolve()
            res = module_gates.evaluate_module_candidate(
                cand_id=cand_dir.name,
                cand_dir=cand_dir,
                domain=args.domain,
                target_pkg=target_pkg,
                pure_packages=list(mmeta.get("pure_packages", [])),
                allow_caps_packages={k: set(v) for k, v in (mmeta.get("allow_caps_packages") or {}).items()},
                allow_ffi_packages=allow_ffi_pkgs,
                speed_class=mmeta.get("speed_class", "class_a_micro"),
                open_fixtures=open_fx,
                holdout_fixtures=hold_fx,
                meta_fixtures=meta_fx,
                runs=mod_runs,
                build_timeout_s=args.build_timeout,
                run_timeout_s=args.run_timeout,
                trace_off_budget_pct=args.trace_off_budget_pct,
                trace_on_budget_pct=args.trace_on_budget_pct,
                run_once_fn=run_once,
                parse_contract_fn=parse_contract,
                frozen_packages=frozen_pkgs,
                expected_app_hashes=expected_app_hashes,
                frozen_files=frozen_files,
            )
            results.append(res)

        qualified = [r for r in results if r["qualified"]]
        qualified.sort(
            key=lambda r: (
                float(r["median_total_wall_ms"] or 0.0),
                float(r.get("max_gc_pause_ms") or 0.0),
                int(r.get("peak_rss_delta_kib") or r["peak_rss_kib"]),
                float(r["trace_on_overhead_pct"] or 0.0),
                r["id"],
            )
        )
        pareto = module_gates.compute_pareto_analysis(qualified)
        winner = pareto["pareto_dominant_winner"]
        verdict = {
            "schema": "bloodmacs.bakeoff.module_verdict.v2",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "domain": args.domain,
            "oracle_architecture": "O2_typed_bop1_eln_dual_driver",
            "speed_class": mmeta.get("speed_class", "class_a_micro"),
            "blood_compiler": "0.0.22",
            "runs_per_fixture": mod_runs,
            "trace_off_budget_pct": args.trace_off_budget_pct,
            "trace_on_budget_pct": args.trace_on_budget_pct,
            "open_fixture_count": len(open_fx),
            "holdout_fixture_count": len(hold_fx),
            "metamorphic_fixture_count": len(meta_fx),
            "qualified_count": len(qualified),
            "candidate_count": len(results),
            "winner": winner,
            "pareto_frontier": pareto["pareto_frontier"],
            "pareto_dominant_winner": pareto["pareto_dominant_winner"],
            "pareto_tradeoff_escalation": pareto["pareto_tradeoff_escalation"],
            "ranking": [r["id"] for r in qualified],
            "candidates": results,
        }
        _write_verdict_yaml(Path(args.out_yaml), verdict)

        for r in results:
            tag = "PASS" if r["qualified"] else ",".join(r["disqualified_tags"])
            ratio_s = f"{r['speed_ratio_vs_emacs']:.3f}x" if r.get("speed_ratio_vs_emacs") is not None else "n/a"
            off_s = f"{r['trace_off_overhead_pct']:+.2f}%" if r.get("trace_off_overhead_pct") is not None else "n/a"
            on_s = f"{r['trace_on_overhead_pct']:+.2f}%" if r.get("trace_on_overhead_pct") is not None else "n/a"
            pause_s = f"{r['max_gc_pause_ms']:.3f}ms" if r.get("max_gc_pause_ms") is not None else "n/a"
            print(
                f"  [{r['id']}] {tag} total_ms={r['median_total_wall_ms']} vs_emacs={ratio_s} "
                f"gc_max={pause_s} off={off_s} on={on_s} rss_delta={r.get('peak_rss_delta_kib')}KiB"
            )
        print(
            f"BAKEOFF_VERDICT domain={args.domain} winner={winner or 'NONE'} "
            f"pareto_frontier={pareto['pareto_frontier']} escalation={pareto['pareto_tradeoff_escalation']} "
            f"qualified={len(qualified)}/{len(results)}"
        )
        if args.require_winner and winner is None:
            return 1
        return 0

    open_fx, holdout_fx = load_domain_fixtures(fixtures_root, args.domain)

    results: list[dict[str, Any]] = []
    for raw_dir in args.candidates:
        cand_dir = Path(raw_dir).resolve()
        res = evaluate_candidate(
            cand_id=cand_dir.name,
            cand_dir=cand_dir,
            open_fixtures=open_fx,
            holdout_fixtures=holdout_fx,
            runs=args.runs,
            build_timeout_s=args.build_timeout,
            run_timeout_s=args.run_timeout,
            trace_off_budget_pct=args.trace_off_budget_pct,
            trace_on_budget_pct=args.trace_on_budget_pct,
            off_baseline_ms=args.off_baseline_ms,
            with_strace=args.with_strace,
        )
        results.append(res)

    qualified = [r for r in results if r["qualified"]]
    qualified.sort(key=lambda r: (float(r["median_total_wall_ms"] or 0.0), int(r["peak_rss_kib"]), r["id"]))
    winner = qualified[0]["id"] if qualified else None

    verdict = {
        "schema": "bloodmacs.bakeoff.verdict.v1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "domain": args.domain,
        "blood_compiler": "0.0.22",
        "runs_per_fixture": args.runs,
        "trace_off_budget_pct": args.trace_off_budget_pct,
        "trace_on_budget_pct": args.trace_on_budget_pct,
        "open_fixture_count": len(open_fx),
        "holdout_fixture_count": len(holdout_fx),
        "qualified_count": len(qualified),
        "candidate_count": len(results),
        "winner": winner,
        "ranking": [r["id"] for r in qualified],
        "candidates": results,
    }
    _write_verdict_yaml(Path(args.out_yaml), verdict)

    for r in results:
        tag = "PASS" if r["qualified"] else ",".join(r["disqualified_tags"])
        print(f"  [{r['id']}] {tag} wall_ms={r['median_total_wall_ms']} rss_kib={r['peak_rss_kib']}")
    print(f"BAKEOFF_VERDICT domain={args.domain} winner={winner or 'NONE'} qualified={len(qualified)}/{len(results)}")

    if args.require_winner and winner is None:
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Sequential Blood 0.0.22 Bake-Off Judge")
    ap.add_argument("--planted-bad", action="store_true", help="Run 6 Blood 0.0.22 calibration PoCs (ref_good + bad_01..bad_05)")
    ap.add_argument("--planted-bad-glue", action="store_true", help="Run 6 Blood 0.0.22 W1 glue calibration PoCs (ref_good_glue + bad_glue_01..05)")
    ap.add_argument("--planted-bad-module", action="store_true", help="Run 14 Blood 0.0.22 W2 module calibration PoCs (2 references + bad_mod_01..12)")
    ap.add_argument("--calibration-out", default=str(REPO_ROOT / "e2e_fixtures" / "judge_calibration.json"))
    ap.add_argument("--glue-calibration-out", default=str(REPO_ROOT / "e2e_fixtures" / "judge_glue_calibration.json"))
    ap.add_argument("--module-calibration-out", default=str(REPO_ROOT / "e2e_fixtures" / "judge_module_calibration.json"))
    ap.add_argument("--domain", help="Module/domain ID for W1/W2/W3 bake-off")
    ap.add_argument("--candidates", nargs="+", help="Candidate PoC directories")
    ap.add_argument("--out-yaml", help="Output verdict YAML path")
    ap.add_argument("--fixtures-root", default=str(REPO_ROOT / "e2e_fixtures"))
    ap.add_argument("--reference-dir", default=None, help="Optional reference workspace to SHA-256 freeze non-target packages and app/")
    ap.add_argument("--runs", type=int, default=None, help="Timed runs per fixture (defaults to 5 for W2 module bake-offs, 3 for W0/W1)")
    ap.add_argument("--min-core-packages", type=int, default=14)
    ap.add_argument("--build-timeout", type=float, default=DEFAULT_BUILD_TIMEOUT_S)
    ap.add_argument("--run-timeout", type=float, default=DEFAULT_RUN_TIMEOUT_S)
    ap.add_argument("--trace-off-budget-pct", type=float, default=DEFAULT_TRACE_OFF_BUDGET_PCT)
    ap.add_argument("--trace-on-budget-pct", type=float, default=DEFAULT_TRACE_ON_BUDGET_PCT)
    ap.add_argument("--off-baseline-ms", type=float, default=None, help="Optional uninstrumented baseline ms to enforce OFF <= 1%%")
    ap.add_argument("--with-strace", action="store_true", help="Capture strace -c syscall counts when strace is available")
    ap.add_argument("--require-winner", action="store_true", help="Exit 1 in --domain mode if zero candidates qualify")
    return ap


def main() -> int:
    ap = build_parser()
    args = ap.parse_args()

    if args.runs is not None and args.runs < 1:
        ap.error("--runs must be >= 1")

    legacy_runs = args.runs if args.runs is not None else DEFAULT_RUNS

    if args.planted_bad:
        return run_planted_bad_calibration(
            runs=legacy_runs,
            build_timeout_s=args.build_timeout,
            run_timeout_s=args.run_timeout,
            out_json=Path(args.calibration_out),
            with_strace=args.with_strace,
        )

    if args.planted_bad_glue:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import glue_gates

        return glue_gates.run_planted_bad_glue_calibration(
            runs=legacy_runs,
            build_timeout_s=args.build_timeout,
            run_timeout_s=args.run_timeout,
            out_json=Path(args.glue_calibration_out),
            eval_set_fn=evaluate_fixture_set,
            run_once_fn=run_once,
            parse_contract_fn=parse_contract,
        )

    if args.planted_bad_module:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import module_gates

        mod_runs = args.runs if args.runs is not None else module_gates.DEFAULT_MOD_RUNS
        return module_gates.run_planted_bad_module_calibration(
            runs=mod_runs,
            build_timeout_s=args.build_timeout,
            run_timeout_s=args.run_timeout,
            out_json=Path(args.module_calibration_out),
            run_once_fn=run_once,
            parse_contract_fn=parse_contract,
        )

    if args.domain:
        if not args.candidates or not args.out_yaml:
            ap.error("--domain requires both --candidates and --out-yaml")
        if args.domain == "glue" and args.runs is None:
            args.runs = DEFAULT_RUNS
        return run_domain_bakeoff(args)

    ap.error("Specify either --planted-bad or --domain <module_id> --candidates ... --out-yaml ...")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
