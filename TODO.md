# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage W0

- [ ] 01 W0: Bottom-Up 100% Ownership Audit of All 1,516 Emacs 32 C-Primitives and Active C-Files -- `tasks/01-w0-bottom-up-1516-primitive-audit.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Do NOT force results into an assumed 6-module list; let the 1,516 C-primitives and live coupling graph determine the exact module count with 0 orphans. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-11, FR-12, FR-13, FR-15, NFR-11, NFR-12).
- [ ] 02 W0: Coverage Denominator & Blind-Spot Gap Analyzer (1,516 Primitives, 305 Doom Pkgs, 5 Contours) -- `tasks/02-w0-coverage-denominator-gap-analyzer.toml` -- no deps -> G02 -- inline fail_cases
  Bad paths: Always report numerator / exact real denominator; never disguise partial package or primitive coverage behind a scenario count. (`TZ.md` FR-09, FR-13, NFR-06, NFR-11).
- [ ] 03 W0: Gap-Driven E2E Expansion to Close Uncovered Doom Clusters (>=85%) & Uncovered C-Primitives -- `tasks/03-w0-gap-driven-doom-primitive-e2e-expansion.toml` -- G01, G02 -> G03 -- inline fail_cases
  Bad paths: Doom package coverage remains below 85% or new scenarios fail 3x determinism / anti-theater validator (`TZ.md` FR-09, FR-13, NFR-01, NFR-06, NFR-11).
- [ ] 04 W0: Non-Batch & Failure-Path E2E Suite (Rich PTY, Daemon+Client, Real .so C-ABI v32, Negative Paths) -- `tasks/04-w0-nonbatch-pty-daemon-cabi-negative-suite.toml` -- G01, G02 -> G04 -- inline fail_cases
  Bad paths: Any of the 4 non-batch contours hangs, leaks sockets/processes, or fails determinism (`TZ.md` FR-06, FR-07, FR-08, FR-10, FR-12, NFR-01, NFR-04, NFR-06).
- [ ] 05 W0: Extract Disjoint Open (>=3/module) + Hidden Holdout (>=2/module) Multi-E2E Fixture Packs -- `tasks/05-w0-extract-open-holdout-fixtures.toml` -- G03, G04 -> G05 -- inline fail_cases
  Bad paths: Any discovered module has <3 open or <2 holdout fixtures or open/holdout overlap (`TZ.md` FR-13, FR-15, NFR-01, NFR-03, NFR-11).
- [ ] 06 W0: Build Calibrated Sequential Bake-Off Judge & Blood 0.0.22 Shared Harness -- `tasks/06-w0-build-calibrated-bakeoff-judge.toml` -- G03, G04 -> G06 -- inline fail_cases
  Bad paths: Judge fails to catch planted parity/perf defects or runs concurrent Blood builds (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-08, NFR-10).
- [ ] 07 WAVE-EXIT W0 + Dynamic W2 Re-Plan: Verify All Denominators & Expand W2 Tasks to Match Discovered Modules -- `tasks/07-w0-wave-exit-and-dynamic-w2-replan.toml` -- G05, G06 -> G07 -- `scenarios/v5-w0-foundation-gate.feature`
  Bad paths: Do NOT unlock W1 until W2 atomic tasks reflect EVERY module discovered in Task 01 (zero dropped modules, zero pre-baked guesswork). (`TZ.md` FR-13, FR-15, NFR-09, NFR-10, NFR-11).
## Stage W1

- [ ] 08 W1 Glue PoC S-A: Entity-Handle World Skeleton (Parameterized on W0 Module Map + Built-In Tracer + N+1 Extension) -- `tasks/08-w1-glue-poc-a-entity-world.toml` -- G07 -> G08 -- inline fail_cases
  Bad paths: Hardcoded module list, cyclic deps, or >1% tracer-OFF overhead (`TZ.md` FR-15, NFR-02, NFR-03, NFR-05, NFR-11).
- [ ] 09 W1 Glue PoC S-B: Blood Capabilities & Services (needs/provide) + Transparent Effect Tracer + N+1 Extension -- `tasks/09-w1-glue-poc-b-blood-effects.toml` -- G07 -> G09 -- inline fail_cases
  Bad paths: Hardcoded module list, effect dispatch overhead blowup, or core edits for N+1 extension (`TZ.md` FR-15, NFR-02, NFR-03, NFR-05, NFR-11).
- [ ] 10 W1 Glue PoC S-C: Tight Synchronous Kernel + Typed Event/Snapshot Bus + Subscribed Tracer + N+1 Extension -- `tasks/10-w1-glue-poc-c-kernel-bus.toml` -- G07 -> G10 -- inline fail_cases
  Bad paths: Hot-loop bus serialization slowdown or tight kernel leakage (`TZ.md` FR-15, NFR-02, NFR-03, NFR-05, NFR-11).
- [ ] 11 W1 Glue Judge: Sequential Build & Measurement of S-A vs S-B vs S-C on Open + Holdout Flows -- `tasks/11-w1-glue-bakeoff-judge.toml` -- G08, G09, G10 -> G11 -- inline fail_cases
  Bad paths: Zero fantasy scores: winner selected strictly from measured compiled Blood 0.0.22 outputs. (`TZ.md` FR-15, NFR-01, NFR-02, NFR-03, NFR-05, NFR-08, NFR-10).
- [ ] 12 RETRO-1 / WAVE-EXIT W1: Audit Winning Glue Skeleton, Tracer Overhead & W2 Battle Readiness -- `tasks/12-w1-retro-1-glue-exit.toml` -- G11 -> G12 -- `scenarios/v5-w1-glue-bakeoff-gate.feature`
  Bad paths: Block Wave W2 if any cyclic dependency, HostState monolith smell, or tracer overhead > 1% OFF remains. (`TZ.md` FR-15, NFR-09, NFR-10, NFR-11).
## Stage W2

- [ ] 13 WAVE-EXIT W2 (Expanded at G07): All Discovered Module Blood 0.0.22 PoC Bake-Offs & RETRO Gates -- `tasks/13-w2-dynamic-module-bakeoffs-gate.toml` -- G12 -> G13 -- `scenarios/v5-w2-core-bottlenecks-gate.feature`
  Bad paths: Zero pre-baked module count before G07; every discovered module MUST close with an empirically measured winner passing 100% open+holdout parity. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-10, FR-12, FR-15, NFR-01, NFR-03, NFR-04, NFR-09).
## Stage W3

- [ ] 14 W3: Assemble Isotope Integrated Vertical Slice Prototype with All Winning Branches & Live Tracer -- `tasks/14-w3-integrated-vertical-slice-poc.toml` -- G13 -> G14 -- inline fail_cases
  Bad paths: Integrated vertical slice fails E2E parity, breaks tracer budget, or mocks module seams (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-11, FR-15, NFR-01, NFR-02, NFR-03, NFR-08).
## Stage W4

- [ ] 15 EPIC-EXIT V5 FINAL: Publish Evidence-Only Isotope Architecture, Audited C4/D2 Diagrams & Sign-Off -- `tasks/15-w4-epic-exit-v5-final-signoff.toml` -- G14 -> G15 -- `scenarios/v5-w4-final-signoff-gate.feature`
  Bad paths: Every ADR choice MUST cite observed ms/MiB/syscall numbers from W1..W3 verdict YAMLs; verify core/, cli/, bootstrap/, compiler/, vm/, emacs/, artifacts/oracle/ remain completely untouched. (`TZ.md` FR-13, FR-14, FR-15, NFR-07, NFR-10, NFR-11, NFR-12).
