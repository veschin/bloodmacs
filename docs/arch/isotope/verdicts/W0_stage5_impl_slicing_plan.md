# W0 Stage 5 — Atomic Task Decomposition Plan (3-Pass Slicing of W0 Stages 6–7)

- **Stage:** W0 Stage 5 (`Task 07`, Gate `G07`)
- **Date:** 2027-01-02
- **Empirical Input:** `docs/arch/isotope/verdicts/W0_stage4_poc_selection.yaml`
  - **Winner:** `P2-LLVM-Cov + M4 Package Funnel + D4 Hybrid Decomposition` (`13/13` = `1.00` planted recall: `5/5` TP incl. `Bcar`/`Bpoint`, `Finsert=50`, `signal_after_change=50`, `sqlite+json=1/1`, `PTY/daemon/so+threads 3/3`, `SIGKILL/corrupt-elc/raw-byte`; `0/3` FP; `5/5` `PD-01..PD-05`; `0` crashes; `42 s` 1-time build).
  - **Killed Naive Control:** `P0-Naive` (`0/5` TP, `3/3` FP, `0/5` PD).

## 3-Pass Slicing Refinement Log
- **Pass 1:** Mapped Stage 6 directly into discovery tools (`13`, `14`), gap-driven E2E expansion (`16..20`), fixtures + judge (`21`), and Stage 7 review (`22`).
- **Pass 2 (Adversarial Tightening):** Inserted blocking `15` (`RETRO-W0-S6A`) between discovery tools (`13`, `14`) and E2E expansion (`16..20`) so parallel Helium expansion authors receive the **real measured `P2-LLVM-Cov` zero-hit C-primitive & Tier-0/Tier-1 Doom package list** rather than guessing targets; wired `META-01` (`xray_runner.py` 10-bucket purge), `META-02` (multi-pkg collisions), `META-03` (stress cliffs), `META-04` (Unicode/BiDi/raw-byte), and `META-05` (`pdumper`/`.elc`-vs-`.eln`) explicitly into `13` and `16..20`.
- **Pass 3 (Disjointness & Re-Link Verification):** Verified 100% file disjointness across `W0-S6-A` (`13`, `14`) and `W0-S6-B` (`16..20`), attached `[fitness]`, `[[fail_cases]]`, and `[rollback]` to every `impl` task, and re-linked `08` (`WAVE-EXIT W0`) to depend on `G22` (Stage 7 Adversarial Review).

## Sliced W0 Stages 6–7 Task Graph (`13..22` -> `08`)
- **`13` (`W0-S6-A`):** Production `D4` Bottom-Up 100% Ownership Mapper (`1,525` DEFUNs + `2` GC watchers + `97` active Linux C-files, `0` orphans, `XC-01..06`, DAG check) + purge `xray_runner.py` 10-bucket heuristic (`META-01`).
- **`14` (`W0-S6-A`):** Production `P2-LLVM-Cov + M4` Multi-Axis Blind-Spot Analyzer measuring real baseline `X/1,412` live C-primitives & `Tier 0..3` Doom funnel across existing 33 scenarios -> `e2e_xray_out/coverage_gaps.yaml`.
- **`15` (`RETRO-W0-S6A`):** Blocking verification of `module_ownership_map.yaml` (`5/5` `PD-01..05`) and real measured `coverage_gaps.yaml` before parallel E2E expansion.
- **`16` (`W0-S6-B`):** Fix `w4_03` + gap-driven core C-primitive, Unicode/BiDi (`META-04`) & stress (`META-03`) E2E scenarios (`w0_core_*.el`).
- **`17` (`W0-S6-B`):** Gap-driven Doom package cluster & multi-package interaction (`META-02`) E2E scenarios (`w0_doom_*.el`) pushing Doom coverage to `>= 85%` (`>= 260/305`) with real `Tier 2/3` activation.
- **`18` (`W0-S6-B`):** Production Interactive `80x24` PTY Suite (`scripts/e2e_xray/run_pty_suite.py`, `4+` deterministic flows).
- **`19` (`W0-S6-B`):** Production Live `--daemon` + `emacsclient` & Compiled `emacs-module.h` v32 `.so` C-ABI + Threads + `.elc`/`.eln` parity (`META-05`) Suite (`scripts/e2e_xray/run_daemon_cabi_suite.py`).
- **`20` (`W0-S6-B`):** Production Negative, Durability & Fault-Injection Suite (`scripts/e2e_xray/run_negative_suite.py`, `6+` failure/recovery probes).
- **`21` (`W0-S6-C`):** Re-aggregate corpus + verify post-expansion `P2-LLVM-Cov` & Doom `>=85%` deltas + Open (`>=3/mod`) & Disjoint Hidden Holdout (`>=2/mod`) Fixture Extractor + Baselines + Calibrated Blood 0.0.22 Judge (`--planted-bad`).
- **`22` (`Stage 7 Adversarial Review`):** 2-pass Zero-Trust review, anti-theater & live integration check, whole-class sweep, `AGENTS.md §0.2` postmortem update -> unlocks `08` (`WAVE-EXIT W0`).
