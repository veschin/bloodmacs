#!/usr/bin/env python3
"""Deterministic extractor for GNU Emacs 32.0.50 As-Is architecture digest.

Parses emacs/src/*.c (all 152 files), emacs/src/*.h (all 98 files),
emacs/lib-src/, emacs/lisp/, and artifacts/audit/v3_passports.tar.gz
with zero approximations and zero private machine paths.
"""

from __future__ import annotations

import json
import re
import subprocess
import tarfile
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifacts/audit/emacs32_arch_digest.json"
PASSPORTS_TAR = ROOT / "artifacts/audit/v3_passports.tar.gz"
ORACLE = ROOT / "artifacts/oracle/install/bin/emacs"

DEFUN_RE = re.compile(r'^\s*DEFUN\s*\(\s*"([^"]+)"', re.M)
DEFVAR_RE = re.compile(r'^\s*DEFVAR_(?:LISP|BOOL|INT|KBOARD|PER_BUFFER)\s*\(\s*"([^"]+)"', re.M)
HOOK_RE = re.compile(r'\b(V[a-z0-9_]*hook[a-z0-9_]*)\b')

PLATFORM_PREFIXES = {
    "platform_macos": ("ns", "mac"),
    "platform_windows": ("w32", "w16", "cygw32"),
    "platform_android": ("android", "sfntfont-android"),
    "platform_haiku": ("haiku",),
    "platform_msdos": ("msdos", "dosfns"),
    "platform_x11_legacy": (
        "xterm", "xfns", "xmenu", "xselect", "xsmfns", "xsettings",
        "xrdb", "xfont", "xftfont", "xgselect", "xwidget", "widget",
    ),
}

OMITTED_LINUX_ACTIVE = {
    "bignum.c", "cm.c", "doprnt.c", "dynlib.c", "emacsgtkfixed.c",
    "ftcrfont.c", "gfilenotify.c", "hbfont.c", "macros.c",
    "region-cache.c", "scroll.c", "sort.c", "systhread.c",
    "termcap.c", "terminfo.c", "tparam.c", "vm-limit.c",
}

STRUCT_TARGETS = [
    ("Lisp_Object_tag_bits", "emacs/src/lisp.h", r"enum\s+Lisp_Type\b"),
    ("pvec_type", "emacs/src/lisp.h", r"enum\s+pvec_type\b"),
    ("symbol_redirect", "emacs/src/lisp.h", r"enum\s+symbol_redirect\b"),
    ("Lisp_Symbol", "emacs/src/lisp.h", r"struct\s+Lisp_Symbol\b"),
    ("specbinding", "emacs/src/lisp.h", r"union\s+specbinding\b"),
    ("handler", "emacs/src/lisp.h", r"struct\s+handler\b"),
    ("Lisp_Bytecode", "emacs/src/bytecode.c", r"exec_byte_code\s*\("),
    ("struct_buffer", "emacs/src/buffer.h", r"^struct\s+buffer\b"),
    ("struct_buffer_text", "emacs/src/buffer.h", r"^struct\s+buffer_text\b"),
    ("struct_interval", "emacs/src/intervals.h", r"^struct\s+interval\b"),
    ("struct_itree_node", "emacs/src/itree.h", r"^struct\s+itree_node\b"),
    ("struct_it", "emacs/src/dispextern.h", r"^struct\s+it\b"),
    ("struct_glyph_matrix", "emacs/src/dispextern.h", r"^struct\s+glyph_matrix\b"),
    ("struct_window", "emacs/src/window.h", r"^struct\s+window\b"),
    ("struct_frame", "emacs/src/frame.h", r"^struct\s+frame\b"),
    ("struct_Lisp_Process", "emacs/src/process.h", r"^struct\s+Lisp_Process\b"),
    ("struct_thread_state", "emacs/src/thread.h", r"^struct\s+thread_state\b"),
    ("emacs_env_29", "emacs/src/emacs-module.in.h", r"^struct\s+emacs_env_29\b"),
]


def classify_c_file(name: str, in_v3: bool) -> str:
    if in_v3:
        return "linux_active_v3_passport"
    if name in OMITTED_LINUX_ACTIVE:
        return "linux_active_omitted_from_v3"
    if name == "kqueue.c":
        return "platform_macos_bsd"
    for cat, prefixes in PLATFORM_PREFIXES.items():
        if any(name.startswith(p) for p in prefixes):
            return cat
    return "legacy_or_aux_c"


def find_pattern_line(rel_path: str, pattern: str) -> dict[str, Any]:
    fp = ROOT / rel_path
    lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
    rx = re.compile(pattern)
    for idx, ln in enumerate(lines, 1):
        if rx.search(ln):
            return {"file": rel_path, "line": idx, "citation": f"{rel_path}:{idx}", "snippet": ln.strip()[:120]}
    return {"file": rel_path, "line": 1, "citation": f"{rel_path}:1", "snippet": "NOT_FOUND"}


def main() -> None:
    # 1. Parse V3 passports archive
    v3_files: set[str] = set()
    v3_layers: Counter[str] = Counter()
    v3_domains: dict[str, dict[str, Any]] = {}
    seam_edges: Counter[str] = Counter()
    fps_total = 0
    contracts_total = 0
    slices_total = 0
    file_to_domain: dict[str, str] = {}

    with tarfile.open(PASSPORTS_TAR) as tf:
        jsons = sorted(n for n in tf.getnames() if n.endswith(".json"))
        slices_total = len(jsons)
        for n in jsons:
            d = json.loads(tf.extractfile(n).read())
            meta = d["meta"]
            pp = d["passport"]
            dom = meta.get("domain", "UNKNOWN")
            layer = meta.get("layer", "UNKNOWN")
            v3_layers[layer] += 1
            dom_entry = v3_domains.setdefault(dom, {"slices": 0, "files": set(), "fps": 0, "contracts": 0})
            dom_entry["slices"] += 1
            for f in meta.get("files", []):
                v3_files.add(f)
                dom_entry["files"].add(f)
                file_to_domain[f] = dom
            n_fps = len(pp.get("functional_points", []))
            n_cts = len(pp.get("contracts", []))
            fps_total += n_fps
            contracts_total += n_cts
            dom_entry["fps"] += n_fps
            dom_entry["contracts"] += n_cts
            for seam in pp.get("cross_file_seams", []):
                if isinstance(seam, dict):
                    tgt = seam.get("target_file") or seam.get("target") or seam.get("file") or ""
                    if tgt:
                        seam_edges[f"{dom}->{tgt}"] += 1

    # 2. Scan ALL emacs/src/*.c, *.m (macOS Cocoa Objective-C), and *.h
    src_c_paths = sorted((ROOT / "emacs/src").glob("*.c"))
    src_m_paths = sorted((ROOT / "emacs/src").glob("*.m"))
    src_h_paths = sorted((ROOT / "emacs/src").glob("*.h"))
    lib_src_paths = sorted((ROOT / "emacs/lib-src").glob("*.c"))

    src_c_records = []
    category_counts: Counter[str] = Counter()
    platform_adapters: dict[str, list[str]] = {}
    omitted_linux_c_files: list[dict[str, Any]] = []
    c_hooks_counter: Counter[str] = Counter()
    c_hooks_locations: dict[str, str] = {}
    total_defuns = 0
    total_defvars = 0

    for p in src_c_paths:
        rel = str(p.relative_to(ROOT))
        text = p.read_text(encoding="utf-8", errors="replace")
        loc = len(text.splitlines())
        defuns = DEFUN_RE.findall(text)
        defvars = DEFVAR_RE.findall(text)
        cat = classify_c_file(p.name, in_v3=(rel in v3_files))
        category_counts[cat] += 1
        if cat.startswith("platform_"):
            platform_adapters.setdefault(cat, []).append(rel)
        if cat == "linux_active_omitted_from_v3":
            omitted_linux_c_files.append({
                "file": rel,
                "loc": loc,
                "defuns": len(defuns),
                "defvars": len(defvars),
                "sample_defuns": defuns[:6],
            })
        if cat.startswith("linux_active"):
            total_defuns += len(defuns)
            total_defvars += len(defvars)
            for idx, ln in enumerate(text.splitlines(), 1):
                for hm in HOOK_RE.finditer(ln):
                    hk = hm.group(1)
                    c_hooks_counter[hk] += 1
                    c_hooks_locations.setdefault(hk, f"{rel}:{idx}")
        src_c_records.append({
            "file": rel,
            "loc": loc,
            "category": cat,
            "domain": file_to_domain.get(rel, "unassigned"),
            "defuns": len(defuns),
            "defvars": len(defvars),
        })

    for p in src_m_paths:
        rel = str(p.relative_to(ROOT))
        platform_adapters.setdefault("platform_macos_objc", []).append(rel)

    src_h_records = []
    for p in src_h_paths:
        rel = str(p.relative_to(ROOT))
        loc = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
        src_h_records.append({"file": rel, "loc": loc, "in_v3": rel in v3_files})

    lib_src_records = []
    for p in lib_src_paths:
        rel = str(p.relative_to(ROOT))
        loc = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
        lib_src_records.append({"file": rel, "loc": loc, "in_v3": rel in v3_files})

    # 3. Scan emacs/lisp/
    lisp_el_files = list((ROOT / "emacs/lisp").rglob("*.el"))
    lisp_el_loc = sum(len(p.read_text(encoding="utf-8", errors="replace").splitlines()) for p in lisp_el_files)
    lisp_subdirs = sorted(
        p.name for p in (ROOT / "emacs/lisp").iterdir() if p.is_dir() and not p.name.startswith(".")
    )

    # 4. Structs & key symbols
    structs = {name: find_pattern_line(rel, pat) for name, rel, pat in STRUCT_TARGETS}

    # 5. Live Oracle Emacs version + C subr vs native-comp .eln subr count
    ora_ver = subprocess.check_output([str(ORACLE), "--version"], text=True).splitlines()[0].strip()
    ora_eval = subprocess.check_output(
        [
            str(ORACLE), "--batch", "-Q", "--eval",
            "(let ((c-subrs 0) (eln-subrs 0) (syms 0)) (mapatoms (lambda (s) (setq syms (1+ syms)) (when (fboundp s) (let ((f (symbol-function s))) (when (subrp f) (if (and (fboundp 'subr-native-elisp-p) (subr-native-elisp-p f)) (setq eln-subrs (1+ eln-subrs)) (setq c-subrs (1+ c-subrs)))))))) (princ (format \"%d %d %d\" c-subrs eln-subrs syms)))",
        ],
        text=True,
    ).strip().split()

    domains_out = {
        dom: {
            "slices": info["slices"],
            "files_count": len(info["files"]),
            "fps": info["fps"],
            "contracts": info["contracts"],
        }
        for dom, info in sorted(v3_domains.items())
    }

    digest = {
        "oracle_version": ora_ver,
        "oracle_live_c_subrs_batch_Q": int(ora_eval[0]),
        "oracle_live_eln_subrs_batch_Q": int(ora_eval[1]),
        "oracle_live_obarray_symbols_batch_Q": int(ora_eval[2]),
        "src_c_total": len(src_c_paths),
        "src_m_total": len(src_m_paths),
        "src_c_total_loc": sum(r["loc"] for r in src_c_records),
        "src_c_by_category": dict(category_counts),
        "src_h_total": len(src_h_paths),
        "src_h_total_loc": sum(r["loc"] for r in src_h_records),
        "lib_src_c_total": len(lib_src_paths),
        "lib_src_c_total_loc": sum(r["loc"] for r in lib_src_records),
        "lisp_el_total": len(lisp_el_files),
        "lisp_el_total_loc": lisp_el_loc,
        "lisp_top_subdirs_count": len(lisp_subdirs),
        "linux_active_c_defuns_scanned": total_defuns,
        "linux_active_c_defvars_scanned": total_defvars,
        "v3_passports_summary": {
            "slices_total": slices_total,
            "files_total": len(v3_files),
            "fps_total": fps_total,
            "contracts_total": contracts_total,
            "layers": dict(v3_layers),
        },
        "omitted_linux_c_files": omitted_linux_c_files,
        "platform_adapters": {k: sorted(v) for k, v in sorted(platform_adapters.items())},
        "domains": domains_out,
        "structs": structs,
        "c_hooks": [
            {"symbol": sym, "refs": cnt, "first_citation": c_hooks_locations[sym]}
            for sym, cnt in c_hooks_counter.most_common(40)
        ],
        "top_seams": [{"edge": k, "count": v} for k, v in seam_edges.most_common(30)],
        "src_c_inventory": src_c_records,
        "src_h_inventory": src_h_records,
        "lib_src_inventory": lib_src_records,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(digest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: src_c={digest['src_c_total']}, src_m={digest['src_m_total']}, "
          f"omitted_linux={len(omitted_linux_c_files)}, src_h={digest['src_h_total']}, "
          f"lisp_el={digest['lisp_el_total']} ({digest['lisp_el_total_loc']} LOC), "
          f"c_subrs={digest['oracle_live_c_subrs_batch_Q']}, eln_subrs={digest['oracle_live_eln_subrs_batch_Q']}")


if __name__ == "__main__":
    main()
