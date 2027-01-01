# Isotope — V5 Closed-Loop Code-Driven Architecture & PoC Bake-Offs Index

1. **Read first (empty-session entrypoint):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust rules, Owner Architect/PO communication contract, English-only repo artifacts, sequential build discipline).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`).
   - [TODO.md](TODO.md) (generated from atomic `tasks/01..15-*.toml`; W2 expands dynamically at `WAVE-EXIT W0` from the verified module map), [card.json](card.json), [docs/contracts/isotope-bakeoff.md](docs/contracts/isotope-bakeoff.md).
   - Existing Measured E2E Corpus (baseline): `scripts/e2e_xray/`, `e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.yaml`, `e2e_xray_out/doom_311_audit.yaml`.

2. **Active V5 Closed-Loop Plan (Zero Pre-Baked Module Assumptions, Zero Fantasy Points):**
   - **Wave `W0` (`01..07`) — Bottom-Up Module Discovery, Gap-Driven E2E Expansion, Fixtures & Re-Plan Gate:**
     - `01` (`probe`, `W0-B1`): Bottom-up 100% ownership audit of all `1,516` GNU Emacs 32 C-primitives + `165+` E2E steps (`0` orphans) -> `docs/arch/isotope/module_ownership_map.yaml`.
     - `02` (`probe`, `W0-B1`): Coverage Denominator & Gap Analyzer (`X/1,516` C-primitives, `155/305` Doom packages, missing non-batch contours, per-module fixture counts) -> `e2e_xray_out/coverage_gaps.yaml`.
     - `03` (`impl`, `W0-B2`, needs `G01, G02`): Gap-driven E2E expansion (fix `w4_03` + cover uncovered Doom clusters & uncovered C-primitive groups to `>= 85%` of 305 working Doom packages).
     - `04` (`impl`, `W0-B2`, needs `G01, G02`): Non-batch & Failure-Path E2E Suite against pinned GNU Emacs 32 (`Interactive PTY`, `Live --daemon + emacsclient`, `Compiled emacs-module.h v32 .so + threads`, `Negative/Durability paths`).
     - `05` (`impl`, `W0-B3`, needs `G03, G04`): Extract SHA-256 pinned disjoint **Open** (`>=3/module`) and **Hidden Holdout** (`>=2/module`) Multi-E2E Fixture Packs parameterized by `module_ownership_map.yaml`.
     - `06` (`impl`, `W0-B3`, needs `G03, G04`): Build `--planted-bad` calibrated sequential Blood 0.0.22 Bake-Off Judge (`scripts/bakeoff/judge.py`) + shared harness (`rnd/isotope_bakeoff/common/`).
     - `07` (`gate`, `wave_exit`, needs `G05, G06`): **`WAVE-EXIT W0` + Dynamic W2 Re-Plan:** verify all denominators & expand W2 into exact hyper-atomic per-module PoC + Judge + `RETRO` tasks matching `module_ownership_map.yaml` 1-to-1!
   - **Wave `W1` (`08..12`) — Parameterized System Glue, Observability & Extension Bake-Off:**
     - `08..10` (`W1-B1`): 3 competing Blood 0.0.22 glue PoCs (`S-A` Entity-Handle World, `S-B` Blood Effects `needs`/`provide`, `S-C` Tight Core + Typed Event/Snapshot Bus) parameterized by W0's discovered module map, proving toggleable built-in tracer (`<= 1%` OFF) and 1-point `(N+1)` module extension!
     - `11` (`probe`, `gate`): Sequential Glue Bake-Off Judge (`W1_glue_verdict.yaml`).
     - `12` (`gate`, `retro`): **`RETRO-1 / WAVE-EXIT W1`**.
   - **Wave `W2` (`13` — Expanded into Hyper-Atomic Per-Module Bake-Offs + `RETRO` Gates at `G07`):**
     - Every discovered module from `module_ownership_map.yaml` receives 2–3 disjoint parallel Blood 0.0.22 PoC tasks + 1 sequential Open+Holdout Judge task, ordered by measured Atlas bottleneck impact.
   - **Wave `W3` (`14`) — Integrated Vertical Slice Prototype (`rnd/isotope_bakeoff/integrated_slice/`):**
     - Wire all empirically winning module branches into the winning W1 glue skeleton with live built-in tracer and verify end-to-end against GNU Emacs 32 E2E oracle.
   - **Wave `W4` (`15`) — `EPIC-EXIT V5 FINAL`:**
     - Publish evidence-only `docs/arch/isotope/FINAL_ARCHITECTURE.md`, audited C4/D2 diagrams, and ADRs citing strictly measured PoC tables.

3. **Immutable Archives & Read-Only Inputs:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`, `archive/v4-as-is-e2e-xray`, `artifacts/audit/v3_passports.tar.gz`.
   - Read-only oracles & platform specs (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.
