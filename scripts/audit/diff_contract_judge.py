#!/usr/bin/env python3
"""Track 1 (Batch Semantics) + Track 2 (PTY Streaming & Perf) Differential Judge.

Compares frozen Oracle GNU Emacs 32.0.50 (`artifacts/oracle/install/bin/emacs`)
against Bloodmacs (`artifacts/tools/bloodmacs`) sequentially at lowest priority
(`nice -n 19`, `BLOOD_JOBS=1`, `BLOOD_THREADS=1`).

Key guarantees:
  - Strict Oracle self-calibration (0% false positives): any probe failing
    syntax/runtime on Oracle or failing to stream on Oracle is discarded as
    `INVALID_PROBE`.
  - Anti-masking guard on `pty_stream`: probes invoking `(sleep-for ...)` are
    rejected with reason `"sleep_for_masks_buffering"` unless explicitly marked
    with `"allow_sleep_for": true`, preventing `--batch` stdio buffering from
    being masked by `sleep-for` flushes.
  - `--planted-bad`: executes an internal planted-defect calibration suite
    proving the judge catches SEMANTIC_GAP, STREAM_GAP, and PERF_GAP and
    rejects Oracle-broken and `sleep-for` probes as INVALID_PROBE (exits 2).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import pty
import re
import select
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any


def resolve_repo_root() -> pathlib.Path:
    """Resolve repository root containing Oracle/Bloodmacs assets across git worktrees."""
    local_root = pathlib.Path(__file__).resolve().parent.parent.parent
    if (local_root / "artifacts" / "oracle" / "install" / "bin" / "emacs").exists():
        return local_root
    git_entry = local_root / ".git"
    if git_entry.is_file():
        text = git_entry.read_text(encoding="utf-8", errors="ignore").strip()
        if text.startswith("gitdir:"):
            gitdir = pathlib.Path(text.split(":", 1)[1].strip())
            if not gitdir.is_absolute():
                gitdir = (local_root / gitdir).resolve()
            common_file = gitdir / "commondir"
            if common_file.is_file():
                rel = common_file.read_text(encoding="utf-8", errors="ignore").strip()
                candidate = (gitdir / rel).resolve().parent
                if (candidate / "artifacts" / "oracle" / "install" / "bin" / "emacs").exists():
                    return candidate
    return local_root


ROOT = resolve_repo_root()
DEFAULT_ORACLE = ROOT / "artifacts/oracle/install/bin/emacs"
DEFAULT_BLOODMACS = ROOT / "artifacts/tools/bloodmacs"

SLEEP_FOR_RE = re.compile(r"\(\s*sleep-for\b")
PROBE_MARKER = "__PROBE_OUT__"


def _env() -> dict[str, str]:
    env = os.environ.copy()
    env["BLOOD_JOBS"] = "1"
    env["BLOOD_THREADS"] = "1"
    env["TERM"] = "xterm-256color"
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)
    return env


def run_elisp_probe(binary: pathlib.Path, elisp: str, timeout: float = 10.0) -> dict[str, Any]:
    """Run a Track 1 / perf_elisp probe in `-Q --batch` wrapped in condition-case."""
    wrapped = (
        "(let ((print-escape-newlines t) (print-length nil) (print-level nil)) "
        f'(princ "{PROBE_MARKER}") '
        "(prin1 (condition-case err "
        f"(list 'OK (progn {elisp})) "
        "(error (list 'ERR (car err))))))"
    )
    t0 = time.monotonic()
    try:
        p = subprocess.run(
            ["nice", "-n", "19", str(binary), "-Q", "--batch", "--eval", wrapped],
            cwd=ROOT,
            env=_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        ms = (time.monotonic() - t0) * 1000.0
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "rc": -1,
            "timeout": True,
            "ms": round(timeout * 1000.0, 1),
            "val": None,
            "pre_stdout": "",
            "stderr": "TIMEOUT",
        }

    idx = p.stdout.find(PROBE_MARKER)
    val = p.stdout[idx + len(PROBE_MARKER) :].strip() if idx != -1 else None
    pre_stdout = p.stdout[:idx] if idx != -1 else p.stdout
    return {
        "ok": p.returncode == 0 and val is not None,
        "rc": p.returncode,
        "ms": round(ms, 1),
        "val": val,
        "pre_stdout": pre_stdout,
        "stderr": p.stderr.strip(),
        "timeout": False,
    }


def run_pty_stream_probe(binary: pathlib.Path, elisp: str, timeout: float = 10.0) -> dict[str, Any]:
    """Run a Track 2 `pty_stream` probe in a real PTY and record chunk arrival timestamps."""
    master, slave = pty.openpty()
    t0 = time.monotonic()
    chunks: list[tuple[float, str]] = []
    proc = subprocess.Popen(
        ["nice", "-n", "19", str(binary), "-Q", "--batch", "--eval", elisp],
        cwd=ROOT,
        env=_env(),
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
    )
    os.close(slave)
    try:
        while True:
            rem = timeout - (time.monotonic() - t0)
            if rem <= 0:
                proc.kill()
                try:
                    proc.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    pass
                return {
                    "ok": False,
                    "rc": -1,
                    "timeout": True,
                    "ms": round(timeout * 1000.0, 1),
                    "first_ms": chunks[0][0] if chunks else round(timeout * 1000.0, 1),
                    "last_ms": chunks[-1][0] if chunks else round(timeout * 1000.0, 1),
                    "spread_ms": 0.0,
                    "chunk_count": len(chunks),
                    "text": "".join(c[1] for c in chunks).replace("\r\n", "\n").strip(),
                    "chunks": chunks[:8],
                }
            r, _, _ = select.select([master], [], [], min(0.05, rem))
            if r:
                try:
                    data = os.read(master, 4096)
                except OSError:
                    break
                if not data:
                    break
                chunks.append(
                    (round((time.monotonic() - t0) * 1000.0, 1), data.decode("utf-8", errors="replace"))
                )
            elif proc.poll() is not None:
                while True:
                    r2, _, _ = select.select([master], [], [], 0.01)
                    if not r2:
                        break
                    try:
                        data = os.read(master, 4096)
                        if not data:
                            break
                        chunks.append(
                            (round((time.monotonic() - t0) * 1000.0, 1), data.decode("utf-8", errors="replace"))
                        )
                    except OSError:
                        break
                break
        rc = proc.wait(timeout=2.0)
    finally:
        os.close(master)

    total_ms = round((time.monotonic() - t0) * 1000.0, 1)
    combined = "".join(c[1] for c in chunks).replace("\r\n", "\n")
    first_ms = chunks[0][0] if chunks else total_ms
    last_ms = chunks[-1][0] if chunks else total_ms
    spread_ms = round(last_ms - first_ms, 1)
    return {
        "ok": rc == 0,
        "rc": rc,
        "ms": total_ms,
        "first_ms": first_ms,
        "last_ms": last_ms,
        "spread_ms": spread_ms,
        "chunk_count": len(chunks),
        "text": combined.strip(),
        "chunks": chunks[:8],
        "timeout": False,
    }


def check_oracle_calibration(res: dict[str, Any], expect_error: bool) -> str | None:
    """Return rejection reason if a probe fails calibration on Oracle Emacs 32."""
    if res.get("timeout"):
        return "oracle_timeout"
    if not res.get("ok"):
        return f"oracle_rc_{res.get('rc')}_stderr:{res.get('stderr', '')[:100]}"
    val = res.get("val", "") or ""
    if not expect_error and val.startswith("(ERR "):
        return f"oracle_unexpected_error:{val[:100]}"
    if expect_error and val.startswith("(OK "):
        return f"oracle_expected_error_but_ok:{val[:100]}"
    return None


def judge_contracts(
    contracts: list[dict[str, Any]],
    source_name: str,
    oracle: pathlib.Path,
    bloodmacs: pathlib.Path,
) -> dict[str, Any]:
    """Run all contracts in a list against Oracle and Bloodmacs."""
    results: list[dict[str, Any]] = []
    counts = {
        "TOTAL": 0,
        "MATCH": 0,
        "SEMANTIC_GAP": 0,
        "STREAM_GAP": 0,
        "PERF_GAP": 0,
        "INVALID_PROBE": 0,
    }

    for c in contracts:
        counts["TOTAL"] += 1
        cid = str(c.get("id", f"C{counts['TOTAL']:02d}"))
        kind = str(c.get("kind", "elisp"))
        elisp = str(c.get("elisp", ""))
        expect_err = bool(c.get("expect_error", False))
        max_ratio = float(c.get("max_ratio", 2.0))
        perf_slack_ms = float(c.get("perf_slack_ms", 40.0))
        timeout_s = float(c.get("timeout", 10.0))

        if not elisp.strip():
            counts["INVALID_PROBE"] += 1
            results.append(
                {
                    "id": cid,
                    "kind": kind,
                    "status": "INVALID_PROBE",
                    "reason": "empty_elisp",
                    "claim": c.get("claim", ""),
                }
            )
            continue

        if kind == "pty_stream":
            allow_sleep_for = bool(c.get("allow_sleep_for", False))
            if SLEEP_FOR_RE.search(elisp) and not allow_sleep_for:
                counts["INVALID_PROBE"] += 1
                results.append(
                    {
                        "id": cid,
                        "kind": kind,
                        "status": "INVALID_PROBE",
                        "reason": "sleep_for_masks_buffering",
                        "warning": (
                            "sleep_for_masks_buffering: (sleep-for ...) flushes stdio and masks "
                            "--batch buffering; use external work such as call-process /bin/sleep"
                        ),
                        "claim": c.get("claim", ""),
                    }
                )
                continue

            min_oracle_spread = float(c.get("min_oracle_spread_ms", 100.0))
            stream_ratio = float(c.get("stream_ratio", 0.4))
            ora = run_pty_stream_probe(oracle, elisp, timeout=timeout_s)
            if not ora.get("ok") or ora.get("spread_ms", 0.0) < min_oracle_spread:
                counts["INVALID_PROBE"] += 1
                results.append(
                    {
                        "id": cid,
                        "kind": kind,
                        "status": "INVALID_PROBE",
                        "reason": (
                            f"oracle_not_streaming(ok={ora.get('ok')},"
                            f"spread_ms={ora.get('spread_ms')},min={min_oracle_spread})"
                        ),
                        "claim": c.get("claim", ""),
                        "oracle": {
                            "ok": ora.get("ok"),
                            "ms": ora.get("ms"),
                            "first_ms": ora.get("first_ms"),
                            "spread_ms": ora.get("spread_ms"),
                        },
                    }
                )
                continue

            bm = run_pty_stream_probe(bloodmacs, elisp, timeout=timeout_s)
            if not bm.get("ok") or bm.get("text") != ora.get("text"):
                counts["SEMANTIC_GAP"] += 1
                status = "SEMANTIC_GAP"
            elif bm.get("spread_ms", 0.0) < ora.get("spread_ms", 0.0) * stream_ratio:
                counts["STREAM_GAP"] += 1
                status = "STREAM_GAP"
            else:
                counts["MATCH"] += 1
                status = "MATCH"

            results.append(
                {
                    "id": cid,
                    "kind": kind,
                    "status": status,
                    "claim": c.get("claim", ""),
                    "source_ref": c.get("source_ref", ""),
                    "oracle": {
                        "ms": ora["ms"],
                        "first_ms": ora["first_ms"],
                        "spread_ms": ora["spread_ms"],
                        "chunk_count": ora["chunk_count"],
                        "text": ora["text"][:160],
                    },
                    "bloodmacs": {
                        "ok": bm.get("ok"),
                        "ms": bm["ms"],
                        "first_ms": bm.get("first_ms"),
                        "spread_ms": bm.get("spread_ms"),
                        "chunk_count": bm.get("chunk_count"),
                        "text": bm.get("text", "")[:160],
                    },
                }
            )
            continue

        # Track 1 (`elisp`) and Track 2 (`perf_elisp`)
        ora = run_elisp_probe(oracle, elisp, timeout=timeout_s)
        bad = check_oracle_calibration(ora, expect_err)
        if bad is not None:
            counts["INVALID_PROBE"] += 1
            results.append(
                {
                    "id": cid,
                    "kind": kind,
                    "status": "INVALID_PROBE",
                    "reason": bad,
                    "claim": c.get("claim", ""),
                    "elisp": elisp[:140],
                }
            )
            continue

        bm = run_elisp_probe(bloodmacs, elisp, timeout=timeout_s)
        sem_match = (
            bm.get("ok")
            and bm.get("val") == ora.get("val")
            and bm.get("pre_stdout") == ora.get("pre_stdout")
        )
        if not sem_match:
            counts["SEMANTIC_GAP"] += 1
            status = "SEMANTIC_GAP"
        elif kind == "perf_elisp" and bm["ms"] > max(ora["ms"] * max_ratio, ora["ms"] + perf_slack_ms):
            counts["PERF_GAP"] += 1
            status = "PERF_GAP"
        else:
            counts["MATCH"] += 1
            status = "MATCH"

        results.append(
            {
                "id": cid,
                "kind": kind,
                "status": status,
                "claim": c.get("claim", ""),
                "source_ref": c.get("source_ref", ""),
                "oracle": {
                    "val": (ora.get("val") or "")[:160],
                    "pre": (ora.get("pre_stdout") or "")[:80],
                    "ms": ora["ms"],
                },
                "bloodmacs": {
                    "val": (bm.get("val") or "")[:160],
                    "pre": (bm.get("pre_stdout") or "")[:80],
                    "ms": bm["ms"],
                    "stderr": (bm.get("stderr") or "")[:100],
                },
            }
        )

    return {"probe_file": source_name, "counts": counts, "results": results}


def judge_file(
    probe_path: pathlib.Path,
    oracle: pathlib.Path = DEFAULT_ORACLE,
    bloodmacs: pathlib.Path = DEFAULT_BLOODMACS,
) -> dict[str, Any]:
    raw = json.loads(probe_path.read_text(encoding="utf-8"))
    contracts = raw["contracts"] if isinstance(raw, dict) else raw
    return judge_contracts(contracts, str(probe_path), oracle=oracle, bloodmacs=bloodmacs)


def run_planted_bad(oracle: pathlib.Path, out_path: pathlib.Path | None = None) -> int:
    """Calibrate Track 1 + Track 2 judge with planted defects against real Oracle Emacs 32.

    Creates a temporary simulated defective target binary and verifies:
      1. PB-SEM   -> SEMANTIC_GAP (mismatched return value)
      2. PB-STRM  -> STREAM_GAP   (buffered single-burst output while Oracle streams)
      3. PB-PERF  -> PERF_GAP     (matching output delayed beyond threshold)
      4. PB-INV1  -> INVALID_PROBE (probe fails on Oracle -> 0% FP)
      5. PB-INV2  -> INVALID_PROBE with reason "sleep_for_masks_buffering"
      6. PB-MATCH -> MATCH        (control check passes cleanly)

    Exits 2 when ALL planted defects are detected and ALL FP guards hold.
    Exits 0 if the judge missed a planted defect or produced a false positive,
    so calibration checks (`test $? -ne 0`) immediately catch a degenerate judge.
    """
    if not oracle.exists():
        print(f"ERROR: Oracle binary not found: {oracle}", file=sys.stderr)
        return 1

    sim_script = """#!/usr/bin/env python3
import sys, time
expr = sys.argv[-1]
if "PB_SEM_TAG" in expr:
    sys.stdout.write('__PROBE_OUT__(OK 999)')
    sys.stdout.flush()
elif "PB_STRM_TAG" in expr:
    # Simulate a buffered --batch engine: wait for all work, then flush one burst at exit
    time.sleep(0.28)
    sys.stdout.write("PB_STRM_TAG_1\\nPB_STRM_TAG_2\\n")
    sys.stdout.flush()
elif "PB_PERF_TAG" in expr:
    # Simulate a slow implementation: match semantic output after 240ms stall
    time.sleep(0.24)
    sys.stdout.write('__PROBE_OUT__(OK 1000)')
    sys.stdout.flush()
elif "PB_MATCH_TAG" in expr:
    sys.stdout.write('__PROBE_OUT__(OK 42)')
    sys.stdout.flush()
else:
    sys.stderr.write("unexpected planted probe\\n")
    sys.exit(1)
"""

    planted_contracts = [
        {
            "id": "PB-SEM",
            "kind": "elisp",
            "claim": "Planted semantic divergence must be classified as SEMANTIC_GAP",
            "elisp": '(progn "PB_SEM_TAG" (+ 2 3))',
            "expect_error": False,
        },
        {
            "id": "PB-STRM",
            "kind": "pty_stream",
            "claim": "Planted buffered stdout burst must be classified as STREAM_GAP",
            "elisp": (
                '(progn (princ "PB_STRM_TAG_1\\n") '
                '(call-process "/bin/sleep" nil nil nil "0.25") '
                '(princ "PB_STRM_TAG_2\\n"))'
            ),
            "min_oracle_spread_ms": 100.0,
            "stream_ratio": 0.4,
        },
        {
            "id": "PB-PERF",
            "kind": "perf_elisp",
            "claim": "Planted slow execution with matching value must be classified as PERF_GAP",
            "elisp": '(let ((i 0) (_ "PB_PERF_TAG")) (while (< i 1000) (setq i (1+ i))) i)',
            "max_ratio": 1.5,
            "perf_slack_ms": 40.0,
        },
        {
            "id": "PB-INV-ORACLE",
            "kind": "elisp",
            "claim": "Probe broken on Oracle must be rejected as INVALID_PROBE (0% FP)",
            "elisp": "(nonexistent-fn-for-oracle-fp-guard-99999)",
            "expect_error": False,
        },
        {
            "id": "PB-INV-SLEEP",
            "kind": "pty_stream",
            "claim": "pty_stream probe using sleep-for must be rejected as sleep_for_masks_buffering",
            "elisp": '(progn (princ "A\\n") (sleep-for 0.2) (princ "B\\n"))',
        },
        {
            "id": "PB-MATCH",
            "kind": "elisp",
            "claim": "Matching control probe must be classified as MATCH",
            "elisp": '(progn "PB_MATCH_TAG" (+ 40 2))',
            "expect_error": False,
        },
    ]

    with tempfile.TemporaryDirectory(prefix="bloodmacs_diff_judge_planted_") as tmp:
        sim_bin = pathlib.Path(tmp) / "planted_bad_target.py"
        sim_bin.write_text(sim_script, encoding="utf-8")
        sim_bin.chmod(sim_bin.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        report = judge_contracts(
            planted_contracts,
            source_name="<planted-bad-calibration>",
            oracle=oracle,
            bloodmacs=sim_bin,
        )

    by_id = {r["id"]: r for r in report["results"]}
    checks = {
        "semantic_gap_detected": by_id["PB-SEM"]["status"] == "SEMANTIC_GAP",
        "stream_gap_detected": by_id["PB-STRM"]["status"] == "STREAM_GAP",
        "perf_gap_detected": by_id["PB-PERF"]["status"] == "PERF_GAP",
        "oracle_broken_invalid_probe": by_id["PB-INV-ORACLE"]["status"] == "INVALID_PROBE",
        "sleep_for_anti_masking_rejected": (
            by_id["PB-INV-SLEEP"]["status"] == "INVALID_PROBE"
            and by_id["PB-INV-SLEEP"].get("reason") == "sleep_for_masks_buffering"
        ),
        "control_match_ok": by_id["PB-MATCH"]["status"] == "MATCH",
    }
    calibration_ok = all(checks.values())
    payload = {
        "mode": "planted-bad",
        "calibration_ok": calibration_ok,
        "checks": checks,
        "counts": report["counts"],
        "results": report["results"],
    }
    if out_path:
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    if calibration_ok:
        # Exit 2: planted defects detected and all 0% FP guards verified
        return 2
    # Exit 0 on missed planted defect so `test $? -ne 0` fails immediately
    print("CALIBRATION_FAILURE: judge missed a planted defect or misclassified a probe", file=sys.stderr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Track 1 (elisp batch) + Track 2 (pty_stream, perf_elisp) Differential Judge"
    )
    ap.add_argument("files", nargs="*", type=pathlib.Path, help="Probe JSON files to judge")
    ap.add_argument("--out", type=pathlib.Path, default=None, help="Optional JSON report output path")
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any gap is found or 0 valid probes ran")
    ap.add_argument(
        "--planted-bad",
        action="store_true",
        help="Run planted-defect calibration suite (exits 2 when all planted gaps and FP guards pass)",
    )
    ap.add_argument("--oracle", type=pathlib.Path, default=DEFAULT_ORACLE, help="Path to Oracle Emacs binary")
    ap.add_argument("--bloodmacs", type=pathlib.Path, default=DEFAULT_BLOODMACS, help="Path to Bloodmacs binary")
    args = ap.parse_args()

    if args.planted_bad:
        return run_planted_bad(oracle=args.oracle, out_path=args.out)

    if not args.files:
        ap.error("Provide at least one probe JSON file, or run --planted-bad")

    reports = [judge_file(f, oracle=args.oracle, bloodmacs=args.bloodmacs) for f in args.files]
    payload = {"reports": reports}
    if args.out:
        args.out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    total_gaps = 0
    total_valid = 0
    for r in reports:
        c = r["counts"]
        total_gaps += c["SEMANTIC_GAP"] + c["STREAM_GAP"] + c["PERF_GAP"]
        total_valid += c["TOTAL"] - c["INVALID_PROBE"]
        print(f"=== {pathlib.Path(r['probe_file']).name} ===")
        print(json.dumps(c, indent=2))
        for item in r["results"]:
            if item["status"] != "MATCH":
                print(f"  [{item['status']:13s}] {item['id']} | {item['claim'][:80]}")
                if item["status"] in ("SEMANTIC_GAP", "STREAM_GAP", "PERF_GAP"):
                    print(f"      ORA: {item['oracle']}")
                    print(f"      BM : {item['bloodmacs']}")
                elif item["status"] == "INVALID_PROBE":
                    print(f"      WHY: {item.get('reason')}")

    if args.strict and (total_gaps > 0 or total_valid == 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
