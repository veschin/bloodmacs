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

- [ ] 10 W2 Stage 8 (WAVE-EXIT W2 ALL 14 MODULES): Final 14-Module Verdict Aggregation, L6 Glue Sign-Off & W3 Unlock -- `tasks/10-w2-slice-per-module-bakeoffs.toml` -- G73 -> G10 -- `scenarios/v5-w2-core-bottlenecks-gate.feature`
  Bad paths: Do not unlock W3 until all 14/14 module winners are empirically frozen under W2_BATTLE_METHODOLOGY.v2, both L3 and L6 Glue Revision Gates pass with zero regressions, and independent Stage 7 reviews return ACCEPT. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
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
- [x] 54 W2 Methodology v2 Freeze, FFI Judge Hardening & Batch 1 BOP1 Oracles (Coding_Mule, NativeCodecs_Data, FFI_DynamicModules) -- `tasks/54-w2-methodology-v2-freeze-and-batch1-oracles.toml` -- G53 -> G54 -- inline fail_cases
  Bad paths: Bare `ffi: Ffi {` smuggled into a pure package must be caught by module_gates.py; Non-deterministic or missing Batch 1 BOP1 packs must fail --verify-all (`TZ.md` FR-01, FR-02, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 55 W2-M02 Battle (Batch 1): L1 Coding_Mule — 3 Competing Neons, Blind Judge, Pareto Winner & L2 Smoke -- `tasks/55-w2-m02-coding-mule-battle.toml` -- G54 -> G55 -- inline fail_cases
  Bad paths: Non-UTF-8 raw bytes 0x80..0xFF must round-trip losslessly under raw-text/no-conversion and coding-system-error must recover cleanly (`TZ.md` FR-02, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 56 W2-M13 Battle (Batch 1): L6 NativeCodecs_Data — 3 Competing Neons, Blind Judge & Pareto Winner Freeze -- `tasks/56-w2-m13-nativecodecs-data-battle.toml` -- G54 -> G56 -- inline fail_cases
  Bad paths: Malformed JSON/XML/Zlib inputs must signal domain errors and leave SQLite/codec state intact for subsequent operations (`TZ.md` FR-11, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 57 W2-M14 Battle (Batch 1): L6 FFI_DynamicModules — 3 Competing Neons Over Live .so C-ABI v32 & Winner Freeze -- `tasks/57-w2-m14-ffi-dynamicmodules-battle.toml` -- G54 -> G57 -- inline fail_cases
  Bad paths: Dynamic module non_local_exit_signal and wrong-arity calls must unwind cleanly without corrupting L0 heap or subsequent C-ABI calls (`TZ.md` FR-12, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [x] 58 RETRO-W2-B1 (Stage 7 Review of Batch 1: M02, M13, M14) & Batch 2 Oracle Prep (Buffer_Text_Markers, VFS_Files) -- `tasks/58-w2-retro-batch1-stage7-and-batch2-prep.toml` -- G55, G56, G57 -> G58 -- inline fail_cases
  Bad paths: Do not unlock Batch 2 until all 3 Batch 1 winners clear independent Stage 7 ACCEPT with zero shortcuts or FFI fakes and Batch 2 references import frozen L0+L1 unmodified. (`TZ.md` FR-02, FR-03, FR-08, FR-11, FR-12, FR-14, FR-15, NFR-09, NFR-10, NFR-11).
- [ ] 59 W2-M03 Battle (Batch 2): L2 Buffer_Text_Markers — 3 Competing Neons, Blind Judge & L3 Smoke -- `tasks/59-w2-m03-buffer-text-markers-battle.toml` -- G58 -> G59 -- inline fail_cases
  Bad paths: Insertions into a read-only buffer must signal buffer-read-only leaving buffer text and markers unmodified (`TZ.md` FR-03, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 60 W2-M04 Battle (Batch 2): L2 VFS_Files — 3 Competing Neons, Blind Judge & L4 Smoke -- `tasks/60-w2-m04-vfs-files-battle.toml` -- G58 -> G60 -- inline fail_cases
  Bad paths: Missing file lookup must signal file-missing cleanly while preserving subsequent stat and handler dispatch state (`TZ.md` FR-08, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 61 RETRO-W2-B2 (Stage 7 Review of Batch 2: M03, M04) & Batch 3 Oracle Prep (TextProps_Overlays, Runtime_EventLoop) -- `tasks/61-w2-retro-batch2-stage7-and-batch3-prep.toml` -- G59, G60 -> G61 -- inline fail_cases
  Bad paths: Do not unlock Batch 3 until Batch 2 passes independent Stage 7 ACCEPT and Batch 3 references wire frozen L2 winners cleanly. (`TZ.md` FR-03, FR-04, FR-08, FR-14, FR-15, NFR-09, NFR-10, NFR-11).
- [ ] 62 W2-M05 Battle (Batch 3): L3 TextProps_Overlays — 3 Competing Neons, Blind Judge & L3-Search Smoke -- `tasks/62-w2-m05-textprops-overlays-battle.toml` -- G61 -> G62 -- inline fail_cases
  Bad paths: Inserting into a text-read-only property span must fail without mutation, then succeed under inhibit-read-only (`TZ.md` FR-03, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 63 W2-M08 Battle (Batch 3): L4 Runtime_EventLoop — 3 Competing Neons, Blind Judge & L5 Smoke -- `tasks/63-w2-m08-runtime-eventloop-battle.toml` -- G61 -> G63 -- inline fail_cases
  Bad paths: Sending data to a nonexistent process must signal an error while keeping timer/thread scheduling intact (`TZ.md` FR-08, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 64 RETRO-W2-B3 (Stage 7 Review of Batch 3: M05, M08) & Batch 4 Oracle Prep (Search_Syntax) -- `tasks/64-w2-retro-batch3-stage7-and-batch4-prep.toml` -- G62, G63 -> G64 -- inline fail_cases
  Bad paths: Do not unlock Search_Syntax until Batch 3 passes independent Stage 7 ACCEPT and Search_Syntax reference imports frozen L0..L3-TextProps unmodified. (`TZ.md` FR-03, FR-04, FR-08, FR-14, FR-15, NFR-09, NFR-10, NFR-11).
- [ ] 65 W2-M06 Battle (Batch 4): L3 Search_Syntax — 3 Competing Neons, Blind Judge & L4/L5 Smoke -- `tasks/65-w2-m06-search-syntax-battle.toml` -- G64 -> G65 -- inline fail_cases
  Bad paths: Malformed regexp `[bad-re` must signal invalid-regexp without corrupting match-data or subsequent searches (`TZ.md` FR-04, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 66 MID-WAVE GLUE REVISION GATE (L0..L3) & Stage 7 Review of M06 + Batch 5 Oracle Prep (ElispVM_Eval, Display_Core) -- `tasks/66-w2-midwave-glue-revision-and-batch5-prep.toml` -- G65 -> G66 -- inline fail_cases
  Bad paths: Do not lock L4/L5 battles atop stale W1 glue assumptions; validate real L0..L3 frozen data layouts and seam proposals before opening Batch 5. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-14, FR-15, NFR-01, NFR-03, NFR-09, NFR-10, NFR-11).
- [ ] 67 W2-M07 Battle (Batch 5): L4 ElispVM_Eval — 3 Competing Neons, Blind Judge & L5 Smoke -- `tasks/67-w2-m07-elispvm-eval-battle.toml` -- G66 -> G67 -- inline fail_cases
  Bad paths: Deep recursion exceeding max-lisp-eval-depth must signal excessive-lisp-nesting and unwind all specpdl bindings cleanly (`TZ.md` FR-05, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 68 W2-M11 Battle (Batch 5): L5 Display_Core — 3 Competing Neons, Blind Judge & L6-GUI Smoke -- `tasks/68-w2-m11-display-core-battle.toml` -- G66 -> G68 -- inline fail_cases
  Bad paths: Attempting to delete the sole live window must signal an error while preserving selected-window geometry and glyph state (`TZ.md` FR-06, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 69 RETRO-W2-B5 (Stage 7 Review of Batch 5: M07, M11) & Batch 6 Oracle Prep (Input_CmdLoop, Observability_Dump, GUI_PGTK_Fonts) -- `tasks/69-w2-retro-batch5-stage7-and-batch6-prep.toml` -- G67, G68 -> G69 -- inline fail_cases
  Bad paths: Do not unlock final Batch 6 until ElispVM_Eval and Display_Core pass independent Stage 7 ACCEPT and all 3 Batch 6 references wire frozen dependencies cleanly. (`TZ.md` FR-05, FR-06, FR-07, FR-09, FR-10, FR-14, FR-15, NFR-09, NFR-10, NFR-11).
- [ ] 70 W2-M09 Battle (Batch 6): L5 Input_CmdLoop — 3 Competing Neons, Blind Judge & Winner Freeze -- `tasks/70-w2-m09-input-cmdloop-battle.toml` -- G69 -> G70 -- inline fail_cases
  Bad paths: Passing a non-keymap integer to lookup-key must signal wrong-type-argument while preserving parent/child keymap lookups (`TZ.md` FR-07, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 71 W2-M10 Battle (Batch 6): L5 Observability_Dump — 3 Competing Neons, Blind Judge & Winner Freeze -- `tasks/71-w2-m10-observability-dump-battle.toml` -- G69 -> G71 -- inline fail_cases
  Bad paths: Loading a nonexistent or corrupt .elc/.bdmp file must signal file-missing while keeping pdumper stats and active watchers intact (`TZ.md` FR-09, FR-14, FR-15, NFR-01, NFR-03, NFR-05, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 72 W2-M12 Battle (Batch 6): L6 GUI_PGTK_Fonts — 3 Competing Neons Over Live PGTK Xvfb Cairo & Winner Freeze -- `tasks/72-w2-m12-gui-pgtk-fonts-battle.toml` -- G69 -> G72 -- inline fail_cases
  Bad paths: Invalid font/frame spec must recover cleanly without crashing Cairo/GTK surfaces or writing ANSI escapes to stdout (`TZ.md` FR-10, FR-14, FR-15, NFR-01, NFR-03, NFR-06, NFR-09, NFR-10, NFR-11).
- [ ] 73 RETRO-W2-B6 & POST-W2 FINAL GLUE REVISION GATE (L0..L6): Stage 7 Review of Batch 6 + Final Skeleton Alignment -- `tasks/73-w2-retro-batch6-and-final-glue-revision.toml` -- G70, G71, G72 -> G73 -- inline fail_cases
  Bad paths: Do not open Wave W2 Exit (Task 10) until all 14/14 frozen winners compose cleanly against the revised L0..L6 glue skeleton with zero regressions. (`TZ.md` FR-07, FR-09, FR-10, FR-14, FR-15, NFR-01, NFR-03, NFR-05, NFR-08, NFR-09, NFR-10, NFR-11).
## Stage W3

- [ ] 11 W3-SLICE (Waits on G10): Full 8-Stage Lifecycle for Integrated Vertical Slice Prototype -- `tasks/11-w3-slice-integrated-vertical-slice.toml` -- G10 -> G11 -- inline fail_cases
  Bad paths: Reject any integration hack or bypass that diverges from W1's locked glue boundaries or hides end-to-end parity gaps. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
## Stage W4

- [ ] 12 EPIC-EXIT V5 FINAL (Waits on G11): Evidence-Only Isotope Architecture, Audited C4/D2 Diagrams & Final Sign-Off -- `tasks/12-w4-epic-exit-v5-final-signoff.toml` -- G11 -> G12 -- `scenarios/v5-w4-final-signoff-gate.feature`
  Bad paths: Reject any claim not backed by an observed sequential Blood 0.0.22 PoC run on Open + Holdout real GNU Emacs 32.0.50 E2E fixtures. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
