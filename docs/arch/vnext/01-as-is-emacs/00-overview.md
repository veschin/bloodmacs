# As-Is Architecture Overview: GNU Emacs 32.0.50

**Evidence Basis:** Deterministically extracted by `scripts/audit/extract_emacs32_digest.py` into `artifacts/audit/emacs32_arch_digest.json` from read-only `emacs/src/`, `emacs/lib-src/`, `emacs/lisp/`, live read-only Oracle `artifacts/oracle/install/bin/emacs` (`GNU Emacs 32.0.50`), and the immutable V3 passport archive (`artifacts/audit/v3_passports.tar.gz`). Full per-file machine inventories live in `artifacts/audit/emacs32_arch_digest.json` rather than hand-copied prose tables.

## System Scope and Full Denominator

GNU Emacs 32.0.50 is a monolithic, single-threaded C engine running an unmodified `2.04M`-LOC Emacs Lisp standard library (`1,679` `.el` files across `31` top-level directories) on top of `1,526` scanned active Linux C `DEFUN`s and `744` C `DEFVAR`s. In the live `--without-x` Oracle (`--batch -Q`), `obarray` exposes `17,830` interned symbols, `1,412` C subrs, and `3,906` pre-compiled native `.eln` subrs (`subr-native-elisp-p`).

Previous V3 reverse engineering (`204` slice passports, `180` files, `2,003` Functional Points, `1,677` behavioral contracts) covered `80` primary Linux C files (`321,886` LOC) plus `70` headers, `6` `lib-src` files, and `24` core Lisp files. Reconciling against the full `emacs/src/` tree exposes **17 active Linux C files omitted from V3** (`8,589` LOC, `10` `DEFUN`s) plus `59` non-Linux/legacy platform adapter files (`51` `.c` + `8` macOS Cocoa `.m`):

| Source Category (`emacs/`) | Files | Total LOC | Included in V3 (180) | Architectural Role |
|---|---:|---:|---:|---|
| Active Linux/PGTK C (`src/*.c`, V3) | 80 | 321,886 | 80 | Primary VM, GC, text, search, UI, redisplay, OS, TTY, PGTK core |
| Active Linux C omitted from V3 (`src/*.c`) | 17 | 8,589 | 0 | Active runtime, font, TTY, macro, dynlib, and thread C helpers reconciled below |
| Desktop platform adapters (`w32*`, `ns*.m`, `x11*`, `kqueue.c`) | 40 (`32 .c + 8 .m`) | 138,826 | 0 | Windows (`19`), X11 legacy (`12`), macOS Cocoa (`8 .m` + `kqueue.c`) — critical for FR-12 |
| Secondary platform & legacy C (`android`, `haiku`, `msdos`, aux) | 23 | 51,864 | 0 | Android (`9`), Haiku (`8`), MS-DOS (`2`), aux (`gmalloc`, `ralloc`, `sfnt*`) |
| **Total `emacs/src/*.c` reconciled** | **152** (+`8 .m`) | **521,165** (`.c`) | **80** | **100% of `emacs/src/*.c` explicitly accounted for** |
| C headers (`emacs/src/*.h`) | 98 | 41,000+ | 70 | Tagged `Lisp_Object`, `buffer`, `it`, `window`, `frame`, `emacs-module.in.h` (v32) |
| Auxiliary binaries (`emacs/lib-src/*.c`) | 12 | 20,825 | 6 | `emacsclient.c` daemon wire protocol + `etags`, `hexl`, `make-docfile`, etc. |
| Standard library (`emacs/lisp/**/*.el`) | 1,679 | 2,040,513 | 24 | Consumer ecosystem running unmodified atop C primitives, hooks, and `.elc`/`.eln` ABI |

### Reconciliation of the 17 Active Linux C Files Omitted from V3 Passports

The 80-file V3 `src_c` selection prioritized files containing large `DEFUN` counts, which silently excluded `17` active Linux C files (`8,589` LOC) that implement essential runtime, font-shaping, TTY optimization, dynamic loading, and keyboard-macro semantics:

| Subsystem | Omitted Linux C Files (`emacs/src/`) | Combined LOC | DEFUNs | Why They Matter Architecturally |
|---|---|---:|---:|---|
| Runtime & Sorting (M1) | `bignum.c`, `doprnt.c`, `sort.c`, `vm-limit.c` | 2,603 | 0 | GMP arbitrary-precision arithmetic, C format/printf engine, stable Timsort, memory-limit warnings |
| Region Caching (M2/M6) | `region-cache.c` | 789 | 0 | Line/bidi/newline-cache range invalidation queried on `xdisp.c` scroll hot paths |
| Keyboard Macros (M4) | `macros.c` | 446 | 6 | Macro recording/execution state machine (`start-kbd-macro`, `end-kbd-macro`, `call-last-kbd-macro`) |
| Font Shaping (M5) | `ftcrfont.c`, `hbfont.c` | 1,439 | 0 | FreeType/Cairo and HarfBuzz OpenType shaping engines backing PGTK text rendering |
| OS, Dynlib & Threads (M7) | `dynlib.c`, `gfilenotify.c`, `systhread.c` | 1,231 | 4 | `dlopen` loader for dynamic modules & tree-sitter grammars, GLib file notify, POSIX mutex/cond primitives |
| TTY & PGTK Layout (M8) | `cm.c`, `scroll.c`, `termcap.c`, `terminfo.c`, `tparam.c`, `emacsgtkfixed.c` | 2,081 | 0 | Terminal cursor-motion cost model, `O(N^2)` scroll DP, terminfo lookup, and GTK3 fixed-container widget |

## Outer Chemistry vs Legacy C Nucleus

For clean-room replacement and future Isotope core isolation, GNU Emacs 32.0.50 splits cleanly into two strata detailed in [01-core-runtime-text-os.md](01-core-runtime-text-os.md) and [02-ui-redisplay-platforms.md](02-ui-redisplay-platforms.md):

| Stratum | Definition | Key Anchors in `emacs/src/` | Replacement Rule |
|---|---|---|---|
| **Outer Chemistry** | Observable Elisp semantics, C-invoked hooks, `DEFVAR` dynamic variables, buffer/marker/property/overlay contracts, `.elc` bytecode ABI, `emacs-module.h` C ABI (v25..v32), `emacsclient` socket framing, and interactive TTY/GUI behavior | `emacs/src/eval.c:1986-2040`, `emacs/src/bytecode.c:322`, `emacs/src/buffer.h:244`, `emacs/src/emacs-module.in.h:173`, `emacs/src/keyboard.c:1347` | **Must preserve 1:1** for unmodified `emacs/lisp/` and packages |
| **Legacy C Nucleus** | Internal representation details invisible to compliant Elisp: 3-bit tagged C pointers, stop-the-world mark-sweep `alloc.c`, single contiguous gap buffer, singly-linked marker list, `FD_SETSIZE` static arrays, 5-slot `struct it` stack, `O(N^2)` TTY scroll DP, and `libgccjit` AOT backend | `emacs/src/lisp.h:506`, `emacs/src/lisp.h:957`, `emacs/src/lisp.h:3575`, `emacs/src/buffer.h:299`, `emacs/src/dispextern.h:800`, `emacs/src/dispextern.h:2441`, `emacs/src/process.c:304` | **Replaceable freely** inside a modern engine core |

### Core Behavioral Invariants That Constrain Any Replacement

1. **Raw-Byte Multibyte Strings & Buffers:** Emacs strings and buffers are NOT strictly valid UTF-8; they represent raw arbitrary bytes (`0x3FFF80..0x3FFFFF`) alongside Unicode codepoints and unibyte byte sequences (`emacs/src/buffer.h:244`). Any replacement engine cannot blindly store Emacs strings in strict UTF-8 language types without a raw-byte escape or hybrid representation.
2. **Dynamic Binding, Buffer-Locals & Non-Unwinding `handler-bind`:** Symbols support 4 redirect modes (`plainval`, `varalias`, `localized`, `forwarded` at `emacs/src/lisp.h:784`), and `signal_or_quit` executes `handler-bind` handlers *before* unwinding `specpdl` (`emacs/src/eval.c:1986-2040`), forbidding simple exception-throw shortcuts.
3. **C-Invoked Lifecycle Hooks:** C primitives synchronously re-enter Elisp on critical transitions (`Vpost_gc_hook` at `emacs/src/alloc.c:5913`, `Vfirst_change_hook` at `emacs/src/buffer.c:5774`, `Vpost_command_hook` at `emacs/src/keyboard.c:1347`, `Vwindow_state_change_hook` at `emacs/src/window.c:4330`, `Vsignal_hook_function` at `emacs/src/eval.c:1990`).
4. **Module C ABI v25..v32:** Dynamic `.so` modules rely on versioned `emacs_env_25..32` function tables (`emacs/src/emacs-module.in.h:173`, `emacs/src/emacs-module.in.h:218-235`), including Emacs 32's `canvas_data` ARGB32 surface pointer (`emacs/src/module-env-32.h:11-12`).

### Verified Core C Struct Anchors (`emacs32_arch_digest.json`)

| C Structure / Enum | Live Citation | Stratum | Role |
|---|---|---|---|
| `enum Lisp_Type` | `emacs/src/lisp.h:506` | Legacy C Nucleus | 3-bit tagged `Lisp_Object` pointer/fixnum encoding |
| `enum pvec_type` | `emacs/src/lisp.h:957` | Legacy C Nucleus | Pseudovector subtypes (buffers, frames, windows, closures, subrs, etc.) |
| `enum symbol_redirect` / `struct Lisp_Symbol` | `emacs/src/lisp.h:784`, `emacs/src/lisp.h:311` | Outer Chemistry / Nucleus | 4-way dynamic/buffer-local/forwarded symbol value dispatch |
| `union specbinding` / `struct handler` | `emacs/src/lisp.h:3575`, `emacs/src/lisp.h:3806` | Legacy C Nucleus | Dynamic `let`/`unwind-protect` stack and `condition-case`/`handler-bind` chain |
| `exec_byte_code` | `emacs/src/bytecode.c:322` | Outer Chemistry | Stack-based `.elc` bytecode interpreter ISA |
| `struct buffer` / `struct buffer_text` | `emacs/src/buffer.h:328`, `emacs/src/buffer.h:244` | Legacy C Nucleus | Indirect/base buffer split, gap pointers, markers, undo list |
| `struct interval` / `struct itree_node` | `emacs/src/intervals.h:29`, `emacs/src/itree.h:40` | Legacy C Nucleus | Weight-balanced text-property tree and Red-Black lazy-offset overlay tree |
| `struct window` / `struct frame` | `emacs/src/window.h:100`, `emacs/src/frame.h:145` | Outer Chemistry / Nucleus | Split window tree and terminal/GUI frame state |
| `struct it` / `struct glyph_matrix` | `emacs/src/dispextern.h:2441`, `emacs/src/dispextern.h:800` | Legacy C Nucleus | Monolithic 5-slot display iterator and desired/current glyph diff matrices |
| `struct Lisp_Process` / `struct thread_state` | `emacs/src/process.h:42`, `emacs/src/thread.h:62` | Legacy C Nucleus | Async PTY/pipe/network descriptors and cooperative GIL thread state |
| `struct emacs_env_29..32` | `emacs/src/emacs-module.in.h:173` | Outer Chemistry | Versioned dynamic C-module ABI (`emacs-module.h`) |

## Building Block View (C4)

### Level 1: System Context
![GNU Emacs 32.0.50 System Context](diagrams/emacs-c4-l1-context.svg)

### Level 2: Four-Layer and Platform Architecture
![GNU Emacs 32.0.50 Layers](diagrams/emacs-c4-l2-layers.svg)

### Level 3: Eight-Domain Seam Graph (`M1..M8`)
![GNU Emacs 32.0.50 Domains](diagrams/emacs-c4-l3-domains.svg)

| Domain | Scope | V3 Slices | V3 Files | FPs | Contracts | Omitted Linux C Files Reconciled | Detailed Spec |
|---|---|---:|---:|---:|---:|---|---|
| **M1** | Runtime, Eval, Bytecode, Native-Comp, GC, Pdumper | 37 | 31 | 360 | 323 | `bignum.c`, `doprnt.c`, `sort.c`, `vm-limit.c` | [01-core-runtime-text-os.md](01-core-runtime-text-os.md) |
| **M2** | Buffer, Gap, Markers, Intervals, Overlays, Coding, Bidi | 30 | 25 | 304 | 265 | `region-cache.c` | [01-core-runtime-text-os.md](01-core-runtime-text-os.md) |
| **M3** | Search, Regex, Syntax Tables, Tree-sitter | 11 | 10 | 105 | 89 | — | [01-core-runtime-text-os.md](01-core-runtime-text-os.md) |
| **M4** | Command Loop, Keymaps, Minibuffer, Interactive Dispatch | 20 | 17 | 185 | 149 | `macros.c` | [02-ui-redisplay-platforms.md](02-ui-redisplay-platforms.md) |
| **M5** | Windows, Frames, Faces, Fonts, Fringes, Images | 29 | 26 | 299 | 247 | `ftcrfont.c`, `hbfont.c` | [02-ui-redisplay-platforms.md](02-ui-redisplay-platforms.md) |
| **M6** | Unified Redisplay Engine (`xdisp`, `dispnew`) | 22 | 12 | 205 | 165 | (uses `region-cache.c`, `bidi.c`) | [02-ui-redisplay-platforms.md](02-ui-redisplay-platforms.md) |
| **M7** | OS, File I/O, Process/PTY, Timers, Threads, ABI, Client | 35 | 35 | 334 | 291 | `dynlib.c`, `gfilenotify.c`, `systhread.c` | [01-core-runtime-text-os.md](01-core-runtime-text-os.md) |
| **M8** | TTY (`-nw`) and PGTK/Wayland Backends (+ Platform Gap) | 20 | 24 | 211 | 148 | `cm.c`, `scroll.c`, `termcap.c`, `terminfo.c`, `tparam.c`, `emacsgtkfixed.c` | [02-ui-redisplay-platforms.md](02-ui-redisplay-platforms.md) |
| **Total** | **8 Domains** | **204** | **180** | **2,003** | **1,677** | **17 active Linux C files (`8,589` LOC)** | Full registry in `emacs32_arch_digest.json` |

## Cross-Domain Seams and Platform Gaps

1. **Redisplay Re-entrancy into Elisp (`M6 -> M1/M2/M5`):** `xdisp.c` (`39,911` LOC) invokes arbitrary Elisp during layout (mode-line `:eval`, `display`/`invisible` properties, `jit-lock`) while suppressing GC and errors via global guards (`emacs/src/xdisp.c:17402`, `emacs/src/eval.c:1986`).
2. **Event Multiplexing Coupling (`M4 <-> M7 <-> M8`):** Keyboard reading, async process/PTY filters, timers, and cooperative GIL thread handoff (`emacs/src/thread.c:623`, `emacs/src/process.c:5597`) all funnel through `wait_reading_process_output` on one main thread.
3. **File Handler Interception (`M7 <-> M1/M3`):** Almost every file primitive invokes `find-file-name-handler` (`emacs/src/fileio.c:374-399`), iterating `file-name-handler-alist` regexes before touching POSIX syscalls, which couples `M7` directly to `M3` regex and `M1` Elisp evaluation.
4. **Cross-Platform Adapter Multiplication (`FR-12`):** GNU Emacs duplicates windowing, font, clipboard, IME, and event logic across `138,826` LOC of separate C/ObjC backends (`19` Windows `w32*` files = `52,359` LOC, `8` macOS Cocoa `.m` files + `kqueue.c` = `26,339` LOC, `12` legacy X11 files = `60,128` LOC, plus Linux PGTK), tied together by a wide 28-slot `redisplay_interface` struct (`emacs/src/dispextern.h:800`). Any clean-room Isotope design targeting Linux, macOS, and Windows must isolate a minimal, uniform platform/surface abstraction rather than replicating `emacs/src/`'s per-OS backend sprawl.

### Cross-Platform Adapter Footprint (`emacs/src/*.c` + `*.m`)

| Target Platform | Files | Total LOC | Representative Entrypoints | Implication for FR-12 (Linux / macOS / Windows) |
|---|---:|---:|---|---|
| Linux / Wayland PGTK (V3 + Omitted) | 97 (`.c`) | 330,475 | `pgtkterm.c`, `pgtkfns.c`, `emacsgtkfixed.c`, `term.c`, `cm.c`, `scroll.c` | Primary reference contour; GTK3/Pango/Cairo + TTY |
| Windows (`w32*`, `w16*`, `cygw32`) | 19 (`.c`) | 52,359 | `w32term.c`, `w32fns.c`, `w32proc.c`, `w32font.c`, `w32uniscribe.c` | Separate Win32 event loop, process spawning, DirectWrite/Uniscribe fonts |
| macOS Cocoa (`ns*.m`, `kqueue.c`) | 9 (`8 .m + 1 .c`) | 26,339 | `nsterm.m`, `nsfns.m`, `nsmenu.m`, `nsfont.m`, `kqueue.c` | Objective-C AppKit runloop, CoreText shaping, BSD kqueue file notifications |
| Legacy X11 (`x*.c`, `widget.c`) | 12 (`.c`) | 60,128 | `xterm.c`, `xfns.c`, `xmenu.c`, `xselect.c`, `xfont.c` | Historical baseline that shaped `struct redisplay_interface` abstractions |
| Android, Haiku, MS-DOS, Aux | 23 (`.c`) | 51,864 | `android*.c`, `haiku*.c`, `msdos.c`, `gmalloc.c`, `ralloc.c` | Outside FR-12 release scope; explicitly accounted for in denominator |

### High-Frequency C-Invoked Hooks & Wire Protocols (Outer Chemistry)

| Mechanism | Primary C Anchor | Consumer (`emacs/lisp/` or `lib-src/`) | Re-entrancy / Failure Constraint |
|---|---|---|---|
| `Vrun_hooks` / `Vpost_command_hook` | `emacs/src/keyboard.c:1347` | `simple.el`, Vertico, Evil, Corfu, mode hooks | Must run in exact command-loop phase; errors demote or remove hook |
| `Vfirst_change_hook` / `Vafter_change_functions` | `emacs/src/buffer.c:5774` | `jit-lock.el`, `font-lock.el`, `treesit.el`, undo | Fires around buffer edits; must preserve match-data and point invariants |
| `Vpost_gc_hook` | `emacs/src/alloc.c:5913` | `gcmh`, telemetry, finalizers | Runs after sweep outside `gc_in_progress`; cannot trigger recursive GC abort |
| `Vsignal_hook_function` / `handler-bind` | `emacs/src/eval.c:1990`, `emacs/src/eval.c:1986-2040` | `debugger.el`, `ert.el`, `cl-lib.el` | Executes dynamically *before* `specpdl` unwind; aborts if `gc_in_progress` |
| `Vwindow_state_change_hook` | `emacs/src/window.c:4330` | `window.el`, `winner.el`, `tab-bar.el` | Fires after window configuration / selection / size changes |
| `emacsclient` daemon protocol | `emacs/lib-src/emacsclient.c:1800-1860` | `emacs/lisp/server.el` | Unix-socket / TCP auth + `&` escaping + `-tty` / `-window-system` frame handoff |
| `emacs-module.h` C ABI (`v25..v32`) | `emacs/src/emacs-module.in.h:173`, `emacs/src/emacs-module.in.h:218-235` | `vterm`, `libjansson`, external `.so` modules | Versioned function tables; `plugin_is_GPL_compatible` check; non-local exit propagation |

### Consumer-Side `emacs/lisp/` Interface Scale

The `1,679` `.el` files (`2,040,513` LOC across `31` directories) in `emacs/lisp/` act as the ultimate compatibility suite:
- **Bootstrap & Startup (`loadup.el`, `startup.el`, `subr.el`, `simple.el`):** rely on exact `.pdmp` dump state, `load-path` resolution, `autoload` stub replacement, and `1,526` native C `DEFUN`s.
- **Bytecode & Native Compiler (`bytecomp.el`, `cconv.el`, `comp.el`):** emit `.elc` byte-code objects targeting `exec_byte_code` (`emacs/src/bytecode.c:322`) and expect bidirectional compatibility with `load` and `eval`.
- **Interactive Modes (`minibuffer.el`, `window.el`, `faces.el`, `org/`, `vc/`, `progmodes/`):** depend on text properties (`display`, `invisible`, `face`), overlays (`before-string`, `after-string`, `priority`), `buffer-invisibility-spec`, and `file-name-handler-alist` (`tramp`).

## Structural Bottlenecks

| ID | Domain | Bottleneck in GNU Emacs 32.0.50 | Verified Anchor | Architectural Consequence for Replacement |
|---|---|---|---|---|
| **EM-01** | M1/M7 | Single global lock (cooperative GIL) + stop-the-world mark-sweep GC | `emacs/src/thread.c:623`, `emacs/src/alloc.c:5913` | Long Elisp/GC pauses freeze UI, input, and background indexing simultaneously |
| **EM-02** | M1 | Heavy `libgccjit` AOT compilation storms vs slow bytecode interpretation | `emacs/src/bytecode.c:322`, `emacs/src/lisp.h:957` | Cold `.el` files cannot run fast without heavy external GCC toolchain and disk `.eln` cache |
| **EM-03** | M2/M3 | Contiguous gap buffer + singly-linked markers + separate interval/itree trees + backtracking NFA regex | `emacs/src/buffer.h:244`, `emacs/src/buffer.h:299`, `emacs/src/itree.h:40` | Non-local edits, multi-cursor, and giant single-line files trigger linear stalls |
| **EM-04** | M6/M5 | Synchronous single-threaded `xdisp.c` + coarse `face_change` full-frame invalidation | `emacs/src/dispextern.h:2441`, `emacs/src/xdisp.c:17501` | Editing one line or face frequently forces full-window matrix rebuilds |
| **EM-05** | M7 | Uncached `file-name-handler-alist` regex dispatch & `FD_SETSIZE` static process tables | `emacs/src/process.c:304`, `emacs/src/fileio.c:374-399` | Syscall amplification on `load-path` / `file-truename` and hard FD ceiling (`1024`) |
| **EM-06** | M8 | `138k+`-LOC per-OS backend duplication + `O(N^2)` cell-matrix TTY scroll DP | `emacs/src/frame.h:145`, `emacs/src/scroll.c:86` | High maintenance cost across Linux/macOS/Windows and legacy terminal assumptions |

### Architectural Takeaways for Downstream Design (E2, R1, and Isotope)

1. **Separating Outer Chemistry from Legacy Nucleus Is Viable:** Over half of `emacs/src/` complexity (GC internals, gap-buffer layout, singly-linked markers, `FD_SETSIZE` tables, `libgccjit` integration, and 138k LOC of duplicated OS backends) belongs to the replaceable Legacy C Nucleus rather than observable Elisp contracts.
2. **True Compatibility Cliffs Are Behavioral, Not Structural:** Unmodified `emacs/lisp/` breaks on subtle behavioral seams — raw-byte strings (`0x3FFF80..0x3FFFFF`), non-unwinding `handler-bind` (`emacs/src/eval.c:1986-2040`), `Vfirst_change_hook`/`Vpost_command_hook` ordering, `file-name-handler-alist` dispatch (`emacs/src/fileio.c:374-399`), `xdisp.c` Elisp re-entrancy (`emacs/src/xdisp.c:17402`), and `emacs-module.in.h` v25..v32 binary compatibility — NOT on whether GC is mark-sweep or generational.
3. **Bytecode vs Native-Comp Dual Reality:** In stock GNU Emacs 32.0.50, `3,906` of `5,318` live `subrp` functions in `--batch -Q` are actually `.eln` native-compiled Elisp functions (`subr-native-elisp-p`), meaning any clean-room VM competes against pre-compiled native GCC output on core library hot paths while still paying interpreter cost on cold uncompiled `.el` files.
4. **Single-Threaded Coupling Is Systemic:** Because `M4` (keyboard), `M6` (redisplay), `M7` (process/timer I/O), and `M1` (eval/GC) all share mutable global state on one thread (`emacs/src/thread.c:623`), any multi-core architecture must isolate pure/snapshotable work (indexing, scanning, compilation, search) from the serialized Elisp UI/hook contract.
5. **Cross-Platform Debt Must Not Be Cloned:** Replicating GNU Emacs's `19` Windows `w32*` files and `8` macOS `.m` Cocoa files (`78,698` LOC combined) inside a new engine would recreate the same maintenance trap; a compact surface/event/font abstraction is mandatory for `FR-12`.
6. **Machine Ground Truth Replaces Manual File Lists:** All `152` `src/*.c`, `8` `src/*.m`, `98` `src/*.h`, `12` `lib-src/*.c`, and `204` V3 passports are indexed deterministically in `artifacts/audit/emacs32_arch_digest.json` for reproducible downstream traceability.
