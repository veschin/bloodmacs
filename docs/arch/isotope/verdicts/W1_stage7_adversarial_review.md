# Wave W1 Stage 7 — Independent Zero-Trust Adversarial Review (Pass 1)

- **Task:** `32` (`W1 Stage 7 — Adversarial Review`, Gate `G32`)
- **Date:** 2027-01-02
- **Reviewer Role:** Fresh Independent Zero-Trust Adversarial Reviewer (did NOT author any Wave W1 code, fixtures, judge gates, or docs)
- **Verification Mode:** Strictly read-only disk, Python, and Git inspections (zero `blood build` / `blood check` / `blood test` invocations; zero mutations outside this verdict file)
- **Verdict:** **`VERDICT: REJECT`** (4 blocking findings `B1..B4` + 3 non-blocking hardening items `NB1..NB3` requiring remediation before Pass 2 sign-off and `G32` closure)

---

## Executive Summary

The core Wave W1 engineering foundation — the 14-module acyclic `winner_skeleton/` (`L0..L6`, `0` SCC cycles, `caps: []` on all 14 core packages, zero `HostState`, zero `std.sys`, zero `extern`, zero hardcoded `9473`, genuine `StepOutcome` upward re-entrant hooks, read-only abort/rollback, split-store GC `visit_roots`, paired uninstrumented `app_raw`, and fair unrigged `G1..G4` competition), the globally disjoint `4` Open / `3` Hidden Holdout glue fixtures (`0` cross-module overlap), zero production code mutations, and English-only hygiene — **passed independent verification cleanly**.

However, ruthless 6-point Zero-Trust verification uncovered **4 blocking defects** that prevent accepting Wave W1 on Pass 1:
1. **`B1` (Blocking — Factual Root-Cause Error & Unrecorded Metric in `AGENTS.md §0.2 B7`):** Claims `G2` failed (`+16.23%..+18.15%` ON) due to writing 24-byte `TraceRec` structs into `Vec<Cell<TraceRec>>`, whereas `G2` (`rnd/isotope_bakeoff/glue/g2_service_tracebus_hybrid/pkg_l0_core/core.blood:29-64`) contains **no `TraceRec` struct at all** and already uses packed 8-byte `Vec<std.cell.Cell<u64>>`; `+16.23%` does not appear in any W1 verdict or calibration artifact on disk.
2. **`B2` (Blocking — Stale & Overstated Truth-Sync Numbers Across W1 Docs):** `W2_HANDOFF_CONTEXT.md` cites stale calibration figures (`ref_good_glue 84.56 ms, -1.13% OFF, +11.15% ON`) that contradict committed `e2e_fixtures/judge_glue_calibration.json` (`84.63 ms` raw / `83.63 ms` off / `169.03 ms` total, `-1.181%` OFF, `+10.873%` ON); furthermore, `W2_HANDOFF_CONTEXT.md`, `W1_stage5_impl_slicing_plan.md`, and `AGENTS.md §0.2 B7` all cite `68M+` Open trace events whereas exact Open totals are `67,620,000` (`67.62M`) `min_trace_events` and `67,897,200` (`67.90M`) actual `winner_skeleton` events (`< 68M`).
3. **`B3` (Blocking — Premature Gate Closure in `00_index.md` & Stale `card.json`):** `00_index.md` prematurely declares `Completed Wave W1 (23..32, 09 — ALL DONE, Gate G09 CLOSED)` and `10 W2-SLICE UNLOCKED!` while `Task 32` is still `active` (`[-]`), `Task 09` (`G09`) is still `pending` (`[ ]`), and `Task 10` remains locked behind `G09`; `card.json` is simultaneously stale at W1 Stages 1–3 (`"Ready for Stage 4 (Task 28)"`).
4. **`B4` (Blocking — Mechanical Anti-Theater Loopholes in `scripts/bakeoff/glue_gates.py`):** `check_scc_and_layers` and `check_hoststate_monolith` scan ONLY candidate-declared `meta["core_packages"]` without rejecting unlisted workspace members (enabling a hidden monolith/cycle package outside `core_packages` that also evades the `(N+1)` SHA-256 core freeze), and `glue_gates.py` omits static checks banning `std.sys`, `needs { ... Stdio/Fs/Poll }`, and `extern` inside `caps: []` core packages despite `w1_stage1_analytics.yaml` (`caps_empty_caveat`) and `AGENTS.md §4 #8`.

---

## 6-Point BP-07 Zero-Trust Audit Results

### Point 1: Live Link & Zero Theater / Zero Orphans — **PASS (with `B3` truth-sync caveat)**

Inspected files:
- `scripts/bakeoff/judge.py` (979 lines): `--domain glue` and `--planted-bad-glue` dynamically import and delegate directly to `scripts/bakeoff/glue_gates.py`.
- `scripts/bakeoff/glue_gates.py` (885 lines): imports `extract_glue_fixtures` as `glue_oracle` for exact unseen `(N+1)` digest computation and `build_c_oracle` for glue calibration.
- `scripts/bakeoff/extract_glue_fixtures.py` (605 lines): generates and verifies `e2e_fixtures/glue_manifest.json` + `4` Open + `3` Holdout fixtures directly against `e2e_fixtures/manifest.json`.
- `rnd/isotope_bakeoff/glue/winner_skeleton/`: inspected `workspace.blood`, `glue_candidate.json`, `app/*`, `app_raw/*`, and all `14` core packages (`pkg_l0_core` through `pkg_l6_ffi`).
  - **Core package isolation (verified programmatically across all 14 packages):**
    - All `14/14` core packages declare `caps: []`.
    - `0` occurrences of `std.sys`, `extern`, `HostState`/`MonolithState`/`GodState`, or hardcoded `9473` inside any of the 14 core packages.
    - All `14/14` core packages are declared in `workspace.blood`, listed in `glue_candidate.json`, and depended on by both `app/package.blood` and `app_raw/package.blood`.
    - `winner_skeleton` vs `g3_generic_mono_edge_ring` diff verified: changes are strictly lint cleanups (`@derive(Copy)` on pure scalar structs + removal of redundant `@overflow(wrap)` annotations), preserving the exact winning `<T: TraceSink>` + `StepOutcome` + `visit_roots` + `fn_registry` architecture.
- Fair competition check across `G1..G4`: inspected `pkg_l4_eval/eval.blood` and `pkg_l0_core/core.blood` in `g1_direct_bool_fnptr`, `g2_service_tracebus_hybrid`, and `g4_handle_command_bus`. All 4 candidates are genuine, distinct Blood 0.0.22 architectures implementing the same 7-phase spec with zero synthetic handicapping (`core_std_sys=0`, `core_pkgs=14` on all 4).
- `todo.py audit-links` exited `0`: all done W1 tasks (`23..31`) have zero `MISSING_FILES` / `MISSING_LINKS`; only active `32` (awaiting this review file) and future downstream gates (`10..12`) list future verdict outputs.

### Point 2: Real Oracle & Paired Uninstrumented Baseline Honesty — **PASS**

Inspected `scripts/bakeoff/extract_glue_fixtures.py`, `scripts/bakeoff/glue_gates.py`, `e2e_fixtures/glue_manifest.json`, `e2e_fixtures/manifest.json`, and `rnd/isotope_bakeoff/glue/winner_skeleton/{app,app_raw}/main.blood`:
- **Global Open/Holdout disjointness (`0` leakage):**
  - W0 `e2e_fixtures/manifest.json` contains `61` unique `source_id`s (`36` globally Open, `25` globally Hidden Holdout).
  - All `4` glue Open fixtures (`glue_open_01_snippets_wgrep` -> `w2_08_snippets_wgrep_workflow` span 12, `glue_open_02_magit_session` -> `e2e_magit_dev_session` span 10, `glue_open_03_doom_editing_nav` -> `w0_doom_cluster_01_editing_navigation` span 11, `glue_open_04_doom_tools_lsp` -> `w0_doom_cluster_04_tools_git_lsp_ui` span 11) belong strictly to W0's `open` split.
  - All `3` glue Holdout fixtures (`glue_holdout_01_org_markdown` -> `w2_02_org_contrib_calfw_markdown` span 12, `glue_holdout_02_flycheck_jsonrpc` -> `w3_04_checkers_flycheck_packagelint_jsonrpc` span 12, `glue_holdout_03_unicode_bidi_stress` -> `w0_core_unicode_bidi_stress` span 11) belong strictly to W0's `holdout` split.
  - `extract_glue_fixtures.py` self-checks its C reference oracle against a pure-Python oracle bit-for-bit on small rounds including the `(N+1)` extension path.
- **Paired uninstrumented OFF baseline (no self-baseline theater):**
  - `glue_gates.py:553-623` builds TWO distinct binaries (`bin_raw` from `app_raw.main` and `bin_traced` from `app.main`), runs `bin_raw` on Open fixtures (`open_raw`), runs `bin_traced` OFF on Open (`open_off`) and Holdout (`holdout_off`), and enforces `((off_ms - raw_ms) / raw_ms) * 100.0 <= 1.0%`.
  - In `winner_skeleton/app_raw/main.blood`, `run_raw` calls `pkg_l4_eval.run_kernel_loop_raw` with zero `TraceSink` type parameter, zero `emit_hot`/`emit_boundary` calls, and zero `ext_reg` wiring — a genuine uninstrumented baseline.
- **ON `< 15.0%` + `min_trace_events` enforcement:**
  - `glue_gates.py:604-627` checks `got_ev >= min_trace_events` (`kernel_rounds + edge_rounds` on every Open fixture) and rejects `trace_on_pct >= 15.0` (`tracer_on_overhead_exceeded`).
- **Live `(N+1)` injection & SHA-256 core freeze:**
  - `glue_gates.py:372-496` hashes all files under `core_packages` before patching (`before_hashes`), generates unseen Judge-owned `pkg_nplus1` (`op_id=9473`, `mul=37`, `add=19`, `ext_rounds=100_000`), patches ONLY `workspace.blood`, `app/package.blood`, and `app/ext_wiring.blood` (`// @ISOTOPE_EXT_REGISTER`), asserts `before_hashes == after_hashes` (`28/28` core files frozen, `0` mutated), rebuilds sequentially, and verifies the unseen Holdout digest `ccf34ba651258649` (`ops=230000`).

### Point 3: Honest Perf & Calibration Proof — **PASS (with `NB1`/`NB3` observations)**

Inspected `e2e_fixtures/judge_glue_calibration.json`, `e2e_fixtures/judge_calibration.json`, `docs/arch/isotope/verdicts/W1_stage4_poc_selection.yaml`, `docs/arch/isotope/verdicts/W1_glue_verdict.yaml`, and `rnd/isotope_bakeoff/glue/calibration/*`:
- **W0 `--planted-bad` (`e2e_fixtures/judge_calibration.json`):** `ok: true`, `ref_good_passed: true`, `planted_bad_caught: 5/5` (`bad_01_wrong_output` -> `parity_open_mismatch`, `bad_02_holdout_overfit` -> `parity_holdout_mismatch`, `bad_03_build_fail` -> `build_failed`, `bad_04_nonzero_crash` -> `runtime_crash_or_nonzero`, `bad_05_tracer_overhead` -> `tracer_overhead_exceeded` at `+58.397%`).
- **W1 `--planted-bad-glue` (`e2e_fixtures/judge_glue_calibration.json`):** `ok: true`, `ref_good_passed: true` (`raw_open=84.6324 ms`, `off_open=83.6329 ms`, `total=169.0294 ms`, `-1.181%` OFF, `+10.873%` ON), `planted_bad_caught: 5/5`:
  - `bad_glue_01_scc_cycle` -> `scc_cycle_detected` (mutual `pkg_l2_kernel <-> pkg_l4_upper` cycle + upward layer violation).
  - `bad_glue_02_hoststate_monolith` -> `hoststate_monolith_detected` (`HostState` struct mixing 5 domain clusters in `pkg_l0_core`).
  - `bad_glue_03_tracer_off_tax` -> `tracer_off_overhead_exceeded` (`+53.366%` OFF vs `raw_open`).
  - `bad_glue_04_tracer_on_bloat` -> `tracer_on_overhead_exceeded` (`+257.426%` ON).
  - `bad_glue_05_nplus1_core_edit` -> `nplus1_extension_failed` (missing `// @ISOTOPE_EXT_REGISTER` anchor — see `NB1` below).
- **Stage 4 Four-Way Bake-Off (`W1_stage4_poc_selection.yaml`, 5 runs/fixture, `--with-strace`):**
  - `g3_generic_mono_edge_ring`: **PASS** (`535.8296 ms`, `-0.783%` OFF, `+11.686%` ON, `27,228 KiB` RSS, `220` syscalls, `3,378.593 ms` build, `0` SCC, `0` HostState, live `(N+1)` `PASS` at `2.2804 ms` with `28/28` frozen / `0` mutated).
  - `g1_direct_bool_fnptr`: **FAIL** (`tracer_off_overhead_exceeded`: `+5.26% > 1.0%`; `558.9643 ms`).
  - `g2_service_tracebus_hybrid`: **FAIL** (`tracer_on_overhead_exceeded`: `+18.148% >= 15.0%`; `528.408 ms`, `-2.404%` OFF, `1.2327 ms` `service_layer` `(N+1)`).
  - `g4_handle_command_bus`: **FAIL** (`tracer_off_overhead_exceeded`: `+7.398% > 1.0%`; `7,177.1187 ms`, `13.39x` slower than `G3`).
- **Final Verdict (`W1_glue_verdict.yaml`, 5 runs/fixture, `--with-strace`):**
  - `winner_skeleton`: **PASS** (`535.8311 ms` = `306.9864 ms` Open + `228.8447 ms` Holdout, `raw_open=311.2626 ms`, `on_open=342.5772 ms`, `-1.374%` OFF, `+11.594%` ON, `27,180 KiB` RSS, `220` syscalls, `3,385.177 ms` build, `0` SCC, `0` HostState, live `(N+1)` `PASS` at `2.2914 ms` with `28/28` frozen / `0` mutated). No cherry-picking or moving goalposts detected.

### Point 4: 100% Requirements, Bad Paths & 8-Stage Compliance — **PASS**

- `scenarios/v5-w1-glue-bakeoff-gate.feature`: `@bad` and `@happy` P0 W1 scenarios intact and linked via `tasks/09`.
- `tasks/23..32`: Full 8-Stage lifecycle present (`23` Analytics -> `24`/`25` Research -> `26` Adversarial Critique -> `27` 3-Pass Design -> `28` Stage 4 Prototyping/Bake-Off -> `29` Stage 5 Slicing -> `30`/`31` Stage 6 Impl -> `32` Stage 7 Active Review -> `09` Stage 8 Pending WAVE-EXIT W1). All closed tasks (`23..31`) carry recorded `evidence` and ledger entries.
- `docs/arch/isotope/verdicts/W1_stage2_research_critique.yaml`: verified **5 explicit `KILL` verdicts** (`G-B`, `O4-alone`, `E4`, `U-DeferredOnly`, `T1-SelfBaseline`), 4 `KEEP`, 5 `COMBINE`, and **5 `META-W1-01..05` blind spots** with concrete mandatory closures.
- `docs/arch/isotope/w1_stage3_solution_design.md`: verified **3 explicit incremental passes** (Pass 1 initial sketch -> Pass 2 catching 5 concrete defects `P1-1..P1-5` -> Pass 3 fresh-agent readiness, calibration, and disqualification tightening).
- `winner_skeleton/` live behavioral paths verified directly in Blood sources:
  - **14 core packages (`L0..L6`), `0` SCC cycles** (`glue_gates.check_scc_and_layers` returned `{'ok': True, 'core_package_count': 14, 'edge_count': 27, 'non_trivial_sccs': 0, 'violations': []}`).
  - **Upward re-entrant hooks:** `pkg_l2_buffer/buffer.blood:34-55` yields `.YieldHook` (`HOOK_BEFORE_CHANGE_OK` / `HOOK_AFTER_CHANGE`) into `pkg_l4_eval/eval.blood:64-93`, which re-entrantly mutates `props.apply_after_change` and `buf.xor_marker`; `pkg_l2_vfs/vfs.blood:20-26` yields `HOOK_FILE_NAME_HANDLER` into `app/main.blood:55-64` (`ev.handle_vfs_hook` -> `vfs.commit_handler`).
  - **Read-only non-local abort/rollback:** `pkg_l2_buffer/buffer.blood:35-37` yields `HOOK_BEFORE_CHANGE_ABORT` BEFORE mutating `b.bytes`/`b.point`/`b.mod_tick`; `pkg_l4_eval` returns `.SignalErr(ERR_READ_ONLY_ABORT)` and `buf.record_abort()` increments only `aborted_edits`.
  - **Split-store GC root sweep:** `pkg_l4_eval/eval.blood:99-107` creates `RootAccumulator`, invokes `visit_roots` across `buf`, `props`, `search`, `ev`, calls `heap.sweep(racc.finish())`, and fires `ev.on_post_gc(gd)` without `pkg_l0_core` importing any higher layer.

### Point 5: Truth Sync & Zero Production Mutation — **FAIL (`B1`, `B2`, `B3`)**

Read-only command outputs observed verbatim:
- `git diff --name-only core/ cli/ bootstrap/ compiler/ vm/ workspace.blood | wc -l` -> **`0`** (`PASS`, zero production mutations; `git status --short core/ cli/ bootstrap/ compiler/ vm/ workspace.blood emacs/ artifacts/oracle/` -> empty).
- `python3 scripts/bakeoff/extract_fixtures.py --verify-all-modules` -> **`EXIT=0`** (`VERIFICATION PASSED: 14/14 modules verified (unique_open=36, unique_holdout=25, global_cross_module_overlap=0, 0 SHA-256 mismatches, pgtk_only_defuns=86 tagged ORACLE_BLOCKED_NEEDS_PGTK_32_0_50)`).
- `python3 scripts/bakeoff/extract_glue_fixtures.py --verify` -> **`EXIT=0`** (`GLUE_FIXTURES_OK open=4 holdout=3 global_overlap=0`).
- `python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs validate` -> **`EXIT=0`** (`Valid TZ, TODO, task files, scenarios, contracts, card and ledger.`).
- `W2_HANDOFF_CONTEXT.md` 14-module roster table vs `module_ownership_map.yaml` & `e2e_fixtures/manifest.json`: all 14 module IDs, layers, DEFUN counts, and Open/Holdout counts match 1:1.
- **HOWEVER, 3 truth-sync failures (`B1`, `B2`, `B3`) were caught** — detailed under Blocking Findings below.

### Point 6: Whole-Class Defect Sweep & Hygiene — **FAIL (`B4`, plus `B1` in `AGENTS.md §0.2`)**

- **Leftover `.blood/` / build artifacts inside `rnd/isotope_bakeoff/glue/`:** `0` found (`PASS`). (One W0 artifact `rnd/isotope_bakeoff/w0_discovery_pocs/p3_trampoline/subr_trampoline.so` exists outside `glue/`.)
- **Cyrillic sweep across all W1 repository artifacts** (`00_index.md`, `TODO.md`, `AGENTS.md`, `scenarios/v5-w1-glue-bakeoff-gate.feature`, `e2e_fixtures/glue_manifest.json`, `e2e_fixtures/judge*_calibration.json`, `e2e_fixtures/{open,holdout}/glue/*`, `docs/arch/isotope/**`, `rnd/isotope_bakeoff/glue/**`, `scripts/bakeoff/**`, `tasks/*.toml`): **`0` files with Cyrillic (`PASS`)**.
- **`AGENTS.md §0.2 B7` postmortem presence:** Records `@inline(never)` register-frame isolation, paired `entry_raw` OFF baseline, `G4` 13.39x bus penalty, `StepOutcome` re-entrant yields, Per-Module Competing Neon Packs, and Post-W2 Glue Revision Gate — **EXCEPT** bullet 3 contains a factual root-cause error (`B1`).
- **Static gate loopholes in `scripts/bakeoff/glue_gates.py`:** **2 real bypasses caught (`B4`)** — detailed below.

---

## Numbered Blocking Findings (Must Fix Before Pass 2 & `G32` Closure)

### B1. Factually Inaccurate Root-Cause Postmortem & Unrecorded Metric in `AGENTS.md §0.2 B7`
- **Where:** `AGENTS.md` line 105 (`§0.2 B7`, bullet *"High-Frequency ON Tracer Layout"*).
- **Claim on disk:** *"Writing 24-byte `TraceRec` structs into `Vec<Cell<TraceRec>>` on every inner-kernel op hit `+16.23%..+18.15%` ON (`>= 15%`, disqualifying `G2`), whereas `G3`'s hybrid 64 KiB edge-counter bitmap (inner loop) + packed 8-byte `Cell<u64>` boundary ring cleared `+11.59%` ON across 68M+ events with zero heap allocs."*
- **Observed Ground Truth:**
  1. `rnd/isotope_bakeoff/glue/g2_service_tracebus_hybrid/pkg_l0_core/core.blood:29-64` contains **zero `TraceRec` structs** (`grep -rn "TraceRec" rnd/isotope_bakeoff/glue/` hits only `calibration/`). `G2` already wrote packed 8-byte `u64` entries into `Vec<std.cell.Cell<u64>>`, yet still hit `+18.148%` ON (`W1_stage4_poc_selection.yaml`) due to per-op `service TraceBus.Ring` dispatch + ring-buffer writes on every tight-kernel op (vs `G3`'s monomorphized `<T: TraceSink>` 64 KiB edge bitmap in the inner loop + boundary ring only on hooks/GC/edges).
  2. `+16.23%` does not appear in `W1_stage4_poc_selection.yaml`, `W1_glue_verdict.yaml`, or `judge_glue_calibration.json`.
  3. Event total is `67.9M` (`67,897,200`), not `68M+` (see `B2`).
- **Required Fix:** Rewrite `AGENTS.md §0.2 B7` bullet 3 strictly from verified ground truth: per-op `service TraceBus.Ring` dispatch + packed 8-byte `Cell<u64>` ring writes on every inner-kernel op hit `+18.15%` ON (`>= 15%`, disqualifying `G2`), whereas `G3`'s monomorphized `<T: TraceSink>` 64 KiB edge-counter bitmap (inner loop) + packed 8-byte `Cell<u64>` boundary ring cleared `+11.59%` ON across `67.9M` Open events (`67,897,200`) with zero heap allocations.

### B2. Stale Calibration Numbers & Overstated Event Count Across W1 Handoff / Slicing Docs
- **Where:**
  - `docs/arch/isotope/W2_HANDOFF_CONTEXT.md` line 15: claims `--planted-bad-glue 5/5 PASS (ref_good_glue 84.56 ms, -1.13% OFF, +11.15% ON)`.
  - `docs/arch/isotope/W2_HANDOFF_CONTEXT.md` line 14, `docs/arch/isotope/verdicts/W1_stage5_impl_slicing_plan.md` line 6, and `AGENTS.md` line 105: all claim `68M+` traced Open events.
- **Observed Ground Truth:**
  - `e2e_fixtures/judge_glue_calibration.json` (committed `2027-01-02T00:34:08Z`): `ref_good_glue` measured `raw_open_wall_ms = 84.6324`, `off_open_wall_ms = 83.6329`, `median_total_wall_ms = 169.0294`, `trace_off_overhead_pct = -1.181`, `trace_on_overhead_pct = +10.873`. (`84.56 / -1.13% / +11.15%` are stale figures from an earlier Stage 4 run.)
  - `e2e_fixtures/glue_manifest.json`: sum of 4 Open `min_trace_events` = `15,360,000 + 17,420,000 + 16,390,000 + 18,450,000 = 67,620,000` (`67.62M`); actual `winner_skeleton` Open emitted events = `66,000,000` (`emit_hot`) + `66,000` (abort) + `198,000` (hook) + `13,200` (GC) + `1,620,000` (edge) = **`67,897,200` (`67.90M`)** — strictly `< 68M`.
- **Required Fix:** Sync `W2_HANDOFF_CONTEXT.md` line 15 to the exact committed `judge_glue_calibration.json` metrics (`83.63 ms` OFF / `84.63 ms` raw / `169.03 ms` total, `-1.181%` OFF, `+10.873%` ON), and replace `68M+` with `67.9M` (`67,897,200`) across `W2_HANDOFF_CONTEXT.md`, `W1_stage5_impl_slicing_plan.md`, and `AGENTS.md §0.2 B7`.

### B3. Premature Gate Closure in `00_index.md` & Stale `card.json`
- **Where:** `00_index.md` lines 17 & 23; `card.json` lines 2–45.
- **Observed Ground Truth:**
  - `00_index.md` currently claims `Completed Wave W1 (23..32, 09 — ALL DONE, Gate G09 CLOSED)` and `ACTIVE NEXT WAVE — Wave W2 (10 W2-SLICE UNLOCKED!)` while `TODO.md` / `todo.py` show `32` is `active` (`[-]`), `09` (`G09`) is `pending` (`[ ]`), and `10` is locked behind `G09`.
  - `card.json` still reads `"Wave W1 Stages 1-3 DONE (Tasks 23..27 DONE, Task 28 Stage 4 Blood 0.0.22 Glue PoC Bake-Off UNLOCKED)"` and `"Ready for Stage 4 (Task 28)"`.
- **Required Fix:** Keep `00_index.md` strictly synchronized with live `todo.py` state (do not declare `32`/`09` `DONE` or `G09 CLOSED` until `todo.py done 32` and `todo.py done 09` actually execute in Stage 8), and update `card.json` to reflect the real current W1 state (updated again at `G09` close).

### B4. Anti-Theater Static Gate Loopholes in `scripts/bakeoff/glue_gates.py`
- **Where:** `scripts/bakeoff/glue_gates.py` (`check_scc_and_layers` lines 165–210, `check_hoststate_monolith` lines 213–260).
- **Observed Loopholes:**
  1. **Unlisted Workspace Member Bypass:** Both checks iterate ONLY over candidate-supplied `meta["core_packages"]` without verifying `set(members) - set(core_pkgs) <= {"app", "app_raw"}` or checking that all `core_packages` are actually depended on by `app/package.blood`. A W2/W3 candidate could list 14 empty dummy packages in `core_packages` and place a cyclic `HostState` monolith in an unlisted 15th package `pkg_hidden`, passing both `scc_check` and `hoststate_check` and bypassing the `(N+1)` SHA-256 core freeze.
  2. **Missing Pure-Package Capability & FFI Isolation Check:** `w1_stage1_analytics.yaml` (`caps_empty_caveat`) and `AGENTS.md §4 #8` explicitly mandate static bans on `std.sys`, `needs { ... Stdio/Fs/Poll }`, and `extern` inside `caps: []` core packages, yet `glue_gates.py` checks none of them.
- **Required Fix:** Harden `scripts/bakeoff/glue_gates.py` to:
  1. Reject any workspace containing non-entrypoint members outside `core_packages` (`extra = set(members) - set(core_pkgs) - {"app", "app_raw", "pkg_nplus1"}`) and verify every `core_pkg` is referenced in `app/package.blood`.
  2. For every `core_pkg` declaring `caps: []`, statically reject `std.sys`, `needs { ... (Stdio|Fs|Poll|Env) }`, and `\bextern\b` inside its `.blood` sources.
  3. Re-verify `python3 scripts/bakeoff/judge.py --planted-bad-glue` (`5/5` PASS) and `winner_skeleton` after tightening `glue_gates.py`.

---

## Non-Blocking Hardening Observations (Recommended While Fixing `B1..B4`)

- **NB1 (`bad_glue_05_nplus1_core_edit` calibration realism):** `rnd/isotope_bakeoff/glue/calibration/bad_glue_05_nplus1_core_edit` currently triggers `nplus1_extension_failed` solely by deleting the `// @ISOTOPE_EXT_REGISTER` comment in `app/ext_wiring.blood`, leaving `run_nplus1_injection_gate`'s `nplus1_core_mutated` path (`registration_file` inside `core_packages` or SHA-256 core mutation) unexercised by `--planted-bad-glue`. Pointing `bad_glue_05` at a core file (`registration_file: "pkg_l0_core/core.blood"`) or testing a silent no-op registration would exercise the deeper injection guard.
- **NB2 (`Dep` parser ordering in `glue_gates.py:187`):** `re.findall(r'Dep\s*\{\s*name\s*:\s*"([^"]+)"', ptext)` assumes `name:` always precedes `source:` inside `Dep { ... }`. Matching `Dep\s*\{[^}]*\bname\s*:\s*"([^"]+)"` prevents field-reordering bypasses.
- **NB3 (`W1_glue_verdict.yaml` candidate count vs `tasks/30` prose):** `tasks/30-w1-s6-winner-skeleton-and-verdict.toml` stated `"across winner_skeleton + G1..G4"`, whereas `W1_glue_verdict.yaml` ran `candidate_count: 1` (`winner_skeleton` alone, while `W1_stage4_poc_selection.yaml` holds the full 4-way `G1..G4` run). Because `W1_stage4_poc_selection.yaml` already proves `G3` beat `G1`/`G2`/`G4` and `winner_skeleton` is strictly lint-cleaned `G3`, this is non-blocking, but should be documented transparently rather than implying `W1_glue_verdict.yaml` itself contains `G1..G4`.

---

## Final Pass 1 Verdict

**`VERDICT: REJECT`**

Fix blocking findings **`B1`**, **`B2`**, **`B3`**, and **`B4`** (and optionally `NB1..NB3`), re-run sequential `judge.py --planted-bad-glue` (`5/5` PASS) + `winner_skeleton` verification after hardening `glue_gates.py`, and re-submit for independent **Pass 2** review before closing `Task 32` (`G32`) and `Task 09` (`G09`).

---

## Independent Pass 2 Verification (Post-Remediation Re-Audit)

- **Date:** 2027-01-02
- **Reviewer Role:** Fresh Independent Zero-Trust Adversarial Reviewer (Pass 2)
- **Verification Mode:** Strictly read-only disk, Python, and Git inspections plus isolated `/tmp` unit probes of `scripts/bakeoff/glue_gates.py` (zero `blood` commands executed; zero files modified outside this verdict report)

### 1. Remediation Verification of All Blocking Findings (`B1..B4`) & Non-Blocking Items (`NB1..NB3`)

| ID | Verification Evidence Observed Directly on Disk | Pass 2 Status |
|---|---|---|
| **`B1`** | `AGENTS.md` §0.2 B7 (lines 103–105): removed erroneous `24-byte TraceRec` / `+16.23%` claim; accurately states per-op `service TraceBus.Ring` dispatch writing packed 8-byte `Cell<u64>` entries hit `+18.15%` ON (`>= 15%`, disqualifying `G2`), `winner_skeleton` measured `-1.64%` OFF, and `<T: TraceSink>` hybrid cleared `< 15%` ON across `67.9M` (`67,897,200`) Open events. | **CLOSED** |
| **`B2`** | Exact 1:1 numeric match verified against newly committed `W1_glue_verdict.yaml` (`2027-01-02T00:42:17Z`: `winner_skeleton` `PASS`, `538.5119 ms` = `307.1394 ms` Open + `231.3725 ms` Holdout, `312.2654 ms` raw, `-1.642%` OFF, `+12.177%` ON, `27,352 KiB` RSS, `220` syscalls, `28/28` frozen / `0` mutated) and `e2e_fixtures/judge_glue_calibration.json` (`2027-01-02T00:42:06Z`, `runs_per_fixture: 5`, `ok: true`, `5/5` PASS; `ref_good_glue`: `85.7943 ms` raw, `84.3959 ms` off, `169.9815 ms` total, `-1.63%` OFF, `+11.302%` ON). Automated stale-pattern sweep (`68M+`, `84.56`, `-1.13%`, `+11.15%`, `16.23`, `24-byte TraceRec`, `-1.374%`, `+11.594%`, `27,180`) across `W2_HANDOFF_CONTEXT.md`, `00_index.md`, `card.json`, `AGENTS.md`, `W1_stage5_impl_slicing_plan.md`, and `tasks/10` returned **`0` hits**. | **CLOSED** |
| **`B3`** | `00_index.md` accurately states `ACTIVE WAVE — Wave W1 (23..31 DONE, 32 Stage 7 Review ACTIVE, 09 WAVE-EXIT W1 PENDING)` and `10 (W2-SLICE, waits on G09)`; `card.json` is synchronized to Stage 7 Pass 2 state with valid `pin` (`todo.py validate` exits `0`). | **CLOSED** |
| **`B4`** | Audited `scripts/bakeoff/glue_gates.py:165-295` AND executed isolated `/tmp` adversarial probes against `glue_gates`: (1) **Probe A (unlisted workspace member `pkg_hidden`)** -> caught (`ok=False`, `"unlisted workspace members outside core_packages: ['pkg_hidden']"`), (2) **Probe B (dead/unreferenced core package dropped from `app/package.blood`)** -> caught (`ok=False`, `"core packages not depended on by app/package.blood: ['pkg_l6_ffi']"`), (3) **Probe D (`std.sys.Fs` + `extern fn` inside `caps: []` `pkg_l1_coding`)** -> caught (`ok=False`, both ambient OS and `extern` FFI violations flagged), while `winner_skeleton` itself passes both `check_scc_and_layers` and `check_hoststate_monolith` (`ok=True`, `0` violations). | **CLOSED** |
| **`NB1`** | `rnd/isotope_bakeoff/glue/calibration/bad_glue_05_nplus1_core_edit/glue_candidate.json` now sets `registration_file: "pkg_l0_core/core.blood"`, and `e2e_fixtures/judge_glue_calibration.json` confirms `bad_glue_05_nplus1_core_edit` was disqualified with `DISQUALIFIED:nplus1_core_mutated` (`5/5` PASS). | **CLOSED** |
| **`NB3`** | `tasks/30-w1-s6-winner-skeleton-and-verdict.toml` transparently documents that `G1..G4` are recorded in `W1_stage4_poc_selection.yaml` and `W1_glue_verdict.yaml` locks `winner_skeleton`. | **CLOSED** |

### 2. Full Pass 2 Regression & Hygiene Sweep

All read-only gates re-verified verbatim on disk:
- `git diff --name-only core/ cli/ bootstrap/ compiler/ vm/ workspace.blood` -> **`0` lines (`PASS`)**.
- `python3 scripts/bakeoff/extract_fixtures.py --verify-all-modules` -> **`EXIT=0`** (`14/14` modules verified, `unique_open=36`, `unique_holdout=25`, `global_cross_module_overlap=0`).
- `python3 scripts/bakeoff/extract_glue_fixtures.py --verify` -> **`EXIT=0`** (`GLUE_FIXTURES_OK open=4 holdout=3 global_overlap=0`).
- `python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs validate` -> **`EXIT=0`** (`Valid TZ, TODO, task files, scenarios, contracts, card and ledger.`).
- `python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs audit-links` -> **`EXIT=0`** (`tasks=32 missing_files_on_done=0 missing_links_on_done=0`).
- Build artifacts inside `rnd/isotope_bakeoff/glue/` -> **`0` leftovers (`PASS`)**.
- Cyrillic sweep across all W1 repository artifacts -> **`0` files (`PASS`)**.

### 3. Minor Non-Blocking Note Carried Forward to W2 (`NB2-followup`)

- During live Probe C testing of `NB2` (`Dep { source: .Path { path: "../pkg_l4_eval" }, name: "pkg_l4_eval" }`), the regex `Dep\s*\{[^}]*\bname\s*:\s*"([^"]+)"` in `scripts/bakeoff/glue_gates.py:187,206` stopped at the nested closing brace `}` of `.Path { ... }` before reaching `name:`. Because both `blood build` (compiler package DAG enforcement) and `check_scc_and_layers`'s `.blood` namespace call scan already block any actual cyclic call between packages, this is **non-blocking** for Wave W1 acceptance; matching one level of nested braces (`Dep\s*\{(?:[^{}]|\{[^}]*\})*\bname\s*:\s*"([^"]+)"`) can be folded in cleanly before W2 module bake-offs.

---

## Final Pass 2 Verdict

**`VERDICT: ACCEPT`**

Zero blocking defects remain. All 4 Pass 1 blocking findings (`B1..B4`) are empirically closed and verified directly on disk. Wave W1 Stage 7 (`Task 32`, Gate `G32`) is approved to close and advance to Stage 8 (`Task 09`, `WAVE-EXIT W1` / `G09`).
