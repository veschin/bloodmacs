# Isotope — V5 Closed-Loop Iterative Architecture & Code Bake-Offs Index

1. **Read first (empty-session entrypoint — zero prior chat history required):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust contract, **§0.2 Living Postmortem & Recurring Failure Modes**, Mandatory 3-Pass Design Loop, Blood 0.0.22 taboos, Owner communication rules).
   - [docs/arch/isotope/W0_AGENT_CONTEXT.md](docs/arch/isotope/W0_AGENT_CONTEXT.md) (Complete Fresh-Agent Onboarding Dossier: product mission, exact Oracle binary build flags, all existing scripts & measured baseline artifacts).
   - [docs/contracts/isotope-bakeoff.md](docs/contracts/isotope-bakeoff.md) (Zero Fantasy-Points law, Open+Holdout fixture split, hard drop-in disqualification, closed-loop denominators).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`), [TODO.md](TODO.md) (generated from atomic `tasks/01..16-*.toml`), [card.json](card.json).

2. **Active Wave `W0` (`01..12`) — Concrete Hyper-Atomic Discovery, Coverage Closure & Bake-Off Harness:**
   - **Batch `W0-B1` (Parallel Discovery):**
     - `01` (`probe`, `architect-neon`): Bottom-up 100% ownership audit of all `1,516` GNU Emacs 32 C-primitives + `73` active C-files + live coupling graph (3-pass refined, `0` orphans) -> `docs/arch/isotope/module_ownership_map.yaml`.
     - `02` (`probe`, `architect-neon`): Real coverage denominator & blind-spot gap analyzer (`X/1,516` C-primitives dynamically hit, `155/305` Doom packages, missing non-batch contours, per-module fixture counts) -> `e2e_xray_out/coverage_gaps.yaml`.
   - **Mid-Wave Gate `03` (`RETRO-W0A`):** 3-pass audit of module map (`0` orphans) and coverage gaps BEFORE launching parallel E2E expansion.
   - **Batch `W0-B2` (5 Parallel Atomic E2E Expansion Tasks, 100% Disjoint Files):**
     - `04` (`impl`, `worker`): Fix `w4_03` + expand uncovered GNU Emacs 32 core C-primitive families (threads, timers, coding/Mule, kbd-macros, network/TLS/zlib, `treesit`).
     - `05` (`impl`, `worker`): Expand uncovered Doom package clusters via upstream test/command mining to `>= 85%` of `305` working Doom packages.
     - `06` (`impl`, `worker`): Interactive `80x24` PTY E2E suite (`evil`, `vertico`/`isearch`, interactive `magit`, multi-window split/scroll, `C-g`) reusing `MiniVT100`.
     - `07` (`impl`, `worker`): Live `--daemon` + `emacsclient` & real compiled `emacs-module.h` v32 `.so` C-ABI E2E suite.
     - `08` (`impl`, `worker`): Negative, durability & adversarial failure-path E2E suite (read-only FS, raw/corrupt encoding, killed subprocess, stack overflow, invalid `.elc`, mid-loop `C-g`).
   - **Mid-Wave Gate `09` (`RETRO-W0B`):** Re-aggregate `GLOBAL_ARCHITECTURE_ATLAS` + verify all denominator thresholds met (`>=85%` Doom, core primitives closed, all 4 non-batch contours 3x deterministic PASS) BEFORE freezing fixtures.
   - **Batch `W0-B3` (2 Parallel Atomic Harness Tasks):**
     - `10` (`impl`, `worker`): Extract SHA-256 pinned disjoint **Open** (`>=3/module`) + **Hidden Holdout** (`>=2/module`) real E2E fixtures for EVERY discovered module + GNU Emacs 32 & Bloodmacs v1 baselines.
     - `11` (`impl`, `architect-neon`): Build `--planted-bad` calibrated sequential Blood 0.0.22 Bake-Off Judge (`scripts/bakeoff/judge.py`) + shared harness (`rnd/isotope_bakeoff/common/`).
   - **Wave Exit Gate `12` (`WAVE-EXIT W0`):** Final 3-pass audit of all W0 deliverables + owner acceptance before slicing Wave W1.

3. **Iterative Downstream Wave-Slicing Gates (`13..16`, Zero Pre-Baked Assumptions):**
   - `13` (`W1-SLICE`, waits on `G12`): Iteratively slice & execute Wave W1 (System Integration Glue, Built-In Observability & `(N+1)` Extensibility Blood 0.0.22 PoC Bake-Off) using W0's measured module map & traces.
   - `14` (`W2-SLICE`, waits on `G13`): Iteratively slice & execute Wave W2 (Per-Module Blood 0.0.22 Code Bake-Offs + `RETRO` every 2–3 battles) using W1's locked glue skeleton & W0's discovered module map.
   - `15` (`W3-SLICE`, waits on `G14`): Iteratively slice & execute Wave W3 (Integrated Vertical Slice Prototype with all empirically won branches & live tracer against GNU Emacs 32 E2E oracle).
   - `16` (`EPIC-EXIT V5 FINAL`, waits on `G15`): Publish final evidence-only Isotope Architecture, audited C4/D2 diagrams, and ADRs citing exclusively measured PoC tables.

4. **Immutable Archives & Read-Only Inputs:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`, `archive/v4-as-is-e2e-xray`, `artifacts/audit/v3_passports.tar.gz`.
   - Read-only oracles & platform specs (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.
