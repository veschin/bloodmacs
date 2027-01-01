#!/usr/bin/env python3
"""Deterministic 5-package Bloodmacs X-Ray, Blood 0.0.22 census, and reproducible vanilla profiles.

Covers ALL 5 workspace packages (core, cli, bootstrap, compiler, vm),
read-only flp/ & docs/design/ platform boundaries, Blood 0.0.22 feature usage,
JIT/bytecode census, and live reproducible vanilla/open A/B profiles against
read-only GNU Emacs 32.0.50 (zero private paths or personal repos).
"""

from __future__ import annotations

import json
import os
import pty
import re
import resource
import select
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifacts/audit/bloodmacs_arch_xray.json"
BM = ROOT / "artifacts/tools/bloodmacs"
ORA = ROOT / "artifacts/oracle/install/bin/emacs"
D4_PROF = ROOT / "artifacts/audit/d4_profile_final.json"

WORKSPACE_PKGS = ("core", "cli", "bootstrap", "compiler", "vm")

FEATURE_PATTERNS = {
    "derive_soa": re.compile(r"@derive\([^)]*SoA"),
    "mem_arena": re.compile(r"\bstd\.mem\.Arena\b"),
    "simd_u8x64": re.compile(r"\bu8x64\b"),
    "simd_u8x32": re.compile(r"\bu8x32\b"),
    "pool_tasks": re.compile(r"\bPoolTasks\b"),
    "std_sys_poll": re.compile(r"\bstd\.sys\.Poll\b"),
    "timer_heap": re.compile(r"\bTimerHeap\b"),
    "budget_attr": re.compile(r"@budget\("),
    "raw_str_struct": re.compile(r"\bRawStr\b"),
    "vec_alloc_calls": re.compile(r"\bVec\.(?:new|with_capacity)\b"),
    "extern_ffi": re.compile(r"\bextern\b"),
    "fiber_trampoline": re.compile(r"\b(?:BmFiber|use_fiber_fallback|bm_enter_fiber)\b"),
}


def run_timed(cmd: list[str], runs: int = 5, env: dict[str, str] | None = None) -> dict[str, Any]:
    times_ms: list[float] = []
    last_out = ""
    for _ in range(runs):
        t0 = time.perf_counter()
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            timeout=60,
        )
        dt = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0:
            raise RuntimeError(f"cmd failed ({proc.returncode}): {cmd}\nstderr={proc.stderr[:300]}")
        times_ms.append(dt)
        last_out = proc.stdout.strip()
    return {
        "median_ms": round(statistics.median(times_ms), 2),
        "min_ms": round(min(times_ms), 2),
        "runs": runs,
        "output_sample": last_out[:120],
    }


def measure_rss_kib(cmd: list[str], env: dict[str, str] | None = None) -> int:
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    _, _, ru = os.wait4(proc.pid, 0)
    return int(ru.ru_maxrss)


def measure_pty_first_frame(binary: Path) -> float:
    env = os.environ.copy()
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("DISPLAY", None)
    env["TERM"] = "xterm-256color"
    master, slave = pty.openpty()
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        [str(binary), "-Q", "-nw"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        env=env,
        close_fds=True,
        start_new_session=True,
    )
    os.close(slave)
    first_ms = -1.0
    buf = b""
    deadline = t0 + 5.0
    try:
        while time.perf_counter() < deadline:
            r, _, _ = select.select([master], [], [], 0.05)
            if r:
                chunk = os.read(master, 4096)
                if chunk:
                    buf += chunk
                    if first_ms < 0 and len(buf) >= 32:
                        first_ms = (time.perf_counter() - t0) * 1000.0
                        break
        os.write(master, b"\x18\x03")
        try:
            proc.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    finally:
        os.close(master)
    return round(first_ms, 2)


def main() -> None:
    # 1. Scan ALL 5 workspace packages
    workspace_packages: dict[str, Any] = {}
    oversized_files: list[dict[str, Any]] = []
    feature_counts: dict[str, dict[str, Any]] = {
        k: {"matches": 0, "files": []} for k in FEATURE_PATTERNS
    }

    all_pkg_deps: dict[str, list[str]] = {}
    for pkg in WORKSPACE_PKGS:
        pkg_dir = ROOT / pkg
        pkg_blood = pkg_dir / "package.blood"
        deps: list[str] = []
        if pkg_blood.is_file():
            txt = pkg_blood.read_text(encoding="utf-8", errors="replace")
            deps = re.findall(r'Dep\s*\{\s*name:\s*"([^"]+)"', txt)
        all_pkg_deps[pkg] = deps

        files_info = []
        total_loc = 0
        for fp in sorted(pkg_dir.rglob("*")):
            if not fp.is_file() or fp.suffix not in (".blood", ".c", ".h"):
                continue
            rel = str(fp.relative_to(ROOT))
            text = fp.read_text(encoding="utf-8", errors="replace")
            loc = len(text.splitlines())
            total_loc += loc
            files_info.append({"path": rel, "loc": loc, "ext": fp.suffix})
            if fp.suffix == ".blood" and loc > 1500:
                oversized_files.append({"path": rel, "loc": loc, "package": pkg})
            for fname, rx in FEATURE_PATTERNS.items():
                hits = len(rx.findall(text))
                if hits:
                    feature_counts[fname]["matches"] += hits
                    feature_counts[fname]["files"].append({"path": rel, "hits": hits})

        workspace_packages[pkg] = {
            "files_count": len(files_info),
            "total_loc": total_loc,
            "deps": deps,
            "files": files_info,
        }

    # Check reachability from cli
    reachable: set[str] = set()
    stack = ["cli"]
    while stack:
        cur = stack.pop()
        if cur in reachable:
            continue
        reachable.add(cur)
        for d in all_pkg_deps.get(cur, []):
            if d in workspace_packages:
                stack.append(d)
    for pkg in workspace_packages:
        workspace_packages[pkg]["reachable_from_cli"] = pkg in reachable

    # Also check pkg/verify usage in tests/
    verify_test_files = []
    for fp in sorted((ROOT / "tests").rglob("*.blood")):
        txt = fp.read_text(encoding="utf-8", errors="replace")
        if "verify." in txt or '"verify"' in txt:
            verify_test_files.append(str(fp.relative_to(ROOT)))

    # 2. JIT & bytecode census
    jit_path = ROOT / "core/compiler/jit_x64.blood"
    jit_txt = jit_path.read_text(encoding="utf-8", errors="replace")
    jit_lines = jit_txt.splitlines()
    jit_census = {
        "jit_x64_loc": len(jit_lines),
        "native_comp_loc": len((ROOT / "core/compiler/native_comp.blood").read_text(encoding="utf-8").splitlines()),
        "aot_cache_loc": len((ROOT / "core/compiler/aot_cache.blood").read_text(encoding="utf-8").splitlines()),
        "bytecode_vm_loc": len((ROOT / "core/runtime/bytecode.blood").read_text(encoding="utf-8").splitlines()),
        "host_call_emit_sites": len(re.findall(r"\bemit_host_call\(", jit_txt)),
        "bailout_emit_sites": len(re.findall(r"\bemit_bail(?:_if)?\(", jit_txt)),
        "fiber_fallback_refs": len(re.findall(r"\buse_fiber_fallback\b", jit_txt)),
        "jit_host_op_consts": sorted(set(re.findall(r"\bJIT_HOST_[A-Z0-9_]+\b", jit_txt))),
        "compiler_pkg_loc": workspace_packages["compiler"]["total_loc"],
        "vm_pkg_loc": workspace_packages["vm"]["total_loc"],
        "vm_pkg_reachable_from_cli": workspace_packages["vm"]["reachable_from_cli"],
    }

    # 3. Read-only flp/ & docs/design/ platform boundary (exclude build cache .blood/)
    flp_files = sorted(
        p for p in (ROOT / "flp").rglob("*.blood")
        if p.is_file() and ".blood" not in p.parts
    ) if (ROOT / "flp").is_dir() else []
    flp_loc = sum(len(p.read_text(encoding="utf-8", errors="replace").splitlines()) for p in flp_files)
    vectors_dir = ROOT / "docs/design/vectors"
    domains_dir = ROOT / "docs/design/domains"
    flp_platform_boundary = {
        "flp_blood_files": len(flp_files),
        "flp_blood_loc": flp_loc,
        "p4_vectors": sorted(p.name for p in vectors_dir.iterdir() if p.is_dir()) if vectors_dir.is_dir() else [],
        "design_domains": sorted(p.name for p in domains_dir.iterdir() if p.is_dir()) if domains_dir.is_dir() else [],
        "vm_level_requirements_from_flp_vision": [
            "H09: OS COW fork() + in-VM undo journal for speculative eval rollback",
            "H10: Fail-closed capability containment at VM/OS boundary for auto-mocks",
            "H12: Native 64 KiB edge-bitmap + path_id inside VM dispatch loop (avoiding 175-397% Elisp instrumentation overhead)",
        ],
    }

    # 4. Live reproducible vanilla/open A/B profiles
    clean_env = os.environ.copy()
    clean_env.pop("WAYLAND_DISPLAY", None)
    clean_env.pop("DISPLAY", None)

    bm_cold = run_timed([str(BM), "--batch", "-Q", "--eval", "(princ (+ 1 2))"], runs=5, env=clean_env)
    ora_cold = run_timed([str(ORA), "--batch", "-Q", "--eval", "(princ (+ 1 2))"], runs=5, env=clean_env)
    bm_cold["rss_mib"] = round(measure_rss_kib([str(BM), "--batch", "-Q", "--eval", "(princ (+ 1 2))"], env=clean_env) / 1024.0, 2)
    ora_cold["rss_mib"] = round(measure_rss_kib([str(ORA), "--batch", "-Q", "--eval", "(princ (+ 1 2))"], env=clean_env) / 1024.0, 2)

    # Source .el uncompiled load (unmodified emacs/lisp/emacs-lisp/seq.el + cl-seq.el)
    src_el_expr = '(progn (load (expand-file-name "emacs/lisp/emacs-lisp/seq.el") nil t t) (load (expand-file-name "emacs/lisp/emacs-lisp/cl-seq.el") nil t t) (princ "ok"))'
    bm_src = run_timed([str(BM), "--batch", "-Q", "--eval", src_el_expr], runs=5, env=clean_env)
    ora_src = run_timed([str(ORA), "--batch", "-Q", "--eval", src_el_expr], runs=5, env=clean_env)

    # Live VM micro-matrix (pure Elisp, byte-compiled in-memory via byte-compile)
    micro_workloads = {
        "fib_28": '(let ((f (byte-compile (lambda (n) (if (< n 2) n (+ (funcall fib (- n 1)) (funcall fib (- n 2)))))))) (setq fib f) (princ (funcall f 28)))',
        "unwind_protect_100k": '(let ((f (byte-compile (lambda () (let ((i 0) (s 0)) (while (< i 100000) (unwind-protect (setq s (+ s i)) (setq i (1+ i)))) s))))) (princ (funcall f)))',
        "subr_mix_200k": '(let ((f (byte-compile (lambda () (let ((i 0) (acc 0) (s "hello-isotope-world")) (while (< i 200000) (setq acc (+ acc (length s) (aref s 0))) (setq i (1+ i))) acc))))) (princ (funcall f)))',
        "string_concat_50k": '(let ((f (byte-compile (lambda () (let ((i 0) (n 0)) (while (< i 50000) (setq n (+ n (length (concat "iso-" (number-to-string i) "-v4")))) (setq i (1+ i))) n))))) (princ (funcall f)))',
    }
    vm_micro: dict[str, Any] = {}
    for wname, expr in micro_workloads.items():
        b_res = run_timed([str(BM), "--batch", "-Q", "--eval", expr], runs=3, env=clean_env)
        o_res = run_timed([str(ORA), "--batch", "-Q", "--eval", expr], runs=3, env=clean_env)
        assert b_res["output_sample"] == o_res["output_sample"], f"parity mismatch on {wname}: {b_res} vs {o_res}"
        vm_micro[wname] = {
            "bloodmacs_ms": b_res["median_ms"],
            "oracle_ms": o_res["median_ms"],
            "ratio_bm_over_ora": round(b_res["median_ms"] / max(0.01, o_res["median_ms"]), 3),
            "parity": "MATCH",
        }

    # Live batch byte-compile of unmodified emacs/lisp/emacs-lisp/cl-seq.el
    with tempfile.TemporaryDirectory(prefix="iso_bc_") as td:
        src_orig = ROOT / "emacs/lisp/emacs-lisp/cl-seq.el"
        f_bm = Path(td) / "bm_cl_seq.el"
        f_ora = Path(td) / "ora_cl_seq.el"
        shutil.copy2(src_orig, f_bm)
        shutil.copy2(src_orig, f_ora)
        bm_bc = run_timed([str(BM), "--batch", "-Q", "-f", "batch-byte-compile", str(f_bm)], runs=3, env=clean_env)
        ora_bc = run_timed([str(ORA), "--batch", "-Q", "-f", "batch-byte-compile", str(f_ora)], runs=3, env=clean_env)

    # Live PTY -Q -nw first frame
    bm_pty_ms = measure_pty_first_frame(BM)
    ora_pty_ms = measure_pty_first_frame(ORA)

    # Merge verified frozen D4 official elisp-benchmarks + heavy workloads (all vanilla/open)
    d4_data = json.loads(D4_PROF.read_text(encoding="utf-8")) if D4_PROF.is_file() else {}
    elisp_bms = d4_data.get("elisp_benchmarks", [])
    real_wls = {w["name"]: w for w in d4_data.get("real_workloads", [])}
    pty_wls = {w["name"]: w for w in d4_data.get("pty_stalls", d4_data.get("pty_responsiveness", []))}

    live_profiles = {
        "cold_batch_Q": {
            "bloodmacs_ms": bm_cold["median_ms"],
            "oracle_ms": ora_cold["median_ms"],
            "ratio_bm_over_ora": round(bm_cold["median_ms"] / max(0.01, ora_cold["median_ms"]), 3),
            "bloodmacs_rss_mib": bm_cold["rss_mib"],
            "oracle_rss_mib": ora_cold["rss_mib"],
        },
        "source_el_load": {
            "files": ["emacs/lisp/emacs-lisp/seq.el", "emacs/lisp/emacs-lisp/cl-seq.el"],
            "bloodmacs_ms": bm_src["median_ms"],
            "oracle_ms": ora_src["median_ms"],
            "ratio_bm_over_ora": round(bm_src["median_ms"] / max(0.01, ora_src["median_ms"]), 3),
        },
        "vm_micro_matrix": vm_micro,
        "byte_compile_batch": {
            "file": "emacs/lisp/emacs-lisp/cl-seq.el",
            "bloodmacs_ms": bm_bc["median_ms"],
            "oracle_ms": ora_bc["median_ms"],
            "ratio_bm_over_ora": round(bm_bc["median_ms"] / max(0.01, ora_bc["median_ms"]), 3),
        },
        "elisp_benchmarks": {
            "source": "artifacts/audit/d4_profile_final.json",
            "count": len(elisp_bms),
            "regressions_over_1x": [
                {
                    "name": b["name"],
                    "bloodmacs_ms": b.get("bm_ms"),
                    "oracle_ms": b.get("ora_ms"),
                    "time_ratio": b.get("time_ratio"),
                    "bm_rss_mib": b.get("bm_rss_mib"),
                    "ora_rss_mib": b.get("ora_rss_mib"),
                    "mem_ratio": b.get("mem_ratio"),
                    "bm_gcs": b.get("bm_gcs"),
                    "ora_gcs": b.get("ora_gcs"),
                }
                for b in elisp_bms if (b.get("time_ratio") or 0) > 1.0
            ],
            "all": elisp_bms,
        },
        "json_parse_10mb": real_wls.get("json_parse_10mb_lsp", {}),
        "org_50mb_scan": real_wls.get("org_50mb_fold_scan", {}),
        "org_50k_overview": real_wls.get("org_50k_lines_overview", {}),
        "scan_1679_autoloads": real_wls.get("scan_1679_elisp_autoloads", {}),
        "git_150_repos_head": real_wls.get("git_150_repos_head", {}),
        "pty_interactive_responsiveness": {
            "live_Q_nw_first_frame_bm_ms": bm_pty_ms,
            "live_Q_nw_first_frame_ora_ms": ora_pty_ms,
            "d4_pty_250k_zm_stall": pty_wls.get("pty_org_250k_zm_ui_stall", {}),
            "d4_pty_cg_abort": pty_wls.get("pty_busy_loop_cg_abort", {}),
        },
        "alloc_profile_summary": d4_data.get("alloc_profiles", {}),
    }

    xray = {
        "schema_version": "2.0.0",
        "workspace_packages": workspace_packages,
        "total_production_files": sum(p["files_count"] for p in workspace_packages.values()),
        "total_production_loc": sum(p["total_loc"] for p in workspace_packages.values()),
        "oversized_blood_files_over_1500_loc": sorted(oversized_files, key=lambda x: -x["loc"]),
        "blood_feature_census": {
            **feature_counts,
            "pkg_verify_test_files": verify_test_files,
        },
        "jit_census": jit_census,
        "flp_platform_boundary": flp_platform_boundary,
        "live_profiles": live_profiles,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(xray, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {OUT.relative_to(ROOT)}: pkgs={list(workspace_packages.keys())}, "
        f"total_files={xray['total_production_files']}, total_loc={xray['total_production_loc']}, "
        f"oversized>1500={len(oversized_files)}, vm_reachable={workspace_packages['vm']['reachable_from_cli']}"
    )
    print("Cold -Q:", live_profiles["cold_batch_Q"])
    print("Source .el:", live_profiles["source_el_load"])
    print("Byte-compile:", live_profiles["byte_compile_batch"])
    print("VM micro:", vm_micro)
    print("PTY -Q -nw first frame ms: BM=", bm_pty_ms, "ORA=", ora_pty_ms)


if __name__ == "__main__":
    main()
