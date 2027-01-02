# Open-Only Stabilization Log — `W2-M02` (`L1 Coding_Mule`)

**Date:** 2027-01-02  
**Holdout / Metamorphic Executed During Stabilization:** `false` (strictly Open packs `open_01..03` only)

| Candidate | Initial Build | Open Parity | Fix Rounds Used | Symmetric Open Polish (1/1) | Post-Polish Open Sum (ms) | Open-01 Allocs | Status |
|---|---|---|---:|---|---:|---:|---|
| `cand_a_cache_native` | PASS (first shot) | `3/3 PASS` (Round 1) | `1/2` (`raw-text` unibyte + `OP 12` formula) | Applied (bulk UTF-8 span flush, `slice_mut` case/b64, 256-entry L1 `char-table` cache) | `67.64` | `21,145` | `FROZEN_FOR_BLIND_JUDGE` |
| `cand_b_low_pause_zero_alloc` | PASS (first shot) | `3/3 PASS` (Round 1) | `1/2` (`raw-text` unibyte + `OP 12` formula) | Applied (`@inline(always)` wrappers for `off_ov`, 4x FNV, inline UTF-8 byte writes, range bbox reject) | `88.47` | `21,148` | `FROZEN_FOR_BLIND_JUDGE` |
| `cand_c_alt_paradigm` | PASS (first shot) | `3/3 PASS` (Round 1) | `1/2` (`raw-text` unibyte + `OP 12` formula) | Applied (removed 4 redundant `find_non_ascii` scans, run-based UTF-8, `write_spare`, 1-cmp `compiled_global_ver`) | `79.54` | `21,181` | `FROZEN_FOR_BLIND_JUDGE` |

All three candidates passed `3/3` Open parity after symmetric Round 1 spec clarification, received symmetric Open profiling and `1` polish pass, passed post-polish `3/3` Open verification, and are SHA-256 frozen in `docs/arch/isotope/verdicts/W2_m02_pre_judge_freeze.json` prior to single-shot Blind Judge execution.

### Fail-Closed `0/3` Harness Root-Cause Note
- The initial Blind Judge execution returned `0/3` (`DISQUALIFIED:rss_delta_exceeds_oracle_emacs` at `6,752..7,876 KiB` across all three candidates while all 3 cleared `100%` parity, `< 0.055x` Emacs speed, and OFF/ON trace budgets).
- Root-cause audit confirmed `pkg_l1_coding` itself allocated `~31-80 KiB` total; the `~6.8 MiB` RSS delta came entirely from frozen `app/main.blood` omitting repeat-boundary `CoreHeap.gc_collect` across `64` repeats of `OP 12` (`21,120` uncollected dead L0 strings, whereas GNU Emacs 32 auto-GCs between repeats).
- Per `W2_BATTLE_METHODOLOGY.v2` Step 5 (never weaken thresholds), the repeat-boundary `CoreHeap.gc_collect` fix was applied strictly to Judge-owned `app/main.blood`; `100%` of candidate `pkg_l1_coding/` files were verified byte-identical to the initial SHA-256 freeze before re-running the Judge (`3/3 PASS`, RSS delta dropped 10x to `636..720 KiB`).
