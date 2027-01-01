# Competitor Failure Audit: Emacs Lisp (`elisp`) Language Pack (`fLP` Pilot)

## Overview

This audit evaluates six primary-source competing architectures and Emacs Lisp toolchains against Bloodmacs's `fLP` (Future Language Pack) vision (`docs/design/FLP_VISION.md`) and `language-pack` contract (`docs/design/vectors/language-pack/CONTRACT.md`). All external facts and failure modes trace directly to the verified primary-source research dossier [`docs/design/research/flp/03_lisp_live_cider_racket_pharo.md`](../../research/flp/03_lisp_live_cider_racket_pharo.md).

---

### Competitor 1: Vanilla GNU Emacs Built-In Elisp Tooling (`xref` + `eldoc` + `bytecomp` + `edebug` + `profiler` + `ert` + `load-history`)
- **Category:** Built-in native Emacs Lisp editing, byte-compilation, stepping debugger, profiling, and testing primitives
- **Evidence:** `[DOCS]` `[OBSERVED]`
- **Strengths:**
  - Zero external dependencies with direct access to live `obarray` symbol cells (`value`, `function`, `plist`), built-in `bytecomp` compiler writing `*Compile-Log*`, source-level `edebug` stepping, `profiler` CPU/memory sampling, `ert` automated testing, and `load-history` file-to-symbol tracking.
- **Problems:**
  - `load` silently shadows newer `.el` edits with stale `.elc` artifacts whenever `load-prefer-newer` is disabled (emitting only a log message), and enabling `load-prefer-newer` suppresses `.eln` native-compiled files even when they exist — producing silent three-way divergence between disk `.el`, compiled `.elc`/`.eln`, and the live mutable global `obarray`. `[DOCS]` `[OBSERVED]`
  - `bytecomp` executes arbitrary `eval-when-compile` forms and macros during compilation, offering zero safe untrusted-repository L1 analysis; `special-variable-p` can only detect permanently special variables (`defvar`, `defcustom`, `defconst`) and misses locally bound special variables. `[DOCS]` `[OBSERVED]`
  - Single shared mutable global `obarray` means exploratory evals, `advice-add`, and hook mutations corrupt live session state with no forkable REPL, no crash-safe `.changes` edit log, and no unified SQL/procedure catalog for higher layers or AI agents. `[DOCS]` `[OBSERVED]`
- **Bloodmacs Delta:**
  - Separates cold L1 zero-exec indexing (`fLSP` + native scanner + 4-stage macro `Shape Summary + widening`, `H03`) from direct zero-VM `.elc` parsing and three-way `.el`/`.elc`/live-`obarray` drift detection (`H06`), replaces mutable global `obarray` experimentation with OS COW `fork()` + in-VM undo-journal `fREPL` (`H09`), and exposes one unified `SELECT flp.*` / `CALL f*.*` router to all higher layers.

---

### Competitor 2: Doom / Community Elisp Layer (`helpful` + `macrostep` + `eros` + `package-lint` + `elisp-autofmt`)
- **Category:** Curated community configuration layer combining interactive symbol help, inline macroexpansion, eval overlays, packaging lint, and external formatting
- **Evidence:** `[DOCS]` `[OBSERVED]` `[COMMUNITY]`
- **Strengths:**
  - `helpful` shows interactively defined source code and callers beyond built-in Help; `eros` brings CIDER-inspired inline evaluation overlays; `macrostep` expands macros step-by-step inline; `package-lint` enforces ELPA/MELPA conventions; `elisp-autofmt` automates Elisp code formatting.
- **Problems:**
  - `macrostep` pretty-prints expanded forms inline inside a temporarily read-only buffer, discarding the identity of real uninterned symbols (`make-symbol`) when `eval-defun` or `edebug` re-reads the text from the buffer — breaking real macro hygiene during debugging. `[DOCS]`
  - `elisp-autofmt` requires an external Python 3.10+ runtime and forces manual package-loading hints (`elisp-autofmt-load-packages-local` containing `use-package-core`) just to format macro calls in `init.el`, exposing the cost of lacking an integrated lossless CST and macro shape table. `[DOCS]`
  - Tooling is fragmented across disconnected plugins (`helpful`, `macrostep`, `eros`, `package-lint`, `elisp-autofmt`) with no unified `fLP` fact graph, no fail-closed auto-mocked sandbox, no causal `CauseId` stitching across hooks/`advice-add`, and no transactional multi-file `fRefactor`. `[DOCS]` `[OBSERVED]`
- **Bloodmacs Delta:**
  - Replaces buffer-text macro re-reading with Racket-style non-preserved `'origin` syntax provenance (`H03`), uses a semi-transient lossless green-red CST with edit-anchored string resync (`fFormat`, `H01`), unifies inline value overlays via non-intrusive SLY-style AST stickers (`H11`), and executes Tier-2 byte-compile-gated multi-file refactors (`fRefactor`, `H04`, `H16`).

---

### Competitor 3: `Ellsp` (`elisp-lsp/Ellsp`)
- **Category:** External standalone Language Server Protocol daemon targeting Emacs Lisp for non-Emacs editors
- **Evidence:** `[DOCS]` `[COMMUNITY]`
- **Strengths:**
  - Decouples basic editor intelligence from the user's interactive UI process over standard LSP JSON-RPC so single-threaded computation does not freeze the editing frontend.
- **Problems:**
  - Delegates heavy work to a separate standard single-threaded Emacs subprocess — inheriting single-threaded blocking semantics and strict project coupling because `Ellsp` explicitly works only with projects that use `Eask` as their package manager. `[DOCS]`
  - Remains isolated from live session state, offering zero three-way `.el`/`.elc`/live-`obarray` drift detection, zero forkable `fREPL` or fail-closed 6-archetype auto-mocks, zero causal `CauseId` stitching across `96.7%`-opaque `funcall` sites, and zero SQL-routed `fSynth`/`fRefactor` pipelines. `[DOCS]` `[OBSERVED]`
- **Bloodmacs Delta:**
  - Runs the cold scanner, `.elc` parser, `flp.*` relational/graph engine, and VM-native `64 KiB` edge bitmap directly inside the unified native engine across `Eask`, `Cask`, `*-pkg.el`, `straight.el`, `elpaca`, `init.el`, and core `emacs/lisp/` trees — eliminating external `Eask`-only Emacs LSP subprocesses.

---

### Competitor 4: `CIDER` / `clj-kondo` / `nREPL` / `Orchard` (Clojure Live-IDE Benchmark)
- **Category:** Split static-plus-live Lisp IDE architecture (`clj-kondo` static analyzer + async `nREPL` + `cider-nrepl` middleware + `Orchard` library)
- **Evidence:** `[DOCS]`
- **Strengths:**
  - Cleanly decouples editor-agnostic introspection (`Orchard`), async message middleware (`nREPL`/`cider-nrepl`), and zero-exec static analysis (`clj-kondo` with `:lint-as` metadata and SCI-sandboxed hooks over span-preserving `rewrite-clj` nodes); `#dbg`/`#break` debugger and register `e` eval UX are industry benchmarks.
- **Problems:**
  - Static and live worlds remain split between separate tools (`clj-kondo` vs JVM `nREPL`), and CIDER's debugger explicitly documents gaps: set literals are not instrumented at all, map literals are only instrumented if small or naturally ordered, and the debugger does not support ClojureScript. `[DOCS]`
  - Live JVM evaluation mutates namespaces in place without OS COW `fork()` crash/infinite-loop isolation, lacks pre-flight `EXPLAIN` dump sizing with live `Auto-Degrade`, and does not ship a stratified `Algorithm L` + 3-stage `Daikon + L1 Filter + Live Falsification` invariant loop. `[DOCS]`
- **Bloodmacs Delta:**
  - Adopts `clj-kondo`'s zero-exec static discipline and `Orchard`/`nREPL`'s protocol decoupling inside `fLSP` (`SELECT flp.*` / `CALL f*.*`), then closes the static-vs-live gap inside one unified `L1 -> L2 -> L3` graph backed by COW `fork()` (`H09`), fail-closed 6-archetype auto-mocks (`H10`), VM-native `64 KiB` edge-bitmap snapshots (`H12`), and 3-stage invariant synthesis (`H14`).

---

### Competitor 5: `DrRacket` / Racket Macro Stepper & Check Syntax
- **Category:** Phase-separated macro-aware Lisp IDE built on syntax objects, `'origin` tracking, and expanded-syntax traversals
- **Evidence:** `[DOCS]`
- **Strengths:**
  - Syntax objects carry lexical scopes, source locations, and non-preserved `'origin` chains (`syntax-track-origin`) discarded during bytecode marshaling while powering `syncheck:add-arrow` binding arrows, Macro Stepper (`expand/step`), Macro Hiding, and useless-`require` detection (`check-requires`).
- **Problems:**
  - Check Syntax requires fully expanded syntax objects inside a fresh namespace — an assumption that breaks on untrusted or legacy dynamic Emacs Lisp where unexpanded macros, `eval-when-compile`, and `#.` cannot be safely executed during cold L1 indexing. `[DOCS]`
  - Focuses on compile-time syntax expansion rather than live production attachment, broken-stack causal stitching across dynamic hooks/`advice-add`/timers, persistent auto-mocked forks, or cross-implementation `Compare(A, B)` behavioral shrinking. `[DOCS]`
- **Bloodmacs Delta:**
  - Keeps DrRacket's non-preserved `'origin` tracking strictly for L2 trusted expansions (`H03`), while running L1 untrusted analysis safely via 4-stage macro `Shape Summary + widening`, and extends the engine with L3 `CauseId` causal stitching (`H11`) and `Compare(A, B)` shrinking (`H13`).

---

### Competitor 6: `Pharo Smalltalk` & `SLY` / `SLIME` (Live-Image & Sticker Benchmark)
- **Category:** Image-first live object environment (`.image`/`.sources`/`.changes`, Senders/Implementors) and Common Lisp RPC live debugger (`SLDB` + `sly-stickers`)
- **Evidence:** `[DOCS]`
- **Strengths:**
  - Pharo pairs a live `.image` heap snapshot with an append-only `.changes` log enabling per-method diff/revert and crash recovery alongside first-class Senders/Implementors queries. `SLY` replaces intrusive `print`/`break` edits with non-intrusive persistent AST stickers (`Placed -> Armed -> Replay -> Fetch -> Break-on-stickers`) stored on the Lisp side without dirtying source files, while `SLDB` provides eval-in-frame, inspect-in-frame, frame recompilation, and numbered restarts.
- **Problems:**
  - Pharo's image-first model collapses the static-file vs live-runtime boundary, leaving no fail-closed L1 static indexing for untrusted disk repositories, no cross-domain SQL/HTTP/config DBMS joins, and no deterministic `.el`/`.elc`/live-`obarray` three-way drift verification. `[DOCS]`
  - Neither Pharo nor `SLY`/`SLIME` provides pre-flight `EXPLAIN` dump sizing with live `Auto-Degrade` (`Raw -> Delta -> O(1)`), `64 KiB` VM-native edge bitmaps, zero-GC-retention `CauseId` causal stitching across broken dynamic control flow, or weighted hypergraph Pareto modularization (`Leiden` + `λ-1` + Git co-change). `[DOCS]`
- **Bloodmacs Delta:**
  - Borrows Pharo's `.changes` safety (inverted into OS COW `fork()` + in-VM undo journal, `H09`) and `SLY`'s non-intrusive stickers (rendered over `fFormat` virtual Lenses with `0` disk edits, `H11`), while adding zero-exec L1 security (`INV-01`), bounded `flp.closure` (`H08`), `EXPLAIN` + `Auto-Degrade` (`H12`), and Pareto modularization (`H07`).

---

## Comparative Matrix

| Tool / Ecosystem | Zero-Exec Untrusted L1 (`Shape Summary`) | Semi-Transient CST & `'origin` Hygiene | Three-Way `.el`/`.elc`/Live Drift | COW `fork()` + Fail-Closed 6-Archetype Mocks | `CauseId` Stitching & Non-Intrusive Stickers | `EXPLAIN` + `64 KiB` VM Bitmap + `Compare(A,B)` | 3-Stage Daikon + Hypergraph Pareto + Unified `flp.*` SQL |
|---|---|---|---|---|---|---|---|
| **Vanilla GNU Emacs** | No (`bytecomp` runs `eval-when-compile`) | No | No (stale `.elc` shadows silently) | No (single mutable `obarray`) | No (`edebug` freezes hot hooks) | No | No |
| **Doom / Community Elisp Layer** | Partial (`package-lint` / external tools) | No (`macrostep` loses uninterned identity) | No | No (`eros` mutates live `obarray`) | No | No | No |
| **`Ellsp` (`elisp-lsp`)** | No (spawns `Eask`-only Emacs) | No | No | No | No | No | No |
| **`CIDER` / `clj-kondo` / `nREPL`** | Yes (`clj-kondo` + SCI hooks) | Partial (`rewrite-clj` nodes) | No | No (in-place JVM mutation) | Partial (inline eval overlays) | No | No |
| **`DrRacket` / Macro Stepper** | Partial (fresh-ns expansion) | Yes (`'origin` chains) | No | No | No | No | No |
| **`Pharo` / `SLY` / `SLIME`** | No (live-image first) | Partial (AST/image) | No | Partial (`.changes` recovery) | Yes (`sly-stickers` + `SLDB`) | No | No |
| **Bloodmacs `fLP` (`elisp` Pilot)** | **Yes (`fLSP`, `H03`, `INV-01`)** | **Yes (`fFormat`/`fLSP`, `H01`, `H03`)** | **Yes (`fLSP`, `H06`)** | **Yes (`fREPL`, `H09`, `H10`)** | **Yes (`fREPL`/`fFormat`, `H11`)** | **Yes (`fREPL`, `H12`, `H13`)** | **Yes (`fLSP`/`fSynth`, `H07`, `H08`, `H14`, `H15`)** |
