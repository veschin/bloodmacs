# Isotope — V5 Strict 8-Stage Lifecycle & Code Bake-Offs Index

1. **Read first (empty-session entrypoint — zero prior chat history required):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust contract, **§0.0 Mandatory 8-Stage Engineering Lifecycle** including Adversarial Research Critique, **§0.2 Living Postmortem** incl. `B8` W2-P0 & `B9` Pilot `L0` traps, Blood 0.0.22 taboos, Owner communication rules).
   - **[docs/arch/isotope/W2_HANDOFF_CONTEXT.md](docs/arch/isotope/W2_HANDOFF_CONTEXT.md)** (**ACTIVE COLD-START DOSSIER FOR WAVE W2 SCALE (`54..73 -> 10`):** frozen `W2_BATTLE_METHODOLOGY.v2`, 6-batch topological parallelism, `4/14` modules frozen [`L0 Core_Values_GC`, `L1 Coding_Mule`, `L6 NativeCodecs_Data`, `L6 FFI_DynamicModules`], `rusage_exec` true-RSS Judge `13/13`, 4-axis Pareto analysis, Mid-Wave `L3` & Post-W2 `L6` Glue Revision Gates).
   - [docs/contracts/isotope-bakeoff.md](docs/contracts/isotope-bakeoff.md), [docs/contracts/neon-pack-brief.md](docs/contracts/neon-pack-brief.md), & [docs/contracts/w2-module-battle-methodology.md](docs/contracts/w2-module-battle-methodology.md) (`W2_BATTLE_METHODOLOGY.v2` FROZEN + `NEON_PACK_BRIEF_CONTRACT.v1` `9/9` clean-room brief governance).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`), [TODO.md](TODO.md) (generated from atomic `tasks/*.toml`), [card.json](card.json).

2. **Completed Wave `W0` (`01..08`, `13..22` — ALL `DONE`, Gate `G08` CLOSED):**
   - Final Sign-Off: [docs/arch/isotope/verdicts/W0_foundation_signoff.yaml](docs/arch/isotope/verdicts/W0_foundation_signoff.yaml)
   - Bottom-Up 100% Ownership Map (`14` acyclic modules, `1,525` DEFUNs + `2` GC watchers + `97` active Linux C-files, `0` orphans, `6/6` `XC-01..06`, `5/5` `PD-01..05`): [docs/arch/isotope/module_ownership_map.yaml](docs/arch/isotope/module_ownership_map.yaml)
   - Empirical Blind-Spot Inventory (`1,014/1,412` live C-primitives hit via isolated Clang `llvm-cov`, `303/305` working Doom pkgs, `4/4` non-batch contours, `5/5` `META-01..05`): [e2e_xray_out/coverage_gaps.yaml](e2e_xray_out/coverage_gaps.yaml)
   - Globally Disjoint W0 Open/Holdout Fixtures (`36` globally Open + `25` globally Hidden Holdout = `61` unique source records / `56` independent scenarios, `0` cross-module overlap, `14/14` modules verified): [e2e_fixtures/manifest.json](e2e_fixtures/manifest.json)

3. **Completed Wave `W1` (`23..32`, `09` — ALL `DONE`, Gate `G09` CLOSED):**
   - Four-Way Stage 4 Competing Neon Glue Bake-Off (`G1..G4`, `5` runs each, Open + Holdout + live `(N+1)`): [docs/arch/isotope/verdicts/W1_stage4_poc_selection.yaml](docs/arch/isotope/verdicts/W1_stage4_poc_selection.yaml)
   - Locked Glue Verdict (`winner_skeleton`: `538.51 ms`, `-1.642%` OFF vs paired `app_raw`, `+12.177%` ON across `67.90M` Open events, `27,352 KiB` RSS, `220` syscalls, `0` SCC cycles, `0` `HostState`, live `(N+1)` `0` core edits, `ok: 0 lint findings`): [docs/arch/isotope/verdicts/W1_glue_verdict.yaml](docs/arch/isotope/verdicts/W1_glue_verdict.yaml)
   - Productionized 14-Module Glue Skeleton: `rnd/isotope_bakeoff/glue/winner_skeleton/`

4. **Completed Wave `W2-P0` (`33..45` — ALL `DONE`, Gate `G45` CLOSED):**
   - Final Sign-Off: [docs/arch/isotope/verdicts/W2_p0_oracle_signoff.yaml](docs/arch/isotope/verdicts/W2_p0_oracle_signoff.yaml)
   - Stage 4 Empirical Oracle Selection (`O1..O3` bake-off -> `O2_typed_bop1_eln_dual_driver` won at `0.134 ms` / `0.107%` ingest): [docs/arch/isotope/verdicts/W2_p0_stage4_poc_selection.yaml](docs/arch/isotope/verdicts/W2_p0_stage4_poc_selection.yaml)
   - Executable Real-Emacs-32 14-Module Manifest (`oracle_version=2.4.0`, `14/14` modules, `84` 2x-deterministic packs = `3` Open + `2` Holdout + `1` Metamorphic per module, real `os.wait4` RSS + delta RSS, `0` duplicate checkpoints, `0` overlap, `0` W0 split drift via append-only [e2e_fixtures/global_split_lock.json](e2e_fixtures/global_split_lock.json)): [e2e_fixtures/module_manifest.json](e2e_fixtures/module_manifest.json)
   - Isolated PGTK 32.0.50 Xvfb Oracle (`artifacts/oracle/install-pgtk/bin/emacs`, `84/84` default PGTK DEFUNs live, `6/6` distinct 2x-verified offscreen Cairo PNG/SVG profiles, zero owner desktop impact): [scripts/e2e_xray/run_pgtk_xvfb_suite.py](scripts/e2e_xray/run_pgtk_xvfb_suite.py) + [e2e_xray_out/nonbatch_pgtk_suite.json](e2e_xray_out/nonbatch_pgtk_suite.json)
   - Hardened Sequential Blood 0.0.22 Judge (`10/10` `--planted-bad-module`, `5/5` `--planted-bad-glue`, `5/5` `--planted-bad`, `5x` interleaved `(raw, off, on)`, 3-class Emacs speed + dual RSS/delta floors, lexer-grade trace stripping, comment/raw-string-stripped `caps:[]` / `Dep` / `src:` / `0-SCC` / god-struct / non-target + `app/` SHA-256 freeze, `execve == 1` on all `batch_pure` Open+Holdout): [scripts/bakeoff/judge.py](scripts/bakeoff/judge.py) + [scripts/bakeoff/module_gates.py](scripts/bakeoff/module_gates.py) + [scripts/bakeoff/glue_gates.py](scripts/bakeoff/glue_gates.py)
   - Unbiased Neon Pack Brief Governance (`7/7` `--planted-bad` PASS): [docs/contracts/neon-pack-brief.md](docs/contracts/neon-pack-brief.md) + [scripts/bakeoff/lint_neon_brief.py](scripts/bakeoff/lint_neon_brief.py)
   - Independent Stage 7 Review (`Pass 3 ACCEPT`, `9/9` red-team blocking findings `B1..B9` + `5/5` notes `N1..N5` closed): [docs/arch/isotope/verdicts/W2_p0_stage7_adversarial_review.md](docs/arch/isotope/verdicts/W2_p0_stage7_adversarial_review.md)

5. **Completed Wave `W2-M01` Pilot (`46..53` — ALL `DONE`, Gate `G53` CLOSED — `L0 Core_Values_GC` WON & FROZEN):**
   - Final Pilot Sign-Off: [docs/arch/isotope/verdicts/W2_m01_pilot_signoff.yaml](docs/arch/isotope/verdicts/W2_m01_pilot_signoff.yaml)
   - Owner-Approved Methodology & L0 Spec: [docs/contracts/w2-module-battle-methodology.md](docs/contracts/w2-module-battle-methodology.md) + [docs/arch/isotope/w2_m01_core_values_gc_spec.yaml](docs/arch/isotope/w2_m01_core_values_gc_spec.yaml)
   - Upgraded `BOP1` v2 Oracle (`oracle_version=2.2.0`), True Child RSS Wrapper (`scripts/bakeoff/rusage_exec.c`), 4-Axis Pareto Judge (`12/12` `--planted-bad-module`, `5/5` `--planted-bad-glue`), & Clean-Room Brief Linter (`9/9`): [scripts/bakeoff/module_gates.py](scripts/bakeoff/module_gates.py) + [scripts/bakeoff/judge.py](scripts/bakeoff/judge.py) + [scripts/bakeoff/lint_neon_brief.py](scripts/bakeoff/lint_neon_brief.py)
   - Unanimous 4-Axis Pareto Winner (`cand_a_cache_native`: `113.42 ms` = `0.0304x` vs GNU Emacs 32 `.eln` `3,732.98 ms`, worst Holdout `0.0309x`, `gc_max=0.106 ms`, `peak_rss=8,052 KiB` / `delta=5,768 KiB` vs Emacs `55,432 KiB`, `off=+0.04%`, `on=+12.76%`, `cv=0.756%`; `cand_b` PASS 2nd `128.98 ms`; `cand_c` DQ `off=+2.15%`): [docs/arch/isotope/verdicts/W2_m01_core_values_gc_verdict.yaml](docs/arch/isotope/verdicts/W2_m01_core_values_gc_verdict.yaml)
   - Frozen Immutable `L0` Winner Package & Live `L1` Consumer Smoke (`ok=true`, raw `0x00+0x80..0xFF`, `weak 201->1`, `cyclic_equal_sound=true`, `bignum_mul_div_ok=true`): `rnd/isotope_bakeoff/modules/frozen_winners/pkg_l0_core/` + [docs/arch/isotope/verdicts/W2_m01_l1_smoke_report.json](docs/arch/isotope/verdicts/W2_m01_l1_smoke_report.json)
   - Independent Stage 7 Review (`Pass 2 ACCEPT`, `3/3` blocking `B1..B3` + `7/7` notes `N1..N7` closed): [docs/arch/isotope/verdicts/W2_m01_stage7_adversarial_review.md](docs/arch/isotope/verdicts/W2_m01_stage7_adversarial_review.md)

6. **ACTIVE WAVE — Wave `W2` Scale `L1..L6` (`54..73` -> `10` `WAVE-EXIT W2`, `4/14` Modules Won & Frozen) & Downstream Iterative 8-Stage Gates (`11..12`):**
   - **Task `54` (`DONE`):** Frozen `W2_BATTLE_METHODOLOGY.v2`, FFI Judge hardening (`13/13` module + `5/5` glue + `9/9` brief linter), and Batch 1 `BOP1` v2 oracles (`Coding_Mule`, `NativeCodecs_Data`, `FFI_DynamicModules`).
   - **Batch 1 (`55`, `56`, `57` ALL `DONE` -> `58 RETRO-W2-B1` ACTIVE):** `L1 Coding_Mule` (`cand_a_cache_native` frozen), `L6 NativeCodecs_Data` (`cand_c_alt_paradigm` frozen), `L6 FFI_DynamicModules` (`cand_b_low_pause_zero_alloc` frozen) -> independent Stage 7 review + Batch 2 `BOP1` v2 oracles (`oracle_version=2.4.0`).
   - **Batch 2 (`59 || 60` -> `61 RETRO-W2-B2`):** `L2 Buffer_Text_Markers` || `L2 VFS_Files` (depend on frozen `L0, L1`).
   - **Batch 3 (`62 || 63` -> `64 RETRO-W2-B3`):** `L3 TextProps_Overlays` || `L4 Runtime_EventLoop` (depend on frozen `L0..L2`).
   - **Batch 4 (`65` -> `66 MID-WAVE L0..L3 GLUE REVISION GATE`):** `L3 Search_Syntax` + Mid-Wave Glue Revision Gate aligning `winner_skeleton/` to `L0..L3`.
   - **Batch 5 (`67 || 68` -> `69 RETRO-W2-B5`):** `L4 ElispVM_Eval` || `L5 Display_Core`.
   - **Batch 6 (`70 || 71 || 72` -> `73 POST-W2 FINAL L0..L6 GLUE REVISION GATE` -> `10 WAVE-EXIT W2`):** `L5 Input_CmdLoop` || `L5 Observability_Dump` || `L6 GUI_PGTK_Fonts` -> `W2_all_modules_verdict.yaml`.
   - `11` (`W3-SLICE`, waits on `G10`): Full 8-Stage Lifecycle for Wave W3 (Integrated Vertical Slice Prototype with all empirically won branches, revised glue, & live tracer).
   - `12` (`EPIC-EXIT V5 FINAL`, waits on `G11`): Final evidence-only Isotope Architecture, audited C4/D2 diagrams, and ADRs wired into the live project contour.

7. **Immutable Archives & Read-Only Inputs:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`, `archive/v4-as-is-e2e-xray`, `artifacts/audit/v3_passports.tar.gz`.
   - Read-only oracles & platform specs (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.
