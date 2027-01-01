# Market-Leading Static Analysis & IDE Architectures: Microsoft Visual Studio, Roslyn & JetBrains ReSharper

- **Research Track:** Bloodmacs `fLP` (Future Language Pack) — Evidence-Based Architectural Research
- **File:** `docs/design/research/flp/02_vs_resharper_roslyn.md`
- **Primary Sources Verified:** 24 official documentation pages, repository design specs, and engineering blog posts
- **Epistemic Discipline:** Verified primary facts are tagged inline with `[SOURCE: URL]` and direct short verbatim blockquotes. Engineering interpretations and `fLP` design recommendations are explicitly separated in **Engineering Analysis** sections.

---

## 1. Microsoft Roslyn (`.NET Compiler Platform`) Architecture

Roslyn exposes the traditional black-box compiler pipeline—**Parse**, **Declaration**, **Bind**, and **Emit**—as public, immutable APIs shared between command-line compilation and IDE services. `[SOURCE: https://learn.microsoft.com/en-us/dotnet/csharp/roslyn-sdk/compiler-api-model]`

- **Compiler layer:** syntax trees, symbol tables, semantic binding, and immutable compilation snapshots producing IL bytecodes. `[SOURCE: https://learn.microsoft.com/en-us/dotnet/csharp/roslyn-sdk/compiler-api-model]`
- **Workspace layer:** higher-level project, solution, editing, and IDE orchestration APIs built atop the compiler layer. `[SOURCE: https://learn.microsoft.com/en-us/dotnet/csharp/roslyn-sdk/compiler-api-model]`

### 1.1 Persistent Lossless Red-Green Syntax Trees

Roslyn solves a core tension in compiler/IDE data structures: nodes must be **immutable** and **structurally shared** across keystrokes, yet IDE consumers need **parent pointers** and **absolute character spans**. It splits the representation into two parallel layers: a persistent **green** backbone and an on-demand **red** façade. `[SOURCE: https://ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/]` `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md]`

> "The “green” tree is immutable, persistent, has no parent references, is built “bottom-up”, and every node tracks its width but not its absolute position."
> — Eric Lippert `[SOURCE: https://ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/]`

> "The “red” tree is an immutable façade that is built around the green tree; it is built “top-down” on demand and thrown away on every edit."
> — Eric Lippert `[SOURCE: https://ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/]`

Because green nodes store no parent pointers and no absolute positions, identical subtrees can be deduplicated and shared across multiple locations in a file or across edits:

> "The green structure is an directed acyclic graph (DAG), not a tree. Multiple parents can share the same child. This dramatically reduces memory for files with repeated constructs. The red layer hides this complexity. Each red node appears to be a distinct object with its own unique parent and position, even though the underlying green nodes may be shared."
> — Roslyn Design Docs (`Red-Green Trees.md`) `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md]`

Roslyn achieves **full-fidelity lossless parsing**—preserving whitespace, comments, preprocessor directives, skipped tokens, and missing nodes as **trivia** attached to tokens—while keeping memory allocation bounded via three optimizations:

1. **Deferred red allocations for leaves and trivia:**
   > "Tokens, lists, and trivia (75%+ of the tree) have no red allocations. Red node allocations are deferred until actually needed. Only the portion of the tree being actively examined incurs red node costs."
   > — Roslyn Design Docs (`Red-Green Trees.md`) `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md]`
2. **Global pre-caching of common green trivia:**
   > "Rather than allocating a new green trivia node each time, Roslyn pre-caches these common patterns. Every occurrence of a single space trivia in a solution points to the same green node instance."
   > — Roslyn Design Docs (`Red-Green Trees.md`) `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md]`
3. **Weakly-held red children for large blocks:**
   > "Certain red lists are able to hold their red children using weak references. This allows portions of the red tree to be reclaimed by the GC when they are no longer strongly reachable, without affecting correctness."
   > — Roslyn Design Docs (`Red-Green Trees.md`) `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md]`

   > "Currently, this optimization is applied only to blocks ({ ... }) that are owned by a member or accessor (see here). These blocks can be large, and are often only needed temporarily during analysis. By allowing the red lists for such blocks to weakly reference their children, large amounts of red memory can be released once nothing else is holding onto those nodes, reducing peak memory usage while preserving the existing red/green tree semantics."
   > — Roslyn Design Docs (`Red-Green Trees.md`) `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md]`

```text
Source Text (with malformed/incomplete code, comments, whitespace)
   |
   v  (incremental parser)
Green DAG (bottom-up, immutable, persistent, width only, shared trivia)
   |  -- only edited spine rebuilt; unchanged subtrees reused verbatim
   v  (lazy top-down wrap on demand; weak refs on member/accessor blocks)
Red Facade (SyntaxNode: Parent + absolute Span + typed children)
   |  -- discarded on edit; tokens/lists/trivia (75%+) skip red allocs
   v
Formatting / Refactoring / Semantic Binding / Analyzers
```

### 1.2 Immutable Snapshot Pipeline: `SyntaxTree`, `Compilation`, and `SemanticModel`

Roslyn separates per-file syntax from whole-project meaning through three distinct objects:

| Layer | Mutability | Scope | Primary Responsibility | Primary Source |
|---|---|---|---|---|
| `SyntaxTree` | Immutable | Single file | Full-fidelity lexical/syntactic structure including trivia and error/skipped tokens; updated via `With*` derivations | `[SOURCE: https://learn.microsoft.com/en-us/dotnet/csharp/roslyn-sdk/compiler-api-model]` |
| `Compilation` | Immutable | Single project / assembly | Combines source `SyntaxTree`s, metadata references, and compiler options; declares **Symbols** (types, methods, members); new snapshots created by replacing/adding trees | `[SOURCE: https://learn.microsoft.com/en-us/dotnet/csharp/roslyn-sdk/compiler-api-model]` |
| `SemanticModel` | Tied to immutable `Compilation`; caches local binding state internally | One `SyntaxTree` inside a `Compilation` | Bridges syntax nodes to bound symbols, types, accessibility, overload resolution, and scope queries | `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/wiki/Getting-Started-C%23-Semantic-Analysis.md]` |

**Key fact on semantic caching:** While `Compilation` and `SyntaxTree` are immutable, `SemanticModel` holds internal caches of bound symbols and semantic state for performance—meaning long-lived references to a `SemanticModel` can retain substantial memory. `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/wiki/Getting-Started-C%23-Semantic-Analysis.md]`

### 1.3 Incremental Metaprogramming: `IIncrementalGenerator` vs. v1 `ISourceGenerator`

Roslyn replaced the coarse v1 `ISourceGenerator` API with **`IIncrementalGenerator`** (`Initialize(IncrementalGeneratorInitializationContext initContext)`) to keep metaprogramming viable inside an interactive IDE. `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/features/incremental-generators.md]`

> "Incremental generators are a new API that replaces v1 source generators to allow users to specify generation strategies that can be applied in a high performance way by the hosting layer."
> — Roslyn Design Docs (`incremental-generators.md`) `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/features/incremental-generators.md]`

Documented high-level design goals of `IIncrementalGenerator` `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/features/incremental-generators.md]`:
- Allow a finer-grained approach to defining a generator.
- Scale source generators to support Roslyn/CoreCLR-scale projects in Visual Studio.
- Exploit caching between fine-grained pipeline steps to reduce duplicate work.
- Support generating more items than just source texts.
- Coexist alongside v1 `ISourceGenerator` implementations.

**How caching works in the pipeline:**
- Transformations (`Where`, `Select`, `Collect`, `RegisterSourceOutput`) form a memoized dataflow graph. Between steps, the driver compares outputs using **`EqualityComparer<T>.Default`**. When a step yields a value equal to the previous run, downstream steps are short-circuited and cached outputs are reused. `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/features/incremental-generators.md]`
- Authors are instructed to extract lightweight, value-equatable models (`record` / `readonly record struct`) early and **never** retain `ISymbol` instances in pipeline models:

> "Symbols (ISymbol and anything that inherits from that interface) are never equatable, and including them in your model can potentially root old compilations and force Roslyn to hold onto lots of memory that it could otherwise free."
> — Roslyn Incremental Generators Cookbook `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/features/incremental-generators.cookbook.md]`

**Explicit architectural constraints on ALL Roslyn source generators** `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/features/source-generators.cookbook.md]`:

> "Explicitly additive only. Generators can add new source code to a compilation but may not modify existing user code."
> — Roslyn Source Generators Cookbook `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/features/source-generators.cookbook.md]`

> "Run un-ordered, each generator will see the same input compilation, with no access to files created by other source generators."
> — Roslyn Source Generators Cookbook `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/features/source-generators.cookbook.md]`

---

## 2. JetBrains ReSharper Architecture

ReSharper implements its own language intelligence engine centered on the **Program Structure Interface (PSI)** (syntax + semantic trees), a multi-stage background **Daemon**, and global solution-wide symbol caches. `[SOURCE: https://www.jetbrains.com/help/resharper/sdk/Daemons.html]` `[SOURCE: https://www.jetbrains.com/help/resharper/Code_Analysis__Solution-Wide_Analysis.html]`

### 2.1 Multi-Stage Background Daemon & Inspections

ReSharper runs asynchronous background analysis via a **Daemon** composed of modular **`IDaemonStage`** components (`[DaemonStage]` attribute). `[SOURCE: https://www.jetbrains.com/help/resharper/sdk/Daemons.html]`

- **`IDaemonStage.CreateProcess()`:** instantiates one or more per-document `IDaemonStageProcess` workers (capable of yielding separate processes for injected PSI documents inside the same file). Base helpers such as `CSharpDaemonStageBase` simplify single-PSI stages. `[SOURCE: https://www.jetbrains.com/help/resharper/sdk/Daemons.html]`
- **`IDaemonStage.NeedsErrorStripe()`:** returns an `ErrorStripeRequest` value controlling whether a stage contributes markers to the scrollbar error stripe and document error list. `[SOURCE: https://www.jetbrains.com/help/resharper/sdk/Daemons.html]`
- **`IDaemonStageProcess.Execute()`:** runs the actual analysis pass over PSI syntax trees and element visitors. `[SOURCE: https://www.jetbrains.com/help/resharper/sdk/Daemons.html]`
- **`ElementProblemAnalyzer<T>`:** simplified API for standard inspections—ReSharper provisions the daemon stage behind the scenes and invokes the analyzer for matching PSI element types `T`, emitting diagnostics to an `IHighlightingConsumer`. `[SOURCE: https://www.jetbrains.com/help/resharper/sdk/Daemons.html]`

### 2.2 Solution-Wide Analysis (SWEA), Dead-Code & Unused Public API Detection

Single-file daemon passes catch local redundancies (unused locals, unreachable statements). Detecting broken cross-file contracts or dead non-private declarations requires **Solution-Wide Analysis (SWEA)**—or its lighter alternative, *Simplified global usage checking* (*Show unused non-private type members when solution-wide analysis is off*). `[SOURCE: https://www.jetbrains.com/help/resharper/Code_Analysis__Solution-Wide_Analysis.html]`

- **Cross-file scope:** SWEA continuously monitors compiler errors, warnings, and ReSharper inspections across the solution (C#, VB.NET, F#, JS, TS, XAML, HTML, CSS), but **excludes C++**. `[SOURCE: https://www.jetbrains.com/help/resharper/Code_Analysis__Solution-Wide_Analysis.html]`
- **Dead-code & unused public API detection:** cross-references declarations against the global usage index to flag unreferenced public/internal types, unused members, unassigned public fields, and classes that can be sealed. `[SOURCE: https://www.jetbrains.com/help/resharper/Code_Analysis__Solution-Wide_Analysis.html]`
- **Suppressing reflection/API false positives:** because static indexing cannot prove external or dynamic callers, ReSharper relies on explicit **Code Annotation Attributes**—`[UsedImplicitly]`, `[PublicAPI]`, and `[MeansImplicitUse]` (to tag custom framework attributes)—to suppress false unused-code warnings. `[SOURCE: https://www.jetbrains.com/help/resharper/Code_Annotation_Attributes.html]`

### 2.3 Structural Navigation, Structural Search & Replace (SSR), and Cross-Language Refactoring

- **Structural Navigation:** `Tab` / `Shift+Tab` traverses logical AST elements (all arguments as a group, each individual argument, `for`-loop initializer/condition/iterator, stepping out of enclosing delimiters) rather than raw character offsets. `[SOURCE: https://www.jetbrains.com/help/resharper/Structural_Navigation.html]`
- **Structural Search and Replace (SSR):** searches and replaces syntactic/semantic code patterns using typed placeholders (e.g., `$enumerable$`) rather than regex/text, and promotes patterns directly into custom code inspections with quick-fixes. `[SOURCE: https://www.jetbrains.com/help/resharper/Navigation_and_Search__Structural_Search_and_Replace.html]`
- **Cross-Language Refactoring Boundaries (Rename Matrix):**
  - **Supported:** C#, VB.NET, C++, ASP.NET, Razor, XAML (including bindings and `x:Name`), resource files, and build scripts. `[SOURCE: https://www.jetbrains.com/help/resharper/Refactorings__Rename.html]`
  - **Explicitly unsupported:**
    > "Feature is not available in SQL/NoSQL files and injections."
    > — ReSharper Rename Refactoring Docs `[SOURCE: https://www.jetbrains.com/help/resharper/Refactorings__Rename.html]`
  - **Suspended web/polyglot languages:**
    > "Starting from ReSharper 2022.2, active development of productivity features for JavaScript, TypeScript, JSON, CSS, and Protobuf is suspended, and these features are disabled by default."
    > — ReSharper TypeScript Documentation `[SOURCE: https://www.jetbrains.com/help/resharper/ReSharper_by_Language_TypeScript.html]`

### 2.4 Out-of-Process (OOP) Migration & GC/UI Isolation

Historically, ReSharper ran in-process inside Visual Studio (`devenv.exe`), sharing its heap, thread pool, and Garbage Collector. Heavy parsing and analysis allocations triggered GC contention and UI-thread stalls. To isolate this workload, JetBrains engineered an **Out-of-Process (OOP)** backend architecture (inspired by Rider's decoupled frontend/backend design). `[SOURCE: https://blog.jetbrains.com/dotnet/2025/04/01/resharpers-out-of-process-journey-major-progress-and-next-steps/]` `[SOURCE: https://blog.jetbrains.com/dotnet/2025/08/28/resharpers-new-out-of-process-engine-cuts-visual-studio-startup-ui-freezes-by-61/]`

Documented JetBrains 2025 benchmark measurements:

> "The 99th percentile response time dropped dramatically from 316ms in the traditional implementation to just 41ms in out-of-process mode, virtually eliminating the most severe typing interruptions that break concentration."
> — JetBrains .NET Blog (2025-04-01) `[SOURCE: https://blog.jetbrains.com/dotnet/2025/04/01/resharpers-out-of-process-journey-major-progress-and-next-steps/]`

> "We tested this new approach on the Orchard Core solution. During Visual Studio launch, total UI freezes of 100 ms or longer fell from 26 s with ReSharper 2025.1.4 (in-process) to 10.1 s with ReSharper 2025.2 running out of process — a 61% reduction."
> — JetBrains .NET Blog (2025-08-28) `[SOURCE: https://blog.jetbrains.com/dotnet/2025/08/28/resharpers-new-out-of-process-engine-cuts-visual-studio-startup-ui-freezes-by-61/]`

---

## 3. Live Feedback Loops in Visual Studio

### 3.1 Edit-and-Continue (EnC) & Hot Reload

Visual Studio's Hot Reload builds directly on the compiler/runtime **Edit-and-Continue (EnC)** metadata-delta mechanism to apply source edits to a live running process. Unsupported structural changes are classified as **rude edits**. `[SOURCE: https://learn.microsoft.com/visualstudio/debugger/configure-hot-reload]` `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/wiki/EnC-Supported-Edits.md]`

> "Hot Reload can automatically restart the app's process when an unsupported change (also called a rude edit) is made, instead of ending the entire debug session."
> — Microsoft Learn (`Configure Hot Reload`) `[SOURCE: https://learn.microsoft.com/visualstudio/debugger/configure-hot-reload]`

> "Internal active statement is a debug statement that contains a return address of a stack frame."
> — Roslyn Wiki (`EnC-Supported-Edits.md`) `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/wiki/EnC-Supported-Edits.md]`

The Roslyn EnC engine (`EditSession.cs` / `DebuggingSession.cs`) analyzes syntax/semantic deltas between compilation snapshots and flags blocking vs. non-blocking rude edit diagnostics before emitting runtime metadata updates. `[SOURCE: https://github.com/dotnet/roslyn/blob/main/docs/wiki/EnC-Supported-Edits.md]`

### 3.2 Live Unit Testing (Impact-Based Test Execution)

**Live Unit Testing** automatically runs only the unit tests affected by an edit in the background and renders pass/fail/uncovered status icons directly in the editor margin. It persists test status/dependency state for speed across edits. `[SOURCE: https://learn.microsoft.com/en-us/visualstudio/test/live-unit-testing]`

How it isolates and computes test impact:

> "Live Unit Testing needs to instrument your projects on building to determine test coverage so that when you make an edit in a file, it knows which tests to run. To ensure that your regular dev workflow remains unaffected, Live Unit Testing operates on a duplicate private workspace. Live Unit Testing utilizes the Windows Projected File System optional Windows feature to maintain this private workspace."
> — Visual Studio Blog (`Live Unit Testing Preview: Better and Faster`) `[SOURCE: https://devblogs.microsoft.com/visualstudio/live-unit-testing-preview-better-and-faster/]`

- **Supported frameworks:** xUnit.net, NUnit, and MSTest (with minimum adapter/framework NuGet versions) on .NET Framework, .NET Core, and .NET 5+. `[SOURCE: https://learn.microsoft.com/en-us/visualstudio/test/live-unit-testing-faq]`
- **Edition requirement:** Visual Studio **Enterprise** only (not available in Community or Professional). `[SOURCE: https://learn.microsoft.com/en-us/visualstudio/test/live-unit-testing]`

### 3.3 IntelliTrace (Historical Runtime Event Recording)

**IntelliTrace** records execution history—events, exceptions, framework/I/O calls, and optionally process snapshots—so developers can inspect past call stacks and local states without restarting the debugger. `[SOURCE: https://learn.microsoft.com/en-us/visualstudio/debugger/intellitrace]`

> "IntelliTrace step-back is a Visual Studio Enterprise feature available on Windows 10 Anniversary Update or above for debugging .NET applications."
> — Microsoft Learn (`View previous app state using IntelliTrace`) `[SOURCE: https://learn.microsoft.com/en-us/visualstudio/debugger/view-previous-app-state-intellitrace]`

- **Two recording modes:**
  - *Events-only mode:* records debugger/exception/framework events; `Locals` and `Autos` capture is limited to open/expanded windows, and `Watch` evaluation during historical playback is generally unavailable. `[SOURCE: https://learn.microsoft.com/en-us/visualstudio/debugger/intellitrace]`
  - *Events-and-Snapshots mode:* captures full process state snapshots at every breakpoint and step event, powering **step-back** historical debugging. `[SOURCE: https://learn.microsoft.com/en-us/visualstudio/debugger/intellitrace-historical-debugging]`
- **Standalone collector:** supports capturing `.iTrace` logs outside Visual Studio (e.g., deployed/production environments) for offline inspection. `[SOURCE: https://learn.microsoft.com/en-us/visualstudio/debugger/intellitrace]`

---

## 4. Concrete Documented Limitations & Failure Modes

| Failure Mode | Primary Evidence | Root Cause | Practical Impact |
|---|---|---|---|
| **Memory & GC pressure on huge syntax/compilation graphs** | `Red-Green Trees.md` (weak-ref workaround); `incremental-generators.cookbook.md` (`ISymbol` rooting); JetBrains OOP blog posts (316 ms -> 41 ms p99) | Immutable object graphs, cached `SemanticModel`s, non-equatable `ISymbol` references pinning old `Compilation`s, shared IDE heap | Peak RAM spikes, stop-the-world GC stalls, UI typing lag; both Microsoft (`ServiceHub.RoslynCodeAnalysisService`) and JetBrains had to move analysis out-of-process |
| **Edit-and-Continue rude edits** | `EnC-Supported-Edits.md`; `configure-hot-reload` | Structural/metadata changes violating live runtime patch rules (active statements on stack, signature/type changes, lambda capture shape changes, runtime capability gaps) | Hot reload halts and requires undo or process restart (mitigated only by `<HotReloadAutoRestart>`) |
| **Metaprogramming performance cliffs** | `incremental-generators.cookbook.md` (`AllInterfaces` on every keystroke); `source-generators.cookbook.md` | Unbounded semantic scans triggered per keystroke/save; additive-only & un-ordered generator isolation (cannot modify existing code or chain outputs) | Severe IDE latency; forces awkward `partial` class patterns and prevents multi-stage macro pipelines |
| **Dynamic reflection blind spots in dead-code analysis** | `Code_Annotation_Attributes.html` | Static call/reference indexing cannot observe reflection, DI containers, serialization, or external library consumers | False-positive unused-API warnings requiring manual `[UsedImplicitly]` / `[PublicAPI]` annotations |
| **Cross-language gaps & maintenance abandonment** | `Refactorings__Rename.html` (no SQL/NoSQL); `Code_Analysis__Solution-Wide_Analysis.html` (no C++); `ReSharper_by_Language_TypeScript.html` (suspended in 2022.2) | Bespoke per-language PSI + semantic re-implementations do not share a single cross-language model | Incomplete cross-language refactors; major web/data languages dropped or frozen |
| **Edition/OS lock-in & runtime capture trade-offs** | `live-unit-testing`, `live-unit-testing-preview-better-and-faster`, `intellitrace`, `view-previous-app-state-intellitrace` | Live Unit Testing relies on Windows ProjFS + MSIL instrumentation; both LUT and IntelliTrace are Enterprise-only | Zero portability to Linux/non-Enterprise users; IntelliTrace Events-only misses unviewed locals while Snapshots add CPU/RAM overhead |
| **No unified Behavioral IR or forkable auto-mock sandboxes** | Absence across Roslyn compiler API, ReSharper PSI, LUT, and IntelliTrace official architectures | Tools split into *static compiler/PSI graphs* (no runtime semantics) vs. *heavy OS/runtime instrumentation* (ProjFS, `.iTrace` snapshots, EnC deltas) | Cannot fork arbitrary function/module execution in-memory with auto-mocked I/O boundaries across languages, nor query unified static+dynamic behavior |

**Key structural observation on `ServiceHub` and OOP isolation:** Even after Roslyn isolated background analysis into `ServiceHub.RoslynCodeAnalysisService.exe` and ReSharper isolated its backend out-of-process, OOP does *not* eliminate memory bloat—it only prevents the analysis process's GC heap from stalling the editor UI thread. Unbounded retained `Compilation` snapshots, leaking `SemanticModel` caches, and heavy analyzers/source generators remain systemic failure modes documented across Roslyn's issue tracker (`https://github.com/dotnet/roslyn/issues`). `[SOURCE: https://github.com/dotnet/roslyn/issues]`

---

## 5. Architectural Lessons & Takeaways for Bloodmacs `fLP`

> **Engineering Analysis:** Everything below synthesizes verified facts from Sections 1–4 into concrete design guidance for Bloodmacs' `fLP` (Future Language Pack) architecture—specifically persistent lossless trees for **`fFormat`** / **`fRefactor`**, **incremental metaprogramming**, **affected-test impact graphs**, and **cross-language verification**. It is design analysis, not a claim about current Bloodmacs implementation state.

### 5.1 Design Decision Matrix

| Capability | Proven Pattern (Roslyn / ReSharper / VS) | `fLP` Decision | Concrete `fLP` Design Takeaway |
|---|---|---|---|
| **Lossless Syntax Trees (`fFormat`, `fRefactor`)** | Roslyn Red-Green persistent DAG with attached trivia, pre-cached common trivia, and error/skipped tokens | **ADOPT & ADAPT (No GC)** | Store **green nodes** in flat, immutable, position-free arena/slab tables indexed by IDs (relative byte width + interned trivia IDs for spaces/newlines). Materialize **red cursors** strictly as short-lived stack/handle views `(green_id, parent_cursor_or_path, byte_offset)`—**zero heap-allocated red nodes and zero weak-reference GC machinery**. |
| **Snapshot Semantics (`Syntax` / `Project` / `Semantic`)** | Roslyn `SyntaxTree` + `Compilation` + `SemanticModel` separation | **ADOPT (Strict Lifetimes)** | Keep immutable per-file syntax snapshots decoupled from project-level symbol indices and ephemeral semantic query caches. Enforce explicit generation/epoch disposal so stale `SemanticModel`-style caches never pin old syntax/compilation slabs. |
| **Incremental Metaprogramming** | Roslyn `IIncrementalGenerator` memoized pipeline with value-equality short-circuiting (`EqualityComparer<T>.Default`) | **ADOPT & EXTEND** | Require every pipeline stage to return **value-equatable, handle-free IR descriptors** (never live symbol pointers or compilation references). Provide explicit **pipeline tracking names** (mirroring Roslyn's step-cache auditability) so tests assert cache hits vs. invalidations. Unlike Roslyn, design for **explicitly ordered, composable macro/generator stages** inside a controlled DAG where cross-stage dependencies are declared rather than forbidden. |
| **Background Analysis Pipeline** | ReSharper multi-stage Daemon (`IDaemonStage` + `NeedsErrorStripe`) & SWEA | **ADOPT (Tiered Scope)** | Split diagnostics into fast **Tier-1 viewport/file stages** (syntax, local dataflow) and incremental **Tier-2 workspace/solution stages** (cross-file references, dead code), gated by priority queues and cancellation tokens so keystroke latency never depends on whole-repo sweeps. |
| **Dead-Code & Reflection Blind Spots** | ReSharper `[UsedImplicitly]` / `[PublicAPI]` / `[MeansImplicitUse]` annotations | **ADOPT + UPGRADE** | Support explicit entry-point/dynamic-use contracts, AND **fuse static reachability with recorded runtime traces** (where available) so reflection/DI-invoked symbols are labeled *dynamically observed* or *unknown-dynamic* rather than falsely marked dead. |
| **Structural Search & Refactoring (`fRefactor`)** | ReSharper SSR (`$placeholder$` patterns) & Structural Navigation | **ADOPT (Unified Engine)** | Build both refactoring rewrites and AST-pattern queries directly over the lossless green DAG + semantic bindings, so formatting, comments, and whitespace survive structural edits intact without text/regex hacks. |
| **Affected-Test Impact Graph** | VS Live Unit Testing (coverage-to-test map + persistent state) | **ADOPT (Without ProjFS)** | Maintain a lightweight persistent **symbol/basic-block → test-ID** reverse impact map updated incrementally on each test run. Execute affected tests against **immutable copy-on-write/in-memory snapshots or isolated temp overlays**—never depend on OS-specific virtual filesystems like Windows ProjFS or Enterprise-gated tooling. |
| **Live Code Update (EnC / Hot Reload)** | Roslyn EnC rude-edit classification + auto-restart fallback | **ADAPT (Fail-Loud Classification)** | Classify every live edit *before* applying as **patchable** vs. **structural (rude edit)** with exact diagnostic reasons (active frame, signature/layout change). Provide deterministic fallback to isolated restart/replay rather than silently corrupting live runtime state. |
| **Process & Heap Isolation** | Roslyn `ServiceHub` OOP + ReSharper 2025 OOP (-61% startup freezes, 316 ms -> 41 ms p99) | **ADAPT (Strict Budget First, Worker Ready)** | Avoid sharing unbounded analysis caches on the editor UI thread's heap. Run Tier-2 indexing, analyzers, and generators behind a clean **asynchronous message/snapshot boundary** (cancellable worker thread/process with explicit memory caps and epoch GC/arena reset), keeping editor input latency independent of workspace size. |
| **Cross-Language Model** | ReSharper's per-language PSI silos (dropped JS/TS, no SQL rename, no C++ SWEA) | **REJECT SILOS** | Do **not** build disconnected N-language analyzer clones. Normalize language frontends onto a **shared Behavioral IR + common symbol/edge graph** so cross-language rename, impact graphs, dead-code checks, and test execution degrade cleanly (fail-loud on unmodeled edges) instead of collapsing under per-language maintenance debt. |
| **Historical Debugging & Sandboxing** | IntelliTrace (Events-only blind spots, heavy Snapshots, no forkable auto-mock sandbox) | **BEYOND STATUS QUO** | Instead of heavyweight post-hoc process snapshots gated behind an Enterprise SKU, target **lightweight deterministic effect-boundary logging** inside the Behavioral IR so individual functions/tests can be **forked and replayed in-memory with auto-mocked I/O boundaries** across languages. |

### 5.2 Three Non-Negotiable Rules Extracted from Roslyn & ReSharper Failures

1. **Never let semantic/analyzer state pin old syntax or compilation snapshots.** Both Roslyn's `ISymbol`-rooting pitfall and ReSharper's pre-OOP GC stalls prove that a persistent tree only saves memory if downstream caches hold **value-equatable IDs/summaries**, never strong references to past compilation graphs.
2. **Enforce lossless trivia and structural sharing from Day 1, without paying per-token wrapper allocation.** Over 75% of a syntax tree consists of tokens, lists, and trivia. Allocating context-heavy red objects eagerly for every token destroys memory budgets; store compact green slabs with interned common trivia and compute absolute spans lazily during traversal.
3. **Do not hide dynamic/cross-language blind spots behind "green" static claims.** Both Roslyn (additive-only/un-ordered generators) and ReSharper (SQL/NoSQL rename omission, C++ SWEA exclusion, JS/TS suspension, reflection false positives) demonstrate that real-world codebases break pure single-language static assumptions. Every `fLP` query result (dead code, rename safety, affected tests) must explicitly surface **confidence / coverage boundaries** (`static-exact`, `dynamic-observed`, `opaque-boundary`) rather than pretending unanalyzed dynamic edges do not exist.

---

## 6. Verified Primary Source Index

| # | Source | URL |
|---|---|---|
| 1 | Eric Lippert — *Persistence, façades and Roslyn's red-green trees* (2012-06-08) | `https://ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/` |
| 2 | `dotnet/roslyn` — `docs/compilers/Design/Red-Green Trees.md` | `https://github.com/dotnet/roslyn/blob/main/docs/compilers/Design/Red-Green%20Trees.md` |
| 3 | Microsoft Learn — *.NET Compiler Platform SDK concepts and object model* | `https://learn.microsoft.com/en-us/dotnet/csharp/roslyn-sdk/compiler-api-model` |
| 4 | `dotnet/roslyn` — `docs/wiki/Getting-Started-C#-Semantic-Analysis.md` | `https://github.com/dotnet/roslyn/blob/main/docs/wiki/Getting-Started-C%23-Semantic-Analysis.md` |
| 5 | `dotnet/roslyn` — `docs/features/incremental-generators.md` | `https://github.com/dotnet/roslyn/blob/main/docs/features/incremental-generators.md` |
| 6 | `dotnet/roslyn` — `docs/features/incremental-generators.cookbook.md` | `https://github.com/dotnet/roslyn/blob/main/docs/features/incremental-generators.cookbook.md` |
| 7 | `dotnet/roslyn` — `docs/features/source-generators.cookbook.md` | `https://github.com/dotnet/roslyn/blob/main/docs/features/source-generators.cookbook.md` |
| 8 | `dotnet/roslyn` — `docs/wiki/EnC-Supported-Edits.md` | `https://github.com/dotnet/roslyn/blob/main/docs/wiki/EnC-Supported-Edits.md` |
| 9 | Microsoft Learn — *Configure Hot Reload* | `https://learn.microsoft.com/visualstudio/debugger/configure-hot-reload` |
| 10 | Microsoft Learn — *Configure and use Live Unit Testing* | `https://learn.microsoft.com/en-us/visualstudio/test/live-unit-testing` |
| 11 | Microsoft Learn — *Live Unit Testing FAQ* | `https://learn.microsoft.com/en-us/visualstudio/test/live-unit-testing-faq` |
| 12 | Visual Studio Blog — *Live Unit Testing Preview: Better and Faster* | `https://devblogs.microsoft.com/visualstudio/live-unit-testing-preview-better-and-faster/` |
| 13 | Microsoft Learn — *Record code execution history with IntelliTrace* | `https://learn.microsoft.com/en-us/visualstudio/debugger/intellitrace` |
| 14 | Microsoft Learn — *View previous app state using IntelliTrace* | `https://learn.microsoft.com/en-us/visualstudio/debugger/view-previous-app-state-intellitrace` |
| 15 | Microsoft Learn — *View snapshots with IntelliTrace* | `https://learn.microsoft.com/en-us/visualstudio/debugger/intellitrace-historical-debugging` |
| 16 | JetBrains ReSharper SDK — *Daemons* | `https://www.jetbrains.com/help/resharper/sdk/Daemons.html` |
| 17 | JetBrains ReSharper Docs — *Solution-Wide Analysis* | `https://www.jetbrains.com/help/resharper/Code_Analysis__Solution-Wide_Analysis.html` |
| 18 | JetBrains ReSharper Docs — *Code Annotation Attributes* | `https://www.jetbrains.com/help/resharper/Code_Annotation_Attributes.html` |
| 19 | JetBrains ReSharper Docs — *Rename Refactoring* | `https://www.jetbrains.com/help/resharper/Refactorings__Rename.html` |
| 20 | JetBrains ReSharper Docs — *Structural Search and Replace* | `https://www.jetbrains.com/help/resharper/Navigation_and_Search__Structural_Search_and_Replace.html` |
| 21 | JetBrains ReSharper Docs — *Structural Navigation* | `https://www.jetbrains.com/help/resharper/Structural_Navigation.html` |
| 22 | JetBrains ReSharper Docs — *TypeScript Support* (2022.2 suspension notice) | `https://www.jetbrains.com/help/resharper/ReSharper_by_Language_TypeScript.html` |
| 23 | JetBrains .NET Blog — *ReSharper's Out-of-Process Journey* (2025-04-01) | `https://blog.jetbrains.com/dotnet/2025/04/01/resharpers-out-of-process-journey-major-progress-and-next-steps/` |
| 24 | JetBrains .NET Blog — *ReSharper's New Out-of-Process Engine Cuts Startup UI Freezes by 61%* (2025-08-28) | `https://blog.jetbrains.com/dotnet/2025/08/28/resharpers-new-out-of-process-engine-cuts-visual-studio-startup-ui-freezes-by-61/` |
