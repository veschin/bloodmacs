# Isotope V5 Code-Driven Architecture Bake-Off Contract

## 1. Zero Fantasy-Points Law
Every Isotope architectural decision (system glue skeleton and every core domain module) MUST be selected by **compiling and running 2–3 genuinely distinct Blood 0.0.22 PoCs** under an identical harness against real recorded GNU Emacs 32.0.50 E2E fixture traces. Subjective LLM rubrics or prose-only scoring NEVER close a bake-off.

## 2. Hard Disqualification & Open + Holdout Fixtures
- **Drop-In Disqualification Law:** Any PoC branch that diverges from the GNU Emacs 32.0.50 observable contract on any open OR hidden holdout fixture is immediately disqualified (`FAIL`), regardless of raw speed.
- **Anti-Hardcoding Split:** Every bake-off uses **two disjoint sets of real E2E fixtures** extracted from the 34-scenario GNU Emacs 32 X-ray corpus:
  1. `e2e_fixtures/open/<domain>/`: visible to all competing architects during PoC implementation;
  2. `e2e_fixtures/holdout/<domain>/`: hidden until the sequential Judge task runs all compiled candidates back-to-back.
- **Transparent Metrics:** All competing architects receive the exact evaluation metrics upfront (p50/p99 wall time per fixture class, peak RSS, GC/allocation volume, OS syscalls, tracer overhead, Blood 0.0.22 incremental build time, and zero cyclic dependencies).

## 3. Bottom-Up 100% Primitive Ownership Rule
The Isotope module decomposition MUST account for **100% of GNU Emacs 32.0.50 active C-primitives (`1,516` unique Linux `DEFUN`s)** and **100% of recorded E2E steps (`170` steps across 34 scenarios)** with **0 orphaned primitives** and **0 unowned domains** (explicitly covering Interactive Command Loop/Keymaps/Input, Coding/Char-Tables/Unicode, Built-in Codecs/SQLite/JSON/XML/TLS/Tree-Sitter, and Built-in Observability/Extension Hooks).

## 4. Host Resource & Blood 0.0.22 Discipline
- Parallel Neon authors write ONLY inside their own disjoint directory (`rnd/isotope_bakeoff/<domain>/<branch>/`) and NEVER run `blood build/check/test` concurrently.
- Only the sequential Judge task (`owner_tier = "architect-neon"`) builds and benchmarks candidates sequentially at lowest priority (`ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build ... --opt 3`).
- Zero production packages (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `workspace.blood`) or read-only oracles (`emacs/`, `artifacts/oracle/`, `flp/`, `docs/design/`) are modified during V5 bake-offs.
