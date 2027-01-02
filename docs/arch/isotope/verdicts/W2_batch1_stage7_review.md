# Stage 7 Zero-Trust Adversarial Review — Wave W2 Batch 1 (`M02 Coding_Mule`, `M13 NativeCodecs_Data`, `M14 FFI_DynamicModules`)

**Reviewer:** Independent read-only `w2-stage7-reviewer` (`Gemini Neon (High)`, conversation `79dba4f7-8831-4de3-9cf6-0fb6fe2e025c`)  
**Date:** 2027-01-02  
**Gate:** `58` (`RETRO-W2-B1`)  
**Final Verdict:** **VERDICT: ACCEPT** (Pass 2, `0` blockers, `2` non-blocking W3 hardening notes `N7..N8`)

---

## Pass 1 Summary (`VERDICT: REJECT` — 3 Blockers, 4 Majors, 6 Minors)

| Finding | Severity | Root Cause Caught on Disk |
|---|---|---|
| `B1` | BLOCKER | Stale `W2_m13` verdict YAML predated negative-ON clamp; `W2_m02` promoted `cand_a` while `pareto_tradeoff_escalation: true`; `W2_BATTLE_METHODOLOGY.v2` (`0.005x`) disagreed with `module_gates.py` (`2%` relative); `judge.py:981` fell back to `qualified[0]` under `--require-winner`. |
| `B2` | BLOCKER | `scripts/bakeoff/glue_gates.py:487` missed bare `ffi: Ffi {` smuggling; `judge_module_calibration.json` (`12/12`) lacked a planted-bad bare `ffi: Ffi {` fixture. |
| `B3` | BLOCKER | C11 safety gaps: unchecked `SIZE_MAX - sizeof(TsPoolHdr)` in `ts_pool_malloc`/`realloc` and unchecked `size_t -> int / uint32_t` truncation in `unified_codec_engine.c` (`sqlite3_bind_text`, `xmlCtxtReadMemory`, `ts_parser_parse_string`); failed `emacs_module_init` `dlclose` without rolling back newly registered `funcs`/`uptrs`/`syms` and unchecked `uint32_t aux` truncation in `dm_runtime.c`. |
| `M1` | MAJOR | `dm_make_global_ref` stored dangling per-call arena/scratch references for `DM_VAL_CONS` and `DM_VAL_VEC_VIEW`. |
| `M2` | MAJOR | Global Tree-Sitter pool `g_ts_chunks` in `unified_codec_engine.c` was never freed and default `ts_set_allocator` never restored on destroy. |
| `M3` | MAJOR | `frozen_winners/pkg_l1_coding/API_CONTRACT.txt:19` still held pre-Round-1 `raw-text-unix` description contradicting Emacs 32 and winner code. |
| `M4` | MAJOR | Truth-sync staleness in `W2_HANDOFF_CONTEXT.md`, `00_index.md`, and `AGENTS.md` roadmap table. |
| `N1..N6` | MINOR | Minor comment drift (`N1`), JSON exponent/`has_name` edge cases (`N2`), mid-loop root cleanup and missing-func fault code (`N3`), `W2_m02_pre_judge_freeze.json` audit trail (`N4`), trace sink uniformity (`N5`), prod diff shell verification (`N6`). |

---

## Pass 2 Remediation Audit Matrix (`VERDICT: ACCEPT`)

| ID | Verification Evidence Confirmed on Disk | Status |
|---|---|---|
| **B1** | `module_gates.py:920-965` implements clamped `max(0.0, trace_on_overhead_pct)` + mechanical Axis-4 effective traced-ON dominance (`traced_a <= traced_b * 0.98` within `< 15%` budget); `judge.py:981` sets `winner = pareto["pareto_dominant_winner"]` (fail-closed under `--require-winner`); `w2-module-battle-methodology.md` aligned (`2%` relative Axis 1 tie band + Axis 4 rule + `13/13`). Re-judged ALL 3 Batch 1 modules (`5x` interleaved, `--require-winner` exit `0`, `pareto_tradeoff_escalation: false`): `Coding_Mule` -> **`cand_a_cache_native`** (`108.09 ms`, `0.041x`, `616 KiB` delta, `off=-0.37%`, `on=+4.42%`); `NativeCodecs_Data` -> **`cand_c_alt_paradigm`** (`307.17 ms`, `0.202x`, `2,776 KiB` delta, `off=+0.80%`, `on=-0.95%`); `FFI_DynamicModules` -> **`cand_b_low_pause_zero_alloc`** (`112.07 ms`, `0.032x`, `588 KiB` delta, `off=-0.18%`, `on=+1.49%`). | **CLOSED** |
| **B2** | `glue_gates.py:483` widened to `ffi\s*:\s*(?:\.Some\b|Ffi\s*\{)`; added `calibration/bad_mod_13_bare_ffi_smuggle/`; re-verified `JUDGE_PLANTED_BAD_MODULE_OK 13/13` and `JUDGE_PLANTED_BAD_GLUE_OK 5/5`. | **CLOSED** |
| **B3** | `unified_codec_engine.c` (`frozen_winners/` + `cand_c` + `consumer_smoke`) adds `SIZE_MAX - sizeof(TsPoolHdr)` and `INT_MAX`/`UINT32_MAX` guards; `dm_runtime.c` (`frozen_winners/` + `cand_b` + `consumer_smoke`) adds pre-`init_fn` snapshot & pre-`dlclose` rollback plus `UINT32_MAX` `aux` guards. Both consumer smokes re-built and re-verified (`ok: true`); `FROZEN_MANIFEST.json` SHA-256 maps synced (`stage7_b3_c11_safety_fix_applied: true`). | **CLOSED** |
| **M1** | `dm_runtime.c:558-562` rejects ephemeral `DM_VAL_CONS`/`DM_VAL_VEC_VIEW` cleanly with `SYM_WRONG_TYPE`. | **CLOSED** |
| **M2** | `unified_codec_engine.c:61-75,350-358,1736` tracks `g_ts_active_ctx`, frees `g_ts_chunks`, zeroes `g_ts_fl`, and restores `ts_set_allocator(malloc, calloc, realloc, free)`. | **CLOSED** |
| **M3** | `pkg_l1_coding/API_CONTRACT.txt:20` corrected to exact Emacs 32 `raw-text-unix` unibyte semantics and synced into `frozen_winners/` and both Batch 2 `_reference/pkg_l1_coding/` workspaces. | **CLOSED** |
| **M4** | `W2_HANDOFF_CONTEXT.md`, `00_index.md`, `AGENTS.md` (§0.2 `B10` + roadmap), and `e2e_fixtures/module_manifest.json` (`oracle_version=2.4.0`, `14/14` modules, `84/84` packs) fully truth-synced. | **CLOSED** |
| **N2..N6** | JSON `1e3` int scaling + duplicate non-string `"name"` reset (`N2`), `dm_call_neg_fault` `DM_ERR_SIGNAL` + mid-loop root cleanup (`N3`), `W2_m02_pre_judge_freeze.json` explicit audit note (`N4`), `PROD_DIFF_COUNT=0` and `ENGLISH_CHECK checked=154 cyrillic_hits=[]` (`N6`) all verified. | **CLOSED** |

---

## Non-Blocking Notes (Deferred to W3 Integration)
- `N7`: Reset `g_ts_alloc_installed` on `ts_parser_new()`/`ts_parser_set_language()` error branch in `ensure_treesit_c` when `g_ts_active_ctx == 0`.
- `N8`: Tag `dm_uptr_slot` with init-generation ID so rollback on a second dynamic module's failing `emacs_module_init` also covers free-list-reused slots `< prev_uptr_count`.

**VERDICT: ACCEPT**
