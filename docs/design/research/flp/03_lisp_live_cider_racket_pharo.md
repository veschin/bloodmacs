# Live-Programming & Lisp IDE Architectures: CIDER, DrRacket, Pharo, SLY/SLIME, and Emacs Lisp

> **Scope:** Evidence-based comparative architecture study informing the Bloodmacs `fLP` (Future Language Pack) vision, with **Emacs Lisp** as the first pilot language.
>
> **Epistemic Discipline:** Every verified external fact carries an explicit `[SOURCE: URL]` tag and short verbatim blockquote captured directly from the linked primary document, repository, or manual. Unverified details behind paywalls are explicitly flagged as metadata-only. Architectural implications for `fLP`, `fLSP`, and forkable `fREPL` are strictly isolated under **Engineering Analysis** (`[ANALYSIS]`) blocks.
>
> **Verification Date:** 2027-01-01 (35 primary sources fetched directly; 1 paywalled paper cited via verified bibliographic metadata only).

---

## Executive Comparison Matrix

| System / Ecosystem | Static vs. Live Boundary | Wire / Extension Core | Macro & Origin Handling | Debugging & Value Capture | Persistence & Isolation |
|---|---|---|---|---|---|
| **CIDER / Clojure** | Split: `clj-kondo` static analyzer (zero arbitrary eval) + live `nREPL`/`Orchard` runtime | Message-oriented async `nREPL` + `cider-nrepl` middleware + REPL-agnostic `Orchard` | `clj-kondo` refuses arbitrary macro execution; uses `:lint-as` metadata and SCI-sandboxed hooks on `rewrite-clj` nodes | `#dbg`/`#break` Edebug-inspired instrumentation, inline eval overlays, register `e`, `cider-eval-defun-up-to-point` | `enrich-classpath` attaches source/Javadoc `.jar`s without mutating classloaders; live JVM mutates namespaces in place |
| **DrRacket / Racket** | Unified phase-separated compilation: expand pass feeds IDE tools directly | `syncheck-annotations<%>` / `make-traversal` over fully expanded syntax objects | Syntax objects carry lexical scopes, source locations, and non-preserved `'origin` chains (`syntax-track-origin`) | Macro Stepper (`expand/step`), Syntax Browser, Macro Hiding, `check-requires` | Lexical phase separation prevents compile-time/runtime bleed; Check Syntax inspects expanded syntax in a fresh namespace |
| **Pharo Smalltalk** | Image-first live object world; no separate static file/runtime boundary | In-image System Browser, Senders/Implementors queries, live Inspector | Minimal macro layer; message-send semantics + AST/precondition-checked Refactoring Browser | Live object inspector and in-image debugger; crash recovery via append-only `.changes` log | Paired `.image` (frozen heap snapshot) + `.sources` (base release) + `.changes` (append-only edit log) |
| **SLY / SLIME (Common Lisp)** | Live-image-first via Swank / Slynk RPC over Emacs frontend | Editor-agnostic backend (`SLY`/`SLIME` client <-> `Slynk`/`Swank` Lisp server) | Live macroexpansion inside running image | `SLDB` condition/restart debugger (`e` eval-in-frame, `R` / restart invocation); **SLY Stickers** non-intrusive persistent value capture & replay | Live Common Lisp image; stickers live on Lisp side and do not dirty saved `.lisp` files |
| **Emacs Lisp (current)** | Fragmented: built-in runtime introspection + text-based `xref` + batch `bytecomp` / `Eask` | Single-threaded Emacs process (`Ellsp` delegates to a separate Emacs process via LSP) | `macrostep` expands inline in read-only buffer (loses uninterned symbol identity on re-read); `bytecomp` executes `eval-when-compile` | `Edebug` (source-level stepping), `eros` (CIDER-derived eval overlays), `profiler`, `ert` | Mutable global `obarray`, stale `.elc` shadowing newer `.el`, no forkable REPL, no crash-safe `.changes` log |

---

## 1. CIDER & Clojure Architecture

### 1.1 Layered Decoupling: `nREPL` -> `cider-nrepl` -> `Orchard`

**Verified Primary Facts:**

- `nREPL` separates protocol handling, extension middleware, and wire transport into message-oriented asynchronous operations rather than terminal character streams `[SOURCE: https://nrepl.org/nrepl/design/overview.html]` (`overview.adoc`):
  > "nREPL largely consists of three abstractions: handlers, middleware, and transports. ... Finally, nREPL is fundamentally message-oriented and asynchronous (in contrast to most REPLs that build on top of streams provided by e.g. terminals)."
- `cider-nrepl` packages IDE-grade operations as editor-agnostic `nREPL` middleware shared across multiple editors `[SOURCE: https://github.com/clojure-emacs/cider-nrepl]`:
  > "A collection of nREPL middleware, originally designed to enhance CIDER. `cider-nrepl` is also used: fireplace.vim, vim-iced, Calva, Conjure and other Clojure development tools based on nREPL."
- `Orchard` extracts the core introspection, navigation, eldoc, stacktrace, tracing, and Java-interop logic out of the middleware layer into a reusable Clojure library `[SOURCE: https://github.com/clojure-emacs/orchard]`:
  > "A Clojure library designed to provide common functionality for Clojure development tools (e.g. Clojure editor plugins and IDEs)."
  > "Var info and metadata lookup / Find function dependencies and usages / Namespace utilities and classpath access / Eldoc (function signature) display / Value inspector / Stacktrace analysis / Function tracing (alternative for `tools.trace`) / Simple function profiler"

### 1.2 `clj-kondo`: Why Static Analysis Refuses Arbitrary Macro Execution

**Verified Primary Facts:**

- `clj-kondo` analyzes `.clj`, `.cljs`, `.cljc`, and `.edn` statically without executing user programs `[SOURCE: https://github.com/clj-kondo/clj-kondo]`:
  > "Clj-kondo performs static analysis on Clojure, ClojureScript and EDN. It informs you about potential errors while you are typing (without executing your program)."
- Its author, Michiel Borkent, documents three concrete architectural reasons why arbitrary macro evaluation (`clojure.core/eval`) is rejected `[SOURCE: https://blog.michielborkent.nl/clj-kondo-hooks.html]`:
  1. **No side effects / runtime independence:**
     > "Static analysis does not suffer from causing unwanted side effects when executing code. It often yields good enough results."
  2. **No runtime class-loading / `eval` inside native AOT binary (GraalVM):**
     > "A widely used distribution is the binary compiled with GraalVM. One limitation of a GraalVM-compiled binary is that one cannot introduce new classes at runtime. And this is what `clojure.core/eval` does, so that's off the table."
  3. **Exact source locations cannot survive plain S-expression lowering:**
     > "My first attempt at the hooks API was to transform the rewrite-clj nodes into Clojure s-expressions. ... The main problem is that numbers, strings and keywords cannot carry metadata. Metadata on sexprs was used to keep track of the original locations. When (some of) these locations are lost, clj-kondo cannot accurately position lint warnings anymore. And this is unacceptable in my opinion."
- Instead, `clj-kondo` uses two graduated mechanisms:
  - Declarative `:lint-as` mappings (including inline macro metadata since `2023.03.17`) `[SOURCE: https://github.com/clj-kondo/clj-kondo/blob/master/doc/config.md]`:
    > "Since clj-kondo 2023.03.17 you can use metadata on the macro as a way to configure the behavior of macro *calls*:"
  - Sandboxed macro hooks executed inside the Small Clojure Interpreter (SCI) over `rewrite-clj` nodes that preserve line/column coordinates `[SOURCE: https://github.com/clj-kondo/clj-kondo/blob/master/doc/hooks.md]`:
    > "Hooks are interpreted using the Small Clojure Interpreter. Hooks receive Clojure code as rewrite-clj nodes, not only for performance reasons, but also because rewrite-clj nodes carry the line and row numbers for every Clojure element."

### 1.3 CIDER Debugger (`#dbg` / `#break`) & Inline Evaluation Overlays

**Verified Primary Facts:**

- CIDER's debugger is explicitly modeled on Emacs `Edebug` and instruments forms either via prefix evaluation (`C-u C-M-x`) or reader tags (`#break` for one form, `#dbg` for a form and all nested sub-forms) `[SOURCE: https://docs.cider.mx/cider/debugging/debugger.html]`:
  > "CIDER ships with a *powerful* interactive Clojure debugger inspired by Emacs's own Edebug."
  > "Instead of `#break`, you can also write `#dbg` before a form. This will place a breakpoint both in front of the form, as with `#break`, and also everything inside it. In fact, typing `C-u C-M-x` to instrument a top-level form is just a convenient way to evaluate the form with an implicit `#dbg` in front of it; the behavior is the same."
- CIDER filters trivial literals during instrumentation, supports value injection (`j`), local-variable overlay toggling (`L`), tracing (`t`), and displays results at end-of-line overlays `[SOURCE: https://docs.cider.mx/cider/debugging/debugger.html]`:
  > "The value of the current form is displayed in an overlay at the end of its line. Set `cider-debug-use-overlays` to `nil` to display it in the echo area instead, or to `both` to get it in both places."
- Caveats are explicitly documented `[SOURCE: https://docs.cider.mx/cider/debugging/debugger.html]`:
  > "Set literals are currently not instrumented at all. Map literals are currently only instrumented if they are small or the keys have some natural order."
  > "The debugger **does not** support ClojureScript."
- For interactive evaluation, CIDER provides dual minibuffer + inline overlay feedback, text register `e` storage (`cider-eval-register`), rich `(comment ...)` block awareness, and partial evaluation (`cider-eval-defun-up-to-point`) `[SOURCE: https://docs.cider.mx/cider/usage/code_evaluation.html]`:
  > "Typically this type of evaluation commands would provide you with dual feedback - you'd see the results in both the Emacs minibuffer and in an inline overlay in the source buffer."
  > "The reason for not doing this is pretty simple - multi-line results don't look very good in the minibuffer and overlays. That's why there's little point in pretty-printing results there."
  > "By default CIDER stores the return value of the most recent evaluation command in the text register `e`."

### 1.4 `enrich-classpath`

**Verified Primary Facts:**

- `enrich-classpath` augments the project classpath with third-party source/Javadoc `.jar`s, JDK sources, and local `:java-source-paths` without runtime classloader mutation `[SOURCE: https://github.com/clojure-emacs/enrich-classpath]`:
  > "A library (and Leiningen plugin, and Clojure CLI program) that, as its main feature, automatically downloads all available `.jar`s with Java sources and javadocs for a given project, so that various tooling (typically IDEs) can access it."
  > "Importantly, it does not mutate the classpath via classloaders in any way, yielding a simple solution that guaranteed to work across all JDKs."

---

## 2. DrRacket / Racket Macro & Syntax Architecture

### 2.1 Syntax Objects, Expansion, and Phase Separation

**Verified Primary Facts:**

- Racket defines program syntax as a two-pass pipeline: `read` produces a syntax object, and `expand` transforms it into fully expanded core forms `[SOURCE: https://docs.racket-lang.org/reference/syntax-model.html]`:
  > "The syntax of a Racket program is defined by a read pass that processes a character stream into a syntax object; and an expand pass that processes a syntax object to produce one that is fully expanded."
- The syntax model cleanly separates identifiers/bindings/scopes, expansion steps, transformer bindings, partial expansion, and module expansion across phases and visits `[SOURCE: https://docs.racket-lang.org/reference/syntax-model.html]`:
  > "1.2.1 Identifiers, Binding, and Scopes / 1.2.2 Syntax Objects / 1.2.3 Expansion / 1.2.3.1 Fully Expanded Programs ... 1.2.3.9 Module Expansion, Phases, and Visits"

### 2.2 Syntax Properties & `'origin` Tracking

**Verified Primary Facts:**

- Every syntax object carries a property map distinguishing **preserved** properties (serialized into compiled `.zo` bytecode) from **non-preserved** properties (available to expansion/IDE tooling but discarded on marshaling) `[SOURCE: https://docs.racket-lang.org/reference/stxprops.html]`:
  > "Every syntax object has an associated syntax property list, which can be queried or extended with `syntax-property`. A property is set as preserved or not; a preserved property is maintained for a syntax object in a compiled form that is marshaled to a byte string or `".zo"` file, and other properties are discarded when marshaling."
- The `'origin` property records macro expansion provenance as a non-preserved tree/list via `syntax-track-origin` `[SOURCE: https://docs.racket-lang.org/reference/stxprops.html]`:
  > "The `syntax-track-origin` procedure implements this tracking. The `'origin` property is added as non-preserved. Besides `'origin` tracking for general macro expansion, Racket adds properties to expanded syntax (often using `syntax-track-origin`) to record additional expansion details: When a `begin` form is spliced into a sequence with internal definitions, `syntax-track-origin` is applied to every spliced element from the `begin` body."

### 2.3 Macro Stepper & Check Syntax (Binding Arrows from Expanded Syntax)

**Verified Primary Facts:**

- The `macro-debugger` collection provides the Macro Stepper, Macro Hiding, a Syntax Browser (showing partitions and properties), useless-`require` detection, dependency inspection, and a Macro Profiler `[SOURCE: https://docs.racket-lang.org/macro-debugger/index.html]`:
  > "1 Macro Stepper (`expand/step`, `expand-module/step`, `macro-stepper-repl`) ... 5 Syntax Browser ... 6.2 Macro Hiding ... 8 Finding Useless `require`s (`check-requires`, `show-requires`) ... 9 Showing Module Dependencies ... 10 Macro Profiler"
- DrRacket's Check Syntax library (`drracket/check-syntax`) derives binding arrows and editor annotations by traversing **fully expanded syntax objects** inside a specified (or fresh base) namespace, emitting callbacks matching `syncheck-annotations<%>` (including `syncheck:add-arrow/...`) `[SOURCE: https://raw.githubusercontent.com/racket/drracket/master/drracket-tool-doc/scribblings/drracket-tools/drracket-tools.scrbl]`:
  > "This function creates some local state about a traversal of syntax objects and returns two functions. The first one should be called with each of the (fully expanded) syntax objects that make up a program (there will be only one if the program is a module) and then the second one should be called to indicate..."
  > "The `file-or-stx` argument gives the input program and `fully-expanded?` indicates if the `file-or-stx` argument has already been fully expanded (it is ignored if `file-or-stx` is not syntax). The `namespace` argument is installed as the `current-namespace` or, if `namespace` is `#f`, then a new namespace is created, using `(make-base-namespace)`."

---

## 3. Pharo Smalltalk & SLY/SLIME (Common Lisp)

### 3.1 Pharo Smalltalk: Live Image, `.changes` Recovery, Senders/Implementors

**Verified Primary Facts:**

- Pharo pairs a frozen object-heap snapshot (`.image`) with a release baseline (`.sources`) and an append-only edit log (`.changes`) providing per-method diff/revert and crash recovery `[SOURCE: https://raw.githubusercontent.com/SquareBracketAssociates/UpdatedPharoByExample/master/PharoTour/PharoTour.pillar]`:
  > "The 'changes' file logs of all source code modifications (especially all the changes you did while programming) since the `.sources` file was generated. ... This facilitates a per method history for diffs or reverting. It means that even if you did not manage to save the image file on a crash or you just forgot, you can recover your changes from this file. A changes file is always coupled with a image file. They work in pair."
  > "The 'image' file provides a frozen in time snapshot of a running Pharo system. ... An image file contains the live state of all objects of the system (including classes and compiled methods, since they are objects too) at a given point."
- The System Browser treats navigation queries as first-class live-object questions — **Senders** (all call sites of a selector) and **Implementors** (all classes defining a selector) — accessible directly from any method or text pane `[SOURCE: https://raw.githubusercontent.com/SquareBracketAssociates/UpdatedPharoByExample/master/Environment/Environment.pillar]`:
  > "While writing new code, refactoring existing code, or while trying to learn how to use unfamiliar libraries, you will frequently want to know the senders and implementors of various messages."
  > "This is what the Implementors browser is for. It works in the same way as the Senders browser, but instead lists all of the classes that implement a method with the same selector."
- **Refactoring Browser (Roberts, Brant, & Johnson, 1997)** — *Metadata-only citation; full paywalled PDF was not downloaded in this verification pass, so no verbatim paper quote is reproduced here.* Bibliographic details verified via academic indexing `[SOURCE: https://www.researchgate.net/publication/220346807_A_Refactoring_Tool_for_Smalltalk]` and `[SOURCE: https://www.semanticscholar.org/paper/A-Refactoring-Tool-for-Smalltalk-Roberts-Brant/c708c99c5bea853a4e15a0b508e7399288a0e3e8]`:
  - Citation: Roberts, D., Brant, J., & Johnson, R. E. (1997). *A refactoring tool for Smalltalk*. *Theory and Practice of Object Systems (TAPOS)*, 3(4), 253–263.

### 3.2 SLIME / `SLDB`: Condition/Restart Live Debugging

**Verified Primary Facts:**

- SLIME routes signaled Common Lisp conditions via `*DEBUGGER-HOOK*` into Emacs's `SLDB` buffer, exposing the condition, numbered restarts, and live stack frames `[SOURCE: https://slime.common-lisp.dev/doc/html/]` (`slime.texi`):
  > "Conditions signalled in the Lisp system invoke SLDB in Emacs by way of the Lisp `*DEBUGGER-HOOK*`. SLDB pops up a buffer when a condition is signalled. The buffer displays a description of the condition, a list of restarts, and a backtrace."
- Inside any selected stack frame, `SLDB` supports live inspection, lexical evaluation, disassembly, and recompilation without unwinding the call stack `[SOURCE: https://slime.common-lisp.dev/doc/html/]` (`slime.texi`):
  - `e` (`sldb-eval-in-frame`): "Evaluate an expression in the frame. The expression can refer to the available local variables in the frame."
  - `i` (`sldb-inspect-in-frame`): "Inspect the result of evaluating an expression in the frame."
  - `D` (`sldb-disassemble`): "Disassemble the frame's function. Includes information such as the instruction pointer within the frame."
  - `C-c C-c` (`sldb-recompile-frame-source`): "Recompile frame. `C-u C-c C-c` for recompiling with maximum debug settings."
  - `0 ... 9` / `a` / `c` / `q`: invoke live restarts by number or name without discarding active program state.

### 3.3 SLY Stickers: Non-Intrusive Persistent Inline Value Capture

**Verified Primary Facts:**

- `sly-stickers` replaces ad-hoc `print`/`break` edits with **stickers** — source-overlay annotations armed during compilation that capture runtime values on the Lisp side without modifying saved files `[SOURCE: https://joaotavora.github.io/sly/]` (`sly.texi`):
  > "SLY Stickers, implemented as the `sly-stickers` contrib, is a tool for 'live' code annotations. It's an alternative to the `print` or `break` statements you add to your code when debugging. Contrary to these techniques, 'stickers' are non-intrusive, meaning that saving your file doesn't save your debug code along with it."
- Lifecycle states are surfaced visually and support three inspection modes `[SOURCE: https://joaotavora.github.io/sly/]` (`sly.texi`):
  1. **Placed (grey) -> Armed (blue)** on `C-c C-c` (`sly-compile-defun`) or `C-c C-k` (`sly-compile-file`).
  2. **Replay (`C-c C-s C-r`, `sly-stickers-replay`)**: walks through recorded evaluations in exact chronological order inside `*sly-stickers-replay*`.
  3. **Fetch (`C-c C-s S`, `sly-stickers-fetch`)**: overlays the latest captured values directly in source (green if hit, red if unhit, special face on non-local exit), with live inspectable Lisp-side object handles.
  4. **Break-on-stickers (`sly-stickers-toggle-break-on-stickers`)**: optionally triggers debugger `:before`/`:after` via `SLYNK-STICKERS:*BREAK-ON-STICKERS*`.
  5. **Nestable:** "Stickers can be nested inside other stickers, so it is possible to record the value of an expression inside another expression which is also annotated."

---

## 4. Emacs Lisp State of the Art & Structural Bottlenecks

### 4.1 GNU Emacs Built-Ins

**Verified Primary Facts:**

- **`xref`:** Generic identifier-definition/reference/rename framework `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/emacs/maintaining.texi]`:
  > "Program development and maintenance requires capabilities to quickly find where each identifier was defined and referenced, to rename identifiers across the entire project, etc."
- **`eldoc`:** Buffer-local minor mode showing symbol docs/signatures in the echo area `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/emacs/programs.texi]`:
  > "ElDoc is a buffer-local minor mode that helps with looking up documentation of symbols (functions, methods, classes, variables, etc.) in your program."
- **`bytecomp`:** Compiles functions into byte-code, warns in `*Compile-Log*`, and relies on `eval-when-compile` for macro dependencies `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/compile.texi]`:
  > "The compiler replaces Lisp function definitions with byte-code. When a byte-compiled function is called, its definition is evaluated by the byte-code interpreter."
  > "Error and warning messages from byte compilation are printed in a buffer named `*Compile-Log*`."
- **`edebug`:** Source-level stepping debugger `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/edebug.texi]`:
  > "Edebug is a source-level debugger for Emacs Lisp programs, with which you can: Step through evaluation, stopping before and after each expression. Set conditional or unconditional breakpoints. ... Trace slow or fast, stopping briefly at each stop point, or at each breakpoint. Display expression results and evaluate expressions as if outside of Edebug."
- **`profiler`:** Built-in CPU and memory profiling `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/debugging.texi]`:
  > "If your program is working correctly, but not fast enough ... the first thing to do is profile your code so that you know where it spends most of the execution time."
- **`ert`:** Built-in automated testing integrated with live/interactive Emacs `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/misc/ert.texi]`:
  > "ERT is a tool for automated testing in Emacs Lisp. ... ERT has unique features that take advantage of the dynamic and interactive nature of Emacs."
- **`load-history`:** Global alist linking loaded library paths to symbols defined/provided/required `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/loading.texi]`:
  > "The value of this variable is an alist that associates the names of loaded library files with the names of the functions and variables they defined, as well as the features they provided or required."

### 4.2 Community Ecosystem (Doom / MELPA / Standalone LSP)

**Verified Primary Facts:**

- **`helpful`:** Richer interactive symbol help than built-in Help `[SOURCE: https://raw.githubusercontent.com/Wilfred/helpful/master/README.md]`:
  > "Helpful will try really hard to show the source code. It shows the source code for interactively defined functions (unlike the built-in Help) and falls back to the raw sexp if no source is available."
  > "Helpful will show you where a function is being called!"
- **`macrostep`:** Step-by-step inline macro expansion in a temporarily read-only buffer, with a known identity-loss limitation `[SOURCE: https://raw.githubusercontent.com/emacsorphanage/macrostep/master/README.org]`:
  > "It lets you see exactly what happens at each step of the expansion process by pretty-printing the expanded forms inline in the source buffer, which is temporarily read-only while macro expansions are visible."
  > "You can evaluate and edebug macro-expanded forms and step through the macro-expanded version, but the form that `eval-defun` and friends read from the buffer won't have the uninterned symbols of the real macro expansion. This will probably work OK with CL-style gensyms, but may cause problems with `make-symbol` symbols if they have the same print name as another symbol in the expansion."
- **`eros`:** Inline evaluation overlays ported directly from CIDER `[SOURCE: https://raw.githubusercontent.com/xiongtx/eros/master/README.md]`:
  > "The code is mostly taken from CIDER, and the idea came from Artur Malabarba's blog."
- **`package-lint`:** Metadata and ELPA/MELPA convention linter `[SOURCE: https://raw.githubusercontent.com/purcell/package-lint/master/README.md]`:
  > "`package-lint` detects various issues that may make your package uninstallable or unusable for some users, and it warns about significant deviations from the Elisp coding conventions, such as non-compliant symbol naming, and use of reserved keybindings."
- **`elisp-autofmt`:** External Python 3.10+ formatter that even needs explicit package-loading hints for macros like `use-package` `[SOURCE: https://codeberg.org/ideasman42/emacs-elisp-autofmt/raw/branch/main/readme.rst]`:
  > "Requirements: Emacs 29.1 (or newer). Python 3.10 (or newer)."
  > "If you wish to auto-format your `init.el` file (or any files with `use-package`) `use-package-core` must be included in `elisp-autofmt-load-packages-local`."
- **`Ellsp` (`elisp-lsp/Ellsp`):** External LSP server targeting non-Emacs editors, built to bypass Emacs's single-threaded blocking by spawning a separate Emacs process — and strictly requiring `Eask` `[SOURCE: https://raw.githubusercontent.com/elisp-lsp/Ellsp/master/README.md]`:
  > "Due to its single-threaded architecture, Emacs can become unresponsive when executing computationally intensive tasks. ... Ellsp can only be used with projects that utilize Eask as their package manager."

### 4.3 Why Emacs Lisp Tooling Still Lacks Static+Dynamic Unification

**Verified Language Semantics Driving the Split:**

1. **Dual binding dialects (`lexical-binding` vs. dynamic) + permanently special `defvar` / `defvar-local` / `dlet`** `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/variables.texi]`:
   > "If this buffer-local variable is non-nil, Emacs Lisp files and buffers are evaluated using the modern Lisp dialect that by default uses lexical binding instead of dynamic binding. If nil, the old dialect is used that uses dynamic binding for all local variables."
   > "`special-variable-p` ... returns non-nil if `symbol` is a special variable (i.e., it has a `defvar`, `defcustom`, or `defconst` variable definition). ... Note that since this is a function, it can only return non-nil for variables which are permanently special, but not for those that are only special in the current lexical scope."
   > "`defvar-local` ... defines `variable` as a variable with initial value `value` and `docstring`, and marks it as automatically buffer-local."
2. **Pervasive runtime indirection via `advice-add` and hook variables** `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/functions.texi]` & `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/modes.texi]`:
   > "When you need to modify a function defined in another library, or when you need to modify a hook like `foo-function`, a process filter, or basically any variable or object field which holds a function value... The advice feature lets you add to the existing definition of a function, by advising the function."
   > "A hook is a variable where you can store a function or functions to be called on a particular occasion by an existing program."
3. **Silent stale `.elc` shadowing when `load-prefer-newer` is off** `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/loading.texi]`:
   > "If you rewrite a file that you intend to save and reinstall, you need to byte-compile the new version; otherwise Emacs will load the older, byte-compiled file instead of your newer, non-compiled file! If that happens, the message displayed when loading the file includes, `(compiled; note, source is newer)`..."
   > "If the option `load-prefer-newer` is non-nil, then when searching suffixes, `load` selects whichever version of a file (`.elc`, `.el`, etc.) has been modified most recently. In this case, `load` doesn't load the `.eln` native-compiled file even if it exists."
4. **Single shared mutable global `obarray`** `[SOURCE: https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/symbols.texi]`:
   > "When the Lisp reader encounters a name that references a symbol in the source code, it looks up that name in a table called an `obarray` to find the symbol that the programmer meant."

**Engineering Analysis — Why Existing Tools Cannot Unify Static + Dynamic Truth (`[ANALYSIS]`):**
- A purely **static** parser cannot know which symbols are permanently marked special (`defvar`/`defcustom`) in another loaded file, which `advice-add` wrappers are attached, which functions populate hook lists, or how `defmacro` / `eval-when-compile` reshape bindings. Even `elisp-autofmt` falls back to requiring the user to load `use-package-core` to format `init.el`.
- A purely **dynamic** Emacs session cannot safely analyze untrusted repos (macro expansion and `eval-when-compile` run arbitrary code), cannot cleanly fork its mutable global `obarray` for speculative evals or linting (so `macrostep`, `eros`, and `bytecomp` pollute or depend on live state), and silently confuses `.el` disk truth, stale `.elc`/`.eln` artifacts, and live `obarray` cells.
- **Uninterned symbol loss** in text-based `macrostep` exposes the exact cost of discarding syntax-object identity when serializing expansions back into a buffer.
- Note that `Ellsp` still delegates to a separate *standard single-threaded Emacs process* — inheriting `Eask`-only coupling and lacking live-session drift awareness.

---

## 5. Architectural Lessons for Bloodmacs `fLP` (Emacs Lisp Pilot)

> `[ANALYSIS]` The repository's existing contract docs (`docs/design/vectors/language-pack/CONTRACT.md`, `docs/design/domains/elisp/`) define the baseline `language-pack` requirements (fail-closed untrusted open, `elisp.*` DBMS tables, drift auditing, isolated RAM playgrounds). The labels `fLP`, `fLSP`, and `fREPL` below are mapped from the research brief directly onto concrete design lessons extracted from sections 1–4.

### 5.1 Split Static Trust from Live Power — Inside One Unified Engine (`fLSP`)
- **Steal from `clj-kondo`:** Default to **zero arbitrary macro execution** on untrusted workspaces. Provide:
  1. Declarative `:lint-as`-equivalent binding schemas for common Elisp macros (`let*`, `if-let*`, `when-let*`, `pcase-let`, `cl-loop`, `use-package`).
  2. Sandboxed, side-effect-free macro-analysis hooks operating on **span-preserving AST nodes** (modeled on `rewrite-clj` nodes, never plain S-expressions that strip positions from numbers, strings, and keywords).
- **Steal from `Orchard` + `nREPL`:** Expose all query, navigation, eldoc, inspector, stacktrace, and drift capabilities through a **single editor-agnostic, message-oriented async protocol** (`fLSP`) — usable identically by interactive Bloodmacs UI, headless CLI, and AI agents — instead of scattering logic across `helpful`, `eros`, `xref`, `eldoc`, and `package-lint`.
- **Beat `Ellsp` & vanilla Emacs:** Because Bloodmacs controls the native VM, `fLSP` does not need to spawn external `Eask` Emacs subprocesses just to avoid freezing the UI thread.

### 5.2 Make Syntax Provenance & Macro Expansion First-Class (`'origin` + Hygiene)
- **Steal from Racket:** Replace raw cons-cell-only macroexpansion in IDE/compiler passes with **span- and scope-carrying syntax objects** plus a **non-preserved `'origin` property chain** (dropped when emitting `.elc`/`.eln`, retained in memory for `fLSP` and Macro Stepper).
- **Direct payoff over `macrostep`:** Step-by-step expansion, Check-Syntax-style binding arrows (`syncheck:add-arrow` computed over **expanded** syntax in an isolated namespace), unused-`require` detection, and uninterned-symbol identity preservation all become queries over one canonical expanded representation — never fragile text re-reading of a read-only buffer.
- **Keep `defvar` / `defvar-local` / `lexical-binding` explicit:** Every symbol binding node carries its resolved scope kind (`lexical`, `dynamic-special`, `buffer-local-special`, `dlet-dynamic`, or `unresolved-dynamic`), plus `confidence` and `unresolved_count`, eliminating silent false-zeroes during rename and dead-code analysis.

### 5.3 Forkable `fREPL` + Pharo-Style Edit Log (Solving `obarray` Corruption)
- **Beat vanilla Emacs's single mutable `obarray`:** Take Pharo's `.image` + `.changes` insight and invert it for safety: instead of mutating the editor's live global `obarray` during exploratory evals, `macrostep`, or `bytecomp`, run speculative sessions inside **copy-on-write / forkable `fREPL` heaps** (seeded from a clean snapshot or a read-only copy of the current session's metadata), paired with an append-only change journal for undo/replay/crash recovery.
- **Three-way drift visibility:** Make `Disk (.el)` vs. `Compiled (.elc / .eln)` vs. `Live obarray` divergence a first-class `fREPL` status check — directly eliminating GNU Emacs's silent stale-`.elc` shadowing trap (and flagging `load-prefer-newer` suppressing `.eln`).
- **Live `advice-add` & hook provenance:** Record attachment stack, origin file, and ordering on every advised function and hook variable so `Senders` / `Implementors` queries work honestly across dynamic dispatch (`cl-defmethod`, `advice-add`, hooks, `autoload`).

### 5.4 Non-Intrusive Value Capture (`SLY Stickers`) & Condition-Safe Debugging
- **Steal from SLY Stickers:** Implement **source-non-intrusive stickers** anchored by AST node/span IDs inside the `fREPL` VM (never mutating saved `.el` files). Support the three proven modes:
  1. Placed (unarmed) -> Armed on compile/eval.
  2. Chronological **replay** buffer for tracing multi-hit loops/hooks (with rate-limiting, byte truncation, and auto-TTL so hot hooks like `post-command-hook` cannot hang the UI).
  3. **Fetch** latest inline overlays (hit / unhit / non-local exit), with live inspectable value handles and **cycle-safe** (`print-circle`/`print-length`) rendering.
- **Steal from CIDER (`#dbg`, register `e`, rich-comment eval) & SLIME (`SLDB`):**
  - Support selective single-form and deep sub-form instrumentation without leaving permanent tags in source files.
  - Provide `eval-up-to-point` and partial-form evaluation inside exploratory scratch/comment blocks, storing the last value in a structured handle (plus optional register).
  - Surface **eval-in-frame**, **inspect-in-frame**, **frame recompilation**, and **explicit restart actions** when trapping errors in `fREPL` — instead of collapsing straight to a plain text `*Backtrace*`.
  - Borrow `enrich-classpath`'s principle: attach source/doc lookup archives cleanly alongside compiled artifacts (`.elc`/`.eln` -> `.el` source spans) without mutating global runtime search state.

### 5.5 Concrete Non-Goals / Pitfalls to Avoid
- **Do NOT** run arbitrary user macros or `eval-when-compile` during static indexing or linting of untrusted repositories (`clj-kondo` rule).
- **Do NOT** strip source locations by lowering macro-hook ASTs to bare Lisp S-expressions (`clj-kondo` hooks post-mortem).
- **Do NOT** serialize macro expansions back to buffer text to evaluate or debug them (`macrostep` uninterned-symbol identity bug).
- **Do NOT** dump multi-line pretty-printed structures into inline overlays or minibuffers (CIDER UX rule); show compact summaries inline and route rich/cyclic objects to the structured Inspector.
- **Do NOT** build editor-only features that bypass the `fLSP` / `fREPL` protocol (prevent repeating the `helpful` + `eros` + `macrostep` + `package-lint` fragmentation).

---

## Primary Source Index

### CIDER & Clojure
1. nREPL Design Overview — https://nrepl.org/nrepl/design/overview.html (source: https://raw.githubusercontent.com/nrepl/nrepl/master/doc/modules/ROOT/pages/design/overview.adoc)
2. `cider-nrepl` README — https://github.com/clojure-emacs/cider-nrepl
3. `orchard` README — https://github.com/clojure-emacs/orchard
4. `clj-kondo` README — https://github.com/clj-kondo/clj-kondo
5. `clj-kondo` Hooks Reference — https://github.com/clj-kondo/clj-kondo/blob/master/doc/hooks.md
6. `clj-kondo` Configuration Reference — https://github.com/clj-kondo/clj-kondo/blob/master/doc/config.md
7. Michiel Borkent, *Clj-kondo hooks* (2020) — https://blog.michielborkent.nl/clj-kondo-hooks.html
8. CIDER Debugger Docs — https://docs.cider.mx/cider/debugging/debugger.html
9. CIDER Code Evaluation Docs — https://docs.cider.mx/cider/usage/code_evaluation.html
10. `enrich-classpath` README — https://github.com/clojure-emacs/enrich-classpath

### DrRacket / Racket
11. Racket Reference §1.2 Syntax Model — https://docs.racket-lang.org/reference/syntax-model.html
12. Racket Reference §12.7 Syntax Object Properties — https://docs.racket-lang.org/reference/stxprops.html
13. Macro Debugger: Inspecting Macro Expansion — https://docs.racket-lang.org/macro-debugger/index.html
14. DrRacket `drracket-tools.scrbl` (Check Syntax API) — https://raw.githubusercontent.com/racket/drracket/master/drracket-tool-doc/scribblings/drracket-tools/drracket-tools.scrbl

### Pharo Smalltalk & SLY / SLIME
15. *Updated Pharo by Example*, A Tour of Pharo — https://raw.githubusercontent.com/SquareBracketAssociates/UpdatedPharoByExample/master/PharoTour/PharoTour.pillar
16. *Updated Pharo by Example*, Environment (Senders/Implementors) — https://raw.githubusercontent.com/SquareBracketAssociates/UpdatedPharoByExample/master/Environment/Environment.pillar
17. Roberts, D., Brant, J., & Johnson, R. E. (1997). *A refactoring tool for Smalltalk*. TAPOS 3(4), 253–263 (*metadata-only; full PDF not fetched*) — https://www.researchgate.net/publication/220346807_A_Refactoring_Tool_for_Smalltalk | https://www.semanticscholar.org/paper/A-Refactoring-Tool-for-Smalltalk-Roberts-Brant/c708c99c5bea853a4e15a0b508e7399288a0e3e8
18. SLY User Manual (`sly-stickers`) — https://joaotavora.github.io/sly/ (source: https://raw.githubusercontent.com/joaotavora/sly/master/doc/sly.texi)
19. SLIME User Manual (`SLDB`, Frames, Restarts) — https://slime.common-lisp.dev/doc/html/ (source: https://raw.githubusercontent.com/slime/slime/master/doc/slime.texi)

### GNU Emacs Built-Ins
20. `doc/lispref/variables.texi` (`lexical-binding`, `special-variable-p`, `defvar-local`, `dlet`) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/variables.texi
21. `doc/lispref/functions.texi` (Advising Functions) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/functions.texi
22. `doc/lispref/modes.texi` (Hooks) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/modes.texi
23. `doc/lispref/loading.texi` (`load-prefer-newer`, `load-history`, stale `.elc`) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/loading.texi
24. `doc/lispref/compile.texi` (Byte Compilation, `eval-when-compile`, `*Compile-Log*`) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/compile.texi
25. `doc/lispref/edebug.texi` (Edebug) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/edebug.texi
26. `doc/lispref/debugging.texi` (Profiling) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/debugging.texi
27. `doc/lispref/symbols.texi` (`obarray`) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/lispref/symbols.texi
28. `doc/emacs/maintaining.texi` (Xref) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/emacs/maintaining.texi
29. `doc/emacs/programs.texi` (ElDoc) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/emacs/programs.texi
30. `doc/misc/ert.texi` (ERT) — https://raw.githubusercontent.com/emacs-mirror/emacs/master/doc/misc/ert.texi

### Emacs Lisp Community Tooling
31. `helpful` README — https://raw.githubusercontent.com/Wilfred/helpful/master/README.md
32. `macrostep` README — https://raw.githubusercontent.com/emacsorphanage/macrostep/master/README.org
33. `eros` README — https://raw.githubusercontent.com/xiongtx/eros/master/README.md
34. `package-lint` README — https://raw.githubusercontent.com/purcell/package-lint/master/README.md
35. `elisp-autofmt` README — https://codeberg.org/ideasman42/emacs-elisp-autofmt/raw/branch/main/readme.rst
36. `Ellsp` README — https://raw.githubusercontent.com/elisp-lsp/Ellsp/master/README.md
