# JetBrains IntelliJ IDEA & WebStorm — Static Analysis, Indexing & IDE Architecture Research for Bloodmacs `fLP`

- **Scope:** Primary-source architectural audit of JetBrains IntelliJ IDEA (IntelliJ Platform) and WebStorm for the Bloodmacs `fLP` (Future Language Pack) vision.
- **Verification Basis:** `35` HTTP-200 primary sources verified directly (`plugins.jetbrains.com/docs/intellij/*`, `www.jetbrains.com/help/*`, `JetBrains/intellij-community`, and `JetBrains/java-annotations`).
- **Source Discipline:** Verified primary facts are marked inline with `[SOURCE: URL]` and short verbatim blockquotes. Derived architectural implications are explicitly separated under **Engineering Analysis**.
- **Explicit Retrieval Gap:** `blog.jetbrains.com` returned HTTP `202` with an empty body during automated retrieval (challenge/gate); in accordance with Zero-Trust rules, no blog URL or unverified blog benchmark figure (e.g., third-party search-snippet indexing percentages) is cited as a primary fact in this report.

---

## Executive Summary

JetBrains IntelliJ IDEA and WebStorm represent the commercial state of the art in static code intelligence across JVM and web ecosystems. Their advantage rests on four pillars:

1. **Two-tier lazy syntax & index storage (`VFS` -> `File-Based Index` / `Stub Index` / `Gist` -> `PSI`):** avoids parsing full ASTs for closed files while serving cross-project symbol lookups from compact binary stubs.
2. **Pragmatic Dataflow Analysis (`DFA`) paired with `@Contract`, `MutationSignature`, and curated external annotations:** avoids collapsing real-world code into "unknown/impure" by combining a 4-kind mutation lattice, `54` bundled JDK external annotation XML files, and `LighterAST`-based lazy inference bounded by hard complexity caps (`300` states/branch, `50,000` total instruction states/method).
3. **Host-agnostic cross-file primitives:** Language Injections (including concatenated multi-host fragments), Structural Search & Replace (SSR) reusable as inspections, and `Find Usages`-backed refactoring pipelines (`Rename`, `Safe Delete`, `Change Signature`).
4. **Recent structural modernization (`Workspace Model` & WebStorm's service-powered TypeScript engine):** replacing legacy lock-coupled mutable singletons with immutable persistent entity snapshots, and delegating TS type evaluation to `tsserver` to eliminate dual-engine divergence bugs.

At the same time, primary documentation and source code expose **structural architectural ceilings** that Bloodmacs `fLP` must beat rather than copy:

- A **global single Read-Write-Intent-Write lock** covering PSI, VFS, and the legacy Project Model (with Write Lock restricted to the EDT).
- **Binary "Dumb Mode vs. Smart Mode"** UX pauses where index-dependent features fail with `IndexNotReadyException` during project opens, branch switches, or dependency refreshes.
- **Unbounded, append-only VFS and cross-project cache growth** with no built-in snapshot eviction (users rely on `File | Invalidate Caches...` and IDE restart).
- **JVM-only `UAST`** that is explicitly non-zero-cost and does not preserve original language AST structure.
- **Paywalled framework intelligence** (Spring, JPA/Persistence, and enterprise cross-links gated behind IntelliJ Ultimate).
- **Static-only horizon** with no unified in-memory DBMS across code + live databases/brokers/containers, no causal broken-stack runtime tracing, no architectural Pareto solver, and no persistent zero-disk-write `Lens` fork model.

---

## 1. Core Static Architecture

### 1.1 Virtual File System (`VFS`)

- **Role:** Abstracts disk files, archives, and remote sources behind `VirtualFile`, tracks changes with old/new content diffs, and associates persistent metadata with files `[SOURCE: https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html]`.
- **Snapshot Model:** Maintains an application-level (shared across projects) persistent snapshot of files requested at least once through the VFS API `[SOURCE: https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html]`.

> "All VFS access operations go through the snapshot. ... This means that the state of the file system and the file contents displayed in the IntelliJ Platform UI come from the snapshot, which may not always match the disk's actual contents."
> — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html]`

- **Documented Constraints (Verbatim):**
  - Timestamp-based invalidation:
    > "Refresh operations are based on file timestamps. If a file's contents were changed, but its timestamp remained the same, the IntelliJ Platform will not pick up the updated contents."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html]`
  - Zero snapshot eviction:
    > "There is currently no facility for removing files from the snapshot. If a file was loaded there once, it remains there forever unless it was deleted from the disk, and a refresh operation was called on one of its parent directories."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html]`
  - Does not honor ignore/exclude filters at the VFS layer:
    > "The VFS itself does not honor ignored files listed in Settings | Editor | File Types and folders to ignore and excluded folders listed in Project Structure | Modules | Sources | Excluded."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html]`

### 1.2 Program Structure Interface (`PSI`)

- **Role:** Layer responsible for parsing files and creating the syntactic and semantic code model powering editor features `[SOURCE: https://plugins.jetbrains.com/docs/intellij/psi.html]`.

> "The Program Structure Interface, commonly referred to as PSI, is the layer in the IntelliJ Platform responsible for parsing files and creating the syntactic and semantic code model that powers so many of the platform's features."
> — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/psi.html]`

- **Time-Space Tradeoff:** To keep millions of PSI elements compact in RAM, PSI stores minimal cached fields and recomputes child queries via linked-list traversal on every getter call `[SOURCE: https://plugins.jetbrains.com/docs/intellij/psi-performance.html]`.

> "PSI has a lot of time-space compromises. There are tons of PSI elements in IDE memory, so the IntelliJ Platform and language plugins strive to keep them as compact as possible, storing very little data inside. As a result, many things are recomputed on every call of getter methods on PsiElement"
> — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/psi-performance.html]`

- For example, `methodCall.getArgumentList().getExpressions()` traverses the child linked list to locate `PsiExpressionList`, traverses children again to count expressions, allocates a target array, and traverses a third time to populate it `[SOURCE: https://plugins.jetbrains.com/docs/intellij/psi-performance.html]`.

### 1.3 File-Based Indexes, Stub Indexes, `LighterAST`, and Gists

| Storage Layer | Input Source | Query Return Type | Eagerness / Caching | Strict Purity Rule |
|---|---|---|---|---|
| **File-Based Index** (`FileBasedIndexExtension`) | Raw `VirtualFile` contents | `VirtualFile` set + optional externalized value | Eager project-wide Map/Reduce during indexing | `DataIndexer.map()` must depend only on input file |
| **Stub Index** (`AbstractStubIndex`) | Serialized binary **stub tree** (subset of PSI: externally visible declarations) | `PsiElement` collection (no custom value payloads) | Eager during indexing; transparent switch between stub-backed and AST-backed PSI | Stub tree must depend only on the single file's contents |
| **File Gist** (`VirtualFileGist` / `PsiFileGist`) | Single file content or `LighterAST` | Arbitrary per-file cached value (no cross-file aggregation) | **Lazy on-demand**, cached on disk | Versioned; invalidates on version bump |

- Verified quotes:
  - Stub vs. File-Based Indexes:
    > "File-based indexes are built directly over the content of files. Stub indexes are built over serialized stub trees. A stub tree for a source file is a subset of its PSI tree, which contains only externally visible declarations and is serialized in a compact binary format. Querying a file-based index returns the set of files matching a specific condition. Querying a stub index returns the set of matching PSI elements."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html]`
  - Transparent AST/Stub switching & stub constraints:
    > "The PSI tree for a file can be backed either by the AST (built by parsing the file) or by the stub tree deserialized from disk. Switching between the two is transparent."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/stub-indexes.html]`
    > "Unlike file-based indexes, stub indexes do not support storing custom data as values"
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/stub-indexes.html]`
  - Avoiding full AST allocation during indexing via `LighterAST`:
    > "Use lexer information instead of parsed trees if possible. If impossible, use light AST which doesn't create memory-hungry AST nodes inside, so traversing it might be faster."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html]`
  - File-Based Index single-file purity invariant:
    > "The data returned by DataIndexer.map() must depend only on input data passed to the method, and must not depend on any external files. Otherwise, the index will not be correctly updated when the external data changes, and it will contain stale data."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/file-based-indexes.html]`
  - Lazy Gists (`VirtualFileGist` / `PsiFileGist`):
    > "Eagerly calculating the data for the entire project during indexing isn't needed (e.g., it slows down the indexing, and/or this data probably will ever be required for a minor subset of all project files)."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html]`

### 1.4 Dumb Mode vs. Smart Mode & `DumbAware`

- **Mechanism:** Background indexing places the IDE into **Dumb Mode**, managed by `DumbService`. Index access throws `IndexNotReadyException` until indexing completes and transitions to **Smart Mode** `[SOURCE: https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html]`.

> "Indexing is a potentially lengthy process. It's performed in the background, and during this time, all IDE features are restricted to the ones that don't require indexes: basic text editing, version control, etc. This restriction is managed by DumbService. Violations are reported via IndexNotReadyException"
> — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html]`

- Extension points (`CompletionContributor`, `(External)Annotator`, run configs, and since 2024.2 intentions/quick-fixes) must explicitly opt in via `DumbAware` / `DumbAwareAction` / `PossiblyDumbAware` to function during indexing `[SOURCE: https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html]`.

### 1.5 Threading Model & Legacy Global Lock vs. Workspace Model

- **Global Read-Write Lock:** Core IDE data models are **not** thread-safe; concurrent access uses a single global Read / Write-Intent / Write lock `[SOURCE: https://plugins.jetbrains.com/docs/intellij/threading-model.html]`.

> "The IntelliJ Platform data structures (such as Program Structure Interface, Virtual File System, or Project root model) aren't thread-safe. Accessing them requires a synchronization mechanism ensuring that all threads see the data in a consistent and up-to-date state."
> — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/threading-model.html]`

- Write Lock can only be acquired on the **Event Dispatch Thread (EDT)** alongside a Write-Intent Lock `[SOURCE: https://plugins.jetbrains.com/docs/intellij/threading-model.html]`.
- **Workspace Model (2024.2+ for third-party plugins):** Replaces the 15-year-old fragmented Project Model (`ModuleManager`, `ModuleRootManager`, `LibraryTable`) which lacked a single entry point, binary serialization, and cross-process reuse (forcing duplicate `JpsProject` and `ProjectData` representations) `[SOURCE: https://plugins.jetbrains.com/docs/intellij/workspace-model.html]`.

> "The implementation heavily relies on Persistent Data Structure that allows using a model snapshot without fear that it will be modified during an interaction."
> — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/workspace-model.html]`

- Uses `VersionedEntityStorage`, immutable `ImmutableEntityStorage` snapshots for lock-free reads, and `MutableEntityStorage` copy-on-write edits with parent-child DAG consistency `[SOURCE: https://plugins.jetbrains.com/docs/intellij/workspace-model.html]`.

### 1.6 Unified AST (`UAST`)

- **Role:** Abstraction over PSI for JVM languages (Java, Kotlin, Scala, Groovy) enabling cross-language inspections and injections `[SOURCE: https://plugins.jetbrains.com/docs/intellij/uast.html]`.
- **Documented Performance & Structural Caveats (Verbatim):**
  - Not zero-cost; may trigger expensive name resolution:
    > "UAST is not a zero-cost abstraction: some methods could be unexpectedly expensive for some languages, so be careful with optimizations because it could yield the opposite effect. Converting to UElement also could require resolve for some languages in some cases, again, possibly unexpectedly expensive."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/uast.html]`
  - Divergent tree structure:
    > "UAST is an abstraction level on top of PSI of different languages and tries to build a unified tree... It leads to the fact that the tree structure could seriously diverge between UAST and original language, so no ancestor-descendant relation preserving is guaranteed."
    > — `[SOURCE: https://plugins.jetbrains.com/docs/intellij/uast.html]`
  - Dual PSI escape hatches (`sourcePsi` vs. non-physical/non-modifiable `javaPsi`) and string interpolation caveat (`ULiteralExpression` fails on Kotlin string templates; plugins must use `UInjectionHost`) `[SOURCE: https://plugins.jetbrains.com/docs/intellij/uast.html]`.

---

## 2. Static Dataflow Analysis (`DFA`), Value Ranges & Purity

### 2.1 `@Contract` Annotation & Mutation Specification

Defined in `org.jetbrains.annotations.Contract` with `CLASS` retention (zero runtime overhead, consumed by static analyzers) `[SOURCE: https://raw.githubusercontent.com/JetBrains/java-annotations/master/src/jvmMain/java/org/jetbrains/annotations/Contract.java]`:

- **Clause syntax:** `contract ::= (clause ';')* clause`, `clause ::= args '->' effect` where `arg` is `_ | null | !null | false | true` and `effect` adds `fail`, `new` (fresh heap-distinct object), `this` (qualifier), and `param<N>` (returns N-th argument) `[SOURCE: https://raw.githubusercontent.com/JetBrains/java-annotations/master/src/jvmMain/java/org/jetbrains/annotations/Contract.java]`.
- **Purity semantics (`pure = true`):**
  > "Specifies that the annotated method has no visible side effects. If its return value is not used, removing its invocation won't affect program state and change the semantics, unless method call throws an exception. ... 'Invisible' side effects (such as logging) that don't affect the 'important' program semantics are allowed."
  > — `[SOURCE: https://raw.githubusercontent.com/JetBrains/java-annotations/master/src/jvmMain/java/org/jetbrains/annotations/Contract.java]`
  - Explicitly forbids marking concurrency happens-before methods (`Object.wait()`, `Thread.join()`, `AtomicBoolean.get()`) as pure, while allowing internally synchronized accessors like `Vector.get(int)` `[SOURCE: https://raw.githubusercontent.com/JetBrains/java-annotations/master/src/jvmMain/java/org/jetbrains/annotations/Contract.java]`.
- **Mutation specifier (`mutates`):** Fine-grained effect syntax supporting `"this"`, `"param"`, `"param1"`, `"param2"`, `"io"`, and comma combinations such as `"this,param1"` and `"io,this"` `[SOURCE: https://raw.githubusercontent.com/JetBrains/java-annotations/master/src/jvmMain/java/org/jetbrains/annotations/Contract.java]`.
  - Validated statically by `MutationSignature.checkSignature()`: rejects `this` on static methods, out-of-range parameter indices, and mutating parameters whose types pass `ClassUtils.isImmutable(type)` `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/MutationSignature.java]`.

### 2.2 The 4-Kind `MutationSignature` Lattice

From `MutationSignature.java` `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/MutationSignature.java]`:

| Kind | Verbatim Semantics |
|---|---|
| `TRANSPARENT` | `"Does not mutate anything, including private fields"` |
| `PURE` | `"Does not mutate publicly visible state, may mutate private fields (e.g., to cache something)"` |
| `OTHER` | `"Any other specific case described by other fields (mutates either 'this', or parameters, or io)"` |
| `MUTATES_ANYTHING` (`UNKNOWN`) | `"Mutation signature is unknown: anything can be mutated"` |

- Notice the key design distinction: `isPure()` returns `true` for both `PURE` and `TRANSPARENT`; `preservesArg(n)` returns `true` whenever the signature is not `UNKNOWN` and bit `n` is clear — allowing mutation-aware DFA across builder/collection calls without discarding tracked facts on unrelated variables `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/MutationSignature.java]`.

### 2.3 Value-Range Tracking (`LongRangeSet`)

- `LongRangeSet` tracks sets of discrete 64-bit integer intervals (`LONG_RANGE`, `INT_RANGE`) alongside bit-level and remainder metadata (`BitString`, `gcd`, `remainder`, `rotateRemainders`, `RelationType`) `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/platform/analysis-impl/src/com/intellij/codeInspection/dataFlow/rangeSet/LongRangeSet.java]`.
- Nullability recognizes a wide built-in list of external annotation ecosystems (Android, FindBugs, Jakarta, RxJava, JetBrains, etc.) and supports user-configured custom nullability annotations `[SOURCE: https://www.jetbrains.com/help/idea/annotating-source-code.html]`.

### 2.4 How IntelliJ Avoids Marking 99% of Code as Impure/Unknown

Verified directly from `JetBrains/intellij-community`, IntelliJ combines **three complementary mechanisms**:

1. **Curated External Annotations Shipped with the IDE (`jdkAnnotations`):**
   - `java/jdkAnnotations/resources/` contains **`54` XML annotation files** covering `com`, `java`, `javax`, and `org` standard library packages `[SOURCE: https://api.github.com/repos/JetBrains/intellij-community/contents/java/jdkAnnotations]`.
   - `java/lang/annotations.xml` (`1,897` lines) contains **`431`** lines matching `Contract`/`mutates`/`pure`; `java/util/annotations.xml` (`5,285` lines) contains **`842`** such lines `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/jdkAnnotations/resources/java/util/annotations.xml]`, `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/jdkAnnotations/resources/java/lang/annotations.xml]`.
   - Example verbatim entry marking exact parameter mutation:
     ```xml
     <item name='java.util.Arrays void fill(boolean[], boolean)'>
       <annotation name='org.jetbrains.annotations.Contract'>
         <val name="mutates" val="&quot;param1&quot;"/>
       </annotation>
     </item>
     ```
     `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/jdkAnnotations/resources/java/util/annotations.xml]`
   - `JavaMethodContractUtil.findContractAnnotation()` transparently merges source annotations with external annotations `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/JavaMethodContractUtil.java]`.
2. **Automatic Lazy Inference Over `LighterAST` (`ContractInferenceGist`):**
   - Runs `ContractInferenceInterpreter`, `MethodReturnInferenceVisitor`, and `PurityInferenceVisitor` over `psiFile.node.lighterAST` (zero full PSI allocation) and caches results in a versioned `PsiFileGist` (`id = "contractInference"`, `VERSION = 14`) `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/ContractInferenceGist.kt]`, `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/ContractInferenceIndex.kt]`.
3. **Structured Lattice + Explicit Hard-Coded Special Cases:**
   - Separating `PURE`, `TRANSPARENT`, `OTHER(this/io/paramN)`, and `UNKNOWN` prevents a single `this.count++` or `Arrays.fill(arr, x)` from tainting unrelated heap state.
   - `MutationSignature.fromCall()` recognizes `SpecialField.findSpecialField(method)` (e.g., collection size/length getters) as `PURE`, array creation as `PURE`, and simple literal-initialized no-arg constructors recursively `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/MutationSignature.java]`.

### 2.5 Hard Documented Bounds (Intraprocedural & Inference Limits)

Verified verbatim from `JetBrains/intellij-community`:

| Constant / Guard | Exact Value / Condition | Behavioral Effect | Source |
|---|---|---|---|
| `DEFAULT_MAX_STATES_PER_BRANCH` | `300` | Forces state merging when `processed.size() > limit / 6` (`50`); returns `RunnerResult.TOO_COMPLEX` if states exceed `300` | `StandardDataFlowInterpreter.java:43,112-144` |
| `ide.dfa.state.limit` | `50000` | `"Maximal allowed number of instruction states analyzed by data flow for one method"`; aborts with `TOO_COMPLEX` | `registry.properties` |
| `MAX_CONTRACT_COUNT` | `10` | Truncates inferred contract clauses beyond `10` (`compatible.subList(0, MAX_CONTRACT_COUNT)`) | `JavaSourceInference.java:57,207-209` |
| `PurityInferenceVisitor.unknownPurity()` | `calls.size() > 1 \|\| (!constructor && hasVolatileReads)` | Any method making **2+ calls** or reading a `volatile` field immediately drops out of automatic `LighterAST` purity inference | `PurityInferenceVisitor.java:124-126` |
| `JavaSourceInference.getInferenceMode()` | Library / `abstract` / `native` / unused anon-class -> `DISABLED`; overridable non-private/non-local -> `PARAMETERS` only | Public non-final instance methods never get inferred return-nullability, contracts, or purity from source | `JavaSourceInference.java:298-320` |
| `INFERENCE_RECURSION_GUARD` | Thread-local cycle guard | Stops recursive cross-method inference loops by returning unknown | `JavaSourceInference.java:70-71,123-172` |
| `MutationSignature.fromCall()` | `// TODO: support less trivial initializers` | Default constructor purity check returns `UNKNOWN` on any non-literal field initializer | `MutationSignature.java:312-316` |

> **Source citations:**
> - `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/platform/analysis-impl/src/com/intellij/codeInspection/dataFlow/interpreter/StandardDataFlowInterpreter.java]`
> - `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/platform/util/resources/misc/registry.properties]`
> - `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/JavaSourceInference.java]`
> - `[SOURCE: https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/PurityInferenceVisitor.java]`

- **Engineering Analysis:** Notice the asymmetry: **within** a method body, IntelliJ runs path-sensitive abstract interpretation (`StandardDataFlowInterpreter`) with loop merging and value-range tracking (`LongRangeSet`). **Across** method boundaries, it is deliberately **summary-driven, shallow, and conservative** — trusting curated XML summaries (`jdkAnnotations`), explicit `@Contract` annotations, and single-call `LighterAST` inference rather than whole-program interprocedural fixed-point solving. That keeps keystroke latency bounded, at the cost of going blind whenever real-world application methods make 2+ helper calls or dispatch through non-final interfaces without manual annotations.

---

## 3. Polyglot & Enterprise Intelligence

### 3.1 Language Injections

- Treats embedded snippets (e.g., SQL inside Java strings, RegExp inside `String.matches()`, fenced blocks inside Markdown) as **separate virtual small files** in the injected language with full highlighting, completion, and inspections `[SOURCE: https://plugins.jetbrains.com/docs/intellij/language-injection.html]`.
- Supports **multi-host fragments** (concatenated strings treated as one logical embedded program) `[SOURCE: https://plugins.jetbrains.com/docs/intellij/language-injection.html]`.
- Three extensibility tiers:
  1. **IntelliLang XML patterns** (declarative `psiParameter().ofMethod(...)` rules loaded via `org.intellij.intelliLang.injectionConfig`).
  2. **`com.intellij.languageInjectionContributor` / `languageInjectionPerformer`** (high-level API).
  3. **`com.intellij.multiHostInjector`** (lowest-level full control) `[SOURCE: https://plugins.jetbrains.com/docs/intellij/language-injection.html]`.

### 3.2 Framework Awareness (Spring & JPA)

- Spring coding assistance (wizards, highlighting, navigation, debugger, run configs) is bundled and enabled in **IntelliJ IDEA Ultimate**; documentation explicitly states:
  > "Spring support is limited in IntelliJ IDEA without the Ultimate subscription."
  > — `[SOURCE: https://www.jetbrains.com/help/idea/spring-support.html]`
- JPA/Hibernate Persistence tool window (managed entities, persistence units, Spring repositories, JPA converters) is built-in via the bundled Jakarta EE: Persistence (JPA) plugin in **Ultimate**; non-Ultimate users must install the external `JPA Buddy` plugin `[SOURCE: https://www.jetbrains.com/help/idea/persistence-tool-window.html]`.

### 3.3 Structural Search & Replace (`SSR`)

- Parses templates structurally rather than treating code as text/regex, supporting variable filters and script constraints `[SOURCE: https://www.jetbrains.com/help/idea/structural-search-and-replace.html]`.
- Any SSR template can be saved directly as a reusable **custom inspection** (and paired with a replace template to serve as a quick-fix) `[SOURCE: https://www.jetbrains.com/help/idea/structural-search-and-replace.html]`.
- **Documented language gap:**
  > "Currently, IntelliJ IDEA supports the structural search and replace for Java, Kotlin, Scala and Groovy."
  > — `[SOURCE: https://www.jetbrains.com/help/idea/structural-search-and-replace.html]`

### 3.4 Inspections & Quick-Fixes

- Clean split between two execution scopes `[SOURCE: https://plugins.jetbrains.com/docs/intellij/code-inspections.html]`:
  - `com.intellij.localInspection`: single-file, runs "on-the-fly" during editing with optional `LocalQuickFix`.
  - `com.intellij.globalInspection`: cross-file static analysis capable of multi-file refactoring fixes.

### 3.5 Refactoring Engine

- **Rename (`Rename Refactoring`):** Reuses `Find Usages` rules and the **word index** to locate candidate files, then invokes `PsiNamedElement.setName()` and `PsiReference.handleElementRename()` (or `ElementManipulator.handleContentChange()` for embedded ranges inside literals) `[SOURCE: https://plugins.jetbrains.com/docs/intellij/rename-refactoring.html]`.
  - Cross-format/non-code support uses `RenamePsiElementProcessor` (linked multi-element renames, conflict checking, customizing code vs. text reference search) and `RenameInputValidator` (e.g., `YAMLAnchorRenameInputValidator`, `YamlKeyValueRenameInputValidator`) `[SOURCE: https://plugins.jetbrains.com/docs/intellij/rename-refactoring.html]`.
  - `com.intellij.vetoRenameCondition` blocks unsafe renames `[SOURCE: https://plugins.jetbrains.com/docs/intellij/rename-refactoring.html]`.
- **Safe Delete:** Reuses `Find Usages`, guarded by `RefactoringSupportProvider.isSafeDeleteAvailable()` and `PsiElement.delete()`, extensible via `SafeDeleteProcessorDelegate` `[SOURCE: https://plugins.jetbrains.com/docs/intellij/safe-delete-refactoring.html]`.
- **Change Signature:** Modifies method or class signatures (parameters, type parameters, bounds, exceptions, default values), propagates new parameters/exceptions across call hierarchies and overrides, supports inline inlay hints, and provides a `Preview` dialog `[SOURCE: https://www.jetbrains.com/help/idea/change-signature.html]`.

---

## 4. Documented Limitations, Operational Costs & Architectural Blind Spots

### 4.1 Memory Footprint & Heap Management

- IntelliJ runs on a JVM whose heap (`-Xmx`) is separate from the build-process heap (`Shared build process heap size`). It warns users whenever free heap memory after GC drops below **`5%`** of max heap `[SOURCE: https://www.jetbrains.com/help/idea/increasing-memory-heap.html]`.
- WebStorm runs the TypeScript Language Service as an **external Node.js process** separate from the IDE JVM `[SOURCE: https://www.jetbrains.com/help/webstorm/typescript-support.html]`. Whole-project checking (`Show project errors`) is enabled by default and documented as a performance hazard:
  > "To avoid performance issues, clear the Show project errors checkbox so the TypeScript language service checks files only when you open them."
  > — `[SOURCE: https://www.jetbrains.com/help/webstorm/typescript-support.html]`

### 4.2 Dual-Engine Divergence in WebStorm

- WebStorm historically maintained **two separate TypeScript type engines**: its own internal engine (default when `Enable service-powered type engine` is cleared) and the external TypeScript Compiler / Language Service `[SOURCE: https://www.jetbrains.com/help/webstorm/typescript-support.html]`.
- JetBrains explicitly documents the consequence:
  > "This default behavior may result in performance issues and in bugs in type resolution because the type evaluation algorithm that the WebStorm internal TypeScript engine uses differs from the algorithm of the TypeScript Compiler."
  > — `[SOURCE: https://www.jetbrains.com/help/webstorm/typescript-support.html]`

### 4.3 Indexing Latency & Shared Indexes Workaround

- Local indexing forces the IDE into **Dumb Mode** where smart features fail with `IndexNotReadyException` `[SOURCE: https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html]`.
- To mitigate startup latency on large projects, JetBrains had to build an entire **Shared Indexes** ecosystem (pre-built indexes for the 3 latest LTS JDKs bundled; project shared indexes generated via external `ij-shared-indexes-tool-cli` and downloaded from file storage) `[SOURCE: https://www.jetbrains.com/help/idea/shared-indexes.html]`.
- Previous versions produced **OS-specific** shared project indexes, adding distribution/versioning friction `[SOURCE: https://www.jetbrains.com/help/idea/shared-indexes.html]`.

### 4.4 Cache Accumulation & Invalidation Friction

- Neither VFS snapshots nor per-project system caches are automatically evicted on project close `[SOURCE: https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html]`, `[SOURCE: https://www.jetbrains.com/help/idea/invalidate-caches.html]`.

> "IntelliJ IDEA caches a great number of files for all projects that you have ever worked with in this IDE version, therefore, the system cache may become overloaded. ... Opening and closing a project without invalidating the cache does not result in deleting any cached files."
> — `[SOURCE: https://www.jetbrains.com/help/idea/invalidate-caches.html]`

- Recovery (`File | Invalidate Caches...`) wipes caches for **all** projects ever opened in that IDE version and requires a full restart and re-index `[SOURCE: https://www.jetbrains.com/help/idea/invalidate-caches.html]`.

### 4.5 Engineering Analysis: Capabilities Absent from IntelliJ/WebStorm Architecture

Based on the verified SDK docs and platform boundaries above, IntelliJ/WebStorm **architecturally lacks** the following capabilities targeted by Bloodmacs `fLP`:

1. **Unified Static + Runtime Snapshot Model:** VFS/PSI/Stubs model only static disk/editor text (`VirtualFile` + `Document`), not live database schemas, message brokers, containers, or attached process heaps in one queryable relational/graph store.
2. **Causal Broken-Stack Tracing Across Boundaries:** Static DFA (`StandardDataFlowInterpreter`) stops at `TOO_COMPLEX` (`300` states/branch) or `MUTATES_ANYTHING` (`UNKNOWN`) at reflection, DI, network, and SQL boundaries; there is no unified causal trace joining static call closure with live runtime observations and external service state.
3. **Honest Uncertainty Accounting:** Inferred contracts silently degrade to `UNKNOWN` or drop after `MAX_CONTRACT_COUNT = 10` / `calls.size() > 1` without exposing structured coverage ledgers (`confidence` + downstream risk impact) to users or AI agents.
4. **Cross-Schema Refactoring Safety & Auto-Mocking:** `Rename` rewrites PSI nodes and text/YAML references via language-specific plugins, but has no platform-level cross-domain guard separating in-repo code renames from live DB column / API contract migrations, nor deterministic boundary-fixture / auto-mock generation driven by live stats.
5. **Architectural Pareto Solvers & Persistent Fork Playgrounds:** No native zero-disk-write persistent workspace fork (`ram://` Lens) supporting parallel speculative A/B variants evaluated against tests, allocations, and static health invariants simultaneously.
6. **AI-Native Deterministic Query Surface:** Features are engineered around GUI widgets, EDT-coupled dialogs, and Swing/PSI visitors rather than a headless, strongly typed in-memory DBMS (`SELECT`/`JOIN`) consumable identically by humans (via Lenses) and AI agents.

---

## 5. Concrete Architectural Takeaways for Bloodmacs `fLP`

*(Engineering Analysis mapped directly to `docs/design/vectors/language-pack/CONTRACT.md`)*

### 5.1 What to Borrow (Proven High-Leverage Designs)

| JetBrains Pattern | Why It Works | Direct `fLP` Adaptation |
|---|---|---|
| **Stubs vs. Full AST + `LighterAST`** | Keeps RAM bounded on closed files while enabling fast cross-project symbol lookup | Aligns with `CAP-02` skeleton/signature indexing (`<= 128 MiB` for `500k` LOC) + lazy refinement in `CAP-03` |
| **Lazy Disk/RAM Gists (`PsiFileGist`)** | Defers expensive per-file derived analysis until actually queried | Compute heavy per-file semantics (macro expansion, deep type facts) lazily per `file_id`, never blocking initial index |
| **4-Kind `MutationSignature` Lattice (`TRANSPARENT`/`PURE`/`OTHER(this,io,paramN)`/`UNKNOWN`)** | Avoids collapsing 99% of functions to binary "impure" | Adopt a structured effect/mutation summary lattice in `fLP` DBMS fact tables (`purity`, `mutates_args`, `io_flags`, `confidence`) |
| **Curated Stdlib External Summaries (`jdkAnnotations` model)** | Prevents standard-library calls from poisoning caller purity/nullability | Ship compact, versioned stdlib/runtime summary tables (pure, mutating args, I/O, alloc, throws) per Language Pack instead of forcing whole-stdlib interprocedural solving |
| **Single-File Purity Invariant on Indexers** | Guarantees incremental invalidation correctness | Enforce `map(file_content, file_id)` purity for Tier-0 static indexers; keep cross-file resolution strictly in downstream `Supervisor` tables/views |
| **Multi-Host Fragment Injection** | Parses concatenated SQL/regex/HTML strings as one coherent logical fragment | Solve `language-pack` `[GAP-01]` using span-mapped multi-fragment virtual views that emit typed `CAP-04` cross-domain hints without duplicating diagnostics |
| **Unified `SSR` -> Inspection -> Quick-Fix Pipeline** | Turns declarative AST queries into automated guardrails without writing plugin boilerplate | Expose declarative structural queries over `fLP` DBMS tables as `CAP-10` Live Invariant Pins |
| **Immutable Snapshot Storage (`Workspace Model`)** | Lock-free concurrent reads and atomic bulk updates | Reinforces Bloodmacs's persistent `Lens` fork + immutable snapshot design over Supervisor DBMS tables |

### 5.2 What to Beat (Where `fLP` Must Outperform IntelliJ/WebStorm)

1. **Eliminate Global Read/Write Lock & EDT Coupling:** Never serialize reads/analysis/UI behind one global lock; publish immutable per-revision snapshots so UI Lenses, background refiners, and AI queries read concurrently with zero stalls.
2. **Eliminate Binary "Dumb Mode":** Replace `IndexNotReadyException` with **progressive, confidence-tagged serving** (`CAP-03`): return Tier-0 lexical/skeleton facts immediately while background semantic refinement upgrades rows from `structural` -> `exact` (and explicitly flags `unresolved_dynamic` / `too_complex`).
3. **Eliminate Silent Degradation & "False Zeroes":** Wherever IntelliJ silently returns `UNKNOWN` (`calls.size() > 1`, `TOO_COMPLEX > 300`, `MAX_CONTRACT_COUNT = 10`, unindexed reflection), `fLP` MUST emit an explicit structured uncertainty record (`INV-02`) naming what was truncated/skipped and the downstream blast radius.
4. **Never Ship Two Divergent Type Engines (the WebStorm Trap):** Do not maintain a second hand-rolled type resolver that silently disagrees with the canonical compiler/checker. Use cheap native structural parsing for Tier-0 indexing and delegate canonical typing to the real toolchain/LSP/compiler under bounded resource ceilings.
5. **Bounded, Evictable Cache Lifecycle:** Unlike VFS's permanent-retention snapshot and IntelliJ's all-projects cache wipe, bind `fLP` snapshots and fact stores to explicit LRU/RAM ceilings in `Supervisor` with per-workspace eviction and zero restart required.
6. **Content-Hash Invalidation (Not Timestamp-Only):** Key cache invalidation on content hash (preserving `CAP-05` optimistic hash checks) rather than filesystem `mtime`, avoiding stale snapshots when files change within the same timestamp tick.
7. **Open Cross-Domain Intelligence (Not Paywalled):** Unify Spring/JPA/SQL/HTTP/Kafka/config cross-links (`CAP-04`) openly via `Supervisor` joins across Language Packs and sibling Inspectors, plus explicit `cross_schema_migration_required` guards on renames (`INV-04`).
8. **Unify Static + Live Runtime + Speculative Forks:** Combine static call closure, live process X-Ray (`CAP-08`, binary-identity verified), and zero-disk-write `ram://` speculative A/B forks (`CAP-07`) in one coherent engine—a capability class IntelliJ IDEA and WebStorm do not possess.

### 5.3 Summary Risk Matrix (Traps to Avoid)

| Trap Observed in IntelliJ/WebStorm | Root Cause | `fLP` Mitigation |
|---|---|---|
| `IndexNotReadyException` / "Indexing..." stalls | Eager monolithic indexing + binary Dumb/Smart gate | Two-tier progressive index + `ram://` incremental delta updates (`< 1 ms` single-file reparse) |
| High RAM / multi-process heap fragmentation (JVM + Node `tsserver`) | Unbounded VFS + duplicate internal/external ASTs + separate uncoordinated heaps | Unified `Supervisor` global RAM ceiling, compact binary column tables, evictable per-project caches |
| `UAST` lossy tree & hidden resolve cost | Forcing divergent languages into one OOP AST interface | Keep language-native AST private to each Language Pack; normalize only at the relational/graph DBMS fact boundary (`symbols`, `refs`, `calls`, `call_closure`, `io_ops`) |
| Silent `UNKNOWN` purity / `TOO_COMPLEX` drop-offs | Hard caps without user-visible provenance | Structured `confidence` + `truncated_reason` columns on every emitted fact (`INV-02`) |
| Linked-list recomputation on hot AST getters | Extreme object-size minimization on JVM heap | Store hot per-file symbol/type/hierarchy indices in flat contiguous arrays/slabs with zero-copy slicing |

---

## 6. Primary Source Registry

1. `https://plugins.jetbrains.com/docs/intellij/virtual-file-system.html` (HTTP 200)
2. `https://plugins.jetbrains.com/docs/intellij/psi.html` (HTTP 200)
3. `https://plugins.jetbrains.com/docs/intellij/psi-performance.html` (HTTP 200)
4. `https://plugins.jetbrains.com/docs/intellij/indexing-and-psi-stubs.html` (HTTP 200)
5. `https://plugins.jetbrains.com/docs/intellij/file-based-indexes.html` (HTTP 200)
6. `https://plugins.jetbrains.com/docs/intellij/stub-indexes.html` (HTTP 200)
7. `https://plugins.jetbrains.com/docs/intellij/uast.html` (HTTP 200)
8. `https://plugins.jetbrains.com/docs/intellij/workspace-model.html` (HTTP 200)
9. `https://plugins.jetbrains.com/docs/intellij/threading-model.html` (HTTP 200)
10. `https://plugins.jetbrains.com/docs/intellij/language-injection.html` (HTTP 200)
11. `https://plugins.jetbrains.com/docs/intellij/code-inspections.html` (HTTP 200)
12. `https://plugins.jetbrains.com/docs/intellij/rename-refactoring.html` (HTTP 200)
13. `https://plugins.jetbrains.com/docs/intellij/safe-delete-refactoring.html` (HTTP 200)
14. `https://www.jetbrains.com/help/idea/shared-indexes.html` (HTTP 200)
15. `https://www.jetbrains.com/help/idea/invalidate-caches.html` (HTTP 200)
16. `https://www.jetbrains.com/help/idea/increasing-memory-heap.html` (HTTP 200)
17. `https://www.jetbrains.com/help/idea/structural-search-and-replace.html` (HTTP 200)
18. `https://www.jetbrains.com/help/idea/change-signature.html` (HTTP 200)
19. `https://www.jetbrains.com/help/idea/spring-support.html` (HTTP 200)
20. `https://www.jetbrains.com/help/idea/persistence-tool-window.html` (HTTP 200)
21. `https://www.jetbrains.com/help/idea/annotating-source-code.html` (HTTP 200)
22. `https://www.jetbrains.com/help/webstorm/typescript-support.html` (HTTP 200)
23. `https://raw.githubusercontent.com/JetBrains/java-annotations/master/src/jvmMain/java/org/jetbrains/annotations/Contract.java` (HTTP 200)
24. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/MutationSignature.java` (HTTP 200)
25. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/JavaSourceInference.java` (HTTP 200)
26. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/PurityInferenceVisitor.java` (HTTP 200)
27. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/ContractInferenceIndex.kt` (HTTP 200)
28. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/inference/ContractInferenceGist.kt` (HTTP 200)
29. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/java-analysis-impl/src/com/intellij/codeInspection/dataFlow/JavaMethodContractUtil.java` (HTTP 200)
30. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/platform/analysis-impl/src/com/intellij/codeInspection/dataFlow/interpreter/StandardDataFlowInterpreter.java` (HTTP 200)
31. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/platform/util/resources/misc/registry.properties` (HTTP 200)
32. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/platform/analysis-impl/src/com/intellij/codeInspection/dataFlow/rangeSet/LongRangeSet.java` (HTTP 200)
33. `https://api.github.com/repos/JetBrains/intellij-community/contents/java/jdkAnnotations` (HTTP 200; `54` XML files verified)
34. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/jdkAnnotations/resources/java/lang/annotations.xml` (HTTP 200; `1,897` lines, `431` Contract/mutates/pure lines)
35. `https://raw.githubusercontent.com/JetBrains/intellij-community/master/java/jdkAnnotations/resources/java/util/annotations.xml` (HTTP 200; `5,285` lines, `842` Contract/mutates/pure lines)
