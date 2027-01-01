# Isotope — V5 Strict 8-Stage Lifecycle & Code Bake-Offs Index

1. **Read first (empty-session entrypoint — zero prior chat history required):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust contract, **§0.0 Mandatory 8-Stage Engineering Lifecycle** including Adversarial Research Critique, **§0.2 Living Postmortem**, Blood 0.0.22 taboos, Owner communication rules).
   - [docs/arch/isotope/W0_AGENT_CONTEXT.md](docs/arch/isotope/W0_AGENT_CONTEXT.md) (Complete Fresh-Agent Onboarding Dossier: product mission, exact Oracle binary build flags, all existing scripts & measured baseline artifacts).
   - [docs/contracts/isotope-bakeoff.md](docs/contracts/isotope-bakeoff.md) (8-Stage law, Adversarial Research Critique law, Zero Fantasy-Points law, Open+Holdout fixture split, hard drop-in disqualification).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`), [TODO.md](TODO.md) (generated from atomic `tasks/01..12-*.toml`), [card.json](card.json).

2. **Active Wave `W0` (`01..08`) — Strictly Follows All 8 Engineering Stages (Zero Pre-Baked Guesses):**
   - **Stage 1 — Analytics (`W0-S1`):**
     - `01` (`probe`, `architect-neon`): Problem discovery, baseline denominator audit (`33` traces, `155/305` Doom pkgs, `1,516` C-primitives, missing contours), known vs unknown blind-spot taxonomy & research agenda -> `docs/arch/isotope/w0_stage1_analytics.{yaml,md}`.
   - **Stage 2 — Research + Mandatory Adversarial Research Critique (`W0-S2` -> `04`):**
     - `02` (`probe`, `worker`): Research Track A — Systematic methods for discovering blind spots in GNU Emacs 32 & user packages (C-level coverage/instrumentation, Elisp dynamic/static tracing, upstream test/manual mining, differential/fault-injection matrices) -> `docs/arch/isotope/research/w0_blindspot_discovery_research.md`.
     - `03` (`probe`, `worker`): Research Track B — Bottom-up 100% decomposition & cross-cutting layer detection methods for all `1,516` active Linux C-primitives & `73` active C-files -> `docs/arch/isotope/research/w0_module_decomposition_research.md`.
     - `04` (`gate`/`retro`, `architect-neon`): **Adversarial Research Critique & Breakdown (`RETRO`)** — 5-point stress test of EVERY researched method (false negatives, false positives/theater, verified host feasibility, side-effect/contamination risk, meta-blind-spot check) with explicit Kill / Keep / Combine verdicts -> `docs/arch/isotope/verdicts/W0_stage2_research_critique.{yaml,md}`.
   - **Stage 3 — Solution Design (`W0-S3`):**
     - `05` (`probe`, `architect-neon`): Mandatory >=3-pass architectural design of the W0 discovery, decomposition, fixture & judge system + concrete specs of 2–3 genuinely distinct competing discovery/decomposition pipelines + planted blind-spot calibration benchmark -> `docs/arch/isotope/w0_stage3_solution_design.md`.
   - **Stage 4 — Prototyping & Empirical Approach Selection (`W0-S4`):**
     - `06` (`impl`, `architect-neon`): Build & benchmark 2–3 competing discovery/decomposition PoCs sequentially (`nice -n 19`) against real pinned GNU Emacs 32.0.50 + existing `33` traces + planted ground-truth blind spots (`rnd/isotope_bakeoff/w0_discovery_pocs/`) -> select empirical winner (`docs/arch/isotope/verdicts/W0_stage4_poc_selection.yaml`).
   - **Stage 5 — Analytics: Atomic Task Decomposition (`07`, Iterative Slicing Gate for W0 Stages 6–7):**
     - `07` (`gate`/`retro`, `architect-neon`): Driven strictly by Stage 4's empirical winner (`W0_stage4_poc_selection.yaml`), execute a 3-pass decomposition slicing W0 **Stage 6 (Implementation)** & **Stage 7 (Adversarial Review)** into concrete hyper-atomic tasks (winning discovery pipeline, 100% bottom-up module map, exact gap-driven E2E expansion waves derived from discovered blind spots, Open+Holdout fixtures, calibrated Blood 0.0.22 Judge, 2-pass review) and re-link `08` (`WAVE-EXIT W0`) to depend on them.
   - **Stage 8 — Acceptance & Live Integration (`08`, `WAVE-EXIT W0`):**
     - `08` (`gate`/`wave_exit`, `architect-neon`): Final acceptance & live integration of W0 into the running project contour (`0` orphan C-primitives, empirically discovered blind spots closed, disjoint Open+Holdout fixtures, calibrated Judge passing `--planted-bad`, Stage 7 review clean, merged `--no-ff`).

3. **Iterative Downstream Wave-Slicing Gates (`09..12` — Each Enforces All 8 Stages):**
   - `09` (`W1-SLICE`, waits on `G08`): Full 8-Stage Lifecycle for Wave W1 (System Glue, Built-In Observability & `(N+1)` Extension Blood 0.0.22 PoC Bake-Off).
   - `10` (`W2-SLICE`, waits on `G09`): Full 8-Stage Lifecycle for Wave W2 (Per-Module Blood 0.0.22 Code Bake-Offs across all W0-discovered modules).
   - `11` (`W3-SLICE`, waits on `G10`): Full 8-Stage Lifecycle for Wave W3 (Integrated Vertical Slice Prototype with all empirically won branches & live tracer).
   - `12` (`EPIC-EXIT V5 FINAL`, waits on `G11`): Final evidence-only Isotope Architecture, audited C4/D2 diagrams, and ADRs wired into the live project contour.

4. **Immutable Archives & Read-Only Inputs:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`, `archive/v4-as-is-e2e-xray`, `artifacts/audit/v3_passports.tar.gz`.
   - Read-only oracles & platform specs (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.
