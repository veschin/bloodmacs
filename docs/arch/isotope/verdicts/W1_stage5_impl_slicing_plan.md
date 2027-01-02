# Wave W1 Stage 5 — Atomic Task Decomposition Plan (3-Pass Slicing of W1 Stages 6–7)

- **Stage:** W1 Stage 5 (`Task 29`, Gate `G29`)
- **Date:** 2027-01-02
- **Empirical Input:** `docs/arch/isotope/verdicts/W1_stage4_poc_selection.yaml`
  - **Empirical Winner (Sole Qualified `PASS`):** `g3_generic_mono_edge_ring` (`535.83 ms` median total across 4 Open + 3 Globally Hidden Holdout fixtures, `-0.783%` OFF vs paired uninstrumented `entry_raw`, `+11.686%` ON across `67.9M` (`67,897,200`) traced Open events, `27,228 KiB` peak RSS, `220` syscalls, `3,379 ms` build, `0` SCC cycles across 14 core packages, `0` `HostState` violations, live `(N+1)` Holdout injection `PASS` with `28/28` core files frozen and `0` mutated).
  - **Empirically Disqualified Rivals:**
    - `g2_service_tracebus_hybrid`: `528.41 ms`, `-2.404%` OFF, `1.23 ms` `service_layer` `(N+1)`, **DISQUALIFIED** on ON (`+18.148% >= 15.0%` from full ring write on every tight-kernel op).
    - `g1_direct_bool_fnptr`: `558.96 ms`, `+5.594%` ON, **DISQUALIFIED** on OFF (`+5.260% > 1.0%` runtime bool tax).
    - `g4_handle_command_bus`: `7,177.12 ms` (**13.39x slower**), **DISQUALIFIED** on OFF (`+7.398% > 1.0%`), empirically eliminating command-bus decoupling from the `L0..L4` tight inner kernel.

## 3-Pass Slicing Refinement Log
- **Pass 1:** Mapped Stage 6 to finalizing `W1_glue_verdict.yaml` directly from `g3_generic_mono_edge_ring` and updating W2 handoff.
- **Pass 2 (Adversarial Tightening):** Caught two concrete gaps:
  1. Running `blood lint` on `g3_generic_mono_edge_ring` exposed 24 lint advices (`unmarked_copy` on pure scalar structs + `redundant_overflow_wrap` on non-wrapping helpers). Leaving lint advices in the reusable W2 base skeleton would propagate lint debt across all 14 W2 module bake-offs -> added dedicated **Task `30`** to promote a **0-error, 0-advice** `rnd/isotope_bakeoff/glue/winner_skeleton/` and re-verify it through `judge.py --domain glue` to lock `W1_glue_verdict.yaml`.
  2. Incorporated explicit Owner Directives into **Task `31`**: (a) mandatory **Per-Module Pack of Competing Neons** (`Gemini Neon (High)`) for every one of the 14 modules separately in W2 (design + PoCs), and (b) mandatory **Post-W2 Glue Revision Gate** before W3 vertical slice (explicitly evaluating whether W2's real module structures or `G2`'s `1.23 ms` `service_layer` `(N+1)` seam warrant glue refinements).
- **Pass 3 (Disjointness, Independent Review & Re-Link):** Verified 100% file disjointness across `30` (`winner_skeleton/` + `W1_glue_verdict.yaml`), `31` (`W2_HANDOFF_CONTEXT.md` + `00_index.md` + `tasks/10`), and `32` (`W1_stage7_adversarial_review.md` + `AGENTS.md`); mandated a **fresh independent Neon Reviewer** in `32` (never self-approving); re-linked `09` (`W1 Stage 8 WAVE-EXIT W1`) to wait on `G32`.

## Sliced W1 Stages 6–7 Task Graph (`30..32` -> `09`)
- **`30` (`W1 Stage 6a — Impl`):** Productionize lint-clean 14-module `G3` skeleton (`rnd/isotope_bakeoff/glue/winner_skeleton/`) with `0` `blood check` errors and `0` `blood lint` advices, and re-run `judge.py --domain glue --runs 5 --with-strace --require-winner` locking `docs/arch/isotope/verdicts/W1_glue_verdict.yaml`.
- **`31` (`W1 Stage 6b — Impl`):** Author cold-start `docs/arch/isotope/W2_HANDOFF_CONTEXT.md` and update `00_index.md` + `tasks/10-w2-slice-per-module-bakeoffs.toml` encoding the per-module competing Neon pack protocol and the mandatory Post-W2 Glue Revision Gate.
- **`32` (`W1 Stage 7 — Adversarial Review`):** Fresh independent Neon 6-point Zero-Trust review, whole-class sweep, and `AGENTS.md §0.2` Living Postmortem update -> unlocks `09` (`W1 Stage 8 WAVE-EXIT W1`).
