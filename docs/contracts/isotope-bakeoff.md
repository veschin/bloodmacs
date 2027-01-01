# Isotope V5 Code-Driven Architecture Bake-Off Contract (Rev 4 — Full 8-Stage Lifecycle Including Adversarial Research Critique)

## 0. Mandatory 8-Stage Engineering Lifecycle (`AGENTS.md §0.0`)
EVERY wave in V5 — **including Wave W0** — MUST execute strictly through all 8 stages in order:
1. **Analytics (Problem Discovery & Next Steps):** verify real baseline denominators and isolate root causes and open research questions.
2. **Research + Mandatory Adversarial Research Critique & Breakdown:** investigate SOTA & ecosystem methods, then run a blocking adversarial critique dissecting every method across 5 axes (false negatives / blind spots missed, false positives / theater risk, verified host feasibility, side-effect / contamination risk, and meta-blind-spot check for omitted classes) with explicit Kill / Keep / Combine verdicts.
3. **Solution Design (>=3-Pass Refinement Loop):** run >=3 explicit critique-and-refine passes designing the target architecture and 2–3 genuinely distinct competing candidate approaches.
4. **Prototyping & Empirical Approach Selection:** build and run competing PoCs sequentially (`nice -n 19`) against real GNU Emacs 32.0.50 workloads (plus planted blind spots / Open + Hidden Holdout fixtures); select the winner strictly by measured evidence (zero fantasy points).
5. **Analytics (Atomic Task Decomposition):** slice Stages 6–7 into hyper-atomic, disjoint executable tasks strictly derived from Stage 4's empirical winner (ZERO pre-baked implementation guesses before Stage 4!).
6. **Implementation:** execute the sliced tasks cleanly with zero stubs, zero theater, and strict sequential host discipline.
7. **Adversarial Review:** 2 consecutive clean Zero-Trust review passes, negative-path verification, whole-class defect sweep, and `AGENTS.md §0.2` postmortem update.
8. **Acceptance & Live Integration:** wire live into the active project contour, verify all gates exit `0`, merge `--no-ff`, and record measured outputs.

## 1. Zero Fantasy-Points Law
Every technical decision in V5 — both W0's blind-spot discovery & module-decomposition pipeline AND W1..W3's Blood 0.0.22 system glue and per-module architectures — MUST be selected by **running 2–3 genuinely distinct competing PoCs** under an identical harness against real GNU Emacs 32.0.50 workloads. Subjective LLM rubrics or prose-only scoring NEVER close a bake-off.

## 2. Closed-Loop Coverage & Zero Blind-Spot Denominators (W0 Acceptance Gate)
Before Wave W0 closes at Stage 8 (`WAVE-EXIT W0`) and unlocks Wave W1, W0 MUST mechanically prove:
1. **Research-Driven Discovery Pipeline:** Blind-spot discovery and bottom-up decomposition methods were researched (`02`, `03`), adversarially critiqued (`04`), designed in >=3 passes (`05`), empirically selected via competing PoCs on planted + real blind spots (`06`), and sliced into Stage 6–7 implementation tasks (`07`).
2. **100% C-Primitive Ownership (`1,516 / 1,516`, `0` orphans):** Bottom-up mapping of all active Linux C-primitives, C-files, and E2E steps to explicit Isotope modules (`docs/arch/isotope/module_ownership_map.yaml`).
3. **Empirically Driven Blind-Spot Closure:** Close the concrete blind spots proven by the winning discovery pipeline across GNU Emacs 32 core C-primitives, `>= 85%` of the `305` working Doom packages, non-batch contours (interactive PTY, live `--daemon` + `emacsclient`, compiled `emacs-module.h` v32 `.so` C-ABI + threads), and negative/durability failure paths.
4. **Open + Disjoint Hidden Holdout Fixtures & Calibrated Judge:** `>= 3` Open and `>= 2` disjoint Hidden Holdout real E2E fixtures per discovered module, GNU Emacs 32 + Bloodmacs v1 baselines, and sequential Blood 0.0.22 `judge.py` calibrated with `--planted-bad`.

## 3. Hard Disqualification & Open + Holdout Fixtures
- **Drop-In Disqualification Law:** Any PoC branch diverging from the GNU Emacs 32.0.50 observable contract on any Open OR Hidden Holdout fixture is immediately disqualified (`FAIL`), regardless of raw speed.
- **Anti-Hardcoding Split:** `e2e_fixtures/open/<domain>/` (visible to competing architects) vs `e2e_fixtures/holdout/<domain>/` (disjoint, used only by the sequential Judge).
- **GUI Oracle Honesty Note:** Canonical `artifacts/oracle/install/bin/emacs` is built `--without-x` (`MODULES`, `THREADS`, `SQLITE3`, `TREE_SITTER`, `GNUTLS`, `DBUS`, `INOTIFY`, `LIBXML2`, `ZLIB`, `emacsclient`). Never substitute system Emacs 31.1 as a 32.0.50 oracle; if a GUI battle requires live GTK/Wayland frames, build a dedicated pinned read-only `artifacts/oracle/install-pgtk/` from `emacs/` first.

## 4. Host Resource & Blood 0.0.22 Discipline
- Parallel authors write ONLY inside their own disjoint files/directories and NEVER run `blood build/check/test` concurrently.
- Only sequential Judge/PoC tasks (`owner_tier = "architect-neon"`) build and benchmark sequentially (`ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 ...`).
- Production packages (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `workspace.blood`) and read-only oracles (`emacs/`, `artifacts/oracle/`, `flp/`, `docs/design/`) remain untouched.
