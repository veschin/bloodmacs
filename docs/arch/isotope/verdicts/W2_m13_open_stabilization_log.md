# Open-Only Stabilization Log — `W2-M13` (`L6 NativeCodecs_Data`)

**Date:** 2027-01-02  
**Holdout / Metamorphic Executed During Stabilization:** `false` (strictly Open packs `open_01..03` only)

| Candidate | Initial Build | Open Parity (Initial) | Fix Rounds Used | Symmetric Open Polish (1/1) | Post-Polish Open Sum (ms) | Open-01 Allocs | Status |
|---|---|---|---:|---|---:|---:|---|
| `cand_a_cache_native` | PASS (first shot) | `3/3 PASS` | `0/2` | Applied (`SQLITE_CONFIG_SINGLETHREAD`, `page_size=1024`, lazy stmts, `4 KiB` zbuf, `RTLD_LAZY` TS) | `199.36` | `52` | `FROZEN_FOR_BLIND_JUDGE` |
| `cand_b_low_pause_zero_alloc` | PASS (first shot) | `3/3 PASS` | `0/2` | Applied (warm SQLite slot recycling, 8 KiB lookaside, `Z_FINISH` zlib, `@overflow(wrap)` JSON/XML) | `198.65` | `53` | `FROZEN_FOR_BLIND_JUDGE` |
| `cand_c_alt_paradigm` | PASS (post-diversity pivot) | `3/3 PASS` | `0/2` | Applied (`ts_set_allocator` 9-bucket freelist, `Z_FINISH` zlib, 8x-unrolled SHA, 1-hop facade) | `197.20` | `50` | `FROZEN_FOR_BLIND_JUDGE` |

All three candidates passed `3/3` Open parity cleanly, received symmetric Open profiling and `1` polish pass, passed post-polish `3/3` Open verification, and are SHA-256 frozen in `docs/arch/isotope/verdicts/W2_m13_pre_judge_freeze.json` prior to single-shot Blind Judge execution.
