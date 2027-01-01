# `fLP` (Future Language Pack) — Architectural Vision & Empirical Design Document

- **Status:** `Working Vision (Pre-Freeze — Driven by Empirical Hypothesis Testing)`
- **Scope:** Ideal engineering oracle architecture for **Future** (`fLSP`, `fREPL`, `fRefactor`, `fSynth`, `fFormat`), with **Emacs Lisp** as the first real-world empirical pilot (`1,679` `.el` files / `2.03M` LOC / `1,646` `.elc` / `626` `ERT` suites / `184,450` Git commits in `emacs/`).
- **Evidence Basis:** Synthesized from 6 primary-source SOTA competitor & academic dossiers (`docs/design/research/flp/01..06_*.md`) and their `distill`-verified Registered Report (`docs/design/research/flp/00_flp_sota_distillate.md`).
- **Design Discipline:** Topology, wire transport, and final implementation packaging are **deliberately deferred** until empirical experiments (`H01..H16`) prove or falsify the hard algorithmic boundaries below. Every open architectural fork is tied to an executable falsifiable hypothesis.

---

## 1. Core Thesis: An Engineering Oracle, Not a Text-Editor Plugin

Traditional IDEs and LSP servers operate on **characters, files, and ~20 hardcoded text RPCs**. That paradigm fails modern engineering on four axes verified across our SOTA competitor audit:

1. **Fragmented Tool Zoos & Dual-Engine Divergence:** JetBrains WebStorm documents type-resolution bugs from maintaining divergent internal vs. `tsc` engines; ReSharper dropped JS/TS and excludes SQL/NoSQL from Rename; Emacs Lisp scatters logic across `xref`, `eldoc`, `bytecomp`, `edebug`, `macrostep`, `helpful`, `eros`, `package-lint`, `elisp-autofmt`, and `Ellsp` (which spawns an external single-threaded Emacs process tied to `Eask`).
2. **Global Locks, Dumb Mode & Memory Bloat:** IntelliJ legacy PSI/VFS relies on a single global Read/Write lock, unbounded non-evicting VFS caches, and binary `Dumb Mode` (`IndexNotReadyException`); Semgrep interfile taint requires `4–8+ GB/core`; Meta Infer's naive `--purity` and `--impurity` checkers were deprecated because mutating fresh local iterators caused false impurity floods.
3. **Static-Only Blindness & Silent False Zeroes:** IntelliJ DFA silently collapses to `UNKNOWN` / `TOO_COMPLEX` (`300` states/branch, `calls.size() > 1`); `rust-analyzer`'s `proc-macro-srv` explicitly assumes trusted code with no OS sandbox; CodeQL, Glean, and OpenRewrite stop at disk snapshots (`L1`) with zero live runtime observation, zero forkable sandboxes, and zero broken-stack stitching.
4. **System-Level Questions Go Unanswered:** Senior engineers and AI agents do not merely ask *"where is symbol `foo` defined?"* — they ask:
   - *What variables/configs exist at every layer, what observability (metrics/logs/traces) exists, and where are blind error branches?*
   - *How exactly is library `X` (`tramp`, `sqlite`, `JCP`) used — from concrete library methods up through every wrapper to every business process?*
   - *What processes live in this codebase, and which are pure, locally mutating, globally mutating, idempotent, or dual-writing?*
   - *Where did control flow disappear across macros, closures stored in maps/hooks, `advice-add`, wrappers, and async queues?*
   - *How much code is dead vs. merely stale (`> N` days untouched in Git)? What are the Pareto-optimal modularization cuts? Does a cut break K8s tail latency (`p99`) or UI responsiveness (`call-process` on `post-command-hook`)?*
   - *If legacy code is rewritten (or ported across languages), what are ALL behavioral and side-effect divergences?*

### The Two-Layer Operating Model

- **Layer 1 — Deterministic Engineering Engine (`fLP`, `0` LLM calls):** Collects facts across three progressive fidelity levels (`L1 -> L2 -> L3`), stores them in a unified in-memory relational/graph engine (`bsqlite` + native indexed slabs), runs mathematical & statistical solvers (effect propagation, macro shape summaries, Leiden/hypergraph Pareto partitioning, PERT/CPM + KLL + `M/M/c` latency math, `EXPLAIN`-budgeted runtime snapshots, causal broken-stack stitching, stratified reservoir sampling, Daikon + static-filtered invariant inference), and executes safe persistent-tree refactors and auto-mocked forked runs.
- **Layer 2 — AI / Architect Orchestrator (Above `fLP`):** Never greps hundreds of files blindly. Fires batches of deterministic SQL queries and module procedures at Layer 1, selects architectural options from mathematically computed Pareto frontiers, resolves the irreducible ~10–15% semantic trade-offs and `@hole` specifications, and pins the resulting architectural laws as continuous `Live Pins`.

---

## 2. Three Progressive Fidelity Levels (`L1 -> L2 -> L3`) Unified in One Graph

Rather than forcing a binary choice between "fast but blind static text" and "heavy live debugging", all three levels write into **one shared fact graph**, tagged with `(level, confidence, freshness, origin_id)`:

| Level | Mode | Mechanism & Cost | What It Contributes | Safety & Freshness Guarantee |
|---|---|---|---|---|
| **L1** | **Free Static** | Native lossless parser + `.elc`/bytecode reader + Git history + macro `Shape Summary` (with widening) + curated stdlib/subr effect lattice (`< 500 ms`, `< 64 MiB` RSS, `0` user-code exec) | Modules, symbols, scopes, call/dependency graphs, library unwind, config/observability passport, localized effect estimates, Git age & co-change, explicit `unresolved` ledger | Safe on untrusted repositories (`0` `eval-when-compile`, `#.`, `.dir-locals.el`, or plugin execution) |
| **L2** | **Deep Static + Contained Dynamic** | Lazy compiler/typechecker + **isolated execution & runtime-tree snapshots** (`obarray`, expanded macros with Racket-style `'origin`, live hooks/`advice-add`, resolved configs, `ERT` coverage, runtime schema inference) | Closes L1 macro/DI/dynamic blind spots; establishes real process-level test coverage; detects three-way drift (`.el` vs `.elc`/`.eln` vs live `obarray`) | Runs inside forkable sandbox / persistent auto-mocks (`0` external disk/DB/net writes); content-hash invalidated (`stale` per `file_id`) |
| **L3** | **High Dynamic + Profiling** | Real workload / fault-injected / live-attached runs: `64 KiB` edge-bitmap trigger -> Ball–Larus `path_id` + Calling Context Tree + `CauseId` causal stack stitching + `KLL` latency & stratified `Algorithm L` samples -> canonical `Behavior IR` | Real execution paths, stitched broken stacks, real hot-loop & I/O tail-latency weights for Pareto solver, proven live-vs-dead code, cross-implementation `Compare(A, B)` + shrinking, Daikon invariant samples | Mandatory pre-flight `EXPLAIN` dump-cost estimator + hard byte ceiling with live `Auto-Degrade` (`Raw -> Delta/Intern -> O(1) Streaming Sketches`) |

---

## 3. The Five `Future` Modules (`f*`) & Layering Guarantee

Every higher platform layer (**Inspectors**, **Mutators**, **Generators**, **Lenses**, **AI-Native Co-Author**) sits **strictly on top of `fLP`**:

```text
           [ Inspectors / Cross-Domain Joins / Lenses / AI-Native ]
                                      ▲
                      Unified SQL + Procedure Router
               (SELECT flp.*  |  CALL flsp/frepl/fsynth/frefactor/fformat.*)
                                      │
┌─────────────────────────────────────────────────────────────────────────────┐
│                   fLP Shared Mathematical Core (Language-Agnostic)          │
│  • Unified 9-Category Fact DB (bsqlite + precomputed *_closure + file_id)   │
│  • Effect Localization & Bottom-Up Propagation Engine                       │
│  • Architectural Pareto Solver (Leiden + Hypergraph λ-1 + Git Co-Change)    │
│  • I/O & Tail-Latency Engine (PERT/CPM + KLL + Little's Law / M/M/c / r^d)  │
│  • Canonical Behavior IR + Cross-Impl Compare(A, B) + Integrated Shrinker   │
│  • Persistent Auto-Mock World (6 Archetypes: DB, Broker, API, FS, KV, Time) │
│  • Budgeted Snapshot Engine (EXPLAIN + Auto-Degrade + Algorithm L + Daikon) │
├─────────────────────────────────────────────────────────────────────────────┤
│  fLSP        │  fREPL           │  fRefactor      │  fSynth      │ fFormat  │
│  Graph +     │  Fork & Eval +   │  Persistent     │  Stratified  │ Lossless │
│  Runtime &   │  Mock World +    │  Tree Rewrites  │  Sampling +  │ Green-Red│
│  Pareto      │  Causal Probe &  │  & Scope-Safe   │  Daikon +    │ Code Lens│
│  Solvers     │  Snapshots       │  Codemods       │  @hole + Pin │ Backend  │
├─────────────────────────────────────────────────────────────────────────────┤
│        Thin Language Adapter (Pilot #1: Emacs Lisp; later Java/Py/SQL)      │
│   Parser/CST  |  9-Category Leaf Recognizers  |  L2/L3 Runtime Bridge       │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Role of Each Module

1. **`fLSP` (Graph + Solvers):** Ingests the 9 canonical fact categories across `L1/L2/L3`, precomputes reachability closures (`*_closure`), runs the 4-stage macro analyzer (`Shape Summary -> Leaf Guarantees -> Lazy Budgeted Expansion -> L2/L3 Observation`), executes the multi-objective **Architectural Pareto Solver** (Leiden + hypergraph `λ-1` + Bunch hub stripping + Git co-change + Lattix DSM continuous rules), and models I/O tail latency (`PERT/CPM`, `1 - (1 - q)^N`, `M/M/c`, `r^d` retry amplification).
2. **`fREPL` (Live Contour — 3 Internal Sub-Blocks):**
   - *Fork & Eval Engine:* Copy-on-write / persistent-state forkable REPL so destructive edits can never corrupt the session, plus hot reload with macro-dependent recompilation and `.el`/`.elc`/live-`obarray` drift checks.
   - *Persistent Mock World:* Auto-instantiates in-memory stateful mocks for 6 archetypes (**DB, Broker, API, FS, KV, Clock/Env**) straight from `fLSP` integration facts — forkable and rollable-back together with REPL state — escalating explicitly to record/replay or real backends where substitute fidelity breaks.
   - *Probe & Snapshot Engine:* Pre-flight `EXPLAIN` dump sizing, hard-capped auto-degrading snapshots (`Raw -> Delta -> O(1) Streaming`), `64 KiB` edge-bitmap novelty trigger -> Ball–Larus `path_id` + CCT, zero-GC-retention `CauseId` causal stitching for broken control flow (macros, closures-in-maps, hooks, `advice-add`, timers, queues), SLY-style non-intrusive stickers, and cross-implementation `Compare(A, B)` with Hypothesis-style choice-stream shrinking.
3. **`fRefactor` (Code Mutation Over Persistent Trees):** Executes scope-safe renames, safe deletes (hard-blocked by dark-matter `funcall`/`advice`/`reflection` with exact blockers), dependency facade extraction, Pareto module splits, and mass codemods (e.g., migrating legacy Elisp to `lexical-binding: t`) over persistent lossless trees with atomic rollback.
4. **`fSynth` (Statistical & Deterministic Synthesis):** Runs Vitter `Algorithm L` stratified reservoirs keyed by `(fn, path_id, outcome_class)` + `HLL`/`CMS`/`KLL` sketches, infers likely invariants via **Daikon** filtered by `L1` static clues and challenged by integrated-shrinking generators, generates branch-guided inputs (including buffer state), builds deterministic `@hole` TDD harnesses, and compiles SQL architectural queries into continuous `Live Pins`.
5. **`fFormat` (Code Lens Backend):** Provides the Roslyn/`rowan`-inspired immutable lossless green-red tree (interned trivia, zero-heap red cursors, error recovery), zero-noise range formatting honoring language rules (e.g., Elisp `(declare (indent ...))`), structural S-expr/AST editing, and virtual Lens projections (inline `fREPL` sticker values, effect badges) with exact bidirectional screen-to-byte mapping and `0` disk mutations.

---

## 4. The Thin Language Adapter Contract: 9 Canonical Fact Categories

Every language pack emits the same 9 categories into `flp.*` tables, each row carrying `(level, confidence, freshness, origin_id)`:

1. **Units & Symbols (`flp.units`, `flp.symbols`):** Persistent CST, namespaces, functions, macros, types, artifacts (`.elc`/`.class`), visibility, scope kind (`lexical` / `dynamic-special` / `buffer-local`).
2. **Relations, Calls & Teleports (`flp.edges`, `flp.closure`):** Direct calls, imports/requires, inheritance, loops (`hot_loop`), recursion (SCC), **control-flow teleport edges** (`store_fn`, `dispatch_indirect`, `wrap_advice`, `enqueue->dequeue`), and explicit `unresolved_dynamic` edges.
3. **Dependencies & Usage (`flp.deps`):** External packages/libraries, versions, and exact call-site bindings enabling bottom-up unwinding from any library to all reachable processes.
4. **Entrypoints & Processes (`flp.processes`):** Interactive commands, hooks, timers, HTTP/RPC routes, queue listeners, schedulers, with rolled-up process properties (`effect_class`, `is_idempotent`, `has_dual_write`, `critical_path_ms`, `observed_ratio`).
5. **Effect Leaves & State (`flp.effects`):** Curated stdlib/primitive summaries on a structured lattice (`pure`, `local_state`, `buffer_read`, `buffer_write`, `global_mut`, `io_fs_proc`, `tx_boundary`, `unknown_dynamic`) + scope-localizers (`let`, `save-excursion`, `save-match-data`, `with-temp-buffer`).
6. **Integrations, Schemas & Storage Lifecycle (`flp.integrations`, `flp.storage_lifecycle`):** External boundaries across the 6 mock archetypes, expected schemas/types, timeouts/retries/pools, plus data-storage touchpoints (serialization, cache, WAL/persistence, coupled invariants).
7. **Config & Environment Surface (`flp.configs`):** Variables across all precedence levels (`env`, config files, flags, `defcustom`/`defvar`/`dir-locals`, code defaults) and every reader/affected process.
8. **Observability & Faults (`flp.observability`):** Metrics, logs, traces/spans, signals/exceptions, error handlers, and silent fault-swallowing holes (`ignore-errors`, bare `except`).
9. **Evolution, Tests & Runtime Evidence (`flp.evolution`, `flp.snapshots`, `flp.paths`, `flp.samples`, `flp.invariants`):** Git age & co-change (computed by Core), test-to-process coverage, L2/L3 runtime snapshots, stitched causal traces, stratified samples, inferred invariants, and canonical `Behavior IR`.

---

## 5. Unified SQL + Procedure Routing Interface

All consumers (human Lenses, CLI, Layer-2 LLM) talk to one SQL catalog over `bsqlite` (with precomputed `*_closure` tables and `file_id` secondary indices):

- **Strictly Read-Only Queries:** `SELECT ... FROM flp.<table_or_view> ...`
- **Module-Routed Procedures:**
  - `CALL flsp.<solve_partitions | explain_latency | trace_teleport | audit_dead_stale>(...)`
  - `CALL frepl.<explain_dump | fork | rollback | mock_auto | snapshot | compare>(...)`
  - `CALL fsynth.<infer_invariants | gen_mock_data | gen_tdd_hole | compile_pin>(...)`
  - `CALL frefactor.<plan | apply | rollback>(...)`
  - `CALL fformat.<render | structural_edit | project_lens>(...)`

---

## 6. Falsifiable Design-Deciding Hypotheses (`H01..H16` — Emacs Lisp Pilot)

**Engineering Accountability Rule:** No mechanism above is treated as accepted until its decisive experiment below runs against the real GNU Emacs 32 corpus (`1,679` `.el`, `2.03M` LOC, `1,646` `.elc`, `626` `ERT` suites, `184,450` Git commits, live `emacs` & `bloodmacs`) with mandatory `--planted-bad` negative controls and held-out checks. Each outcome directly locks or revises the design.

| ID | Module | Falsifiable Hypothesis | Architectural Decision Fork | Status |
|---|---|---|---|---|
| **H01** | `fFormat` | Flat green-red lossless CST parses & byte-exact round-trips `100%` of `1,679` `emacs/lisp/*.el` (`2.03M` LOC) in `< 500 ms` & `< 96 MiB` RSS, recovers on broken syntax, and handles `1,000` structural edits + rollback | **Pass:** Single unified lossless green-red tree backs `fFormat`+`fLSP`+`fRefactor`. **Fail/Cap:** Split cold byte-scanner from open-file semi-transient CST (`rust-analyzer` model). | `PENDING` |
| **H02** | `fLSP` | Curated C-subr effect lattice + scope localization (`let`/`save-excursion`/`save-match-data`/`with-temp-buffer`) prevents the Meta-Infer `99%`-impure collapse across `46,832` `defun`s while catching planted `dual-write`/hidden-mutation bugs (`>= 90%` held-out precision) | **Pass:** L1 static effect roll-up powers process classification. **Fail:** Static effect labeling must be demoted to L2/L3 trace-backed observation only. | `PENDING` |
| **H03** | `fLSP` | 4-stage macro `Shape Summary + widening` resolves `>= 70%` of macro-generated bindings (`defmacro`/`cl-defstruct`/`define-minor-mode`/`defcustom`) across `emacs/lisp/` with `0` code exec, `0` hangs on planted `(while t ...)`, and `0` eval of `eval-when-compile`/`#.` | **Pass:** Untrusted L1 cold index resolves most Elisp macros safely. **Fail:** Require L2 isolated sandbox expansion before symbol-graph completeness. | `PENDING` |
| **H04** | `fLSP` | Cross-file L1 `defvar`/`defvar-local` + lexical scope resolver distinguishes lexical vs. special vs. buffer-local bindings across `1,277` lexical + `402` legacy files matching GNU Emacs 32 `byte-compile` oracle | **Pass:** L1 scope graph safely gates `fRefactor` rename & `lexical-binding` codemod. **Fail:** Gate all renames on Tier-2 byte-compiler check. | `PENDING` |
| **H05** | `fLSP` | Static teleport discovery (`add-hook`, `advice-add`, `funcall`, `autoload`, `keymap`) + library unwinding (`tramp`/`sqlite`/`call-process`) quantifies real L1 reachability vs. `unresolved_dynamic` blind spots and detects real UI-blocking `call-process` hazards | **Pass:** Measures exact L1 ceiling and validates PERT/CPM UI-blocking detector; quantifies required L2/L3 causal coverage. | `PENDING` |
| **H06** | `fLSP` | Pure-Blood direct `.elc` reader parses all `1,646` real `.elc` files in `< 150 ms` without loading VM and detects planted stale-`.elc` & live-`obarray` three-way drift | **Pass:** `.elc` is a first-class L1 artifact source. **Fail:** Fall back to live VM `load-history` only. | `PENDING` |
| **H07** | `fLSP` | Weighted Hypergraph Pareto Solver (Leiden + `λ-1` shared-`defvar` hyperedges + Bunch hub stripping + real `184,450`-commit Git co-change) beats naive Louvain/call-graph on real `emacs/lisp/{vc,org,emacs-lisp}` (`0` disconnected clusters, preserves shared state & co-change) | **Pass:** Lock Leiden + hypergraph + Git co-change Pareto solver in Core. **Fail:** Restrict solver to DSM conformance checking only. | `PENDING` |
| **H08** | `fLSP` | Unified SQL + Procedure Router (`bsqlite` + precomputed `*_closure` + `file_id` index) holds full `2.03M`-LOC Emacs index in `<= 128 MiB` RSS with `< 10 ms` flat joins and `< 2 ms` single-file `stale` invalidation | **Pass:** `bsqlite` + native `file_id` slab is sufficient up to 2M+ LOC. **Fail:** Introduce sharded/RocksDB-backed storage tier for > 500k LOC. | `PENDING` |
| **H09** | `fREPL` | Forkable Elisp REPL (COW process fork / VM snapshot) absorbs destructive `fset`/`setq`/`advice-add`/infinite-loop corruption and rolls back cleanly in `< 5 ms` with `0` residual drift and `0` disk writes | **Pass:** Uncorruptible forkable `fREPL` is viable as default eval model. **Fail:** Restrict to fresh-subprocess sandbox (higher latency). | `PENDING` |
| **H10** | `fREPL` | 6 persistent in-memory auto-mocks (`FS`, `Process`, `Net`, `SQLite`, `KV`, `Clock/Env`) synthesized from `fLSP` facts run real Elisp workflows with `0` OS/disk mutations, fork+rollback cleanly, and flag custom-protocol escalation | **Pass:** Auto-Mock World is viable as core L2/L3 isolation layer. **Fail:** Default to record/replay proxy only. | `PENDING` |
| **H11** | `fREPL` | Lightweight integer `CauseId` + Span-Link causal stitching (zero full-stack retention) reconstructs `100%` of broken control flow across macro -> closure-in-map -> `advice-add` -> hook -> timer (including silently dropped callbacks) without memory leak | **Pass:** Lock `CauseId` + SLY-style AST stickers as L3 debugging backbone. **Fail:** Limit stitching to synchronous hook/advice wrappers only. | `PENDING` |
| **H12** | `fREPL` | `64 KiB` edge bitmap -> Ball–Larus `path_id` + CCT + pre-flight `EXPLAIN` dump sizing + live `Auto-Degrade` (`Raw -> Delta -> O(1)`) handles `N = 100 -> 100,000`, cyclic cons `#1=(a . #1#)`, and `1 MiB` buffers under hard `16 MiB` cap with `0` OOM & `100%` error capture | **Pass:** Bounded budgeted L3 snapshots are production-safe. **Fail:** Disallow value payload capture in loops altogether. | `PENDING` |
| **H13** | `fREPL` | Cross-implementation `Compare(A, B)` over canonical `Behavior IR` + Hypothesis-style choice-stream shrinking catches `6/6` planted + `3/3` held-out divergences (return + buffer `point`/`match-data` + I/O effects) and shrinks to minimal counterexamples | **Pass:** Canonical `Behavior IR` + `Compare(A, B)` generalizes cleanly to cross-language migration. **Fail:** Restrict comparison to pure return values. | `PENDING` |
| **H14** | `fSynth` | Stratified `Algorithm L` reservoir (`1,000,000` events in `< 256 KiB` RAM, capturing `0.01%` rare error) + Daikon filtered by `L1` clues (`defcustom :type`, guards, `pcase`) achieves high precision on dynamic Elisp (measured raw vs. L1-filtered FP rate + Unsat Guard) | **Pass:** Daikon + L1-filter + shrinking falsifier drives `fSynth`. **Fail:** Drop Daikon on untyped languages; rely solely on branch-guided + user/LLM specs. | `PENDING` |
| **H15** | `fSynth` | Branch-guided buffer-state input synthesis + `@hole` TDD harness (`0/N RED -> N/N GREEN` via real `ERT` + `byte-compile`) + SQL `Live Pin` compiler ("no `call-process` on `post-command-hook`") work end-to-end | **Pass:** Lock 90/10 `@hole` + SQL `Live Pin` workflow. **Fail:** Narrow `fSynth` to fixture generation only. | `PENDING` |
| **H16** | `fRefactor` | Persistent lossless tree + `fLSP` scope graph executes: (1) scope-safe rename across lexical/`defvar`/`advice`/`autoload`/docstrings, (2) dark-matter-guarded safe delete, (3) legacy-to-`lexical-binding: t` codemod on real `emacs/lisp/` files (`0` new `byte-compile` warnings, `100%` comments preserved), (4) Pareto module split + atomic mid-commit rollback | **Pass:** Persistent-tree `fRefactor` is viable on 40-year-old Elisp. **Fail:** Restrict auto-refactor to lexical-only files with manual review for dynamic code. | `PENDING` |

---

## 7. Empirical Evidence Ledger (Populated After PoC Execution)

*(To be updated verbatim from `docs/design/research/flp/evidence/h01..h16.json` and `docs/design/research/flp/07_flp_poc_empirical_distillate.md` once all 16 design-deciding experiments complete.)*
