# Independent 6-Point Zero-Trust Adversarial Review — Wave W2 Pilot Module 1 (`L0 Core_Values_GC`)

**Date:** 2027-01-02  
**Reviewer:** Independent fresh `Gemini Neon (High)` read-only Zero-Trust auditor (`isotope-zero-trust-reviewer`)  
**Scope:** `docs/contracts/w2-module-battle-methodology.md`, `docs/arch/isotope/w2_m01_core_values_gc_spec.yaml`, `scripts/bakeoff/{rusage_exec.c,judge.py,module_gates.py,extract_module_packs.py,lint_neon_brief.py,emacs_module_drivers/w2_module_drivers.el}`, `rnd/isotope_bakeoff/modules/Core_Values_GC/{brief_*.md,_reference/,cand_*/,l1_consumer_smoke/}`, `rnd/isotope_bakeoff/modules/frozen_winners/pkg_l0_core/`, `docs/arch/isotope/verdicts/W2_m01_*`, `AGENTS.md §0.2 B9`, `tasks/{10,46..53}`.

---

## Pass 1 Findings & Whole-Class Dispositions (Initial `VERDICT: REJECT`)

| ID | Severity | Defect Class & Affected Files | Whole-Class Fix & Verified Evidence |
|---|---|---|---|
| **B1** | BLOCKING | Python `fork()` inherited `~28 MiB` `hiwater_rss` floor in `judge.py:run_once` and `extract_module_packs.py:_run_emacs_with_rusage`, pinning `peak_rss_delta_kib = 0` on all `<28 MiB` Blood binaries and blinding Axis 3 RSS Pareto | Added tiny `~2 MiB` POSIX C `wait4`+`CLOCK_MONOTONIC` wrapper (`scripts/bakeoff/rusage_exec.c` -> `artifacts/benchmarks/rusage_exec`) wired into BOTH `judge.py` and `extract_module_packs.py`. Re-ran Judge on untouched pre-judge frozen `A/B/C` (`noop=2,284 KiB`, `cand_a delta=5,768 KiB`, `cand_b delta=5,608 KiB`, `cand_c delta=6,152 KiB`) and re-verified `12/12` module (`ref_good_module=3,992 KiB`, `ref_good_l0_core=8,232 KiB`, `bad_mod_11=105,532 KiB`) + `5/5` glue calibrations. |
| **B2** | BLOCKING | Unsound single-list Brent cycle termination `equal_cycle_cons` in `frozen_winners/pkg_l0_core/core_ht_eq.blood:183-216` returned false positive on unequal-period cyclic cons rings (`#1=(1 1 2 . #1#)` vs `(1 1 2 . #2=(1 1 . #2#))`) | Deleted `equal_cycle_cons` and delegated cycle hits in `equal_rec` directly to coinductive pair tracker `equal_deep_worklist(mut h, n1, n2)`; updated `FROZEN_MANIFEST.json`, synced `l1_consumer_smoke`, added both unequal-period (`false` both directions) and equal-unrolled (`true`) regressions (`cyclic_equal_sound=true`), and re-verified full 5-run Judge on patched `frozen_winners/pkg_l0_core` (`PASS 114.44ms, 0.031x, off=-0.56%, on=+13.08%, delta=5,776 KiB`). |
| **B3** | BLOCKING | `compute_pareto_analysis` in `scripts/bakeoff/module_gates.py` evaluated only 3 axes (omitting Axis 4 `trace_on_overhead_pct` and `worst_holdout_speed_ratio`) and used an over-coarse `0.1 ms` pause tolerance | Added `worst_holdout_speed_ratio` and Axis 4 `trace_on_overhead_pct` (`0.5 pp` band) to `_dominates`, tightened GC pause band from `0.1 ms` to `0.01 ms` (`10 us`), and confirmed `cand_a_cache_native` cleanly Pareto-dominates `cand_b` across all 4 axes (`pareto_frontier=[cand_a_cache_native]`, `escalation=False`). |
| **N1** | NOTE | Stale `OP_MAKE_FLOAT` arg spec in `w2_m01_core_values_gc_spec.yaml` | Synced to `a1=signed_i32_scaled_by_16, a2=mode(0=a1/16.0,1=+0.0,2=-0.0,3=NaN)`. |
| **N2** | NOTE | `lint_neon_brief.py` legacy regex narrow (`core/runtime`) & stale `7` docstring | Broadened regex to `core|cli|bootstrap|compiler|vm/`, `AGENTS.md §3`, `cand_[abc]_`, updated docstrings to `9/9`, verified `9/9` + `3/3` briefs `PASS`. |
| **N3** | NOTE | Stale `11 PoCs / 10/10` docstrings in `judge.py` & `module_gates.py` | Updated to `14 PoCs / 12/12`. |
| **N4** | NOTE | Bignum `mul`/`div` & `MOST_NEGATIVE_FIXNUM / -1` untested in `l1_consumer_smoke` | Added live tests to `smoke_l1/main.blood` (`bignum_mul_div_ok=true`). |
| **N5** | NOTE | Open polish regression bug-fix slot rule undocumented in methodology | Explicitly clarified in `docs/contracts/w2-module-battle-methodology.md`. |
| **N6** | NOTE | Downstream `L1..L6` additive API wishlist unrecorded | Recorded in `frozen_winners/pkg_l0_core/API_CONTRACT.txt` for `L1`/`L3`. |
| **N7** | NOTE | Live `git diff` production check & postmortem update | Verified `PROD_DIFF_COUNT=0` across `core/ cli/ bootstrap/ compiler/ vm/ workspace.blood` and recorded Pilot `L0` postmortem in `AGENTS.md §0.2 B9` & `C2`. |

---

## Pass 2 Independent Re-Audit Summary
- **B1..B3:** `3/3` verified closed directly on disk and in refreshed machine-measured verdicts/calibrations.
- **N1..N7:** `7/7` verified closed directly on disk.
- **6-Point Zero-Trust Checklist:** Live link PASS, real GNU Emacs 32.0.50 `.eln` oracle PASS, honest `rusage_exec` RSS + 4-axis Pareto PASS, 100% requirements & bad paths PASS, truth sync PASS, whole-class sweep + English-only hygiene + 0 production edits PASS.
- **Remaining Blocking Findings:** `0`
- **Remaining Notes:** `0`

VERDICT: ACCEPT
