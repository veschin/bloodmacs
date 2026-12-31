#!/usr/bin/env python3
"""PoC-H2: Static & Live Subr Forensics (Active vs Shadowed Stubs, Duplicates, Arity & C-Source Traceability).

Resolves exact registration order from core/runtime/obarray.blood + core/host.blood:register_all
so shadowed dead stubs are strictly separated from ACTIVE live stubs.
"""

from __future__ import annotations

import collections
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
BM_BIN = ROOT / "artifacts/tools/bloodmacs"
ORACLE_BIN = ROOT / "artifacts/oracle/install/bin/emacs"
EMACS_SRC = ROOT / "emacs/src"

# Exact runtime registration order verified from core/runtime/gc.blood:247-252 + core/host.blood:1323-1347
REG_MODULE_ORDER = [
    "core/runtime/eval.blood",
    "core/runtime/subr_data.blood",
    "core/runtime/subr_arith.blood",
    "core/runtime/subr_fns.blood",
    "core/runtime/subr_seq.blood",
    "core/runtime/macro.blood",
    "core/runtime/load.blood",
    "core/host_editor.blood",
    "core/host_editor_buf.blood",
    "core/host_editor_edit.blood",
    "core/host_editor_search.blood",
    "core/host_os.blood",
    "core/host_ui.blood",
    "core/host_libs.blood",
    "core/host_os_ext.blood",
    "core/host_os_fileio_ext.blood",
    "core/host_os_proc_ext.blood",
    "core/host_os_coding_ext.blood",
    "core/host_libs_ext.blood",
    "core/host_tui_keymap.blood",
    "core/host_tui_keyboard.blood",
    "core/host_tui_minibuf.blood",
    "core/host_tui_window_frame.blood",
    "core/host_tui_xdisp.blood",
    "core/host_tui_term.blood",
    "core/host_ui_pgtk.blood",
    "core/host_ui_comp.blood",
    "core/host_ui_treesit_dbus.blood",
    "core/host.blood",
]


def parse_emacs_c_defuns() -> dict[str, dict[str, Any]]:
    """Extract exact DEFUN locations & raw min/max/interactive metadata from emacs/src/*.c."""
    pat = re.compile(
        r'DEFUN\s*\(\s*"([^"]+)"\s*,\s*([A-Za-z0-9_]+)\s*,\s*([A-Za-z0-9_]+)\s*,\s*([^,]+),\s*([^,]+),\s*([^,\n]+)',
        re.M,
    )
    out: dict[str, dict[str, Any]] = {}
    for cf in sorted(EMACS_SRC.glob("*.c")):
        txt = cf.read_text(errors="ignore")
        for m in pat.finditer(txt):
            name = m.group(1)
            lineno = txt.count("\n", 0, m.start()) + 1
            if name not in out:
                out[name] = {
                    "c_loc": f"emacs/src/{cf.name}:{lineno}",
                    "c_fn": m.group(2),
                    "min_raw": m.group(4).strip(),
                    "max_raw": m.group(5).strip(),
                    "int_raw": m.group(6).strip(),
                }
    return out


def parse_blood_registrations_and_stubs() -> dict[str, Any]:
    reg_re = re.compile(r'register_subr\s*\([^,]+,\s*"([^"]+)"\s*,\s*(\d+)\s*\)')
    order_rank = {p: idx for idx, p in enumerate(REG_MODULE_ORDER)}
    blood_files = sorted((ROOT / "core").rglob("*.blood"))

    # 1. Collect all registrations in execution order
    all_regs: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    id_to_names: dict[int, set[str]] = collections.defaultdict(set)
    for bf in blood_files:
        rel = str(bf.relative_to(ROOT))
        rank = order_rank.get(rel, 999)
        for lineno, line in enumerate(bf.read_text(errors="ignore").splitlines(), 1):
            for name, sid_s in reg_re.findall(line):
                sid = int(sid_s)
                id_to_names[sid].add(name)
                all_regs[name].append({
                    "subr_id": sid,
                    "file": rel,
                    "location": f"{rel}:{lineno}",
                    "order_key": (rank, lineno),
                })

    active_by_name: dict[str, dict[str, Any]] = {}
    shadowed_by_name: dict[str, list[dict[str, Any]]] = {}
    active_ids: set[int] = set()
    for name, regs in all_regs.items():
        regs.sort(key=lambda r: r["order_key"])
        winner = regs[-1]
        active_by_name[name] = winner
        active_ids.add(winner["subr_id"])
        if len(regs) > 1:
            shadowed_by_name[name] = regs[:-1]

    # 2. Index trivial constant/echo helper functions
    trivial_fns: dict[str, tuple[str, str]] = {}
    fn_start_re = re.compile(r"^\s*(?:pub|priv)\s+fn\s+([a-zA-Z0-9_]+)\s*\(")
    const_ret_re = re.compile(
        r"^(?:return\s+)?\.Ok\s*\(\s*(?:(?:core\.runtime\.value\.|runtime\.value\.)?(?:V_NIL|V_T)|(?:runtime\.value\.)?make_fixnum\(\s*-?\d+\s*\)|vm\.intern\([^)]+\)|vm\.alloc_string\([^)]+\)|args\[\d+\]|vm\.arg_stack\[[^\]]+\])\s*\)$"
    )
    arity_guard_re = re.compile(r"^if\s+(?:arg_len|argc)\b.*wrong_arity")
    for bf in blood_files:
        rel = str(bf.relative_to(ROOT))
        if not (rel.startswith("core/host") or rel.startswith("core/runtime/")):
            continue
        lines = bf.read_text(errors="ignore").splitlines()
        i = 0
        while i < len(lines):
            m = fn_start_re.match(lines[i])
            if not m:
                i += 1
                continue
            fname = m.group(1)
            start_ln = i + 1
            depth = 0
            body_lines = []
            j = i
            while j < len(lines):
                ln = lines[j]
                depth += ln.count("{") - ln.count("}")
                if j > i:
                    c = re.sub(r"//.*$", "", ln).strip()
                    if c and c not in ("{", "}"):
                        body_lines.append(c)
                j += 1
                if depth <= 0 and j > i and "{" in "".join(lines[i:j]):
                    break
                if j - i > 18:
                    break
            substantive = [l for l in body_lines if not l.startswith("let _ =") and not arity_guard_re.match(l)]
            if 1 <= len(substantive) <= 2:
                last = substantive[-1].rstrip(",")
                joined = " ".join(substantive)
                if (
                    const_ret_re.match(last)
                    and not any(k in joined for k in ("vm.host", "vm.syms", "std.sys", "abi.", "if ", "while ", "match "))
                ):
                    trivial_fns[fname] = (f"{rel}:{start_ln}", " ; ".join(substantive))
            i = max(i + 1, j)

    # 3. Scan dispatch arms and classify ACTIVE vs SHADOWED
    arm_re = re.compile(r"^\s*(\d+(?:\s*\|\s*\d+)*)\s*=>\s*(.*)$")
    trivial_arm_re = re.compile(
        r"^(?:\{\s*)?(?:return\s+)?\.Ok\s*\(\s*(?:(?:core\.runtime\.value\.|runtime\.value\.)?(?:V_NIL|V_T)|(?:runtime\.value\.)?make_fixnum\(\s*-?\d+\s*\)|vm\.intern\([^)]+\)|vm\.alloc_string\([^)]+\)|vm\.arg_stack\[[^\]]+\])\s*\)(?:\s*\})?$"
    )
    fn_call_re = re.compile(r"^([a-zA-Z0-9_.]+)\s*\(")

    # GNU Emacs 32 primitives that genuinely return a constant nil/t by specification
    # (`callint.c` `interactive` -> nil; `subr.el` `ignore` -> nil, `json-available-p` -> t).
    genuine_trivial_by_spec = frozenset({"ignore", "interactive", "json-available-p"})

    active_stubs = []
    shadowed_stubs = []
    seen_sids: set[int] = set()
    for bf in blood_files:
        rel = str(bf.relative_to(ROOT))
        if not (rel.startswith("core/host") or rel.startswith("core/runtime/")):
            continue
        lines = bf.read_text(errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            m = arm_re.match(line)
            if not m:
                continue
            ids_str, rest = m.group(1), m.group(2).strip()
            body_clean = re.sub(r"//.*$", "", rest).strip().rstrip(",")
            if body_clean == "{" and idx + 1 < len(lines):
                blk = []
                for k in range(idx + 1, min(len(lines), idx + 7)):
                    c = re.sub(r"//.*$", "", lines[k]).strip()
                    if c in ("}", "},"):
                        break
                    if c and not c.startswith("let _ =") and not arity_guard_re.match(c):
                        blk.append(c)
                if len(blk) == 1:
                    body_clean = blk[0].rstrip(",")
            kind = ""
            detail = body_clean
            if trivial_arm_re.match(body_clean):
                kind = "inline_const"
            else:
                cm = fn_call_re.match(body_clean)
                if cm:
                    callee = cm.group(1).split(".")[-1]
                    if callee in trivial_fns:
                        kind = "trivial_helper"
                        detail = f"{callee} -> {trivial_fns[callee][1]} ({trivial_fns[callee][0]})"
            if not kind:
                continue
            for tok in ids_str.split("|"):
                sid = int(tok.strip())
                if sid not in id_to_names or sid in seen_sids:
                    continue
                seen_sids.add(sid)
                names = sorted(id_to_names[sid])
                if names and all(n in genuine_trivial_by_spec for n in names):
                    continue
                is_active = any(active_by_name[n]["subr_id"] == sid for n in names)
                rec = {
                    "subr_id": sid,
                    "names": names,
                    "kind": kind,
                    "location": f"{rel}:{idx + 1}",
                    "body": detail,
                }
                if is_active:
                    active_stubs.append(rec)
                else:
                    rec["shadowed_by"] = [active_by_name[n]["location"] for n in names]
                    shadowed_stubs.append(rec)

    return {
        "total_unique_registered_names": len(active_by_name),
        "duplicate_names_count": len(shadowed_by_name),
        "duplicates_by_winner_file": dict(
            collections.Counter(active_by_name[n]["file"] for n in shadowed_by_name).most_common()
        ),
        "active_trivial_stubs_count": len(active_stubs),
        "shadowed_dead_stubs_count": len(shadowed_stubs),
        "active_trivial_stubs": sorted(active_stubs, key=lambda x: x["location"]),
        "shadowed_dead_stubs": sorted(shadowed_stubs, key=lambda x: x["location"]),
        "active_by_name": active_by_name,
        "duplicates_sample": [
            {
                "name": n,
                "active": active_by_name[n]["location"] + f" (sid {active_by_name[n]['subr_id']})",
                "shadowed": [r["location"] + f" (sid {r['subr_id']})" for r in shadowed_by_name[n]],
            }
            for n in sorted(shadowed_by_name)[:30]
        ],
    }


def query_live_arities(bin_path: pathlib.Path) -> dict[str, tuple[str, str]]:
    elisp = r"""(mapatoms (lambda (s)
      (when (and (fboundp s)
                 (subrp (symbol-function s))
                 (not (and (fboundp 'subr-native-elisp-p)
                           (subr-native-elisp-p (symbol-function s)))))
        (let* ((fn (symbol-function s))
               (ar (condition-case nil (subr-arity fn) (error 'err)))
               (ifm (condition-case nil (interactive-form fn) (error nil))))
          (princ (format "%s\t%S\t%S\n" (symbol-name s) ar ifm))))))"""
    p = subprocess.run(
        ["nice", "-n", "19", str(bin_path), "-Q", "--batch", "--eval", elisp],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
    )
    out: dict[str, tuple[str, str]] = {}
    for line in p.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            out[parts[0]] = (parts[1], parts[2])
    return out


def main() -> int:
    c_defuns = parse_emacs_c_defuns()
    static = parse_blood_registrations_and_stubs()
    ora_ar = query_live_arities(ORACLE_BIN)
    bm_ar = query_live_arities(BM_BIN)

    arity_by_file: dict[str, int] = collections.Counter()
    arity_diffs = []
    for name, (o_a, o_i) in sorted(ora_ar.items()):
        if name not in bm_ar:
            continue
        b_a, b_i = bm_ar[name]
        if o_a != b_a:
            loc = static["active_by_name"].get(name, {}).get("location", "unknown")
            f = loc.split(":")[0]
            arity_by_file[f] += 1
            arity_diffs.append({
                "name": name,
                "oracle_arity": o_a,
                "bm_arity": b_a,
                "c_loc": c_defuns.get(name, {}).get("c_loc", "unknown"),
                "bm_reg_loc": loc,
            })

    report = {
        "total_unique_bm_registered_subrs": static["total_unique_registered_names"],
        "duplicate_subr_names": static["duplicate_names_count"],
        "duplicates_by_winner_file": static["duplicates_by_winner_file"],
        "active_trivial_stubs_count": static["active_trivial_stubs_count"],
        "shadowed_dead_stubs_count": static["shadowed_dead_stubs_count"],
        "arity_mismatches_count": len(arity_diffs),
        "arity_mismatches_by_file": dict(arity_by_file.most_common()),
        "active_trivial_stubs": static["active_trivial_stubs"],
        "shadowed_dead_stubs": static["shadowed_dead_stubs"],
        "duplicates_sample": static["duplicates_sample"],
        "arity_mismatches_sample": arity_diffs[:30],
    }

    print(json.dumps({k: v for k, v in report.items() if not k.endswith("_sample") and k not in ("active_trivial_stubs", "shadowed_dead_stubs")}, indent=2))
    if len(sys.argv) > 1:
        out_p = pathlib.Path(sys.argv[1])
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2))
        print(f"Wrote full forensics report to {out_p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
