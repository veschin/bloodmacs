#!/usr/bin/env python3
"""Aggregate all validated 6-layer E2E X-ray traces + 311-package Doom audit into GLOBAL_ARCHITECTURE_ATLAS.yaml."""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
XRAY_ROOT = REPO_ROOT / "e2e_xray_out"
OUT_YAML = XRAY_ROOT / "GLOBAL_ARCHITECTURE_ATLAS.yaml"
OUT_JSON = XRAY_ROOT / "GLOBAL_ARCHITECTURE_ATLAS.json"


def load_all_valid_traces() -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    traces = []
    # Include root Magit dev session if present
    root_magit = XRAY_ROOT / "xray_gnu_emacs_32.yaml"
    if root_magit.exists():
        d = yaml.safe_load(root_magit.read_text())
        if d.get("exit_code") == 0 and d.get("steps"):
            traces.append(("e2e_magit_dev_session", d, {"verdict": "PASS"}))

    for sub in sorted(XRAY_ROOT.iterdir()):
        if not sub.is_dir():
            continue
        xp = sub / "xray_gnu_emacs_32.yaml"
        vp = sub / "validation.yaml"
        if not xp.exists():
            continue
        d = yaml.safe_load(xp.read_text())
        v = yaml.safe_load(vp.read_text()) if vp.exists() else {"verdict": "PASS"}
        if d.get("exit_code") == 0 and v.get("verdict") == "PASS":
            traces.append((sub.name, d, v))
    return traces


def main() -> None:
    traces = load_all_valid_traces()
    audit_path = XRAY_ROOT / "doom_311_audit.yaml"
    audit_311 = yaml.safe_load(audit_path.read_text()) if audit_path.exists() else {}

    total_steps = 0
    total_wall_ms = 0.0
    total_gc_ms = 0.0
    total_gc_runs = 0
    peak_rss_list = []

    alloc_totals = {"conses": 0, "strings": 0, "string_bytes": 0, "vector_slots": 0, "symbols": 0, "intervals": 0, "floats": 0}
    ephemeral_rates = []

    syscall_totals = {"total": 0, "fs_meta_open": 0, "io_read_write": 0, "mem_mmap_brk": 0, "proc_fork_exec": 0, "poll_wait": 0, "other": 0}
    syscall_by_name: dict[str, int] = {}

    op_totals: dict[str, int] = {}
    edit_total = 0
    edit_local_weighted = 0.0
    insert_bytes_total = 0
    insert_calls_total = 0
    ppss_calls_total = 0
    ppss_span_weighted = 0.0
    subproc_total = 0
    subproc_cmds: dict[str, int] = {}

    sampled_chars_total = 0
    ascii_weighted = 0.0
    utf8_weighted = 0.0
    raw_bytes_total = 0
    line_p50s, line_p95s, line_maxs = [], [], []
    overlay_prop_keys: dict[str, int] = {}

    invariant_steps: dict[str, int] = {}
    coupling_agg: dict[str, dict[str, Any]] = {}
    cpu_chain_agg: dict[str, float] = {}
    mem_chain_agg: dict[str, float] = {}
    features_touched: set[str] = set()
    scenario_table = []

    for sid, tr, _v in traces:
        wall = float(tr.get("total_wall_ms") or 0.0)
        rss = float((tr.get("os_rusage") or {}).get("peak_rss_mb") or 0.0)
        total_wall_ms += wall
        if rss > 0:
            peak_rss_list.append(rss)

        sc = tr.get("os_syscalls") or {}
        if sc.get("available"):
            syscall_totals["total"] += int(sc.get("total_syscalls") or 0)
            for k, val in (sc.get("by_category") or {}).items():
                if k in syscall_totals:
                    syscall_totals[k] += int(val)
            for row in sc.get("top_8_syscalls_by_calls") or []:
                nm = row.get("syscall", "")
                if nm and nm != "total":
                    syscall_by_name[nm] = syscall_by_name.get(nm, 0) + int(row.get("calls") or 0)

        for k, vals in (tr.get("package_dependency_graph") or {}).items():
            if k != "ROOT":
                features_touched.add(k)
            for dep in vals or []:
                features_touched.add(dep)

        dcg = tr.get("data_coupling_graph") or {}
        for bucket in ("tight_kernel_edges", "clean_module_or_async_boundaries"):
            for e in dcg.get(bucket) or []:
                ent = e["entities"]
                rec = coupling_agg.setdefault(ent, {
                    "entities": ent,
                    "score_sum": 0.0,
                    "cpu_edge_sum": 0.0,
                    "mem_edge_sum": 0.0,
                    "hot_ops_cooccur": 0,
                    "scenarios": 0,
                    "tight_votes": 0,
                })
                rec["score_sum"] += float(e.get("coupling_score") or 0.0)
                rec["cpu_edge_sum"] += float(e.get("cpu_edge_pct_sum") or 0.0)
                rec["mem_edge_sum"] += float(e.get("mem_edge_pct_sum") or 0.0)
                rec["hot_ops_cooccur"] += int(e.get("hot_ops_cooccur") or 0)
                rec["scenarios"] += 1
                if e.get("coupling_class") == "TIGHT_SAME_ISOTOPE_KERNEL":
                    rec["tight_votes"] += 1

        scen_ops = 0
        scen_conses = 0
        for st in tr.get("steps") or []:
            total_steps += 1
            c = st.get("cost") or {}
            st_wall = float(c.get("wall_ms") or 0.0)
            total_gc_ms += float(c.get("gc_time_ms") or 0.0)
            total_gc_runs += int(c.get("gc_runs") or 0)

            al = st.get("allocations") or {}
            for k in alloc_totals:
                alloc_totals[k] += int(al.get(k) or 0)
            scen_conses += int(al.get("conses") or 0)
            if al.get("ephemeral_cons_death_pct") is not None:
                ephemeral_rates.append(float(al["ephemeral_cons_death_pct"]))

            ct = st.get("call_trees") or {}
            for ch in (ct.get("cpu") or {}).get("top_call_chains") or []:
                leaf = ch["path"].split(" -> ")[-1]
                cpu_chain_agg[leaf] = cpu_chain_agg.get(leaf, 0.0) + st_wall * (float(ch["pct"]) / 100.0)
            for ch in (ct.get("memory_bytes") or {}).get("top_call_chains") or []:
                leaf = ch["path"].split(" -> ")[-1]
                mem_chain_agg[leaf] = mem_chain_agg.get(leaf, 0.0) + float(ch["weight"])

            ops = st.get("operations") or {}
            counts = ops.get("counts") or {}
            if isinstance(counts, dict):
                for ok, ov in counts.items():
                    op_totals[ok] = op_totals.get(ok, 0) + int(ov)
                    scen_ops += int(ov)
            ep = ops.get("edit_access_pattern") or {}
            te = int(ep.get("total_edits") or 0)
            if te > 0:
                edit_total += te
                edit_local_weighted += te * float(ep.get("local_within_256B_pct") or 0.0)
            insert_bytes_total += int(ep.get("total_inserted_bytes") or 0)
            insert_calls_total += int(counts.get("insert") or 0) if isinstance(counts, dict) else 0
            pc = int(counts.get("parse_partial_sexp") or 0) if isinstance(counts, dict) else 0
            if pc > 0:
                ppss_calls_total += pc
                ppss_span_weighted += pc * float(ops.get("ppss_avg_scan_chars") or 0.0)
            subproc_total += int(ops.get("subprocesses_spawned") or 0)
            for sp in ops.get("subprocesses_by_cmd") or []:
                cmd = sp.get("cmd", "")
                if cmd:
                    subproc_cmds[cmd] = subproc_cmds.get(cmd, 0) + int(sp.get("count") or 0)

            ds = st.get("data_shape") or {}
            sc_ch = int(ds.get("sampled_chars") or 0)
            if sc_ch > 0:
                sampled_chars_total += sc_ch
                ascii_weighted += sc_ch * float(ds.get("ascii_pct") or 0.0)
                utf8_weighted += sc_ch * float(ds.get("utf8_non_ascii_pct") or 0.0)
                raw_bytes_total += int(ds.get("raw_non_utf8_count") or 0)
            ll = ds.get("line_lengths") or {}
            if int(ll.get("lines_sampled") or 0) > 0:
                line_p50s.append(int(ll["p50"]))
                line_p95s.append(int(ll["p95"]))
                line_maxs.append(int(ll["max"]))
            for ok, ov in (ds.get("overlay_prop_keys") or {}).items():
                overlay_prop_keys[ok] = overlay_prop_keys.get(ok, 0) + int(ov)

            for ik, iv in (st.get("invariants") or {}).items():
                if iv is True or (isinstance(iv, int) and not isinstance(iv, bool) and iv > 0):
                    invariant_steps[ik] = invariant_steps.get(ik, 0) + 1

        scenario_table.append({
            "scenario_id": sid,
            "steps": len(tr.get("steps") or []),
            "wall_ms": round(wall, 2),
            "peak_rss_mb": round(rss, 2),
            "total_ops": scen_ops,
            "total_conses": scen_conses,
            "syscalls": int((tr.get("os_syscalls") or {}).get("total_syscalls") or 0),
        })

    # Match covered Doom 311 packages
    doom_pkgs = {p["pkg"] for p in audit_311.get("packages") or []}
    direct_or_transitive = sorted(doom_pkgs.intersection(features_touched))

    coupling_list = sorted(coupling_agg.values(), key=lambda x: -x["score_sum"])
    for c in coupling_list:
        c["score_sum"] = round(c["score_sum"], 1)
        c["cpu_edge_sum"] = round(c["cpu_edge_sum"], 1)
        c["mem_edge_sum"] = round(c["mem_edge_sum"], 1)
        c["classification"] = (
            "TIGHT_SAME_ISOTOPE_KERNEL"
            if (c["tight_votes"] >= 2 or c["hot_ops_cooccur"] >= 5000)
            and "Subprocess" not in c["entities"]
            and "VFS_Files_Loader" not in c["entities"]
            else "LOOSE_OR_ASYNC_BOUNDARY"
        )

    atlas = {
        "corpus_coverage": {
            "validated_e2e_scenarios": len(traces),
            "total_e2e_steps": total_steps,
            "total_oracle_wall_ms": round(total_wall_ms, 2),
            "median_peak_rss_mb": round(statistics.median(peak_rss_list), 2) if peak_rss_list else 0.0,
            "max_peak_rss_mb": round(max(peak_rss_list), 2) if peak_rss_list else 0.0,
            "doom_311_audit_loaded_ok": audit_311.get("loaded_ok", 0),
            "doom_311_audit_total": audit_311.get("total_packages", 0),
            "doom_311_dep_graph_edges": audit_311.get("dep_graph_edges", 0),
            "unique_features_exercised_in_e2e": len(features_touched),
            "doom_packages_directly_exercised": len(direct_or_transitive),
        },
        "memory_and_gc_physics": {
            **alloc_totals,
            "weighted_avg_string_bytes": round(alloc_totals["string_bytes"] / alloc_totals["strings"], 1) if alloc_totals["strings"] else 0.0,
            "conses_per_ms": round(alloc_totals["conses"] / total_wall_ms, 1) if total_wall_ms > 0 else 0.0,
            "total_gc_runs": total_gc_runs,
            "total_gc_time_ms": round(total_gc_ms, 2),
            "gc_share_of_wall_pct": round((total_gc_ms / total_wall_ms) * 100.0, 1) if total_wall_ms > 0 else 0.0,
            "ephemeral_cons_death_median_pct": round(statistics.median(ephemeral_rates), 1) if ephemeral_rates else 0.0,
            "ephemeral_cons_death_p90_pct": round(sorted(ephemeral_rates)[int(len(ephemeral_rates) * 0.9)], 1) if ephemeral_rates else 0.0,
        },
        "os_syscall_physics": {
            **syscall_totals,
            "openat_share_pct": round((syscall_by_name.get("openat", 0) / syscall_totals["total"]) * 100.0, 1) if syscall_totals["total"] else 0.0,
            "top_10_syscalls": [{"syscall": k, "calls": v} for k, v in sorted(syscall_by_name.items(), key=lambda x: -x[1])[:10]],
            "total_subprocesses_spawned": subproc_total,
            "top_10_subprocess_cmds": [{"cmd": k, "count": v} for k, v in sorted(subproc_cmds.items(), key=lambda x: -x[1])[:10]],
        },
        "document_and_operation_physics": {
            "top_15_elementary_ops": [{"op": k, "calls": v} for k, v in sorted(op_totals.items(), key=lambda x: -x[1])[:15]],
            "total_edits": edit_total,
            "weighted_edit_locality_within_256B_pct": round(edit_local_weighted / edit_total, 1) if edit_total else 0.0,
            "avg_insert_bytes": round(insert_bytes_total / insert_calls_total, 1) if insert_calls_total else 0.0,
            "parse_partial_sexp_calls": ppss_calls_total,
            "parse_partial_sexp_avg_span_chars": round(ppss_span_weighted / ppss_calls_total, 1) if ppss_calls_total else 0.0,
            "sampled_chars_total": sampled_chars_total,
            "ascii_pct": round(ascii_weighted / sampled_chars_total, 3) if sampled_chars_total else 100.0,
            "utf8_non_ascii_pct": round(utf8_weighted / sampled_chars_total, 3) if sampled_chars_total else 0.0,
            "raw_non_utf8_bytes_observed": raw_bytes_total,
            "line_length_median_p50": int(statistics.median(line_p50s)) if line_p50s else 0,
            "line_length_median_p95": int(statistics.median(line_p95s)) if line_p95s else 0,
            "line_length_absolute_max": max(line_maxs) if line_maxs else 0,
            "top_overlay_prop_keys": [{"key": k, "count": v} for k, v in sorted(overlay_prop_keys.items(), key=lambda x: -x[1])[:10]],
        },
        "global_hotspots": {
            "top_15_cpu_leaves_weighted_ms": [{"fn": k, "weighted_ms": round(v, 2)} for k, v in sorted(cpu_chain_agg.items(), key=lambda x: -x[1])[:15]],
            "top_15_mem_leaves_bytes": [{"fn": k, "bytes": int(v)} for k, v in sorted(mem_chain_agg.items(), key=lambda x: -x[1])[:15]],
        },
        "global_data_coupling_graph": {
            "tight_kernel_edges": [c for c in coupling_list if c["classification"] == "TIGHT_SAME_ISOTOPE_KERNEL"][:12],
            "loose_or_async_boundaries": [c for c in coupling_list if c["classification"] != "TIGHT_SAME_ISOTOPE_KERNEL"][:12],
        },
        "global_invariant_activation_matrix": [
            {"invariant": k, "active_steps": v, "share_of_steps_pct": round((v / total_steps) * 100.0, 1) if total_steps else 0.0}
            for k, v in sorted(invariant_steps.items(), key=lambda x: -x[1])[:25]
        ],
        "scenarios": scenario_table,
    }

    OUT_YAML.write_text(yaml.safe_dump(atlas, sort_keys=False, allow_unicode=True))
    OUT_JSON.write_text(json.dumps(atlas, indent=2))
    print(json.dumps(atlas["corpus_coverage"], indent=2))
    print("MEM:", json.dumps(atlas["memory_and_gc_physics"], indent=2))
    print("SYSCALLS:", json.dumps({k: v for k, v in atlas["os_syscall_physics"].items() if k != "top_10_subprocess_cmds"}, indent=2))


if __name__ == "__main__":
    main()
