# Wave W2 Pilot (`Core_Values_GC`) — Bounded Open Stabilization Log (`RETRO-W2-M01-OPEN`)

**Date:** 2027-01-02  
**Oracle Version:** `2.2.0` (`BOP1` v2, Open packs ONLY — `holdout_executed_during_stabilization = false`, `metamorphic_executed_during_stabilization = false`)  
**Freeze Manifest:** `docs/arch/isotope/verdicts/W2_m01_pre_judge_freeze.json`

## 1. Round 1 (Initial Compile & Open Parity — 3/3 First-Shot PASS)

| Candidate | Compile (Blood 0.0.22 `--opt 3 --lto thin`) | Open Parity (`3/3`) | Open OFF, ms | Open ON Overhead | Open Kernel Allocs | Fix Rounds Used |
|---|---|---|---:|---:|---:|---:|
| `cand_a_cache_native` | `BUILD_OK` (300,264 B) | `3/3 PASS` | 73.03 | +11.24% | 921,739 | 0 / 2 |
| `cand_b_low_pause_zero_alloc` | `BUILD_OK` (300,008 B) | `3/3 PASS` | 76.72 | +16.58% (over `<15%` cap) | 979 | 0 / 2 |
| `cand_c_alt_paradigm` | `BUILD_OK` (291,816 B) | `3/3 PASS` | 87.10 | +8.92% | 460,548 | 0 / 2 |

## 2. Symmetric Open-Only Profiling & Single Polish Pass (1 of 1)
Each candidate received strictly its own Open-pack timing, `max_gc_pause_us`, RSS, `kernel_allocs`, and `blood profile --alloc` summary (zero rival data, zero Holdout execution):
- **`cand_a_cache_native`:** Eliminated 1-limb/2-limb temporary bignum `Vec<u64>` allocations and split non-generic per-test HT workers (`allocs` dropped `921,739 -> 1,913`). Polish introduced a recycle-slot clearing regression on `open_03` (`cap=16 < 32`), resolved cleanly in bug-fix slot `1/2` (no extra tuning).
- **`cand_b_low_pause_zero_alloc`:** Converted all 18 `<T: TraceSink>` methods into thin `@inline(always)` wrappers over `@inline(never)` non-generic implementations, eliminating `EdgeRingSink` register spills and pulling Open ON overhead from `+16.58%` down to `+13.55%` (`< 15.0%`).
- **`cand_c_alt_paradigm`:** Added zero-alloc 1-limb bignum fast path + reusable multi-limb scratch buffers, split `gc_evacuate` cold paths, and tightened HT compaction slice sizing (`allocs` dropped `460,548 -> 781`, Open OFF dropped `87.10 ms -> 81.27 ms`).

## 3. Final Pre-Freeze Open Summary & Immutable SHA-256 Lock

| Candidate | Open Parity | Open OFF, ms | Open ON Overhead | Open Kernel Allocs | Frozen Tree SHA-256 |
|---|---|---:|---:|---:|---|
| `cand_a_cache_native` | `3/3 PASS` | 68.15 | +10.35% | 1,913 | `21ef26b4928bfe28...` |
| `cand_b_low_pause_zero_alloc` | `3/3 PASS` | 75.43 | +13.55% | 979 | `5af5fdde9149197c...` |
| `cand_c_alt_paradigm` | `3/3 PASS` | 81.27 | +12.14% | 781 | `d88cc8e13330248c...` |

All frozen scaffold files (`workspace.blood`, `app/*`, `pkg_l0_core/package.blood`, `pkg_l0_core/glue_core.blood`) verified byte-identical to `_reference/`. Ready for Task 50 single-shot blind Judge trial.
