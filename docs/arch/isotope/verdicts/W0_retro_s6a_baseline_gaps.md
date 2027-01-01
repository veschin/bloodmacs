# RETRO-W0-S6A — Verified 0-Orphan Module Map & Real `P2-LLVM-Cov + M4` Baseline Gap Inventory

- **Gate:** `G15` (Mid-Stage-6 Blocking Audit before Parallel E2E Expansion `Tasks 16..20`)
- **Date:** 2027-01-02
- **Verified Inputs:**
  - `docs/arch/isotope/module_ownership_map.yaml` (`audit_module_completeness.py --strict --planted-pd` = `PASS`, `0` violations, `5/5` `PD-01..PD-05` caught)
  - `e2e_xray_out/coverage_gaps.yaml` (`analyze_coverage_gaps.py --run --verify-schema` = `PASS`, `69.0 s` sequential `nice -n 19`)

## 1. Verified 14-Module Bottom-Up Ownership Map (`0` Orphans, `0` Cycles, `6/6` XC Guards)
- **Exact Conservation:** `97` active Linux C-files (`22` zero-`DEFUN`), `1,525` comment-stripped `DEFUN`s (`alloc.c` commented-out `testme` isolated) + `2` internal `Aligned_Lisp_Subr` GC watchers = `1,412` live `--without-x` `S*` structs + `115` programmatically tagged absent `DEFUN`s (`86` `pgtk_gui_pending`, `19` `debug_flag`, `6` `non_linux_dead`, `4` `alt_backend_gfilenotify`).
- **Legacy 1985 Splits:** `74` `DEFUN`s split out of `buffer.c`, `fns.c`, `editfns.c`, and `keyboard.c` into their true mutable state authorities.
- **`META-01` Fixed:** Hardcoded 10-bucket substring classifier in `scripts/e2e_xray/xray_runner.py` purged and replaced with deterministic `4,577`-key `primitive_to_module` lookup.

## 2. Real Measured `P2-LLVM-Cov + M4` Baseline Denominators (33 Existing Scenarios)
- **Live C-Primitives Dynamically Hit (startup `256` subtracted):** **`824 / 1,412` (`58.36%` oracle; `824 / 1,393` = `59.15%` instrumented)**; `569` instrumented live C-primitives have `0` hits; `156 / 168` (`92.9%`) `bytecode.c` opcodes hit.
- **Lowest-Coverage Headless Modules (Direct Expansion Targets):**
  - `FFI_DynamicModules`: **`0.0%`** -> target of `Task 19`
  - `Observability_Dump`: **`23.5%`** -> target of `Tasks 16 & 19`
  - `Runtime_EventLoop`: **`30.8%`** -> target of `Tasks 16 & 19`
  - `NativeCodecs_Data`: **`33.9%`** -> target of `Task 16`
  - `Coding_Mule`: **`42.9%`** -> target of `Tasks 16 & 20`
  - `Input_CmdLoop`: **`45.5%`** -> target of `Task 18`
  - `Display_Core`: **`55.4%`** -> target of `Task 18`
- **Doom Package Funnel (`M4`):** `156 / 305` (`51.15%`) present in traces (`149` uncovered), of which only `88 / 305` (`28.85%`) are trace-verified `Tier 2/3` exercised and `68` are `Tier 1 Load-Only` -> target of `Task 17` (`>= 85%` working Doom packages with real `Tier 2/3` command/API execution).
- **Non-Batch Contours:** **`0 / 4`** -> targets of `Tasks 18, 19, 20` (all suites also emit `.profraw` into `e2e_xray_out/cov_profraw/` under `--cov-bin` so non-batch C-primitive hits merge into `coverage_gaps.yaml`).
- **Meta-Blind-Spot Gaps Still Open:** `META-02` (multi-pkg collisions -> `Task 17`), `META-05` (`.elc`-vs-`.eln` parity -> `Task 19`), plus `w4_03` failing step 4 -> `Task 16`.

## 3. Verdict
**PASS (`G15` Unlocked):** All 5 parallel disjoint Stage 6 expansion tasks (`Tasks 16..20`) are unlocked for parallel Helium authoring, followed by sequential `nice -n 19` coordinator validation.
