#!/usr/bin/env python3
"""PoC-H1: Full 498-File Upstream emacs/test/ Differential Census & Root-Cause Clusterer.

Runs ALL unmodified `*-tests.el` files under `emacs/test/` sequentially at lowest CPU priority
(`nice -n 19`) against BOTH GNU Emacs 32.0.50 (Oracle) and Bloodmacs, grouping results by
subsystem directory and Pareto-ranking all root-cause failure signatures.
"""

from __future__ import annotations

import collections
import json
import pathlib
import sys
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import audit_poc  # noqa: E402

BM_BIN = ROOT / "artifacts/tools/bloodmacs"
ORACLE_BIN = ROOT / "artifacts/oracle/install/bin/emacs"
EMACS_TEST = ROOT / "emacs/test"


def bucket_of(rel: str) -> str:
    parts = rel.split("/")
    if parts[0] == "src":
        return "src"
    if parts[0] == "lisp" and len(parts) == 2:
        return "lisp/core"
    if parts[0] == "lisp" and len(parts) >= 3:
        return f"lisp/{parts[1]}"
    return parts[0]


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out_pos", nargs="?", help="Optional output JSON path")
    ap.add_argument("timeout_pos", nargs="?", type=float, help="Optional per-file timeout seconds")
    ap.add_argument("--out", help="Output JSON path")
    ap.add_argument("--timeout", type=float, default=None, help="Per-file timeout seconds")
    ap.add_argument("--only", help="Comma-separated basenames or relative paths to filter")
    ap.add_argument("--require-all-pass", action="store_true", help="Exit 2 if any oracle-clean file diverges")
    ap.add_argument("--require-min-parity", type=int, default=0, help="Exit 2 if bm_exact_parity_files < N")
    ns = ap.parse_args()

    out_path = pathlib.Path(ns.out or ns.out_pos or "/tmp/full_ert_census.json")
    timeout_s = ns.timeout if ns.timeout is not None else (ns.timeout_pos if ns.timeout_pos is not None else 8.0)

    all_files = sorted(EMACS_TEST.rglob("*-tests.el"))
    if ns.only:
        wanted = {x.strip() for x in ns.only.split(",") if x.strip()}
        all_files = [
            f for f in all_files
            if f.name in wanted or str(f.relative_to(EMACS_TEST)) in wanted
        ]
        if not all_files:
            print(f"No matching test files for --only={ns.only}", file=sys.stderr)
            return 2
    t0 = time.monotonic()

    by_bucket: dict[str, dict[str, int]] = collections.defaultdict(
        lambda: {"total": 0, "ora_pass": 0, "bm_exact": 0, "bm_fail": 0, "bm_timeout": 0, "bm_count_diff": 0}
    )
    clusters: dict[str, list[str]] = collections.defaultdict(list)
    divergences: list[dict[str, Any]] = []
    ora_tests_total = 0
    bm_tests_passed = 0
    bm_tests_unexpected = 0

    for idx, f in enumerate(all_files, 1):
        rel = str(f.relative_to(EMACS_TEST))
        bkt = bucket_of(rel)
        by_bucket[bkt]["total"] += 1

        ro = audit_poc.run_single_ert_file(ORACLE_BIN, f, timeout=timeout_s)
        if ro["rc"] != 0 or ro["unexpected"] > 0 or ro["ran"] == 0:
            continue

        by_bucket[bkt]["ora_pass"] += 1
        ora_tests_total += ro["ran"]

        rb = audit_poc.run_single_ert_file(BM_BIN, f, timeout=timeout_s)
        bm_tests_passed += rb["expected"]
        bm_tests_unexpected += rb["unexpected"]

        if rb["rc"] == 0 and rb["unexpected"] == 0 and rb["ran"] == ro["ran"]:
            by_bucket[bkt]["bm_exact"] += 1
        else:
            if rb["rc"] == 124:
                by_bucket[bkt]["bm_timeout"] += 1
                sig = "TIMEOUT"
            elif rb["rc"] == 0 and rb["ran"] != ro["ran"]:
                by_bucket[bkt]["bm_count_diff"] += 1
                sig = f"COUNT_MISMATCH (ora={ro['ran']} bm={rb['ran']})"
            else:
                by_bucket[bkt]["bm_fail"] += 1
                sig = rb["root_sig"]
            clusters[sig].append(rel)
            divergences.append({
                "file": rel,
                "bucket": bkt,
                "ora_ran": ro["ran"],
                "bm_rc": rb["rc"],
                "bm_ran": rb["ran"],
                "bm_expected": rb["expected"],
                "bm_unexpected": rb["unexpected"],
                "root_sig": sig,
                "failed_sample": rb["failed_tests"][:5],
            })

        if idx % 50 == 0 or idx == len(all_files):
            elapsed = time.monotonic() - t0
            print(
                f"[{idx}/{len(all_files)}] elapsed={elapsed:.1f}s "
                f"ora_pass={sum(v['ora_pass'] for v in by_bucket.values())} "
                f"bm_exact={sum(v['bm_exact'] for v in by_bucket.values())} "
                f"divergent={len(divergences)}",
                flush=True,
            )

    ranked_clusters = [
        {"root_sig": k, "affected_files": len(v), "files": v[:12]}
        for k, v in sorted(clusters.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]

    report = {
        "total_test_files": len(all_files),
        "elapsed_s": round(time.monotonic() - t0, 1),
        "oracle_clean_pass_files": sum(v["ora_pass"] for v in by_bucket.values()),
        "bm_exact_parity_files": sum(v["bm_exact"] for v in by_bucket.values()),
        "bm_divergent_files": len(divergences),
        "oracle_individual_tests_in_clean_files": ora_tests_total,
        "bm_individual_expected": bm_tests_passed,
        "bm_individual_unexpected": bm_tests_unexpected,
        "by_bucket": dict(sorted(by_bucket.items())),
        "top_root_cause_clusters": ranked_clusters[:30],
        "divergences": divergences,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2))
    print(
        f"DONE: scanned={len(all_files)} ora_pass={report['oracle_clean_pass_files']} "
        f"bm_exact={report['bm_exact_parity_files']} divergent={report['bm_divergent_files']} -> {out_path}",
        flush=True,
    )
    if ns.require_all_pass and report["bm_divergent_files"] > 0:
        for d in divergences:
            print(f"  DIVERGENT: {d['file']} ({d['root_sig']})", file=sys.stderr)
        return 2
    if ns.require_min_parity and report["bm_exact_parity_files"] < ns.require_min_parity:
        print(
            f"FAIL: bm_exact_parity_files={report['bm_exact_parity_files']} < {ns.require_min_parity}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
