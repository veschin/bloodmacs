# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage W0

- [ ] 01 W0: Bottom-Up 100% Ownership Audit of All 1,516 Emacs 32 C-Primitives & Active C-Files (3-Pass Refined) -- `tasks/01-w0-bottom-up-1516-primitive-audit.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Do NOT copy GNU Emacs 1985 C-file boundaries blindly and do NOT force results into an assumed 6-module count. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-11, FR-12, FR-13, FR-15, NFR-11, NFR-12).
- [ ] 02 W0: Real Coverage Denominator & Blind-Spot Gap Analyzer (1,516 Primitives, 305 Doom Pkgs, 4 Non-Batch Contours) -- `tasks/02-w0-coverage-denominator-gap-analyzer.toml` -- no deps -> G02 -- inline fail_cases
  Bad paths: Always report exact numerator / real denominator — never hide partial coverage behind a raw scenario count. (`TZ.md` FR-09, FR-13, NFR-06, NFR-11).
- [ ] 03 RETRO-W0A: 3-Pass Audit of Module Ownership Map (0 Orphans) and Coverage Gap Denominators -- `tasks/03-w0-retro-a-discovery-audit.toml` -- G01, G02 -> G03 -- inline fail_cases
  Bad paths: Block Batch W0-B2 if any of 1,516 C-primitives is unowned or if uncovered Doom/primitive clusters are vague. (`TZ.md` FR-13, FR-15, NFR-09, NFR-10, NFR-11).
- [ ] 04 W0: Fix w4_03 & Expand E2E Scenarios Covering Uncovered GNU Emacs 32 Core C-Primitive Families -- `tasks/04-w0-expand-core-c-primitives-e2e.toml` -- G03 -> G04 -- inline fail_cases
  Bad paths: w4_03 or any new core-primitive scenario fails 3x determinism or anti-theater validation (`TZ.md` FR-02, FR-05, FR-06, FR-13, NFR-01, NFR-06, NFR-11).
- [ ] 05 W0: Gap-Driven Doom E2E Expansion Mining Upstream Tests/Commands to Reach >=85% of 305 Working Packages -- `tasks/05-w0-expand-uncovered-doom-clusters.toml` -- G03 -> G05 -- inline fail_cases
  Bad paths: Doom package coverage stays below 85% of 305 working packages or contains flaky/shallow scenarios (`TZ.md` FR-09, FR-13, NFR-01, NFR-06, NFR-11).
- [ ] 06 W0: Non-Batch Interactive 80x24 PTY E2E Suite (Evil, Vertico/Isearch, Magit, Multi-Window, C-g) -- `tasks/06-w0-nonbatch-interactive-pty-suite.toml` -- G03 -> G06 -- inline fail_cases
  Bad paths: Any PTY session hangs, leaks child processes, or drifts across 3 runs (`TZ.md` FR-06, FR-12, NFR-01, NFR-03, NFR-06).
- [ ] 07 W0: Non-Batch Live --daemon/emacsclient & Compiled emacs-module.h v32 .so C-ABI E2E Suite -- `tasks/07-w0-nonbatch-daemon-and-cabi-v32-suite.toml` -- G03 -> G07 -- inline fail_cases
  Bad paths: C-ABI .so fails to load/verify or daemon leaks background process/socket (`TZ.md` FR-07, FR-08, FR-10, NFR-01, NFR-06).
- [ ] 08 W0: Negative, Durability & Adversarial Failure-Path E2E Suite -- `tasks/08-w0-negative-durability-failure-paths-suite.toml` -- G03 -> G08 -- inline fail_cases
  Bad paths: Any negative scenario crashes Emacs, corrupts raw bytes, or fails deterministic error-symbol capture (`TZ.md` FR-02, FR-05, NFR-01, NFR-04, NFR-06).
- [ ] 09 RETRO-W0B: Re-Aggregate Global Atlas & Verify All Coverage Denominators Before Freezing Fixtures -- `tasks/09-w0-retro-b-corpus-quality-gate.toml` -- G04, G05, G06, G07, G08 -> G09 -- inline fail_cases
  Bad paths: Do NOT freeze Open/Holdout fixtures (Task 10) if any discovered module still lacks sufficient real E2E traces or if Doom coverage < 85%. (`TZ.md` FR-09, FR-13, NFR-01, NFR-06, NFR-09, NFR-11).
- [ ] 10 W0: Extract SHA-256 Pinned Disjoint Open (>=3/mod) + Holdout (>=2/mod) Fixtures & Emacs32/Bloodmacs Baselines -- `tasks/10-w0-extract-open-holdout-fixtures-and-baselines.toml` -- G09 -> G10 -- inline fail_cases
  Bad paths: Open/holdout overlap, <3 open or <2 holdout fixtures for any module, or missing baseline measurements (`TZ.md` FR-13, FR-15, NFR-01, NFR-03, NFR-11).
- [ ] 11 W0: Build Calibrated Sequential Blood 0.0.22 Bake-Off Judge & Shared Harness Template -- `tasks/11-w0-build-calibrated-bakeoff-judge.toml` -- G09 -> G11 -- inline fail_cases
  Bad paths: Judge fails any of 5 --planted-bad checks or harness fails blood build (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-08, NFR-10).
- [ ] 12 WAVE-EXIT W0: Final 3-Pass Audit of Module Map, Coverage Denominators, Fixtures & Calibrated Judge -- `tasks/12-w0-wave-exit-foundation-signoff.toml` -- G10, G11 -> G12 -- `scenarios/v5-w0-foundation-gate.feature`
  Bad paths: Block Task 13 (W1 slicing) if any denominator check, holdout disjointness check, or --planted-bad check fails. (`TZ.md` FR-13, FR-15, NFR-09, NFR-10, NFR-11).
## Stage W1

- [ ] 13 W1-SLICE (Waits on G12): Iteratively Slice & Execute System Glue, Observability & (N+1) Extension Bake-Off -- `tasks/13-w1-slice-system-glue-bakeoff.toml` -- G12 -> G13 -- `scenarios/v5-w1-glue-bakeoff-gate.feature`
  Bad paths: Zero fantasy points: winner chosen strictly from sequential Blood 0.0.22 runs on Open + Holdout fixtures; reject any HostState monolith or cyclic dependency. (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-09, NFR-10, NFR-11).
## Stage W2

- [ ] 14 W2-SLICE (Waits on G13): Iteratively Slice & Execute Per-Module Blood 0.0.22 Code Bake-Offs for All W0 Modules -- `tasks/14-w2-slice-per-module-bakeoffs.toml` -- G13 -> G14 -- `scenarios/v5-w2-core-bottlenecks-gate.feature`
  Bad paths: Zero dropped modules from module_ownership_map.yaml; every module choice backed by compiled Blood 0.0.22 open+holdout measurements. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-10, FR-12, FR-15, NFR-01, NFR-03, NFR-04, NFR-09).
## Stage W3

- [ ] 15 W3-SLICE (Waits on G14): Iteratively Slice & Verify Integrated Isotope Vertical Slice Prototype -- `tasks/15-w3-slice-integrated-vertical-slice.toml` -- G14 -> G15 -- inline fail_cases
  Bad paths: Zero mocked module seams: all winning branches must execute together inside one sequentially compiled Blood 0.0.22 binary. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-11, FR-15, NFR-01, NFR-02, NFR-03, NFR-08, NFR-09).
## Stage W4

- [ ] 16 EPIC-EXIT V5 FINAL (Waits on G15): Evidence-Only Isotope Architecture, Audited C4/D2 Diagrams & Sign-Off -- `tasks/16-w4-epic-exit-v5-final-signoff.toml` -- G15 -> G16 -- `scenarios/v5-w4-final-signoff-gate.feature`
  Bad paths: Reject any ADR lacking observed ms/MiB/syscall measurements from compiled Blood 0.0.22 PoCs. (`TZ.md` FR-13, FR-14, FR-15, NFR-07, NFR-10, NFR-11, NFR-12).
