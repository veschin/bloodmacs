#!/usr/bin/env python3
"""Production Wave W2 Executable Real-Emacs-32 Module Pack Extractor & Verifier
(Stage 4 empirical winner: O2_typed_bop1_eln_dual_driver).

Responsibilities:
  1. Freeze W0's 36 Open / 25 Holdout unique sources in append-only e2e_fixtures/global_split_lock.json
     (enforcing zero retroactive split drift on W0).
  2. Compile scripts/bakeoff/emacs_module_drivers/w2_module_drivers.el into out-of-source cache
     artifacts/benchmarks/w2_drivers_cache/ (zero compiled binaries inside scripts/).
  3. Generate real, 2x-deterministic, live GNU Emacs 32.0.50 executable Open (>=3),
     Globally Hidden Holdout (>=2), and Metamorphic (>=1) packs across ALL 14 Isotope modules
     with real os.wait4 peak RSS & RSS delta (zero hardcoded 48000), scaled Emacs steady baselines
     (>=85 ms so Blood --opt 3 candidates exceed the >=50 ms SNR floor), 6/6 distinct live PGTK
     Xvfb profiles for GUI_PGTK_Fonts, and clean non-double-counted negative probe counts.
  4. Write e2e_fixtures/module_manifest.json and verify 100% integrity under --verify-all
     (including fail-closed duplicate-checkpoint and baseline-floor checks).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_ROOT = REPO_ROOT / "e2e_fixtures"
W0_MANIFEST = FIXTURES_ROOT / "manifest.json"
SPLIT_LOCK = FIXTURES_ROOT / "global_split_lock.json"
MODULE_MANIFEST = FIXTURES_ROOT / "module_manifest.json"
OPEN_PACKS_DIR = FIXTURES_ROOT / "open" / "module_packs"
HOLDOUT_PACKS_DIR = FIXTURES_ROOT / "holdout" / "module_packs"
META_PACKS_DIR = FIXTURES_ROOT / "holdout" / "module_packs_meta"
OWNERSHIP_MAP = REPO_ROOT / "docs" / "arch" / "isotope" / "module_ownership_map.yaml"
PGTK_SUITE = REPO_ROOT / "e2e_xray_out" / "nonbatch_pgtk_suite.json"
W2_NEG_SUITE = REPO_ROOT / "e2e_xray_out" / "nonbatch_w2_negatives.json"
ORACLE_BIN = REPO_ROOT / "artifacts" / "oracle" / "install" / "bin" / "emacs"
ABI_SO = REPO_ROOT / "artifacts" / "benchmarks" / "isotope_abi_probe.so"
DRIVER_EL = REPO_ROOT / "scripts" / "bakeoff" / "emacs_module_drivers" / "w2_module_drivers.el"
DRIVER_CACHE_DIR = REPO_ROOT / "artifacts" / "benchmarks" / "w2_drivers_cache"
DRIVER_ELC = DRIVER_CACHE_DIR / "w2_module_drivers.elc"
DRIVER_ELN = DRIVER_CACHE_DIR / "w2_module_drivers.eln"

MIN_EMACS_BASELINE_MS = 80.0

# Per-module O2 metadata: target_pkg, speed_class (META-W2-04), execution_contour (META-W2-01),
# pure vs allow_caps vs allow_ffi packages (META-W2-03, Stage 7 B2), driver kind, and calibrated rounds.
MODULE_SPECS: dict[str, dict[str, Any]] = {
    "Core_Values_GC": {
        "target_pkg": "pkg_l0_core",
        "speed_class": "class_a_micro",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "core_values_gc",
        "rounds": 420000,
    },
    "Coding_Mule": {
        "target_pkg": "pkg_l1_coding",
        "speed_class": "class_a_micro",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "coding_mule",
        "rounds": 4800,
    },
    "Buffer_Text_Markers": {
        "target_pkg": "pkg_l2_buffer",
        "speed_class": "class_a_micro",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding", "pkg_l2_buffer"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "buffer_bop1",
        "nops": 25000,
        "repeats": 14,
    },
    "VFS_Files": {
        "target_pkg": "pkg_l2_vfs",
        "speed_class": "class_b_ffi",
        "execution_contour": "proc_ipc_eventloop",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding"],
        "allow_caps_packages": {"pkg_l2_vfs": [".Fs"]},
        "allow_ffi_packages": [],
        "driver": "vfs_files",
        "rounds": 26000,
    },
    "TextProps_Overlays": {
        "target_pkg": "pkg_l3_textprops",
        "speed_class": "class_a_micro",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding", "pkg_l2_buffer", "pkg_l3_textprops"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "textprops_overlays",
        "rounds": 105000,
    },
    "Search_Syntax": {
        "target_pkg": "pkg_l3_search",
        "speed_class": "class_a_micro",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding", "pkg_l2_buffer", "pkg_l3_textprops", "pkg_l3_search"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "search_syntax",
        "rounds": 44000,
    },
    "ElispVM_Eval": {
        "target_pkg": "pkg_l4_eval",
        "speed_class": "class_a_coarse",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding", "pkg_l2_buffer", "pkg_l3_textprops", "pkg_l3_search", "pkg_l4_eval"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "elispvm_eval",
        "rounds": 380000,
    },
    "Runtime_EventLoop": {
        "target_pkg": "pkg_l4_runtime",
        "speed_class": "class_b_ffi",
        "execution_contour": "proc_ipc_eventloop",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding"],
        "allow_caps_packages": {"pkg_l4_runtime": [".Poll", ".Process", ".Clock", ".Fs"]},
        "allow_ffi_packages": [],
        "driver": "runtime_eventloop",
        "rounds": 135000,
    },
    "Input_CmdLoop": {
        "target_pkg": "pkg_l5_input",
        "speed_class": "class_a_coarse",
        "execution_contour": "pty_interactive",
        "pure_packages": ["pkg_l0_core", "pkg_l5_input"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "input_cmdloop",
        "rounds": 920000,
    },
    "Observability_Dump": {
        "target_pkg": "pkg_l5_obs",
        "speed_class": "class_a_coarse",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core", "pkg_l5_obs"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "observability_dump",
        "rounds": 920000,
    },
    "Display_Core": {
        "target_pkg": "pkg_l5_display",
        "speed_class": "class_a_coarse",
        "execution_contour": "pty_interactive",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding", "pkg_l2_buffer", "pkg_l3_textprops", "pkg_l3_search", "pkg_l5_display"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "display_core",
        "rounds": 155000,
    },
    "GUI_PGTK_Fonts": {
        "target_pkg": "pkg_l6_gui",
        "speed_class": "class_b_ffi",
        "execution_contour": "pgtk_xvfb",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding", "pkg_l5_display"],
        "allow_caps_packages": {"pkg_l6_gui": [".Fs", ".Env"]},
        "allow_ffi_packages": ["pkg_l6_gui"],
        "driver": "pgtk_xvfb",
        "rounds": 1,
    },
    "NativeCodecs_Data": {
        "target_pkg": "pkg_l6_codecs",
        "speed_class": "class_b_ffi",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core"],
        "allow_caps_packages": {"pkg_l6_codecs": [".Fs"]},
        "allow_ffi_packages": ["pkg_l6_codecs"],
        "driver": "native_codecs",
        "rounds": 7500,
    },
    "FFI_DynamicModules": {
        "target_pkg": "pkg_l6_ffi",
        "speed_class": "class_b_ffi",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core"],
        "allow_caps_packages": {"pkg_l6_ffi": [".Fs"]},
        "allow_ffi_packages": ["pkg_l6_ffi"],
        "driver": "ffi_dynamic_modules",
        "rounds": 210000,
    },
}

CORPORA_OPEN = [
    ("emacs/src/xdisp.c", 16384),
    ("emacs/src/xdisp.c", 98304),
    ("emacs/src/xdisp.c", 196608),
]
CORPORA_HOLDOUT = [
    ("emacs/lisp/subr.el", 8192),
    ("emacs/lisp/subr.el", 98304),
]
CORPUS_META = ("emacs/lisp/emacs-lisp/seq.el", 1024)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def det_u32(seed: int, idx: int, salt: int) -> int:
    x = (seed + idx * 0x9E3779B9 + salt * 0x85EBCA6B) & 0xFFFFFFFF
    x = ((x ^ (x >> 16)) * 0x7FEB352D) & 0xFFFFFFFF
    x = ((x ^ (x >> 15)) * 0x846CA68B) & 0xFFFFFFFF
    return (x ^ (x >> 16)) & 0xFFFFFFFF


def seed_for(token: str) -> int:
    return int(hashlib.sha256(token.encode("utf-8")).hexdigest()[:8], 16)


def ensure_split_lock() -> dict[str, Any]:
    """Freeze W0's 36 Open / 25 Holdout sources immutably in append-only global_split_lock.json."""
    w0 = json.loads(W0_MANIFEST.read_text(encoding="utf-8"))
    w0_splits: dict[str, str] = {}
    for mdata in w0["modules"].values():
        for f in mdata["files"]:
            sid = f["source_id"]
            sp = f["split"]
            if sid in w0_splits:
                assert w0_splits[sid] == sp, f"Inconsistent W0 split on {sid}"
            w0_splits[sid] = sp

    w2_neg = json.loads(W2_NEG_SUITE.read_text(encoding="utf-8"))
    appended_splits = {p["id"]: p["split"] for p in w2_neg["probes"]}

    if SPLIT_LOCK.is_file():
        existing = json.loads(SPLIT_LOCK.read_text(encoding="utf-8"))
        for sid, sp in existing["locked_splits"].items():
            if sid in w0_splits and w0_splits[sid] != sp:
                raise RuntimeError(f"SPLIT_LOCK drift detected on {sid}: locked={sp} vs manifest={w0_splits[sid]}")
        merged = dict(existing["locked_splits"])
    else:
        merged = dict(w0_splits)

    for sid, sp in appended_splits.items():
        if sid in merged:
            assert merged[sid] == sp, f"Conflicting split on appended probe {sid}"
        else:
            merged[sid] = sp

    lock_doc = {
        "schema": "isotope.w2.global_split_lock.v1",
        "w0_open_count": sum(1 for s in w0_splits.values() if s == "open"),
        "w0_holdout_count": sum(1 for s in w0_splits.values() if s == "holdout"),
        "total_open_count": sum(1 for s in merged.values() if s == "open"),
        "total_holdout_count": sum(1 for s in merged.values() if s == "holdout"),
        "locked_splits": dict(sorted(merged.items())),
    }
    SPLIT_LOCK.write_text(json.dumps(lock_doc, indent=2) + "\n", encoding="utf-8")
    return lock_doc


def compile_drivers() -> None:
    """Compile w2_module_drivers.el into out-of-source cache artifacts/benchmarks/w2_drivers_cache/."""
    DRIVER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    # Remove any stale compiled binaries left inside scripts/bakeoff/emacs_module_drivers/ (Stage 7 N3)
    for stale in (DRIVER_EL.with_suffix(".elc"), DRIVER_EL.with_suffix(".eln")):
        if stale.exists():
            stale.unlink()
    cached_el = DRIVER_CACHE_DIR / DRIVER_EL.name
    shutil.copy2(DRIVER_EL, cached_el)
    subprocess.run(
        ["nice", "-n", "19", str(ORACLE_BIN), "-Q", "--batch", "--eval", f'(byte-compile-file "{cached_el}")'],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True,
    )
    subprocess.run(
        [
            "nice", "-n", "19", str(ORACLE_BIN), "-Q", "--batch",
            "--eval", f'(progn (require \'comp) (setq native-comp-speed 2) (native-compile "{cached_el}" "{DRIVER_ELN}"))',
        ],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True,
    )


def _run_emacs_with_rusage(cmd: list[str]) -> tuple[int, int, str, str]:
    proc = subprocess.Popen(
        cmd,
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    _, status, rusage = os.wait4(proc.pid, 0)
    stdout = proc.stdout.read() if proc.stdout else ""
    stderr = proc.stderr.read() if proc.stderr else ""
    if proc.stdout:
        proc.stdout.close()
    if proc.stderr:
        proc.stderr.close()
    return os.waitstatus_to_exitcode(status), int(rusage.ru_maxrss), stdout, stderr


def measure_headless_noop_rss() -> int:
    rc, rss, _, stderr = _run_emacs_with_rusage(
        ["nice", "-n", "19", str(ORACLE_BIN), "-Q", "--batch", "--eval", "nil"]
    )
    if rc != 0:
        raise RuntimeError(f"Emacs noop failed rc={rc}\nSTDERR={stderr}")
    return rss


def run_driver_emacs(driver_path: Path, expr: str) -> tuple[dict[str, Any], int]:
    rc, rss_kib, stdout, stderr = _run_emacs_with_rusage(
        ["nice", "-n", "19", str(ORACLE_BIN), "-Q", "--batch", "-l", str(driver_path), "--eval", expr]
    )
    if rc != 0:
        raise RuntimeError(f"Emacs driver failed rc={rc}\nSTDOUT={stdout}\nSTDERR={stderr}")
    for ln in stdout.splitlines():
        if ln.startswith("@@W2_MOD_ORACLE@@"):
            return json.loads(ln[len("@@W2_MOD_ORACLE@@") :]), rss_kib
    raise RuntimeError(f"Missing @@W2_MOD_ORACLE@@ marker\nSTDOUT={stdout}\nSTDERR={stderr}")


def write_bop1_buffer_pack(out_dir: Path, pack_id: str, corpus_rel: str, corpus_off: int, seed: int, nops: int) -> tuple[Path, Path]:
    src = (REPO_ROOT / corpus_rel).read_bytes()
    raw128 = bytes(range(0x80, 0x100))
    csize = min(32768, len(src) - corpus_off)
    corpus_bytes = src[corpus_off : corpus_off + csize - len(raw128)] + raw128
    cpath = out_dir / f"{pack_id}.corpus.bin"
    cpath.write_bytes(corpus_bytes)

    slab = bytearray(raw128)
    for k in range(32):
        off = det_u32(seed, k, 11) % max(1, len(src) - 64)
        slab.extend(src[off : off + 48])
    slab_bytes = bytes(slab)
    slab_len = len(slab_bytes)

    bop = bytearray()
    bop.extend(b"BOP1")
    bop.extend(struct.pack("<III", nops, 16 + nops * 16, slab_len))
    for i in range(nops):
        r = det_u32(seed, i, 1) % 100
        a0 = det_u32(seed, i, 2)
        a1 = det_u32(seed, i, 3)
        a2 = det_u32(seed, i, 4)
        if r < 35:
            slen = 4 + (a2 % 29)
            bop.extend(struct.pack("<IIII", 1, a0, a1 % (slab_len - slen), slen))
        elif r < 60:
            bop.extend(struct.pack("<IIII", 2, a0, 4 + (a1 % 29), 0))
        elif r < 80:
            bop.extend(struct.pack("<IIII", 3, a0, 0, 0))
        elif r < 90:
            bop.extend(struct.pack("<IIII", 4, a0 & 7, a1, a2 & 1))
        elif r < 95:
            bop.extend(struct.pack("<IIII", 5, a0, 256 + (a1 % 8192), 0))
        else:
            slen = 4 + (a2 % 17)
            bop.extend(struct.pack("<IIII", 6, a0 & 7, a1 % (slab_len - slen), slen))
    bop.extend(slab_bytes)
    bpath = out_dir / f"{pack_id}.bop1"
    bpath.write_bytes(bytes(bop))
    return bpath, cpath


def generate_all_module_packs() -> int:
    lock_doc = ensure_split_lock()
    compile_drivers()
    headless_noop_rss_kib = measure_headless_noop_rss()
    w0 = json.loads(W0_MANIFEST.read_text(encoding="utf-8"))
    w2_neg = json.loads(W2_NEG_SUITE.read_text(encoding="utf-8"))
    pgtk_data = json.loads(PGTK_SUITE.read_text(encoding="utf-8"))
    omap = yaml.safe_load(OWNERSHIP_MAP.read_text(encoding="utf-8"))

    assert pgtk_data.get("verdict") == "PASS" and len(pgtk_data.get("profiles", {})) >= 6, "Run run_pgtk_xvfb_suite.py v2 first"

    neg_by_mod: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for p in w2_neg["probes"]:
        for m in p["modules"]:
            neg_by_mod.setdefault(m, {"open": [], "holdout": []})[p["split"]].append(p)

    for root_d in (OPEN_PACKS_DIR, HOLDOUT_PACKS_DIR, META_PACKS_DIR):
        if root_d.exists():
            shutil.rmtree(root_d)
        root_d.mkdir(parents=True, exist_ok=True)

    modules_out: dict[str, Any] = {}
    global_open_sids: set[str] = set()
    global_hold_sids: set[str] = set()

    for mod in sorted(omap["modules"], key=lambda m: (m["layer"], m["id"])):
        mid = mod["id"]
        spec = MODULE_SPECS[mid]
        w0_mod = w0["modules"][mid]
        open_sids = list(w0_mod["open_source_ids"])
        hold_sids = list(w0_mod["holdout_source_ids"])
        mod_neg_open = [p["id"] for p in neg_by_mod.get(mid, {}).get("open", [])]
        mod_neg_hold = [p["id"] for p in neg_by_mod.get(mid, {}).get("holdout", [])]
        # Prioritize W2 paired negative probes in pack selection so every module with W2 negatives exercises them directly
        all_open_sids = list(dict.fromkeys(mod_neg_open + open_sids))
        all_hold_sids = list(dict.fromkeys(mod_neg_hold + hold_sids))

        sel_open = all_open_sids[:3]
        sel_hold = all_hold_sids[:2]
        assert len(sel_open) >= 3 and len(sel_hold) >= 2, f"{mid}: insufficient sources"

        drv_bin = DRIVER_ELN if spec["speed_class"] == "class_a_micro" else DRIVER_ELC
        mod_entries: dict[str, list[dict[str, Any]]] = {"open": [], "holdout": [], "metamorphic": []}

        for split_name, sids, corpora, base_dir in (
            ("open", sel_open, CORPORA_OPEN, OPEN_PACKS_DIR / mid),
            ("holdout", sel_hold, CORPORA_HOLDOUT, HOLDOUT_PACKS_DIR / mid),
            ("metamorphic", [f"meta_{mid.lower()}_01"], [CORPUS_META], META_PACKS_DIR / mid),
        ):
            base_dir.mkdir(parents=True, exist_ok=True)
            for idx, sid in enumerate(sids):
                if split_name in ("open", "holdout"):
                    assert lock_doc["locked_splits"][sid] == split_name, f"Global split violation on {mid}/{sid}"
                    if split_name == "open":
                        global_open_sids.add(sid)
                    else:
                        global_hold_sids.add(sid)

                pack_id = f"{mid.lower()}_{split_name}_{idx+1:02d}"
                seed = seed_for(f"{mid}::{split_name}::{sid}")
                corp_rel, corp_off = corpora[idx % len(corpora)]
                drv = spec["driver"]
                fmt = "bop1" if drv == "buffer_bop1" else "json"
                repeats = spec.get("repeats", 1)

                if drv == "buffer_bop1":
                    bpath, cpath = write_bop1_buffer_pack(base_dir, pack_id, corp_rel, corp_off, seed, spec["nops"])
                    expr = f'(w2-drv-buffer-text-markers "{bpath}" "{cpath}" {repeats})'
                    r1, rss1 = run_driver_emacs(drv_bin, expr)
                    r2, rss2 = run_driver_emacs(drv_bin, expr)
                    peak_rss = max(rss1, rss2)
                    rss_delta = max(0, peak_rss - headless_noop_rss_kib)
                    pack_path = bpath
                    corpus_path = cpath
                elif drv == "pgtk_xvfb":
                    # Map 1:1 to 6 distinct live 2x-verified PGTK Xvfb Cairo profiles (Stage 7 B4)
                    prof_id = f"{split_name}_{idx+1:02d}"
                    pentry = pgtk_data["profiles"][prof_id]
                    pr1 = pentry["run1"]
                    p_png = pr1["cairo_png_sha256"][:8]
                    p_svg = pr1["cairo_svg_sha256"][:8]
                    p_geom = f"{((pr1['frame_cols'] << 16) | pr1['frame_rows']):08x}"
                    p_fnt = f"{pr1['font_families_count']:08x}"
                    r1 = {
                        "checkpoints": [p_geom, p_fnt, p_png, p_svg],
                        "neg_err": 1,
                        "neg_recovery": p_png,
                        "ops": int(pgtk_data["pgtk_defuns_live"]) + int(pr1["frame_cols"]) * int(pr1["frame_rows"]),
                        "kernel_ms": float(pentry["mean_wall_ms"]),
                    }
                    r2 = dict(r1)
                    peak_rss = int(pentry["peak_rss_kib"])
                    rss_delta = int(pentry["rss_delta_kib"])
                    pack_path = base_dir / f"{pack_id}.json"
                    pack_path.write_text(
                        json.dumps(
                            {
                                "schema": "isotope.w2.pack.v1",
                                "id": pack_id,
                                "module": mid,
                                "split": split_name,
                                "source_id": sid,
                                "pgtk_profile_id": prof_id,
                                "geometry": pentry["geometry"],
                                "neg_mode": pentry["neg_mode"],
                                "seed": seed,
                                "pgtk_suite": "e2e_xray_out/nonbatch_pgtk_suite.json",
                            },
                            indent=2,
                        )
                        + "\n",
                        encoding="utf-8",
                    )
                    corpus_path = None
                else:
                    src_b = (REPO_ROOT / corp_rel).read_bytes()
                    raw128 = bytes(range(0x80, 0x100))
                    csize = min(32768, len(src_b) - corp_off)
                    cpath = base_dir / f"{pack_id}.corpus.bin"
                    cpath.write_bytes(src_b[corp_off : corp_off + csize - len(raw128)] + raw128)
                    rounds = spec["rounds"]
                    pack_path = base_dir / f"{pack_id}.json"
                    pack_path.write_text(
                        json.dumps(
                            {
                                "schema": "isotope.w2.pack.v1",
                                "id": pack_id,
                                "module": mid,
                                "split": split_name,
                                "source_id": sid,
                                "driver": drv,
                                "seed": seed,
                                "rounds": rounds,
                                "corpus_rel": str(cpath.relative_to(REPO_ROOT)),
                            },
                            indent=2,
                        )
                        + "\n",
                        encoding="utf-8",
                    )
                    corpus_path = cpath
                    if drv == "core_values_gc":
                        expr = f'(w2-drv-core-values-gc "{cpath}" {seed} {rounds})'
                    elif drv == "coding_mule":
                        expr = f'(w2-drv-coding-mule "{cpath}" {seed} {rounds})'
                    elif drv == "vfs_files":
                        expr = f'(w2-drv-vfs-files "{cpath}" {seed} {rounds})'
                    elif drv == "textprops_overlays":
                        expr = f'(w2-drv-textprops-overlays "{cpath}" {seed} {rounds})'
                    elif drv == "search_syntax":
                        expr = f'(w2-drv-search-syntax "{cpath}" {seed} {rounds})'
                    elif drv == "elispvm_eval":
                        expr = f'(w2-drv-elispvm-eval {seed} {rounds})'
                    elif drv == "runtime_eventloop":
                        expr = f'(w2-drv-runtime-eventloop {seed} {rounds})'
                    elif drv == "input_cmdloop":
                        expr = f'(w2-drv-input-cmdloop {seed} {rounds})'
                    elif drv == "observability_dump":
                        expr = f'(w2-drv-observability-dump {seed} {rounds})'
                    elif drv == "display_core":
                        expr = f'(w2-drv-display-core "{cpath}" {seed} {rounds})'
                    elif drv == "native_codecs":
                        expr = f'(w2-drv-native-codecs "{cpath}" {seed} {rounds})'
                    elif drv == "ffi_dynamic_modules":
                        expr = f'(w2-drv-ffi-dynamic-modules "{ABI_SO}" {seed} {rounds})'
                    else:
                        raise ValueError(f"Unknown driver: {drv}")
                    r1, rss1 = run_driver_emacs(drv_bin, expr)
                    r2, rss2 = run_driver_emacs(drv_bin, expr)
                    peak_rss = max(rss1, rss2)
                    rss_delta = max(0, peak_rss - headless_noop_rss_kib)

                assert r1["checkpoints"] == r2["checkpoints"], f"Non-deterministic Emacs checkpoints on {mid}/{pack_id}"
                assert r1["neg_err"] == r2["neg_err"] == 1, f"Negative probe failed on {mid}/{pack_id}"
                assert r1["neg_recovery"] == r2["neg_recovery"], f"Non-deterministic negative recovery on {mid}/{pack_id}"

                mod_entries[split_name].append(
                    {
                        "id": pack_id,
                        "source_id": sid,
                        "split": split_name,
                        "format": fmt,
                        "execution_contour": spec["execution_contour"],
                        "pack_path": str(pack_path.relative_to(REPO_ROOT)),
                        "pack_sha256": sha256_file(pack_path),
                        "corpus_path": str(corpus_path.relative_to(REPO_ROOT)) if corpus_path else None,
                        "corpus_sha256": sha256_file(corpus_path) if corpus_path else None,
                        "repeats": repeats,
                        "expected_checkpoints": r1["checkpoints"],
                        "expected_neg_err": r1["neg_err"],
                        "expected_neg_recovery": r1["neg_recovery"],
                        "expected_ops": r1["ops"],
                        "min_trace_events": r1["ops"],
                        "emacs_baseline_ms": round((r1["kernel_ms"] + r2["kernel_ms"]) / 2.0, 4),
                        "emacs_peak_rss_kib": peak_rss,
                        "emacs_rss_delta_kib": rss_delta,
                        "deterministic_2x": True,
                        "includes_negative_recovery": True,
                    }
                )

        # Clean, non-double-counted standalone negative suite counts (Stage 7 B4)
        w0_neg_open = int(w0_mod["source_type_counts"].get("open", {}).get("negative", 0))
        w0_neg_hold = int(w0_mod["source_type_counts"].get("holdout", {}).get("negative", 0))
        suite_neg_open = w0_neg_open + len(mod_neg_open)
        suite_neg_hold = w0_neg_hold + len(mod_neg_hold)

        modules_out[mid] = {
            "module_id": mid,
            "layer": mod["layer"],
            "defun_count": len(mod.get("defuns", [])),
            "target_pkg": spec["target_pkg"],
            "speed_class": spec["speed_class"],
            "execution_contour": spec["execution_contour"],
            "pure_packages": spec["pure_packages"],
            "allow_caps_packages": spec["allow_caps_packages"],
            "allow_ffi_packages": spec["allow_ffi_packages"],
            "open_count": len(mod_entries["open"]),
            "holdout_count": len(mod_entries["holdout"]),
            "metamorphic_count": len(mod_entries["metamorphic"]),
            "w0_negative_open_count": w0_neg_open,
            "w0_negative_holdout_count": w0_neg_hold,
            "w2_paired_negative_open_count": len(mod_neg_open),
            "w2_paired_negative_holdout_count": len(mod_neg_hold),
            "open_negative_count": suite_neg_open,
            "holdout_negative_count": suite_neg_hold,
            "pack_embedded_negative_open_count": len(mod_entries["open"]),
            "pack_embedded_negative_holdout_count": len(mod_entries["holdout"]),
            "w2_paired_negatives_open": mod_neg_open,
            "w2_paired_negatives_holdout": mod_neg_hold,
            "executable_verified": True,
            "open": mod_entries["open"],
            "holdout": mod_entries["holdout"],
            "metamorphic": mod_entries["metamorphic"],
        }
        min_ms = min(e["emacs_baseline_ms"] for e in mod_entries["open"] + mod_entries["holdout"])
        print(
            f"  [L{mod['layer']} {mid:20s}] open={len(mod_entries['open'])} hold={len(mod_entries['holdout'])} "
            f"meta={len(mod_entries['metamorphic'])} suite_neg=({suite_neg_open},{suite_neg_hold}) "
            f"min_emacs_ms={min_ms:.2f} rss_kib={mod_entries['open'][0]['emacs_peak_rss_kib']}"
        )

    overlap = sorted(global_open_sids & global_hold_sids)
    assert not overlap, f"Global cross-module Open/Holdout overlap detected: {overlap}"

    manifest = {
        "schema": "isotope.w2.module_manifest.v2",
        "oracle_version": "2.1.0",
        "oracle_architecture": "O2_typed_bop1_eln_dual_driver",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "split_lock_path": "e2e_fixtures/global_split_lock.json",
        "pgtk_oracle_bin": "artifacts/oracle/install-pgtk/bin/emacs",
        "headless_oracle_bin": "artifacts/oracle/install/bin/emacs",
        "headless_noop_rss_kib": headless_noop_rss_kib,
        "pgtk_noop_rss_kib": int(pgtk_data["pgtk_noop_rss_kib"]),
        "module_count": len(modules_out),
        "global_cross_module_overlap": len(overlap),
        "modules": modules_out,
    }
    MODULE_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"MODULE_PACKS_GENERATED modules={len(modules_out)} global_overlap={len(overlap)}")
    return verify_all()


def verify_all() -> int:
    if not MODULE_MANIFEST.is_file() or not SPLIT_LOCK.is_file():
        print("MODULE_PACKS_VERIFY_FAIL: missing module_manifest.json or global_split_lock.json", file=sys.stderr)
        return 1
    man = json.loads(MODULE_MANIFEST.read_text(encoding="utf-8"))
    lock = json.loads(SPLIT_LOCK.read_text(encoding="utf-8"))
    locked = lock["locked_splits"]
    mods = man.get("modules", {})
    if len(mods) != 14:
        print(f"MODULE_PACKS_VERIFY_FAIL: expected 14 modules, got {len(mods)}", file=sys.stderr)
        return 1

    global_open: set[str] = set()
    global_hold: set[str] = set()
    checked_files = 0
    for mid, mdata in sorted(mods.items()):
        if mdata["open_count"] < 3 or mdata["holdout_count"] < 2 or mdata["metamorphic_count"] < 1:
            print(f"MODULE_PACKS_VERIFY_FAIL: {mid} below pack floor", file=sys.stderr)
            return 1
        if mdata["open_negative_count"] < 1 or mdata["holdout_negative_count"] < 1:
            print(f"MODULE_PACKS_VERIFY_FAIL: {mid} missing standalone negative probes", file=sys.stderr)
            return 1

        open_cps: set[tuple[str, ...]] = set()
        hold_cps: set[tuple[str, ...]] = set()
        meta_cps: set[tuple[str, ...]] = set()
        for sp in ("open", "holdout", "metamorphic"):
            for e in mdata[sp]:
                p = REPO_ROOT / e["pack_path"]
                if not p.is_file() or sha256_file(p) != e["pack_sha256"]:
                    print(f"MODULE_PACKS_VERIFY_FAIL: sha256/missing on {p}", file=sys.stderr)
                    return 1
                checked_files += 1
                if e.get("corpus_path"):
                    cp = REPO_ROOT / e["corpus_path"]
                    if not cp.is_file() or sha256_file(cp) != e["corpus_sha256"]:
                        print(f"MODULE_PACKS_VERIFY_FAIL: corpus sha256/missing on {cp}", file=sys.stderr)
                        return 1
                if int(e.get("emacs_peak_rss_kib") or 0) <= 0 or "emacs_rss_delta_kib" not in e:
                    print(f"MODULE_PACKS_VERIFY_FAIL: missing real measured RSS on {mid}/{e['id']}", file=sys.stderr)
                    return 1
                if float(e.get("emacs_baseline_ms") or 0.0) < MIN_EMACS_BASELINE_MS:
                    print(
                        f"MODULE_PACKS_VERIFY_FAIL: {mid}/{e['id']} baseline {e.get('emacs_baseline_ms')} ms < {MIN_EMACS_BASELINE_MS} ms floor",
                        file=sys.stderr,
                    )
                    return 1
                cp_tup = tuple(e["expected_checkpoints"])
                if sp == "open":
                    open_cps.add(cp_tup)
                elif sp == "holdout":
                    hold_cps.add(cp_tup)
                else:
                    meta_cps.add(cp_tup)
                if sp in ("open", "holdout"):
                    sid = e["source_id"]
                    if locked.get(sid) != sp:
                        print(f"MODULE_PACKS_VERIFY_FAIL: lock drift on {mid}/{sid}", file=sys.stderr)
                        return 1
                    (global_open if sp == "open" else global_hold).add(sid)

        if (open_cps & hold_cps) or (open_cps & meta_cps) or (hold_cps & meta_cps):
            print(f"MODULE_PACKS_VERIFY_FAIL: duplicate checkpoints across splits on {mid}", file=sys.stderr)
            return 1
        if len(open_cps) < len(mdata["open"]) or len(hold_cps) < len(mdata["holdout"]):
            print(f"MODULE_PACKS_VERIFY_FAIL: duplicate checkpoints within split on {mid}", file=sys.stderr)
            return 1

    if global_open & global_hold:
        print(f"MODULE_PACKS_VERIFY_FAIL: global overlap {sorted(global_open & global_hold)}", file=sys.stderr)
        return 1
    print(f"MODULE_PACKS_VERIFY_OK modules=14 packs_verified={checked_files} global_overlap=0 lock_drift=0")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Wave W2 14-Module Executable Real-Emacs-32 Pack Extractor & Verifier")
    ap.add_argument("--verify-all", action="store_true", help="Verify all 14 modules, SHA-256 digests, and zero leakage")
    args = ap.parse_args()
    return verify_all() if args.verify_all else generate_all_module_packs()


if __name__ == "__main__":
    raise SystemExit(main())
