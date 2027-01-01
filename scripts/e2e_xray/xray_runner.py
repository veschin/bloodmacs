#!/usr/bin/env python3
"""Full-Spectrum 6-Layer E2E X-Ray Recorder, Graph Synthesizer & Differential Comparator."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
BLOODMACS_BIN = REPO_ROOT / "artifacts" / "tools" / "bloodmacs"
SCENARIO_EL = REPO_ROOT / "scripts" / "e2e_xray" / "e2e_magit_dev_session.el"
OWNERSHIP_MAP_YAML = REPO_ROOT / "docs" / "arch" / "isotope" / "module_ownership_map.yaml"
OUT_DIR = REPO_ROOT / "e2e_xray_out"

_OWNERSHIP_CACHE: dict[str, Any] | None = None
_ELISP_PREFIX_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9]*?)(?:--|-)[^-\s]")


def run_wait4(cmd: list[str], env: dict[str, str], timeout: float = 35.0) -> dict[str, Any]:
    t0 = time.monotonic()
    with tempfile.TemporaryFile() as f_out, tempfile.TemporaryFile() as f_err:
        proc = subprocess.Popen(cmd, cwd=str(REPO_ROOT), env=env, stdin=subprocess.DEVNULL, stdout=f_out, stderr=f_err)
        timed_out = False
        ru = None
        while True:
            pid, status, rusage = os.wait4(proc.pid, os.WNOHANG)
            if pid != 0:
                ru = rusage
                break
            if (time.monotonic() - t0) >= timeout:
                timed_out = True
                proc.kill()
                _, status, rusage = os.wait4(proc.pid, 0)
                ru = rusage
                break
            time.sleep(0.02)
        wall_ms = round((time.monotonic() - t0) * 1000.0, 2)
        rc = 124 if timed_out else os.waitstatus_to_exitcode(status)
        f_out.seek(0)
        f_err.seek(0)
        out = f_out.read().decode("utf-8", errors="replace")
        err = f_err.read().decode("utf-8", errors="replace")
        if timed_out:
            err = (err + f"\n[TIMEOUT after {timeout}s]").strip()
        return {
            "rc": rc,
            "wall_ms": wall_ms,
            "os_rusage": {
                "peak_rss_mb": round(ru.ru_maxrss / 1024.0, 2),
                "user_cpu_ms": round(ru.ru_utime * 1000.0, 2),
                "sys_cpu_ms": round(ru.ru_stime * 1000.0, 2),
                "minor_page_faults": ru.ru_minflt,
                "major_page_faults": ru.ru_majflt,
                "voluntary_ctx_switches": ru.ru_nvcsw,
                "involuntary_ctx_switches": ru.ru_nivcsw,
            },
            "stdout": out,
            "stderr": err,
        }


def parse_xray(stdout: str) -> list[dict[str, Any]]:
    out = []
    for line in stdout.splitlines():
        if line.startswith("@@XRAY@@"):
            try:
                out.append(json.loads(line[len("@@XRAY@@"):]))
            except json.JSONDecodeError:
                pass
    return out


def run_strace_full(binary: Path, scenario_el: Path, env: dict[str, str]) -> dict[str, Any]:
    """Capture OS syscalls across process + all child forks via strace -f -c."""
    strace_bin = shutil.which("strace")
    if not strace_bin:
        return {"available": False}
    with tempfile.TemporaryDirectory(prefix="xray_strace_") as td:
        env2 = env.copy()
        env2["XRAY_TMPDIR"] = td
        env2["XRAY_MODE"] = "clean"
        out_file = Path(td) / "strace.txt"
        cmd = [strace_bin, "-f", "-c", "-o", str(out_file), str(binary), "-Q", "--batch", "-l", str(scenario_el)]
        subprocess.run(cmd, cwd=str(REPO_ROOT), env=env2, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        if not out_file.exists():
            return {"available": False}
        cats = {"fs_meta_open": 0, "io_read_write": 0, "mem_mmap_brk": 0, "proc_fork_exec": 0, "poll_wait": 0, "other": 0}
        top_syscalls = []
        total = 0
        for line in out_file.read_text(errors="replace").splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[0].replace(".", "").isdigit():
                try:
                    calls = int(parts[3])
                    pct_time = float(parts[0])
                except ValueError:
                    continue
                sc = parts[-1]
                if sc == "total":
                    continue
                total += calls
                top_syscalls.append({"syscall": sc, "calls": calls, "time_pct": pct_time})
                if sc in ("read", "write", "pread64", "pwrite64", "writev", "readv"):
                    cats["io_read_write"] += calls
                elif sc in ("openat", "close", "newfstatat", "statx", "fstat", "lstat", "stat", "access", "getdents64", "readlink", "fcntl"):
                    cats["fs_meta_open"] += calls
                elif sc in ("mmap", "munmap", "brk", "mprotect", "mremap", "madvise"):
                    cats["mem_mmap_brk"] += calls
                elif sc in ("clone", "clone3", "vfork", "fork", "execve", "wait4", "pidfd_open", "pipe2"):
                    cats["proc_fork_exec"] += calls
                elif sc in ("poll", "ppoll", "pselect6", "select", "epoll_wait", "futex"):
                    cats["poll_wait"] += calls
                else:
                    cats["other"] += calls
        top_syscalls.sort(key=lambda x: -x["calls"])
        return {
            "available": True,
            "includes_child_processes": True,
            "total_syscalls": total,
            "by_category": cats,
            "top_8_syscalls_by_calls": top_syscalls[:8],
        }


def _load_ownership_map() -> dict[str, Any]:
    """Load deterministic D4 primitive->module map and module metadata from YAML."""
    global _OWNERSHIP_CACHE
    if _OWNERSHIP_CACHE is not None:
        return _OWNERSHIP_CACHE
    if not OWNERSHIP_MAP_YAML.exists():
        raise FileNotFoundError(
            f"Missing D4 ownership map: {OWNERSHIP_MAP_YAML}. "
            "Generate it with: python3 scripts/e2e_xray/audit_module_completeness.py --generate --strict"
        )
    doc = yaml.safe_load(OWNERSHIP_MAP_YAML.read_text(encoding="utf-8"))
    p2m: dict[str, str] = doc.get("primitive_to_module") or {}
    meta: dict[str, dict[str, Any]] = {}
    for m in doc.get("modules") or []:
        meta[m["id"]] = {
            "layer": int(m["layer"]),
            "leaf_ffi": bool(m.get("leaf_ffi", False)),
            "kernel_group": m.get("kernel_group"),
            "xc_guard": m.get("xc_guard"),
            "oracle_tier": m.get("oracle_tier"),
        }
    _OWNERSHIP_CACHE = {"p2m": p2m, "meta": meta}
    return _OWNERSHIP_CACHE


def classify_entity(name: str) -> str:
    """Deterministically attribute a C primitive via D4 ownership map; label Elisp explicitly."""
    ownership = _load_ownership_map()
    p2m: dict[str, str] = ownership["p2m"]
    clean = name.strip()
    if not clean:
        return "ElispRuntime"

    # Explicit profiler GC phase marker (exact match, no substring guessing).
    if clean in ("Automatic GC", "garbage-collect"):
        return "Core_Values_GC"

    # Exact lookup against lisp_name, C F* func, S* subr struct, and GC watchers.
    if clean in p2m:
        return p2m[clean]
    if clean.endswith(")") and "(" in clean:
        head = clean.split("(", 1)[0].strip()
        if head in p2m:
            return p2m[head]

    # Normalized C-symbol lookup (hyphen -> underscore) without substring heuristics.
    norm = clean.replace("-", "_")
    for candidate in (norm, f"F{norm}", f"S{norm}"):
        if candidate in p2m:
            return p2m[candidate]

    # Non-primitive Elisp-level symbols: transparent prefix labeling, never silent Eval fallback.
    if clean.startswith("#<") or clean.startswith("(") or clean == "lambda":
        return "ElispRuntime"
    m = _ELISP_PREFIX_RE.match(clean)
    if m:
        return f"ElispPackage:{m.group(1).lower()}"
    return "ElispRuntime"


def _classify_boundary(
    a: str,
    b: str,
    meta: dict[str, dict[str, Any]],
    score: float,
    ops_cooccur: int,
    syscall_summary: dict[str, Any] | None,
) -> str:
    """Classify coupling boundary from D4 module metadata and measured syscall/co-occur metrics."""
    ma = meta.get(a)
    mb = meta.get(b)
    if ma is None or mb is None:
        return "ELISP_TO_PRIMITIVE_EDGE" if (ma is not None or mb is not None) else "ELISP_INTER_PACKAGE"

    if ma["leaf_ffi"] or mb["leaf_ffi"]:
        return "FFI_BOUNDARY"

    cats = (syscall_summary or {}).get("by_category") or {}
    proc_calls = int(cats.get("proc_fork_exec", 0))
    fs_meta_calls = int(cats.get("fs_meta_open", 0))
    if proc_calls > 0 and (ma["xc_guard"] == "XC-04" or mb["xc_guard"] == "XC-04"):
        return "OS_SYSCALL_BOUNDARY"

    same_kernel = (
        ma["kernel_group"] is not None
        and ma["kernel_group"] == mb["kernel_group"]
    )
    if fs_meta_calls > 0 and not same_kernel:
        # High filesystem metadata density relative to co-occurring hot ops indicates OS boundary.
        if (fs_meta_calls / max(ops_cooccur, 1)) >= 0.5 and (
            (ma["layer"] == 2 and ma["kernel_group"] is None)
            or (mb["layer"] == 2 and mb["kernel_group"] is None)
        ):
            return "OS_SYSCALL_BOUNDARY"

    layer_gap = abs(ma["layer"] - mb["layer"])
    if same_kernel or (score >= 30.0 and ops_cooccur >= 1000 and layer_gap <= 1):
        return "TIGHT_SAME_ISOTOPE_KERNEL"
    if layer_gap >= 2 or ops_cooccur < 500:
        return "LOOSE_OR_ASYNC_BOUNDARY"
    return "MEDIUM_MODULE_INTERFACE"


def build_data_coupling_graph(
    steps: list[dict[str, Any]],
    syscall_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Synthesize D4 Data-Entity Coupling Graph from exact ownership lookup + measured metrics."""
    meta: dict[str, dict[str, Any]] = _load_ownership_map()["meta"]
    edge_weights: dict[tuple[str, str], dict[str, Any]] = {}

    for st in steps:
        sid = st["step_id"]
        # 1. From live CPU + Memory call edges
        for kind_key in ("cpu", "memory_bytes"):
            ct = (st.get("call_trees") or {}).get(kind_key) or {}
            for e in ct.get("top_call_edges") or []:
                if " -> " not in e["edge"]:
                    continue
                src_fn, dst_fn = e["edge"].split(" -> ", 1)
                e1, e2 = classify_entity(src_fn), classify_entity(dst_fn)
                if e1 == e2:
                    continue
                pair = tuple(sorted((e1, e2)))
                rec = edge_weights.setdefault(pair, {"cpu_pct_sum": 0.0, "mem_pct_sum": 0.0, "ops_cooccur": 0, "steps": set()})
                if kind_key == "cpu":
                    rec["cpu_pct_sum"] += float(e["pct"])
                else:
                    rec["mem_pct_sum"] += float(e["pct"])
                rec["steps"].add(sid)

        # 2. From live operation counts co-occurring in the same step
        counts = (st.get("operations") or {}).get("counts") or {}
        if isinstance(counts, dict):
            ent_ops: dict[str, int] = {}
            for op, cnt in counts.items():
                ent = classify_entity(op)
                ent_ops[ent] = ent_ops.get(ent, 0) + int(cnt)
            active = [(e, c) for e, c in ent_ops.items() if c >= 50]
            for i in range(len(active)):
                for j in range(i + 1, len(active)):
                    pair = tuple(sorted((active[i][0], active[j][0])))
                    rec = edge_weights.setdefault(pair, {"cpu_pct_sum": 0.0, "mem_pct_sum": 0.0, "ops_cooccur": 0, "steps": set()})
                    rec["ops_cooccur"] += min(active[i][1], active[j][1])
                    rec["steps"].add(sid)

    edges_out = []
    for (a, b), w in edge_weights.items():
        score = round(w["cpu_pct_sum"] + w["mem_pct_sum"] + (w["ops_cooccur"] / 500.0), 1)
        coupling = _classify_boundary(
            a, b, meta, score, int(w["ops_cooccur"]), syscall_summary
        )
        edges_out.append({
            "entities": f"{a} <-> {b}",
            "coupling_class": coupling,
            "coupling_score": score,
            "cpu_edge_pct_sum": round(w["cpu_pct_sum"], 1),
            "mem_edge_pct_sum": round(w["mem_pct_sum"], 1),
            "hot_ops_cooccur": int(w["ops_cooccur"]),
            "active_in_steps": sorted(w["steps"]),
        })
    edges_out.sort(key=lambda x: -x["coupling_score"])
    return {
        "attribution_source": "docs/arch/isotope/module_ownership_map.yaml",
        "attribution_mode": "exact_d4_primitive_lookup_no_fallback",
        "tight_kernel_edges": [e for e in edges_out if e["coupling_class"] == "TIGHT_SAME_ISOTOPE_KERNEL"][:10],
        "clean_module_or_async_boundaries": [e for e in edges_out if e["coupling_class"] != "TIGHT_SAME_ISOTOPE_KERNEL"][:10],
    }


def validate_xray(trace: dict[str, Any], scenario_el: Path) -> dict[str, Any]:
    """Automated anti-theater validator for Helium-authored E2E X-ray scenarios."""
    issues = []
    src_text = scenario_el.read_text(errors="replace")
    if "ert-run-test" in src_text or "ert-deftest" in src_text:
        issues.append("forbidden_ert_unit_test_wrapper")
    if trace.get("exit_code") != 0:
        issues.append(f"non_zero_exit_code:{trace.get('exit_code')}")
    if not trace.get("deterministic_3x"):
        issues.append("non_deterministic_across_3_clean_runs")
    steps = trace.get("steps") or []
    if len(steps) < 4:
        issues.append(f"too_few_steps:{len(steps)}<4")

    total_conses = 0
    total_ops = 0
    non_trivial_steps = 0
    unique_ops = set()
    invariants_hit = set()
    features_loaded = 0

    for st in steps:
        al = st.get("allocations") or {}
        total_conses += int(al.get("conses", 0))
        counts = (st.get("operations") or {}).get("counts") or {}
        if isinstance(counts, dict):
            for k, v in counts.items():
                total_ops += int(v)
                if int(v) > 0:
                    unique_ops.add(k)
        c = st.get("contract") or {}
        if isinstance(c, dict) and len(c) >= 2:
            non_trivial_steps += 1
            if "features_added" in c and isinstance(c["features_added"], int):
                features_loaded += c["features_added"]
        for ik, iv in (st.get("invariants") or {}).items():
            if iv is True or (isinstance(iv, int) and not isinstance(iv, bool) and iv > 0):
                invariants_hit.add(ik)

    if non_trivial_steps < 3:
        issues.append(f"too_few_non_trivial_contract_steps:{non_trivial_steps}<3")
    if total_conses < 5000:
        issues.append(f"trivial_allocation_volume:{total_conses}<5000")
    if total_ops < 100:
        issues.append(f"trivial_operation_volume:{total_ops}<100")
    if len(unique_ops) < 5:
        issues.append(f"too_few_unique_ops:{len(unique_ops)}<5")

    return {
        "verdict": "PASS" if not issues else "FAIL",
        "issues": issues,
        "quality_metrics": {
            "steps_count": len(steps),
            "non_trivial_steps": non_trivial_steps,
            "deterministic_3x": bool(trace.get("deterministic_3x")),
            "total_conses": total_conses,
            "total_ops": total_ops,
            "unique_ops_count": len(unique_ops),
            "unique_ops": sorted(unique_ops),
            "invariants_count": len(invariants_hit),
            "invariants": sorted(invariants_hit),
            "features_loaded": features_loaded,
            "package_dep_edges": sum(len(v) for v in (trace.get("package_dependency_graph") or {}).values()),
        },
    }


def record_full_xray(name: str, binary: Path, scenario_el: Path, runs_clean: int = 3, with_profiler: bool = True, with_strace: bool = True) -> dict[str, Any]:
    base_env = os.environ.copy()
    base_env["LC_ALL"] = "C.UTF-8"
    base_env["LANG"] = "C.UTF-8"
    base_env.pop("DISPLAY", None)
    base_env.pop("WAYLAND_DISPLAY", None)

    scen_id = scenario_el.stem
    print(f"[xray:{name}:{scen_id}] Pass 1/4: {runs_clean}x clean benchmark & contract runs ...", flush=True)
    clean_runs = []
    for r in range(runs_clean):
        with tempfile.TemporaryDirectory(prefix=f"xray_{name}_c{r}_") as td:
            env = base_env.copy()
            env["XRAY_TMPDIR"] = td
            env["XRAY_MODE"] = "clean"
            cmd = [str(binary), "-Q", "--batch", "-l", str(scenario_el)]
            res = run_wait4(cmd, env)
            res["steps"] = parse_xray(res["stdout"])
            clean_runs.append(res)
            if res["rc"] != 0:
                break

    det = True
    drift_details = []
    if len(clean_runs) > 1 and all(r["rc"] == 0 for r in clean_runs):
        ref = [s.get("contract") for s in clean_runs[0]["steps"]]
        for ri, r in enumerate(clean_runs[1:], start=1):
            cur = [s.get("contract") for s in r["steps"]]
            if cur != ref:
                det = False
                for si in range(min(len(ref), len(cur))):
                    if ref[si] != cur[si]:
                        drift_details.append(f"run{ri}_step{si}_drift")

    med_run = sorted(clean_runs, key=lambda x: x["wall_ms"])[len(clean_runs) // 2]
    steps = json.loads(json.dumps(med_run["steps"]))
    for si, st in enumerate(steps):
        ws = [r["steps"][si]["cost"]["wall_ms"] for r in clean_runs if len(r["steps"]) > si]
        if ws:
            st["cost"]["wall_ms"] = round(statistics.median(ws), 2)
            st["cost"]["wall_ms_min"] = round(min(ws), 2)
            st["cost"]["wall_ms_max"] = round(max(ws), 2)

    if with_profiler and med_run["rc"] == 0:
        print(f"[xray:{name}:{scen_id}] Pass 2/4: CPU + Memory call-stack flamegraph capture ...", flush=True)
        with tempfile.TemporaryDirectory(prefix=f"xray_{name}_prof_") as td:
            env = base_env.copy()
            env["XRAY_TMPDIR"] = td
            env["XRAY_MODE"] = "profile"
            cmd = [str(binary), "-Q", "--batch", "-l", str(scenario_el)]
            pres = run_wait4(cmd, env)
            if pres["rc"] == 0:
                psteps = parse_xray(pres["stdout"])
                for si in range(min(len(steps), len(psteps))):
                    steps[si]["call_trees"] = psteps[si].get("call_trees", {})

    if med_run["rc"] == 0:
        print(f"[xray:{name}:{scen_id}] Pass 3/4: Elementary ops, edit locality, subprocess & dep-graph pass ...", flush=True)
        with tempfile.TemporaryDirectory(prefix=f"xray_{name}_ops_") as td:
            env = base_env.copy()
            env["XRAY_TMPDIR"] = td
            env["XRAY_MODE"] = "ops"
            cmd = [str(binary), "-Q", "--batch", "-l", str(scenario_el)]
            ores = run_wait4(cmd, env)
            if ores["rc"] == 0:
                osteps = parse_xray(ores["stdout"])
                for si in range(min(len(steps), len(osteps))):
                    steps[si]["operations"] = osteps[si].get("operations", {})
                    if "ephemeral_cons_death_pct" in osteps[si].get("allocations", {}):
                        steps[si]["allocations"]["ephemeral_cons_death_pct"] = osteps[si]["allocations"]["ephemeral_cons_death_pct"]
                    if "heap_live_after" in osteps[si].get("allocations", {}):
                        steps[si]["allocations"]["heap_live_after"] = osteps[si]["allocations"]["heap_live_after"]

    syscalls = {"available": False}
    if with_strace and med_run["rc"] == 0:
        print(f"[xray:{name}:{scen_id}] Pass 4/4: Full OS syscall trace (incl. child forks) ...", flush=True)
        syscalls = run_strace_full(binary, scenario_el, base_env)

    # Build package dependency adjacency list across all steps
    dep_adj: dict[str, list[str]] = {}
    for st in steps:
        for edge in (st.get("operations") or {}).get("package_dep_edges") or []:
            lst = dep_adj.setdefault(edge["from"], [])
            if edge["to"] not in lst:
                lst.append(edge["to"])

    coupling_graph = build_data_coupling_graph(steps, syscall_summary=syscalls)

    return {
        "engine": name,
        "scenario": scen_id,
        "scenario_file": str(scenario_el.relative_to(REPO_ROOT)),
        "exit_code": med_run["rc"],
        "stderr_tail": med_run["stderr"].strip()[-400:] if med_run["stderr"].strip() else "",
        "deterministic_3x": det,
        "drift_details": drift_details,
        "total_wall_ms": round(statistics.median([r["wall_ms"] for r in clean_runs]), 2),
        "os_rusage": med_run["os_rusage"],
        "os_syscalls": syscalls,
        "package_dependency_graph": dep_adj,
        "data_coupling_graph": coupling_graph,
        "steps": steps,
    }


def compare_xrays(oracle: dict[str, Any], cand: dict[str, Any]) -> dict[str, Any]:
    step_rows = []
    c_map = {s["step_id"]: s for s in cand["steps"]}
    for ost in oracle["steps"]:
        sid = ost["step_id"]
        cst = c_map.get(sid)
        diffs = []
        if cst is None:
            diffs.append("step_missing")
            step_rows.append({"step_id": sid, "status": "FAIL", "diffs": diffs})
            continue
        for k, ov in ost["contract"].items():
            cv = cst["contract"].get(k)
            if ov != cv:
                diffs.append(f"{k}: expected {ov!r}, got {cv!r}")
        ow = ost["cost"]["wall_ms"]
        cw = cst["cost"]["wall_ms"]
        o_ops = ost.get("operations", {}).get("counts", {})
        c_ops = cst.get("operations", {}).get("counts", {})
        top_op_ratios = []
        if isinstance(o_ops, dict) and isinstance(c_ops, dict):
            for op, oc in o_ops.items():
                cc = c_ops.get(op, 0)
                if oc >= 20 or cc >= 20:
                    top_op_ratios.append({"op": op, "oracle": oc, "candidate": cc})
            top_op_ratios.sort(key=lambda x: -max(x["oracle"], x["candidate"]))
        step_rows.append({
            "step_id": sid,
            "status": "PASS" if not diffs else "FAIL",
            "oracle_ms": ow,
            "candidate_ms": cw,
            "speedup_x": round(ow / cw, 2) if cw > 0 else None,
            "oracle_conses": ost["allocations"]["conses"],
            "candidate_conses": cst["allocations"]["conses"],
            "oracle_subprocesses": ost.get("operations", {}).get("subprocesses_spawned"),
            "candidate_subprocesses": cst.get("operations", {}).get("subprocesses_spawned"),
            "top_ops_comparison": top_op_ratios[:6],
            "diffs": diffs,
        })
    return {
        "oracle_engine": oracle["engine"],
        "candidate_engine": cand["engine"],
        "oracle_total_wall_ms": oracle["total_wall_ms"],
        "candidate_total_wall_ms": cand["total_wall_ms"],
        "overall_speedup_x": round(oracle["total_wall_ms"] / cand["total_wall_ms"], 2) if cand["total_wall_ms"] > 0 else None,
        "oracle_peak_rss_mb": oracle["os_rusage"]["peak_rss_mb"],
        "candidate_peak_rss_mb": cand["os_rusage"]["peak_rss_mb"],
        "rss_ratio_x": round(cand["os_rusage"]["peak_rss_mb"] / oracle["os_rusage"]["peak_rss_mb"], 2),
        "steps_passed": f"{sum(1 for r in step_rows if r['status'] == 'PASS')}/{len(step_rows)}",
        "steps": step_rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default=str(SCENARIO_EL), help="Path to .el scenario file")
    ap.add_argument("--with-bloodmacs", action="store_true")
    ap.add_argument("--skip-oracle", action="store_true")
    ap.add_argument("--validate", action="store_true")
    args = ap.parse_args()

    scen_path = Path(args.scenario).resolve()
    scen_id = scen_path.stem
    scen_out = OUT_DIR / scen_id
    scen_out.mkdir(parents=True, exist_ok=True)

    oracle_path = scen_out / "xray_gnu_emacs_32.yaml"
    if args.skip_oracle and oracle_path.exists():
        oracle = yaml.safe_load(oracle_path.read_text())
        print(f"[xray:gnu_emacs_32:{scen_id}] REUSED wall={oracle['total_wall_ms']}ms rss={oracle['os_rusage']['peak_rss_mb']}MiB", flush=True)
    else:
        oracle = record_full_xray("gnu_emacs_32", ORACLE_BIN, scen_path, runs_clean=3, with_profiler=True, with_strace=True)
        oracle_path.write_text(yaml.safe_dump(oracle, sort_keys=False, allow_unicode=True))
        print(f"[xray:gnu_emacs_32:{scen_id}] DONE rc={oracle['exit_code']} wall={oracle['total_wall_ms']}ms rss={oracle['os_rusage']['peak_rss_mb']}MiB det={oracle['deterministic_3x']}", flush=True)

    if args.validate:
        val = validate_xray(oracle, scen_path)
        (scen_out / "validation.yaml").write_text(yaml.safe_dump(val, sort_keys=False, allow_unicode=True))
        (scen_out / "validation.json").write_text(json.dumps({
            "validation": val,
            "exit_code": oracle.get("exit_code"),
            "stderr_tail": oracle.get("stderr_tail", ""),
            "drift_details": oracle.get("drift_details", []),
            "total_wall_ms": oracle.get("total_wall_ms"),
            "peak_rss_mb": (oracle.get("os_rusage") or {}).get("peak_rss_mb"),
        }, indent=2))
        print(f"[validate:{scen_id}] VERDICT={val['verdict']} issues={val['issues']} steps={val['quality_metrics']['steps_count']} ops={val['quality_metrics']['total_ops']} conses={val['quality_metrics']['total_conses']}", flush=True)
        if val["verdict"] != "PASS" and not args.with_bloodmacs:
            sys.exit(1)

    if args.with_bloodmacs and oracle["exit_code"] == 0:
        cand = record_full_xray("bloodmacs_v1", BLOODMACS_BIN, scen_path, runs_clean=1, with_profiler=False, with_strace=False)
        (scen_out / "xray_bloodmacs_v1.yaml").write_text(yaml.safe_dump(cand, sort_keys=False, allow_unicode=True))
        comp = compare_xrays(oracle, cand)
        (scen_out / "comparison_bloodmacs_v1.yaml").write_text(yaml.safe_dump(comp, sort_keys=False, allow_unicode=True))
        print(f"[xray:bloodmacs_v1:{scen_id}] DONE rc={cand['exit_code']} wall={cand['total_wall_ms']}ms rss={cand['os_rusage']['peak_rss_mb']}MiB steps={comp['steps_passed']}", flush=True)


if __name__ == "__main__":
    main()
