# Isotope — V5 Strict 8-Stage Lifecycle & Code Bake-Offs Index

1. **Read first (empty-session entrypoint — zero prior chat history required):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust contract, **§0.0 Mandatory 8-Stage Engineering Lifecycle** including Adversarial Research Critique, **§0.2 Living Postmortem** incl. `B8` W2-P0 oracle/judge traps, Blood 0.0.22 taboos, Owner communication rules).
   - **[docs/arch/isotope/W2_HANDOFF_CONTEXT.md](docs/arch/isotope/W2_HANDOFF_CONTEXT.md)** (**ACTIVE COLD-START DOSSIER FOR WAVE W2 (UNLOCKED AT G45):** verified W0 + W1 + W2-P0 executable real-Emacs-32 oracle & hardened Judge foundation, `winner_skeleton/` glue contract, Per-Module Competing Neon Pack mandate, strict topological `L0 -> L6` wave pipeline, Mid-Wave `L3` & Post-W2 `L6` Glue Revision Gates).
   - [docs/contracts/isotope-bakeoff.md](docs/contracts/isotope-bakeoff.md) & [docs/contracts/neon-pack-brief.md](docs/contracts/neon-pack-brief.md) (`NEON_PACK_BRIEF_CONTRACT.v1` anti-bias/anti-leakage rules).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`), [TODO.md](TODO.md) (generated from atomic `tasks/*.toml`), [card.json](card.json).

2. **Completed Wave `W0` (`01..08`, `13..22` — ALL `DONE`, Gate `G08` CLOSED):**
   - Final Sign-Off: [docs/arch/isotope/verdicts/W0_foundation_signoff.yaml](docs/arch/isotope/verdicts/W0_foundation_signoff.yaml)
   - Bottom-Up 100% Ownership Map (`14` acyclic modules, `1,525` DEFUNs + `2` GC watchers + `97` active Linux C-files, `0` orphans, `6/6` `XC-01..06`, `5/5` `PD-01..05`): [docs/arch/isotope/module_ownership_map.yaml](docs/arch/isotope/module_ownership_map.yaml)
   - Empirical Blind-Spot Inventory (`1,014/1,412` live C-primitives hit via isolated Clang `llvm-cov`, `303/305` working Doom pkgs, `4/4` non-batch contours, `5/5` `META-01..05`): [e2e_xray_out/coverage_gaps.yaml](e2e_xray_out/coverage_gaps.yaml)
   - Globally Disjoint W0 Open/Holdout Fixtures (`36` globally Open + `25` globally Hidden Holdout = `61` unique source records / `56` independent scenarios, `0` cross-module overlap, `14/14` modules verified): [e2e_fixtures/manifest.json](e2e_fixtures/manifest.json)

3. **Completed Wave `W1` (`23..32`, `09` — ALL `DONE`, Gate `G09` CLOSED):**
   - Four-Way Stage 4 Competing Neon Glue Bake-Off (`G1..G4`, `5` runs each, Open + Holdout + live `(N+1)`): [docs/arch/isotope/verdicts/W1_stage4_poc_selection.yaml](docs/arch/isotope/verdicts/W1_stage4_poc_selection.yaml)
   - Locked Glue Verdict (`winner_skeleton`: `538.51 ms`, `-1.642%` OFF vs paired `app_raw`, `+12.177%` ON across `67.90M` Open events, `27,352 KiB` RSS, `220` syscalls, `0` SCC cycles, `0` `HostState`, live `(N+1)` `0` core edits, `ok: 0 lint findings`): [docs/arch/isotope/verdicts/W1_glue_verdict.yaml](docs/arch/isotope/verdicts/W1_glue_verdict.yaml)
   - Productionized 14-Module Glue Skeleton: `rnd/isotope_bakeoff/glue/winner_skeleton/`

4. **Completed Wave `W2-P0` (`33..45` — ALL `DONE`, Gate `G45` CLOSED):**
   - Final Sign-Off: [docs/arch/isotope/verdicts/W2_p0_oracle_signoff.yaml](docs/arch/isotope/verdicts/W2_p0_oracle_signoff.yaml)
   - Stage 4 Empirical Oracle Selection (`O1..O3` bake-off -> `O2_typed_bop1_eln_dual_driver` won at `0.134 ms` / `0.107%` ingest): [docs/arch/isotope/verdicts/W2_p0_stage4_poc_selection.yaml](docs/arch/isotope/verdicts/W2_p0_stage4_poc_selection.yaml)
   - Executable Real-Emacs-32 14-Module Manifest (`oracle_version=2.1.0`, `14/14` modules, `84` 2x-deterministic packs = `3` Open + `2` Holdout + `1` Metamorphic per module, all Emacs steady baselines `>= 122.23 ms`, real `os.wait4` RSS + delta RSS, `0` duplicate checkpoints, `0` overlap, `0` W0 split drift via append-only [e2e_fixtures/global_split_lock.json](e2e_fixtures/global_split_lock.json)): [e2e_fixtures/module_manifest.json](e2e_fixtures/module_manifest.json)
   - Isolated PGTK 32.0.50 Xvfb Oracle (`artifacts/oracle/install-pgtk/bin/emacs`, `84/84` default PGTK DEFUNs live, `6/6` distinct 2x-verified offscreen Cairo PNG/SVG profiles, zero owner desktop impact): [scripts/e2e_xray/run_pgtk_xvfb_suite.py](scripts/e2e_xray/run_pgtk_xvfb_suite.py) + [e2e_xray_out/nonbatch_pgtk_suite.json](e2e_xray_out/nonbatch_pgtk_suite.json)
   - Hardened Sequential Blood 0.0.22 Judge (`10/10` `--planted-bad-module`, `5/5` `--planted-bad-glue`, `5/5` `--planted-bad`, `5x` interleaved `(raw, off, on)`, 3-class Emacs speed + dual RSS/delta floors, lexer-grade trace stripping, comment/raw-string-stripped `caps:[]` / `Dep` / `src:` / `0-SCC` / god-struct / non-target + `app/` SHA-256 freeze, `execve == 1` on all `batch_pure` Open+Holdout): [scripts/bakeoff/judge.py](scripts/bakeoff/judge.py) + [scripts/bakeoff/module_gates.py](scripts/bakeoff/module_gates.py) + [scripts/bakeoff/glue_gates.py](scripts/bakeoff/glue_gates.py)
   - Unbiased Neon Pack Brief Governance (`7/7` `--planted-bad` PASS): [docs/contracts/neon-pack-brief.md](docs/contracts/neon-pack-brief.md) + [scripts/bakeoff/lint_neon_brief.py](scripts/bakeoff/lint_neon_brief.py)
   - Independent Stage 7 Review (`Pass 3 ACCEPT`, `9/9` red-team blocking findings `B1..B9` + `5/5` notes `N1..N5` closed): [docs/arch/isotope/verdicts/W2_p0_stage7_adversarial_review.md](docs/arch/isotope/verdicts/W2_p0_stage7_adversarial_review.md)

5. **ACTIVE NEXT WAVE — Wave `W2` (`10` `W2-SLICE` UNLOCKED!) & Downstream Iterative 8-Stage Gates (`11..12`):**
   - **`10` (`W2-SLICE`, UNLOCKED — START HERE!):** Full 8-Stage Lifecycle for Wave W2 (Per-Module Blood 0.0.22 Code Bake-Offs across all `14` W0 modules in topological order `L0 -> L6`, allocating a dedicated pack of competing `Gemini Neon (High)` agents per module under `NEON_PACK_BRIEF_CONTRACT.v1`, plus Mid-Wave `L3` and Post-W2 `L6` Glue Revision Gates) -> `docs/arch/isotope/verdicts/W2_all_modules_verdict.yaml`.
   - `11` (`W3-SLICE`, waits on `G10`): Full 8-Stage Lifecycle for Wave W3 (Integrated Vertical Slice Prototype with all empirically won branches, revised glue, & live tracer).
   - `12` (`EPIC-EXIT V5 FINAL`, waits on `G11`): Final evidence-only Isotope Architecture, audited C4/D2 diagrams, and ADRs wired into the live project contour.

6. **Immutable Archives & Read-Only Inputs:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`, `archive/v4-as-is-e2e-xray`, `artifacts/audit/v3_passports.tar.gz`.
   - Read-only oracles & platform specs (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.
