# W0 Stage 2b — Research Track B: Bottom-Up 1,516 / 1,526 C-Primitive Decomposition & Cross-Cutting Layer Detection

**Status:** Stage 2 Research Deliverable (Input to Task 04 Mandatory Adversarial Research Critique & Breakdown)
**Date:** 2027-01-02
**Scope:** Bottom-up ownership decomposition of GNU Emacs 32.0.50 active Linux C-primitives (`DEFUN`s) and C translation units into clean-room Isotope module boundaries — zero pre-selected module count (no forced 6-module or 8-module split), zero production edits, zero fantasy-point rubrics.
**Answered Research Questions:** `RQ-B1`, `RQ-B2`, `RQ-B3`, `RQ-B4` (`docs/arch/isotope/w0_stage1_analytics.yaml`).

---

## 1. Verified Ground-Truth Denominators & Forensic Reconciliations

All counts below were measured read-only against `artifacts/audit/emacs32_arch_digest.json`, `e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.json`, `emacs/src/*.c`, `emacs/src/Makefile.in`, and `nm` on the unstripped `artifacts/oracle/install/bin/emacs-32.0.50` binary (`--without-x`, full DWARF `debug_info`).

### 1.1 Exact Active Linux C-File & `DEFUN` Reconciliation

| Denominator Slice | C-Files | LOC | Digest `DEFUN`s | Comment-Stripped `DEFUN`s | Live `--without-x` (`nm` `S*`) | Notes / Discrepancy Root Cause |
|---|---:|---:|---:|---:|---:|---|
| Active Linux V3 passport files | 80 | 321,886 | 1,516 | 1,515 | — | `alloc.c:4925` contains a commented-out example `DEFUN ("testme", Ftestme, ...)` counted by the digest scanner |
| Active Linux files omitted from V3 | 17 | 9,169 | 10 | 10 | — | `macros.c` (6), `gfilenotify.c` (4), plus 15 zero-`DEFUN` implementation files |
| **Total active Linux scope** | **97** | **331,055** | **1,526** | **1,525** | **1,412** | `1,525 - 115 absent = 1,410` live `DEFUN`s + `2` internal `Aligned_Lisp_Subr` GC variable watchers (`Swatch_gc_cons_threshold`, `Swatch_gc_cons_percentage` at `alloc.c:7443-7453`) = **`1,412`** |
| Separate: `platform_x11_legacy` | 12 | — | 106 | — | 0 | Out of PGTK/Wayland Linux scope (`xfns.c`: 54, `xwidget.c`: 36, `xselect.c`: 9, `xmenu.c`: 3, `xsettings.c`: 3, `xsmfns.c`: 1) |

**Key Correction to `BS-07` (The `~114` / `115` Absent `DEFUN`s Are NOT All GUI-Only):**
Matching all `1,525` comment-stripped `S*` subr structs against `nm` symbols in `emacs-32.0.50` isolates exactly **`115` absent `DEFUN`s** across 21 active Linux C-files. Inspecting their enclosing `#if` / `#ifdef` preprocessor stacks reveals **four distinct exclusion classes** that must NEVER be lumped into a single "GUI-only" bucket:

| Exclusion Class | Files & Absent Counts | Total Absent | Example Preprocessor Guard / Oracle Requirement |
|---|---|---:|---|
| **A. PGTK / Window-System GUI** | `pgtkfns.c` (39), `image.c` (12), `xdisp.c` (part: tab/tool-bar/glyph), `pgtkselect.c` (8), `xfaces.c` (7 non-debug), `fontset.c` (7), `font.c` (5), `fringe.c` (4), `frame.c` (3), `pgtkmenu.c` (2), `pgtkim.c` (1), `textconv.c` (1) | ~98–100 | `HAVE_WINDOW_SYSTEM` / `USE_GTK` / `HAVE_PGTK`. Requires a dedicated read-only **pinned 32.0.50 PGTK oracle** (never system Emacs 31.1). |
| **B. Debug / Checking / Test Flags** | `coding.c` (2), `inotify.c` (2), `atimer.c` (1), `buffer.c` (1), `dispnew.c` (1), `xfaces.c` (1: `dump-colors`), `xdisp.c` (part: `dump-glyph-matrix`, `dump-frame-glyph-matrix`) | ~10 | `ENABLE_UTF_8_CONVERTER_TEST`, `INOTIFY_DEBUG`, `ENABLE_CHECKING`, `ITREE_DEBUG`, `GLYPH_DEBUG`, `DEBUG_X_COLORS`. Not GUI features; absent in normal release builds on both `--without-x` and PGTK. |
| **C. Alternate Linux Notification Backend** | `gfilenotify.c` (4: `gfile-add-watch`, `gfile-rm-watch`, `gfile-valid-p`, `gfile-monitor-name`) | 4 | `HAVE_GFILENOTIFY` (mutually exclusive with `HAVE_INOTIFY` on this build). |
| **D. Dead / Wrong-OS Code Inside Linux Files** | `minibuf.c` (1: `read-function`), `process.c` (1: `process-connection`), `sound.c` (1: `w32-sound-volume`) | 3 | `#ifdef NOTDEF`, `#if 0`, `#else /* WINDOWSNT */` inside `sound.c:1208`. Should be explicitly classified `non-linux-dead` and excluded from the Linux oracle denominator. |

*(Note: `100`% exact classification of the 11 `xdisp.c` entries requires running `clang -E -dM` / preprocessor AST extraction rather than line heuristics — see Section 2.1.)*

### 1.2 Attachment Map of the 17 Omitted Active Linux C-Files (`9,169` LOC, `10` `DEFUN`s)

A naive `DEFUN`-centric partition drops 15 of the 17 omitted files because they define **zero `DEFUN`s** (`0` `S*` symbols). Every file must be attached via its **implementation/header coupling** to an owning module or platform adapter:

| Omitted File | LOC | `DEFUN`s | Header Includers (of 97) | Key Symbol Callers (of 97) | True Attachment / Role |
|---|---:|---:|---:|---|---|
| `macros.c` | 446 | 6 | 1 (`keyboard.c`) | 1 (`keyboard.c`) | Input / Command-Loop / Keyboard Macros (`start-kbd-macro` .. `execute-kbd-macro`) |
| `gfilenotify.c` | 338 | 4 | 0 | 0 (build-flag backend) | OS File-Notification Backend (alternate to `inotify.c`) |
| `region-cache.c` | 789 | 0 | 7 (`bidi.c`, `buffer.c`, `fileio.c`, `indent.c`, `insdel.c`, `search.c`, +1) | 6 (`bidi.c`, `fileio.c`, `indent.c`, `insdel.c`, `search.c`, `xdisp.c`) | Buffer / Text-Property / Interval Cache Helper |
| `bignum.c` | 618 | 0 | 8 (`alloc.c`, `data.c`, `emacs-module.c`, `emacs.c`, `floatfns.c`, `fns.c`, +2) | 2 (`fns.c`, `pdumper.c`) | Layer-0 Value Representation / GMP Integer Kernel |
| `dynlib.c` | 340 | 0 | 3 (`comp.c`, `emacs-module.c`, `print.c`) | 4 (`comp.c`, `emacs-module.c`, `pdumper.c`, `treesit.c`) | Dynamic Library Loader (`dlopen`/`dlsym` FFI substrate) |
| `systhread.c` | 553 | 0 | 0 | 1 (`thread.c`) | Concurrency / OS Thread Primitives Adapter |
| `sort.c` | 1,177 | 0 | 0 | 1 (`fns.c`) | Core Sequence Algorithm Kernel (`tim_sort`, `sort_vector`) |
| `scroll.c` | 1,000 | 0 | 0 | 1 (`dispnew.c`) | TUI/Grid Redisplay Scroll-Cost Optimizer |
| `cm.c` | 467 | 0 | 4 (`dispnew.c`, `frame.c`, `sysdep.c`, `term.c`) | 2 (`sysdep.c`, `term.c`) | TUI Terminal Cursor Motion Engine |
| `doprnt.c` | 607 | 0 | 0 | 2 (`sysdep.c`, `xdisp.c`) | Low-Level Formatted Output Helper |
| `termcap.c` | 643 | 0 | 0 | 2 (`dispnew.c`, `term.c`) | Legacy TUI Capability Adapter (MS-DOS/non-terminfo fallback in `Makefile.in`) |
| `terminfo.c` | 55 | 0 | 0 | 5 (`cm.c`, `dispnew.c`, `term.c`, `termcap.c`, `tparam.c`) | TUI Terminfo Capability Adapter |
| `tparam.c` | 286 | 0 | 5 (`cm.c`, `dispnew.c`, `term.c`, `termcap.c`, `terminfo.c`) | 1 (`cm.c`) | TUI Escape-Parameter Formatter |
| `vm-limit.c` | 201 | 0 | 0 | 1 (`emacs.c`) | Process Memory-Limit Warning Guard (`ralloc`/`gmalloc` optional) |
| `emacsgtkfixed.c` | 210 | 0 | 2 (`gtkutil.c`, `pgtkterm.c`) | 1 (`gtkutil.c`) | PGTK Widget Adapter (GUI-only) |
| `ftcrfont.c` | 827 | 0 | 0 | 1 (`pgtkfns.c`) | Cairo/FreeType Font Backend (GUI-only) |
| `hbfont.c` | 612 | 0 | 0 | 0 (linked via `Makefile.in:486`) | HarfBuzz Font Shaping Backend (GUI-only) |

**Observation:** Notice that `7` of the `80` V3 passport files (`bidi.c`, `ftfont.c`, `gtkutil.c`, `intervals.c`, `itree.c`, `pgtkterm.c`, `regex-emacs.c`) also define `0` `DEFUN`s. Thus **`22` of the `97` active Linux C-files (`22.7%`) are zero-`DEFUN` implementation/adapter units** — any decomposition method operating solely on `DEFUN` lists misses nearly a quarter of the active codebase.

### 1.3 Historically Dropped Cross-Cutting Layers (Quantified Scale)

Prior top-down 6-module drafts treated these domains as side notes or dropped them completely. Actual active Linux scope:

| Cross-Cutting Layer | Representative Active Linux Files | Files | `DEFUN`s | Share of 1,525 | LOC |
|---|---|---:|---:|---:|---:|
| Input / Command-Loop / Keymaps / Macros | `keyboard.c` (38), `keymap.c` (29), `minibuf.c` (24), `cmds.c` (7), `macros.c` (6), `callint.c` (4), `menu.c` (3) | 7 | 111 | 7.3% | 25,129 |
| Coding / Mule / Char-Tables / Case-Tables | `coding.c` (34), `charset.c` (23), `chartab.c` (13), `category.c` (13), `casefiddle.c` (11), `character.c` (10), `composite.c` (6), `casetab.c` (5), `ccl.c` (5), `bidi.c` (0) | 10 | 120 | 7.9% | 27,463 |
| Built-in Native Codecs, Data & FFI | `treesit.c` (58), `gnutls.c` (19), `sqlite.c` (17), `image.c` (12), `lcms.c` (8), `dbusbind.c` (6), `json.c` (4), `xml.c` (3), `decompress.c` (2), `sound.c` (2), `emacs-module.c` (1), `dynlib.c` (0) | 12 | 132 | 8.7% | 32,726 |
| Concurrency / Timers / Event Loop / OS IO | `process.c` (64), `thread.c` (21), `inotify.c` (5), `gfilenotify.c` (4), `callproc.c` (3), `atimer.c` (1), `sysdep.c` (1), `systhread.c` (0) | 8 | 99 | 6.5% | 19,711 |
| Observability / Diagnostics / Dump / NativeComp | `term.c` (20), `comp.c` (15), `profiler.c` (9), `terminal.c` (9), `doc.c` (6), `emacs.c` (5), `pdumper.c` (4) | 7 | 68 | 4.5% | 23,184 |
| GUI / PGTK / Fonts / Faces / Fringe | `pgtkfns.c` (39), `xfaces.c` (33), `font.c` (25), `pgtkselect.c` (8), `fontset.c` (7), `fringe.c` (4), `pgtkmenu.c` (2), `pgtkim.c` (1), `textconv.c` (1), + 6 zero-`DEFUN` backends (`pgtkterm.c`, `gtkutil.c`, `emacsgtkfixed.c`, `ftfont.c`, `ftcrfont.c`, `hbfont.c`) | 15 | 120 | 7.9% | 47,685 |

Together, these six historically neglected or conflated layers account for **`650` of `1,525` active Linux `DEFUN`s (`42.6%`)** and **`175,898` of `331,055` LOC (`53.1%`)**. Any decomposition algorithm that drops or merges them into a catch-all `misc` or `core` bucket invalidates nearly half the product surface.

---

## 2. Evaluation of Four Distinct Bottom-Up Decomposition Methodologies (`RQ-B1`, `RQ-B2`)

No target module count (such as 6 or 8) is assumed. Each methodology is evaluated on: (a) how it extracts graph structure using **verified available host tools** (`gcc`, `clang 23.1.7`, `clang-query`, `nm`, `objdump`, `readelf`, `llvm-objdump`, `python3`; **NO** `ctags`, `cscope`, `perf`, `ltrace`, `bpftrace`, `uftrace`), (b) which coupling signals it captures, (c) empirical probe behavior on real Emacs 32.0.50 data, and (d) explicit **Failure Modes** for Task 04 adversarial dissection.

---

### Method D1 — Static C Call-Graph & Shared Global/Struct State Coupling (`emacs/src/*.c`)

#### Mechanism & Host-Feasible Extraction Stack
1. **Regex / Lexer Source Extraction** (fast, approximate, zero build flags needed): extracts `DEFUN` macros, `F*(` calls, `#include` edges, and global/struct token occurrences across all 97 files in `< 1 s`.
2. **Clang AST / `clang-query` Extraction** (exact, macro-aware, available via `clang 23.1.7` + `clang-query`): parses preprocessed translation units (using the flags from a read-only `compile_commands.json` generated without modifying `emacs/`) to resolve:
   - True direct calls across ALL **`5,429`** defined ELF code symbols (not just `2,197` `F*` functions — capturing internal helpers like `set_buffer_internal`, `adjust_markers_for_insert`, `update_face_from_frame_parameter`).
   - Exact read/write field accesses (`MemberExpr`) against core structs (`struct buffer`, `struct window`, `struct frame`, `struct coding_system`, `struct interval`, `struct itree_node`, `struct thread_state`).
   - Exact `#ifdef` active branch evaluation per build profile (`--without-x` vs PGTK).
3. **ELF Binary Symbol & Relocation Graph** (`nm` + `objdump -d` / `llvm-objdump` on unstripped `emacs-32.0.50`): extracts true post-inlining, post-`#ifdef` direct `call` edges between all `5,429` `t/T` functions and `d/D/b/B` global variables, zero preprocessor guessing, though it misses `--without-x`-excluded GUI files (`pgtk*`, `gfilenotify.c`, etc.).

#### Candidate Graph Clustering Algorithms
- **Tarjan Strongly Connected Components (SCC):** condenses directed call graphs into a DAG of maximal mutually recursive components. Good for exposing architectural cycles; terrible for partitioning when a single mega-SCC forms.
- **Louvain / Leiden Modularity Optimization:** partitions weighted undirected graphs to maximize intra-community edge density relative to a null model. Leiden guarantees well-connected communities (unlike Louvain, which can emit disconnected clusters). Vulnerable to the **resolution limit** (merging small coherent codecs like `xml.c` [3 `DEFUN`s] + `decompress.c` [2 `DEFUN`s] into unrelated giants).
- **Infomap (Map Equation):** minimizes description length of a random walk over directed weighted call graphs — naturally respects call direction and identifies information-trapping subsystems better than symmetric modularity.
- **Normalized Min-Cut / Spectral Partitioning:** separates balanced subgraphs minimizing cut-edge weight divided by cluster volume. Forces a caller-chosen `k` (violates bottom-up discovery unless `k` is swept by eigengap) and tends to slice thin utility bridges.

#### Empirical Probe Findings on GNU Emacs 32.0.50 (97 Active Linux C-Files)
Running a read-only `F* -> F*` call-graph + shared-state token probe across all 97 files produced **`568` internal `F*` references, `4,337` cross-file `F*` references, and `504` unique directed file edges**:

- **Tarjan SCC Collapse:** `total_sccs = 50`, `non_trivial = 1`, **`largest_scc_size = 48` of `97` files!** Nearly half the entire active codebase — spanning `alloc.c`, `buffer.c`, `coding.c`, `comp.c`, `dispnew.c`, `emacs-module.c`, `eval.c`, `fileio.c`, `font.c`, `frame.c`, `gnutls.c`, `keyboard.c`, `keymap.c`, `lread.c`, `macros.c`, `pgtkfns.c`, `process.c`, `search.c`, `textprop.c`, `thread.c`, `treesit.c`, `undo.c`, `window.c`, `xdisp.c`, `xfaces.c` — collapses into **one irreducible SCC**.
- **Top Cross-File `F*` Edges Expose Hub Noise vs True Domain Coupling:**

| Source File | Target File | Call Sites | Dominant `F*` Symbol(s) | Signal Type |
|---|---|---:|---|---|
| `sysdep.c` | `alloc.c` | 269 | `Fcons` (269/269) | **Hub noise** (universal Layer-0 allocator, NOT domain coupling) |
| `keyboard.c` | `data.c` | 93 | `Fsymbol_value`, `Fset`, type checks | Mixed (VM symbol access from input loop) |
| `xdisp.c` | `textprop.c` | 86 | `Fget_char_property` (28), `Fget_text_property` (24), `Fnext_single_property_change` (9), `Fnext_single_char_property_change` (7), `Fadd_text_properties` (7) | **True high-signal domain coupling** (display reads/walks buffer intervals) |
| `keyboard.c` | `alloc.c` | 77 | `Fcons`, `Flist`, `Fmake_*` | **Hub noise** |
| `minibuf.c` | `data.c` | 73 | symbol/value helpers | Hub noise |
| `comp.c` | `fns.c` | 63 | sequence/hash/list utilities | Hub noise (`fns.c` fan-in = 67) |
| `frame.c` | `alloc.c` | 63 | allocator helpers | Hub noise (`alloc.c` fan-in = 71) |
| `frame.c` | `fns.c` | 58 | alist/plist/seq helpers | Hub noise |

- **Highest Fan-In Hubs (of 96 possible caller files):** `alloc.c` (`71`), `fns.c` (`67`), `data.c` (`57`), `buffer.c` (`30`), `editfns.c` (`25`), `fileio.c` (`23`), `textprop.c` (`20`), `eval.c` (`18`), `lread.c` (`16`).
- **Highest Fan-Out Orchestrators (of 96 possible callee files):** `keyboard.c` (`18`), `xdisp.c` (`17`), `callint.c` (`14`), `editfns.c` (`14`), `bytecode.c` (`13`), `fns.c` (`13`), `keymap.c` (`13`), `process.c` (`13`), `window.c` (`13`).
- **Shared Global/Struct State Contamination:**
  - `specpdl` (`record_unwind_protect`, `unbind_to`): **`56/97` files**
  - `current_buffer` / `BVAR` / `BUF_*`: **`50/97` files**
  - `struct buffer`: **`35/97` files**
  - `struct frame` / `selected_frame`: **`34/97` files**
  - `struct window` / `selected_window`: **`24/97` files**
  - `struct Lisp_Symbol` / `Vobarray`: **`15/97` files**
  - `struct interval`: **`12/97` files**
  - `struct coding_system`: **`9/97` files**
  - `kboard` / `command_loop_1`: **`10/97` files**
  - `struct thread_state`: **`10/97` files**
  - `struct face`: **`10/97` files**
  - `struct itree_node`: **`7/97` files**
  - `struct Lisp_Process`: **`5/97` files**
  - `regex_state` (`search_regs`, `re_match_object`): **`3/97` files**

Notice the sharp contrast: **focused domain structs** (`regex_state`: 3 files, `struct Lisp_Process`: 5, `struct itree`: 7, `struct coding_system`: 9, `kboard`: 10, `struct thread_state`: 10, `struct face`: 10) yield crisp boundaries, while **ambient C globals** (`specpdl`: 56, `current_buffer`: 50, `alloc.c`: 71, `fns.c`: 67) act as gravity wells fusing everything together.

#### Failure Modes (Method D1)
- **FM-D1.1 — Legacy 1985 Monolith Preservation:** Static call-graphs reflect where 1985 Emacs happened to place functions (`keyboard.c`: 15,302 LOC mixes event polling, command dispatch, `kboard` state, `quit-flag` handling, key-echoing, and idle timers; `fns.c`: 7,013 LOC mixes hash tables, sequences, base64, SHA/MD5 digests, locale collation, and `require` support; `editfns.c`: 5,007 LOC mixes point/region edits, time formatting, user identity, and text properties). Clustering at file granularity inherits every historical tangle.
- **FM-D1.2 — Universal-Hub Gravity Well (Mega-SCC):** Without stripping or stratifying Layer-0 hubs (`alloc.c`, `data.c`, `fns.c`, `specpdl`, `current_buffer`), Tarjan SCC collapses **48/97 files** into one blob, and modularity/Infomap assign unrelated subsystems to whichever hub they call most (`sysdep.c -> alloc.c: 269` calls to `Fcons`!).
- **FM-D1.3 — Indirect Call, Hook & Bytecode-Opcode Blindness:** Static C call-graphs miss `Ffuncall` / `call_n`, Elisp hook lists (`Vrun_hooks`: 21 call sites across C; `Vpost_gc_hook`, `Vfirst_change_hook`, `Vpost_command_hook`, `Vsignal_hook_function`), function-pointer vtables (terminal drivers, font drivers, image loaders, `file-name-handler-alist`), and bytecode-opcode dispatch inside `bytecode.c` (`fan_in = 0` in the `F*` graph despite executing most Elisp code!).
- **FM-D1.4 — Resolution Limit Drops Small Critical Codecs:** Modularity maximization absorbs small cohesive native-codec files (`xml.c`: 3 `DEFUN`s, `decompress.c`: 2, `atimer.c`: 1, `emacs-module.c`: 1, `json.c`: 4) into adjacent large communities, erasing their clean FFI isolation boundaries.
- **FM-D1.5 — Unweighted Call-Site Count != Runtime Cost:** One call site inside `xdisp.c`'s glyph loop can dominate 90% of CPU time, while 50 error-formatting `Fcons` sites in `sysdep.c` run once per process crash. Static degree cannot distinguish hot zero-copy inner loops from cold error paths.
- **FM-D1.6 — Build-Profile Blindness in Binary-Only (`nm`/`objdump`) Mode:** Analyzing `emacs-32.0.50` alone omits all ~100 PGTK GUI `DEFUN`s and `gfilenotify.c` (`4` `DEFUN`s), plus `15` zero-`DEFUN` files if not tracked via object/source manifests.

---

### Method D2 — Dynamic E2E Trace Co-Occurrence & Data-Flow Coupling Clustering

#### Mechanism & Audit of Existing `GLOBAL_ARCHITECTURE_ATLAS.json`
The existing coupling graph in `e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.json` (generated by `scripts/e2e_xray/xray_runner.py:132-217`) attempts to classify dynamic coupling into `TIGHT_SAME_ISOTOPE_KERNEL` vs `LOOSE_OR_ASYNC_BOUNDARY`. **Direct code inspection exposes four severe defects in the current D2 implementation:**

1. **Pre-Labeled 10-Bucket Heuristic (NOT Bottom-Up Discovery):** `classify_entity()` (`xray_runner.py:132-153`) uses hardcoded substring matching into exactly 10 fixed buckets (`ElispHeap_GC`, `Subprocess_Git`, `VFS_Files_Loader`, `Syntax_FontLock`, `Regex_Search`, `Overlays_Sections`, `TextProperties`, `BufferText_Markers`, `Reader_Compiler`, `ElispVM_Eval`). Every unmatched symbol silently falls through to `ElispVM_Eval`.
2. **Substring Collisions Corrupt Attribution:** `"read"` maps `read-char` / `read-from-minibuffer` / `thread-yield` (if containing `read`) into `Reader_Compiler`; `"file-"` catches `file-notify-*` and even `profile-report` into `VFS_Files_Loader`; `"load"` catches `autoload`/`unload-feature`.
3. **Coarse Step-Level Co-Occurrence (`min(count_A, count_B)`):** `build_data_coupling_graph()` (`xray_runner.py:180-194`) sums operation counts across an **entire E2E step** and adds `min(cntA, cntB)` as `hot_ops_cooccur` for every pair active in that step (`>= 50` calls). Two completely unrelated subsystems invoked sequentially inside the same step appear tightly coupled!
4. **Hardcoded Boundary Verdicts:** `xray_runner.py:198-199` explicitly hardcodes `if ("Subprocess_Git" in (a, b)) or ("VFS_Files_Loader" in (a, b) and w["ops_cooccur"] < 500): return "LOOSE_OR_ASYNC_BOUNDARY"`. The algorithm cannot discover whether a boundary is loose or tight — it repeats its own `if`-statement.

#### What a Genuine Bottom-Up D2 Pipeline Requires
To perform honest dynamic co-occurrence & data-flow clustering over **real un-bucketed primitives** (no `classify_entity()` pre-labels):
1. **Primitive-Level Nodes (`1,412` live `--without-x` + PGTK primitives):** build the node set strictly from observed `subr-primitive-p` / DWARF `F*` / bytecode-opcode trace events across expanded multi-contour workloads (`--batch`, interactive 80x24 PTY, `--daemon`+`emacsclient`, `.so` C-ABI v32 + threads, negative/durability paths).
2. **True Temporal & Data-Flow Edges (Replacing Step-Level `min(A, B)`):**
   - **Directed Call-Stack Adjacency** (`caller -> callee` weighted by inclusive CPU samples, allocation bytes, and call frequency).
   - **Sliding-Window Temporal Co-Occurrence** (Pointwise Mutual Information `PMI(a, b) = log(P(a, b) / (P(a) P(b)))` over small execution windows, e.g., `k = 16` events or `1 ms`, so ambient `cons`/`car`/`eq` operations don't flood every edge).
   - **Buffer/Object Data-Flow Edges** (shared live object/buffer ID read after write across two primitives: e.g., `put-text-property` -> `get-text-property` -> `re-search-forward` -> `parse-partial-sexp` sharing the same buffer ID and overlapping `[beg, end)` span).
3. **Edge-Transition Cost Classification:** separate `TIGHT_ZERO_COPY_KERNEL` from `LOOSE_ASYNC_OR_FFI` using **measured** per-call duration, syscall boundary crossings (`strace` correlation), and data-volume-to-call-count ratio — zero hardcoded module-name `if`s.

#### What the Current Atlas Actually Shows (Valid Physics vs Blind Spots)
Even with its flawed 10-bucket projection, the 33-scenario `--batch` corpus demonstrates real hot-path clustering signal *within the covered editing contour*:
- `Regex_Search <-> TextProperties`: `702,370` co-occurrences across `31` scenarios (`27` tight votes).
- `Regex_Search <-> Syntax_FontLock`: `518,054` co-occurrences across `25` scenarios (`22` tight votes).
- `Syntax_FontLock <-> TextProperties`: `249,162` co-occurrences across `25` scenarios (`19` tight votes).
- `BufferText_Markers <-> Regex_Search`: `104,172` co-occurrences across `30` scenarios (`15` tight votes).
- Meanwhile `ElispVM_Eval <-> VFS_Files_Loader` has the **highest `score_sum` (`34,103.7`)** across `33` scenarios yet `0` tight votes (driven by `4.51M` `openat`-dominated syscalls during `require`/`load` — a genuine async/OS boundary when measured by syscall cost per call).
- **Critical absence:** Input/Keymaps/Macros, Coding/Mule/CharTables, Threads/Timers, SQLite/JSON/XML/TLS/Zlib/TreeSitter, and GUI/PGTK are **virtually invisible** in `GLOBAL_ARCHITECTURE_ATLAS.json` (`ElispHeap_GC <-> ElispVM_Eval` appears in only `1` scenario with score `7.5`!), proving why D2 **cannot** own the full `1,525`-`DEFUN` partition alone.

#### Failure Modes (Method D2)
- **FM-D2.1 — Severe Coverage Blindness (Cold & Uncovered Primitives):** In current traces, `xray_probe.el` watches only `26/1,412` C-primitives (`98.2%` blind), `150/305` working Doom packages (`49.2%`) are absent, and `0/4` non-batch contours exist. Pure D2 leaves ~`1,000+` real C-primitives **completely orphaned or unassignable**.
- **FM-D2.2 — Batch-Mode Selection Bias & Workload Overfitting:** Clustering on `--batch` traces exaggerates `require`, `re-search-*`, and `parse-partial-sexp` while erasing redisplay, PTY input, `recursive-edit`, `emacsclient` IPC, timers, threads, and GTK events. Adding one heavy workload (e.g., `deflate--find-match` at `533.5 ms` in the current atlas) skews edge weights globally.
- **FM-D2.3 — Spurious Step-Level Co-Occurrence & Catch-All Leakage:** Coarse co-occurrence (`min(cntA, cntB)` per step) fabricates tight edges between sequential unrelated phases (e.g., `BufferText_Markers <-> VFS_Files_Loader`), and any heuristic fallback bucket (`ElispVM_Eval`) turns into an invisible trash drawer hiding real subsystems.
- **FM-D2.4 — Zero Visibility into Bytecode-Opcode & C-to-C Paths:** Hot primitives compiled to dedicated opcodes (`car`, `cdr`, `cons`, `point`, `goto-char`, `insert`, `concat`, `aref`, `aset`) or internal C helpers (`15` omitted zero-`DEFUN` files + `7` V3 zero-`DEFUN` files = `22` files) vanish from Elisp-level tracing.
- **FM-D2.5 — Non-Determinism & Unstable Boundaries Across Trace Updates:** Adding a new E2E scenario (e.g., SQLite-heavy or Magit-heavy) can cause modularity clustering to merge or split existing modules, churning architecture boundaries whenever tests change.

---

### Method D3 — State-Authority / Data-Ownership Partitioning (Clean-Room Isotope Boundaries)

#### Mechanism
Instead of clustering by 1985 C-file location (D1) or by what happened to run in today's batch traces (D2), D3 assigns every `DEFUN` (and every zero-`DEFUN` helper file) to **exactly one authoritative owner** based on **which core mutable state / invariant representation it owns and is allowed to mutate**:

- **Rule 1 (Single Writer Authority):** Every mutable runtime structure (e.g., heap/cons/symbol table, bytecode/eval stack & `specpdl`, buffer gap-buffer + markers + narrowing, interval/text-property tree, overlay interval tree, syntax/regex scratch state, keymap/kboard/macro ring, coding/charset/char-table state, window/frame tree, process/pipe/thread/timer table, external codec handle such as SQLite/tree-sitter/TLS/XML/JSON/zlib) has **exactly one owning module**.
- **Rule 2 (Split Mixed Legacy C-Files by State Authority):** A 1985 C-file is NOT an indivisible atom. For example:
  - `fns.c` (`104` `DEFUN`s) splits cleanly into: sequence/list/hash operations (Layer-0 value/collection kernel), cryptographic digests/base64/encodings (pure stateless codecs), locale/collation (`Coding/Mule/CharTables`), and `require`/`feature` hooks (loader/module layer).
  - `editfns.c` (`80` `DEFUN`s) splits into: point/region/narrowing mutation (Buffer authority), buffer-local `save-excursion`/`save-restriction` unwind guards (Eval/Unwind ↔ Buffer capability), wall-clock/user/system metadata (OS/Host adapter), and `propertize`/char-property helpers (Interval/TextProp authority).
  - `keyboard.c` (`38` `DEFUN`s, `15,302` LOC) splits into: `kboard` + command-loop state machine + input-event queue (Input/Command-Loop authority), `this-command`/`last-command`/hooks dispatch (Eval capability callback), and raw TTY/OS pollfd waiting (OS EventLoop adapter).
  - `buffer.c` (`54` `DEFUN`s) separates buffer text/gap/markers/narrowing from `overlay-tree` (`itree`) ownership and buffer-local variable slot redirection (`Vobarray`/Symbol authority).
- **Rule 3 (Strict Acyclic Layering + Cycle-Breaking Rules):**
  To prevent the 48-file mega-SCC observed in D1, D3 mandates **four mechanical cycle-breaking rules**:
  1. **Layer-0 Value, Allocator & Pure-Algorithm Stratification:** universal value representations (`Lisp_Object`, conses, strings, vectors, symbols, bignums, `sort.c`, `doprnt.c`) sit at Layer 0 with **zero upward dependencies**. That eliminates `sysdep.c -> alloc.c: 269` (`Fcons`), `alloc.c` (`fan_in = 71`), `fns.c` (`fan_in = 67`), and `data.c` (`fan_in = 57`) as cycle creators immediately.
  2. **Pure Core vs Effectful/Hook Shell Split:** mutations that trigger Elisp hooks (`after-change-functions`, `Vfirst_change_hook`, `Vpost_gc_hook`, `Vsignal_hook_function`, `Vrun_hooks`: 21 C sites) emit typed change/event records or invoke an **injected `EvalCallback` trait/interface** supplied at bootstrap rather than importing the Eval VM directly.
  3. **Capability Traits / Inverted Dependency Injection (DIP):** low-level layers that need buffer-local values, error signaling (`Fsignal`), or `specpdl` unwinding depend on a minimal narrow trait interface (`SignalSink`, `UnwindScope`, `HookDispatcher`, `FileHandlerHook`) implemented by the higher-level runtime, turning cycles into a strict DAG.
  4. **Explicit Adapter Isolation for FFI & Platform Backends:** every C-library codec (`sqlite.c`, `json.c`, `xml.c`, `gnutls.c`, `decompress.c`, `treesit.c`, `image.c`, `lcms.c`, `dbusbind.c`, `dynlib.c`, `emacs-module.c`, `sound.c`) and OS/GUI backend (`pgtk*`, `inotify.c`, `gfilenotify.c`, `systhread.c`, `termcap.c`, `terminfo.c`, `tparam.c`, `cm.c`, `emacsgtkfixed.c`, `ftcrfont.c`, `hbfont.c`) sits on leaf edges communicating through value/buffer-slice views rather than direct mutable pointer poking.

#### Per-Step Multi-Owner E2E Attribution
Because a real Emacs E2E step (e.g., `font-lock-fontify-region` or `magit-status`) invokes multiple state authorities, D3 tracks **multi-owner attribution** per step as a sparse normalized vector `{authority_id: (inclusive_cpu_ms, alloc_bytes, op_calls, state_writes)}` rather than forcing one step into one module. A single-step workflow like Magit refresh naturally lights up `Eval`, `BufferText`, `TextProperties`, `Overlays`, `Regex`, `Subprocess`, and `VFS` with exact non-zero ownership shares summing to 100%.

#### Failure Modes (Method D3)
- **FM-D3.1 — Over-Fragmenting Hot Zero-Copy Inner Loops:** Pure state-authority separation can split tightly coupled runtime pairs across abstract trait/interface boundaries (e.g., `xdisp.c <-> textprop.c`: `86` static calls; `Regex_Search <-> TextProperties`: `702k` dynamic co-occurrences; `Syntax_FontLock <-> Regex_Search`: `518k` co-occurrences; `BufferText_Markers <-> Regex_Search`: `104k` co-occurrences). If Bloodmacs/Isotope puts dynamic dispatch, copying, or FFI marshaling between Buffer text, Interval trees, Regex scanning, and Syntax parsing, it recreates Bloodmacs v1's catastrophic **405x slowdown** (`xdisp.c` `c-mode` editing).
- **FM-D3.2 — Subjective / Ambiguous Dual-Authority Primitives:** Many real Emacs `DEFUN`s legitimately touch two state authorities atomically (e.g., `decode-coding-region` mutates Buffer bytes AND reads `struct coding_system`; `insert-file-contents` mutates Buffer bytes, Markers, Intervals, AND invokes VFS + Coding + `file-name-handler-alist`; `replace-match` reads Regex `search_regs` AND mutates Buffer bytes/case-table/markers). Without an explicit tie-breaking rule (primary mutated state > secondary read state > coordinating orchestrator), different engineers assign the same `DEFUN` differently.
- **FM-D3.3 — "Trait Soup" / Over-Abstraction Entropy:** Breaking every cycle in Emacs's naturally re-entrant semantics (`specpdl` in `56/97` files, `current_buffer` in `50/97` files) via dozens of tiny single-method capability traits increases indirection, obscures execution flow, and invites premature generic plumbing.
- **FM-D3.4 — Cold/Hidden Zero-`DEFUN` Helpers Risk Orphanage:** Because D3 is framed around state-owning `DEFUN`s, pure stateless algorithmic files (`sort.c`, `doprnt.c`, `tparam.c`, `cm.c`, `scroll.c`, `region-cache.c`) and conditional build files (`gfilenotify.c`, `hbfont.c`, `ftcrfont.c`) can be misclassified or dumped into a hidden `util`/`misc` bucket unless zero-`DEFUN` ownership is explicitly audited.
- **FM-D3.5 — Re-Entrancy Semantic Drift Under Strict Single-Writer Locks:** Splitting `Buffer`, `Eval`, and `Hooks` into isolated single-writer components can accidentally break Emacs's re-entrant invariants (e.g., `after-change-functions` modifying the same buffer or calling `narrow-to-region` mid-`insert`, or `C-g` `quit` unwinding `specpdl` through 4 subsystems simultaneously).

---

### Method D4 — Hybrid State-Authority + Dynamic-Hotpath Affinity + Explicit Cross-Cutting Layer Guard

#### Mechanism
D4 combines D3 (complete static state-authority assignment for all `1,525` `DEFUN`s and all `97` active Linux C-files) with D2 (measured dynamic hot-path coupling and syscall-cost profiling) and D1 (exact `clang`/ELF symbol + preprocessor verification) while imposing **hard mechanical anti-drop guards** (`RQ-B3`):

1. **Step 1 — Authoritative Static Universe (D1 AST/ELF, Zero Drops):** Enumerate every active Linux translation unit (`97` files, incl. the `17` omitted files and `22` zero-`DEFUN` files), every real `DEFUN` (`1,525` comment-stripped; separating `1,410` live `--without-x` + `2` internal `Aligned_Lisp_Subr` watchers, `~98-100` PGTK GUI, `~10` debug/checking flags, `4` `gfilenotify`, `3` dead/wrong-OS), and every `C`-level hook global (`Vrun_hooks`, `Vpost_gc_hook`, `Vfirst_change_hook`, etc.).
2. **Step 2 — Single-Writer State-Authority Assignment (D3 Core):** Assign every `DEFUN` (splitting bloated legacy files like `fns.c`, `editfns.c`, `keyboard.c`, `buffer.c` — zero 1985 file dogma) and every zero-`DEFUN` file to its primary mutable state owner, creating a **candidate leaf-level authority map** (potentially 12–20+ fine-grained authorities — NOT forced to 6 or 8).
3. **Step 3 — Dynamic Hot-Path Co-Location vs Boundary Separation (D2 Empirical Pass):** Measure cross-authority edge traffic on real multi-contour Open + Holdout E2E workloads (once Track A expands beyond `--batch` and `26`-op advice!):
   - **Co-locate (or grant zero-copy direct slice/view access)** ONLY when two authorities exhibit **high-frequency, sub-microsecond, zero-syscall bidirectional coupling** on hot inner loops (e.g., `BufferText_Gap`, `Markers`, `TextProp_Intervals`, `Regex_Search`, `Syntax_Scan` sharing an immutable read-only `GapSliceView` + direct bitmask/span scan without copying or trait-object boxing).
   - **Keep strictly decoupled** across clean value/async/handle boundaries whenever calls cross syscalls, spawn subprocesses, serialize bytes, invoke C FFI libraries, or run infrequently (`VFS`, `Subprocess`, `SQLite`, `TreeSitter`, `TLS`, `XML`, `JSON`, `Zlib`, `Images`, `DBus`, `PGTK`, `emacs-module.h` v32).
4. **Step 4 — Explicit Mechanical Cross-Cutting Layer Guard (`RQ-B3`):** Enforce six mandatory **non-collapsible layer assertions** in CI/audit scripts before any partition is accepted (details in Section 3 below): no module merger driven by modularity or hotpath affinity is permitted to swallow or drop any of the six cross-cutting domains.
5. **Step 5 — Strict Acyclicity & Explicit Cycle Resolution (`RQ-B4`):** Run Tarjan SCC on the **resulting module-level dependency graph** (after Stratification + DIP traits + Hook event bus). Gate passes ONLY when `non_trivial_sccs == 0` (or every intentional co-located kernel cluster is explicitly declared as a single physical compilation unit with an internal DAG invariant).

#### Failure Modes (Method D4)
- **FM-D4.1 — Premature Co-Location Risk (Over-Merging into a New Monolith):** If the hot-path co-location threshold is set too low (or uses raw unnormalized `ops_cooccur` like current `xray_runner.py`), D4 slides straight back into D1's giant kernel blob — merging `Buffer`, `Eval`, `Regex`, `Syntax`, `TextProperties`, `Overlays`, and `Redisplay` into one untestable god-module.
- **FM-D4.2 — Circular Dependency on Track A Coverage:** Step 3 depends on real multi-contour dynamic traces (interactive PTY, daemon, `.so` + threads, PGTK, codecs). Until Track A delivers those traces, D4 can over-optimize for `--batch` editing hotspots while keeping `Input`, `Coding`, `Threads`, and `Codecs` purely static (uncalibrated cold assumptions).
- **FM-D4.3 — Complexity & Governance Overhead:** Maintaining three synchronized data views (D1 AST/ELF ground truth + D3 state-authority map + D2 dynamic edge metrics) risks drift if the mapping lives in hand-edited Markdown rather than a single deterministic checked manifest (`module_ownership.json` / `.yaml`).
- **FM-D4.4 — Cross-Cutting Guard Can Become Artificial Proliferation:** If the `RQ-B3` guard forces separate heavyweight subsystems for tiny single-file layers (e.g., forcing `decompress.c` [2 `DEFUN`s] and `xml.c` [3 `DEFUN`s] to each carry full independent plugin scaffolding), boilerplate entropy rises unless cohesive peers share a lightweight codec-family contract.
- **FM-D4.5 — Hot-Path View Leakage Undoes Ownership Hygiene:** Allowing "zero-copy read-only views" between co-located kernel authorities makes it easy for engineers to silently widen them into mutable backdoors (recreating C's `current_buffer` 50-file mutation sprawl inside Blood).

---

## 3. Mechanical Criteria Preventing Dropped Cross-Cutting Layers (`RQ-B3`)

Prose reminders ("don't forget Coding or Input!") failed in prior drafts (`BS-06`). Track B defines **six deterministic, machine-checkable invariants** evaluated against the full manifest of `97` active Linux C-files + `1,525` real `DEFUN`s + `C` hook globals:

| Guard ID | Mandatory Cross-Cutting Layer | Concrete Membership Anchor (Seed Files / Primitives) | Mechanical Pass Criterion (`exit 0`) |
|---|---|---|---|
| **XC-01** | **Input, Command-Loop, Keymaps & Macros** | `keyboard.c`, `keymap.c`, `callint.c`, `macros.c`, `cmds.c`, `minibuf.c`, `menu.c` (`111` `DEFUN`s) | Must have dedicated top-level owner(s); `0` of its `111` `DEFUN`s placed in `Eval`, `Display`, or `misc`; must expose explicit `recursive-edit`, `C-g` quit-flag, and `kboard` macro recording ownership. |
| **XC-02** | **Coding, Mule, Char-Tables & Case-Tables** | `coding.c`, `charset.c`, `chartab.c`, `category.c`, `casefiddle.c`, `character.c`, `composite.c`, `casetab.c`, `ccl.c`, `bidi.c` (`120` `DEFUN`s) | Dedicated owner(s) explicitly separating raw non-UTF-8 byte tags (`0x3FFF80..0x3FFFFF`), coding-system state, char-table inheritance, and case-folding from `VFS` and `Buffer` gap bytes. |
| **XC-03** | **Built-in Native Codecs, Data & FFI** | `treesit.c`, `gnutls.c`, `sqlite.c`, `image.c`, `lcms.c`, `dbusbind.c`, `json.c`, `xml.c`, `decompress.c`, `sound.c`, `emacs-module.c`, `dynlib.c` (`132` `DEFUN`s) | Each external-library codec declared with an explicit **leaf FFI boundary** (`0` direct mutable access to `struct buffer` or `specpdl`; communicates via slices/values/handles) and explicit feature-flag oracle test status. |
| **XC-04** | **Concurrency, Threads, Timers & Event Loop** | `process.c`, `thread.c`, `inotify.c`, `gfilenotify.c`, `callproc.c`, `atimer.c`, `sysdep.c`, `systhread.c` (`99` `DEFUN`s) | Dedicated unified event-loop/poll/timer + cooperative-GIL thread authority; `gfilenotify.c` (`4` `DEFUN`s) and `systhread.c` (`0` `DEFUN`s) explicitly attached, never dropped. |
| **XC-05** | **Built-in Observability, Dump & Extension Hooks** | `profiler.c`, `doc.c`, `pdumper.c`, `comp.c`, `emacs.c`, `term.c`, `terminal.c` (`68` `DEFUN`s) + all `V*_hook` / `V*_functions` C globals (`Vrun_hooks` has 21 C sites) | Explicit single owner for hook-dispatch contract, profiler sampling, pdumper snapshot/restore roots, and doc/native-comp metadata; every C-level hook symbol mapped to its emitter and sink. |
| **XC-06** | **GUI / PGTK, Fonts, Faces & Build-Flag Separation** | `pgtk*`, `gtkutil.c`, `emacsgtkfixed.c`, `font*.c`, `ft*font.c`, `hbfont.c`, `xfaces.c`, `fringe.c`, `textconv.c` (`120` `DEFUN`s) | Cleanly split behind a headless display/terminal trait (`--without-x` vs future pinned 32.0.50 PGTK oracle); `0` GUI stdout leaks; every absent `DEFUN` tagged as `pgtk-gui`, `debug-flag`, `alt-backend`, or `non-linux-dead`. |

### Universal Zero-Orphan & Anti-Misc Assertions
For ANY proposed decomposition `P` (regardless of whether `P` discovers `10`, `14`, or `22` modules):
1. **Exact Conservation Law (Primitives):** `sum(|m.defuns| for m in P) == 1,525` AND pairwise disjoint (`0` duplicates, `0` orphans, `0` `"testme"` comment artifacts). Plus `2` internal `Aligned_Lisp_Subr` GC watchers explicitly owned by the GC/Allocator authority (`1,410 + 2 = 1,412` live `--without-x` `S*` symbols).
2. **Exact Conservation Law (Files):** `sum(|m.source_files| for m in P) == 97` active Linux C-files (`80` V3 + `17` omitted, including all `22` zero-`DEFUN` implementation/adapter files).
3. **Anti-Catch-All (`misc` / `util` / `core_dump`) Guard:** Reject any module whose name or primitive set lacks a single coherent state-authority invariant, OR any module containing >20% unrelated state tokens (e.g., mixing `VFS` + `Regex` + `Keymaps`), OR any catch-all fallback branch like `xray_runner.py`'s `return "ElispVM_Eval"`.
4. **Separate Platform Legacy Registry:** The `12` `platform_x11_legacy` (`106` `DEFUN`s), Windows (`19`), Android (`9`), Haiku (`8`), macOS (`8` `.m` + `kqueue.c`), and MS-DOS (`2`) files are explicitly logged as `out-of-scope-platform` — never silently mixed or ignored.

---

## 4. Acyclicity, GUI Boundary & Multi-Owner E2E Verification (`RQ-B4`)

### 4.1 Acyclicity Verification Protocol
1. **Build the Directed Dependency Graph at Module Granularity** from three edge sources combined: (a) static `clang-query` / ELF calls (`t/T` symbols), (b) mutable struct-field writes (read-only immutable views allowed downward only via explicit contract), and (c) Elisp hook/callback invocations.
2. **Run Tarjan SCC Verification:**
   - **Hard Fail:** Any SCC of size `>= 2` across distinct top-level modules (`non_trivial_sccs > 0`).
   - **Allowed Escape Hatch (Audited, Never Hidden):** If dynamic hot-path profiling proves two state authorities MUST share zero-copy direct mutation/read loops (e.g., `Buffer` + `Markers` + `TextProps`), either merge them into one explicit kernel package with internal sub-module layering OR split the interface into a downward immutable `View` struct + upward `Effect` callback trait so the compilation-unit graph remains a strict DAG.
3. **Verify Cycle-Breaking Completeness via `nm`/`blood` Imports:** Cross-check the declared module DAG against the actual import graph in Blood (`package.blood` / module imports) so declared acyclicity cannot rot into hidden runtime cycles.

### 4.2 Explicit Handling of the `115` Absent `--without-x` `DEFUN`s
| Oracle Tier | Active Linux `DEFUN`s | Verification Target | Allowed Oracle Binary |
|---|---:|---|---|
| **Tier 1 — Headless Live** | `1,410` `DEFUN`s + `2` GC watchers (`1,412` `S*`) | Full parity, E2E X-ray, `emacs-module.h` v32, threads, PTY, `--daemon`+`emacsclient`, native codecs | `artifacts/oracle/install/bin/emacs` (pinned GNU Emacs 32.0.50 `--without-x`) |
| **Tier 2 — PGTK GUI Live** | `~98–100` GUI `DEFUN`s + `pgtkterm.c`/`gtkutil.c`/`emacsgtkfixed.c`/`ftcrfont.c`/`hbfont.c` | Frame/font/image/clipboard/menu/fringe/IM parity under `xvfb-run` | **Future dedicated pinned 32.0.50 PGTK build** from `emacs/` (NEVER `/usr/bin/emacs` 31.1!) |
| **Tier 3 — Alternate Linux Backend** | `4` (`gfile-*` in `gfilenotify.c`) | API contract parity or explicit Linux-inotify equivalence note | Compile-time `HAVE_GFILENOTIFY` oracle flag if required |
| **Tier 4 — Debug / Non-Release Flags** | `~10` (`ENABLE_CHECKING`, `GLYPH_DEBUG`, `ITREE_DEBUG`, `INOTIFY_DEBUG`, `ENABLE_UTF_8_CONVERTER_TEST`, `DEBUG_X_COLORS`) | Tracked explicitly as `debug-only`; zero fake stubs claiming live support | Optional debug-instrumented 32.0.50 build |
| **Tier 5 — Dead / Non-Linux `#ifdef`** | `3` (`read-function`, `process-connection`, `w32-sound-volume`) | Excluded from Linux denominator with exact `#ifdef` citation | None (dead/Windows code) |

### 4.3 Per-Step Multi-Owner E2E Attribution Schema
For every validated E2E scenario step (across Open + Holdout fixtures, spanning batch + PTY + daemon + `.so` + negative contours), attribution MUST be recorded as a **sparse multi-owner map** rather than a single module label:
- Each primitive hit / sampled frame / allocation event resolves deterministically via `primitive_to_owner[sym]` (zero substring guessing, zero default fallback to `Eval` — unknown symbols raise an explicit audit error!).
- Every step emits `owners: { "<module_id>": { "cpu_ms": ..., "alloc_bytes": ..., "calls": ..., "state_writes": ... } }` plus `cross_boundary_calls: { "<src> -> <dst>": count }`.
- Every discovered module must satisfy the closure floor: **`>= 3` Open + `>= 2` Holdout real E2E fixtures** exercising its owned primitives (or an explicit `tier-blocked` marker for Tier 2 PGTK / Tier 3–5 until the PGTK oracle is built).

---

## 5. Side-by-Side Comparison & Recommended Stage 4 Empirical Bake-Off

No winner is declared by prose here. Summary of verified structural properties feeding **Task 04 (Adversarial Critique)** and **Stage 4 (Competing PoCs)**:

| Criterion | D1 Static Call-Graph | D2 Dynamic Co-Occurrence | D3 State-Authority | D4 Hybrid (D3 + D2 + D1 + XC Guards) |
|---|---|---|---|---|
| Handles all `1,525` `DEFUN`s & `97` files | Partial (misses PGTK in ELF mode; keeps 1985 file tangles) | **No** (misses ~`1,000+` cold/untraced primitives & 22 zero-`DEFUN` files) | **Yes** (if zero-`DEFUN` attachment rule enforced) | **Yes** (exact `1,525` + `97` conservation) |
| Breaks 1985 C-file boundaries (`fns.c`, `editfns.c`, `keyboard.c`) | **No** (file-level clustering preserves tangles) | Partial (only if primitive-level) | **Yes** (splits by mutable state owner) | **Yes** (splits by state owner + hotpath check) |
| Survives `alloc.c`/`specpdl`/`current_buffer` mega-SCC | **No** (`48/97` SCC collapse; `Fcons` = 269 noise edges) | Partial (ambient ops pollute step co-occurrence) | **Yes** (Layer-0 stratification + DIP traits) | **Yes** (Layer-0 + DAG gate) |
| Prevents dropped cross-cutting layers (`XC-01..XC-06`) | **No** (modularity absorbs small codecs) | **No** (batch traces blind to 4+ layers) | Partial (depends on author rigor) | **Yes** (hard mechanical `XC-01..XC-06` CI gates) |
| Protects hot zero-copy inner loops (avoiding 405x tax) | Blind to runtime frequency | **Yes** (measures hot edges, once fixed) | **No** (risks over-splitting hot loops via traits) | **Yes** (co-location driven by measured hot edges) |
| Deterministic & reproducible across trace additions | High (fixed source) | Low (shifts with workload mix) | Medium (tie-break ambiguity on dual-state ops) | High (static owner map + versioned dynamic calibration) |
| Ready to run on this host today (zero unavailable tools) | Yes (`clang 23.1.7`, `nm`, `objdump`, Python) | Blocked until Track A fixes `xray_runner.py` & expands contours | Yes (manual/scripted manifest + audit) | Partially (D1+D3+XC immediately; D2 calibration gated on Track A) |

### Concrete Stage 4 Bake-Off Proposal (Empirical, Zero Fantasy Points)
If Task 04 retains candidates for Stage 4 prototyping, compare **three concrete executable decompositions** on the exact same `1,525`-`DEFUN` / `97`-file universe and **Blood 0.0.22** hot-path micro-slice (e.g., `Buffer + Markers + TextProps + Regex + Syntax` real `xdisp.c` editing vs `Eval` / `VFS` / `SQLite` boundary calls):
1. **Candidate A (Baseline D1):** Static `clang-query` + Leiden/Infomap call-graph clustering over `emacs/src/*.c` (with and without Layer-0 hub removal).
2. **Candidate B (Pure D3):** Strict single-writer State-Authority DAG with trait boundaries between all authorities (measuring exact trait-dispatch overhead on real editing).
3. **Candidate C (D4 Hybrid):** D3 State-Authority + mechanical `XC-01..XC-06` guards + D2-measured zero-copy `GapSliceView` co-location on hot inner loops.

Score strictly on **hard machine-measured gates** (zero subjective rubrics):
- Conservation: `orphans == 0`, `duplicates == 0`, `unattached_files == 0` (out of `97`), `xc_dropped == 0` (out of `6`).
- Graph health: `non_trivial_sccs == 0` (module-level DAG), cross-boundary call count on real E2E hot loops (`xdisp.c` `c-mode`, `magit`, `org`).
- Real Blood 0.0.22 runtime impact: measured latency (`ms`) and allocations on a shared editing/search/syntax slice (disqualifying any partition whose boundary indirection causes a measurable hot-path regression vs direct slice sharing).
- Stability: edge/module churn (`ARI` / Adjusted Rand Index) when adding a held-out E2E scenario (e.g., SQLite or interactive PTY).
- **Mandatory Negative Test (Planted Defect Check):** Seed a test graph with a dropped `macros.c` (`6` `DEFUN`s), a swallowed `xml.c` (`3` `DEFUN`s), a duplicate `Fcons` owner, a `catch-all` default bucket, and a 2-module cycle (`Buffer <-> Eval`) — verify the audit harness catches and rejects **5/5** planted defects.
