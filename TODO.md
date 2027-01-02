# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage W0

- [x] 01 W0 Stage 1 (Analytics): Problem Discovery, Baseline Denominators & Blind-Spot Research Agenda -- `tasks/01-w0-stage1-analytics-problem-discovery.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Do NOT invent solutions or pre-select tools in Stage 1; isolate exact problems, real denominators, unmeasured blind-spot classes, and verifiable host constraints. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-06, NFR-11, NFR-12).
- [x] 02 W0 Stage 2a (Research Track A): Systematic Methods for Discovering Blind Spots in GNU Emacs 32 & Packages -- `tasks/02-w0-stage2a-research-blindspot-discovery.toml` -- G01 -> G02 -- inline fail_cases
  Bad paths: Zero hand-waving or unverified tool assumptions: verify actual host availability (gcc, gcov, llvm-cov, strace, nm, objdump, emacs/ source tree, straight/repos/) without mutating read-only trees. (`TZ.md` FR-09, FR-10, FR-13, FR-14, NFR-06, NFR-09, NFR-11).
- [x] 03 W0 Stage 2b (Research Track B): Bottom-Up 1,516 C-Primitive Decomposition & Cross-Cutting Layer Detection -- `tasks/03-w0-stage2b-research-module-decomposition.toml` -- G01 -> G03 -- inline fail_cases
  Bad paths: Do NOT hardcode an arbitrary target module count (like 6 or 8); evaluate methods by how cleanly they eliminate orphans, cross-module cycles, and dropped cross-cutting layers. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-11, FR-12, FR-15, NFR-11, NFR-12).
- [x] 04 W0 Stage 2c (RETRO — Adversarial Research Critique & Breakdown): 5-Point Stress-Test & Kill/Keep Verdicts -- `tasks/04-w0-stage2c-adversarial-research-critique.toml` -- G02, G03 -> G04 -- inline fail_cases
  Bad paths: Block Stage 3 if the critique rubber-stamps all methods without explicit KILL verdicts and concrete counter-examples. (`TZ.md` FR-13, FR-15, NFR-09, NFR-10, NFR-11).
- [x] 05 W0 Stage 3 (Solution Design, >=3-Pass Refinement): Competing Discovery/Decomposition Pipelines & Calibration Spec -- `tasks/05-w0-stage3-solution-design-3pass.toml` -- G04 -> G05 -- inline fail_cases
  Bad paths: Must document all 3 explicit design passes and concrete defects caught between Pass 1 -> Pass 2 -> Pass 3. (`TZ.md` FR-13, FR-15, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 06 W0 Stage 4 (Prototyping & Empirical Selection): Run 2-3 Competing Discovery/Decomposition PoCs on Real Emacs 32 -- `tasks/06-w0-stage4-prototyping-empirical-selection.toml` -- G05 -> G06 -- inline fail_cases
  Bad paths: naive_static_discovery_misses_planted_blindspots (`TZ.md` FR-13, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
- [x] 07 W0 Stage 5 (Analytics — Atomic Task Decomposition Gate): Slice W0 Stages 6-7 Strictly From Stage 4 Empirical Winner -- `tasks/07-w0-stage5-atomic-impl-slicing-gate.toml` -- G06 -> G07 -- inline fail_cases
  Bad paths: Every sliced Stage 6 task MUST trace directly back to an empirically proven finding from Stage 4 — zero speculative filler tasks. (`TZ.md` FR-13, FR-15, NFR-09, NFR-10, NFR-11).
- [x] 08 W0 Stage 8 (WAVE-EXIT W0): Final Acceptance & Live Integration Into Running Project Contour -- `tasks/08-w0-stage8-wave-exit-acceptance.toml` -- G22 -> G08 -- `scenarios/v5-w0-foundation-gate.feature`
  Bad paths: Block Task 09 (W1-SLICE) unless all sliced W0 Stage 6-7 tasks have been executed, reviewed, wired live into the active contour, and verified. (`TZ.md` FR-13, FR-15, NFR-09, NFR-10, NFR-11).
- [x] 13 W0 Stage 6 (Impl): Production D4 100% Bottom-Up Ownership Map (1,525 DEFUNs, 97 Files, 0 Orphans) & Purge xray_runner 10-Bucket Heuristic -- `tasks/13-w0-s6-d4-module-ownership-map.toml` -- G07 -> G13 -- inline fail_cases
  Bad paths: planted_5_decomposition_defects_rejected (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-11, FR-12, FR-15, NFR-11, NFR-12).
- [x] 14 W0 Stage 6 (Impl): Production P2-LLVM-Cov + M4 Multi-Axis Blind-Spot Analyzer & Real Baseline Gap Inventory -- `tasks/14-w0-s6-p2-blindspot-analyzer.toml` -- G07 -> G14 -- inline fail_cases
  Bad paths: empty_baseline_has_zero_delta_hits (`TZ.md` FR-09, FR-13, NFR-06, NFR-11).
- [x] 15 RETRO-W0-S6A: Verify 0-Orphan Module Map & Real P2-LLVM-Cov Baseline Gap Inventory Before E2E Expansion -- `tasks/15-w0-s6-retro-a-baseline-gaps.toml` -- G13, G14 -> G15 -- inline fail_cases
  Bad paths: Block Tasks 16..20 if module_ownership_map.yaml has any orphan/cycle or if coverage_gaps.yaml lacks real P2-LLVM-Cov baseline numbers. (`TZ.md` FR-13, FR-15, NFR-09, NFR-11).
- [x] 16 W0 Stage 6 (Impl): Fix w4_03 & Author Gap-Driven Core C-Primitive, Unicode/BiDi & Stress E2E Scenarios -- `tasks/16-w0-s6-expand-core-primitives-e2e.toml` -- G15 -> G16 -- inline fail_cases
  Bad paths: w4_03_step4_fixed_and_3x_deterministic (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-11, FR-12, FR-13).
- [x] 17 W0 Stage 6 (Impl): Gap-Driven Doom Package Cluster & Multi-Package Collision E2E Expansion (>=85% Working Doom Pkgs) -- `tasks/17-w0-s6-expand-doom-clusters-e2e.toml` -- G15 -> G17 -- inline fail_cases
  Bad paths: multi_pkg_hook_collision_deterministic (`TZ.md` FR-09, FR-13, NFR-06).
- [x] 18 W0 Stage 6 (Impl): Production Interactive 80x24 PTY E2E Suite (4 Deterministic Flows + P2-LLVM-Cov Delta) -- `tasks/18-w0-s6-nonbatch-pty-suite.toml` -- G15 -> G18 -- inline fail_cases
  Bad paths: pty_minivt100_screen_and_macros_verified (`TZ.md` FR-10, FR-13, NFR-06).
- [x] 19 W0 Stage 6 (Impl): Production Live --daemon+emacsclient, Compiled .so C-ABI v32 + Threads & .elc/.eln Parity Suite -- `tasks/19-w0-s6-nonbatch-daemon-cabi-suite.toml` -- G15 -> G19 -- inline fail_cases
  Bad paths: c_abi_non_local_exit_and_gc_finalizer_verified (`TZ.md` FR-14, FR-13, NFR-06).
- [x] 20 W0 Stage 6 (Impl): Production Negative, Durability & Adversarial Fault-Injection E2E Suite (6+ Probes) -- `tasks/20-w0-s6-negative-durability-suite.toml` -- G15 -> G20 -- inline fail_cases
  Bad paths: all_7_negative_durability_probes_catch_and_recover (`TZ.md` FR-06, FR-08, FR-13, NFR-06).
- [x] 21 W0 Stage 6 (Impl): Post-Expansion Re-Aggregation, Open/Holdout Fixture Extractor & Calibrated Sequential Blood 0.0.22 Judge -- `tasks/21-w0-s6-fixtures-and-calibrated-judge.toml` -- G16, G17, G18, G19, G20 -> G21 -- inline fail_cases
  Bad paths: judge_rejects_5_planted_bad_blood_pocs (`TZ.md` FR-13, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11).
- [x] 22 W0 Stage 7 (Adversarial Review): 2-Pass Zero-Trust Audit, Whole-Class Sweep & AGENTS.md §0.2 Update -- `tasks/22-w0-stage7-adversarial-review.toml` -- G21 -> G22 -- inline fail_cases
  Bad paths: Reject W0 if any single silent stub, hardcoded bucket, Tier-1 load-only inflation, or fixture leak survives. (`TZ.md` FR-13, FR-15, NFR-09, NFR-10, NFR-11).
## Stage W1

- [x] 09 W1 Stage 8 (WAVE-EXIT W1): Acceptance & Live Integration of Winning System Glue Skeleton -- `tasks/09-w1-slice-system-glue-bakeoff.toml` -- G32 -> G09 -- `scenarios/v5-w1-glue-bakeoff-gate.feature`
  Bad paths: Zero fantasy points and zero skipped research critique: winner selected strictly from sequential Blood 0.0.22 runs on Open + Holdout fixtures; reject any HostState monolith. (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-09, NFR-10, NFR-11).
- [x] 23 W1 Stage 1 (Analytics): 14-Module Coupling Physics, Upward Callbacks, 14-vs-13 FFI Verdict & Judge Gaps -- `tasks/23-w1-stage1-analytics-glue-coupling.toml` -- G08 -> G23 -- inline fail_cases
  Bad paths: Do NOT pre-select a glue architecture in Stage 1; isolate real coupling physics, upward re-entrant callbacks, Blood 0.0.22 compiler boundaries, and exact Judge gaps. (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-09, NFR-10, NFR-11).
- [x] 24 W1 Stage 2a (Research Track A): Blood 0.0.22 System-Glue, Acyclic Composition & Upward Re-Entrant Callback Patterns -- `tasks/24-w1-stage2a-research-system-glue.toml` -- G23 -> G24 -- inline fail_cases
  Bad paths: Zero imaginary language features (verify every Blood 0.0.22 construct against blood 0.0.22, never assume Rust dyn Trait or stored closures). (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-11).
- [x] 25 W1 Stage 2b (Research Track B): Built-In Toggleable Observability (<=1% OFF / <15% ON) & 1-Point (N+1) Extensibility in Blood 0.0.22 -- `tasks/25-w1-stage2b-research-observability-extensibility.toml` -- G23 -> G25 -- inline fail_cases
  Bad paths: Expose every tracer-OFF and (N+1) theater loophole (dead-code elimination of fake workloads, self-baseline cheating, hidden core edits during extension registration). (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-11).
- [x] 26 W1 Stage 2c (RETRO — Adversarial Research Critique & Breakdown): 5-Point Stress-Test, Meta-Blind-Spots & Kill/Keep Verdicts -- `tasks/26-w1-stage2c-adversarial-research-critique.toml` -- G24, G25 -> G26 -- inline fail_cases
  Bad paths: Block Stage 3 if the critique rubber-stamps all methods without explicit KILL verdicts and concrete counter-examples. (`TZ.md` FR-15, NFR-09, NFR-10, NFR-11).
- [x] 27 W1 Stage 3 (Solution Design, >=3-Pass Refinement): Competing Blood 0.0.22 Glue Candidates, Glue Fixtures & Judge Spec -- `tasks/27-w1-stage3-solution-design-3pass.toml` -- G26 -> G27 -- inline fail_cases
  Bad paths: Must document all 3 explicit design passes and concrete defects caught between Pass 1 -> Pass 2 -> Pass 3. (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-09, NFR-10, NFR-11).
- [x] 28 W1 Stage 4 (Prototyping & Empirical Selection): Build Glue Judge Gates & Benchmark Competing Blood 0.0.22 Glue PoCs -- `tasks/28-w1-stage4-prototyping-glue-bakeoff.toml` -- G27 -> G28 -- inline fail_cases
  Bad paths: planted_bad_glue_pocs_disqualified (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-09, NFR-10, NFR-11).
- [x] 29 W1 Stage 5 (RETRO — Atomic Task Decomposition Gate): Slice W1 Stages 6-7 Strictly From Stage 4 Empirical Winner -- `tasks/29-w1-stage5-atomic-impl-slicing-gate.toml` -- G28 -> G29 -- inline fail_cases
  Bad paths: Every sliced Stage 6 task MUST trace directly to Stage 4's empirical winner — zero speculative filler tasks. (`TZ.md` FR-15, NFR-09, NFR-10, NFR-11).
- [x] 30 W1 Stage 6a (Impl): Productionize Lint-Clean G3 14-Module Glue Skeleton & Lock W1_glue_verdict.yaml -- `tasks/30-w1-s6-winner-skeleton-and-verdict.toml` -- G29 -> G30 -- inline fail_cases
  Bad paths: winner_skeleton_clean_lint_and_zero_scc (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-10, NFR-11).
- [x] 31 W1 Stage 6b (Impl): Author W2 Cold-Start Handoff Dossier (Per-Module Neon Packs + Post-W2 Glue Revision Gate) -- `tasks/31-w1-s6-w2-handoff-and-glue-revision-gate.toml` -- G30 -> G31 -- inline fail_cases
  Bad paths: english_only_w2_handoff_no_cyrillic (`TZ.md` FR-15, NFR-09, NFR-10, NFR-11).
- [x] 32 W1 Stage 7 (Adversarial Review): Independent Fresh-Neon 6-Point Zero-Trust Audit, Whole-Class Sweep & AGENTS.md §0.2 Update -- `tasks/32-w1-stage7-adversarial-review.toml` -- G31 -> G32 -- inline fail_cases
  Bad paths: Reject W1 if any lint advice survives in winner_skeleton, any Open/Holdout overlap exists, any production file was mutated, or self-approval replaced independent review. (`TZ.md` FR-15, NFR-09, NFR-10, NFR-11).
## Stage W2

- [ ] 10 W2-SLICE (L1..L6 SCALE — WAITS ON PILOT L0 G53): Remaining 13 Per-Module Blood 0.0.22 Code Bake-Offs & L3/L6 Glue Revision Gates -- `tasks/10-w2-slice-per-module-bakeoffs.toml` -- G53 -> G10 -- `scenarios/v5-w2-core-bottlenecks-gate.feature`
  Bad paths: Zero pre-baked module count: battle list is generated 1:1 from W0's verified module_ownership_map.yaml; every module obeys all 8 stages including Adversarial Research Critique. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
- [x] 33 W2-P0 Stage 1 (Analytics): Oracle Defect Taxonomy, 14-Module Executable Denominators, PGTK Gaps & Judge Failures -- `tasks/33-w2-p0-stage1-analytics-oracle-gaps.toml` -- G09 -> G33 -- inline fail_cases
  Bad paths: Do NOT pre-select an oracle capture format or judge design in Stage 1; isolate verified denominators, real MJG-01..MJG-07 defects, apples-to-apples timing hazards, and research questions. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 34 W2-P0 Stage 2a (Research Track A): Real-Emacs-32 Executable Module Oracle Capture & Apples-to-Apples Timing Methods -- `tasks/34-w2-p0-stage2a-research-executable-oracle.toml` -- G33 -> G34 -- inline fail_cases
  Bad paths: Zero synthetic hash-only replay (explicitly show why W1-style LCG/FNV loops are invalid for W2 module selection). (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-10, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-11).
- [x] 35 W2-P0 Stage 2b (Research Track B): PGTK 32.0.50 Oracle Build, Coverage/Negative Closure, Anti-Cheat Module Judge & Unbiased Neon Briefs -- `tasks/35-w2-p0-stage2b-research-judge-pgtk-coverage.toml` -- G33 -> G35 -- inline fail_cases
  Bad paths: Verify exact host PGTK/Xvfb/Wayland headless tools before recommending a GUI oracle execution strategy (NEVER steal owner desktop focus). (`TZ.md` FR-06, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-04, NFR-06, NFR-08, NFR-10, NFR-11).
- [x] 36 W2-P0 Stage 2c (RETRO — Adversarial Research Critique & Facts-Only Distillate): 5-Point Stress-Test & Kill/Keep Verdicts -- `tasks/36-w2-p0-stage2c-adversarial-research-critique.toml` -- G34, G35 -> G36 -- inline fail_cases
  Bad paths: Block Stage 3 if critique rubber-stamps research without explicit KILL verdicts, verbatim host evidence, and concrete anti-theater counter-examples. (`TZ.md` FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 37 W2-P0 Stage 3 (Solution Design, >=3-Pass Refinement): Competing W2 Module Oracle Architectures, Judge Spec & Calibration Matrix -- `tasks/37-w2-p0-stage3-solution-design-3pass.toml` -- G36 -> G37 -- inline fail_cases
  Bad paths: Must document all 3 explicit design passes and concrete defects caught between Pass 1 -> Pass 2 -> Pass 3. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-10, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-04, NFR-06, NFR-08, NFR-09, NFR-10, NFR-11).
- [x] 38 W2-P0 Stage 4 (Prototyping & Empirical Selection): Run 2-3 Competing Real-Emacs-32 Module Oracle PoCs on Blood 0.0.22 -- `tasks/38-w2-p0-stage4-prototyping-oracle-bakeoff.toml` -- G37 -> G38 -- inline fail_cases
  Bad paths: planted_oracle_defects_all_caught_by_winner (`TZ.md` FR-01, FR-03, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-08, NFR-10, NFR-11).
- [x] 39 W2-P0 Stage 5 (RETRO — Atomic Task Decomposition Gate): Slice W2-P0 Stages 6-8 Strictly From Stage 4 Empirical Winner -- `tasks/39-w2-p0-stage5-atomic-impl-slicing-gate.toml` -- G38 -> G39 -- inline fail_cases
  Bad paths: Every sliced Stage 6 task MUST trace directly back to Stage 4's empirically proven oracle winner — zero speculative filler tasks. (`TZ.md` FR-13, FR-14, FR-15, NFR-09, NFR-10, NFR-11).
- [x] 40 W2-P0 Stage 6a (Impl): Production module_gates.py, judge.py Integration, Whole-Class glue_gates Caps Hardening & 8/8 --planted-bad-module -- `tasks/40-w2-p0-s6a-module-gates-and-calibration.toml` -- G39 -> G40 -- inline fail_cases
  Bad paths: all_8_planted_bad_module_pocs_disqualified (`TZ.md` FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-05, NFR-06, NFR-08, NFR-10, NFR-11).
- [x] 41 W2-P0 Stage 6b (Impl): Isolated Out-of-Tree PGTK 32.0.50 Oracle, Sanitized Xvfb Cairo Suite & textconv.c Reclassification -- `tasks/41-w2-p0-s6b-pgtk-oracle-and-xvfb-suite.toml` -- G39 -> G41 -- inline fail_cases
  Bad paths: pgtk_xvfb_sanitized_offscreen_cairo_and_84_defuns_verified (`TZ.md` FR-06, FR-12, FR-13, NFR-01, NFR-06, NFR-08, NFR-10, NFR-11).
- [x] 42 W2-P0 Stage 6c (Impl): Append-Only Split Lock, Paired Negative/Coverage Closure & 14-Module Executable O2 Oracle Packs -- `tasks/42-w2-p0-s6c-split-lock-coverage-and-14mod-packs.toml` -- G41 -> G42 -- inline fail_cases
  Bad paths: zero_leakage_14_module_executable_packs_and_negative_closure (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-10, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-04, NFR-06, NFR-10, NFR-11).
- [x] 43 RETRO-W2-P0-S6: Live End-to-End Oracle Verification, Unbiased NEON_PACK_BRIEF_CONTRACT.v1, Brief Linter & Topological W2 Handoff -- `tasks/43-w2-p0-s6d-retro-neon-brief-and-handoff.toml` -- G40, G42 -> G43 -- inline fail_cases
  Bad paths: Block Stage 7 if lint_neon_brief.py --planted-bad fails to catch algorithm-prescribing briefs or holdout-path leaks, or if judge.py --domain Buffer_Text_Markers fails live on module_manifest.json. (`TZ.md` FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-09, NFR-10, NFR-11).
- [x] 44 W2-P0 Stage 7 (Adversarial Review): Independent Fresh-Neon 6-Point Zero-Trust Audit, Whole-Class Sweep & AGENTS.md §0.2 Update -- `tasks/44-w2-p0-stage7-adversarial-review.toml` -- G43 -> G44 -- inline fail_cases
  Bad paths: Reject W2-P0 if any silent exit-0 validator, omitted-caps bypass, W0 split drift, stale metric, Cyrillic leak, or author self-approval survives. (`TZ.md` FR-13, FR-14, FR-15, NFR-09, NFR-10, NFR-11).
- [x] 45 W2-P0 Stage 8 (WAVE-EXIT W2-P0): Acceptance & Live Integration of Executable Real-Emacs-32 Module Oracle & Hardened Judge -- `tasks/45-w2-p0-stage8-wave-exit-acceptance.toml` -- G44 -> G45 -- inline fail_cases
  Bad paths: Block Task 10 unless every live calibration gate (5/5 + 5/5 + 8/8 + brief linter + 14-module manifest verify + PGTK Xvfb verify) passes cleanly with zero production mutations. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-04, NFR-06, NFR-08, NFR-09, NFR-10, NFR-11).
- [x] 46 W2-M01 Stage 1-3 (Methodology & L0 Spec): Codify W2 Module Battle Methodology & L0 Core_Values_GC BOP1 v2 + Opaque Public API Spec -- `tasks/46-w2-m01-methodology-and-l0-spec.toml` -- G45 -> G46 -- inline fail_cases
  Bad paths: Zero algorithm or internal memory-layout prescriptions (no low-tag/slab/nursery/Swiss-table hints) inside either the methodology contract or L0 API spec. (`TZ.md` FR-01, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 47 W2-M01 Oracle Upgrade: Core_Values_GC BOP1 v2 Dual Driver, Frozen L0 Harness/Tracer Split & 4-Axis Pareto Judge Calibration -- `tasks/47-w2-m01-l0-bop1-oracle-and-judge.toml` -- G46 -> G47 -- inline fail_cases
  Bad paths: fake_no_free_gc_and_glue_core_tamper_rejected (`TZ.md` FR-01, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-05, NFR-06, NFR-08, NFR-10, NFR-11).
- [x] 48 W2-M01 Competing Neon Pack (A/B/C): Lint Clean-Room Briefs, Run 3 Isolated Architects & Execute Pre-Build Diversity Gate -- `tasks/48-w2-m01-competing-neons-and-diversity.toml` -- G47 -> G48 -- inline fail_cases
  Bad paths: brief_anti_bias_and_clean_room_enforced (`TZ.md` FR-01, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 49 RETRO-W2-M01-OPEN: Coordinator-Mediated Compile/Open-Parity Loop (Max 2), 1 Symmetric Open Profile & SHA-256 Pre-Judge Freeze -- `tasks/49-w2-m01-retro-open-stabilization-freeze.toml` -- G48 -> G49 -- inline fail_cases
  Bad paths: Strictly forbid executing any Holdout or Metamorphic fixture during stabilization; enforce the hard 2-compile + 1-profile iteration cap identically for A, B, and C. (`TZ.md` FR-01, FR-14, FR-15, NFR-01, NFR-03, NFR-09, NFR-10, NFR-11).
- [x] 50 W2-M01 Stage 4 (Blind Trial): Single-Shot Frozen Judge Execution & 4-Axis Pareto Selection for Core_Values_GC -- `tasks/50-w2-m01-blind-judge-and-pareto-verdict.toml` -- G49 -> G50 -- inline fail_cases
  Bad paths: zero_qualified_or_tampered_freeze_halts_promotion (`TZ.md` FR-01, FR-14, FR-15, NFR-01, NFR-03, NFR-05, NFR-06, NFR-08, NFR-10, NFR-11).
- [x] 51 W2-M01 Stage 6 (Winner Freeze & L1 Smoke): Freeze Winning pkg_l0_core Reference & Verify Downstream L1 Consumer Compatibility -- `tasks/51-w2-m01-winner-freeze-and-l1-smoke.toml` -- G50 -> G51 -- inline fail_cases
  Bad paths: l1_consumer_smoke_verifies_raw_bytes_roots_and_weak_reclamation (`TZ.md` FR-01, FR-02, FR-14, FR-15, NFR-01, NFR-03, NFR-05, NFR-09, NFR-10, NFR-11).
- [x] 52 W2-M01 Stage 7 (Adversarial Review): Independent Fresh-Neon 6-Point Zero-Trust Audit & AGENTS.md §0.2 Pilot Postmortem -- `tasks/52-w2-m01-stage7-adversarial-review.toml` -- G51 -> G52 -- inline fail_cases
  Bad paths: Reject Pilot L0 if any benchmark shortcut, tracer tampering, weak-GC bypass, legacy v1 anchoring leak, Cyrillic artifact leak, or author self-approval is found. (`TZ.md` FR-01, FR-14, FR-15, NFR-09, NFR-10, NFR-11).
- [x] 53 W2-M01 Stage 8 (WAVE-EXIT PILOT L0): Final Pilot Acceptance, Methodology Sign-Off & Scale Unlock to L1..L6 -- `tasks/53-w2-m01-stage8-pilot-wave-exit.toml` -- G52 -> G53 -- inline fail_cases
  Bad paths: Do not scale into L1..L6 until Pilot L0 passes every mechanical gate, independent Stage 7 ACCEPT, and owner sign-off on the pilot verdict. (`TZ.md` FR-01, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
## Stage W3

- [ ] 11 W3-SLICE (Waits on G10): Full 8-Stage Lifecycle for Integrated Vertical Slice Prototype -- `tasks/11-w3-slice-integrated-vertical-slice.toml` -- G10 -> G11 -- inline fail_cases
  Bad paths: Reject any integration hack or bypass that diverges from W1's locked glue boundaries or hides end-to-end parity gaps. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
## Stage W4

- [ ] 12 EPIC-EXIT V5 FINAL (Waits on G11): Evidence-Only Isotope Architecture, Audited C4/D2 Diagrams & Final Sign-Off -- `tasks/12-w4-epic-exit-v5-final-signoff.toml` -- G11 -> G12 -- `scenarios/v5-w4-final-signoff-gate.feature`
  Bad paths: Reject any claim not backed by an observed sequential Blood 0.0.22 PoC run on Open + Holdout real GNU Emacs 32.0.50 E2E fixtures. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
