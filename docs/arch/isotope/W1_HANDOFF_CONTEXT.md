# Isotope V5 — Cold-Start Handoff Dossier for Wave W1 (System Glue, Built-In Observability & `(N+1)` Extension Bake-Off)

Read `AGENTS.md`, `00_index.md`, and this dossier FIRST when starting Wave W1 from a clean session. Zero prior chat history is required.

## 1. Completed Wave W0 Results (Single Source of Truth on Disk)

| Deliverable | Exact File / Path | Verified Output / Metric |
|---|---|---|
| **W0 Final Sign-Off Verdict** | `docs/arch/isotope/verdicts/W0_foundation_signoff.yaml` | `verdict: PASS` (`18/18` W0 tasks `01..08`, `13..22` `DONE`) |
| **Bottom-Up 100% Module Ownership Map** | `docs/arch/isotope/module_ownership_map.yaml` | `14` acyclic modules (`Layer 0..6`), `1,525` DEFUNs + `2` GC watchers + `97` active Linux C-files (`22` zero-DEFUN), `0` orphans, `0` duplicates, `0` SCC cycles, `6/6` `XC-01..XC-06` guards |
| **Measured Blind-Spot & Coverage Inventory** | `e2e_xray_out/coverage_gaps.yaml` | `1,014 / 1,412` (`71.81%`) live C-primitives hit (via isolated `42 s` Clang `llvm-cov` build at `artifacts/benchmarks/oracle_cov_build/src/emacs`, `256` startup hits subtracted), `156/168` bytecode opcodes, `303/305` (`99.34%`) working Doom packages (`116/305` in 1 ms profiler frames), `4/4` non-batch contours, `5/5` `META-01..05` |
| **Validated E2E Corpus & Global Physics** | `e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.json` + `e2e_xray_out/nonbatch_*.json` | `56` independent scenarios (`61` source records): `42` batch (`210` steps, `1,049` features, `68.0M` conses, `6.78M` syscalls / `87.8%` `openat`), `4` PTY (`MiniVT100` `80x24`), `7` negative/durability, `1` `--daemon`+`emacsclient`, `1` `.el/.elc/.eln` parity, `1` C-ABI v32 `.so` + threads (`6` sub-probes) |
| **Globally Disjoint Open + Holdout Fixtures** | `e2e_fixtures/manifest.json`, `e2e_fixtures/open/<mod>/`, `e2e_fixtures/holdout/<mod>/` | **`36` globally Open + `25` globally Hidden Holdout = `61` unique source records, `0` cross-module overlap**, `0` SHA-256 mismatches, all `14/14` modules meet `>= 3` Open & `>= 2` Holdout (`482` module-projections) |
| **Blood 0.0.22 Shared Harness & Calibration PoCs** | `rnd/isotope_bakeoff/common/` (`harness.blood`, `calibration/ref_good`, `bad_01..bad_05`) | Standard CLI contract (`--fixture <path>` `[--trace-on]` -> `@@BAKEOFF@@{...}` JSON), verified Blood 0.0.22 idioms |
| **Calibrated Sequential Blood 0.0.22 Judge** | `scripts/bakeoff/judge.py` (`e2e_fixtures/judge_calibration.json`) | `--planted-bad` **`5/5` PASS** (`ref_good` `52.44 ms`, `< 0.5%` trace overhead; all 5 planted-bad Blood 0.0.22 PoCs disqualified) |
| **Oracle & Bloodmacs v1 Baselines** | `artifacts/oracle/install/bin/emacs` (32.0.50 `--without-x`), `e2e_xray_out/comparison_bloodmacs_v1.yaml` | Real `magit` + `1.3 MiB` `xdisp.c` `c-mode`: Emacs 32 = `797.2 ms` (`85.4 MiB`) vs Bloodmacs v1 = `51,440 ms` (`135.3 MiB`, `405x` slower on 200-edit burst) |

### Honest Caveats Carried Into Wave W1
- **`GUI_PGTK_Fonts` (`86` PGTK-only DEFUNs):** Tagged `ORACLE_BLOCKED_NEEDS_PGTK_32_0_50`. The `45` headless face/font primitives run live on `--without-x`; live GTK/Wayland GUI frame battles in W2 require building a dedicated read-only pinned 32.0.50 PGTK oracle from `emacs/` (NEVER mix system `/usr/bin/emacs` 31.1).
- **`FFI_DynamicModules` (`1` DEFUN: `module-load`):** Has only `5` sub-probes from `1` C-ABI script (`3` Open / `2` Holdout). Wave W1 Stage 1 Analytics may explicitly evaluate whether to keep `14` modules or fold `FFI_DynamicModules` into `NativeCodecs_Data` (`13` modules) for W2 battles.

## 2. How Every Result & Candidate Is Evaluated (Exact Runnable Commands)

1. **Verify W0 Integrity Before Starting W1:**
   ```sh
   TODO="python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs"
   $TODO validate && $TODO audit-links && $TODO next
   python3 scripts/e2e_xray/audit_module_completeness.py --strict --planted-pd
   python3 scripts/e2e_xray/analyze_coverage_gaps.py --verify-schema --assert-doom-min 85 --assert-nonbatch 4
   python3 scripts/bakeoff/extract_fixtures.py --verify-all-modules
   nice -n 19 python3 scripts/bakeoff/judge.py --planted-bad
   ```
2. **Evaluate Competing Wave W1 Blood 0.0.22 Glue PoCs (Zero Fantasy Points):**
   ```sh
   nice -n 19 python3 scripts/bakeoff/judge.py \
     --domain glue \
     --candidates rnd/isotope_bakeoff/glue/<cand_a> rnd/isotope_bakeoff/glue/<cand_b> rnd/isotope_bakeoff/glue/<cand_c> \
     --out-yaml docs/arch/isotope/verdicts/W1_glue_verdict.yaml
   ```
   - Every candidate compiles and runs **strictly sequentially** (`ulimit -s 8192`, `nice -n 19`, `BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native`, `--opt 3`).
   - **Hard Automatic Disqualification (`FAIL`):** build error, non-zero exit/crash/timeout, ANY contract mismatch on Open OR globally hidden Holdout integration fixtures, cyclic module dependency (`non_trivial_sccs > 0`), `HostState` monolith pattern, tracer overhead `> 1%` OFF or `> 15%` ON (calibrate workloads `>= 50 ms` per run to avoid OS jitter), or failing to register a live `(N+1)`-th extension module in **1 single registration point without editing core**.
   - **Winner Selection Among Qualified Candidates:** Strictly measured median `wall_ms`, peak RSS (`ru_maxrss`), syscall count, tracer OFF/ON overhead %, and clean acyclic integration across all W0-discovered modules.

## 3. Mandatory Wave W1 Execution Lifecycle (`AGENTS.md §0.0`)
Wave W1 (`Task 09` `W1-SLICE`) MUST pass all **8 stages in order** (parallelize authoring via `Gemini Helium (High)`, keep local Blood builds strictly sequential):
1. **Stage 1 (Analytics):** Analyze cross-module call/data edges across W0's `14` modules (`module_ownership_map.yaml`, `GLOBAL_ARCHITECTURE_ATLAS.json`), hot zero-copy inner kernel (`Buffer_Text_Markers <-> TextProps_Overlays <-> Search_Syntax <-> Core_Values_GC`) vs loose async/FFI boundaries (`VFS_Files`, `Runtime_EventLoop`, `NativeCodecs_Data`).
2. **Stage 2 (Research + Mandatory Blocking 5-Point Adversarial Research Critique):** Survey 3–4 genuinely distinct Blood 0.0.22 system-glue, built-in observability, and `(N+1)` extension architectures -> run blocking 5-axis critique (`Kill`/`Keep`/`Combine` verdicts + meta-blind-spot check).
3. **Stage 3 (Solution Design, >=3-Pass Refinement):** 3-pass design of the 3–4 surviving Blood 0.0.22 glue candidates + shared W1 integration workload (`>= 50 ms`) + `(N+1)` extension test.
4. **Stage 4 (Prototyping & Empirical Selection):** Parallel Helium authoring on disjoint directories `rnd/isotope_bakeoff/glue/<branch>/` -> sequential `judge.py` evaluation on Open + Hidden Holdout -> empirical winner locked in `docs/arch/isotope/verdicts/W1_glue_verdict.yaml`.
5. **Stage 5 (Atomic Slicing)** -> **Stage 6 (Implementation of winning glue skeleton)** -> **Stage 7 (2-Pass Adversarial Review + `AGENTS.md §0.2` update)** -> **Stage 8 (`WAVE-EXIT W1` Acceptance unlocking `10` `W2-SLICE`)**.
