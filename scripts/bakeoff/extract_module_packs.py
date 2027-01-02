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
import zlib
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
        "driver": "core_values_gc_bop1",
        "repeats": 24,
    },
    "Coding_Mule": {
        "target_pkg": "pkg_l1_coding",
        "speed_class": "class_a_micro",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "coding_mule_bop1",
        "repeats": 64,
    },
    "Buffer_Text_Markers": {
        "target_pkg": "pkg_l2_buffer",
        "speed_class": "class_a_micro",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding", "pkg_l2_buffer"],
        "allow_caps_packages": {},
        "allow_ffi_packages": [],
        "driver": "buffer_bop1",
        "repeats": 48,
    },
    "VFS_Files": {
        "target_pkg": "pkg_l2_vfs",
        "speed_class": "class_b_ffi",
        "execution_contour": "proc_ipc_eventloop",
        "pure_packages": ["pkg_l0_core", "pkg_l1_coding"],
        "allow_caps_packages": {"pkg_l2_vfs": [".Fs"]},
        "allow_ffi_packages": [],
        "driver": "vfs_files_bop1",
        "repeats": 6,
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
        "driver": "native_codecs_bop1",
        "repeats": 24,
    },
    "FFI_DynamicModules": {
        "target_pkg": "pkg_l6_ffi",
        "speed_class": "class_b_ffi",
        "execution_contour": "batch_pure",
        "pure_packages": ["pkg_l0_core"],
        "allow_caps_packages": {"pkg_l6_ffi": [".Fs"]},
        "allow_ffi_packages": ["pkg_l6_ffi"],
        "driver": "ffi_dynamic_modules_bop1",
        "repeats": 12,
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
    rusage_src = REPO_ROOT / "scripts" / "bakeoff" / "rusage_exec.c"
    rusage_bin = REPO_ROOT / "artifacts" / "benchmarks" / "rusage_exec"
    if rusage_src.is_file():
        rusage_bin.parent.mkdir(parents=True, exist_ok=True)
        if (not rusage_bin.is_file()) or (rusage_src.stat().st_mtime > rusage_bin.stat().st_mtime):
            cc = shutil.which("clang") or shutil.which("gcc") or "cc"
            subprocess.run([cc, "-O2", str(rusage_src), "-o", str(rusage_bin)], stdin=subprocess.DEVNULL, check=True)
    import tempfile
    fd, mpath_s = tempfile.mkstemp(prefix="bm_emp_ru_", suffix=".txt")
    os.close(fd)
    mpath = Path(mpath_s)
    actual_cmd = [str(rusage_bin), str(mpath), *cmd] if rusage_bin.is_file() else cmd
    try:
        proc = subprocess.Popen(
            actual_cmd,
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
        rss_kib = int(rusage.ru_maxrss)
        if mpath.is_file():
            toks = mpath.read_text(encoding="utf-8").strip().split()
            if toks:
                rss_kib = int(toks[0])
        return os.waitstatus_to_exitcode(status), rss_kib, stdout, stderr
    finally:
        if mpath.exists():
            mpath.unlink()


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


def _encode_bop1(ops: list[tuple[int, int, int, int]], slab_bytes: bytes) -> bytes:
    nops = len(ops)
    bop = bytearray()
    bop.extend(b"BOP1")
    bop.extend(struct.pack("<III", nops, 16 + nops * 16, len(slab_bytes)))
    for op, a0, a1, a2 in ops:
        bop.extend(struct.pack("<IIII", op & 0xFFFFFFFF, a0 & 0xFFFFFFFF, a1 & 0xFFFFFFFF, a2 & 0xFFFFFFFF))
    bop.extend(slab_bytes)
    return bytes(bop)


def _build_core_values_gc_bop1_ops(
    profile: str,
    seed: int,
    corpus_len: int,
    sym_table: list[tuple[int, int]],
    raw_spans: list[tuple[int, int]],
    dead_noise_per_quarter: int = 0,
) -> list[tuple[int, int, int, int]]:
    """Build deterministic 4-quarter BOP1 v2 op tape + 6-op trailing neg-fault/recovery block.

    Registers layout:
      0..3   : hash tables (0=equal strong, 1=eq strong, 2=eql strong, 3=eq weak_key, 4=eq weak_val)
      5..15  : persistent surviving roots (vectors, cyclic conses, symbols, live weak keys/vals)
      16..47 : working scratch registers for ephemeral churn, bignums, floats, lists, strings
      48..55 : dead-noise scratch registers (ONLY used by metamorphic noise injection, cleared before GC!)
      56..63 : trailing negative-fault and recovery scratch registers
    """
    ops_quarters: list[list[tuple[int, int, int, int]]] = [[], [], [], []]

    def emit(q: int, op: int, a0: int, a1: int, a2: int) -> None:
        ops_quarters[q].append((op, a0, a1, a2))

    # Helper to emit preamble setting up core tables and large persistent root vectors in Quarter 0
    emit(0, 12, 0, 2, 0)  # r0 = equal strong HT
    emit(0, 12, 1, 0, 0)  # r1 = eq strong HT
    emit(0, 12, 2, 1, 0)  # r2 = eql strong HT
    emit(0, 12, 3, 0, 1)  # r3 = eq weak_key HT
    emit(0, 12, 4, 0, 2)  # r4 = eq weak_val HT
    emit(0, 1, 16, 0, 0)  # r16 = 0
    emit(0, 7, 5, 2048, 16)  # r5 = persistent surviving graph root vector[2048]
    emit(0, 7, 6, 1024, 16)  # r6 = secondary persistent weak-root vector[1024]
    # Build two structurally equal cyclic cons rings in r7 and r8
    emit(0, 1, 17, 101 + (seed & 63), 0)
    emit(0, 1, 18, 202 + ((seed >> 6) & 63), 0)
    emit(0, 11, 19, 0, 0)
    emit(0, 2, 7, 17, 19)   # r7 = (101 . nil)
    emit(0, 2, 20, 18, 7)   # r20 = (202 . r7)
    emit(0, 10, 7, 20, 1)   # setcdr r7 -> r20 (2-cycle!)
    emit(0, 2, 8, 17, 19)   # r8 = (101 . nil)
    emit(0, 2, 21, 18, 8)   # r21 = (202 . r8)
    emit(0, 10, 8, 21, 1)   # setcdr r8 -> r21 (isomorphic 2-cycle!)
    emit(0, 22, 7, 8, 2)    # equal(r7, r8) -> t (cyclic-safe!)
    emit(0, 22, 7, 8, 0)    # eq(r7, r8) -> nil
    # Intern two property symbols in r9, r10
    so0, sl0 = sym_table[0]
    so1, sl1 = sym_table[1]
    emit(0, 20, 9, so0, (sl0 << 1) | 1)
    emit(0, 20, 10, so1, (sl1 << 1) | 1)
    emit(0, 21, 17, 9, (1 << 31) | 10)  # (put r9 r10 r17)

    # Calibrated real-scale workload counts so Blood --opt 3 exceeds >=50 ms SNR floor
    # AND exercises multi-MiB live graphs, 4k-entry raw-byte hash tables, and real GC pauses!
    if profile == "open_01":
        iters_per_q = 4800
    elif profile == "open_02":
        iters_per_q = 4200
    elif profile == "open_03":
        iters_per_q = 4200
    elif profile == "holdout_01":
        iters_per_q = 4200
    elif profile == "holdout_02":
        iters_per_q = 4200
    else:  # metamorphic_01
        iters_per_q = 2600

    for q in range(4):
        for step in range(iters_per_q):
            gidx = q * iters_per_q + step
            r = det_u32(seed, gidx, 101) % 100
            v1 = det_u32(seed, gidx, 102)
            v2 = det_u32(seed, gidx, 103)
            v3 = det_u32(seed, gidx, 104)

            if profile == "open_01":
                # Heavy ephemeral churn (98% die young: short strings ~32-48B, conses, concat, equal HT) + weak_key GC
                if r < 52:
                    coff = v1 % max(1, corpus_len - 56)
                    clen = 16 + (v2 % 37)
                    emit(q, 5, 22, coff, clen)
                    ro, rl = raw_spans[v3 % len(raw_spans)]
                    emit(q, 4, 23, ro, rl)
                    emit(q, 6, 24, 22, 23)
                    emit(q, 1, 25, v1 & 0x7FFF, 0)
                    emit(q, 2, 26, 24, 25)
                    emit(q, 2, 27, 26, 22)
                    if (step & 3) == 0:
                        emit(q, 13, 0, 22, 25)  # equal HT churn (high-pressure string hashing!)
                        emit(q, 14, 0, 22, 777)
                elif r < 74:
                    # Weak-key table population: ~1/16 rooted in r5[0..255], ~15/16 unreachable garbage!
                    emit(q, 1, 28, gidx & 0xFFFF, 0)
                    emit(q, 2, 29, 28, 28)  # fresh cons key
                    emit(q, 13, 3, 29, 28)  # put into weak_key HT r3
                    if (v1 & 15) == 0:
                        emit(q, 8, 5, v2 & 255, 29)  # root in r5[0..255]
                    emit(q, 11, 29, 0, 0)
                elif r < 88:
                    # Symbol + plist + observe
                    so, sl = sym_table[v1 % len(sym_table)]
                    emit(q, 20, 30, so, (sl << 1) | (v2 & 1))
                    emit(q, 1, 31, v3 & 0xFFFF, 0)
                    emit(q, 21, 31, 30, (1 << 31) | 10)
                    emit(q, 21, 32, 30, 10)
                    emit(q, 24, 32, 0, 0)
                else:
                    # Bignum roundtrip + eq identity
                    emit(q, 1, 33, v1 & 1023, 1)  # MAX_FIX - k
                    emit(q, 1, 34, 2048 + (v2 & 1023), 0)
                    emit(q, 17, 35, 33, (0 << 8) | 34)  # promotes to bignum
                    emit(q, 17, 36, 35, (1 << 8) | 34)  # demotes back to fixnum
                    emit(q, 22, 33, 36, 0)  # eq MUST be t!
                    emit(q, 24, 35, 0, 0)
            elif profile in ("open_02", "holdout_01"):
                # Heavy persistent surviving graph (2048+ multi-node subtrees in r5 & 1024 in r6), cycles, fragmentation & weak reclaim
                if r < 40:
                    coff = v1 % max(1, corpus_len - 48)
                    emit(q, 5, 22, coff, 20 + (v2 % 28))
                    emit(q, 1, 23, gidx & 0xFFFF, 0)
                    emit(q, 2, 24, 22, 23)
                    emit(q, 2, 25, 24, 7)     # links into cyclic ring
                    emit(q, 2, 26, 25, 22)    # 3-cons + string subtree per slot!
                    emit(q, 8, 5, v1 & 2047, 26)
                    emit(q, 9, 27, 5, v2 & 2047)
                    emit(q, 24, 27, 0, 0)
                elif r < 66:
                    # Unrooted vs rooted weak_key (r3) and weak_val (r4) entries
                    emit(q, 1, 27, v1 & 0xFFFF, 0)
                    emit(q, 2, 28, 27, 27)  # fresh cons
                    emit(q, 13, 3, 28, 27)  # weak_key
                    so, sl = sym_table[v2 % len(sym_table)]
                    emit(q, 20, 29, so, (sl << 1) | 1)  # interned sym key
                    emit(q, 13, 4, 29, 28)  # weak_val
                    if (v3 & 7) == 0:
                        emit(q, 8, 6, v1 & 1023, 28)  # keep rooted in r6[0..1023]
                    emit(q, 11, 28, 0, 0)
                elif r < 82:
                    # Cyclic cons mutation (write barrier!) + cyclic equal
                    emit(q, 1, 30, v1 & 255, 0)
                    emit(q, 11, 31, 0, 0)
                    emit(q, 2, 32, 30, 31)
                    emit(q, 2, 33, 30, 32)
                    emit(q, 10, 32, 33, 1)  # cycle!
                    emit(q, 22, 32, 7, 2)   # cyclic equal
                    emit(q, 22, 7, 8, 2)    # isomorphic cycles -> t
                    emit(q, 11, 32, 0, 0)
                    emit(q, 11, 33, 0, 0)
                else:
                    # Fragmented partial drops + vector + sequence ops
                    emit(q, 7, 34, 8 + (v1 & 31), 16)
                    emit(q, 8, 34, 0, 9)
                    emit(q, 9, 35, 34, 0)
                    emit(q, 23, 36, 34, (2 << 8) | 16)  # length
                    emit(q, 24, 36, 0, 0)
                    if profile == "holdout_01" and (v2 & 3) == 0:
                        emit(q, 8, 5, v3 & 1023, 16)  # drop half of r5 -> fragmentation!
            else:
                # open_03, holdout_02, metamorphic_01: bignums, floats, raw bytes, dense equal/eql HT, lists/alists, weak_val
                if r < 24:
                    emit(q, 1, 22, v1 & 4095, 1 if (v2 & 1) == 0 else 2)
                    emit(q, 1, 23, 5000 + (v3 & 4095), 0)
                    if (v2 & 1) == 0:
                        emit(q, 17, 24, 22, (0 << 8) | 23)
                        emit(q, 17, 25, 24, (1 << 8) | 23)
                    else:
                        emit(q, 17, 24, 22, (1 << 8) | 23)
                        emit(q, 17, 25, 24, (0 << 8) | 23)
                    emit(q, 22, 22, 25, 0)
                    emit(q, 22, 24, 24, 1)
                    emit(q, 13, 2, 24, 25)  # eql HT with bignum key
                    emit(q, 14, 2, 24, 99)
                    emit(q, 24, 24, 0, 0)
                elif r < 42:
                    emit(q, 18, 26, (v1 & 0x3FF) - 512, 0)
                    emit(q, 18, 27, 0, 1)
                    emit(q, 18, 28, 0, 2)
                    emit(q, 18, 29, 0, 3)
                    emit(q, 22, 27, 28, 1)
                    emit(q, 22, 27, 28, 2)
                    emit(q, 22, 29, 29, 1)
                    emit(q, 19, 30, 26, (0 << 8) | 27)
                    emit(q, 24, 30, 0, 0)
                elif r < 72:
                    ro, rl = raw_spans[v1 % len(raw_spans)]
                    emit(q, 4, 31, ro, rl)
                    coff = v2 % max(1, corpus_len - 40)
                    emit(q, 5, 32, coff, 24)
                    emit(q, 6, 33, 31, 32)
                    emit(q, 1, 34, v3 & 0xFFFF, 0)
                    emit(q, 13, 0, 33, 34)  # dense equal HT with raw-byte string key
                    emit(q, 14, 0, 33, 555)
                    emit(q, 2, 35, 34, 31)  # fresh cons for weak_val
                    so, sl = sym_table[v1 % len(sym_table)]
                    emit(q, 20, 36, so, (sl << 1) | 1)
                    emit(q, 13, 4, 36, 35)  # weak_val HT
                    if (v2 & 7) == 0:
                        emit(q, 8, 6, v3 & 1023, 35)
                    emit(q, 11, 35, 0, 0)
                else:
                    emit(q, 11, 37, 0, 0)
                    emit(q, 1, 38, v1 & 255, 0)
                    emit(q, 1, 39, v2 & 255, 0)
                    emit(q, 2, 40, 9, 38)
                    emit(q, 2, 41, 10, 39)
                    emit(q, 2, 42, 40, 37)
                    emit(q, 2, 43, 41, 42)
                    emit(q, 23, 44, 9, (3 << 8) | 43)
                    emit(q, 23, 45, 43, (0 << 8) | 42)
                    emit(q, 23, 46, 45, (1 << 8) | 37)
                    emit(q, 23, 47, 46, (2 << 8) | 37)
                    emit(q, 24, 44, 0, 0)
                    emit(q, 24, 47, 0, 0)

        # End-of-quarter: clear all scratch regs (16..47), drop half of r6 in Q2, and run 1 GC observing both weak tables
        for sr in range(16, 48):
            emit(q, 11, sr, 0, 0)
        if q == 2:
            for idx_drop in range(512):
                emit(q, 8, 6, idx_drop, 16)
        emit(q, 16, 3, 0, 0)  # GC + observe weak_key HT count
        emit(q, 24, 4, 0, 0)  # observe weak_val HT count (already pruned by GC!)
        emit(q, 24, 0, 0, 0)  # observe equal HT count
        emit(q, 24, 7, 0, 0)  # observe cyclic cons ring
        if q == 1:
            emit(q, 15, 0, 16, 1)  # clrhash(r0) mid-run to test table reuse

        # Optional metamorphic dead-garbage injection + extra GC (strictly in regs 48..55, never mutates acc/0..47!)
        if dead_noise_per_quarter > 0:
            for d_i in range(dead_noise_per_quarter):
                coff = det_u32(seed ^ 0x5A5A, q * 10000 + d_i, 7) % max(1, corpus_len - 32)
                emit(q, 5, 48, coff, 24)
                emit(q, 1, 49, d_i & 0xFFFF, 0)
                emit(q, 2, 50, 48, 49)
                emit(q, 2, 51, 50, 48)
                if (d_i & 63) == 63:
                    for nr in range(48, 56):
                        emit(q, 11, nr, 0, 0)
                    emit(q, 16, 64, 0, 0)  # extra GC without mixing acc (a0=64 skips mix!)
            for nr in range(48, 56):
                emit(q, 11, nr, 0, 0)

    # Equalize quarter lengths with no-op OP_CLEAR_REG on unused scratch r55 so q1/q2/q3/main_end
    # align to exact quarter boundaries for both clean and metamorphic tapes!
    qlen = max(len(ql) for ql in ops_quarters)
    all_ops: list[tuple[int, int, int, int]] = []
    for ql in ops_quarters:
        while len(ql) < qlen:
            ql.append((11, 55, 0, 0))
        all_ops.extend(ql)

    # Trailing 6-op negative-fault + valid recovery block (distinct per Open/Holdout pack!)
    fault_map = {
        "open_01": 0,      # car on fixnum -> wrong-type-argument
        "open_02": 1,      # aref OOB -> args-out-of-range
        "open_03": 2,      # div by 0 -> arith-error
        "holdout_01": 3,   # aset on fixnum -> wrong-type-argument
        "holdout_02": 4,   # aset OOB -> args-out-of-range
        "metamorphic_01": 0,
    }
    fkind = fault_map[profile]
    if fkind in (0, 2, 3):
        all_ops.append((1, 56, 42, 0))            # r56 = fixnum 42
        all_ops.append((25, fkind, 56, 0))        # OP_NEG_FAULT
    else:
        all_ops.append((7, 56, 4, 16))            # r56 = vector[4]
        all_ops.append((25, fkind, 56, 99))       # OP_NEG_FAULT OOB idx 99
    # 4 valid recovery ops after fault proving zero heap corruption
    all_ops.append((1, 57, 777 + (seed & 255), 0))
    all_ops.append((2, 58, 57, 9))
    all_ops.append((13, 0, 9, 58))
    all_ops.append((14, 0, 9, 123))
    return all_ops


def write_bop1_core_values_gc_pack(
    out_dir: Path,
    pack_id: str,
    profile: str,
    corpus_rel: str,
    corpus_off: int,
    seed: int,
    dead_noise_per_quarter: int = 0,
) -> tuple[Path, Path]:
    src = (REPO_ROOT / corpus_rel).read_bytes()
    raw128 = bytes(range(0x80, 0x100))
    csize = min(32768, len(src) - corpus_off)
    corpus_bytes = src[corpus_off : corpus_off + csize - len(raw128)] + raw128
    cpath = out_dir / f"{pack_id}.corpus.bin"
    cpath.write_bytes(corpus_bytes)

    slab = bytearray()
    sym_table: list[tuple[int, int]] = []
    for k in range(64):
        sname = f"w2s_{k:03d}".encode("ascii")
        sym_table.append((len(slab), len(sname)))
        slab.extend(sname)
    raw_spans: list[tuple[int, int]] = []
    # Raw non-UTF-8 byte slices (including NUL 0x00 and 0x80..0xFF)
    raw_block = bytes([0x00, 0x80, 0xFE, 0xFF]) + raw128
    raw_base = len(slab)
    slab.extend(raw_block)
    for k in range(16):
        ro = raw_base + ((k * 7) % (len(raw_block) - 16))
        raw_spans.append((ro, 12 + (k % 5)))
    slab_bytes = bytes(slab)

    ops = _build_core_values_gc_bop1_ops(
        profile=profile,
        seed=seed,
        corpus_len=len(corpus_bytes),
        sym_table=sym_table,
        raw_spans=raw_spans,
        dead_noise_per_quarter=dead_noise_per_quarter,
    )
    bpath = out_dir / f"{pack_id}.bop1"
    bpath.write_bytes(_encode_bop1(ops, slab_bytes))
    return bpath, cpath


def write_bop1_coding_mule_pack(
    out_dir: Path,
    pack_id: str,
    profile: str,
    corpus_rel: str,
    corpus_off: int,
    seed: int,
    dead_noise_per_quarter: int = 0,
) -> tuple[Path, Path]:
    """Generate BOP1 v2 tape for L1 Coding_Mule covering MULE/raw bytes, 6 codings, char-tables, casefold, base64, L0 interop."""
    src = (REPO_ROOT / corpus_rel).read_bytes()
    raw128 = bytes(range(0x80, 0x100))
    csize = min(32768, len(src) - corpus_off)
    corpus_bytes = src[corpus_off : corpus_off + csize - len(raw128)] + raw128
    cpath = out_dir / f"{pack_id}.corpus.bin"
    cpath.write_bytes(corpus_bytes)

    slab = bytearray()

    def add_slab(data: bytes) -> tuple[int, int]:
        off = len(slab)
        slab.extend(data)
        return off, len(data)

    # Multilingual UTF-8 samples encoded via pure ASCII hex escapes (Latin-1 + Cyrillic + Greek + CJK + Emoji)
    utf8_samples_raw = [
        b"Emacs-32 cafe \xc3\xa9\xc3\xa0\xc3\xb1 \xd0\x9f\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb5\xd1\x82-\xd1\x91 \xce\x91\xce\xb2\xce\x93\xcf\x89 \xe4\xb8\xad\xe6\x96\x87\n",
        b"Line1\r\nLine2 \xc3\x89\xc3\xbc \xd0\x96\xd0\xb4\xd1\x83 \xce\x94\xce\xb5\xce\xb6\r\nLine3!\r\n",
        b"Mixed raw \x80\x81\xfe\xff valid \xc3\xa9 \xd0\xb0\xd0\xb1\xd0\xb2 \xf0\x9f\x9a\x80 end\n",
        b"ASCII fastpath function defun static const int buffer_point_marker_0123456789\n",
        b"\xd0\x90\xd0\x91\xd0\x92\xd0\xb0\xd0\xb1\xd0\xb2\xd0\x81\xd1\x91 \xce\x91\xce\x92\xce\x93\xce\xb1\xce\xb2\xce\xb3 \xc3\x80\xc3\x89\xc3\xa0\xc3\xa9",
    ]
    utf8_spans = [add_slab(s) for s in utf8_samples_raw]
    # Real UTF-16LE and UTF-16BE payloads (including BMP + surrogate pair U+1F680)
    u16_text = "Emacs32 \u00e9\u0416\u03a9\u4e2d\U0001f680 line\n"
    u16le_span = add_slab(u16_text.encode("utf-16-le"))
    u16be_span = add_slab(u16_text.encode("utf-16-be"))
    raw_span = add_slab(bytes([0x00, 0x41, 0x7F]) + raw128)
    bad_b64_span = add_slab(b"!!!not-valid-base64!!!")
    slab_bytes = bytes(slab)

    ops_q: list[list[tuple[int, int, int, int]]] = [[], [], [], []]

    def emit(q: int, op: int, a0: int, a1: int, a2: int) -> None:
        ops_q[q].append((op, a0, a1, a2))

    # Preamble: construct 3 hierarchical char-tables (ct0=root default 7, ct1 inherits ct0, ct2 inherits ct1)
    emit(0, 7, 0, 7, 255)                 # ct0 default=7
    emit(0, 8, 0 | (11 << 8), 65, 90)     # A-Z -> 11
    emit(0, 8, 0 | (22 << 8), 97, 122)    # a-z -> 22
    emit(0, 8, 0 | (33 << 8), 0x0400, 0x045F)  # Cyrillic -> 33
    emit(0, 8, 0 | (44 << 8), 0x0370, 0x03FF)  # Greek -> 44
    emit(0, 8, 0 | (55 << 8), 0x3FFF80, 0x3FFFFF)  # Emacs BYTE8 raw -> 55
    emit(0, 7, 1, 0xFFFFFFFF, 0)          # ct1 nil default, parent=ct0
    emit(0, 8, 1 | (99 << 8), 48, 57)     # digits 0-9 -> 99
    emit(0, 8, 1 | (77 << 8), 0x00C0, 0x00FF)  # Latin-1 -> 77
    emit(0, 7, 2, 0xFFFFFFFF, 1)          # ct2 nil default, parent=ct1
    emit(0, 8, 2 | (123 << 8), 0x4E00, 0x9FFF)  # CJK -> 123
    emit(0, 8, 2 | (200 << 8), 0x1F680, 0x1F680)  # Rocket emoji -> 200
    # Unused ct7 for metamorphic noise isolation
    emit(0, 7, 7, 1, 255)

    iters = 420 if profile != "metamorphic_01" else 280
    for q in range(4):
        for step in range(iters):
            gidx = q * iters + step
            r = det_u32(seed, gidx, 201) % 100
            v1 = det_u32(seed, gidx, 202)
            v2 = det_u32(seed, gidx, 203)

            if r < 24:
                # UTF-8 unix/dos decode + encode + char metrics + hash
                so, sl = utf8_spans[v1 % len(utf8_spans)]
                cs = v2 & 1  # 0=utf-8-unix, 1=utf-8-dos
                emit(q, 1, 0, so, sl)
                emit(q, 3, 1, 0, cs)
                emit(q, 10, 1, v1 & 63, 0)
                emit(q, 4, 2, 1, cs)
                emit(q, 13, 2, 64, 0)
            elif r < 44:
                # Raw 0x80..0xFF lossless round-trip + L0 CoreHeap interop
                if (v1 & 1) == 0:
                    so, sl = raw_span
                    emit(q, 1, 3, so, sl)
                else:
                    coff = v2 % max(1, len(corpus_bytes) - 256)
                    emit(q, 2, 3, coff, 256)
                emit(q, 3, 4, 3, 2)       # raw-text-unix decode
                emit(q, 10, 4, v1 & 127, 0)
                emit(q, 9, 2, 4, (16 << 16) | 7)  # lookup in ct2 (inherits BYTE8=55!)
                emit(q, 4, 5, 4, 2)       # raw-text-unix encode
                emit(q, 12, 5, v2 & 7, 0)  # L0 CoreHeap roundtrip!
            elif r < 62:
                # Unicode casefold (upcase/downcase) + char-table inheritance lookup
                so, sl = utf8_spans[v1 % len(utf8_spans)]
                emit(q, 1, 6, so, sl)
                emit(q, 3, 7, 6, 0)       # utf-8-unix
                emit(q, 5, 8, 7, v2 & 1)  # upcase or downcase
                emit(q, 9, 2, 8, (24 << 16) | 3)
                emit(q, 10, 8, v2 & 31, 0)
                emit(q, 4, 9, 8, 0)
                emit(q, 13, 9, 64, 0)
            elif r < 80:
                # Base64 encode (nowrap + wrap76) + decode over corpus & raw bytes
                coff = v1 % max(1, len(corpus_bytes) - 200)
                emit(q, 2, 10, coff, 160 + (v2 % 40))
                emit(q, 6, 11, 10, v2 & 1)  # encode nowrap or wrap76
                emit(q, 13, 11, 48, 0)
                emit(q, 6, 10, 11, 2)       # decode back
                emit(q, 13, 10, 64, 0)
            elif r < 92:
                # UTF-16LE / UTF-16BE + Latin-1 + string-as-unibyte/multibyte
                if (v1 & 1) == 0:
                    so, sl = u16le_span if (v2 & 1) == 0 else u16be_span
                    cs = 4 if (v2 & 1) == 0 else 5
                    emit(q, 1, 0, so, sl)
                    emit(q, 3, 1, 0, cs)
                    emit(q, 9, 2, 1, (12 << 16) | 1)
                    emit(q, 4, 2, 1, cs)
                    emit(q, 13, 2, 0, 0)
                else:
                    so, sl = raw_span
                    emit(q, 1, 0, so, sl)
                    emit(q, 3, 1, 0, 3)  # iso-latin-1-unix
                    emit(q, 11, 2, 1, 0)  # string-as-unibyte
                    emit(q, 11, 3, 2, 1)  # string-as-multibyte
                    emit(q, 10, 3, v2 & 63, 0)
            else:
                # Dynamic char-table range updates on ct3 (inheriting ct0) + dense lookup
                emit(q, 7, 3, 0xFFFFFFFF, 0)
                lo = 32 + (v1 % 90)
                hi = lo + (v2 % 20)
                emit(q, 8, 3 | (((v1 & 511) + 1) << 8), lo, hi)
                emit(q, 2, 0, v2 % max(1, len(corpus_bytes) - 128), 128)
                emit(q, 3, 1, 0, 0)
                emit(q, 9, 3, 1, (32 << 16) | 5)

        if dead_noise_per_quarter > 0:
            for d_i in range(dead_noise_per_quarter):
                so, sl = utf8_spans[d_i % len(utf8_spans)]
                emit(q, 1, 14, so, sl)
                emit(q, 3, 15, 14, 0)
                emit(q, 5, 14, 15, d_i & 1)
                emit(q, 8, 7 | (((d_i & 255) + 1) << 8), 65, 90)
                emit(q, 14, 14, 0, 0)
                emit(q, 14, 15, 0, 0)

    qlen = max(len(ql) for ql in ops_q)
    all_ops: list[tuple[int, int, int, int]] = []
    for ql in ops_q:
        while len(ql) < qlen:
            ql.append((14, 15, 0, 0))
        all_ops.extend(ql)

    # Trailing 5-op negative fault + recovery block
    fmap = {"open_01": 0, "open_02": 2, "open_03": 3, "holdout_01": 1, "holdout_02": 2, "metamorphic_01": 0}
    fk = fmap[profile]
    bo, bl = bad_b64_span
    all_ops.append((1, 12, bo, bl))
    all_ops.append((15, fk, 12, 0))
    # 3 valid recovery ops
    so0, sl0 = utf8_spans[seed % len(utf8_spans)]
    all_ops.append((1, 13, so0, sl0))
    all_ops.append((3, 13, 13, 0))
    all_ops.append((12, 13, 0, 0))

    bpath = out_dir / f"{pack_id}.bop1"
    bpath.write_bytes(_encode_bop1(all_ops, slab_bytes))
    return bpath, cpath


def write_bop1_native_codecs_pack(
    out_dir: Path,
    pack_id: str,
    profile: str,
    corpus_rel: str,
    corpus_off: int,
    seed: int,
    dead_noise_per_quarter: int = 0,
) -> tuple[Path, Path]:
    """Generate BOP1 v2 tape for L6 NativeCodecs_Data covering JSON, Zlib, SQLite3, LibXML2, GnuTLS SHA-256/512, Tree-Sitter C."""
    src = (REPO_ROOT / corpus_rel).read_bytes()
    raw128 = bytes(range(0x80, 0x100))
    csize = min(32768, len(src) - corpus_off)
    corpus_bytes = src[corpus_off : corpus_off + csize - len(raw128)] + raw128
    cpath = out_dir / f"{pack_id}.corpus.bin"
    cpath.write_bytes(corpus_bytes)

    slab = bytearray()

    def add_slab(data: bytes) -> tuple[int, int]:
        off = len(slab)
        slab.extend(data)
        return off, len(data)

    json_spans = [
        add_slab(f'{{"id":{100 + k},"name":"iso_item_{k}","vals":[1,2,3,4,5,6],"ok":true}}'.encode("utf-8"))
        for k in range(8)
    ]
    name_spans = [add_slab(f"codec_node_{k}".encode("ascii")) for k in range(8)]
    zlib_spans = [
        add_slab(zlib.compress(f"isotope-zlib-stream-{k}-".encode("ascii") * (6 + k)))
        for k in range(6)
    ]
    xml_spans = [
        add_slab(
            f'<root id="{k}" ver="32"><item k="a">alpha &amp; {k}</item><item k="b"><sub x="1">beta-{k}</sub></item></root>'.encode("utf-8")
        )
        for k in range(6)
    ]
    c_spans = [
        add_slab(
            f"struct pt_{k} {{ int x; int y; }};\nstatic int fn_{k}(int a, int b) {{ int s = a + b + {k}; return s * 2; }}\n".encode("ascii")
        )
        for k in range(6)
    ]
    bad_json_span = add_slab(b'{"id": 1, broken')
    bad_zlib_span = add_slab(b"\xff\x00\xab\xcd\xef\x12\x34")
    slab_bytes = bytes(slab)

    ops_q: list[list[tuple[int, int, int, int]]] = [[], [], [], []]

    def emit(q: int, op: int, a0: int, a1: int, a2: int) -> None:
        ops_q[q].append((op, a0, a1, a2))

    # Preamble: open db slot 0 (and slot 3 for metamorphic dead noise)
    emit(0, 4, 0, 0, 0)
    emit(0, 4, 3, 0, 0)

    iters = 360 if profile != "metamorphic_01" else 240
    for q in range(4):
        for step in range(iters):
            gidx = q * iters + step
            r = det_u32(seed, gidx, 301) % 100
            v1 = det_u32(seed, gidx, 302)
            v2 = det_u32(seed, gidx, 303)

            if r < 22:
                jo, jl = json_spans[v1 % len(json_spans)]
                emit(q, 1, jo, jl, v2 & 15)
                no, nl = name_spans[v2 % len(name_spans)]
                emit(q, 2, ((gidx & 4095) | ((2 + (v1 % 7)) << 16)), no, nl)
            elif r < 40:
                zo, zl = zlib_spans[v1 % len(zlib_spans)]
                emit(q, 3, zo, zl, 0)
            elif r < 62:
                no, nl = name_spans[v1 % len(name_spans)]
                ky = v2 & 63
                sc = (v1 & 1023)
                emit(q, 5, 0 | (ky << 2) | (sc << 16), no, nl)
                if (step & 3) == 0:
                    emit(q, 6, 0, 256, 0)
                else:
                    emit(q, 6, 0, ky, 1)
            elif r < 78:
                xo, xl = xml_spans[v1 % len(xml_spans)]
                emit(q, 8, xo, xl, 0)
            elif r < 92:
                is512 = v2 & 1
                if (v1 & 1) == 0:
                    coff = v1 % max(1, len(corpus_bytes) - 256)
                    emit(q, 9, 1, coff, (192 << 1) | is512)
                else:
                    jo, jl = json_spans[v1 % len(json_spans)]
                    emit(q, 9, 0, jo, (jl << 1) | is512)
            else:
                co, cl = c_spans[v1 % len(c_spans)]
                emit(q, 10, co, cl, 0)

        if dead_noise_per_quarter > 0:
            for d_i in range(dead_noise_per_quarter):
                no, nl = name_spans[d_i % len(name_spans)]
                emit(q, 5, 3 | ((d_i & 31) << 2) | (((d_i * 7) & 511) << 16), no, nl)
            emit(q, 7, 3, 0, 0)
            emit(q, 4, 3, 0, 0)

    qlen = max(len(ql) for ql in ops_q)
    all_ops: list[tuple[int, int, int, int]] = []
    for ql in ops_q:
        while len(ql) < qlen:
            ql.append((11, 0, 0, 0))
        all_ops.extend(ql)

    # Trailing 5-op negative fault + valid recovery + DB close
    fmap = {"open_01": 0, "open_02": 1, "open_03": 2, "holdout_01": 3, "holdout_02": 0, "metamorphic_01": 0}
    fk = fmap[profile]
    fo, fl = bad_zlib_span if fk == 2 else bad_json_span
    all_ops.append((12, fk, fo, fl))
    all_ops.append((6, 0, 0, 0))
    zo0, zl0 = zlib_spans[0]
    all_ops.append((3, zo0, zl0, 0))
    all_ops.append((7, 0, 0, 0))
    all_ops.append((7, 3, 0, 0))

    bpath = out_dir / f"{pack_id}.bop1"
    bpath.write_bytes(_encode_bop1(all_ops, slab_bytes))
    return bpath, cpath


def write_bop1_ffi_dynamic_modules_pack(
    out_dir: Path,
    pack_id: str,
    profile: str,
    corpus_rel: str,
    corpus_off: int,
    seed: int,
    dead_noise_per_quarter: int = 0,
) -> tuple[Path, Path]:
    """Generate BOP1 v2 tape for L6 FFI_DynamicModules exercising real compiled isotope_abi_probe.so C-ABI v32."""
    src = (REPO_ROOT / corpus_rel).read_bytes()
    # Keep corpus ASCII-clean for C-ABI string uppercase (no embedded NULs)
    cslice = bytes((b if 32 <= b <= 126 else 32) for b in src[corpus_off : corpus_off + 16384])
    cpath = out_dir / f"{pack_id}.corpus.bin"
    cpath.write_bytes(cslice)

    slab = bytearray()

    def add_slab(data: bytes) -> tuple[int, int]:
        off = len(slab)
        slab.extend(data)
        return off, len(data)

    so_span = add_slab(b"artifacts/benchmarks/isotope_abi_probe.so")
    str_spans = [
        add_slab(f"isotope-v32-cabi-payload-{k}-AbCdEfGhIjKlMnOpQrStUvWxYz".encode("ascii"))
        for k in range(12)
    ]
    err_span = add_slab(b"w2-cabi-fault")
    rec_span = add_slab(b"recovered-ok")
    slab_bytes = bytes(slab)

    ops_q: list[list[tuple[int, int, int, int]]] = [[], [], [], []]

    def emit(q: int, op: int, a0: int, a1: int, a2: int) -> None:
        ops_q[q].append((op, a0, a1, a2))

    # Preamble: load real isotope_abi_probe.so and assert ABI v32
    emit(0, 1, so_span[0], so_span[1], 0)
    emit(0, 2, 0, 0, 0)

    iters = 4500 if profile != "metamorphic_01" else 2800
    for q in range(4):
        for step in range(iters):
            gidx = q * iters + step
            r = det_u32(seed, gidx, 401) % 100
            v1 = det_u32(seed, gidx, 402)
            v2 = det_u32(seed, gidx, 403)

            if r < 48:
                if (v1 & 1) == 0:
                    so, sl = str_spans[v2 % len(str_spans)]
                    emit(q, 3, 0, so, sl)
                else:
                    coff = v2 % max(1, len(cslice) - 64)
                    emit(q, 3, 1, coff, 24 + (v1 % 32))
            elif r < 96:
                vlen = 4 + (v1 % 13)
                base = (v2 & 127) - 32
                fac = 2 + (v1 % 5)
                emit(q, 4, vlen, base & 0xFFFFFFFF, fac)
            else:
                emit(q, 2, 0, 0, 0)

        # Real user_ptr GC finalizer test once per quarter (exact d1 = count-keep, d2 = keep!)
        cnt = 8 + ((seed + q) % 9)
        keep = 2 + ((seed + q) % 5)
        emit(q, 5, cnt, keep, (q * 100 + (seed & 63)) & 0xFFFFFFFF)

        if dead_noise_per_quarter > 0:
            for d_i in range(dead_noise_per_quarter):
                so, sl = str_spans[d_i % len(str_spans)]
                emit(q, 6, so, sl, 0)

    qlen = max(len(ql) for ql in ops_q)
    all_ops: list[tuple[int, int, int, int]] = []
    for ql in ops_q:
        while len(ql) < qlen:
            ql.append((7, 0, 0, 0))
        all_ops.extend(ql)

    # Trailing 5-op negative fault + recovery block
    fmap = {"open_01": 0, "open_02": 1, "open_03": 2, "holdout_01": 3, "holdout_02": 0, "metamorphic_01": 0}
    fk = fmap[profile]
    all_ops.append((8, fk, err_span[0], err_span[1]))
    all_ops.append((2, 0, 0, 0))
    all_ops.append((3, 0, rec_span[0], rec_span[1]))
    all_ops.append((4, 4, 1, 3))
    all_ops.append((5, 4, 2, 99))

    bpath = out_dir / f"{pack_id}.bop1"
    bpath.write_bytes(_encode_bop1(all_ops, slab_bytes))
    return bpath, cpath


def write_bop1_buffer_pack(
    out_dir: Path,
    pack_id: str,
    profile: str,
    corpus_rel: str,
    corpus_off: int,
    seed: int,
    dead_noise_per_quarter: int = 0,
) -> tuple[Path, Path]:
    """Generate BOP1 v2 tape for L2 Buffer_Text_Markers covering unibyte + multibyte MULE UTF-8,
    32 dense markers (insertion-type nil/t + m==pt), narrowing, after-change hooks, 2 buffers, and L0+L1 roundtrip."""
    src = (REPO_ROOT / corpus_rel).read_bytes()
    raw128 = bytes(range(0x80, 0x100))
    # Larger corpora on open_03/holdout_01 to genuinely stress GapBuffer vs PieceTable vs Rope!
    target_sz = 131072 if profile in ("open_03", "holdout_01") else 49152
    csize = min(target_sz, max(1024, len(src) - corpus_off))
    mb_chunk = (
        b"Emacs-32 cafe \xc3\xa9\xc3\xa0\xc3\xb1 \xd0\x9f\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb5\xd1\x82 "
        b"\xce\x91\xce\xb2\xce\x93 \xe4\xb8\xad\xe6\x96\x87 \xf0\x9f\x9a\x80 raw\x80\xfe\xff\n"
    )
    corpus_bytes = src[corpus_off : corpus_off + max(256, csize - len(raw128) - len(mb_chunk) * 4)] + (mb_chunk * 4) + raw128
    cpath = out_dir / f"{pack_id}.corpus.bin"
    cpath.write_bytes(corpus_bytes)

    slab = bytearray()

    def add_slab(data: bytes) -> tuple[int, int]:
        off = len(slab)
        slab.extend(data)
        return off, len(data)

    ins_spans = [
        add_slab(b"static int emacs_buf_edit_01(void) { return 42; }\n"),
        add_slab(b"cafe \xc3\xa9\xc3\xbc \xd0\x9f\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb5\xd1\x82 \xe4\xb8\xad\xe6\x96\x87 \xf0\x9f\x9a\x80 "),
        add_slab(b"raw_bytes_\x80\x81\xfe\xff_tail_end "),
        add_slab(b"0123456789abcdef" * 8),  # 128B block insert
        add_slab(b"(defun w2-test (x y) (+ x y))\n"),
        add_slab(b"\xd0\x96\xd0\xb4\xd1\x83 \xce\x94\xce\xb5\xce\xb6 \xc3\x89\xc3\xa9 line\n" * 4),
    ]
    raw_slab_span = add_slab(raw128)
    slab_bytes = bytes(slab)

    # Profile matrix: genuinely diverse text-buffer workloads across Open + Holdout
    is_mb = 1 if profile in ("open_02", "holdout_01", "holdout_02", "metamorphic_01") else 0
    ac_hook = 1 if profile in ("open_01", "open_03", "holdout_01", "metamorphic_01") else 0

    ops_q: list[list[tuple[int, int, int, int]]] = [[], [], [], []]

    def emit(q: int, op: int, a0: int, a1: int, a2: int) -> None:
        ops_q[q].append((op, a0, a1, a2))

    # Preamble: init buf 0 (from corpus) and buf 1 (smaller from corpus, never has hooks) + 32 markers
    emit(0, 1, 0 | (is_mb << 1) | (ac_hook << 2), 1, len(corpus_bytes))
    emit(0, 1, 1 | (is_mb << 1), 1, min(8192, len(corpus_bytes)))
    for mk in range(32):
        bid = 0 if mk < 28 else 1
        emit(0, 5, mk | (bid << 8), (mk + 1) * 7919, mk & 1)

    iters = 1800 if profile != "metamorphic_01" else 1200
    for q in range(4):
        for step in range(iters):
            gidx = q * iters + step
            r = det_u32(seed, gidx, 501) % 100
            v1 = det_u32(seed, gidx, 502)
            v2 = det_u32(seed, gidx, 503)

            if profile == "open_03":
                # Random far-apart edits across 128 KiB buffer + 32 markers + hooks (stresses GapBuffer vs PieceTable/Rope!)
                if r < 34:
                    emit(q, 2, 0, v1, 0)
                    so, sl = ins_spans[v2 % len(ins_spans)]
                    emit(q, 3, 0, so, sl)
                elif r < 62:
                    emit(q, 4, 0, v1, 8 + (v2 % 96))
                elif r < 78:
                    so, sl = ins_spans[v2 % len(ins_spans)]
                    emit(q, 6, v1 % 28, so, sl)
                elif r < 88:
                    emit(q, 5, (v1 % 28) | (0 << 8), v2, (v1 >> 5) & 1)
                elif r < 94:
                    emit(q, 8, 0, v1, 0)
                else:
                    emit(q, 7, 0, v1, 512 + (v2 % 8192))
            elif profile in ("open_02", "holdout_02"):
                # Heavy multibyte position-bytes/byte-to-position + narrow + L0/L1 extraction + 2-buffer copy
                if r < 24:
                    emit(q, 2, 0, v1, 0)
                    so, sl = ins_spans[v2 % len(ins_spans)]
                    emit(q, 3, 0, so, sl)
                elif r < 42:
                    emit(q, 4, 0, v1, 6 + (v2 % 48))
                elif r < 64:
                    emit(q, 8, 0, v1, 0)
                elif r < 76:
                    so, sl = ins_spans[v2 % len(ins_spans)]
                    emit(q, 6, v1 % 28, so, sl)
                elif r < 86:
                    emit(q, 10, 0 | ((v2 & 15) << 8), v1, 24 + (v2 % 48))
                elif r < 93:
                    emit(q, 9, 0 | (1 << 8), v1, 16 + (v2 % 48))
                else:
                    emit(q, 7, 0, v1, 256 + (v2 % 4096))
            else:
                # open_01, holdout_01, metamorphic_01: mixed clustered typing, marker boundary, large blocks, hooks, L0/L1
                if r < 30:
                    if (step & 3) == 0:
                        emit(q, 2, 0, v1, 0)
                    so, sl = ins_spans[v2 % len(ins_spans)]
                    emit(q, 3, 0, so, sl)
                elif r < 52:
                    emit(q, 4, 0, v1, 8 + (v2 % 64))
                elif r < 68:
                    so, sl = raw_slab_span if (v1 & 7) == 0 else ins_spans[v2 % len(ins_spans)]
                    emit(q, 6, v1 % 28, so, min(sl, 32))
                elif r < 78:
                    emit(q, 5, (v1 % 28) | (0 << 8), v2, (v1 >> 4) & 1)
                elif r < 86:
                    emit(q, 8, 0, v1, 0)
                elif r < 92:
                    emit(q, 10, 0 | ((v2 & 15) << 8), v1, 32)
                elif r < 96:
                    if profile == "metamorphic_01":
                        emit(q, 8, 0, v1, 0)
                    else:
                        emit(q, 9, 0 | (1 << 8), v1, 24)
                else:
                    emit(q, 7, 0, v1, 256 + (v2 % 4096))

        # Hash full buffer 0 state at end of every quarter
        emit(q, 11, 0, 0, 0)

        # Metamorphic dead-buffer noise strictly on buf 1 (never mutates buf 0 or acc!)
        if dead_noise_per_quarter > 0:
            for d_i in range(dead_noise_per_quarter):
                so, sl = ins_spans[d_i % len(ins_spans)]
                emit(q, 2, 1, det_u32(seed, q * 5000 + d_i, 77), 0)
                emit(q, 3, 1, so, sl)
                emit(q, 4, 1, det_u32(seed, q * 5000 + d_i, 78), 16)
                emit(q, 6, 28 + (d_i & 3), so, min(sl, 16))

    qlen = max(len(ql) for ql in ops_q)
    all_ops: list[tuple[int, int, int, int]] = []
    for ql in ops_q:
        while len(ql) < qlen:
            ql.append((12, 0, 0, 0))
        all_ops.extend(ql)

    # Trailing 6-op negative fault + valid recovery block (4 distinct fault kinds!)
    fmap = {"open_01": 0, "open_02": 1, "open_03": 2, "holdout_01": 3, "holdout_02": 0, "metamorphic_01": 0}
    fk = fmap[profile]
    so0, sl0 = ins_spans[0]
    all_ops.append((11, 0, 0, 0))       # pre-fault hash
    all_ops.append((13, fk, 0, so0))    # OP_NEG_FAULT
    all_ops.append((3, 0, so0, min(sl0, 24)))  # valid recovery insert
    all_ops.append((4, 0, 17, 12))      # valid recovery delete
    all_ops.append((11, 0, 0, 0))       # post-recovery hash
    all_ops.append((12, 0, 0, 0))       # pad

    bpath = out_dir / f"{pack_id}.bop1"
    bpath.write_bytes(_encode_bop1(all_ops, slab_bytes))
    return bpath, cpath


def write_bop1_vfs_files_pack(
    out_dir: Path,
    pack_id: str,
    profile: str,
    corpus_rel: str,
    corpus_off: int,
    seed: int,
    dead_noise_per_quarter: int = 0,
) -> tuple[Path, Path]:
    """Generate BOP1 v2 tape for L2 VFS_Files covering Emacs 32 path algebra, multi-rule
    file-name-handler-alist + inhibit re-entry, real OS Fs stat/exists/list/read/resolve, and L0+L1 decode."""
    src = (REPO_ROOT / corpus_rel).read_bytes()
    raw128 = bytes(range(0x80, 0x100))
    csize = min(32768, len(src) - corpus_off)
    corpus_bytes = src[corpus_off : corpus_off + csize - len(raw128)] + raw128
    cpath = out_dir / f"{pack_id}.corpus.bin"
    cpath.write_bytes(corpus_bytes)

    slab = bytearray()

    def add_slab(data: bytes) -> tuple[int, int]:
        off = len(slab)
        slab.extend(data)
        return off, len(data)

    # Handler patterns (3 active matching + 8 realistic non-matching Tramp prefixes + 8 metamorphic extra)
    h_patterns = [
        (1, 0, add_slab(b"/@iso-virt/")),
        (2, 1, add_slab(b".iso-enc")),
        (3, 0, add_slab(b"/iso-tramp:")),
        (4, 0, add_slab(b"/ssh:")),
        (5, 0, add_slab(b"/sudo:")),
        (6, 0, add_slab(b"/docker:")),
        (7, 0, add_slab(b"/rsync:")),
        (8, 0, add_slab(b"/ftp:")),
        (9, 0, add_slab(b"/dav:")),
        (10, 0, add_slab(b"/adb:")),
        (11, 0, add_slab(b"/mtp:")),
    ]
    extra_meta_handlers = [
        (12 + k, 0, add_slab(f"/iso-unused-proto-{k}:".encode("ascii"))) for k in range(8)
    ]

    # Immutable read-only oracle files & dirs (never mutate across waves!)
    real_files = [
        add_slab(b"emacs/etc/HELLO"),
        add_slab(b"emacs/src/xdisp.c"),
        add_slab(b"emacs/lisp/subr.el"),
        add_slab(b"emacs/lisp/emacs-lisp/seq.el"),
    ]
    real_dirs = [
        add_slab(b"emacs/etc/charsets"),
        add_slab(b"emacs/etc/themes"),
    ]
    truename_paths = [
        add_slab(b"emacs/src/../etc/HELLO"),
        add_slab(b"emacs/lisp/./subr.el"),
        add_slab(b"emacs/etc/themes/../charsets"),
    ]
    virt_paths = [
        add_slab(b"/@iso-virt/doc/alpha.el"),
        add_slab(b"/@iso-virt/cache/item_42"),
        add_slab(b"/tmp/secret/archive.iso-enc"),
        add_slab(b"relative/payload.iso-enc"),
        add_slab(b"/iso-tramp:host:/etc/hosts"),
    ]
    algebra_paths = [
        add_slab(b"a/./b/../c/file.el"),
        add_slab(b"/a/b//c/./d/"),
        add_slab(b"/a/../../x/y"),
        add_slab(b"../../rel/z.blood"),
        add_slab(b"sub/deep/module.c"),
        add_slab(b"/x/y/.."),
        add_slab(b"."),
        add_slab(b".."),
        add_slab(b""),
        add_slab(b"bare_filename.txt"),
        add_slab(b"/"),
        add_slab(b"/usr/local/bin/emacs"),
    ]
    missing_file = add_slab(b"/nonexistent/isotope_enoent_99")
    missing_dir = add_slab(b"/nonexistent/isotope_dir_99")
    reenter_virt = add_slab(b"/@iso-virt/pass-through-probe")
    slab_bytes = bytes(slab)

    ops_q: list[list[tuple[int, int, int, int]]] = [[], [], [], []]

    def emit(q: int, op: int, a0: int, a1: int, a2: int) -> None:
        ops_q[q].append((op, a0, a1, a2))

    # Preamble: register handlers
    for hid, mk, (po, pl) in h_patterns:
        emit(0, 1, hid | (mk << 16), po, pl)
    if dead_noise_per_quarter > 0:
        for hid, mk, (po, pl) in extra_meta_handlers:
            emit(0, 1, hid | (mk << 16), po, pl)

    iters = 850 if profile != "metamorphic_01" else 560
    for q in range(4):
        for step in range(iters):
            gidx = q * iters + step
            r = det_u32(seed, gidx, 601) % 100
            v1 = det_u32(seed, gidx, 602)
            v2 = det_u32(seed, gidx, 603)

            if r < 24:
                # Emacs path algebra: expand-file-name + path parts
                po, pl = algebra_paths[v1 % len(algebra_paths)]
                emit(q, 2, v2 & 7, po, pl)
                po2, pl2 = algebra_paths[v2 % len(algebra_paths)]
                emit(q, 3, v1 & 1, po2, pl2)
            elif r < 46:
                # Real OS stat / file-attributes + file-exists-p (corpus + oracle files + missing)
                if (v1 & 3) == 0:
                    emit(q, 5, 1, 0, 0)
                    emit(q, 4, 1, 0, 0)
                elif (v1 & 3) == 3:
                    emit(q, 5, 0, missing_file[0], missing_file[1])
                    emit(q, 4, 0, missing_file[0], missing_file[1])
                else:
                    fo, fl = real_files[v2 % len(real_files)]
                    emit(q, 5, 0, fo, fl)
                    emit(q, 4, 0, fo, fl)
            elif r < 66:
                # Two-phase YieldHandler dispatch across all 3 handler families + inhibit re-entry
                vo, vl = virt_paths[v1 % len(virt_paths)]
                sub_op = v2 % 4
                if sub_op == 0:
                    emit(q, 4, 0, vo, vl)
                elif sub_op == 1:
                    emit(q, 5, 0, vo, vl)
                elif sub_op == 2:
                    emit(q, 2, v1 & 7, vo, vl)
                else:
                    emit(q, 9, 1, reenter_virt[0], reenter_virt[1])
            elif r < 80:
                # Real OS file-truename (resolve)
                if (v1 & 3) == 0:
                    emit(q, 8, 1, 0, 0)
                else:
                    to, tl = truename_paths[v2 % len(truename_paths)]
                    emit(q, 8, 0, to, tl)
            elif r < 92:
                # Real OS file read + frozen L1 Coding decode + frozen L0 CoreHeap roundtrip
                use_c = 1 if (v1 & 1) == 0 else 0
                cid = 0 if (v2 & 1) == 0 else 2
                slot = v1 & 15
                max_div64 = 4 + (v2 % 12)  # 256..960 bytes
                if use_c == 1:
                    emit(q, 7, 1 | (cid << 1) | (slot << 4), 0, (max_div64 << 16))
                else:
                    fo, fl = real_files[v2 % len(real_files)]
                    emit(q, 7, 0 | (cid << 1) | (slot << 4), fo, fl | (max_div64 << 16))
            else:
                # Real OS sorted directory-files on immutable oracle directories
                do, dl = real_dirs[v1 % len(real_dirs)]
                emit(q, 6, 0, do, dl)

        if dead_noise_per_quarter > 0:
            for d_i in range(dead_noise_per_quarter):
                fo, fl = real_files[d_i % len(real_files)]
                emit(q, 10, 1 + (d_i & 1), fo, fl)

    qlen = max(len(ql) for ql in ops_q)
    all_ops: list[tuple[int, int, int, int]] = []
    for ql in ops_q:
        while len(ql) < qlen:
            ql.append((10, 0, 0, 0))
        all_ops.extend(ql)

    # Trailing 5-op negative fault + valid recovery block (4 distinct fault kinds!)
    fmap = {"open_01": 0, "open_02": 1, "open_03": 2, "holdout_01": 3, "holdout_02": 0, "metamorphic_01": 0}
    fk = fmap[profile]
    if fk == 0:
        all_ops.append((11, 0, missing_file[0], missing_file[1]))
    elif fk == 1:
        all_ops.append((11, 1, missing_dir[0], missing_dir[1]))
    elif fk == 2:
        all_ops.append((11, 2, 0, 0))  # corpus_path (regular file) -> NotDir
    else:
        all_ops.append((11, 3, real_dirs[0][0], real_dirs[0][1]))  # dir read -> IsDir
    # 4 valid recovery ops after fault proving zero leaked FDs and intact handler state
    all_ops.append((4, 1, 0, 0))
    all_ops.append((5, 0, real_files[0][0], real_files[0][1]))
    all_ops.append((4, 0, virt_paths[0][0], virt_paths[0][1]))
    all_ops.append((2, 0, algebra_paths[0][0], algebra_paths[0][1]))

    bpath = out_dir / f"{pack_id}.bop1"
    bpath.write_bytes(_encode_bop1(all_ops, slab_bytes))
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
                fmt = (
                    "bop1"
                    if drv
                    in (
                        "buffer_bop1",
                        "vfs_files_bop1",
                        "core_values_gc_bop1",
                        "coding_mule_bop1",
                        "native_codecs_bop1",
                        "ffi_dynamic_modules_bop1",
                    )
                    else "json"
                )
                repeats = spec.get("repeats", 1)

                if drv == "core_values_gc_bop1":
                    prof_id = f"{split_name}_{idx+1:02d}"
                    noise = 200 if split_name == "metamorphic" else 0
                    bpath, cpath = write_bop1_core_values_gc_pack(
                        base_dir, pack_id, prof_id, corp_rel, corp_off, seed, dead_noise_per_quarter=noise
                    )
                    # Count exact sink-bearing opcodes in BOP1 tape so min_trace_events is exact, not inflated by clear/observe ops
                    raw_bop = bpath.read_bytes()
                    b_nops = struct.unpack("<I", raw_bop[4:8])[0]
                    traced_ops_once = 0
                    traced_set = {2, 4, 5, 6, 7, 8, 10, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23}
                    for oi in range(b_nops):
                        op_c, _, _, a2_c = struct.unpack("<IIII", raw_bop[16 + oi * 16 : 32 + oi * 16])
                        if op_c in traced_set or (op_c == 21 and (a2_c & 0x80000000) != 0):
                            traced_ops_once += 1
                    expr = f'(w2-drv-core-values-gc-bop1 "{bpath}" "{cpath}" {repeats})'
                    r1, rss1 = run_driver_emacs(drv_bin, expr)
                    r2, rss2 = run_driver_emacs(drv_bin, expr)
                    r1["min_trace_events"] = traced_ops_once * repeats
                    if split_name == "metamorphic":
                        # Verify live on Emacs 32 .eln that clean base and dead-garbage+extra-GC tape yield IDENTICAL checkpoints!
                        tmp_clean = base_dir / f"{pack_id}_clean_verify.bop1"
                        try:
                            b_clean, _ = write_bop1_core_values_gc_pack(
                                base_dir, f"{pack_id}_clean_verify", prof_id, corp_rel, corp_off, seed, dead_noise_per_quarter=0
                            )
                            rclean, _ = run_driver_emacs(drv_bin, f'(w2-drv-core-values-gc-bop1 "{b_clean}" "{cpath}" {repeats})')
                            assert rclean["checkpoints"] == r1["checkpoints"], (
                                f"Metamorphic invariance violated on Emacs 32: clean={rclean['checkpoints']} vs noisy={r1['checkpoints']}"
                            )
                            assert rclean["neg_recovery"] == r1["neg_recovery"], "Metamorphic neg_recovery mismatch"
                        finally:
                            for p_rm in (tmp_clean, base_dir / f"{pack_id}_clean_verify.corpus.bin"):
                                if p_rm.exists():
                                    p_rm.unlink()
                    peak_rss = max(rss1, rss2)
                    rss_delta = max(0, peak_rss - headless_noop_rss_kib)
                    pack_path = bpath
                    corpus_path = cpath
                elif drv in (
                    "coding_mule_bop1",
                    "native_codecs_bop1",
                    "ffi_dynamic_modules_bop1",
                    "buffer_bop1",
                    "vfs_files_bop1",
                ):
                    prof_id = f"{split_name}_{idx+1:02d}"
                    if drv == "coding_mule_bop1":
                        noise = 60 if split_name == "metamorphic" else 0
                        writer_fn = write_bop1_coding_mule_pack
                        elisp_fn = "w2-drv-coding-mule-bop1"
                        traced_ops = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12}
                    elif drv == "native_codecs_bop1":
                        noise = 40 if split_name == "metamorphic" else 0
                        writer_fn = write_bop1_native_codecs_pack
                        elisp_fn = "w2-drv-native-codecs-bop1"
                        traced_ops = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10}
                    elif drv == "ffi_dynamic_modules_bop1":
                        noise = 300 if split_name == "metamorphic" else 0
                        writer_fn = write_bop1_ffi_dynamic_modules_pack
                        elisp_fn = "w2-drv-ffi-dynamic-modules-bop1"
                        traced_ops = {1, 2, 3, 4, 5, 6}
                    elif drv == "buffer_bop1":
                        noise = 120 if split_name == "metamorphic" else 0
                        writer_fn = write_bop1_buffer_pack
                        elisp_fn = "w2-drv-buffer-text-markers"
                        traced_ops = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10}
                    else:
                        noise = 80 if split_name == "metamorphic" else 0
                        writer_fn = write_bop1_vfs_files_pack
                        elisp_fn = "w2-drv-vfs-files-bop1"
                        traced_ops = {2, 3, 4, 5, 6, 7, 8, 9}
                    bpath, cpath = writer_fn(
                        base_dir, pack_id, prof_id, corp_rel, corp_off, seed, dead_noise_per_quarter=noise
                    )
                    raw_bop = bpath.read_bytes()
                    b_nops = struct.unpack("<I", raw_bop[4:8])[0]
                    traced_once = sum(
                        1
                        for oi in range(b_nops)
                        if struct.unpack("<I", raw_bop[16 + oi * 16 : 20 + oi * 16])[0] in traced_ops
                    )
                    expr = f'({elisp_fn} "{bpath}" "{cpath}" {repeats})'
                    r1, rss1 = run_driver_emacs(drv_bin, expr)
                    r2, rss2 = run_driver_emacs(drv_bin, expr)
                    r1["min_trace_events"] = traced_once * repeats
                    if split_name == "metamorphic":
                        tmp_clean = base_dir / f"{pack_id}_clean_verify.bop1"
                        try:
                            b_clean, _ = writer_fn(
                                base_dir, f"{pack_id}_clean_verify", prof_id, corp_rel, corp_off, seed, dead_noise_per_quarter=0
                            )
                            rclean, _ = run_driver_emacs(drv_bin, f'({elisp_fn} "{b_clean}" "{cpath}" {repeats})')
                            assert rclean["checkpoints"] == r1["checkpoints"], (
                                f"Metamorphic invariance violated on {mid}: clean={rclean['checkpoints']} vs noisy={r1['checkpoints']}"
                            )
                            assert rclean["neg_recovery"] == r1["neg_recovery"], f"Metamorphic neg_recovery mismatch on {mid}"
                        finally:
                            for p_rm in (tmp_clean, base_dir / f"{pack_id}_clean_verify.corpus.bin"):
                                if p_rm.exists():
                                    p_rm.unlink()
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
                        "min_trace_events": r1.get("min_trace_events", r1["ops"]),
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
        "oracle_version": "2.4.0",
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
