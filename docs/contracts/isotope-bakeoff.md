# Isotope V5 Code-Driven Architecture Bake-Off Contract (Rev 2 — Closed-Loop W0 -> W1 -> Dynamic W2-W3)

## 1. Zero Fantasy-Points Law
Every Isotope architectural decision (system glue skeleton and every discovered domain module) MUST be selected by **compiling and running 2–3 genuinely distinct Blood 0.0.22 PoCs** under an identical harness against real recorded GNU Emacs 32.0.50 E2E fixture traces. Subjective LLM rubrics or prose-only scoring NEVER close a bake-off.

## 2. Closed-Loop Coverage & Zero Blind-Spot Denominators (W0 Gate)
Wave W0 MUST NOT stop at an arbitrary scenario count. Before unlocking W1, W0 MUST mechanically measure and close all real denominators against pinned GNU Emacs 32.0.50 (`artifacts/oracle/install/bin/emacs`):
1. **100% C-Primitive Ownership (`1,516 / 1,516`, `0` orphans):** Bottom-up mapping of all active Linux C-primitives, C-files, and E2E steps to explicit Isotope modules (`docs/arch/isotope/module_ownership_map.yaml`).
2. **Dynamic Coverage Gap Closure:** Measure uncovered C-primitives, uncovered working Doom packages (`~150 / 305` currently uncovered), and missing execution contours; expand the E2E corpus via gap-driven waves until:
   - `>= 85%` of the 305 working Doom packages are exercised directly or transitively in validated E2E traces;
   - all 4 runnable pinned-Oracle non-batch contours are covered (rich interactive PTY 80x24, live `--daemon` + `emacsclient`, real compiled `emacs-module.h` v32 `.so` C-module + threads, and negative/durability failure paths);
   - every discovered module in `module_ownership_map.yaml` has `>= 3` Open and `>= 2` disjoint Hidden Holdout real E2E fixtures.
3. **Mandatory W0 -> W2/W3 Re-Plan Rule:** Module-level bake-off tasks in Wave W2 are NEVER pre-baked before Task `01` discovers the actual module map. At `WAVE-EXIT W0` (`07`), the coordinator expands the W2 bake-off wave into exact hyper-atomic tasks (`1 competing Blood 0.0.22 PoC = 1 worker task` + `1 sequential Judge = 1 architect-neon task` + blocking `RETRO` every 2–3 battles) matching `module_ownership_map.yaml` 1-to-1.
4. **Parameterized W1 Glue Contract:** All 3 competing W1 System Glue PoCs MUST consume the actual discovered `module_ownership_map.yaml`, include built-in toggleable observability (`<= 1%` tracer OFF, `< 15%` tracer ON), and prove registering a new `(N+1)`-th module/extension in 1 single point without editing core.

## 3. Hard Disqualification & Open + Holdout Fixtures
- **Drop-In Disqualification Law:** Any PoC branch diverging from the GNU Emacs 32.0.50 observable contract on any Open OR Hidden Holdout fixture is immediately disqualified (`FAIL`), regardless of raw speed.
- **Anti-Hardcoding Split:** `e2e_fixtures/open/<domain>/` (visible to competing architects) vs `e2e_fixtures/holdout/<domain>/` (disjoint, used only by the sequential Judge).
- **GUI Oracle Honesty Note:** Canonical `artifacts/oracle/install/bin/emacs` is built `--without-x` (`MODULES`, `THREADS`, `SQLITE3`, `TREE_SITTER`, `GNUTLS`, `DBUS`, `INOTIFY`, `LIBXML2`, `ZLIB`, `emacsclient`). Never substitute system Emacs 31.1 as a 32.0.50 oracle; if a GUI battle requires live GTK/Wayland frames, build a dedicated pinned read-only `artifacts/oracle/install-pgtk/` from `emacs/` first.

## 4. Host Resource & Blood 0.0.22 Discipline
- Parallel Neon authors write ONLY inside their own disjoint directory (`rnd/isotope_bakeoff/<domain>/<branch>/`) and NEVER run `blood build/check/test` concurrently.
- Only sequential Judge tasks (`owner_tier = "architect-neon"`) build and benchmark sequentially (`ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build ... --opt 3`).
- Production packages (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `workspace.blood`) and read-only oracles (`emacs/`, `artifacts/oracle/`, `flp/`, `docs/design/`) remain untouched.
