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

- [ ] 09 W1-SLICE (Waits on G08): Full 8-Stage Lifecycle for System Glue, Built-In Observability & (N+1) Extension Bake-Off -- `tasks/09-w1-slice-system-glue-bakeoff.toml` -- G08 -> G09 -- `scenarios/v5-w1-glue-bakeoff-gate.feature`
  Bad paths: Zero fantasy points and zero skipped research critique: winner selected strictly from sequential Blood 0.0.22 runs on Open + Holdout fixtures; reject any HostState monolith. (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-09, NFR-10, NFR-11).
## Stage W2

- [ ] 10 W2-SLICE (Waits on G09): Full 8-Stage Lifecycle for Per-Module Blood 0.0.22 Code Bake-Offs (All W0-Discovered Modules) -- `tasks/10-w2-slice-per-module-bakeoffs.toml` -- G09 -> G10 -- `scenarios/v5-w2-core-bottlenecks-gate.feature`
  Bad paths: Zero pre-baked module count: battle list is generated 1:1 from W0's verified module_ownership_map.yaml; every module obeys all 8 stages including Adversarial Research Critique. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
## Stage W3

- [ ] 11 W3-SLICE (Waits on G10): Full 8-Stage Lifecycle for Integrated Vertical Slice Prototype -- `tasks/11-w3-slice-integrated-vertical-slice.toml` -- G10 -> G11 -- inline fail_cases
  Bad paths: Reject any integration hack or bypass that diverges from W1's locked glue boundaries or hides end-to-end parity gaps. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
## Stage W4

- [ ] 12 EPIC-EXIT V5 FINAL (Waits on G11): Evidence-Only Isotope Architecture, Audited C4/D2 Diagrams & Final Sign-Off -- `tasks/12-w4-epic-exit-v5-final-signoff.toml` -- G11 -> G12 -- `scenarios/v5-w4-final-signoff-gate.feature`
  Bad paths: Reject any claim not backed by an observed sequential Blood 0.0.22 PoC run on Open + Holdout real GNU Emacs 32.0.50 E2E fixtures. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10, NFR-11, NFR-12).
