# Evidence-Based Research: Incremental Compilers, Code-as-DBMS, Lossless Refactoring, and Effect Localization for Bloodmacs `fLP`

- **Scope:** `rust-analyzer` (Salsa, `rowan`, `proc-macro-srv`), `tree-sitter`, Meta Glean, GitHub CodeQL, GitHub Stack Graphs, Sourcegraph SCIP, OpenRewrite LST, Semgrep, and static purity/effect-localization systems (Koka, Flix, Scala 3 Capture Checking, Meta Infer, Erlang Dialyzer).
- **Target Context:** Bloodmacs Future Language Pack (`fLP`) / `language-pack` vector architecture (`docs/design/vectors/language-pack/CONTRACT.md`).
- **Evidence Policy:** Every verified primary fact is tagged inline with `[SOURCE: <url>]` and backed by verbatim blockquotes retrieved directly from primary repositories, official documentation, or academic publications on `2027-01-01`. Design interpretations, cross-system comparisons, and Bloodmacs gap mappings are explicitly separated under `[ANALYSIS]`.
- **Non-Goals / Exclusions:** No benchmark numbers from third-party blog posts or synthetic comparisons are cited unless stated directly by the primary source.

---

## Executive Comparison Matrix

| System | Primary Role | Incremental Unit & Mechanism | Persistence / Schema Model | Mutation / Refactoring | Arbitrary Code / Macro Execution | Purity / Local Mutation Handling |
|---|---|---|---|---|---|---|
| **`rust-analyzer` + Salsa + `rowan`** | Live IDE semantic compiler | Demand-driven red-green DAG, backdating (early cutoff), 4 durability tiers | Ephemeral in-memory DB (`FileId`, `CrateGraph`); lossless immutable green-red CST | Syntax-tree assists & refactors (`ide-assists`); no DBMS query layer | Out-of-process `proc-macro-srv` (no OS sandbox; assumes trusted code) | Pure deterministic Salsa queries enforced by `&db` signature |
| **`tree-sitter`** | Incremental CST parser | Subtree reuse via `ts_tree_edit` + `old_tree`; bounded GLR (`MAX_VERSION_COUNT = 6`) | In-memory CST (`TSTree`) per file; no semantics | Read-only CST (external edit drivers rewrite text) | None (zero build/macro exec) | Not applicable (syntactic only) |
| **Meta Glean** | Code-as-DBMS at monorepo scale | Ownership sets (`UsetId`, `||`/`&&`), slices, stacked DBs | RocksDB or LMDB key-value store; strongly typed schema + Angle queries | Read-only fact store (tools consume queries externally) | Offline external indexers (no runtime execution inside query server) | Immutable DAG facts; derived facts are pure non-recursive Angle views |
| **GitHub CodeQL** | Security/variant analysis DBMS | Batch DB snapshots per language per commit; no incremental edit loop | Single-dir relational DB (AST, CFG, DFG) queried via OO-Datalog `QL` | Read-only analysis & SARIF/path alerts | Monitors build process for compiled languages | Static DFG/taint; models unknown library calls conservatively |
| **GitHub Stack Graphs** | Syntactic name resolution (archived) | Per-file isolated subgraphs stitched at query time via path-finding stack | Graph artifacts constructed via Tree-sitter Graph (TSG) | Read-only navigation (go-to-def, refs) | None (purely syntactic; zero build execution) | Not applicable |
| **Sourcegraph SCIP** | Code-intel transmission format | File-level document emission; streaming Protobuf concatenation | Protobuf (`proto3`) wire schema; explicitly not a query/storage DB | Explicit non-goal | Delegated to external indexers (compiler-backed or heuristic) | Not applicable |
| **OpenRewrite LST** | Formatting-preserving mass codemods | None locally (rebuilt in memory per run); serialized batch LSTs in Moderne | In-memory type-attributed, format-preserving LST per repository | Primary goal: repeatable multi-file recipes preserving whitespace | Invokes language compiler (`javac`, `tsc`, etc.) during parse | Imperative recipe visitors mutating in-memory LST snapshots |
| **Semgrep** | Pattern & taint static analysis | Single-function/file OSS; `--pro-intrafile` / `--pro` (`interfile: true`) | AST/generic token stream; no persistent code DBMS | Pattern-defined autofix hints only (no full semantic LST) | None (static pattern & dataflow engine) | Propagators are intraprocedural only; taint models untrusted data flow |

---

## 1. Demand-Driven Incremental Compilers & Resilient Syntax Trees

### 1.1 `rust-analyzer`, Salsa, and Durability Levels

`[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/architecture.md]`

> On the highest level, rust-analyzer is a thing which accepts input source code from the client and produces a structured semantic model of the code.
> ...
> The analyzer keeps all this input data in memory and never does any IO. Because the input data is source code, which typically measures in tens of megabytes at most, keeping everything in memory is OK.

`rust-analyzer` enforces hard architectural boundaries between pure syntax, opaque database inputs, incremental HIR lowering, and editor-facing POD APIs `[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/architecture.md]`:

> **Architecture Invariant:** parsing never fails, the parser produces `(T, Vec<Error>)` rather than `Result<T, Error>`.

> **Architecture Invariant:** `syntax` crate is completely independent from the rest of rust-analyzer. It knows nothing about salsa or LSP.

> **Architecture Invariant:** `base-db` doesn't know about file system and file paths. Files are represented with opaque `FileId`, there's no operation to get an `std::path::Path` out of the `FileId`.

> **Architecture Invariant:** these crates explicitly care about being incremental. The core invariant we maintain is "typing inside a function's body never invalidates global derived data". i.e., if you change the body of `foo`, all facts about `bar` should remain intact.

`rust-analyzer` achieves body-edit isolation through `ItemTree` (a condensed per-file summary stable across function-body edits), `DefMap` (crate module tree and scopes), and `Body` (expression bodies). On top of `hir`, `AnalysisHost` accepts transactional `apply_change` deltas and produces immutable `Analysis` snapshots `[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/architecture.md]`.

Salsa implements the **red-green algorithm** with revision tracking, **backdating** (value-equality early cutoff), and **durability levels** `[SOURCE: https://github.com/salsa-rs/salsa/blob/master/book/src/overview.md]`:

> - Salsa separates out the "incremental computation" (the function `your_program`) from some outer loop that is defining the inputs.
> - Salsa assumes that `your_program` is a purely deterministic function of its inputs, or else this whole setup makes no sense.
> - The mutation of inputs always happens outside of `your_program`, as part of this master loop.

`[SOURCE: https://github.com/salsa-rs/salsa/blob/master/book/src/reference/algorithm.md]`

> If the module text is changed, we saw that we have to re-execute `parse_module`, but there are many changes to the source text that still produce the same AST. For example, suppose we simply add a comment? In that case, if `type_check` is called again, we will:
> - First re-execute `parse_module`, since its input changed.
> - We will then compare the resulting AST. If it's the same as last time, we can *backdate* the result, meaning that we say that, even though the inputs changed, the output didn't.

Salsa's source code defines exactly four durability levels (`Low = 0`, `Medium = 1`, `High = 2`, `NeverChange = 3`), where `NEVER_CHANGE` needs no runtime revision slot `[SOURCE: https://github.com/salsa-rs/salsa/blob/master/src/durability.rs]`:

> By default, inputs have [`Durability::LOW`] and interned values have [`Durability::NEVER_CHANGE`]. Inputs can be explicitly set with other durabilities.
>
> We use durabilities to optimize the work of "revalidating" a query after some input has changed. Ordinarily, in a new revision, queries have to trace all their inputs back to the base inputs to determine if any of those inputs have changed. But if we know that the only changes were to inputs of low durability (the common case), and we know that the query only used inputs of medium durability or higher, then we can skip that enumeration.

- `Durability::LOW`: frequently edited workspace files.
- `Durability::MEDIUM`: occasionally changing metadata (e.g., `Cargo.toml`).
- `Durability::HIGH`: standard library or crates.io sources.
- `Durability::NEVER_CHANGE`: permanently frozen fields (mutating panics).

`[ANALYSIS]` Durability solves *graph revalidation overhead* when edits stay inside volatile workspace files, and backdating (`ItemTree` + AST equality) solves *semantic ripple*. However, Salsa's fundamental contract forbids side effects and forbids reading external live runtime state inside tracked queries. It also does not provide ad-hoc relational querying (`SELECT`/`JOIN`) across derived structures—every query must be compiled into Rust ahead of time.

### 1.2 `rowan`: Lossless Red-Green Syntax Trees

`rowan` implements full-fidelity concrete syntax trees modeled after Roslyn and Swift's `libsyntax` `[SOURCE: https://github.com/rust-analyzer/rowan/blob/master/README.md]`:

> Rowan is a library for lossless syntax trees, inspired in part by Swift's libsyntax.

Its three-layer design separates immutable data from parent-aware positional views `[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/syntax.md]`:

> - Syntax trees are lossless, or full fidelity. All comments and whitespace get preserved.
> - Syntax trees are semantic-less. They describe *strictly* the structure of a sequence of characters, they don't have hygiene, name resolution or type information attached.
> - Syntax trees are simple value types. It is possible to create trees for a syntax without any external context.

> The syntax tree consists of three layers:
> - GreenNodes
> - SyntaxNodes (aka RedNode)
> - AST
>
> Of these, only GreenNodes store the actual data, the other two layers are (non-trivial) views into green tree.

Key implementation details documented in `syntax.md` `[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/syntax.md]`:
- **Structural sharing via interning:** `GreenNode` is a single-allocation dynamically sized type (DST: `ref_count | kind | text_len | n_children | children...`) with tagged child pointers (`Either<Arc<Node>, Arc<Token>>`). Identical tokens and interior subtrees are interned per file and shared safely because green nodes carry no absolute offsets or parent pointers.
- **Red cursors (zippers):** `SyntaxNode` adds `offset` and `parent: Option<SyntaxNode>`, resolving identity collisions (e.g., two identical `x + 2` expressions in the same function).
- **Error representation:** Missing mandatory grammar elements are simply omitted; erroneous extra tokens are wrapped in `ERROR` nodes treated like any other node.
- **Memory lifecycle:** Syntax trees are "semi-transient": `rust-analyzer` does not keep syntax trees for every file in memory simultaneously, instead lowering them to compact semantic IRs and re-parsing on demand.
- **Known caveat:** Accessing a child of a specific kind performs a linear scan over children (unlike Roslyn/Swift fixed-slot `O(1)` access), and the library contains audited-incomplete `unsafe` code (flagged explicitly in `security.md`).

### 1.3 `proc-macro-srv`: Out-of-Process Execution & Trust Reality

`rust-analyzer` isolates procedural macro expansion into an external server process `[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/crates/proc-macro-api/src/lib.rs]`:

> We separate proc-macro expanding logic to an extern program to allow different implementations (e.g. wasm or dylib loading). And this crate is used to provide basic infrastructure for communication between two processes: Client (RA itself), Server (the external program)

`proc-macro-api` exposes two wire formats over child `stdin`/`stdout` pipes `[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/crates/proc-macro-api/src/lib.rs]`:
- `JsonLegacy` (`json-legacy`): newline-delimited JSON.
- `BidirectionalPostcardPrototype` (`bidirectional-postcard-prototype`): postcard protocol with sub-request callbacks (gated behind `RUST_ANALYZER_USE_POSTCARD` and compiler version `>= 1.93.0`).

`[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/crates/proc-macro-api/src/process.rs]`

> /// The state of the proc-macro server process, the protocol is currently strictly sequential
> /// hence the lock on the state.

On the server side, `proc-macro-srv` loads compiled dynamic libraries (`dylib::Expander`) with a fixed 8 MiB expander stack (`EXPANDER_STACK_SIZE = 8 * 1024 * 1024`) and converts `tt` token streams via `rustc_proc_macro` `[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/crates/proc-macro-srv/src/lib.rs]`. Notably, cross-`AstId` span joining is still unimplemented (`None`).

Crucially, `rust-analyzer` explicitly states that out-of-process isolation is **not** a security sandbox `[SOURCE: https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/security.md]`:

> At the moment, rust-analyzer assumes that all code is trusted. Here is a **non-exhaustive** list of ways to make rust-analyzer execute arbitrary code:
> - proc macros and build scripts are executed by default
> - `.cargo/config` can override `rustc` with an arbitrary executable
> - `rust-toolchain.toml` can override `rustc` with an arbitrary executable
> - VS Code plugin reads configuration from project directory, and that can be used to override paths to various executables, like `rustfmt` or `rust-analyzer` itself.
> - rust-analyzer's syntax trees library uses a lot of `unsafe` and hasn't been properly audited for memory safety.

`[ANALYSIS]` For Bloodmacs `fLP` (and especially Elisp macros, which execute arbitrary Lisp at compile/expansion time), `proc-macro-srv` demonstrates two essential lessons:
1. Out-of-process IPC solves **crash/panic/ABI isolation**, not **side-effect containment or untrusted-repo safety**.
2. A single mutex-serialized IPC pipe (`ProcessSrvState`) becomes a latency bottleneck under concurrent speculative expansion unless multiplexed or forked per worker snapshot.

### 1.4 `tree-sitter`: Incremental Parsing, Bounded GLR, and Error Recovery

`tree-sitter` pairs a Rust CLI grammar generator (compiling `grammar.js` to C `parser.c`) with a zero-dependency C11 runtime library (`libtree-sitter`) `[SOURCE: https://github.com/tree-sitter/tree-sitter/blob/master/docs/src/index.md]`:

> Tree-sitter is a parser generator tool and an incremental parsing library. It can build a concrete syntax tree for a source file and efficiently update the syntax tree as the source file is edited. Tree-sitter aims to be:
> - **General** enough to parse any programming language
> - **Fast** enough to parse on every keystroke in a text editor
> - **Robust** enough to provide useful results even in the presence of syntax errors
> - **Dependency-free** so that the runtime library (which is written in pure C11) can be embedded in any application

Incremental reuse requires exact edit synchronization before re-parsing `[SOURCE: https://github.com/tree-sitter/tree-sitter/blob/master/lib/include/tree_sitter/api.h]`:

> If you are parsing this document for the first time, pass `NULL` for the `old_tree` parameter. Otherwise, if you have already parsed an earlier version of this document and the document has since been edited, pass the previous syntax tree so that the unchanged parts of it can be reused. This will save time and memory. For this to work correctly, you must have already edited the old syntax tree using the [`ts_tree_edit`] function in a way that exactly matches the source code changes.

The parser runtime also supports cancellation via `TSParseOptions` progress callback, checked every `100` operations (`OP_COUNT_PER_PARSER_CALLBACK_CHECK = 100`) `[SOURCE: https://github.com/tree-sitter/tree-sitter/blob/master/lib/src/parser.c]`.

To prevent exponential blowup in GLR ambiguity and error recovery, `parser.c` enforces hard static caps `[SOURCE: https://github.com/tree-sitter/tree-sitter/blob/master/lib/src/parser.c]`:

```c
static const uint32_t MAX_VERSION_COUNT = 6;
static const uint32_t MAX_VERSION_COUNT_OVERFLOW = 4;
static const uint32_t MAX_SUMMARY_DEPTH = 16;
static const uint32_t MAX_COST_DIFFERENCE = 18 * ERROR_COST_PER_SKIPPED_TREE;
```

> ```c
> if (a.cost < b.cost) {
>   if ((b.cost - a.cost) * (1 + a.node_count) > MAX_COST_DIFFERENCE) {
>     return ErrorComparisonTakeLeft;
>   }
> ```

`[ANALYSIS]` Tree-sitter is ideal for **CAP-02 cheap static indexing** and live editor syntax trees with zero build execution. Note also that the official implementation chapter (`docs/src/5-implementation.md`) leaves the Runtime section as `WIP`, making `lib/src/parser.c` the authoritative source for its GLR version caps. Its key limitation is zero built-in semantic awareness: it cannot expand macros, resolve dynamic bindings, or preserve cross-file types.

---

## 2. Code-as-DBMS & Cross-Language Indexing Schemas

### 2.1 Meta Glean: Typed Predicate Facts, Angle, and Incremental Ownership

Glean stores immutable, strongly typed code facts as a deduplicated DAG on top of RocksDB or LMDB `[SOURCE: https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/introduction.md]`:

> - An **efficient storage backend** built on RocksDB, for storing facts. Facts are immutable terms described by user-defined schemas, and form a DAG. Facts are automatically de-duplicated by the storage backend.
> - A query engine implementing our **declarative query language Angle**. Angle is a logic language with similarities to Datalog, but with extensions that make it suitable for building complex queries over Glean data.

Crucially, Glean documents two deliberate scoping tradeoffs in footnotes `[SOURCE: https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/introduction.md]`:

> [^1]: while we could in principle store the full AST, for efficiency reasons we typically store only the parts we need for the clients we want to support. Usually that means things like the locations of definitions and cross-references, but not expressions.
>
> [^2]: If you're familiar with Datalog, it's worth noting that currently Angle is limited to non-recursive queries only.

**Derived predicates** come in two modes `[SOURCE: https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/derived.md]`:
- **`stored` derived predicates:** precomputed and materialized into the DB via `glean derive` (must run bottom-up for dependent predicates, and before `glean finish`). Used heavily to invert index field order.
- **On-demand derived predicates:** computed at query time for schema migration (backward/forward compatibility) and language-neutral abstraction layers such as `codemarkup.angle`.

**Prefix-indexing performance** drives schema design `[SOURCE: https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/angle/efficiency.md]`:

> Glean indexes facts by a prefix of their keys, so if we know the prefix when searching for facts this will be a lot faster. Often this difference is absolutely crucial; the difference is between *O(log n)* and *O(n)*, so when the database is large this can be many orders of magnitude.

**Database backend constraints** `[SOURCE: https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/implementation/db.md]`:
- Supports RocksDB and LMDB via `entities` (`fact ID -> (key, value)`) and `keys` (`key -> fact ID`).
- Because LMDB limits key sizes (~2 kB), Glean truncates duplicate prefixes in `keys`, requiring `O(n)` collision scans against `entities` on rare long keys, and explicitly dropped strict lexicographic iterator ordering to support limited key sizes (PR #647).
- Supports local `--db-memory`, `--db-tmp`, `--db-root`, and remote Thrift servers; databases transition from `Incomplete` (queryable during writes) to `Complete` (immutable, backed up to S3) `[SOURCE: https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/databases.md]`.

**Incrementality via ownership sets (`UsetId`)** `[SOURCE: https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/implementation/incrementality.md]`:
- Facts are annotated with owning units (e.g., per file/module; finer granularity like per-function explodes unique set counts; Glean observes 10–100x more facts than sets).
- Ownership expressions form boolean DAGs (`unit | set_1 || ... || set_n | set_1 && ... && set_n`), compressed with Elias-Fano coding and interval-mapped in `factOwners`.
- Excluding modified units computes a visibility bitmap (**slice**). Dependent base facts propagate owners with disjunction (`A || B`, guaranteeing zero dangling references) in `O(facts)` time and space; derived facts combine premise owners with conjunction (`O1 && ... && On`).
- **Documented unresolved gap for incremental derivation on stacked DBs** `[SOURCE: https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/implementation/incrementality.md]`:

> There is a problem here: suppose we have a fact F with owner A in the base DB, and we propagate a new owner B to F in a stacked DB. F's owner is now `A || B`. However, facts that derived from F in the original base DB will have ownership sets that don't include B. The consequence is that later we might have a situation where F is visible, but facts derived from it are not.
> ... At the time of writing, this isn't implemented yet.

`[ANALYSIS]` Glean's ownership-slice architecture is one of the strongest precedents for multi-version code DBMS design, and `codemarkup.angle` directly validates decoupling raw per-language schemas from unified derived views. However:
1. Angle forbids recursion (blocking transitive call closures, taint, and reachability directly in Angle).
2. Stacked incremental derived-fact ownership propagation is incomplete.
3. It models offline immutable commit snapshots, not unsaved editor buffer forks or live process state.

### 2.2 GitHub CodeQL: Relational AST + CFG + DFG & Taint Tracking

CodeQL treats a single-language codebase snapshot as a queryable relational database queried via the object-oriented logic language QL `[SOURCE: https://github.com/github/codeql/blob/main/docs/codeql/codeql-overview/about-codeql.rst]`:

> For compiled languages, extraction works by monitoring the normal build process. Each time a compiler is invoked to process a source file, a copy of that file is made, and all relevant information about the source code is collected.
> ...
> For multi-language codebases, databases are generated one language at a time.

> CodeQL databases contain queryable data extracted from a codebase, for a single language at a particular point in time. The database contains a full, hierarchical representation of the code, including a representation of the abstract syntax tree, the data flow graph, and the control flow graph.

On top of AST and CFG tables, QL builds both **local** (intraprocedural) and **global** (interprocedural) data flow, plus **taint tracking** `[SOURCE: https://github.com/github/codeql/blob/main/docs/codeql/writing-codeql-queries/about-data-flow-analysis.rst]`:

> Local and global data flow differ in which edges they consider: local data flow only considers edges between data flow nodes belonging to the same function and ignores data flow between functions and through object properties. Global data flow, however, considers the latter as well. Taint tracking introduces additional edges into the data flow graph that do not precisely correspond to the flow of values, but model whether some value at runtime may be derived from another, for instance through a string manipulating operation.

CodeQL explicitly enumerates four fundamental dataflow limitations `[SOURCE: https://github.com/github/codeql/blob/main/docs/codeql/writing-codeql-queries/about-data-flow-analysis.rst]`:

> - It isn't possible to compute data flow through standard library functions, where the source code is unavailable.
> - Some behavior isn't determined until run time, which means that the data flow library must take extra steps to find potential call targets.
> - Aliasing between variables can result in a single write changing the value that multiple pointers point to.
> - The data flow graph can be very large and slow to compute.

`[ANALYSIS]` CodeQL excels at recursive relational/Datalog queries (call closures, taint paths, variant analysis) where Glean's non-recursive Angle stops short. Its architectural penalties for an interactive editor are severe:
1. Build-monitoring extraction couples analysis to full compiler runs (high latency, cannot index unbuildable/half-edited buffers).
2. One database per language prevents native cross-language or cross-domain (`code` + `sql` + `broker` + `runtime`) joins inside a single DB.
3. Static point-in-time DB snapshots have zero support for live editing forks or runtime observation.

### 2.3 GitHub Stack Graphs: File-Incremental Name Resolution Without Builds

Stack graphs extend TU Delft's *scope graphs* to power cross-repository navigation purely from syntax `[SOURCE: https://arxiv.org/abs/2211.01224]` (Douglas A. Creager & Hendrik van Antwerpen, `arXiv:2211.01224`):

> To support this scale, we ensure that the graph construction and path-finding judgments are file-incremental: for each source file, we create an isolated subgraph without any knowledge of, or visibility into, any other file in the program. This lets us eliminate the storage and compute costs of reanalyzing file versions that we have already seen.
> ...
> To handle type-directed name lookups (which require "pausing" the current lookup to resolve another name), our name resolution algorithm maintains a stack of the currently paused (but still pending) lookups. Stack graphs can be constructed via a purely syntactic analysis of the program's source code, using a new declarative graph construction language. This means that we can extract name binding information for every repository without any per-package configuration, and without having to invoke an arbitrary, untrusted, package-specific build process.

**Critical maintenance status:** The upstream repository is archived / unsupported `[SOURCE: https://github.com/github/stack-graphs/blob/main/README.md]`:

> **NOTE:** *This repository is no longer supported or updated by GitHub. If you wish to continue to develop this code yourself, we recommend you fork it.*

`[ANALYSIS]` Stack graphs prove the viability of **zero-trust, build-free, file-incremental name resolution** (directly matching Bloodmacs `CAP-01` + `CAP-02` untrusted static mode). However, purely syntactic graph construction cannot execute macros, resolve full type-driven overload resolution, evaluate dynamic dispatch, or capture runtime state—and relying on the upstream Rust crate directly carries maintenance risk given its end-of-life notice.

### 2.4 Sourcegraph SCIP: Transmission Format, Not a DBMS

SCIP is a Protobuf (`proto3`) wire schema designed specifically to replace LSIF `[SOURCE: https://github.com/scip-code/scip/blob/main/docs/DESIGN.md]`:

> SCIP is meant to be a *transmission* format for sending data from some producers to some consumers -- it is not meant as a *storage* format for querying.

> Sourcegraph historically supported LSIF uploads as well as maintained LSIF indexers, but ran into issues of development velocity, debugging, as well as indexer performance bottlenecks. LSIF support has since been fully deprecated and removed.

Its key design choices explicitly reject integer-ID graph encodings `[SOURCE: https://github.com/scip-code/scip/blob/main/docs/DESIGN.md]`:
- **Non-goals:** code modifications/refactoring, ease of writing consumers, uncompressed compactness, and standalone query efficiency.
- **Avoid direct graph encoding & integer IDs:** LSIF off-by-one integer ID bugs broke code navigation repo-wide; SCIP uses self-describing human-readable string symbol grammars (`<scheme> <package> (<descriptor>)+` or `local <local-id>`) and document-local arrays so indexers stream and merge by concatenation.
- **Range encoding lesson:** `[SOURCE: https://github.com/scip-code/scip/blob/main/scip.proto]` notes that replacing LSP's `{start, end}` `Range` message with `repeated int32` cut total index payload size by **50%**, though lack of type safety later prompted typed `SingleLineRange` / `MultiLineRange` (`single-digit percent` overhead).
- **Explicit `PositionEncoding`:** per-`Document` enum (`UTF8CodeUnitOffsetFromLineStart`, `UTF16CodeUnitOffsetFromLineStart`, `UTF32CodeUnitOffsetFromLineStart`), preventing multi-language offset mismatch bugs.
- **Virtual/in-memory documents:** `Document.text` is optional specifically for testing or virtual/in-memory documents `[SOURCE: https://github.com/scip-code/scip/blob/main/scip.proto]`.

`[ANALYSIS]` SCIP is valuable as an **interoperability import/export interchange format** (and its string-keyed canonical symbol convention + explicit `PositionEncoding` directly validate Bloodmacs's `*_key` DBMS rule), not as an internal query engine or refactoring IR.

---

## 3. Lossless Refactoring & Pattern/Taint Analysis Engines

### 3.1 OpenRewrite Lossless Semantic Trees (LSTs)

OpenRewrite combines full formatting preservation with compiler-grade type attribution `[SOURCE: https://github.com/openrewrite/rewrite-docs/blob/master/docs/concepts-and-explanations/lossless-semantic-trees.md]`:

> - **Type-attributed**. Each LST is imbued with type information. ... even if it isn't defined in the same source file or even the same project.
> - **Format-preserving**. Whitespace before and after LSTs are preserved in the tree so the tree can be printed out to reconstitute the original source code without clobbering formatting. Additionally, refactoring operations that insert code are sensitive to the local style of the code around them and match the local style.

Its local lifecycle is deliberately stateless and memory-bound `[SOURCE: https://github.com/openrewrite/rewrite-docs/blob/master/docs/concepts-and-explanations/lossless-semantic-trees.md]`:

> 4. After all of the files have been overwritten, the process ends. *Nothing is stored between recipe runs*.
> ...
> In order for OpenRewrite to work locally, the LST **must** fit into memory. This is in contrast with Moderne where the LST can be built and used in pieces.

Type attribution requires running the language's real compiler (`javac`, Kotlin compiler, `tsc`, etc.) and full dependency classpath `[SOURCE: https://github.com/openrewrite/rewrite-docs/blob/master/docs/concepts-and-explanations/type-attribution.md]`:

> 1. It invokes your language's compiler (JavaC for Java, TypeScript Compiler for TypeScript, etc.)
> 2. It captures both the structure of your code AND all the type information the compiler computed
> 3. It combines these into an enriched tree structure (the LST)

For AI coding agents, the commercial layer **Moderne** batch-builds and serializes LSTs once for reuse across repos and exposes them via Prethink, Trigrep, and MCP tools `[SOURCE: https://github.com/openrewrite/rewrite/blob/main/README.md]`:

> Moderne batch-builds LSTs once and serializes them, so they can be reused across repos and across teams without rebuilding. That same LST gives coding agents pre-computed context, type-aware search, and direct access to OpenRewrite recipes as deterministic tool calls...

`[ANALYSIS]` OpenRewrite validates the critical design rule that **safe automated refactoring requires both formatting fidelity AND semantic resolution**, and demonstrates why agent tool-calling should invoke deterministic recipes instead of raw regex edits. Its structural flaws for an interactive editor are: (a) local runs rebuild from scratch and hold the entire repo LST in RAM; (b) compiler invocation requires full classpath/build trust; (c) persistence and multi-repo reuse live behind a commercial/source-available licensing boundary (`Moderne`). Notice also the direct architectural contrast with `rust-analyzer`: `rust-analyzer` deliberately forbids storing semantic info on syntax trees (so edits don't invalidate semantic caches), whereas OpenRewrite embeds type attribution directly inside mutable-via-copy LST nodes because it operates as a batch rewrite pass.

### 3.2 Semgrep: Ergonomic Pattern Matching, Taint Mode, and Scaling Costs

Semgrep prioritizes rule ergonomics ("patterns look like code") over full semantic compilation `[SOURCE: https://github.com/semgrep/semgrep/blob/develop/README.md]`:

> Semgrep rules look like the code you already write; no abstract syntax trees, regex wrestling, or painful DSLs.

> Note that in security contexts, Semgrep Community Edition will miss many true positives as it can only analyze code within the boundaries of a single function or file.

Semgrep's taint analysis (`mode: taint`) supports `pattern-sources`, `pattern-sinks`, `pattern-sanitizers`, and `pattern-propagators`, with sharp scope and resource boundaries `[SOURCE: https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/overview/]`:

> Taint propagators only work intraprocedurally, that is, within a function or method. You cannot use taint propagators to propagate taint across different functions/methods. For that, use interprocedural analysis.

> Using the CLI option `--pro-intrafile` when invoking Semgrep, Semgrep performs interprocedural (across functions), *intra*-file (within one file) analysis. ... Using the CLI option `--pro`, Semgrep will perform interprocedural (across functions) as well as *inter*-file (across files) analysis.

> While interfile analysis is more powerful, it also demands more memory resources. The Semgrep team advises a minimum of 4 GB of memory per core, but **recommends 8 GB per core or more**.

Notice also that Semgrep's generic mode (`languages: [generic]`) parses documents without a language grammar `[SOURCE: https://semgrep.dev/docs/writing-rules/generic-pattern-matching/]`:
- Metavariables match single ASCII words `[A-Za-z0-9_]+`.
- Ellipses (`...` and `$...X`) span at most **10 lines** by default (configurable via `generic_ellipsis_max_span`).
- Braces `()`, `[]`, `{}` nest only **within single lines**; primary nesting is indentation-driven.
- Inline string regexes (`"=~/word.*/"`) are not supported; encodings like XML entities (`&#x48;`) bypass matching.

`[ANALYSIS]` Note that the vendor-claimed Pro Engine metrics in Semgrep's README ("reduce false positives by 25% and increase detected true positives by 250%") are self-reported marketing figures without a published reproducible benchmark suite in the README; they should be treated as vendor claims, not verified baselines. What *is* engineering gold is the **official operational trade-off**: ergonomic AST-template rules work well intraprocedurally, while cross-file dataflow balloons memory to **4–8+ GB/core** (incompatible with lightweight local IDE background indexing) and remains proprietary (`--pro`).

---

## 4. Effect Systems & Static Purity / Local Mutation Analysis

A naive static purity checker flags almost every real-world function as impure whenever code allocates a temporary buffer, mutates a local iterator/accumulator, or temporarily shifts editor state (e.g., Emacs Lisp `let`-bound locals, `with-temp-buffer`, or `save-excursion`). Below is how five production/research systems distinguish **observable side effects** from **encapsulated local mutation**.

### 4.1 Koka: Row-Polymorphic Heap Effect (`st<h>`) & Automatic `run`

In Koka (Daan Leijen, MSFP 2014 / EPTCS 153, `arXiv:1406.2061`), effects are inferred automatically via Hindley-Milner style row polymorphism with duplicate labels `[SOURCE: https://arxiv.org/abs/1406.2061]`:

> Similar to Haskell's `runST` we show how we can safely encapsulate stateful operations. Through the state effect, we can also safely combine state with let-polymorphism without needing either imperative type variables or a syntactic value restriction.

The state effect decomposes into `heap<h>`, `read<h>`, and `write<h>` (aliased as `st<h>`), and the compiler discharges `st<h>` automatically when the heap label `h` cannot escape `[SOURCE: https://github.com/koka-lang/koka/blob/master/doc/spec/tour.kk.md]`:

> Clearly, the effect of the body of `fib3` is `:st<h>`; but when we hover over `fib3`, we see the type inferred is actually the `:total` effect: `:(n:int) -> int`. Indeed, even though `fib3` is stateful inside, its side-effects can never be observed. It turns out that we can safely discard the `:st<h>` effect whenever the heap type `:h` cannot be referenced outside this function, i.e. it is not part of an argument or return type. More formally, the Koka compiler proves this by showing that a function is fully polymorphic in the heap type `:h` and applies the `run` function (corresponding to `runST` in Haskell) to discard the `:st<h>` effect.

### 4.2 Flix: Region-Based Scoped Mutation & Boolean Unification

Flix (Madsen & van de Pol, OOPSLA 2020, DOI `10.1145/3428222`) extends Hindley-Milner with Boolean unification over effect sets and provides lexical **regions** (`region rc { ... }`) for observationally pure imperative code `[SOURCE: https://github.com/flix/book/blob/master/src/regions.md]`:

> In Flix, all mutable memory belongs to a *region* that is tied to its lexical scope. When execution leaves the lexical scope of a region, all memory in that region becomes unreachable.
> Regions are useful because they enable us to implement *pure functions* that internally use *mutation*.

> Reading from a region `r` has the effect `Read[r]`, and writing to it, or allocating in it, has the effect `Write[r]`. ... When the scope of a region ends, its `Read` and `Write` effects are gone, which is why `sort` and `toString` above are pure.

Attempts to return region-allocated references fail unification (`Unable to unify the types: 'r' and 'rc'`) `[SOURCE: https://github.com/flix/book/blob/master/src/regions.md]`.

### 4.3 Scala 3 Capture Checking: Object Capabilities & Escape Prevention

Scala 3's experimental capture checking (formalized as $\text{CC}_{<:}^{\square}$ in Boruch-Gruszecki, Odersky, Lee, Lhoták, and Brachthäuser, *ACM TOPLAS* 45(4), 2023, DOI `10.1145/3618003`) tracks captured capabilities in types of the form `T^{c1, ..., ci}` `[SOURCE: https://github.com/scala/scala3/blob/main/docs/_docs/reference/experimental/capture-checking/basics.md]`:

> A value of a capturing type `T^{c₁, ..., cᵢ}` is permitted to capture or reference capabilities `c₁, ..., cᵢ`.

> It turns out that capture checking has very broad applications. ...
> - How to have a simple and flexible system for checked exceptions.
> - How to address the problem of effect polymorphism in general.
> - How to solve the "what color is your function?" problem of mixing synchronous and asynchronous computations.
> - How to do region-based allocation, safely.
> - How to reason about capabilities associated with memory locations.

For example, `usingLogFile { f => List(1, 2, 3).map { x => f.write(x); x * x } }` typechecks (eager consumption inside scope), while returning a closure or lazy `LzyList` capturing `f` is statically rejected (`capability f cannot be included in outer capture set`) `[SOURCE: https://github.com/scala/scala3/blob/main/docs/_docs/reference/experimental/capture-checking/basics.md]`.

### 4.4 Meta Infer (`--purity` vs `--impurity` on Pulse): Empirical Failure of Naive Purity

Meta Infer provides the clearest empirical post-mortem of why naive static purity analysis fails on real imperative codebases `[SOURCE: https://github.com/facebook/infer/blob/main/website/docs/checker-purity.md]`:

> There are two issues with the existing purity analysis:
> - In order to detect which parameters are modified, we need an alias analysis which is difficult to get right.
> - Just keeping track of modified arguments doesn't suffice.

Infer documents an exact false-impure counterexample (mutating a freshly allocated local `Iterator` inside `contains`):

```java
boolean contains(Integer i, ArrayList<Integer> list){
  Iterator<Integer> listIterator = list.iterator();
  while(listIterator.hasNext()) {
    Integer el = listIterator.next();
    if (i.equals(el)){
      return true;
    }
  }
  return false;
}
```

> The existing purity analysis concludes that the above function `contains` is impure because it calls an impure function `next()` which modifies the iterator (hence it thinks it also modifies the `list`). However, notice that `contains` doesn't have an observable side-effect: `list.iterator()` returns a new object, `hasNext()` and `equals()` are pure, and `next()` only modifies the fields of the fresh object `listIterator`. Therefore, `contains` should be considered as pure.

Both `--purity` and its Pulse-backed replacement `--impurity` are now marked **DEPRECATED** in Meta Infer `[SOURCE: https://github.com/facebook/infer/blob/main/website/docs/checker-purity.md]` `[SOURCE: https://github.com/facebook/infer/blob/main/website/docs/checker-impurity.md]`, with unknown/unmodeled functions conservatively treated as mutating global state.

### 4.5 Erlang/OTP Dialyzer: Success Typings & Zero Purity Tracking

Dialyzer caches cross-module analysis summaries in a Persistent Lookup Table (PLT) and reanalyzes changed modules plus dependents via `dialyzer --check_plt` `[SOURCE: https://github.com/erlang/otp/blob/master/lib/dialyzer/doc/guides/dialyzer_chapter.md]`:

> Dialyzer operates somewhere between a classical type checker and a more general static-analysis tool: It checks and consumes function specs, yet does not require them, and it can find bugs across modules which consider the dataflow of the programs under analysis. ... only reporting issues which it can prove have the potential to cause a genuine issue at runtime. This means Dialyzer will sometimes not report every bug, since it cannot always find this proof.

`[ANALYSIS]` Dialyzer illustrates the opposite pole from effect systems: sound-for-discrepancies (no false positives) over dynamic/unannotated code, zero mandatory type annotations, incremental PLT summaries—but **zero effect or purity tracking** (it cannot prove a function avoids I/O, process dictionary mutation, or message sends).

### 4.6 Engineering Lesson for Dynamic Languages & Emacs Lisp `[ANALYSIS]`

For Bloodmacs `fLP` analyzing dynamic languages like Elisp, Clojure, Python, or JS (where programmers will not annotate `st<h>` or `Region[r]`), the synthesis across these five systems is direct:
1. **Track allocation provenance / escape (Pulse-style) + scope restoration (`save-excursion`, `with-temp-buffer`, `unwind-protect`, `let`-bound locals):** A mutation to a fresh locally allocated cons/vector/hash-table/temp-buffer that does not escape, or a temporary mutation of point/mark/current-buffer guarded by `save-excursion` (absent buffer-text mutation or escaping hooks/globals), MUST be classified as **locally scoped**, not globally impure—otherwise nearly all idiomatic Elisp triggers false impurity warnings.
2. **Separate observable effect lattice instead of binary `Pure`/`Impure`:** distinguish at minimum `pure`, `local_state` (fresh/restored), `buffer_read`, `buffer_write`, `dynamic_env_read/write`, `io_fs_proc`, and `unknown_dynamic` (never silent-pure on unmodeled calls or `funcall`/`eval`, matching Infer's conservative rule and Bloodmacs's explicit `confidence` contract).
3. **Adopt Dialyzer-style honesty for unannotated code:** report only provable violations or explicit `unresolved_dynamic` uncertainty rather than drowning users/AI in false positives.

---

## 5. Exact Architectural Gaps None of These Systems Solve Together `[ANALYSIS]`

Each surveyed system solves **one or two** quadrants cleanly and explicitly declares the rest out of scope:

| Required `fLP` / Bloodmacs Capability | Closest Existing Precedent | Exact Verified Gap |
|---|---|---|
| **1. Unified `L1 + L2 + L3` Snapshots** (disk + deps `L1`, unsaved RAM `Lens` forks `L2`, live executing runtime/process state `L3`) | Glean (multi-version `L1` commit DBs), `rust-analyzer` (`L1 + L2` in memory), SCIP (`Document.text` for virtual docs) | Zero surveyed systems unify all three layers inside one queryable snapshot with **Disk-vs-Live-Runtime drift detection**. CodeQL, Glean, and OpenRewrite stop at `L1` (disk/commit); `rust-analyzer` and `tree-sitter` handle `L1 + L2` without `L3` (runtime); Dialyzer/Infer summarize bytecode/source without live process state. |
| **2. Forkable, Side-Effect-Contained Runtime** (speculative macro expansion, ephemeral playgrounds, A/B variants without disk or host pollution) | `rust-analyzer` `proc-macro-srv` (out-of-process IPC), Koka/Flix/Scala 3 (compile-time escape/region proofs) | `proc-macro-srv` explicitly assumes trusted code with no OS sandbox, no state rollback/fork, and a single mutex-locked IPC stream. Static effect languages require rewriting the target language into a typed effect calculus. No surveyed engine offers **forkable RAM-isolated runtime execution** for arbitrary macros, REPL evals, and speculative A/B tests with automatic rollback and explicit capability gates. |
| **3. Unified SQL + Procedure Routing** (declarative recursive joins over facts + typed formatting-preserving mutation procedures + live runtime queries) | Glean (Angle — non-recursive, RO), CodeQL (QL — recursive, RO, batch), OpenRewrite (LST — RW, no DBMS query language), `rust-analyzer` (hardcoded Rust queries + assists) | Read engines (Glean, CodeQL, Stack Graphs, SCIP) reject mutations; mutation engines (OpenRewrite) discard state between runs and lack a relational/Datalog query engine. None route a single typed catalog through **both** declarative SQL/Datalog `SELECT`/`JOIN` (for AI agents and Lenses) **and** transactional, dry-run, formatting-preserving `Mutator` procedures (preserving `rowan`-style lossless trivia + optimistic hashes). |
| **4. Pareto Decomposition & Explicit Confidence** (instant cheap structural layer, lazy semantic refinement, optional heavy interfile/runtime observation) | `rust-analyzer` durability tiers + `ItemTree`, Stack Graphs (build-free per file), SCIP (optional heuristic-to-compiler spectrum) | Existing tools force false binaries: either **fast/syntactic but blind** (Tree-sitter, Stack Graphs, Semgrep CE/generic) or **semantic but heavy/all-or-nothing** (CodeQL build capture, OpenRewrite full classpath in RAM, Semgrep `--pro` at **4–8+ GB/core**). None expose a single multi-tier index where every fact carries explicit **provenance & confidence** (`exact`, `structural`, `runtime_observed`, `unresolved_dynamic`) plus **downstream impact of missing facts**, incrementally refined without blocking navigation or invalidating high-durability layers. |

### Concrete Architectural Takeaways for Bloodmacs `fLP`

1. **Syntax & Incremental Substrate:** Adopt `rowan`-style immutable lossless green-red trees (or Tree-sitter-backed CSTs with `ts_tree_edit`) strictly separated from semantic facts, paired with Salsa-style **4-tier durability** (`LOW` unsaved `Lens` forks, `MEDIUM` workspace manifests/config, `HIGH` stdlib/deps, `NEVER_CHANGE` interned symbols) and `ItemTree`-style summary backdating so function-body edits never invalidate workspace-wide graphs.
2. **Storage, Ownership & Transmission:** Adopt Glean's **ownership-set slicing (`UsetId`)** for fast unit-level invalidation on `L1 + L2`, plus SCIP's **canonical string `*_key` symbols** and explicit `PositionEncoding` for interchange—while explicitly solving Glean's unimplemented stacked-derived-fact ownership gap inside Bloodmacs's in-memory DBMS.
3. **Query Engine:** Combine Glean's indexed prefix-key layout and `codemarkup`-style language-neutral derived views with CodeQL's **recursive** reachability/dataflow support (avoiding Angle's non-recursive limit), while keeping cross-file dataflow demand-driven and summary-based rather than Semgrep Pro's 4–8+ GB/core whole-repo resident model.
4. **Refactoring Layer:** Pair OpenRewrite's **format-preserving semantic mutation contract** (dry-run hunks, style matching, deterministic callable recipes for AI agents) with `rust-analyzer`'s architectural rule of **not embedding semantic metadata inside immutable CST nodes**.
5. **Macro & Purity Handling:** Never treat out-of-process IPC alone as a security boundary (`proc-macro-srv` lesson). Gate arbitrary code/macro expansion behind Workspace Trust plus forkable/sandboxed workers, and classify dynamic-language effects using **Infer Pulse-style local-allocation escape + scope-restoration (`save-excursion`/`let`) recognition** over an explicit effect lattice—never a naive binary `Pure`/`Impure` flag.

---

## Verified Primary Sources

| # | System | Primary URL | Type |
|---|---|---|---|
| 1 | `rust-analyzer` | `https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/architecture.md` | Official Architecture Docs |
| 2 | `rust-analyzer` | `https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/contributing/syntax.md` | Official Syntax Docs |
| 3 | `rust-analyzer` | `https://github.com/rust-lang/rust-analyzer/blob/master/docs/book/src/security.md` | Official Security Docs |
| 4 | `rust-analyzer` | `https://github.com/rust-lang/rust-analyzer/blob/master/crates/proc-macro-api/src/lib.rs` | Source Code |
| 5 | `rust-analyzer` | `https://github.com/rust-lang/rust-analyzer/blob/master/crates/proc-macro-api/src/process.rs` | Source Code |
| 6 | `rust-analyzer` | `https://github.com/rust-lang/rust-analyzer/blob/master/crates/proc-macro-srv/src/lib.rs` | Source Code |
| 7 | `rowan` | `https://github.com/rust-analyzer/rowan/blob/master/README.md` | Official Repo README |
| 8 | Salsa | `https://github.com/salsa-rs/salsa/blob/master/book/src/overview.md` | Official Book |
| 9 | Salsa | `https://github.com/salsa-rs/salsa/blob/master/book/src/reference/algorithm.md` | Official Reference |
| 10 | Salsa | `https://github.com/salsa-rs/salsa/blob/master/src/durability.rs` | Source Code |
| 11 | Salsa | `https://github.com/salsa-rs/salsa/blob/master/book/src/reference/durability.md` | Official Reference |
| 12 | `tree-sitter` | `https://github.com/tree-sitter/tree-sitter/blob/master/docs/src/index.md` | Official Docs |
| 13 | `tree-sitter` | `https://github.com/tree-sitter/tree-sitter/blob/master/docs/src/5-implementation.md` | Official Docs |
| 14 | `tree-sitter` | `https://github.com/tree-sitter/tree-sitter/blob/master/lib/include/tree_sitter/api.h` | Source Code (C API) |
| 15 | `tree-sitter` | `https://github.com/tree-sitter/tree-sitter/blob/master/lib/src/parser.c` | Source Code (GLR Runtime) |
| 16 | Meta Glean | `https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/introduction.md` | Official Docs |
| 17 | Meta Glean | `https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/databases.md` | Official Docs |
| 18 | Meta Glean | `https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/derived.md` | Official Docs |
| 19 | Meta Glean | `https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/angle/efficiency.md` | Official Docs |
| 20 | Meta Glean | `https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/implementation/db.md` | Official Impl Docs |
| 21 | Meta Glean | `https://github.com/facebookincubator/Glean/blob/main/glean/website/docs/implementation/incrementality.md` | Official Impl Docs |
| 22 | GitHub CodeQL | `https://github.com/github/codeql/blob/main/docs/codeql/codeql-overview/about-codeql.rst` | Official Docs |
| 23 | GitHub CodeQL | `https://github.com/github/codeql/blob/main/docs/codeql/writing-codeql-queries/about-data-flow-analysis.rst` | Official Docs |
| 24 | GitHub Stack Graphs | `https://github.com/github/stack-graphs/blob/main/README.md` | Official Repo README |
| 25 | GitHub Stack Graphs | `https://arxiv.org/abs/2211.01224` | Academic Paper (Creager & van Antwerpen) |
| 26 | Sourcegraph SCIP | `https://github.com/scip-code/scip/blob/main/README.md` | Official Repo README |
| 27 | Sourcegraph SCIP | `https://github.com/scip-code/scip/blob/main/docs/DESIGN.md` | Official Design Rationale |
| 28 | Sourcegraph SCIP | `https://github.com/scip-code/scip/blob/main/scip.proto` | Protobuf Schema |
| 29 | OpenRewrite | `https://github.com/openrewrite/rewrite/blob/main/README.md` | Official Repo README |
| 30 | OpenRewrite | `https://github.com/openrewrite/rewrite-docs/blob/master/docs/concepts-and-explanations/lossless-semantic-trees.md` | Official Docs |
| 31 | OpenRewrite | `https://github.com/openrewrite/rewrite-docs/blob/master/docs/concepts-and-explanations/type-attribution.md` | Official Docs |
| 32 | Semgrep | `https://github.com/semgrep/semgrep/blob/develop/README.md` | Official Repo README |
| 33 | Semgrep | `https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/overview/` | Official Docs |
| 34 | Semgrep | `https://semgrep.dev/docs/writing-rules/generic-pattern-matching/` | Official Docs |
| 35 | Koka | `https://arxiv.org/abs/1406.2061` | Academic Paper (Leijen, EPTCS 153, 2014) |
| 36 | Koka | `https://github.com/koka-lang/koka/blob/master/doc/spec/tour.kk.md` | Official Language Tour |
| 37 | Flix | `https://github.com/flix/book/blob/master/src/regions.md` | Official Book |
| 38 | Flix | `https://doi.org/10.1145/3428222` | Academic Paper (Madsen & van de Pol, OOPSLA 2020) |
| 39 | Scala 3 | `https://github.com/scala/scala3/blob/main/docs/_docs/reference/experimental/capture-checking/basics.md` | Official Experimental Docs |
| 40 | Scala 3 | `https://doi.org/10.1145/3618003` | Academic Paper (Boruch-Gruszecki et al., ACM TOPLAS 2023) |
| 41 | Meta Infer | `https://github.com/facebook/infer/blob/main/website/docs/checker-purity.md` | Official Checker Docs |
| 42 | Meta Infer | `https://github.com/facebook/infer/blob/main/website/docs/checker-impurity.md` | Official Checker Docs |
| 43 | Erlang/OTP Dialyzer | `https://github.com/erlang/otp/blob/master/lib/dialyzer/doc/guides/dialyzer_chapter.md` | Official User's Guide |
