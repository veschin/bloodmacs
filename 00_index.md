# Isotope — V5 Strict 8-Stage Lifecycle & Code Bake-Offs Index

1. **Read first (empty-session entrypoint — zero prior chat history required):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust contract, **§0.0 Mandatory 8-Stage Engineering Lifecycle** including Adversarial Research Critique, **§0.2 Living Postmortem**, Blood 0.0.22 taboos, Owner communication rules).
   - **[docs/arch/isotope/W1_HANDOFF_CONTEXT.md](docs/arch/isotope/W1_HANDOFF_CONTEXT.md)** (**ACTIVE COLD-START DOSSIER FOR WAVE W1:** exact paths to all completed W0 artifacts, verified metrics, evaluation commands, and Wave W1 hard disqualification gates).
   - [docs/contracts/isotope-bakeoff.md](docs/contracts/isotope-bakeoff.md) (8-Stage law, Adversarial Research Critique law, Zero Fantasy-Points law, globally disjoint Open+Holdout fixture split, hard drop-in disqualification).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`), [TODO.md](TODO.md) (generated from atomic `tasks/*.toml`), [card.json](card.json).

2. **Completed Wave `W0` (`01..08`, `13..22` — ALL `DONE`, Gate `G08` CLOSED):**
   - Final Sign-Off: [docs/arch/isotope/verdicts/W0_foundation_signoff.yaml](docs/arch/isotope/verdicts/W0_foundation_signoff.yaml)
   - Bottom-Up 100% Ownership Map (`14` acyclic modules, `1,525` DEFUNs + `2` GC watchers + `97` active Linux C-files, `0` orphans, `6/6` `XC-01..06`, `5/5` `PD-01..05`): [docs/arch/isotope/module_ownership_map.yaml](docs/arch/isotope/module_ownership_map.yaml)
   - Empirical Blind-Spot Inventory (`1,014/1,412` live C-primitives hit via isolated Clang `llvm-cov`, `303/305` working Doom pkgs, `4/4` non-batch contours, `5/5` `META-01..05`): [e2e_xray_out/coverage_gaps.yaml](e2e_xray_out/coverage_gaps.yaml)
   - Globally Disjoint Open/Holdout Fixtures (`36` globally Open + `25` globally Hidden Holdout = `61` unique source records / `56` independent scenarios, `0` cross-module overlap, `14/14` modules verified): [e2e_fixtures/manifest.json](e2e_fixtures/manifest.json)
   - Calibrated Sequential Blood 0.0.22 Judge (`5/5` `--planted-bad` PASS): [scripts/bakeoff/judge.py](scripts/bakeoff/judge.py) + `rnd/isotope_bakeoff/common/`

3. **ACTIVE NEXT WAVE — Wave `W1` (`09` `W1-SLICE` UNLOCKED!) & Downstream Iterative 8-Stage Gates (`10..12`):**
   - **`09` (`W1-SLICE`, UNLOCKED — START HERE!):** Full 8-Stage Lifecycle for Wave W1 (System Glue, Built-In Toggleable Observability `<= 1%` OFF / `< 15%` ON & 1-Point `(N+1)` Extension Blood 0.0.22 PoC Bake-Off) -> `docs/arch/isotope/verdicts/W1_glue_verdict.yaml`.
   - `10` (`W2-SLICE`, waits on `G09`): Full 8-Stage Lifecycle for Wave W2 (Per-Module Blood 0.0.22 Code Bake-Offs across all W0-discovered modules).
   - `11` (`W3-SLICE`, waits on `G10`): Full 8-Stage Lifecycle for Wave W3 (Integrated Vertical Slice Prototype with all empirically won branches & live tracer).
   - `12` (`EPIC-EXIT V5 FINAL`, waits on `G11`): Final evidence-only Isotope Architecture, audited C4/D2 diagrams, and ADRs wired into the live project contour.

4. **Immutable Archives & Read-Only Inputs:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`, `archive/v4-as-is-e2e-xray`, `artifacts/audit/v3_passports.tar.gz`.
   - Read-only oracles & platform specs (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.
