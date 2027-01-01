# Bloodmacs `fLP` Primary-Source SOTA Research — Registered Report Distillate

- **Artifact type:** Facts-only Registered Report distillate
- **Target path:** `docs/design/research/flp/00_flp_sota_distillate.md`
- **Source corpus:** 6 primary-source research reports under `docs/design/research/flp/` (`01` through `06`)
- **Language:** English only
- **Provenance tags:** `[QUOTE]`, `[OBSERVED]`, `[MEASURED]`, `[DERIVED]`, `[NOT FOUND]`

---

## 1. REGISTRATION

- **Question:** What verified architectural mechanisms, numeric limits, empirical measurements, failure modes, and explicit retrieval gaps are documented across the 6 primary-source SOTA research reports prepared for Bloodmacs `fLP` (Future Language Pack)?
- **Method:** Read-only extraction from the 6 reports listed below (`1,983` total lines). Every item in `3. FINDINGS` maps one atomic claim to one provenance label, one source file path, and one primary source URL (or bibliographic citation where no URL appears in the source report). Verbatim blockquotes are copied byte-exact from the source reports. Editorial interpretations, architectural proposals, and design-matrix advice inside the source reports are excluded from `3. FINDINGS`.
- **Sources (file paths):**
  - `docs/design/research/flp/01_jetbrains_idea_webstorm.md` (`371` lines; `35` HTTP-200 primary source URLs listed in §6)
  - `docs/design/research/flp/02_vs_resharper_roslyn.md` (`262` lines; `24` primary source URLs listed in §6)
  - `docs/design/research/flp/03_lisp_live_cider_racket_pharo.md` (`312` lines; `36` entries listed in Primary Source Index: `35` fetched, `1` paywalled metadata-only)
  - `docs/design/research/flp/04_salsa_glean_codeql_openrewrite.md` (`469` lines; `43` primary source URLs listed in Verified Primary Sources)
  - `docs/design/research/flp/05_runtime_tracing_daikon_mocks.md` (`277` lines; `27` entries listed in §6: `23` with inline URLs, `4` bibliographic references without inline URLs)
  - `docs/design/research/flp/06_arch_solvers_k8s_latency.md` (`292` lines; `24` primary source URLs covering `18` works listed in §6)
- **Inclusion criteria:**
  - Verbatim primary-source blockquotes reproduced directly in reports `01`–`06`.
  - Verified source-code constants, annotation file counts, and local read-only corpus measurements explicitly recorded in reports `01`–`06`.
  - Published empirical numbers attributed to named papers, benchmarks, or official vendor engineering posts in reports `01`–`06`.
  - Explicit retrieval gaps and unverified/paywalled items flagged inside reports `01`–`06`.
- **Exclusion criteria:**
  - Derived `fLP` design recommendations, `Engineering Analysis` / `[ANALYSIS]` prose, and comparative decision matrices.
  - Self-reported marketing claims explicitly marked non-benchmark in source reports (such as Semgrep README percentage claims noted in `04`).
  - Unfetched paywalled full texts and HTTP-gated URLs (such as `blog.jetbrains.com` HTTP `202` empty body in `01`).

---

## 2. FLOW

- **Reports considered:** `6` markdown files (`1,983` lines total) -> **screened out:** `0` files -> **included:** `6` files.
- **Registry entries across included reports:** `189` (`35 + 24 + 36 + 43 + 27 + 24`) -> **flagged incomplete/excluded inside source reports:** `3` -> **active extracted findings:** `60` (`47` `[QUOTE]`, `4` `[OBSERVED]`, `6` `[MEASURED]`, `1` `[DERIVED]`, `2` `[NOT FOUND]`).
  - Flagged incomplete/excluded items:
    1. `blog.jetbrains.com` in `01` — returned HTTP `202` empty body during automated retrieval; excluded from citation in `01`.
    2. Roberts, Brant, & Johnson (1997) *A refactoring tool for Smalltalk* in `03` — paywalled PDF not fetched; metadata-only citation.
    3. Ammons, Ball, & Larus (PLDI 1997) paper-internal SPEC overhead table in `05` — not retrieved verbatim in `05`.
- **Findings distribution by report:**
  - `01_jetbrains_idea_webstorm.md`: `12` findings (`1–12`)
  - `02_vs_resharper_roslyn.md`: `10` findings (`13–22`)
  - `03_lisp_live_cider_racket_pharo.md`: `11` findings (`23–33`)
  - `04_salsa_glean_codeql_openrewrite.md`: `12` findings (`34–45`)
  - `05_runtime_tracing_daikon_mocks.md`: `8` findings (`46–53`)
  - `06_arch_solvers_k8s_latency.md`: `7` findings (`54–60`)

---

## 3. FINDINGS

### Report 01 — JetBrains IntelliJ IDEA & WebStorm (`docs/design/research/flp/01_jetbrains_idea_webstorm.md`)

1. `[QUOTE]` VFS serves UI contents from an application-level snapshot that can diverge from disk state (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html`):
   > "All VFS access operations go through the snapshot. ... This means that the state of the file system and the file contents displayed in the IntelliJ Platform UI come from the snapshot, which may not always match the disk's actual contents."
2. `[QUOTE]` VFS refresh detects changes solely via file timestamps (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html`):
   > "Refresh operations are based on file timestamps. If a file's contents were changed, but its timestamp remained the same, the IntelliJ Platform will not pick up the updated contents."
3. `[QUOTE]` VFS provides no facility for evicting loaded files from its snapshot (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html`):
   > "There is currently no facility for removing files from the snapshot. If a file was loaded there once, it remains there forever unless it was deleted from the disk, and a refresh operation was called on one of its parent directories."
4. `[QUOTE]` PSI elements omit cached fields to reduce RAM and recompute getters via traversal (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/psi-performance.html`):
   > "PSI has a lot of time-space compromises. There are tons of PSI elements in IDE memory, so the IntelliJ Platform and language plugins strive to keep them as compact as possible, storing very little data inside. As a result, many things are recomputed on every call of getter methods on PsiElement"
5. `[QUOTE]` File-based indexes return matching files from raw contents while stub indexes return PSI elements from serialized stub trees (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html`):
   > "File-based indexes are built directly over the content of files. Stub indexes are built over serialized stub trees. A stub tree for a source file is a subset of its PSI tree, which contains only externally visible declarations and is serialized in a compact binary format. Querying a file-based index returns the set of files matching a specific condition. Querying a stub index returns the set of matching PSI elements."
6. `[QUOTE]` `DataIndexer.map()` must depend exclusively on input file data (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/file-based-indexes.html`):
   > "The data returned by DataIndexer.map() must depend only on input data passed to the method, and must not depend on any external files. Otherwise, the index will not be correctly updated when the external data changes, and it will contain stale data."
7. `[QUOTE]` Background indexing places the IDE in Dumb Mode and throws `IndexNotReadyException` on index access (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html`):
   > "Indexing is a potentially lengthy process. It's performed in the background, and during this time, all IDE features are restricted to the ones that don't require indexes: basic text editing, version control, etc. This restriction is managed by DumbService. Violations are reported via IndexNotReadyException"
8. `[QUOTE]` Core IntelliJ data structures are not thread-safe and rely on a global Read / Write-Intent / Write lock (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/threading-model.html`):
   > "The IntelliJ Platform data structures (such as Program Structure Interface, Virtual File System, or Project root model) aren't thread-safe. Accessing them requires a synchronization mechanism ensuring that all threads see the data in a consistent and up-to-date state."
9. `[QUOTE]` UAST is non-zero-cost and does not guarantee ancestor-descendant preservation against source PSI (`01_jetbrains_idea_webstorm.md`, `https://plugins.jetbrains.com/docs/intellij/uast.html`):
   > "UAST is not a zero-cost abstraction: some methods could be unexpectedly expensive for some languages, so be careful with optimizations because it could yield the opposite effect. Converting to UElement also could require resolve for some languages in some cases, again, possibly unexpectedly expensive."
10. `[OBSERVED]` `JetBrains/intellij-community` ships `54` XML files in `java/jdkAnnotations`, including `java/lang/annotations.xml` (`1,897` lines, `431` lines matching `Contract`/`mutates`/`pure`) and `java/util/annotations.xml` (`5,285` lines, `842` lines matching `Contract`/`mutates`/`pure`), alongside the 4-kind `MutationSignature` enum (`TRANSPARENT`, `PURE`, `OTHER`, `MUTATES_ANYTHING`) (`01_jetbrains_idea_webstorm.md`, `https://api.github.com/repos/JetBrains/intellij-community/contents/java/jdkAnnotations`, `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/MutationSignature.java`).
11. `[OBSERVED]` Source-verified IntelliJ DFA and purity-inference caps are: `DEFAULT_MAX_STATES_PER_BRANCH = 300` (state merge when `processed.size() > limit / 6`, i.e., `50`), `ide.dfa.state.limit = 50000`, `MAX_CONTRACT_COUNT = 10`, and `PurityInferenceVisitor.unknownPurity()` condition `calls.size() > 1 || (!constructor && hasVolatileReads)` (`01_jetbrains_idea_webstorm.md`, `https://raw.githubusercontent.com/JetBrains/intellij-community/master/platform/analysis-impl/src/com/intellij/codeInspection/dataFlow/interpreter/StandardDataFlowInterpreter.java`, `https://raw.githubusercontent.com/JetBrains/intellij-community/master/platform/util/resources/misc/registry.properties`, `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/JavaSourceInference.java`, `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/PurityInferenceVisitor.java`).
12. `[QUOTE]` WebStorm's legacy internal TypeScript engine diverges from the TypeScript Compiler (`01_jetbrains_idea_webstorm.md`, `https://www.jetbrains.com/help/webstorm/typescript-support.html`):
    > "This default behavior may result in performance issues and in bugs in type resolution because the type evaluation algorithm that the WebStorm internal TypeScript engine uses differs from the algorithm of the TypeScript Compiler."

### Report 02 — Microsoft Visual Studio, Roslyn & JetBrains ReSharper (`docs/design/research/flp/02_vs_resharper_roslyn.md`)

13. `[QUOTE]` Roslyn's green tree is immutable, persistent, bottom-up, and width-only without parent pointers (`02_vs_resharper_roslyn.md`, `https://ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/`):
    > "The “green” tree is immutable, persistent, has no parent references, is built “bottom-up”, and every node tracks its width but not its absolute position."
14. `[QUOTE]` Roslyn's red tree is a top-down immutable facade built on demand and discarded on edit (`02_vs_resharper_roslyn.md`, `https://ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/`):
    > "The “red” tree is an immutable façade that is built around the green tree; it is built “top-down” on demand and thrown away on every edit."
15. `[QUOTE]` Roslyn avoids red-node allocations for tokens, lists, and trivia comprising `75%+` of the syntax tree (`02_vs_resharper_roslyn.md`, `https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md`):
    > "Tokens, lists, and trivia (75%+ of the tree) have no red allocations. Red node allocations are deferred until actually needed. Only the portion of the tree being actively examined incurs red node costs."
16. `[QUOTE]` Roslyn holds red children weakly inside member/accessor `{ ... }` blocks so GC can reclaim them (`02_vs_resharper_roslyn.md`, `https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md`):
    > "Certain red lists are able to hold their red children using weak references. This allows portions of the red tree to be reclaimed by the GC when they are no longer strongly reachable, without affecting correctness."
17. `[QUOTE]` Retaining `ISymbol` instances inside Roslyn incremental generator models can root old compilations (`02_vs_resharper_roslyn.md`, `https://github.com/dotnet/roslyn/blob/main/docs/features/incremental-generators.cookbook.md`):
    > "Symbols (ISymbol and anything that inherits from that interface) are never equatable, and including them in your model can potentially root old compilations and force Roslyn to hold onto lots of memory that it could otherwise free."
18. `[QUOTE]` Roslyn source generators are additive-only and cannot modify existing user code (`02_vs_resharper_roslyn.md`, `https://github.com/dotnet/roslyn/blob/main/docs/features/source-generators.cookbook.md`):
    > "Explicitly additive only. Generators can add new source code to a compilation but may not modify existing user code."
19. `[QUOTE]` ReSharper Rename excludes SQL/NoSQL files and injections (`02_vs_resharper_roslyn.md`, `https://www.jetbrains.com/help/resharper/Refactorings__Rename.html`):
    > "Feature is not available in SQL/NoSQL files and injections."
20. `[QUOTE]` ReSharper suspended active development for JS, TS, JSON, CSS, and Protobuf starting in `2022.2` (`02_vs_resharper_roslyn.md`, `https://www.jetbrains.com/help/resharper/ReSharper_by_Language_TypeScript.html`):
    > "Starting from ReSharper 2022.2, active development of productivity features for JavaScript, TypeScript, JSON, CSS, and Protobuf is suspended, and these features are disabled by default."
21. `[MEASURED]` ReSharper out-of-process mode reduced 99th-percentile response time from `316ms` to `41ms` and cut Orchard Core launch UI freezes (`>= 100 ms`) from `26 s` (ReSharper `2025.1.4` in-process) to `10.1 s` (ReSharper `2025.2` OOP), a `61%` reduction (`02_vs_resharper_roslyn.md`, `https://blog.jetbrains.com/dotnet/2025/04/01/resharpers-out-of-process-journey-major-progress-and-next-steps/`, `https://blog.jetbrains.com/dotnet/2025/08/28/resharpers-new-out-of-process-engine-cuts-visual-studio-startup-ui-freezes-by-61/`):
    > "We tested this new approach on the Orchard Core solution. During Visual Studio launch, total UI freezes of 100 ms or longer fell from 26 s with ReSharper 2025.1.4 (in-process) to 10.1 s with ReSharper 2025.2 running out of process — a 61% reduction."
22. `[QUOTE]` Visual Studio Live Unit Testing instruments builds and isolates execution in a private workspace via Windows Projected File System (`02_vs_resharper_roslyn.md`, `https://devblogs.microsoft.com/visualstudio/live-unit-testing-preview-better-and-faster/`):
    > "Live Unit Testing needs to instrument your projects on building to determine test coverage so that when you make an edit in a file, it knows which tests to run. To ensure that your regular dev workflow remains unaffected, Live Unit Testing operates on a duplicate private workspace. Live Unit Testing utilizes the Windows Projected File System optional Windows feature to maintain this private workspace."

### Report 03 — Live-Programming & Lisp IDEs (`docs/design/research/flp/03_lisp_live_cider_racket_pharo.md`)

23. `[QUOTE]` `nREPL` is structured around handlers, middleware, and message-oriented asynchronous transports (`03_lisp_live_cider_racket_pharo.md`, `https://nrepl.org/nrepl/design/overview.html`):
    > "nREPL largely consists of three abstractions: handlers, middleware, and transports. ... Finally, nREPL is fundamentally message-oriented and asynchronous (in contrast to most REPLs that build on top of streams provided by e.g. terminals)."
24. `[QUOTE]` `clj-kondo` executes static analysis on Clojure, ClojureScript, and EDN without running the user program (`03_lisp_live_cider_racket_pharo.md`, `https://github.com/clj-kondo/clj-kondo`):
    > "Clj-kondo performs static analysis on Clojure, ClojureScript and EDN. It informs you about potential errors while you are typing (without executing your program)."
25. `[QUOTE]` `clj-kondo` omits `clojure.core/eval` because GraalVM-compiled binaries cannot load new classes at runtime (`03_lisp_live_cider_racket_pharo.md`, `https://blog.michielborkent.nl/clj-kondo-hooks.html`):
    > "A widely used distribution is the binary compiled with GraalVM. One limitation of a GraalVM-compiled binary is that one cannot introduce new classes at runtime. And this is what `clojure.core/eval` does, so that's off the table."
26. `[QUOTE]` `clj-kondo` hooks run under the Small Clojure Interpreter (SCI) on `rewrite-clj` nodes preserving line/row positions (`03_lisp_live_cider_racket_pharo.md`, `https://github.com/clj-kondo/clj-kondo/blob/master/doc/hooks.md`):
    > "Hooks are interpreted using the Small Clojure Interpreter. Hooks receive Clojure code as rewrite-clj nodes, not only for performance reasons, but also because rewrite-clj nodes carry the line and row numbers for every Clojure element."
27. `[QUOTE]` Racket separates preserved syntax properties (serialized to `.zo` files) from non-preserved properties such as `'origin` (`03_lisp_live_cider_racket_pharo.md`, `https://docs.racket-lang.org/reference/stxprops.html`):
    > "Every syntax object has an associated syntax property list, which can be queried or extended with `syntax-property`. A property is set as preserved or not; a preserved property is maintained for a syntax object in a compiled form that is marshaled to a byte string or `".zo"` file, and other properties are discarded when marshaling."
28. `[QUOTE]` Pharo pairs each `.image` heap snapshot with an append-only `.changes` log supporting per-method diff/revert and crash recovery (`03_lisp_live_cider_racket_pharo.md`, `https://raw.githubusercontent.com/SquareBracketAssociates/UpdatedPharoByExample/master/PharoTour/PharoTour.pillar`):
    > "The 'changes' file logs of all source code modifications (especially all the changes you did while programming) since the `.sources` file was generated. ... This facilitates a per method history for diffs or reverting. It means that even if you did not manage to save the image file on a crash or you just forgot, you can recover your changes from this file. A changes file is always coupled with a image file. They work in pair."
29. `[QUOTE]` `SLY Stickers` attach live code annotations without writing debug code to saved source files (`03_lisp_live_cider_racket_pharo.md`, `https://joaotavora.github.io/sly/`):
    > "SLY Stickers, implemented as the `sly-stickers` contrib, is a tool for 'live' code annotations. It's an alternative to the `print` or `break` statements you add to your code when debugging. Contrary to these techniques, 'stickers' are non-intrusive, meaning that saving your file doesn't save your debug code along with it."
30. `[QUOTE]` Re-reading `macrostep`-expanded forms from a buffer loses identity of uninterned `make-symbol` symbols (`03_lisp_live_cider_racket_pharo.md`, `https://raw.githubusercontent.com/emacsorphanage/macrostep/master/README.org`):
    > "You can evaluate and edebug macro-expanded forms and step through the macro-expanded version, but the form that `eval-defun` and friends read from the buffer won't have the uninterned symbols of the real macro expansion. This will probably work OK with CL-style gensyms, but may cause problems with `make-symbol` symbols if they have the same print name as another symbol in the expansion."
31. `[QUOTE]` `Ellsp` requires `Eask` projects and exists to bypass single-threaded Emacs blocking (`03_lisp_live_cider_racket_pharo.md`, `https://raw.githubusercontent.com/elisp-lsp/Ellsp/master/README.md`):
    > "Due to its single-threaded architecture, Emacs can become unresponsive when executing computationally intensive tasks. ... Ellsp can only be used with projects that utilize Eask as their package manager."
32. `[QUOTE]` Setting `load-prefer-newer` non-nil causes GNU Emacs `load` to bypass `.eln` native-compiled files (`03_lisp_live_cider_racket_pharo.md`, `https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/loading.texi`):
    > "If the option `load-prefer-newer` is non-nil, then when searching suffixes, `load` selects whichever version of a file (`.elc`, `.el`, etc.) has been modified most recently. In this case, `load` doesn't load the `.eln` native-compiled file even if it exists."
33. `[NOT FOUND]` Full PDF text of Roberts, D., Brant, J., & Johnson, R. E. (1997), *A refactoring tool for Smalltalk*, *TAPOS* 3(4):253–263, was not fetched (paywalled; metadata-only citation in `03_lisp_live_cider_racket_pharo.md`, `https://www.semanticscholar.org/paper/A-Refactoring-Tool-for-Smalltalk-Roberts-Brant/c708c99c5bea853a4e15a0b508e7399288a0e3e8`).

### Report 04 — Incremental Compilers, Code-as-DBMS, Refactoring & Effects (`docs/design/research/flp/04_salsa_glean_codeql_openrewrite.md`)

34. `[QUOTE]` `rust-analyzer` enforces body-edit isolation so edits inside a function body preserve global derived data (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/architecture.md`):
    > **Architecture Invariant:** these crates explicitly care about being incremental. The core invariant we maintain is "typing inside a function's body never invalidates global derived data". i.e., if you change the body of `foo`, all facts about `bar` should remain intact.
35. `[QUOTE]` Salsa durability tiers skip revalidating queries that depend only on higher-durability inputs (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/salsa-rs/salsa/blob/master/src/durability.rs`):
    > We use durabilities to optimize the work of "revalidating" a query after some input has changed. Ordinarily, in a new revision, queries have to trace all their inputs back to the base inputs to determine if any of those inputs have changed. But if we know that the only changes were to inputs of low durability (the common case), and we know that the query only used inputs of medium durability or higher, then we can skip that enumeration.
36. `[QUOTE]` `rust-analyzer`'s `proc-macro-srv` client state is strictly sequential behind a lock (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/rust-lang/rust-analyzer/blob/master/crates/proc-macro-api/src/process.rs`):
    > /// The state of the proc-macro server process, the protocol is currently strictly sequential
    > /// hence the lock on the state.
37. `[QUOTE]` `rust-analyzer` assumes all workspace code is trusted and executes proc macros and build scripts by default (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/security.md`):
    > At the moment, rust-analyzer assumes that all code is trusted. Here is a **non-exhaustive** list of ways to make rust-analyzer execute arbitrary code:
38. `[OBSERVED]` `tree-sitter` `lib/src/parser.c` sets static caps `MAX_VERSION_COUNT = 6`, `MAX_VERSION_COUNT_OVERFLOW = 4`, `MAX_SUMMARY_DEPTH = 16`, `MAX_COST_DIFFERENCE = 18 * ERROR_COST_PER_SKIPPED_TREE`, and `OP_COUNT_PER_PARSER_CALLBACK_CHECK = 100` (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/tree-sitter/tree-sitter/blob/master/lib/src/parser.c`).
39. `[QUOTE]` Meta Glean's Angle query language disallows recursive queries (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/introduction.md`):
    > [^2]: If you're familiar with Datalog, it's worth noting that currently Angle is limited to non-recursive queries only.
40. `[QUOTE]` Meta Glean documents an unimplemented ownership-propagation gap for derived facts on stacked databases (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/implementation/incrementality.md`):
    > There is a problem here: suppose we have a fact F with owner A in the base DB, and we propagate a new owner B to F in a stacked DB. F's owner is now `A || B`. However, facts that derived from F in the original base DB will have ownership sets that don't include B. The consequence is that later we might have a situation where F is visible, but facts derived from it are not.
41. `[QUOTE]` GitHub CodeQL builds databases one language at a time by monitoring compiler invocations (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/github/codeql/blob/main/docs/codeql/codeql-overview/about-codeql.rst`):
    > CodeQL databases contain queryable data extracted from a codebase, for a single language at a particular point in time. The database contains a full, hierarchical representation of the code, including a representation of the abstract syntax tree, the data flow graph, and the control flow graph.
42. `[QUOTE]` GitHub Stack Graphs is no longer supported or updated upstream (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/github/stack-graphs/blob/main/README.md`):
    > **NOTE:** *This repository is no longer supported or updated by GitHub. If you wish to continue to develop this code yourself, we recommend you fork it.*
43. `[QUOTE]` Sourcegraph SCIP defines itself as a transmission format rather than a queryable storage database (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/scip-code/scip/blob/main/docs/DESIGN.md`):
    > SCIP is meant to be a *transmission* format for sending data from some producers to some consumers -- it is not meant as a *storage* format for querying.
44. `[QUOTE]` Local OpenRewrite runs require the full Lossless Semantic Tree (LST) to fit in memory and persist nothing across runs (`04_salsa_glean_codeql_openrewrite.md`, `https://github.com/openrewrite/rewrite-docs/blob/master/docs/concepts-and-explanations/lossless-semantic-trees.md`):
    > In order for OpenRewrite to work locally, the LST **must** fit into memory. This is in contrast with Moderne where the LST can be built and used in pieces.
45. `[QUOTE]` Semgrep Pro interfile analysis specifies a minimum of `4 GB` per core and lists `8 GB` per core or more (`04_salsa_glean_codeql_openrewrite.md`, `https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/overview/`):
    > While interfile analysis is more powerful, it also demands more memory resources. The Semgrep team advises a minimum of 4 GB of memory per core, but **recommends 8 GB per core or more**.

### Report 05 — Runtime Path Profiling, Async Stack Stitching, Dynamic Invariants & Mocking (`docs/design/research/flp/05_runtime_tracing_daikon_mocks.md`)

46. `[MEASURED]` Ball–Larus acyclic path profiling averaged `31%` overhead versus `16%` for edge profiling on SPEC95, averaging `88` instructions per path versus `34` predicted from edge profiles (`05_runtime_tracing_daikon_mocks.md`, `https://ieeexplore.ieee.org/document/566146`):
    > Remarkably, although path profiling collects far more information than block or edge profiling, its overhead can be lower and is usually comparable—on the SPEC95 benchmarks, path profiling's average overhead is 31%, while efficient edge profiling's overhead is 16%.
47. `[OBSERVED]` AFL++ tracks edge transitions in a `65536`-byte (`64 KiB`) shared-memory bitmap collapsed into `8` logarithmic counter buckets (`1`, `2`, `3`, `4–7`, `8–15`, `16–31`, `32–127`, `128+`) (`05_runtime_tracing_daikon_mocks.md`, `https://aflplus.plus/docs/technical_details/`).
48. `[QUOTE]` V8 v7.3 zero-cost async stack traces cover `await` in async functions and `Promise.all()` (`05_runtime_tracing_daikon_mocks.md`, `https://v8.dev/blog/fast-async`):
    > On top of that, we've improved the developer experience via zero-cost async stack traces, which work with `await` in async functions and `Promise.all()`.
49. `[MEASURED]` `rr` recording and replay slowdown is under `2x` on evaluated workloads (`05_runtime_tracing_daikon_mocks.md`, `https://www.usenix.org/conference/atc17/technical-sessions/presentation/ocallahan`):
    > Section 3 describes this work, and Section 4 gives some performance results, showing that on important application workloads rr recording and replay slowdown is less than a factor of two.
50. `[QUOTE]` KLL quantile sketch achieves $O((1/\varepsilon)\log \log (1/\delta))$ space with a matching lower bound (`05_runtime_tracing_daikon_mocks.md`, `https://arxiv.org/abs/1603.05346`):
    > This paper obtains an $O((1/\varepsilon)\log \log (1/\delta))$ space sketch and a matching lower bound. This resolves the open problem and proves a qualitative gap between randomized and deterministic quantile sketching.
51. `[QUOTE]` HyperLogLog estimates cardinalities beyond $10^9$ with typical accuracy of `2%` in `1.5 kilobytes` (`05_runtime_tracing_daikon_mocks.md`, `https://dmtcs.episciences.org/`):
    > For instance, the new algorithm makes it possible to estimate cardinalities well beyond $10^9$ with a typical accuracy of 2% while using a memory of only 1.5 kilobytes.
52. `[MEASURED]` Daikon specifications checked with ESC/Java scored over `90%` precision and recall (`05_runtime_tracing_daikon_mocks.md`, Nimmer & Ernst, ISSTA 2002):
    > Measured against this verification task, the generated specifications scored over 90% on precision, a measure of soundness, and on recall, a measure of completeness.
53. `[NOT FOUND]` Paper-internal SPEC overhead table from Ammons, Ball, & Larus (ACM SIGPLAN PLDI 1997) was not retrieved verbatim in `05_runtime_tracing_daikon_mocks.md`.

### Report 06 — Architectural Decomposition Solvers & I/O-Bound Latency Modeling (`docs/design/research/flp/06_arch_solvers_k8s_latency.md`)

54. `[QUOTE]` Bunch preprocesses and removes omnipresent modules with unusually high fan-in/connectivity (`06_arch_solvers_k8s_latency.md`, `https://doi.org/10.1109/TSE.2006.31`):
    > "Bunch can automatically detect and remove omnipresent modules, which are modules that have an unusually large number of connections to the other modules in the system."
55. `[MEASURED]` In Traag et al. (2019) experiments, Louvain yielded up to `25%` badly connected and up to `16%` disconnected communities (`06_arch_solvers_k8s_latency.md`, `https://www.nature.com/articles/s41598-019-41695-z`):
    > "In our experimental analysis, we observe that up to 25% of the communities are badly connected and up to 16% are disconnected."
56. `[QUOTE]` KaHyPar connectivity metric sums $(\lambda - 1)$ across all hyperedges/nets (`06_arch_solvers_k8s_latency.md`, `https://arxiv.org/abs/2106.08696`):
    > "The connectivity metric additionally takes into account the actual number $\lambda$ of blocks connected by a net. By summing the $(\lambda - 1)$-values of all nets, one accurately models the total communication volume of parallel sparse matrix-vector multiplication and once more gets a metric that reverts to edge-cut for plain graphs."
57. `[DERIVED]` Fan-out tail exceedance probability $P(\text{overall slow}) = 1 - (1 - q)^N$: at $q = 0.01$ and $N = 100$, $1 - 0.99^{100} \approx 0.634$ (`63.4%`), matching Dean & Barroso's stated `63%` example (`06_arch_solvers_k8s_latency.md`, `https://doi.org/10.1145/2408776.2408794`).
58. `[QUOTE]` CRISP ran on Uber's backend with `~40K` endpoints serving over `100` million active daily users (`06_arch_solvers_k8s_latency.md`, `https://www.usenix.org/conference/atc22/presentation/zhang-zhizhou`):
    > "We have applied CRISP’s capabilities on Uber’s entire backend system composed of ~40K endpoints that cater to real-time requests from more than 100 million active daily users worldwide."
59. `[QUOTE]` Independent retries of `3` attempts across a `5`-layer call stack produce a `243x` database load multiplier (`3^5 = 243`) (`06_arch_solvers_k8s_latency.md`, `https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/`):
    > "Distributed systems often have multiple layers. Consider a system where the customer's call causes a five-deep stack of service calls. It ends with a query to a database, and three retries at each layer. What happens when the database starts failing queries under load? If each layer retries independently, the load on the database will increase 243x, making it unlikely to ever recover. This is because the retries at each layer multiply — first three tries, then nine tries, and so on."
60. `[MEASURED]` Local read-only GNU Emacs 32 (`emacs/`, commit `6e3df2a4b3e`) textual counts reported in `06_arch_solvers_k8s_latency.md` §4.1: `1,679` `.el` files, `184,450` Git commits, `589` `call-process` matches across `198` files, `13,489` `(defvar ...)` matches across `1,229` files, `1,709` `(add-hook ...)` matches, and `81` `(advice-add ...)` matches.

---

## 4. THREATS TO VALIDITY

- **Secondary-layer extraction:** This distillate extracts quotes and numbers recorded in `docs/design/research/flp/01..06`; it did not re-fetch the `189` external URLs over the network during distillation.
- **Automated retrieval gates:** `blog.jetbrains.com` returned HTTP `202` empty body during report `01` retrieval, leaving JetBrains blog indexing benchmarks unverified in `01` (whereas report `02` retrieved two `blog.jetbrains.com/dotnet/` posts directly).
- **Paywalled and missing primary data:** Roberts, Brant, & Johnson (1997) in `03` is cited from bibliographic metadata only; Ammons, Ball, & Larus (PLDI 1997) SPEC overhead table is absent from `05`; 4 entries in `05` §6 lack inline URLs.
- **Self-reported and hardware-specific measurements:** ReSharper OOP figures (`316ms -> 41ms`, `26 s -> 10.1 s`), CRISP scale (`~40K` endpoints), `rr` (`< 2x` on Linux x86-64 with PMCs), and Daikon+ESC/Java (`>90%` on a specific verification task) reflect vendor/paper setups and do not generalize unconditionally across languages, OSes, or workloads.
- **Textual regex baseline in Emacs Lisp:** Item `60` counts raw textual matches in `emacs/lisp/` (including docstrings and comments), not AST-filtered symbol references.
- **Analytic model assumptions:** Item `57` ($1 - (1 - q)^N$) assumes independent sub-request latencies; correlated failures, shared locks, or GC pauses violate independence.

---

## 5. VERDICT

useful

---

## 6. REPRODUCTION

- **Files read:**
  - `/home/veschin/.gemini/config/skills/distill/SKILL.md`
  - `/home/veschin/.gemini/config/skills/distill/scripts/check.sh`
  - `/home/veschin/work/bloodmacs/docs/design/research/flp/01_jetbrains_idea_webstorm.md` (`371` lines)
  - `/home/veschin/work/bloodmacs/docs/design/research/flp/02_vs_resharper_roslyn.md` (`262` lines)
  - `/home/veschin/work/bloodmacs/docs/design/research/flp/03_lisp_live_cider_racket_pharo.md` (`312` lines)
  - `/home/veschin/work/bloodmacs/docs/design/research/flp/04_salsa_glean_codeql_openrewrite.md` (`469` lines)
  - `/home/veschin/work/bloodmacs/docs/design/research/flp/05_runtime_tracing_daikon_mocks.md` (`277` lines)
  - `/home/veschin/work/bloodmacs/docs/design/research/flp/06_arch_solvers_k8s_latency.md` (`292` lines)
- **Verification commands:**
  ```sh
  ls -la /home/veschin/work/bloodmacs/docs/design/research/flp/ && wc -l /home/veschin/work/bloodmacs/docs/design/research/flp/0*.md
  /home/veschin/.gemini/config/skills/distill/scripts/check.sh /home/veschin/work/bloodmacs/docs/design/research/flp/00_flp_sota_distillate.md
  ```
