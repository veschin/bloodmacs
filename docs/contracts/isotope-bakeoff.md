# Isotope V5 Code-Driven Architecture Bake-Off Contract (Rev 3 — 8-Stage Lifecycle + Closed-Loop W0 -> W1 -> Dynamic W2-W3)

## 0. Mandatory 8-Stage Engineering Lifecycle (`AGENTS.md §0.0`)
Every major V5 initiative and wave MUST follow the unbreakable 8-stage pipeline:
1. Analytics (problem discovery & next steps) -> 2. Research -> 3. Solution Design (>=3-pass refinement loop) -> 4. Prototyping & Empirical Selection -> 5. Analytics (atomic task decomposition) -> 6. Implementation -> 7. Adversarial Review -> 8. Acceptance & Live Integration into the running project contour.

## 1. Zero Fantasy-Points Law
Every Isotope architectural decision (system glue skeleton and every discovered domain module) MUST be selected by **compiling and running 2–3 genuinely distinct Blood 0.0.22 PoCs** under an identical harness against real recorded GNU Emacs 32.0.50 E2E fixture traces. Subjective LLM rubrics or prose-only scoring NEVER close a bake-off.

## 2. Closed-Loop Coverage & Zero Blind-Spot Denominators (W0 Gate)
Wave W0 MUST NOT stop at an arbitrary scenario count. Before unlocking W1, W0 MUST mechanically measure and close all real denominators against pinned GNU Emacs 32.0.50 (`artifacts/oracle/install/bin/emacs`):
1. **100% C-Primitive Ownership (`1,516 / 1,516`, `0` orphans):** Bottom-up mapping of all active Linux C-primitives, C-files, and E2E steps to explicit Isotope modules (`docs/arch/isotope/module_ownership_map.yaml`).
2. **Dynamic Coverage Gap Closure:** Measure uncovered C-primitives, uncovered working Doom packages (`~150 / 305` currently uncovered), and missing execution contours; expand the E2E corpus via gap-driven waves until:
   - `>= 85%` of the 305 working Doom packages are exercised directly or transitively in validated E2E traces;
   - all 4 runnable pinned-Oracle non-batch contours are covered (rich interactive PTY 80x24, live `--daemon` + `emacsclient`, real compiled `emacs-module.h` v32 `.so` C-module + threads, and negative/durability failure paths);
   - every discovered module in `module_ownership_map.yaml` has `>= 3` Open and `>= 2` disjoint Hidden Holdout real E2E fixtures.
3. **Mandatory 3-Pass Design Loop & Iterative Wave Slicing:** Every design task (`01`, `02`, `03`, `09`, `12`, `13..16`) MUST execute at least 3 explicit critique-and-refine passes before sign-off. Downstream waves (`W1` System Glue, `W2` Per-Module Bake-Offs, `W3` Integrated Vertical Slice) are represented as iterative slicing gates (`13..15`) — NEVER pre-baked before the immediately preceding wave produces verified measured outputs.
4. **Parameterized W1 Glue Contract (Sliced at `13`):** When W1 is sliced after `WAVE-EXIT W0` (`12`), all competing W1 System Glue PoCs MUST consume the actual discovered `module_ownership_map.yaml`, include built-in toggleable observability (`<= 1%` tracer OFF, `< 15%` tracer ON), and prove registering a new `(N+1)`-th module/extension in 1 single point without editing core.

## 3. Hard Disqualification & Open + Holdout Fixtures
- **Drop-In Disqualification Law:** Any PoC branch diverging from the GNU Emacs 32.0.50 observable contract on any Open OR Hidden Holdout fixture is immediately disqualified (`FAIL`), regardless of raw speed.
- **Anti-Hardcoding Split:** `e2e_fixtures/open/<domain>/` (visible to competing architects) vs `e2e_fixtures/holdout/<domain>/` (disjoint, used only by the sequential Judge).
- **GUI Oracle Honesty Note:** Canonical `artifacts/oracle/install/bin/emacs` is built `--without-x` (`MODULES`, `THREADS`, `SQLITE3`, `TREE_SITTER`, `GNUTLS`, `DBUS`, `INOTIFY`, `LIBXML2`, `ZLIB`, `emacsclient`). Never substitute system Emacs 31.1 as a 32.0.50 oracle; if a GUI battle requires live GTK/Wayland frames, build a dedicated pinned read-only `artifacts/oracle/install-pgtk/` from `emacs/` first.

## 4. Host Resource & Blood 0.0.22 Discipline
- Parallel Neon authors write ONLY inside their own disjoint directory (`rnd/isotope_bakeoff/<domain>/<branch>/`) and NEVER run `blood build/check/test` concurrently.
- Only sequential Judge tasks (`owner_tier = "architect-neon"`) build and benchmark sequentially (`ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build ... --opt 3`).
- Production packages (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `workspace.blood`) and read-only oracles (`emacs/`, `artifacts/oracle/`, `flp/`, `docs/design/`) remain untouched.
