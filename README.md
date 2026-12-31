# Bloodmacs

> [!IMPORTANT]
> Clean-room native rewrite of **GNU Emacs 32.0.50** (upstream baseline [`6e3df2a4b3e9`](https://git.savannah.gnu.org/cgit/emacs.git/commit/?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c), `2026-12-24`) in [Blood](https://github.com/anomalyco/blood).
> **1:1 Elisp, `.elc` & `.eln` parity** · **Real `emacs/lisp/loadup.el`** · **66/66 end-to-end workloads strictly faster than GNU Emacs 32.0.50 (42% geomean).**

## Contents

- [Introduction](#introduction)
- [Upstream GNU Emacs 32.0.50 Reference](#upstream-gnu-emacs-32050-reference)
- [Fixing Emacs's Birth Defects](#fixing-emacss-birth-defects)
- [Modules](#modules)
- [Verification & Current Status](#verification--current-status)
- [Bench Highlights](#bench-highlights)
- [Quick Start](#quick-start)
- [Contributing](#contributing)

---

## Introduction

Emacs has been running a single-threaded 1985 C core for forty years.
Every time LSP sends a multi-megabyte JSON payload or a buffer holds a multi-megabyte minified line, it stalls the UI.

**Bloodmacs** replaces the entire C runtime from scratch in Blood — keeping 100% compatibility with unmodified `.el`, `.elc`, and Emacs packages while fixing the core bottlenecks C Emacs cannot outgrow.

---

## Upstream GNU Emacs 32.0.50 Reference

Every C-primitive (`DEFUN` / `DEFVAR`), reader/printer rule, bytecode opcode, and behavioral test oracle in Bloodmacs targets the exact frozen upstream **GNU Emacs 32.0.50** source tree:

- **Repository:** [`https://git.savannah.gnu.org/cgit/emacs.git`](https://git.savannah.gnu.org/cgit/emacs.git/tree/?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c)
- **Pinned baseline commit:** [`6e3df2a4b3e9156cd738b64e08fc28116071f42c`](https://git.savannah.gnu.org/cgit/emacs.git/commit/?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) (`2026-12-24`)
- **Active Linux C surface:** `73` source files in [`emacs/src/`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) (`1,516` Linux C `DEFUN`s, `732` `DEFVAR`s), `49` C-core test suites in [`emacs/test/src/`](https://git.savannah.gnu.org/cgit/emacs.git/tree/test/src?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c), and unmodified standard Lisp in [`emacs/lisp/`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c).

Every module name in the tables below links directly to its corresponding upstream GNU Emacs 32.0.50 source file.

---

## Fixing Emacs's Birth Defects

| Problem in GNU Emacs | Measured Result in Bloodmacs |
|---|---|
| Idle polling / blocking I/O wakeups | Unified `std.sys.Poll` + `TimerHeap` (`0.0 Hz` idle wakeups) |
| Long-line & huge-file freeze (28.75 MiB JSON / 6.5 MiB 1-line JSON) | Viewport-only incremental `DisplayList` (`0` whole-buffer copies; `87.3 ms` vs `387.9 ms` open+fold+nav+edit) |
| Stop-the-world GC stutters | Bitmap sweep + compact cons slabs (`2.3×` faster GC, `1.31×` lower post-GC RSS) |
| Slow JSON / XML / SQLite / UTF-8 pipelines | Native zero-copy parsers (`1.5×–8.3×` faster than C Emacs) |
| Slow `.elc` / `.eln` execution | Tiered x86-64 JIT + native `.eln` backend (`9%–17%` of C Emacs bytecode time, `0.33×` vs `libgccjit`) |
| Cold startup overhead | Flat SHA-256 verified `12.4 MiB` `.bdmp` dump (`5.0–5.7 ms` vs `14.1–14.8 ms` cold start) |
| Gap-move cliff on large buffers | Zero-move `GapSliceView` (`0.95 ms` vs `7.71 ms` — `0.123×` on 500k lines) |
| Stack overflow on deep Lisp forms | Iterative 100k-depth engine (`16–17 us` vs `54 us` at 10k depth) |

---

## Modules

> [!NOTE]
> Measured live via [`./scripts/audit/measure_delta.py`](scripts/audit/measure_delta.py) (`artifacts/audit/snapshot_d3.json`), [`./scripts/parity_report.sh`](scripts/parity_report.sh), [`./scripts/audit/poc_h6_daily_workflow.py`](scripts/audit/poc_h6_daily_workflow.py), [`./scripts/audit/gtk3_and_abi_judge.py`](scripts/audit/gtk3_and_abi_judge.py), and [`./artifacts/tools/bench_gate`](scripts/bench_gate/main.blood) against frozen **GNU Emacs 32.0.50** (`6e3df2a4b3e9`) on unmodified `emacs/test/` (zero shims):
> **1,536 live `DEFUN`s (`0` missing, `0` arity mismatches, `0` interactive mismatches, `0` active stubs, `0` shadowed stubs, `0` duplicates)** · **`0` unbound C `DEFVAR`s (`8/8` runtime C-hooks verified)** · **`loadup.el` 100% (`12.4 MiB` `.bdmp`, `5.0–5.7 ms` cold start)** · **Full unmodified `emacs/test/` (`498` files scanned): `461 / 461` Oracle-clean suites exact (`0` divergent files, `0` root-cause clusters)** · **`40 / 40` layered runtime invariants** · **`0 / 500` differential fuzz divergences** · **180-file 4-layer contract-driven differential audit & remediation (`C1–C11`: live `--batch` PTY streaming, `posix_spawnp`+`Poll` `call-process`, `completion-regexp-list` file completion, custom folding ellipsis/overlay display & `XD-09`/`KM-03` minibuffer cursor parity, M1/M2/M4/M5/M6/M7/M8 parity, calibrated headless-Xvfb GTK3-Oracle & `--daemon`/`--emacsclient` wire gate)** · **Live Wayland/X11 GTK3/Pango/Cairo PGTK GUI: `100%` (`0` raw `GdkEvent` offsets, `0` FD 1 stdout leaks, HiDPI 2x, `GtkIMContext`, `A1` fringes, `6 / 6` headless UX & daily workflow audits)**.
> Strict `Parity, %` rule: `exact / oracle_clean` from live unmodified ERT runs (`0%` on load/read/runtime failure or unverified subsystem).

### 1. Elisp Runtime & Bootstrap

| Name | Min, % | Parity, % | Description |
|---|---:|---:|---|
| [`alloc.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/alloc.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Memory & GC |
| [`data.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/data.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Types & variables |
| [`eval.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/eval.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Elisp evaluator |
| [`fns.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/fns.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Lists & hash-tables |
| [`bytecode.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/bytecode.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Bytecode VM |
| [`lread.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/lread.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Lisp reader |
| [`print.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/print.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Lisp printer |
| [`floatfns.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/floatfns.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Floating-point math |
| [`character.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/character.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Unicode characters |
| [`chartab.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/chartab.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Character tables |
| [`doc.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/doc.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Docstring loader |
| [`profiler.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/profiler.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | CPU/mem profiler |
| [`emacs.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/emacs.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Entrypoint & signals |
| [`pdumper.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/pdumper.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Portable dumper |
| [`loadup.el`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/loadup.el?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Standard bootstrap |
| **Elisp Runtime & Bootstrap** | **100%** | **100%** | **Core VM & dump** |

### 2. Editing & Text Engine

| Name | Min, % | Parity, % | Description |
|---|---:|---:|---|
| [`buffer.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/buffer.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Buffer management |
| [`insdel.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/insdel.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Gap-buffer edits |
| [`editfns.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/editfns.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Point & regions |
| [`marker.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/marker.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Buffer markers |
| [`textprop.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/textprop.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Text properties |
| [`undo.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/undo.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Undo history |
| [`search.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/search.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | String search |
| [`regex-emacs.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/regex-emacs.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Regex engine |
| [`syntax.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/syntax.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Syntax tables |
| [`casefiddle.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/casefiddle.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Case conversion |
| [`casetab.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/casetab.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Case tables |
| [`category.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/category.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Char categories |
| [`composite.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/composite.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Glyph composition |
| **Editing & Text Engine** | **98%** | **100%** | **Buffer & text core** |

### 3. OS, I/O, Encodings & Native Formats

| Name | Min, % | Parity, % | Description |
|---|---:|---:|---|
| [`fileio.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/fileio.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | File I/O |
| [`filelock.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/filelock.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | File locking |
| [`dired.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/dired.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Directory listing |
| [`process.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/process.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Async processes |
| [`callproc.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/callproc.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Sync subprocesses |
| [`sysdep.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/sysdep.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | POSIX syscalls |
| [`timefns.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/timefns.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Time & clocks |
| [`atimer.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/atimer.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Async timers |
| [`inotify.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/inotify.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | File notifications |
| [`thread.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/thread.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Cooperative threads |
| [`coding.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/coding.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Coding systems |
| [`charset.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/charset.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Character sets |
| [`ccl.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/ccl.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | CCL bytecode |
| [`gnutls.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/gnutls.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | TLS networking |
| [`json.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/json.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | JSON parser |
| [`xml.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/xml.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | XML/HTML parser |
| [`decompress.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/decompress.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Zlib decompression |
| [`sqlite.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/sqlite.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | SQLite engine |
| [`emacs-module.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/emacs-module.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Dynamic C modules |
| **OS, I/O, Encodings & Formats** | **96%** | **100%** | **System & format layer** |

### 4. Interactive TUI & Editor Shell

| Name | Min, % | Parity, % | Description |
|---|---:|---:|---|
| [`keymap.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/keymap.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Key bindings |
| [`keyboard.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/keyboard.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Input event loop |
| [`callint.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/callint.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Interactive commands |
| [`cmds.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/cmds.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Basic edit commands |
| [`minibuf.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/minibuf.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Minibuffer completion |
| [`window.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/window.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Window layout |
| [`frame.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/frame.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Frame management |
| [`dispnew.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/dispnew.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Screen updates |
| [`xdisp.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/xdisp.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Display & redisplay |
| [`indent.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/indent.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Column & indent |
| [`term.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/term.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | TTY output |
| [`terminal.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/terminal.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Terminal handles |
| [`menu.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/menu.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Menus & dialogs |
| [`textconv.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/textconv.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Input conversion |
| [`bidi.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/bidi.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 85% | 100% | Bidirectional text |
| `emacs -nw` | 95% | 100% | Live TTY editing |
| **Interactive TUI & Shell** | **94%** | **100%** | **Terminal editor** |

### 5. GUI, Native Compilation, Tree-sitter & Daemon

| Name | Min, % | Parity, % | Description |
|---|---:|---:|---|
| [`xfaces.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/xfaces.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Faces & colors |
| [`font.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/font.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Font engine |
| [`fontset.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/fontset.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Fontset mapping |
| [`fringe.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/fringe.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Window fringes |
| [`image.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/image.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Image decoding |
| [`lcms.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/lcms.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Color management |
| [`pgtkterm.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/pgtkterm.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Live Wayland/X11 GUI |
| [`comp.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/comp.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Native Elisp compiler |
| [`treesit.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/treesit.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Tree-sitter AST |
| [`dbusbind.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/dbusbind.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | D-Bus IPC |
| [`sound.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/src/sound.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 85% | 100% | Audio playback |
| [`emacsclient.c`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lib-src/emacsclient.c?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Daemon & client |
| **GUI, Comp, Tree-sitter & Daemon** | **93%** | **100%** | **Full desktop Emacs** |

### 6. Standard Lisp Ecosystem (`emacs/test/lisp/`)

| Name | Min, % | Parity, % | Description |
|---|---:|---:|---|
| [`lisp/emacs-lisp`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/emacs-lisp?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Core Elisp libraries |
| [`startup.el`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/startup.el?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 100% | 100% | Startup & CLI |
| [`package.el`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/emacs-lisp/package.el?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Package manager |
| [`use-package.el`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/use-package?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Package configuration |
| [`lisp/jsonrpc.el`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/jsonrpc.el?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | JSON-RPC transport |
| [`lisp/calendar`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/calendar?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Calendar & iCalendar |
| [`lisp/image`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/image?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Image viewing |
| [`lisp/org`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/org?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Org mode |
| [`lisp/calc`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/calc?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Calculator |
| [`lisp/so-long.el`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/so-long.el?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Long-line handling |
| [`lisp/url`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/url?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | HTTP/URL client |
| [`lisp/mail`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/mail?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Mail & MIME |
| [`lisp/gnus`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/gnus?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | News & mail reader |
| [`lisp/progmodes`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/progmodes?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Programming modes |
| [`lisp/textmodes`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/textmodes?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Text & markup modes |
| [`lisp/eshell`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/eshell?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Emacs shell |
| [`lisp/international`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/international?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Multilingual & Mule |
| [`lisp/net`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/net?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | Network & TRAMP |
| [`lisp/vc`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/vc?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Version control |
| [`lisp/erc`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/erc?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 90% | 100% | IRC client |
| [`lisp/files.el`](https://git.savannah.gnu.org/cgit/emacs.git/tree/lisp/files.el?id=6e3df2a4b3e9156cd738b64e08fc28116071f42c) | 95% | 100% | Files, dired, buffers |
| **Standard Lisp Ecosystem** | **94%** | **100%** | **Full `emacs/test/lisp/`** |

---

## Verification & Current Status

Tracked strictly in [`TODO.md`](TODO.md) (`31 / 31` V2 waves `W0–W3` archived on `archive/v2-w0-w3`, plus `25 / 25` V3 contract-driven differential audit & remediation tasks `A0` + `D1–D3` closed):

1. **5-Axis Non-Compensatory Pareto Gate (`artifacts/audit/snapshot_d3.json`):** `PASS` against `snapshot_w3.json`, `snapshot_d1.json`, and `snapshot_d2.json` (`0` regressions; `461 / 461` ERT exact, `40 / 40` layered invariants, `0 / 500` diff-fuzz divergences, `0` active stubs, `0` arity/interactive/unbound-defvar debt, `100%` HostState GC roots, `0.0 Hz` idle wakeups).
2. **Real Daily Workflows (`scripts/audit/poc_h6_daily_workflow.py --strict` — `6 / 6 PASS`):** `28.75 MiB` JSON open+fold+nav+edit (`89.6 ms` vs `392.0 ms`), 47-file `magit` `loaddefs-generate` with exact MD5 parity (`42.3 ms` vs `80.6 ms`), multi-file `.eln` native compile & execution (`86.3 ms` vs `193.7 ms`), async pipe + timer (`75.7 ms` vs `84.9 ms`), live PTY `-nw` edit/save/quit, and headless Xvfb GTK3/Pango/Cairo PGTK GUI (`0` stdout leaks).
3. **3-Track Differential & GTK3/Daemon Gates:** calibrated `--planted-bad` judges ([`diff_contract_judge.py`](scripts/audit/diff_contract_judge.py), [`pty_screen_judge.py`](scripts/audit/pty_screen_judge.py), [`gtk3_and_abi_judge.py`](scripts/audit/gtk3_and_abi_judge.py)) verifying `XD-09`/`KM-03` minibuffer cursor parity (`2 / 2`), live `--batch` PTY streaming, `posix_spawnp`+`Poll` `call-process`, `51` headless-Xvfb GTK3-Oracle M8 probes (`0` FD 1 leak), and live `--daemon` ↔ `--emacsclient` roundtrip.
4. **Open Non-Blocking Follow-Ups:** `25` host/build-path `defvar` value diffs (e.g., installation paths and build strings), optional source-file modular splitting (`<= 1,500` LOC cap), post-parity off-main-thread concurrency (`Wave D4`), and macOS/Windows OS adapter ports.

---

## Bench Highlights

> [!NOTE]
> Zen 5 x86-64 Linux · Blood `--opt 3 --lto thin` vs **byte-compiled** GNU Emacs 32.0.50 (`lexical-binding: t`) · warmup + median of 5 via `./artifacts/tools/bench_gate --strict-all` (**66 / 66 end-to-end workloads strictly `< 1.0×`, geomean `42%`**, post-GC RSS `92.1 MiB` vs `120.5 MiB` — **1.31× lower RAM**).
> Only verified apples-to-apples Elisp / `.elc` / CLI workloads are listed.

### Latency

| Module | Benchmark | Size | Emacs 32, us | Bloodmacs, us | Delta |
|---|---|---|---:|---:|---:|
| `alloc.c` | `cons` alloc | 1M cons | 6,765 | **1,720** | **3.9×** |
| `alloc.c` | `car` / `cdr` walk | 1M cons | 7,363 | **996** | **7.4×** |
| `alloc.c` | GC sweep (dead) | 1M cons | 6,206 | **2,699** | **2.3×** |
| `alloc.c` | GC mark+sweep | 1M cons (50% live) | 8,063 | **3,751** | **2.1×** |
| `fns.c` | `gethash` | 100k keys | 2,570 | **315** | **8.2×** |
| `fns.c` | stable `sort` | 10k items | 1,218 | **381** | **3.2×** |
| `fns.c` | `mapcar #'1+` | 10k items | 78 | **26** | **3.0×** |
| `lread.c` | `read` + `prin1` | 2k forms | 2,788 | **1,907** | **1.5×** |
| `lread.c` | deep nested `read` | 10k depth | 54 | **16** | **3.4×** |
| `print.c` | cyclic `#1=` print | 1k ops | 1,061 | **330** | **3.2×** |
| `editfns.c` | `format` | 5k ops | 991 | **607** | **1.6×** |
| `character.c` | `char-from-name` | 2k lookups | 401 | **339** | **1.2×** |
| `eval.c` | `defun` + call | 1k ops | 3,949 | **1,051** | **3.8×** |
| `eval.c` | `catch` + `unwind` | 1k ops | 121 | **65** | **1.9×** |
| `buffer.c` | `forward-line` | 1M lines | 12,119 | **3,066** | **4.0×** |
| `search.c` | `search-forward` | 10 MB buffer | 2,189 | **263** | **8.3×** |
| `regex-emacs.c` | `re-search-forward` | 10 MB buffer | 14,272 | **3,171** | **4.5×** |
| `syntax.c` | `parse-partial-sexp` | 10 MB buffer | 47,684 | **14,160** | **3.4×** |
| `dired.c` | `directory-files` | 10k entries | 5,895 | **2,490** | **2.4×** |
| `process.c` | async pipe throughput | 100 MB | 207,110 | **33,142** | **6.2×** |
| `coding.c` | UTF-8 encode/decode | 50 MB | 227,514 | **25,167** | **9.0×** |
| `json.c` | JSON parse | 10 MB | 19,933 | **13,890** | **1.4×** |
| `xml.c` | XML parse | 10 MB | 85,996 | **31,106** | **2.8×** |
| `sqlite.c` | `sqlite-select` | 100k rows | 103,554 | **36,602** | **2.8×** |
| `emacs.c` | `--batch` cold start (full `.bdmp`) | 1 run | 14,118 | **4,953** | **2.9×** |
| `bytecode.c` | byte-compiled loop | 1M iters | 8,292 | **783** | **10.6×** |
| `bytecode.c` | recursive `fib(24)` | 150k calls | 1,723 | **261** | **6.6×** |
| `bytecode.c` | lexical closure dispatch | 100k calls | 1,567 | **262** | **6.0×** |
| `byte-opt.el` | self-compiled `.elc` execution | loop 1M + fib + clos | 11,513 | **1,324** | **8.7×** |
| `bytecomp.el` | CLI `-f batch-byte-compile` | 3 stdlib `.el` modules | 26,178 | **16,908** | **1.5×** |

### Memory (post-GC RSS)

| Module | Benchmark | Size | Emacs 32, MiB | Bloodmacs, MiB | Delta |
|---|---|---|---:|---:|---:|
| `alloc.c` | Post-GC 1M-cons workload RSS | after GC | 120.5 | **92.1** | **1.31×** |

---

## Quick Start

```sh
ulimit -s 8192 && BLOOD_JOBS=4 BLOOD_THREADS=4 BLOOD_CPU=native nice -n 19 \
  blood build cli.main --opt 3 --lto thin -o artifacts/tools/bloodmacs
./artifacts/tools/bloodmacs -Q --batch --eval '(princ (+ 1 2))'
./artifacts/tools/bloodmacs -Q --batch -l emacs/test/src/floatfns-tests.el -f ert-run-tests-batch-and-exit
nice -n 19 ./artifacts/tools/bench_gate --strict-all
nice -n 19 python3 scripts/audit/poc_h6_daily_workflow.py --strict
```

---

## Contributing

Bloodmacs accepts contributions on two independent tracks — see [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md):

- **Track A — Analytical Domain Design (zero Emacs or Blood knowledge required):** Research real competitors, map capability slots and invariants against the Wave 1 Vector Base Contracts ([`docs/design/README.md`](docs/design/README.md) — `inspector`, `mutator`, `generator`, `lens`), and write exhaustive Gherkin 3 corner-case suites using the local agent skill [`.agents/skills/bloodmacs-design-contribute/SKILL.md`](.agents/skills/bloodmacs-design-contribute/SKILL.md).
- **Track B — Core Engine Engineering:** Implement native GNU Emacs 32.0.50 C-primitives in Blood under the Zero-Trust engineering contract in [`AGENTS.md`](AGENTS.md).
