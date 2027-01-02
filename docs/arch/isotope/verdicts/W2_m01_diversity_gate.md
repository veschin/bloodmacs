# Wave W2 Pilot (`Core_Values_GC`) — Pre-Build Architectural Diversity Gate

**Date:** 2027-01-02  
**Module:** `Core_Values_GC` (`L0`, `pkg_l0_core`, `caps: []`)  
**Brief Linter:** `NEON_BRIEF_LINTER_PLANTED_BAD_OK 9/9`; `brief_a.md`, `brief_b.md`, `brief_c.md` ALL `BRIEF_LINT_OK`  
**DIVERSITY_GATE: PASS**

## 1. Structural Diversity Matrix Across Competing Architects (`A` / `B` / `C`)

| Architectural Dimension | `cand_a_cache_native` (Charter A) | `cand_b_low_pause_zero_alloc` (Charter B) | `cand_c_alt_paradigm` (Charter C) |
|---|---|---|---|
| **GC Algorithm** | 64-bit bitmap Mark-Sweep (`O(N/64)`) + dead-tail truncate + ping-pong arena compaction hysteresis (`>=50%` waste) | 64-bit bitmap Mark-Sweep + HWM contraction + **zero compaction** (`O(1)` segregated slab recycling) | **Zero-sweep Cheney copying semi-space** (`O(Live)` evacuation, `O(1)` dead clear via `.clear()`) |
| **String & Vector Storage** | Contiguous `Bytes` & `Vec<Value>` bump arenas (`SpareWriter.copy_within`) | **Segregated power-of-2 slabs** (`7 ByteSlabs 16..1024B` + `11 ValSlabs 2..2048` + recycled large pools) | **Zero-nested-Vec flat primitive SoA semi-space** (all collectible objects in 1D primitive `Vec`/`Bytes`) |
| **Hash Table Layout** | Open-addressed 16B `HtEntry` + 4B `hashes` + **Knuth Algorithm R backward-shift delete** (0 tombstones) | **Indexed separate chaining** (`buckets` + parallel `keys/vals/hashes/nexts` + intrusive free list, 0 tombstones) | Flat-arena SoA open-addressed slices inside `SemiSpace`, compacted & rebuilt post-Cheney swap |
| **Bignum Representation** | Contiguous `big_limbs: Vec<u64>` slab + 16B `BigHeader` + Knuth D | **Two-tier inline 128-bit `(l0, l1)`** in 32B `BignumMeta` + recycled multi-limb overflow + Knuth D | Flat `SemiSpace` base-`2^64` limb arena evacuated by Cheney GC |
| **Symbol & Plist Design** | 32B `SymEntry` with **inline 1-slot `(prop0, val0)` cache** + overflow pool | 24B `SymMeta` + **sparse `interned_syms_with_plist`** root list + uninterned names in `ByteSlab` | **Physical Region 0 permanent interned symbols** (`isym_*`) vs collectible `usym_*` in `SemiSpace` + `isym_dirty_plists` |
| **Value Tagging (64-bit)** | Shifted Smi `0b00`, Cons `0b01`, String `0b10`, Ext `0b11` | Biased Smi `0b00`, Cons `0b01`, **Symbol `0b10`**, Ext `0b11` | Shifted Smi `0b00`, 4-bit tags (`ISYM=1..USYM=10`, `FORWARD=15`) |
| **Cyclic `equal`** | Zero-alloc Brent cycle detector on cons spines + coinductive worklist | Iterative cdr-tail-loop + **lazy O(1) `eq_gen` generation-stamped** visited table | Iterative worklist + `O(visited)` dirty-slot cleared coinductive table |

## 2. Clean-Room & Frozen-Scaffold Audit
- All three candidates ran in isolated subagent conversations over byte-identical clean-room briefs with zero Holdout access, zero legacy Bloodmacs v1 access, and zero worker build/test invocations.
- All three candidates left frozen files (`workspace.blood`, `app/*`, `pkg_l0_core/package.blood`, `pkg_l0_core/glue_core.blood`) untouched and submitted zero `seam_revision_proposal.yaml` blockers.
- **Verdict:** All 3 designs are genuinely orthogonal across GC strategy, variable-size storage, hash-table design, symbol architecture, and cyclic equality. Advance all 3 candidates into Task 49 (bounded sequential coordinator compile + Open-pack stabilization).
