# Safe Refactoring Engines, Lossless AST Rewriting, Projectional Editing, Bidirectional Lenses, and Typed-Hole Neuro-Symbolic Synthesis (1980s–2026)

**Status:** Primary-Source Architectural Research Report  
**Scope:** Historical, academic, and empirical analysis (1981–2026) grounding Bloodmacs's `Mutator`, `Generator`, `Lens`, `Language Pack`, and `AI-Native` contracts.  
**Related Contracts:**
- [`docs/design/vectors/mutator/CONTRACT.md`](../vectors/mutator/CONTRACT.md)
- [`docs/design/vectors/generator/CONTRACT.md`](../vectors/generator/CONTRACT.md)
- [`docs/design/vectors/lens/CONTRACT.md`](../vectors/lens/CONTRACT.md)
- [`docs/design/vectors/language-pack/CONTRACT.md`](../vectors/language-pack/CONTRACT.md)
- [`docs/design/vectors/ai-native/CONTRACT.md`](../vectors/ai-native/CONTRACT.md)
- [`docs/design/lenses.yaml`](../lenses.yaml)

---

## Executive Summary

Forty-five years of research across four converging disciplines—automated refactoring, lossless syntax representation, projectional/bidirectional editing, and typed-hole program synthesis—yield four hard engineering laws that directly govern the Bloodmacs Editor-DBMS architecture:

1. **Automated Refactoring Fails Without Sound Name-Binding Invariants, Lossless Formatting, and Real Compiler Verification.** From Opdyke (1992) and the Smalltalk Refactoring Browser (1997) through Eclipse JDT and IntelliJ IDEA (2001+), empirical studies prove that even mature IDE refactoring engines silently introduce semantic bugs and overly restrictive preconditions (Daniel et al., 2007; Schäfer et al., 2008, 2010; Soares et al., 2013; Gligoric et al., 2013; Mongiovi et al., 2018). Consequently, developers use automated IDE refactoring tools in roughly **9%–11%** of refactoring sessions (Murphy-Hill et al., 2012). Industrial fleet-scale rewriting only crossed the trust threshold by pairing **Lossless Semantic Trees / Red-Green CSTs** (Lippert/Roslyn 2012; `rowan` 2018+; OpenRewrite/Moderne 2016–2020+) with full compiler type attribution and parse-to-print idempotence.
2. **Pure Projectional Editors Fail Industrial Adoption; Canonical Text + Bidirectional Lenses Win.** From the Cornell Program Synthesizer (1981) and Gandalf (1986) through Intentional Programming (1995) and JetBrains MPS (2004–present), storing programs as proprietary non-textual ASTs breaks developer text-editing muscle memory and destroys line-based `git diff`, pull-request review, and 3-way merge workflows (Berger et al., 2016; Moon et al., 2022–2023). Conversely, **Bidirectional Lens Theory** (Foster et al., POPL 2005 / TOPLAS 2007; Quotient Lenses, ICFP 2008) provides the exact mathematical foundation (`GetPut`, `PutGet`, `PutPut`) for projecting multiple rich, moldable views over one canonical source without abandoning plain text or Git.
3. **Moldable Inspectors Are Transformative Only When Freed from Single-Runtime Isolation.** Glamorous Toolkit and Moldable Development (Gîrba, Chiş, Nierstrasz, 2017–2025) prove that domain-specific visual inspectors collapse program comprehension time, yet remain niche because they are trapped inside a closed Pharo/Smalltalk live-image ecosystem. Decoupling domain-blind, reusable Lenses from language-specific Inspectors solves the adoption barrier.
4. **LLMs Should Fill Compiler-Contextualized Typed Holes, Never Rewrite Whole Files Blindly.** Combining Sketch/CEGIS (Solar-Lezama, 2008), Agda/Idris/GHC Typed Holes (2007–2018), Hazel live hole closures (Omar et al., POPL 2017, 2019), Fill-in-the-Middle pretraining (Bavarian et al., 2022), static hole contextualization (Blinn et al., OOPSLA 2024), and grammar/type-constrained decoding (Outlines 2023; SynCode 2024; XGrammar 2025; Mündler et al., PLDI 2025) cuts compilation errors by **52%–75%** and raises functional correctness by **+20% to +60% relative**—turning probabilistic models into verified hole fillers inside deterministic scaffolds.

---

## 1. Chronological History of Automated Refactoring & Semantic Patching (1990–2026)

### 1.1 Comparative Timeline

| Era / Year | System / Milestone | Primary Authors / Venue | Core Mechanism | Fundamental Limitation / Trade-off |
|---|---|---|---|---|
| **1992** | *Refactoring Object-Oriented Frameworks* | William F. Opdyke (UIUC PhD Thesis, adv. Ralph E. Johnson) | Behavior-preserving restructuring primitives guarded by formal preconditions (C++ prototype) | General semantic preconditions are undecidable; conservative static approximations reject valid edits or miss dynamic aliasing |
| **1997** | **Smalltalk Refactoring Browser** | Don Roberts, John Brant, Ralph E. Johnson (*TAPOS* 3(4), pp. 253–263) | First production IDE refactoring engine operating on Smalltalk ASTs inside a live image | Benefited from Smalltalk's tiny uniform grammar and live reflective image; hard to port directly to statically complex file-based languages |
| **1999** | *Refactoring: Improving the Design of Existing Code* | Martin Fowler (with Kent Beck, John Brant, William Opdyke, Don Roberts; Addison-Wesley) | Popularized code smells, step-by-step refactoring catalog, and test-backed restructuring | Manual catalog mechanics; 2nd ed. (2018) shifted examples from Java to JavaScript |
| **2001+** | **Eclipse JDT (`ASTRewrite`) & IntelliJ IDEA (`PSI`)** | Eclipse / JetBrains teams | Immutable AST + delta `TextEdit` engine (JDT) vs. error-tolerant syntactic-semantic `PSI` + global Stub indices (IntelliJ) | Java's overloading, shadowing, generics, reflection, annotations, and formatting preservation create chronic edge-case bugs |
| **2007–2018** | **Empirical Refactoring-Bug & Trust Audits** | Daniel et al. (ESEC/FSE 2007); Schäfer et al. (OOPSLA 2008, 2010); Murphy-Hill et al. (TSE 2012); Soares et al. (TSE 2013); Gligoric et al. (ECOOP 2013); Mongiovi et al. (TSE 2018) | Automated AST/program generators (`ASTGen`, `JDolly`, `SafeRefactor`) + formal name-lookup inversion (`JRRT`) | Exposed dozens of silent behavioral bugs and overly strong preconditions in Eclipse, NetBeans, and JRRT; developers distrust tools (<11% usage) |
| **2008** | **Coccinelle (`SmPL`)** | Yoann Padioleau, Julia L. Lawall, René Rydhof Hansen, Gilles Muller (EuroSys 2008) | Patch-like Semantic Patch Language with metavariables, control-flow matching, and C isomorphisms | Deeply tailored to Linux kernel C collateral evolutions; not a general polyglot type-checked IDE engine |
| **2012 / 2018+** | **Roslyn Red-Green Trees & `rowan`** | Eric Lippert (Microsoft, 2012); `rust-analyzer` team (2018+) | Immutable position-agnostic lossless Green CST + lazy parent/offset-aware Red facade | Purely syntactic CST layer; requires a separate incremental semantic/type layer (Roslyn SemanticModel, Salsa/HIR) |
| **2013–2014** | **Refaster (Google Error Prone)** | Louis Wasserman (ACM WRT 2013) | Example-based Java templates (`@BeforeTemplate` / `@AfterTemplate`) compiled against `javac` AST + types | Restricted to expression/statement template patterns; tightly coupled to Java/Error Prone |
| **2019** | **Comby** | Rijnard van Tonder, Claire Le Goues (PLDI 2019) | Parser Parser Combinators (PPCs) over balanced delimiters + language-specific string/comment extensions | Polyglot and zero-build-setup, but zero type resolution or cross-file binding awareness |
| **2019–2020** | **Semgrep** (`pfff`/`sgrep` lineage) | Yoann Padioleau (Facebook 2009 -> r2c/Semgrep 2019–2020) | OCaml matching core + Tree-sitter + Generic AST + native-syntax patterns with `$X` metavariables | Built primarily for fast security/lint pattern matching and local autofix; full cross-file semantic refactoring remains secondary |
| **2016–2020+** | **OpenRewrite & Moderne (`LST`)** | Jonathan Schneider (Netflix 2016; Moderne co-founded 2020 with Olga Kundzich) | **Lossless Semantic Tree (LST)**: full compiler type attribution + exact whitespace/comments + parse-to-print idempotence | Requires build/classpath resolution to produce full-fidelity LSTs; heavy upfront parse/indexing cost vs. Tree-sitter |
| **2022–2026** | **ast-grep** | Herrington Darkholme (2022) | Rust + Tree-sitter incremental CST structural search, YAML lint rules, and rewriting (`$A`, `$$$`) | Blazing fast and polyglot, but strictly syntactic (no type-checker or binding resolution) |

---

### 1.2 Academic Genesis: Opdyke (1992) and the Smalltalk Refactoring Browser (1997)

Automated refactoring began as a formal study of behavior-preserving transformations in object-oriented hierarchies. In his 1992 Ph.D. dissertation at the University of Illinois at Urbana-Champaign—*Refactoring Object-Oriented Frameworks* (advised by Ralph E. Johnson)—**William F. Opdyke** formalized refactoring as a sequence of low-level structural transformations (such as creating an abstract superclass, pulling up/pushing down members, and decomposing aggregations), each paired with explicit **preconditions** intended to guarantee that external observable program behavior remains invariant. Opdyke recognized immediately that exact behavioral equivalence is undecidable in general; his C++ prototype therefore relied on conservative static invariants (such as exclusive component ownership and class invariants) to keep automation tractable.

Five years later, **Don Roberts, John Brant, and Ralph E. Johnson** published *"A Refactoring Tool for Smalltalk"* in *Theory and Practice of Object Systems* (*TAPOS*, Vol. 3, No. 4, pp. 253–263, 1997), introducing the **Smalltalk Refactoring Browser**—the first real, production-grade IDE refactoring engine. Its success was not accidental; Smalltalk provided three structural advantages rarely replicated since:
- **Minimal, uniform syntax:** Smalltalk's entire grammar fits on a postcard, making AST rewriting, parse-tree matching, and code regeneration drastically simpler than in C++ or Java.
- **Live, unified image:** Classes, methods, symbol references, and inheritance graphs already lived in a single queryable in-memory object graph rather than scattered across uncompiled text files and opaque build scripts.
- **Dynamic message dispatch without static overloading:** While dynamic typing prevented full static call-graph certainty (requiring conservative symbol/selector checks), Smalltalk avoided static overload resolution, access-modifier shadowing webs, and complex template/generic type inference.

In June 1999, **Martin Fowler**—with direct contributions from **Kent Beck, John Brant, William Opdyke, and Don Roberts**—published *Refactoring: Improving the Design of Existing Code* (Addison-Wesley; 2nd ed., 2018), turning refactoring into mainstream software engineering practice by pairing a catalog of named structural transformations with "code smells" and automated unit tests as a behavioral safety net.

### 1.3 Why Safe Java Refactoring Is Hard: Eclipse JDT, IntelliJ PSI, and Lossless CSTs

When refactoring engines moved from Smalltalk to enterprise Java in **Eclipse JDT** and **IntelliJ IDEA** (both emerging around 2001), engineering difficulty jumped by an order of magnitude:

- **Eclipse JDT (`ASTRewrite`)** modeled compilation units as compiler-grade immutable ASTs linked to binding resolvers (`ITypeBinding`, `IMethodBinding`). To preserve developer comments, indentation, and formatting outside modified subtrees, JDT introduced **`ASTRewrite`**, which records declarative rewrite operations over an immutable AST and compiles them into minimal character-range `TextEdit` deltas applied to the source buffer.
- **IntelliJ IDEA (`PSI` — Program Structure Interface)** pioneered an error-tolerant, continuously re-parsed syntactic-semantic tree (`PsiFile` / `PsiElement`) fused with explicit cross-file **`PsiReference`** links and persistent `FileBasedIndex` / Stub indices. Because PSI parses broken code mid-keystroke and resolves symbols lazily across indexed stubs, it enabled rapid interactive refactorings and multi-language injection.

Despite immense investment, safe Java refactoring proved extraordinarily fragile due to six language-level hazards:
1. **Method overloading and implicit conversions:** Renaming or changing parameter types can silently redirect an existing call site to a different overloaded method without producing a compile error.
2. **Lexical shadowing and visibility capture:** Moving or renaming a field, nested class, or local variable can silently change which declaration an unqualified identifier binds to across inheritance hierarchies, inner classes, and package-private boundaries.
3. **Dynamic dispatch and overriding:** Pulling up, pushing down, or renaming methods can inadvertently create or sever an `@Override` relationship in a subclass or interface hierarchy.
4. **Reflection, annotations, and external string contracts:** `Class.forName`, Spring/JPA `@Table` / `@Column` / JPQL strings, serialization names, and XML/YAML configs break invisibly when Java symbols change.
5. **Generics, type erasure, and bridge methods:** Raw types, wildcard capture, and erased signatures violate naive syntactic type-equality checks.
6. **Trivia (comments and whitespace) preservation:** Standard compiler ASTs discard comments, blank lines, and token spacing; rewriting from a lossy AST destroys formatting and pollutes version-control diffs.

To solve the formatting/immutability/incremental-parsing deadlock cleanly, **Eric Lippert** and the Microsoft **Roslyn** team documented the **Red-Green Tree** architecture in June 2012 (*"Persistence, façades and Roslyn's red-green trees"*):
- **Green Tree:** Immutable, bottom-up, position-agnostic lossless Concrete Syntax Tree (CST) storing token kinds, widths, and trivia (whitespace/comments) with structural sharing across keystroke edits.
- **Red Tree:** Lazy, top-down facade computed on demand that exposes parent pointers and absolute character offsets by summing preceding green widths.

This exact pattern was later generalized into **`rowan`** for **`rust-analyzer`** (2018+), establishing the lossless persistent CST as the gold standard for modern IDE frontends.

### 1.4 Empirical Proof of Silent Refactoring Bugs & Developer Distrust (2007–2018)

Academic testing campaigns between 2007 and 2018 shattered the assumption that mature IDE refactoring engines preserve program semantics:

- **Daniel, Dig, Garcia, and Marinov (ESEC/FSE 2007)**—*"Automated Testing of Refactoring Engines"* ([DOI: 10.1145/1287620.1287652](https://doi.org/10.1145/1287620.1287652))—built `ASTGen` to systematically generate structurally complex Java AST inputs, uncovering **21 previously unknown bugs in Eclipse** and **24 new bugs in NetBeans**, including transformations that silently altered runtime behavior while still compiling cleanly.
- **Schäfer, Ekman, and de Moor (OOPSLA 2008)**—*"Sound and Extensible Renaming for Java"* ([DOI: 10.1145/1449764.1449786](https://doi.org/10.1145/1449764.1449786))—and **Schäfer and de Moor (OOPSLA 2010)**—*"Specifying and Implementing Refactorings"* ([DOI: 10.1145/1869459.1869485](https://doi.org/10.1145/1869459.1869485))—diagnosed the root architectural cause: mainstream engines hardcode ad-hoc imperative precondition checks that inevitably miss corner cases of Java's name-lookup rules. By formalizing every identifier binding as a preserved **dependency** (inverting name-lookup rules) and decomposing complex transformations into verified **micro-refactorings** over temporary language extensions (implemented in **JRRT** on JastAdd), they demonstrated dramatically higher soundness while exposing silent binding-capture bugs in Eclipse.
- **Murphy-Hill, Parnin, and Black (IEEE TSE 2012; extended from ICSE 2009)**—*"How We Refactor, and How We Know It"* ([DOI: 10.1109/TSE.2011.41](https://doi.org/10.1109/TSE.2011.41))—analyzed telemetry from over 39,000 developers and 240,000 tool-assisted refactorings. They discovered that developers used automated refactoring tools in only **11%** of refactoring instances in Eclipse and **9%** in Mylyn. Developers predominantly perform frequent, small **"floss refactoring"** interleaved with feature coding—not isolated "root canal" sessions—and distrust opaque black-box engines that silently mangle code or impose heavy modal wizards.
- **Soares, Gheyi, and Massoni (IEEE TSE 2013)**—*"Automated Behavioral Testing of Refactoring Engines"* ([DOI: 10.1109/TSE.2012.19](https://doi.org/10.1109/TSE.2012.19))—combined bounded Java program generation (`JDolly`) with an automated differential test-suite oracle (`SafeRefactor`) to catch silent behavioral regressions across Eclipse, NetBeans, and JRRT.
- **Gligoric, Behrang, Li, Overbey, Hafiz, and Marinov (ECOOP 2013)**—*"Systematic Testing of Refactoring Engines on Real Software Projects"* ([DOI: 10.1007/978-3-642-39038-8_27](https://doi.org/10.1007/978-3-642-39038-8_27))—applied refactoring engines exhaustively across real open-source Java and C repositories, exposing dozens of overlooked real-world engine failures (including 77 new Eclipse Java/extension bugs across related runs).
- **Mongiovi, Gheyi, Soares, Ribeiro, Borba, and Teixeira (IEEE TSE 2018)**—*"Detecting Overly Strong Preconditions in Refactoring Engines"* (Vol. 44, No. 5, pp. 429–452)—exposed the flip side of ad-hoc preconditions: across 154,000+ generated programs, they uncovered **30 overly strong preconditions** (15 in Eclipse, 15 in JRRT) that falsely rejected completely valid, behavior-preserving refactorings.

### 1.5 Semantic Patching, Fleet-Scale Lossless Semantic Trees, and Structural Rewriters (2008–2026)

Parallel to IDE refactoring engines, large-scale codebase evolution drove a spectrum of programmatic rewriting tools trading off **semantic precision** against **polyglot setup cost**:

1. **Coccinelle & SmPL (EuroSys 2008):** **Yoann Padioleau, Julia L. Lawall, René Rydhof Hansen, and Gilles Muller** published *"Documenting and Automating Collateral Evolutions in Linux Device Drivers"* ([DOI: 10.1145/1352592.1352618](https://doi.org/10.1145/1352592.1352618)). When Linux kernel APIs change, thousands of device drivers require cascading **"collateral evolutions."** Coccinelle introduced **SmPL (Semantic Patch Language)**—a unified-diff-like DSL augmented with typed metavariables, control-flow (`...`) paths, and C syntactic isomorphisms—automating **70%–100%** of driver migrations across historical kernel trees and entering upstream Linux (`make coccicheck`).
2. **Refaster (Google, ACM WRT 2013):** **Louis Wasserman** (*"Scalable, Example-Based Refactorings with Refaster"*) eliminated custom AST-visitor boilerplate inside Google's Error Prone / `javac` pipeline by letting engineers write ordinary compilable Java `@BeforeTemplate` and `@AfterTemplate` methods. Because templates are compiled by `javac`, replacements respect exact Java types, generics, and scoping at Google monorepo scale.
3. **OpenRewrite & Moderne (2016–2020+):** Created by **Jonathan Schneider** at Netflix in 2016 and scaled via **Moderne** (co-founded in 2020 with Olga Kundzich), OpenRewrite introduced the **Lossless Semantic Tree (LST)**—an immutable tree generated during compilation that preserves three invariants simultaneously:
   - **Full compiler-grade type attribution** (direct and transitive dependencies, resolved method/field types),
   - **Character-exact formatting fidelity** (whitespace, indentation, newlines, comments), and
   - **Parse-to-print idempotence** (printing an unmodified LST reproduces the exact original source byte-for-byte).  
   OpenRewrite recipes traverse LSTs as deterministic visitors (and also ingest Refaster templates), while Moderne indexes serialized LSTs into a multi-repository "code lake" for fleet-wide migrations, vulnerability remediation, and grounded AI refactoring.
4. **Structural Search/Replace Spectrum—Comby (2019), Semgrep (2019–2020), and ast-grep (2022):**
   - **Comby** (**Rijnard van Tonder & Claire Le Goues**, PLDI 2019, *"Lightweight Multi-Language Syntax Transformation with Parser Parser Combinators"*, [DOI: 10.1145/3314221.3314589](https://doi.org/10.1145/3314221.3314589)) bypasses full language parsers altogether by generating pattern-specific parsers over balanced context-free delimiters (`()`, `[]`, `{}`) plus modular string/comment extensions.
   - **Semgrep** evolved directly from Coccinelle's lineage: **Yoann Padioleau** built `pfff`/`sgrep` at Facebook (2009) for PHP, then joined **r2c** (2019, later Semgrep, Inc.) to fuse an OCaml semantic matching core with **Tree-sitter** and a **Generic AST** for fast polyglot security rules and local autofixes.
   - **ast-grep** (**Herrington Darkholme**, 2022) pairs **Rust** parallelism with **Tree-sitter** CST parsing and metavariables (`$A`, `$$$`) for blazing-fast syntactic search, linting, and codemods.

**Core Trade-Off Summary:** Syntactic tools (`Comby`, `ast-grep`, base `Semgrep`) require zero build-system warmup and scale across 30+ languages instantly, but **cannot distinguish shadowed identifiers, overloaded methods, or aliased types**—making them unsafe as sole refactoring engines. Full semantic engines (`OpenRewrite LST`, `Refaster`, `JDT`/`PSI`) achieve type-safe precision, but pay higher build/classpath indexing costs and still miss **cross-system runtime contracts** (SQL schemas, Kafka topics, HTTP endpoints) unless joined with external system inspectors.

---

## 2. Chronological History of Projectional Editing, Moldable Tools & Bidirectional Lenses (1981–2026)

### 2.1 Early Syntax-Directed Editors: Cornell Program Synthesizer (1981) and Gandalf (1986)

The dream of editing programs as live structured trees rather than character streams is over forty years old:

- **The Cornell Program Synthesizer** (**Tim Teitelbaum & Thomas Reps**, *"The Cornell Program Synthesizer: A Syntax-Directed Programming Environment"*, *Communications of the ACM*, Vol. 24, No. 9, pp. 563–573, September 1981, [DOI: 10.1145/358746.358755](https://doi.org/10.1145/358746.358755)) opened with the famous manifesto: *"Programs are not text; they are hierarchical compositions of computational structures."* Developers constructed PL/CS programs top-down by inserting structural templates with syntactic placeholders, making syntax errors impossible and unifying editing with incremental diagnostic interpretation. Teitelbaum and Reps later generalized this into **The Synthesizer Generator** using attribute grammars.
- **Gandalf** (**A. Nico Habermann & David Notkin**, *"Gandalf: Software Development Environments"*, *IEEE Transactions on Software Engineering*, Vol. SE-12, No. 12, pp. 1117–1127, December 1986) at CMU extended syntax-directed environment generation beyond single-file AST editing to integrate version control, module interfaces, and multi-developer system composition.

**Why First-Generation Structure Editors Failed Users:**
Both Cornell and Gandalf proved deeply frustrating in daily programming practice because they **broke linear text muscle memory**:
- **Rigid top-down ("outside-in") editing:** Transforming `a + b` into `(a + b) * c` or splitting an `if` block required cumbersome tree-restructuring commands rather than typing three characters.
- **Cursor and selection impedance mismatch:** Programmers routinely select across AST boundaries (e.g., an operator plus one operand, or the tail of one statement and head of another). Tree-only cursors forbade cross-boundary selections.
- **Broken ecosystem interoperability:** External Unix tools (`grep`, `sed`, `diff`, `patch`, compilers, VCS) operated on flat text files.

### 2.2 Twenty Years of Modern Projectional Editing: Intentional Programming (1995) and JetBrains MPS (2004–Present)

- **Intentional Programming (IP):** In September 1995, **Charles Simonyi** published Microsoft Research Technical Report **MSR-TR-95-52**, *"The Death of Computer Languages, the Birth of Intentional Programming"*, arguing that coupling domain logic to rigid text grammars causes software obsolescence. IP stored programs as extensible graphs of domain **"intentions"** rendered through pluggable projections (Simonyi later spun out Intentional Software in 2002; Microsoft acquired it in 2017).
- **JetBrains MPS & Language-Oriented Programming (LOP):** In 2004, **Sergey Dmitriev** (co-founder of JetBrains) published *"Language Oriented Programming: The Next Programming Paradigm"*, introducing **JetBrains MPS (Meta Programming System)** (open-source 1.0 in 2009). MPS stores programs as AST models serialized to XML and projects them through multi-aspect language definitions (Structure, Editor, Constraints, Typesystem, Generator), enabling ambiguity-free composition of text, tables, math formulas, and state-machine diagrams (proven in industrial systems such as `mbeddr` for embedded C and JetBrains YouTrack).

**Empirical Lessons from 20 Years of MPS:**
1. **Controlled Editing Usability (Berger, Völter, Jensen, Dangprasert, & Siegmund, FSE 2016):** *"Efficiency of Projectional Editing: A Controlled Experiment"* ([DOI: 10.1145/2950290.2950315](https://doi.org/10.1145/2950290.2950315)) evaluated 19 participants comparing MPS against parser-based text editing. Projectional editing matched text speed on basic tasks and reduced syntax errors, **but imposed a steep operational-complexity and AST mental-model barrier** on complex restructuring tasks.
2. **The `git diff` / VCS Wall:** Because MPS persists ASTs as XML with node UUIDs rather than canonical source text, standard `git diff`, terminal patches, GitHub/GitLab pull-request diffs, and text-based 3-way merges break completely (producing unreadable XML noise, structural merge conflicts, or UUID reference corruption). Teams are forced into vendor-locked, workbench-internal diff/merge viewers.
3. **Bridging Text and Structure (`tylr`, TyDe 2022–2023):** **David Moon, Andrew Blinn, and Cyrus Omar** (*"tylr: A Tiny Tile-Based Structure Editor"*, University of Michigan) introduced a three-tier **terms / tiles / shards** model that disassembles AST terms into linear token tiles when a selection crosses term boundaries and opportunistically reassembles them afterward. In controlled user studies, participants completed restructuring tasks **significantly faster in `tylr` than in JetBrains MPS**, confirming that **linear text affordances are a non-negotiable ergonomic requirement**.

### 2.3 Bidirectional Lenses: Formal Theory (2005–2011)

While projectional editors struggled by abandoning text, programming-language theorists solved the multi-view synchronization problem mathematically under the banner of **Bidirectional Transformations (`bx`) / Lenses**.

In their landmark paper *"Combinators for Bi-Directional Tree Transformations: A Linguistic Approach to the View Update Problem"* (**POPL 2005**; expanded journal version in *ACM TOPLAS*, Vol. 29, No. 3, Article 17, **2007**, [DOI: 10.1145/1232420.1232424](https://doi.org/10.1145/1232420.1232424)), **J. Nathan Foster, Michael B. Greenwald, Jonathan T. Moore, Benjamin C. Pierce, and Alan Schmitt** formalized an asymmetric **lens** $l : C \Longleftrightarrow A$ between a concrete canonical source $C$ and an abstract view $A$ as a pair of functions:
- $\text{get}_l : C \to A$ (projects the view from the canonical source), and
- $\text{put}_l : A \times C \to C$ (propagates an edited view back into the original canonical source, preserving source details hidden from the view).

A lens is **well-behaved** if and only if it satisfies two round-trip laws:

1. **GetPut (Source Stability / No Spurious Mutation):**
   $$\text{put}_l(\text{get}_l(c),\, c) = c$$
   Projecting a view from canonical state $c$ and putting that unmodified view back MUST leave $c$ byte-for-byte identical (zero formatting churn, zero lost comments/metadata).
2. **PutGet (View Consistency / Exact Edit Fidelity):**
   $$\text{get}_l(\text{put}_l(a,\, c)) = a$$
   Putting an updated view $a$ into $c$ and re-projecting MUST yield back the exact view $a$ the user authored (zero silent dropped edits).
3. **PutPut (History Independence / "Very Well-Behaved", optional):**
   $$\text{put}_l(a',\, \text{put}_l(a,\, c)) = \text{put}_l(a',\, c)$$
   Two consecutive puts collapse to the second put alone (the authors explicitly note that practical combinators such as list `map` often relax `PutPut` to preserve key-associated hidden state across deletions/reinsertions).

Three crucial extensions directly inform Bloodmacs's architecture:
- **Boomerang — Resourceful String Lenses (Bohannon, Foster, Pierce, Pilkiewicz, & Schmitt, POPL 2008, [DOI: 10.1145/1328897.1328487](https://doi.org/10.1145/1328897.1328487)):** Introduced dictionary/key-matched lenses so reordered records or lines retain their hidden concrete state (comments, formatting, unprojected fields) by **logical item identity** rather than fragile positional index.
- **Quotient Lenses (Foster, Pilkiewicz, & Pierce, ICFP 2008, [DOI: 10.1145/1411203.1411257](https://doi.org/10.1145/1411203.1411257)):** Relaxed strict equality in `GetPut`/`PutGet` to equivalence relations $\sim_C$ and $\sim_A$, formally capturing canonicalization (e.g., insignificant whitespace normalization or canonical key ordering) while preserving semantic equivalence.
- **Symmetric Lenses (Hofmann, Pierce, & Wagner, POPL 2011, [DOI: 10.1145/1925844.1926428](https://doi.org/10.1145/1925844.1926428)):** Generalized asymmetric source/view pairs to peer-to-peer synchronization mediated by a complement state, modeling cases where two projections each hold information absent from the other (e.g., a visual diagram canvas holding `(x, y)` coordinates alongside a relational schema holding SQL constraints).

### 2.4 Glamorous Toolkit & Moldable Development (2017–2025)

Pioneered by **Tudor Gîrba**, **Andrei Chiş** (co-founders of **feenk**), and **Oscar Nierstrasz** (University of Bern; formalized in *"Moldable Development Patterns"*, EuroPLoP 2024–2025), **Moldable Development** and its flagship environment **Glamorous Toolkit (GT)** challenge the static, one-size-fits-all IDE:

- **What Works Brilliantly:** Developers spend the majority of their time answering domain-specific comprehension questions about running systems, logs, ASTs, and data models. In GT, every object exposes cheap, custom contextual inspector views (trees, graphs, timelines, treemaps, live examples via **Example-Driven Development**) that compose in an interactive chain, turning opaque legacy systems into explainable models.
- **Why Adoption Remains Niche:** GT is built atop **Pharo Smalltalk**, inheriting Smalltalk's closed live-image ecosystem. Mainstream enterprise teams working in Java, Go, TypeScript, Rust, Python, PostgreSQL, and Kubernetes face severe ecosystem friction: alien image-based workflows (even with Tonel Git file-out), scarce mainstream SDKs, and high meta-programming overhead because developers must author bespoke Smalltalk views instead of composing reusable domain-blind Lenses over standardized data contracts.

---

## 3. Chronological History of Typed Holes, Live Hole Evaluation & LLM Neuro-Symbolic Synthesis (2007–2026)

### 3.1 From Proof Assistants to Mainstream Compilers: Agda, Sketch, Idris, and GHC (2007–2018)

| Year | Milestone / System | Primary Authors / Venue | Breakthrough |
|---|---|---|---|
| **2007** | **Agda 2 Interaction Points** | Ulf Norell (PhD Dissertation, Chalmers University of Technology, *Towards a Practical Programming Language Based on Dependent Type Theory*) | Formalized typed holes (`?`, `{! ... !}`) as unsolved **metavariables** inside an interactive Emacs loop: query expected goal type, inspect local context, case-split, and normalize inside holes |
| **2008** | **SKETCH & CEGIS** | Armando Solar-Lezama (PhD Dissertation, UC Berkeley, adv. Rastislav Bodík; continued at MIT CSAIL, *Program Synthesis by Sketching*) | Programmer writes a high-level structural **sketch** containing unknown holes; **CEGIS** (Counterexample-Guided Inductive Synthesis) iterates between a SAT/SMT synthesizer and a bounded verifier to fill holes provably |
| **2013** | **Idris** (*Type-Driven Development*) | Edwin Brady (*Journal of Functional Programming*, 2013; *Type-Driven Development with Idris*, 2017) | Brought hole-driven interactive editing, case splitting, and type-directed proof search from theorem provers into general-purpose compiled programming |
| **2014** | **GHC 7.8 Typed Holes** | Mitchell Rosen, Austin Seipp, Simon Peyton Jones, Thijs Alkemade, Sean Leather (GHC 7.8) | Brought `_` / `_name` typed holes to mainstream Haskell: compiler emits exact expected hole type and relevant in-scope bindings |
| **2018** | **GHC 8.6 Valid Hole Fits** | Matthías Páll Gissurarson (*Suggesting Valid Hole Fits for Typed-Holes*, Haskell Symposium 2018) | Type-checked automatic search over in-scope bindings plus **refinement hole fits** (`f _`) guaranteed to type-check when substituted |

### 3.2 Evaluating Incomplete Programs: Hazelnut & Hazel (2017–2019)

Even with Agda, Idris, and GHC typed holes, a fatal limitation persisted: **a program containing a hole could not run.** Programmers had to resolve every missing expression and type error before testing or inspecting intermediate runtime values.

**Cyrus Omar** and collaborators solved this in two foundational POPL papers powering **Hazel** (`hazel.org`):
1. **Hazelnut (POPL 2017):** **Cyrus Omar, Ian Voysey, Michael Hilton, Jonathan Aldrich, and Matthew A. Hammer**, *"Hazelnut: A Bidirectionally Typed Structure Editor Calculus"* ([DOI: 10.1145/3009837.3009900](https://doi.org/10.1145/3009837.3009900)), mechanized in Agda. Hazelnut extends a bidirectionally typed calculus with empty holes and **non-empty holes** that automatically wrap type-inconsistent terms, guaranteeing that *every* intermediate edit state remains well-typed without forcing rigid top-down authoring.
2. **Hazel Live Hole Closures (POPL 2019):** **Cyrus Omar, Ian Voysey, Ravi Chugh, and Matthew A. Hammer**, *"Live Functional Programming with Typed Holes"* ([DOI: 10.1145/3290327](https://doi.org/10.1145/3290327)), defined a dynamic operational semantics that **evaluates incomplete programs around and through holes**. When evaluation encounters a hole, it does not crash; it suspends only the hole into a **hole closure** capturing the live local runtime environment at that execution point, while independent branches continue evaluating. Developers inspect live concrete values *inside* unfinished holes—turning holes into active probes.

### 3.3 Neuro-Symbolic Convergence: FIM, Constrained Decoding & Typed-Hole LLMs (2022–2026)

Between 2022 and 2026, four independent breakthroughs merged classical typed-hole / sketching theory with Large Language Models:

1. **Fill-in-the-Middle (FIM) Pretraining (2022):** **Mohammad Bavarian, Heewoo Jun, Nikolas Tezak, John Schulman, Christine McLeavey, Jerry Tworek, and Mark Chen** (OpenAI, *"Efficient Training of Language Models to Fill in the Middle"*, [arXiv:2207.14255](https://arxiv.org/abs/2207.14255)) proved that rearranging training documents into `[Prefix][Suffix]<FIM_MIDDLE>[Middle]` teaches decoder-only LLMs native infilling without degrading left-to-right capability—providing the neural substrate for hole filling.
2. **Grammar- & Structured-Constrained Decoding (2023–2025):**
   - **LMQL** (**Luca Beurer-Kellner, Marc Fischer, Martin Vechev**, ETH Zurich, PLDI 2023, *"Prompting Is Programming: A Query Language for Large Language Models"*) and **Guidance** (Microsoft Research, 2023; interleaved control flow + regex/JSON constraints + token healing) established constraint-enforced LLM programming.
   - **Outlines** (**Brandon T. Willard & Rémi Louf**, [arXiv:2307.09702](https://arxiv.org/abs/2307.09702), 2023, *"Efficient Guided Generation for Large Language Models"*) indexed LLM vocabularies against Finite-State Machines (FSMs) for low-overhead logit masking.
   - **SynCode** (**Shubham Ugare, Tarun Suresh, Hangoo Kang, Sasa Misailovic, Gagandeep Singh**, UIUC, [arXiv:2403.01632](https://arxiv.org/abs/2403.01632), 2024 / *TMLR* 2025, *"SynCode: LLM Generation with Grammar Augmentation"*) combined an offline DFA mask store with incremental Context-Free Grammar (CFG) parsing to eliminate syntax errors across JSON, Python, Go, and SQL.
   - **XGrammar** (**Yixin Dong, Charlie F. Ruan, Yaxing Cai, Ruihang Lai, Ziyi Xu, Yilong Zhao, Tianqi Chen**, [arXiv:2411.15100](https://arxiv.org/abs/2411.15100), Nov 2024 / **MLSys 2025**, *"XGrammar: Flexible and Efficient Structured Generation Engine"*) split vocabularies into cached context-independent tokens and runtime context-dependent tokens over a persistent Pushdown Automaton (PDA) stack overlapped with GPU execution, achieving up to **100x speedup** and near-zero decoding overhead.
3. **Static Typed-Hole Contextualization for LLMs (OOPSLA 2024):** **Andrew Blinn, Xiang Li, June Hyung Kim, and Cyrus Omar** (University of Michigan, *"Statically Contextualizing Large Language Models with Typed Holes"*, *PACMPL* Vol. 8, OOPSLA2, [arXiv:2409.00921](https://arxiv.org/abs/2409.00921)) demonstrated *"AIs need IDEs, too!"* Integrating LLMs with the Hazel and TypeScript language servers, the editor extracts the hole's exact expected type, local typing context, and distant repository type definitions—even when surrounding code contains intermediate errors—and iteratively refines completions via compiler diagnostics. Evaluated on contamination-free **MVUBench**, typed-hole contextualization significantly outperformed raw lexical-window prompting at a fraction of the token budget.
4. **Type-Constrained Decoding (PLDI 2025) & Meta-Analysis Hole Filling (POPL 2026):** **Niels Mündler, Jingxuan He, Hao Wang, Koushik Sen, Dawn Song, and Martin Vechev** (ETH Zurich & UC Berkeley, *"Type-Constrained Code Generation with Language Models"*, *PACMPL* / **PLDI 2025**, [arXiv:2504.09246](https://arxiv.org/abs/2504.09246)) observed that syntax accounts for only a small fraction of LLM compilation failures; the majority are **type errors**. By integrating **type-checking prefix automata** and **inhabitable-type search** directly into TypeScript token decoding across 2B–34B models (Gemma 2, DeepSeek Coder 33B, CodeLlama 34B, Qwen2.5 32B):
   - **Compilation errors dropped by 75.3% on HumanEval and 52.1% on MBPP** (minimum reduction across all models: 54.8% HumanEval, 27.3% MBPP).
   - **Functional correctness** jumped relatively by **+19.9% to +40.8%** on HumanEval and **+32.8% to +59.5%** on MBPP over vanilla decoding across evaluated model families (with overall synthesis/translation gains of +3.5%–5.5% over stronger baselines).
   - **Program repair** of non-compiling code improved by an average **+37% relative**, at a median decoding overhead of 39.1%–52.1%.  
   Continuing this convergence into 2026, formal synthesis work such as **Lee et al. (POPL 2026)** (*"Inductive Program Synthesis by Meta-Analysis-Guided Hole Filling"*) further unifies top-down program sketches with guided hole-filling search.

---

## 4. Direct Architectural Synthesis for Bloodmacs (`Mutator`, `Generator`, `Lens`, `Language Pack`, `AI-Native`)

The 45-year evidence base above validates Bloodmacs's exact architectural boundaries and dictates three non-negotiable design mandates.

### 4.1 Mandate 1: Reject the MPS / Pharo Trap — Canonical Text + Lossless CST/LST + Bidirectional Lenses over Shared DBMS Tables

Bloodmacs MUST **never** build a closed projectional-only editor (JetBrains MPS / Intentional Programming trap) and MUST **never** couple custom visual inspectors to a single language image (Pharo / Glamorous Toolkit trap). Instead, Bloodmacs combines **canonical text on disk**, **lossless persistent CST/LST overlays in RAM**, and **Bidirectional Lens Laws** over the `Supervisor`'s shared in-memory DBMS:

| Historical Failure Mode | Formal / Empirical Lesson | Exact Bloodmacs Architectural Realization |
|---|---|---|
| **MPS XML AST breaks `git diff` & text muscle memory** (Berger et al., FSE 2016; Moon et al., TyDe 2022–2023) | Plain text files remain the universal VCS, PR, and compiler interchange format; developers require fluid linear text editing | Disk files stay 100% canonical UTF-8 source text. The `code` Lens (`lenses.yaml`) edits text directly while Language Packs maintain lossless CST/LST facts in the `Supervisor` DBMS over both disk and unsaved `ram://` forks (`Language Pack CAP-02`). |
| **Lossy AST round-trips mangle comments & formatting** (Lippert 2012; OpenRewrite LST) | Only lossless CST/LST (`GetPut` on formatting) yields clean minimal diffs | Untouched regions obey **GetPut** ($\text{put}(\text{get}(c), c) = c$): parsing and re-emitting without edits produces `0` diff bytes; modified spans emit minimal delta edits (Roslyn/OpenRewrite style) obeying **Quotient Lens** canonicalization (`Foster et al., ICFP 2008`). |
| **Multi-view drift & silent mutation** (Foster et al., TOPLAS 2007; Bohannon et al., POPL 2008) | Views must track items by **logical identity** (resourceful dictionary lenses) and obey `GetPut`/`PutGet` strictly | Every `Lens` (`Lens CAP-03`, `CAP-04`, `INV-01`, `INV-02`) maps focus by logical identity (PK, symbol key, JSON pointer, node ID) and writes edits strictly into **Clojure-style persistent immutable RAM forks** (`0` silent upstream writes). |
| **Undefined `put` after structural restructuring** (Symmetric vs. Asymmetric Lenses) | Once a view edit leaves the domain of `put`, `PutGet` breaks and round-tripping to the source is mathematically invalid | `Lens CAP-05` & `INV-04` encode this exact mathematical boundary: forks preserving origin identity stay **Mutator-compatible** (`Apply via Mutator` enabled); forks that diverge structurally (e.g., turning table rows into a freeform `whiteboard` canvas) automatically transition to **`Local Fork Only`** with direct Mutator apply disabled. |
| **Pharo/GT single-runtime isolation** (Gîrba / Nierstrasz 2017–2025) | Moldable views succeed when decoupled from the host language runtime | `lenses.yaml` defines **domain-blind reusable Lenses** (`json`, `yaml`, `edn`, `table`, `card`, `tree`, `miller`, `treemap`, `graph`, `chart`, `pie`, `analytics`, `timeline`, `stream`, `hex`, `diff`, `code`, `flamegraph`, `document`, `whiteboard`) bound via schema-checked `meta.lens_bindings` across *every* Inspector and Language Pack (`Language Pack INV-08`). |

```text
  Canonical Source (Git Text Files / PostgreSQL / Kafka / Live Process)
         │                                            ▲
         │ Inspector / Language Pack (RO)             │ Explicit Confirmed Mutator (RW)
         │ get: Canonical -> Typed DBMS Tables        │ put: Verified Fork Delta -> Upstream
         ▼                                            │ (Optimistic Hash + Dry-Run + Rollback)
  ┌───────────────────────────────────────────────────┴───────────────────────┐
  │ Supervisor In-Memory DBMS (Typed Facts, Lossless CST/LST, meta.stats)     │
  └──────────────────────┬────────────────────────────────▲───────────────────┘
                         │ Lens.get (O(viewport) stream)  │ Lens.put -> Persistent RAM Fork
                         ▼                                │ (GetPut / PutGet preserved -> Mutator-ready;
         Reusable Lenses (code, table, graph, diff,       │  PutGet broken -> Local Fork Only [INV-04])
                          flamegraph, analytics, whiteboard)
```

### 4.2 Mandate 2: Solve the Schäfer / de Moor / Murphy-Hill Refactoring Trust Crisis (`Mutator` + `Language Pack CAP-05`)

Empirical data shows developers reject automated refactoring tools **~90% of the time** (Murphy-Hill et al., TSE 2012) because black-box engines silently corrupt bindings (Daniel 2007; Schäfer 2008, 2010; Gligoric 2013), over-reject valid edits (Mongiovi 2018), ignore external DB/API string contracts, and clobber dirty buffers. Bloodmacs closes every one of those failure modes with a **four-layer defense-in-depth pipeline** wired directly into `Mutator` (`CAP-01..07`, `INV-01..06`) and `Language Pack` (`CAP-03`, `CAP-04`, `CAP-05`, `INV-02`, `INV-04`):

1. **Layer 1 — Lossless CST/LST + Lexer-Safe Rewriting:** Structural edits operate on lossless trees (preserving trivia/comments/indentation) rather than raw regex, guaranteeing byte-exact preservation of untouched code (`GetPut`).
2. **Layer 2 — Honest Uncertainty & Zero Silent False Zeroes (`Language Pack CAP-03`, `INV-02`):** Every symbol reference and call edge carries an explicit `confidence` tag (`exact`, `structural`, `runtime_observed`, `unresolved_dynamic`). When reflection, unexpanded macros, `cgo`, or dynamic SQL strings exist, Bloodmacs **refuses to report a deceptive `0 references`**. Instead, `safe delete` / `rename` surfaces exact `blocking_items` URIs and downstream risk so neither human nor AI operates on false certainty.
3. **Layer 3 — Cross-Schema & External-Contract Guard (`Language Pack CAP-04`, `CAP-05`, `INV-04`):** Because `Language Pack` publishes normalized external reference hints (`sql`/`table`, `broker_topic`, `http_route`, `config_key`) into the `Supervisor` DBMS—joined cleanly against sibling `postgresql`, `kafka`, and `openapi-rest` Inspectors—renaming a JPA `@Column` field or Go struct JSON tag does **not** silently break database tables or API consumers. The Mutator emits an explicit `cross_schema_migration_required` guard unless the user opts into a coordinated cross-domain migration.
4. **Layer 4 — Compiler-in-RAM Verification + Transactional Mutator Commit (`Mutator CAP-02..05`, `INV-01..05`):**
   - Multi-file refactors execute first inside an **isolated persistent RAM fork** that merges unsaved `Lens` edits (`Language Pack INV-04`, writing `0` bytes to disk).
   - The real target compiler/type-checker (`javac`, `go`, `tsc`, `rustc`) validates the RAM/overlay fork *before* preview confirmation—catching the exact overloading, shadowing, and visibility bugs that Schäfer & de Moor found in IDE-only AST rewriters.
   - The user inspects a bounded, secret-redacted **`dry-run` blast-radius preview** (`Language Pack INV-06`), commits under **optimistic file-hash conflict checks** (`Mutator CAP-04`, `INV-02`), and receives **honest 3-tier reversibility** (`Transactional` / `Compensatable` / `Irreversible`, `Mutator CAP-03`, `INV-03`) plus **ordered chained rollback** (`Mutator CAP-05`, `INV-04`).

### 4.3 Mandate 3: Turn LLMs from Whole-File Hallucinators into Verified Hole Fillers (`Generator` + `Language Pack CAP-09` + `AI-Native`)

Unconstrained whole-file LLM code generation fails for two proven reasons: missing non-local semantic context (Blinn et al., OOPSLA 2024) and unconstrained type/syntax decoding (Mündler et al., PLDI 2025). Bloodmacs operationalizes the **90% deterministic automation / 10% AI co-authoring** rule (`AI-Native CAP-01`) by fusing four verified mechanisms into one closed loop:

1. **Deterministic Scaffolds & Typed-Hole TDD Harnesses (`Generator CAP-01..06` + `Language Pack CAP-09`):** With **zero mandatory LLM calls**, Bloodmacs synthesizes seed-reproducible (`Generator INV-01`) boundary/adversarial fixtures from real Inspector schemas + sanitized `meta.stats` (PII-suppressed, `Generator INV-02`) and emits runnable TDD test suites and function skeletons containing **explicit typed holes** (`_hole` / `TODO(...)` with exact target signatures).
2. **Editor-DBMS Static Contextualization (Blinn et al., OOPSLA 2024, Extended Cross-Domain):** Rather than dumping entire files into a prompt (`AI-Native INV-05`), the `Supervisor` queries its in-memory DBMS (`SELECT` / `JOIN` over `symbols`, precomputed `call_closure`, `io_ops`, and joined PostgreSQL/OpenAPI/Kafka schemas) to feed the model a tiny, exact **typed-hole context packet**: expected return/parameter types, in-scope bindings, real DB column constraints, and failing TDD assertions.
3. **Grammar- and Type-Constrained FIM Decoding (Bavarian 2022; XGrammar 2025; Mündler et al., PLDI 2025):** The LLM does not rewrite the surrounding module; it executes a scoped **Fill-in-the-Middle (`FIM`)** completion inside the hole span—ideally constrained by language CFG/type prefix automata—slashing compilation failures by >50%–75% and preventing edits outside the hole boundary.
4. **CEGIS-Style Verification in Isolated RAM Forks + Action Timelapse (Solar-Lezama 2008; Hazel 2019; `AI-Native CAP-04`, `INV-01..04`):** Every candidate hole fill executes inside a zero-disk-pollution `ram://` fork (`Language Pack INV-07`), compiled and checked against the deterministic TDD suite and `Live Invariant Pins` (`Language Pack CAP-10`). Failing tests or type diagnostics act as exact CEGIS counterexamples for bounded refinement—never touching disk, production, or user keyboard focus (`AI-Native INV-01`, `INV-02`). Every deterministic tool invocation and state delta is recorded in the scrubbable **Action Timelapse** (`AI-Native CAP-04`) with single-action atomic rollback.

---

## 5. Primary Source Bibliography

1. **Opdyke, W. F.** (1992). *Refactoring Object-Oriented Frameworks*. Ph.D. Dissertation, Department of Computer Science, University of Illinois at Urbana-Champaign (advisor: Ralph E. Johnson).
2. **Roberts, D., Brant, J., & Johnson, R. E.** (1997). *A Refactoring Tool for Smalltalk*. Theory and Practice of Object Systems (TAPOS), 3(4), 253–263.
3. **Fowler, M.** (with Beck, K., Brant, J., Opdyke, W., & Roberts, D.) (1999). *Refactoring: Improving the Design of Existing Code*. Addison-Wesley (2nd ed., 2018).
4. **Daniel, B., Dig, D., Garcia, K., & Marinov, D.** (2007). *Automated Testing of Refactoring Engines*. Proceedings of ESEC/FSE '07, pp. 185–194. [https://doi.org/10.1145/1287620.1287652](https://doi.org/10.1145/1287620.1287652)
5. **Padioleau, Y., Lawall, J. L., Hansen, R. R., & Muller, G.** (2008). *Documenting and Automating Collateral Evolutions in Linux Device Drivers*. Proceedings of EuroSys '08, pp. 247–260. [https://doi.org/10.1145/1352592.1352618](https://doi.org/10.1145/1352592.1352618)
6. **Schäfer, M., Ekman, T., & de Moor, O.** (2008). *Sound and Extensible Renaming for Java*. Proceedings of OOPSLA '08, pp. 277–294. [https://doi.org/10.1145/1449764.1449786](https://doi.org/10.1145/1449764.1449786)
7. **Schäfer, M., & de Moor, O.** (2010). *Specifying and Implementing Refactorings*. Proceedings of OOPSLA '10, pp. 286–301. [https://doi.org/10.1145/1869459.1869485](https://doi.org/10.1145/1869459.1869485)
8. **Lippert, E.** (2012). *Persistence, façades and Roslyn's red-green trees*. Microsoft / Eric Lippert Engineering Blog (June 2012).
9. **Murphy-Hill, E., Parnin, C., & Black, A. P.** (2012). *How We Refactor, and How We Know It*. IEEE Transactions on Software Engineering, 38(1), 5–18. [https://doi.org/10.1109/TSE.2011.41](https://doi.org/10.1109/TSE.2011.41)
10. **Soares, G., Gheyi, R., & Massoni, T.** (2013). *Automated Behavioral Testing of Refactoring Engines*. IEEE Transactions on Software Engineering, 39(2), 147–162. [https://doi.org/10.1109/TSE.2012.19](https://doi.org/10.1109/TSE.2012.19)
11. **Gligoric, M., Behrang, F., Li, Y., Overbey, J., Hafiz, M., & Marinov, D.** (2013). *Systematic Testing of Refactoring Engines on Real Software Projects*. Proceedings of ECOOP 2013, LNCS 7920, pp. 629–653. [https://doi.org/10.1007/978-3-642-39038-8_27](https://doi.org/10.1007/978-3-642-39038-8_27)
12. **Wasserman, L.** (2013). *Scalable, Example-Based Refactorings with Refaster*. Proceedings of the 2013 ACM Workshop on Refactoring Tools (WRT '13).
13. **Mongiovi, M., Gheyi, R., Soares, G., Ribeiro, M., Borba, P., & Teixeira, L.** (2018). *Detecting Overly Strong Preconditions in Refactoring Engines*. IEEE Transactions on Software Engineering, 44(5), 429–452.
14. **van Tonder, R., & Le Goues, C.** (2019). *Lightweight Multi-Language Syntax Transformation with Parser Parser Combinators* (Comby). Proceedings of PLDI '19, pp. 363–378. [https://doi.org/10.1145/3314221.3314589](https://doi.org/10.1145/3314221.3314589)
15. **Schneider, J. / OpenRewrite & Moderne** (2016–2026). *Lossless Semantic Trees (LST) and Automated Refactoring Recipes*. [https://docs.openrewrite.org/](https://docs.openrewrite.org/)
16. **Padioleau, Y. / Semgrep** (2019–2026). *Semgrep: Semantic Code Search and Static Analysis* (Generic AST + Tree-sitter). [https://semgrep.dev/](https://semgrep.dev/)
17. **Darkholme, H.** (2022–2026). *ast-grep: CLI Tool for Code Structural Search, Lint, and Rewriting* (Rust + Tree-sitter). [https://ast-grep.github.io/](https://ast-grep.github.io/)
18. **Teitelbaum, T., & Reps, T.** (1981). *The Cornell Program Synthesizer: A Syntax-Directed Programming Environment*. Communications of the ACM, 24(9), 563–573. [https://doi.org/10.1145/358746.358755](https://doi.org/10.1145/358746.358755)
19. **Habermann, A. N., & Notkin, D.** (1986). *Gandalf: Software Development Environments*. IEEE Transactions on Software Engineering, SE-12(12), 1117–1127.
20. **Simonyi, C.** (1995). *The Death of Computer Languages, the Birth of Intentional Programming*. Microsoft Research Technical Report MSR-TR-95-52.
21. **Dmitriev, S.** (2004). *Language Oriented Programming: The Next Programming Paradigm* (JetBrains MPS). JetBrains Technical Paper.
22. **Berger, T., Völter, M., Jensen, H. P., Dangprasert, T., & Siegmund, J.** (2016). *Efficiency of Projectional Editing: A Controlled Experiment*. Proceedings of FSE '16, pp. 763–774. [https://doi.org/10.1145/2950290.2950315](https://doi.org/10.1145/2950290.2950315)
23. **Moon, D., Blinn, A., & Omar, C.** (2022–2023). *tylr: A Tiny Tile-Based Structure Editor*. ACM SIGPLAN International Workshop on Type-Driven Development (TyDe).
24. **Foster, J. N., Greenwald, M. B., Moore, J. T., Pierce, B. C., & Schmitt, A.** (2005 / 2007). *Combinators for Bi-Directional Tree Transformations: A Linguistic Approach to the View Update Problem*. POPL '05 / ACM TOPLAS, 29(3), Article 17. [https://doi.org/10.1145/1232420.1232424](https://doi.org/10.1145/1232420.1232424)
25. **Bohannon, A., Foster, J. N., Pierce, B. C., Pilkiewicz, A., & Schmitt, A.** (2008). *Boomerang: Resourceful Lenses for String Data*. Proceedings of POPL '08, pp. 407–419. [https://doi.org/10.1145/1328897.1328487](https://doi.org/10.1145/1328897.1328487)
26. **Foster, J. N., Pilkiewicz, A., & Pierce, B. C.** (2008). *Quotient Lenses*. Proceedings of ICFP '08, pp. 383–396. [https://doi.org/10.1145/1411203.1411257](https://doi.org/10.1145/1411203.1411257)
27. **Hofmann, M., Pierce, B. C., & Wagner, D.** (2011). *Symmetric Lenses*. Proceedings of POPL '11, pp. 371–384. [https://doi.org/10.1145/1925844.1926428](https://doi.org/10.1145/1925844.1926428)
28. **Gîrba, T., Chiş, A., & Nierstrasz, O.** (2017–2025). *Glamorous Toolkit* & *Moldable Development Patterns* (feenk / EuroPLoP 2024–2025). [https://gtoolkit.com/](https://gtoolkit.com/)
29. **Norell, U.** (2007). *Towards a Practical Programming Language Based on Dependent Type Theory* (Agda 2). Ph.D. Dissertation, Chalmers University of Technology.
30. **Solar-Lezama, A.** (2008). *Program Synthesis by Sketching* (SKETCH & CEGIS). Ph.D. Dissertation, University of California, Berkeley (advisor: Rastislav Bodík).
31. **Brady, E.** (2013). *Idris, a General-Purpose Dependently Typed Programming Language: Design and Implementation*. Journal of Functional Programming, 23(5), 552–593.
32. **Gissurarson, M. P.** (2018). *Suggesting Valid Hole Fits for Typed-Holes* (GHC 7.8 / 8.6). Proceedings of the 11th ACM SIGPLAN International Symposium on Haskell (Haskell '18).
33. **Omar, C., Voysey, I., Hilton, M., Aldrich, J., & Hammer, M. A.** (2017). *Hazelnut: A Bidirectionally Typed Structure Editor Calculus*. Proceedings of POPL '17, pp. 86–99. [https://doi.org/10.1145/3009837.3009900](https://doi.org/10.1145/3009837.3009900)
34. **Omar, C., Voysey, I., Chugh, R., & Hammer, M. A.** (2019). *Live Functional Programming with Typed Holes* (Hazel). Proceedings of the ACM on Programming Languages (POPL '19), 3(POPL), Article 14. [https://doi.org/10.1145/3290327](https://doi.org/10.1145/3290327)
35. **Bavarian, M., Jun, H., Tezak, N., Schulman, J., McLeavey, C., Tworek, J., & Chen, M.** (2022). *Efficient Training of Language Models to Fill in the Middle*. OpenAI. [https://arxiv.org/abs/2207.14255](https://arxiv.org/abs/2207.14255)
36. **Beurer-Kellner, L., Fischer, M., & Vechev, M.** (2023). *Prompting Is Programming: A Query Language for Large Language Models* (LMQL). Proceedings of PLDI '23.
37. **Willard, B. T., & Louf, R.** (2023). *Efficient Guided Generation for Large Language Models* (Outlines). [https://arxiv.org/abs/2307.09702](https://arxiv.org/abs/2307.09702)
38. **Ugare, S., Suresh, T., Kang, H., Misailovic, S., & Singh, G.** (2024 / 2025). *SynCode: LLM Generation with Grammar Augmentation*. TMLR 2025. [https://arxiv.org/abs/2403.01632](https://arxiv.org/abs/2403.01632)
39. **Blinn, A., Li, X., Kim, J. H., & Omar, C.** (2024). *Statically Contextualizing Large Language Models with Typed Holes*. Proceedings of the ACM on Programming Languages, 8(OOPSLA2). [https://arxiv.org/abs/2409.00921](https://arxiv.org/abs/2409.00921)
40. **Dong, Y., Ruan, C. F., Cai, Y., Lai, R., Xu, Z., Zhao, Y., & Chen, T.** (2024 / 2025). *XGrammar: Flexible and Efficient Structured Generation Engine*. MLSys 2025. [https://arxiv.org/abs/2411.15100](https://arxiv.org/abs/2411.15100)
41. **Mündler, N., He, J., Wang, H., Sen, K., Song, D., & Vechev, M.** (2025). *Type-Constrained Code Generation with Language Models*. Proceedings of the ACM on Programming Languages (PLDI '25). [https://arxiv.org/abs/2504.09246](https://arxiv.org/abs/2504.09246)
42. **Lee et al.** (2026). *Inductive Program Synthesis by Meta-Analysis-Guided Hole Filling*. Proceedings of POPL '26.
