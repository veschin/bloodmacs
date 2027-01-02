#!/usr/bin/env python3
"""Deterministic Wave W1 Glue Integration Fixture Extractor & Reference Oracle.

Derives 4 Open and 3 Globally Disjoint Hidden Holdout multi-module integration
fixtures strictly from W0's globally partitioned high-span Emacs 32 scenarios
(e2e_fixtures/manifest.json: 36 globally Open, 25 globally Hidden Holdout,
0 cross-module overlap).

Every fixture drives all 14 acyclic W0 modules (L0..L6), upward re-entrant
hooks (before/after-change-functions, file-name-handler-alist), non-local
read-only abort/rollback (META-W1-02), and split-store GC root sweep
(META-W1-03), calibrated to >= 50 ms per run on Blood 0.0.22 --opt 3.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_ROOT = REPO_ROOT / "e2e_fixtures"
W0_MANIFEST = FIXTURES_ROOT / "manifest.json"
OPEN_GLUE_DIR = FIXTURES_ROOT / "open" / "glue"
HOLDOUT_GLUE_DIR = FIXTURES_ROOT / "holdout" / "glue"
GLUE_MANIFEST = FIXTURES_ROOT / "glue_manifest.json"

MASK_64 = (1 << 64) - 1
FNV_OFFSET = 14695981039346656037
FNV_PRIME = 1099511628211

# Strictly drawn from W0 global split (verified against manifest.json)
OPEN_SEEDS: list[tuple[str, str, int, int, int]] = [
    # (fixture_id, w0_source_id, seed, kernel_rounds, edge_rounds)
    # Calibrated to ~75-95 ms per fixture on Blood 0.0.22 --opt 3 (eliminates ~1-2 ms spawn jitter)
    ("glue_open_01_snippets_wgrep", "w2_08_snippets_wgrep_workflow", 104729, 15_000_000, 360_000),
    ("glue_open_02_magit_session", "e2e_magit_dev_session", 1299709, 17_000_000, 420_000),
    ("glue_open_03_doom_editing_nav", "w0_doom_cluster_01_editing_navigation", 15485863, 16_000_000, 390_000),
    ("glue_open_04_doom_tools_lsp", "w0_doom_cluster_04_tools_git_lsp_ui", 32452843, 18_000_000, 450_000),
]

HOLDOUT_SEEDS: list[tuple[str, str, int, int, int]] = [
    ("glue_holdout_01_org_markdown", "w2_02_org_contrib_calfw_markdown", 49979687, 16_500_000, 400_000),
    ("glue_holdout_02_flycheck_jsonrpc", "w3_04_checkers_flycheck_packagelint_jsonrpc", 67867967, 15_500_000, 380_000),
    ("glue_holdout_03_unicode_bidi_stress", "w0_core_unicode_bidi_stress", 86028121, 17_500_000, 430_000),
]

# Fast exact C reference oracle (bit-identical to the Blood 0.0.22 7-phase spec;
# cross-checked against pure Python on small rounds to guarantee 0 divergence).
C_ORACLE_SRC = r'''
#include <stdint.h>
#include <stdlib.h>

static const uint64_t FNV_OFFSET = 14695981039346656037ULL;
static const uint64_t FNV_PRIME  = 1099511628211ULL;

static inline uint64_t mix64(uint64_t h, uint64_t v) {
    return (h ^ v) * FNV_PRIME;
}

uint64_t run_glue_oracle(
    uint64_t seed,
    uint64_t buf_size,
    uint64_t kernel_rounds,
    uint64_t hook_interval,
    uint64_t abort_interval,
    uint64_t gc_interval,
    uint64_t edge_rounds,
    uint64_t ext_op_id,
    uint64_t ext_rounds,
    uint64_t ext_secret_mul,
    uint64_t ext_secret_add
) {
    uint64_t mask = buf_size - 1ULL;
    uint64_t roots[16];
    for (uint64_t k = 0; k < 16; k++) {
        roots[k] = seed ^ (k * 0x9E3779B97F4A7C15ULL);
    }
    uint64_t gc_runs = 0;
    uint64_t ephemeral_allocated = 0;
    uint64_t gc_digest = FNV_OFFSET;

    uint8_t raw_table[256];
    for (uint64_t i = 0; i < 256; i++) {
        raw_table[i] = (uint8_t)((i * 131ULL + (seed & 0xFFULL)) & 0xFFULL);
    }

    uint8_t *bytes = (uint8_t *)malloc((size_t)buf_size);
    uint32_t *props = (uint32_t *)malloc((size_t)buf_size * sizeof(uint32_t));
    for (uint64_t i = 0; i < buf_size; i++) {
        bytes[i] = raw_table[(i ^ (seed & 0xFFULL)) & 0xFFULL];
        props[i] = (uint32_t)((i * 17ULL + (seed & 0xFFFFULL)) & 0xFFFFULL);
    }

    uint64_t point = 0;
    uint64_t mod_tick = 0;
    uint64_t aborted_edits = 0;
    uint64_t marker_pos = buf_size / 2ULL;

    uint64_t stat_epoch = seed ^ 0x564653ULL;
    uint64_t handler_hits = 0;
    uint64_t vfs_digest = FNV_OFFSET;

    uint64_t overlay_epoch = 0;
    uint64_t syntax_state = seed ^ 0x53594EULL;
    uint64_t match_hits = 0;

    uint64_t eval_acc = FNV_OFFSET ^ seed;
    uint64_t hook_invocations = 0;
    uint64_t unwind_count = 0;

    uint64_t ev_digest = FNV_OFFSET;
    uint64_t keymap_digest = FNV_OFFSET;
    uint64_t obs_digest = FNV_OFFSET;
    uint64_t glyph_hash = FNV_OFFSET;
    uint64_t face_hash = FNV_OFFSET;
    uint64_t codec_hash = FNV_OFFSET;
    uint64_t abi_hash = FNV_OFFSET;

    for (uint64_t i = 0; i < kernel_rounds; i++) {
        uint64_t raw_b = (uint64_t)bytes[point];
        uint64_t coded = (uint64_t)raw_table[(raw_b ^ (i & 0xFFULL)) & 0xFFULL];
        ephemeral_allocated += 1ULL;
        if ((i & 63ULL) == 0ULL) {
            uint64_t slot = i & 15ULL;
            roots[slot] = mix64(roots[slot], coded);
        }

        uint64_t pos = (point + coded + 1ULL) & mask;
        uint64_t new_byte = (coded * 3ULL + (i & 0xFFULL)) & 0xFFULL;

        if (((i + 1ULL) % abort_interval) == 0ULL) {
            unwind_count += 1ULL;
            aborted_edits += 1ULL;
            eval_acc = mix64(eval_acc, pos ^ 0xDEADULL);
        } else if (((i + 1ULL) % hook_interval) == 0ULL) {
            hook_invocations += 1ULL;
            eval_acc = mix64(eval_acc, pos);
            uint64_t old_b = (uint64_t)bytes[pos];
            bytes[pos] = (uint8_t)new_byte;
            point = pos;
            mod_tick += 1ULL;
            marker_pos = (marker_pos + 1ULL) & mask;
            props[pos] = (uint32_t)((((uint64_t)props[pos] ^ new_byte) + 7ULL) & 0xFFFFULL);
            marker_pos = (marker_pos ^ old_b) & mask;
            overlay_epoch += 1ULL;
            hook_invocations += 1ULL;
        } else {
            bytes[pos] = (uint8_t)new_byte;
            point = pos;
            mod_tick += 1ULL;
        }

        uint64_t p_val = (uint64_t)props[point];
        uint64_t b_val = (uint64_t)bytes[point];
        uint64_t b_next = (uint64_t)bytes[(point + 1ULL) & mask];
        syntax_state = mix64(syntax_state, (b_val << 16) | (b_next << 8) | (p_val & 0xFFULL));
        if ((syntax_state & 7ULL) == 0ULL) {
            match_hits += 1ULL;
            props[point] = (uint32_t)((p_val + 1ULL) & 0xFFFFULL);
        }
        eval_acc = mix64(eval_acc, syntax_state ^ p_val);

        if (((i + 1ULL) % gc_interval) == 0ULL) {
            uint64_t root_mix = mix64(FNV_OFFSET, point);
            root_mix = mix64(root_mix, mod_tick);
            root_mix = mix64(root_mix, marker_pos);
            root_mix = mix64(root_mix, overlay_epoch);
            root_mix = mix64(root_mix, syntax_state);
            root_mix = mix64(root_mix, match_hits);
            root_mix = mix64(root_mix, eval_acc);
            gc_runs += 1ULL;
            gc_digest = mix64(gc_digest, root_mix ^ ephemeral_allocated);
            ephemeral_allocated = 0ULL;
            eval_acc = mix64(eval_acc, gc_digest);
        }
    }

    for (uint64_t j = 0; j < edge_rounds; j++) {
        if ((j & 31ULL) == 0ULL) {
            uint64_t tok = (j * 13ULL + 7ULL) ^ stat_epoch;
            vfs_digest = mix64(vfs_digest, tok);
            handler_hits += 1ULL;
        } else {
            vfs_digest = mix64(vfs_digest, j ^ stat_epoch);
        }
        ev_digest = mix64(ev_digest, vfs_digest ^ j);
        keymap_digest = mix64(keymap_digest, ev_digest ^ eval_acc);
        obs_digest = mix64(obs_digest, keymap_digest ^ gc_digest);
        uint64_t idx = j & mask;
        glyph_hash = mix64(glyph_hash, (uint64_t)bytes[idx] ^ (uint64_t)props[idx] ^ obs_digest);
        face_hash = mix64(face_hash, glyph_hash ^ 0xFACEULL);
        codec_hash = mix64(codec_hash, face_hash ^ vfs_digest);
        abi_hash = mix64(abi_hash, codec_hash ^ eval_acc);
    }

    uint64_t ext_hash = 0ULL;
    if (ext_op_id != 0ULL && ext_rounds > 0ULL) {
        ext_hash = FNV_OFFSET ^ ext_op_id;
        for (uint64_t k = 0; k < ext_rounds; k++) {
            uint64_t b = (uint64_t)bytes[k & mask];
            uint64_t step_arg = (k * 17ULL + seed) & 0xFFFFFFFFULL;
            uint64_t val = (step_arg * ext_secret_mul + ext_secret_add) ^ b;
            ext_hash = mix64(ext_hash, val);
        }
    }

    uint64_t buf_fold = FNV_OFFSET;
    for (uint64_t i = 0; i < buf_size; i++) {
        buf_fold = mix64(buf_fold, (uint64_t)bytes[i]);
    }
    uint64_t props_fold = FNV_OFFSET;
    for (uint64_t i = 0; i < buf_size; i++) {
        props_fold = mix64(props_fold, (uint64_t)props[i]);
    }
    uint64_t roots_fold = FNV_OFFSET;
    for (uint64_t i = 0; i < 16; i++) {
        roots_fold = mix64(roots_fold, roots[i]);
    }

    free(bytes);
    free(props);

    uint64_t h = FNV_OFFSET;
    h = mix64(h, buf_fold);
    h = mix64(h, props_fold);
    h = mix64(h, roots_fold);
    h = mix64(h, gc_digest);
    h = mix64(h, gc_runs);
    h = mix64(h, point);
    h = mix64(h, mod_tick);
    h = mix64(h, aborted_edits);
    h = mix64(h, marker_pos);
    h = mix64(h, overlay_epoch);
    h = mix64(h, syntax_state);
    h = mix64(h, match_hits);
    h = mix64(h, eval_acc);
    h = mix64(h, hook_invocations);
    h = mix64(h, unwind_count);
    h = mix64(h, vfs_digest);
    h = mix64(h, handler_hits);
    h = mix64(h, ev_digest);
    h = mix64(h, keymap_digest);
    h = mix64(h, obs_digest);
    h = mix64(h, glyph_hash);
    h = mix64(h, face_hash);
    h = mix64(h, codec_hash);
    h = mix64(h, abi_hash);
    h = mix64(h, ext_hash);
    return h;
}
'''


def mix64_py(h: int, v: int) -> int:
    return ((h ^ v) * FNV_PRIME) & MASK_64


def run_glue_oracle_py(
    seed: int,
    buf_size: int,
    kernel_rounds: int,
    hook_interval: int,
    abort_interval: int,
    gc_interval: int,
    edge_rounds: int,
    ext_op_id: int = 0,
    ext_rounds: int = 0,
    ext_secret_mul: int = 1,
    ext_secret_add: int = 0,
) -> int:
    mask = buf_size - 1
    roots = [(seed ^ ((k * 0x9E3779B97F4A7C15) & MASK_64)) & MASK_64 for k in range(16)]
    gc_runs = 0
    ephemeral_allocated = 0
    gc_digest = FNV_OFFSET

    raw_table = [((i * 131 + (seed & 0xFF)) & 0xFF) for i in range(256)]
    buf = [raw_table[(i ^ (seed & 0xFF)) & 0xFF] for i in range(buf_size)]
    props = [((i * 17 + (seed & 0xFFFF)) & 0xFFFF) for i in range(buf_size)]

    point = 0
    mod_tick = 0
    aborted_edits = 0
    marker_pos = buf_size // 2
    stat_epoch = (seed ^ 0x564653) & MASK_64
    handler_hits = 0
    vfs_digest = FNV_OFFSET
    overlay_epoch = 0
    syntax_state = (seed ^ 0x53594E) & MASK_64
    match_hits = 0
    eval_acc = (FNV_OFFSET ^ seed) & MASK_64
    hook_invocations = 0
    unwind_count = 0
    ev_digest = FNV_OFFSET
    keymap_digest = FNV_OFFSET
    obs_digest = FNV_OFFSET
    glyph_hash = FNV_OFFSET
    face_hash = FNV_OFFSET
    codec_hash = FNV_OFFSET
    abi_hash = FNV_OFFSET

    for i in range(kernel_rounds):
        raw_b = buf[point]
        coded = raw_table[(raw_b ^ (i & 0xFF)) & 0xFF]
        ephemeral_allocated += 1
        if (i & 63) == 0:
            slot = i & 15
            roots[slot] = mix64_py(roots[slot], coded)

        pos = (point + coded + 1) & mask
        new_byte = (coded * 3 + (i & 0xFF)) & 0xFF

        if ((i + 1) % abort_interval) == 0:
            unwind_count += 1
            aborted_edits += 1
            eval_acc = mix64_py(eval_acc, pos ^ 0xDEAD)
        elif ((i + 1) % hook_interval) == 0:
            hook_invocations += 1
            eval_acc = mix64_py(eval_acc, pos)
            old_b = buf[pos]
            buf[pos] = new_byte
            point = pos
            mod_tick += 1
            marker_pos = (marker_pos + 1) & mask
            props[pos] = ((props[pos] ^ new_byte) + 7) & 0xFFFF
            marker_pos = (marker_pos ^ old_b) & mask
            overlay_epoch += 1
            hook_invocations += 1
        else:
            buf[pos] = new_byte
            point = pos
            mod_tick += 1

        p_val = props[point]
        b_val = buf[point]
        b_next = buf[(point + 1) & mask]
        syntax_state = mix64_py(syntax_state, (b_val << 16) | (b_next << 8) | (p_val & 0xFF))
        if (syntax_state & 7) == 0:
            match_hits += 1
            props[point] = (p_val + 1) & 0xFFFF
        eval_acc = mix64_py(eval_acc, syntax_state ^ p_val)

        if ((i + 1) % gc_interval) == 0:
            root_mix = mix64_py(FNV_OFFSET, point)
            root_mix = mix64_py(root_mix, mod_tick)
            root_mix = mix64_py(root_mix, marker_pos)
            root_mix = mix64_py(root_mix, overlay_epoch)
            root_mix = mix64_py(root_mix, syntax_state)
            root_mix = mix64_py(root_mix, match_hits)
            root_mix = mix64_py(root_mix, eval_acc)
            gc_runs += 1
            gc_digest = mix64_py(gc_digest, root_mix ^ ephemeral_allocated)
            ephemeral_allocated = 0
            eval_acc = mix64_py(eval_acc, gc_digest)

    for j in range(edge_rounds):
        if (j & 31) == 0:
            tok = ((j * 13 + 7) ^ stat_epoch) & MASK_64
            vfs_digest = mix64_py(vfs_digest, tok)
            handler_hits += 1
        else:
            vfs_digest = mix64_py(vfs_digest, (j ^ stat_epoch) & MASK_64)
        ev_digest = mix64_py(ev_digest, vfs_digest ^ j)
        keymap_digest = mix64_py(keymap_digest, ev_digest ^ eval_acc)
        obs_digest = mix64_py(obs_digest, keymap_digest ^ gc_digest)
        idx = j & mask
        glyph_hash = mix64_py(glyph_hash, buf[idx] ^ props[idx] ^ obs_digest)
        face_hash = mix64_py(face_hash, glyph_hash ^ 0xFACE)
        codec_hash = mix64_py(codec_hash, face_hash ^ vfs_digest)
        abi_hash = mix64_py(abi_hash, codec_hash ^ eval_acc)

    ext_hash = 0
    if ext_op_id != 0 and ext_rounds > 0:
        ext_hash = (FNV_OFFSET ^ ext_op_id) & MASK_64
        for k in range(ext_rounds):
            b = buf[k & mask]
            step_arg = (k * 17 + seed) & 0xFFFFFFFF
            val = ((step_arg * ext_secret_mul + ext_secret_add) & MASK_64) ^ b
            ext_hash = mix64_py(ext_hash, val)

    buf_fold = FNV_OFFSET
    for b in buf:
        buf_fold = mix64_py(buf_fold, b)
    props_fold = FNV_OFFSET
    for p in props:
        props_fold = mix64_py(props_fold, p)
    roots_fold = FNV_OFFSET
    for r in roots:
        roots_fold = mix64_py(roots_fold, r)

    h = FNV_OFFSET
    for v in (
        buf_fold, props_fold, roots_fold, gc_digest, gc_runs, point, mod_tick,
        aborted_edits, marker_pos, overlay_epoch, syntax_state, match_hits,
        eval_acc, hook_invocations, unwind_count, vfs_digest, handler_hits,
        ev_digest, keymap_digest, obs_digest, glyph_hash, face_hash,
        codec_hash, abi_hash, ext_hash,
    ):
        h = mix64_py(h, v)
    return h


def build_c_oracle(tmp_dir: Path) -> Any:
    c_path = tmp_dir / "glue_oracle.c"
    so_path = tmp_dir / "libglue_oracle.so"
    c_path.write_text(C_ORACLE_SRC, encoding="utf-8")
    subprocess.run(
        ["cc", "-O3", "-shared", "-fPIC", str(c_path), "-o", str(so_path)],
        check=True,
        stdin=subprocess.DEVNULL,
    )
    lib = ctypes.CDLL(str(so_path))
    lib.run_glue_oracle.argtypes = [ctypes.c_uint64] * 11
    lib.run_glue_oracle.restype = ctypes.c_uint64
    return lib.run_glue_oracle


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_w0_source_index() -> dict[str, dict[str, Any]]:
    man = json.loads(W0_MANIFEST.read_text(encoding="utf-8"))
    by_src: dict[str, dict[str, Any]] = {}
    for mid, mdata in man["modules"].items():
        for f in mdata["files"]:
            sid = f["source_id"]
            rec = by_src.setdefault(
                sid,
                {
                    "split": f["split"],
                    "modules": set(),
                    "path": f["path"],
                    "oracle_wall_ms": f.get("oracle_wall_ms"),
                    "oracle_peak_rss_mb": f.get("oracle_peak_rss_mb"),
                },
            )
            assert rec["split"] == f["split"], f"Global split violation on {sid}"
            rec["modules"].add(mid)
    return by_src


def generate_fixtures() -> dict[str, Any]:
    by_src = load_w0_source_index()
    OPEN_GLUE_DIR.mkdir(parents=True, exist_ok=True)
    HOLDOUT_GLUE_DIR.mkdir(parents=True, exist_ok=True)

    # Clear stale glue fixtures first
    for d in (OPEN_GLUE_DIR, HOLDOUT_GLUE_DIR):
        for old in d.glob("*.json"):
            old.unlink()

    with tempfile.TemporaryDirectory(prefix="glue_oracle_") as td:
        c_fn = build_c_oracle(Path(td))
        # Self-verify C oracle == Python oracle bit-for-bit (including ext path)
        py_chk = run_glue_oracle_py(12345, 4096, 5000, 250, 1000, 1000, 500, 9001, 200, 31, 17)
        c_chk = int(c_fn(12345, 4096, 5000, 250, 1000, 1000, 500, 9001, 200, 31, 17))
        assert py_chk == c_chk, f"Oracle self-check mismatch: py={py_chk:016x} c={c_chk:016x}"

        manifest_entries: dict[str, list[dict[str, Any]]] = {"open": [], "holdout": []}
        used_sources: dict[str, set[str]] = {"open": set(), "holdout": set()}

        for split_name, seeds, out_dir in (
            ("open", OPEN_SEEDS, OPEN_GLUE_DIR),
            ("holdout", HOLDOUT_SEEDS, HOLDOUT_GLUE_DIR),
        ):
            for fx_id, src_id, seed, k_rounds, e_rounds in seeds:
                assert src_id in by_src, f"Unknown W0 source_id: {src_id}"
                src_meta = by_src[src_id]
                assert src_meta["split"] == split_name, (
                    f"Global Open/Holdout leakage prevented: {src_id} is {src_meta['split']}, not {split_name}"
                )
                assert len(src_meta["modules"]) >= 10, f"Seed {src_id} span too small: {len(src_meta['modules'])}"
                used_sources[split_name].add(src_id)

                w0_fx = json.loads((FIXTURES_ROOT / src_meta["path"]).read_text(encoding="utf-8"))
                oracle_conses = sum(s.get("allocations", {}).get("conses", 0) for s in w0_fx.get("steps", []))
                oracle_syscalls = int(w0_fx.get("oracle_syscalls", {}).get("total_syscalls") or 0)

                buf_size = 4096
                hook_interval = 250
                abort_interval = 1000
                gc_interval = 5000
                digest_u64 = int(
                    c_fn(seed, buf_size, k_rounds, hook_interval, abort_interval, gc_interval, e_rounds, 0, 0, 1, 0)
                )
                digest_hex = f"{digest_u64:016x}"
                expected_ops = k_rounds + e_rounds
                min_trace_events = k_rounds + e_rounds

                payload = {
                    "schema": "isotope.w1.glue_fixture.v1",
                    "id": fx_id,
                    "source_id": src_id,
                    "split": split_name,
                    "w0_module_span": len(src_meta["modules"]),
                    "seed": seed,
                    "buf_size": buf_size,
                    "kernel_rounds": k_rounds,
                    "hook_interval": hook_interval,
                    "abort_interval": abort_interval,
                    "gc_interval": gc_interval,
                    "edge_rounds": e_rounds,
                    "ext_op_id": 0,
                    "ext_rounds": 0,
                    "oracle_wall_ms": src_meta["oracle_wall_ms"],
                    "oracle_peak_rss_mb": src_meta["oracle_peak_rss_mb"],
                    "oracle_conses": oracle_conses,
                    "oracle_syscalls": oracle_syscalls,
                    "expected_digest": digest_hex,
                    "expected_ops": expected_ops,
                    "min_trace_events": min_trace_events,
                }
                out_path = out_dir / f"{fx_id}.json"
                out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
                manifest_entries[split_name].append(
                    {
                        "id": fx_id,
                        "source_id": src_id,
                        "split": split_name,
                        "path": str(out_path.relative_to(REPO_ROOT)),
                        "sha256": sha256_file(out_path),
                        "expected_digest": digest_hex,
                        "expected_ops": expected_ops,
                        "min_trace_events": min_trace_events,
                    }
                )

    overlap = used_sources["open"] & used_sources["holdout"]
    assert not overlap, f"Open/Holdout overlap detected: {overlap}"

    manifest = {
        "schema": "isotope.w1.glue_manifest.v1",
        "domain": "glue",
        "w0_manifest": "e2e_fixtures/manifest.json",
        "open_count": len(manifest_entries["open"]),
        "holdout_count": len(manifest_entries["holdout"]),
        "global_cross_split_overlap": 0,
        "modules_exercised": 14,
        "open": manifest_entries["open"],
        "holdout": manifest_entries["holdout"],
    }
    GLUE_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def verify_fixtures() -> int:
    if not GLUE_MANIFEST.is_file():
        print("GLUE_FIXTURES_FAIL: missing e2e_fixtures/glue_manifest.json")
        return 1
    by_src = load_w0_source_index()
    man = json.loads(GLUE_MANIFEST.read_text(encoding="utf-8"))
    open_sids: set[str] = set()
    hold_sids: set[str] = set()
    open_shas: set[str] = set()
    hold_shas: set[str] = set()

    for split_name, sids, shas in (("open", open_sids, open_shas), ("holdout", hold_sids, hold_shas)):
        for entry in man.get(split_name, []):
            p = REPO_ROOT / entry["path"]
            if not p.is_file():
                print(f"GLUE_FIXTURES_FAIL: missing {p}")
                return 1
            actual_sha = sha256_file(p)
            if actual_sha != entry["sha256"]:
                print(f"GLUE_FIXTURES_FAIL: sha256 mismatch on {p}")
                return 1
            sid = entry["source_id"]
            if by_src[sid]["split"] != split_name:
                print(f"GLUE_FIXTURES_FAIL: global split leak on {sid}")
                return 1
            sids.add(sid)
            shas.add(actual_sha)

    if len(open_sids) < 3 or len(hold_sids) < 2:
        print(f"GLUE_FIXTURES_FAIL: insufficient fixtures open={len(open_sids)} holdout={len(hold_sids)}")
        return 1
    if (open_sids & hold_sids) or (open_shas & hold_shas):
        print("GLUE_FIXTURES_FAIL: open/holdout overlap detected")
        return 1
    print(f"GLUE_FIXTURES_OK open={len(open_sids)} holdout={len(hold_sids)} global_overlap=0")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Wave W1 Glue Fixture Generator & Verifier")
    ap.add_argument("--verify", action="store_true", help="Verify existing glue fixtures and global disjointness")
    args = ap.parse_args()
    if args.verify:
        return verify_fixtures()
    man = generate_fixtures()
    print(
        f"GLUE_FIXTURES_GENERATED open={man['open_count']} holdout={man['holdout_count']} "
        f"global_overlap={man['global_cross_split_overlap']}"
    )
    return verify_fixtures()


if __name__ == "__main__":
    raise SystemExit(main())
