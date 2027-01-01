# `fLP` (Future Language Pack) — Architectural Vision & Empirical Design Document

- **Status:** `Empirically Calibrated Vision (16/16 Design-Deciding Elisp Experiments + Native Blood 0.0.22 Scale Probe Executed)`
- **Scope:** Ideal engineering oracle architecture for **Future** (`fLSP`, `fREPL`, `fRefactor`, `fSynth`, `fFormat`), with **Emacs Lisp** as the first real-world empirical pilot (`1,679` `.el` files / `2.03M` LOC / `1,646` `.elc` / `626` `ERT` suites / `184,450` Git commits in `emacs/`).
- **Evidence Basis:** Synthesized from 6 primary-source SOTA competitor & academic dossiers (`docs/design/research/flp/01..06_*.md`), their `distill`-verified SOTA Registered Report (`docs/design/research/flp/00_flp_sota_distillate.md`), 17 raw measured JSON evidence artifacts (`docs/design/research/flp/evidence/h01..h16.json` + `blood_native_scale.json`), and the `distill`-verified Empirical PoC Registered Report (`docs/design/research/flp/07_flp_poc_empirical_distillate.md`).
- **Design Discipline:** Topology, wire transport, and final implementation packaging remain **deliberately deferred**. Every architectural choice below is grounded in measured outcomes from `H01..H16` on branch `rnd/flp-poc` — including all 8 constrained/falsified boundaries that reshaped the design.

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

| ID | Module | Falsifiable Hypothesis | Architectural Decision Fork (Now Empirically Locked) | Status |
|---|---|---|---|---|
| **H01** | `fFormat` | Flat green-red lossless CST parses & byte-exact round-trips `100%` of `1,679` `emacs/lisp/*.el` (`2.03M` LOC), recovers on broken syntax, and handles `1,000` structural edits + rollback | **Measured:** `1,679/1,679` (`100%`) lossless round-trip, `92.9%` token sharing, `0` collateral lines on `148k`-line `ja-dic.el`, native Blood scan **`114 ms` / `15.1 MiB`**. **Constraint caught:** unclosed multi-line docstrings caused quote-parity inversion (`26/30` recovery). **Locked Decision:** Split fast native Blood cold scanner (`114 ms`) from open-file **semi-transient** green-red CST with edit-anchored string resync (`rust-analyzer` model). | `CONSTRAINED` |
| **H02** | `fLSP` | Curated C-subr effect lattice + scope localization (`let`/`save-excursion`/`save-match-data`/`with-temp-buffer`) prevents the Meta-Infer `99%`-impure collapse across `47,293` `defun`s while catching planted mutations | **Measured:** `100%` purity precision (`0` false-pure), `1.0` F1 on dual-write, `4/4` planted traps caught, purity+RO doubled (`5.73% -> 11.49%`), **but `79.5%` stayed `unknown_dynamic`** due to uncurated C-subrs + opaque `funcall`. **Locked Decision:** Curate **100% of all `1,516` Emacs C-subrs** (JetBrains `jdkAnnotations` rule) AND fuse L1 with L2/L3 runtime effect observation; never fake purity on `unknown_dynamic`. | `CONSTRAINED` |
| **H03** | `fLSP` | 4-stage macro `Shape Summary + widening` resolves `>= 70%` of macro definitions/bindings across `emacs/lisp/` with `0` exec, `0` hangs on `(while t ...)`, and `0` eval of `eval-when-compile`/`#.` | **Measured:** **`88.55%`** of `1,476` real `defmacro`s cleanly classified at L1 (`80.83%` `guaranteed_no_defs`, `76.69%` `guaranteed_no_io`), **`100%`** (`10,568/10,568`) built-in defining-macro sites (`14,203` symbols) resolved, adversarial infinite loop + `eval-when-compile` + `#.` + `.dir-locals.el` neutralized in **`0.151 ms`** (`0` exec, `0` hangs). **Locked Decision:** Untrusted L1 cold index uses 4-stage Shape Summary + widening. | `CONFIRMED` |
| **H04** | `fLSP` | Cross-file L1 `defvar`/`defvar-local` + lexical scope resolver matches GNU Emacs 32 `byte-compile` oracle | **Measured:** **`100%` Recall** (`4/4` planted traps caught), but **`3.81%` free-var / `5.13%` unused-lexical Precision** against single-file `byte-compile` due to unexpanded macros + cross-file `defvar` optimism. Also discovered all `1,679/1,679` Emacs 32 `lisp/` files are lexical (`402` use compact `lexical-binding:t` without space). **Locked Decision:** L1 scope graph is a high-recall pre-filter; **`fRefactor` MUST gate renames/codemods on Tier-2 `byte-compile`**. | `CONSTRAINED` |
| **H05** | `fLSP` | Static teleport discovery (`add-hook`, `advice-add`, `funcall`, `autoload`, `keymap`) + library unwinding (`tramp`/`sqlite`/`call-process`) + UI-blocking `N+1` hazard audit | **Measured:** `add-hook` **`95.48%`** & `advice-add` **`82.43%`** static, but **`funcall` is `96.7%` opaque (`5,216/5,394`)**! Unwound `tramp` (`3,617` nodes / `1,232` cmds), `sqlite` (`204` nodes / `120` cmds), `call-process` (`6,211` nodes / `2,287` cmds); found **`13` real UI-hook blocking chains** + **`28` direct / `350` indirect subprocess `N+1` loops** + **`717` `file-stat` `N+1` loops**. **Locked Decision:** L1 teleports + L2/L3 `CauseId` are jointly mandatory. | `CONFIRMED` |
| **H06** | `fLSP` | Direct zero-VM `.elc` reader parses all `1,646` real `.elc` files without loading VM and detects stale-`.elc` & live-`obarray` three-way drift | **Measured:** **`1,646/1,646` (`100%`)** `.elc` v31 parsed cleanly (**`29 ms`** in native Blood 0.0.22!), **`10/10`** corrupt & 3-way drift controls caught. **Locked Decision:** `.elc` is a first-class L1 artifact source. | `CONFIRMED` |
| **H07** | `fLSP` | Weighted Hypergraph Pareto Solver (Leiden + `λ-1` shared-`defvar` hyperedges + Bunch hub stripping + real `184,450`-commit Git co-change) beats naive Louvain on real `vc`/`emacs-lisp`/`org` | **Measured:** Crushed naive Louvain across all 3 real subsystems (`org/`: `λ-1` `66 -> 3`, broken co-change `63.8% -> 4.9%`; `emacs-lisp/`: `λ-1` `28 -> 1`, co-change `30.6% -> 0.0%`; `vc/`: `λ-1` `19 -> 2`, co-change `6.9% -> 1.9%`; `0` disconnected clusters). **Locked Decision:** Lock Leiden + hypergraph `λ-1` + Bunch hubs + Git co-change Pareto solver in Core. | `CONFIRMED` |
| **H08** | `fLSP` | Unified SQL + Procedure Router (`bsqlite` + precomputed `*_closure` + `file_id` index) holds full `2.03M`-LOC Emacs index in `<= 128 MiB` RSS with `< 2 ms` single-file `stale` invalidation | **Measured:** Native Blood 0.0.22 `bsqlite` loaded `71,447` symbols + 2 indices in `192 ms`, Peak `VmHWM = 29.36 MiB` (`<= 128 MiB`), `file_id` 1-file incremental patch = **`138 µs` (`0.138 ms`)**; full 11-table SQLite DB + `600k` closure rows = `84.77 MiB`; **discovered a real `1,408`-node mutually recursive SCC** in `emacs/lisp/`. **Locked Decision:** `bsqlite` + native `file_id` slab scales past 2M LOC, using **sink/domain-seeded bounded closure + dirty-SCC patching** (never unbounded full closure). | `CONFIRMED` |
| **H09** | `fREPL` | Forkable Elisp REPL (COW `fork()` + undo journal) absorbs destructive `fset`/`setq`/`advice-add`/infinite-loop corruption and rolls back in `< 5 ms` with `0` drift | **Measured:** Linux COW `os.fork()` = **`0.185 ms` p50 (`0.228 ms` p95)**; live Emacs undo-journal = **`3.8 µs` p95**, Bloodmacs undo-journal = **`12.9 µs` p95**, full `obarray` rollback = `3.55 ms` p95; infinite loops & crashes isolated cleanly (`0` drift, `0` disk writes). **Locked Decision:** OS COW `fork()` primary for crash/loop isolation + in-VM undo-journal fast path. | `CONFIRMED` |
| **H10** | `fREPL` | 6 persistent auto-mocks (`FS`, `Process`, `Net`, `SQLite`, `KV`, `Clock/Env`) synthesized from `fLSP` facts isolate workflows with `0` OS/disk mutations and clean rollback | **Measured:** Rollback across all 6 archetypes = **`0.19 µs` avg** (`100%` state equality, `escalate_to_record_replay` caught). **Two real traps caught:** (1) Emacs 32 native-comp trampolines broke `cl-letf` on `file-exists-p` unless `native-comp-enable-subr-trampolines = nil`; (2) mocking *only* L1-extracted primitives **leaked real `git` subprocesses & `meta.sqlite` disk writes**! **Locked Decision:** Containment MUST be **fail-closed at the VM/capability boundary** (blocking ALL OS/FS/Net/Proc/SQLite primitives by default); `fLSP` facts populate schemas/fixtures into the fail-closed Mock World. | `CONSTRAINED` |
| **H11** | `fREPL` | Integer `CauseId` + Span-Link causal stitching + SLY-style AST stickers reconstruct `100%` of broken control flow across macro -> alist box -> 2 `advice-add` -> hook -> timer without closure retention | **Measured:** `19/20` live checks passed (`188.8 ms`): `13/13` spans stitched in Scenario 1, `14/14` spans to `ledger-mismatch` error in Scenario 2, **exact silently-swallowing `:around` advice pinpointed (`DROPPED_UNINVOKED`)** in Scenario 3, SLY stickers (`0` source bytes modified, exact chronological replay), `0` non-scalar closure retention across `10,000` registrations in `256`-slot ring. (Single check miss was top-level test-harness stack frame overlap.) **Locked Decision:** Lock `CauseId` + Span Links + SLY AST stickers as L3 debugging backbone. | `CONFIRMED` |
| **H12** | `fREPL` | `64 KiB` edge bitmap -> Ball–Larus `path_id` + CCT + `EXPLAIN` dump sizing + live `Auto-Degrade` (`Raw -> Delta -> O(1)`) handles `N = 100..100,000` + cyclic cons `#1=(a . #1#)` + `1 MiB` buffer under `16 MiB` | **Measured:** `EXPLAIN` + live `Auto-Degrade` passed `100%` (`N=100,000` + `50x` spike + cyclic cons + `1 MiB` buffer -> **`82.5 KiB`** dump `<< 16 MiB`, `100%` error capture `352/352`, `0` OOM). **Overhead constraint caught:** Elisp bytecode instrumentation cost **`175.75%–396.74%`**. **Locked Decision:** Always-on `64 KiB` edge bitmap & `path_id` counters MUST live in the **native Bloodmacs VM dispatch loop**, never injected Elisp bytecode. | `CONSTRAINED` |
| **H13** | `fREPL` | Cross-implementation `Compare(A, B)` over `Behavior IR` + Hypothesis-style choice-stream shrinking catches `6/6` planted + `3/3` held-out divergences | **Measured:** `0` self-divergences, `0` shrink invariant violations, `1.46x` shrink in `321 ms`; caught **`6/9`** (`4/6` planted + `2/3` held-out: buffer `point`, `match-data`, error symbol, duplicate I/O, Unicode byte-vs-char, duplicate alist key), **missed 3 compound/depth-gated bugs (`D1`, `D6`, `H8`)**. **Locked Decision:** Pair `Behavior IR` + choice-stream shrinking with **concolic/branch-negation hints or L3 trace seeds** for compound predicates. | `CONSTRAINED` |
| **H14** | `fSynth` | Stratified `Algorithm L` (`1M` events in `< 256 KiB`, `0.01%` rare error) + Daikon filtered by `L1` clues + live falsification on untyped Elisp | **Measured:** `1,000,000` events in **`12.1 KiB`** active (`61.8 KiB < 256 KiB`), `193x` RNG savings, **`32/32`** rare `0.01%` errors captured (vs `0` for uniform R/L). Daikon progression: **Raw = `35.7%` P (`99` FPs)** -> **`+L1` = `64.9%` P (`34` FPs)** -> **`+Live Falsification` = `98.4%` P (`1` FP!)**, `89.9%` R (`0.1%` shy of `90%` gate), `4/4` Unsat Guard. **Locked Decision:** **BAN raw Daikon** on dynamic languages; require the 3-stage `Daikon + L1 Filter + Live Choice-Stream Falsification` loop. | `CONSTRAINED` |
| **H15** | `fSynth` | Branch-guided buffer-state synthesis + `@hole` ERT TDD + SQL `Live Pin` compiler | **Measured:** Branch-guided buffer synthesis jumped coverage **`28.57% -> 100.0%` (`14/14` branches)**; `@hole` ERT TDD `0/9 RED` -> caught `match-data`/`point` clobbers -> `9/9 GREEN` on Emacs (`36.2 ms`) & Bloodmacs (`20.7 ms`), `0` byte-compile warnings; SQL `Live Pins` caught 3-hop `post-command-hook -> call-process` in **`0.022 ms`**. **Locked Decision:** Lock 90/10 `@hole` + buffer-invariant guards + SQL `Live Pins`. | `CONFIRMED` |
| **H16** | `fRefactor` | Persistent lossless tree + `fLSP` scope graph executes scope-safe rename, dark-matter safe delete, real legacy `lexical-binding: t` codemod, Pareto split & atomic rollback | **Measured:** All 4 experiments **`PASS` (`1,102 ms`)**: 6-surface rename (`0` scope capture, `0` warnings), `6/6` dark-matter safe-delete blockers, `5/5` real historical Emacs Git pre-lexical files upgraded (`0` errors, `0` unused-lexical warnings, `100%` comments preserved), Pareto split + `optimistic_hash_conflict` + atomic rollback on file #7/10 byte-exact. **Locked Decision:** Persistent lossless `fRefactor` is proven on 40-year-old Elisp (gated by Tier-2 `byte-compile` per `H04`). | `CONFIRMED` |

---

## 7. Empirical Evidence Ledger (All 17 Measured Artifacts on `rnd/flp-poc`)

### 7.1 Native Blood 0.0.22 `--opt 3` Physical Floor (`blood_native_scale.json`)

Compiled native Blood 0.0.22 binary (`flp_poc/main.blood`) executed directly on the full GNU Emacs 32 `emacs/lisp/` corpus:
- **All `1,679` `.el` files (`77.0 MiB`, `2,031,398` lines, `7,539,672` tokens, `71,447` symbols):** scanned in **`114 ms`** (`17.8M LOC/sec`) at **`15.1 MiB` `VmHWM`** (`+11.4 MiB` over `3.67 MiB` base).
- **All `1,646` `.elc` bytecode files (`69.6 MiB`, `76,885` defs, `0` failures):** scanned in **`29 ms`** (`2.4 GB/sec`).
- **`bsqlite` `:memory:` load (`71,447` symbols + `file_id` & `name` indices):** **`192 ms`**; SQL `COUNT(*)` = **`3.88 ms`**; indexed 1-file incremental delete + reinsert = **`138 µs` (`0.138 ms`)**; **Final Peak `VmHWM` = `29.36 MiB`** (`< 23%` of our `128 MiB` ceiling).

### 7.2 Eight Architectural Laws Revised / Locked by Empirical Findings

1. **Semi-Transient CST + Edit-Anchored String Resync (`H01` + `BLOOD_NATIVE_SCALE`):** Cold whole-repo indexing runs on the fast native Blood scanner (`114 ms`, `15.1 MiB`); full lossless green-red CSTs live only for open/edited files, with incremental edit-anchored string resync to prevent multi-line docstring quote-parity inversion.
2. **100% Curated C-Subr Effect Table + L2/L3 Fusion (`H02` + `H05`):** Partial subr curation leaves `79.5%` of `47,293` Elisp functions in `unknown_dynamic` (and `96.7%` of `funcall` is opaque at L1). Every Language Pack MUST ship a complete stdlib/C-primitive effect summary table (`1,516` Emacs C-subrs) AND fuse L1 with L2/L3 runtime observations without faking purity.
3. **Tier-2 Byte-Compiler Gate Mandatory for `fRefactor` (`H04` + `H16`):** L1 scope analysis has `100%` recall (`4/4` traps) but `3.8%–5.1%` raw precision against single-file `byte-compile` due to unexpanded macros; therefore `fRefactor` MUST validate every rename and codemod through Tier-2 `byte-compile` before disk commit.
4. **Sink/Domain-Seeded Bounded Closure (`H08`):** Real `emacs/lisp/` contains a `1,408`-function mutually recursive SCC. `fLSP` MUST materialize bounded sink/domain-seeded `flp_closure` + dirty-SCC patching rather than unbounded full transitive closure.
5. **OS COW `fork()` Primary + In-VM Undo Journal Fast Path (`H09`):** `os.fork()` (`0.185 ms` p50) handles unrecoverable crashes/infinite loops; in-VM undo journal (`3.8–12.9 µs`) handles routine speculative eval rollbacks.
6. **Fail-Closed VM/Capability Containment for Auto-Mocks (`H10`):** Intercepting *only* L1-extracted primitives via `cl-letf` leaked real `git` subprocesses and `meta.sqlite` disk writes (and hit GNU Emacs 32 native-comp trampoline crashes). Mock containment MUST fail closed at the VM/capability boundary (blocking ALL OS/FS/Net/Proc/SQLite primitives by default) and use `fLSP` facts strictly to populate mock schemas/fixtures.
7. **VM-Native `64 KiB` Edge Bitmap Instead of Elisp Bytecode Instrumentation (`H12`):** Elisp-level path instrumentation added `175.75%–396.74%` overhead, while `EXPLAIN` + `Auto-Degrade` capped `N = 100,000` dumps to `82.5 KiB` (`100%` error retention). Always-on `64 KiB` edge bitmaps & `path_id` counters MUST live in the native VM dispatch loop.
8. **3-Stage Invariant Loop Only (`H14`) + Concolic Hints for `Compare` (`H13`):** Raw Daikon on untyped Elisp had `35.7%` precision (`99` FPs); ONLY `Daikon + L1 Filter + Live Choice-Stream Falsification` achieved `98.4%` precision (`1` FP). Similarly, `Compare(A, B)` MUST combine branch-literal fuzzing with concolic/L3-trace seeds for compound predicates.

- **Full Facts-Only Registered Reports (`distill/check.sh` = `PASS`):**
  - SOTA Research: [`docs/design/research/flp/00_flp_sota_distillate.md`](research/flp/00_flp_sota_distillate.md)
  - Empirical PoCs: [`docs/design/research/flp/07_flp_poc_empirical_distillate.md`](research/flp/07_flp_poc_empirical_distillate.md)
- **Raw Measured JSON Evidence:** [`docs/design/research/flp/evidence/`](research/flp/evidence/) (`h01.json`..`h16.json`, `blood_native_scale.json`) on branch `rnd/flp-poc`.
