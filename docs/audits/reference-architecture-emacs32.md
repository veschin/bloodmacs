# Reference Architecture of GNU Emacs 32.0.50 (4-Layer Compatibility Model)

**Synthesized From:** 204 structured slice passports covering **180 files** (`463,613` raw LOC) across all 4 active Linux/PGTK compatibility layers of upstream GNU Emacs 32.0.50 (`artifacts/audit/passports_index.json`, `docs/audits/full_re_manifest.json`).
**100% Denominator Extracted:** **2,003 Functional Points (FPs)** and **1,677 Formal Behavioral Contracts** (`1,461` Track-1/2 batch/stream/perf probes + `65` Track-3 interactive `80x24` PTY probes + `151` doc-only C-ABI/daemon/GUI contracts).

---

## 1. Compatibility Surface by Layer (100% Denominator)

| Layer | Scope (`emacs/`) | Files | Raw LOC | Slices | Functional Points | Contracts | Role in Compatibility |
|---|---|---:|---:|---:|---:|---:|---|
| **Layer 1 (`src_c`)** | Active Linux C core (`emacs/src/*.c`) | 80 | 321,886 | 159 (145 + 14 PTY) | 1,594 | 1,356 | Native Elisp VM, GC, buffers, search, command loop, redisplay, OS/process, TTY & PGTK backends (`1,515` DEFUNs) |
| **Layer 2 (`src_h`)** | Active Linux C headers (`emacs/src/*.h`) | 70 | 29,676 | 15 domain packs | 107 | 94 | Bit flags, struct invariants, tagged object layout, and public dynamic module C ABI (`emacs-module.h`) |
| **Layer 3 (`lib_src`)** | Auxiliary Linux C binaries (`emacs/lib-src/*.c`) | 6 | 17,087 | 6 | 46 | 27 | `--daemon` <-> `emacsclient` wire protocol (`emacsclient.c`) plus `hexl`, `etags`, `ebrowse`, `movemail`, `make-docfile` |
| **Layer 4 (`core_lisp`)** | Core interface Lisp (`emacs/lisp/*.el`) | 24 | 94,964 | 24 | 256 | 200 | Consumer-side contract: C hooks, C defvars, text/overlay properties, `.elc`/`.eln`/`.pdmp`/`DOC` formats expected by unmodified `emacs/lisp/` |
| **Total** | **Full Linux/PGTK Compatibility Surface** | **180** | **463,613** | **204** | **2,003** | **1,677** | **Complete native engine + C ABI + daemon protocol + stdlib consumer seams** |

*Explicitly outside Linux/PGTK scope:* remaining 1,655 pure-Elisp mode/package files in `emacs/lisp/` (executed unmodified atop the 4 layers), static `emacs/etc/` data tables (read directly via `data-directory`), and non-Linux/legacy-X11 platform trees (`nt/`, `nextstep/`, `java/`, `msdos/`, `lwlib/`, `xterm.c`, `w32*.c`, `ns*.c`).

---

## 2. Unified 8-Domain Reference Architecture (`M1..M8`)

```
                    +---------------------------------------------------+
                    |  Layer 4: Unmodified emacs/lisp/ (1,679 .el)      |
                    |  loadup, startup, subr, simple, minibuffer,       |
                    |  bytecomp, comp, window, frame, faces, server     |
                    +-------------------------+-------------------------+
                                              | (DEFUN / DEFVAR / C-hooks / Props)
+---------------------------------------------+---------------------------------------------+
|                                  NATIVE C ENGINE CORE                                     |
|                                                                                           |
|  [M1 Runtime & Compiler] <---> [M2 Buffer, Text, Coding & Intervals] <---> [M3 Search &   |
|  alloc, eval, bytecode,        buffer, insdel, editfns, marker, undo,      Regex/Syntax/  |
|  lread, print, data, fns,      intervals, itree, textprop, coding,         Tree-sitter]   |
|  comp, pdumper, doc, emacs     charset, chartab, bidi, composite           regex, syntax, |
|            ^                                ^                              search, treesit|
|            |                                |                                             |
|            v                                v                                             |
|  [M4 Command Loop, Keymaps & Minibuffer] -> [M5 Windows, Frames, Faces & Fonts]           |
|  keyboard, keymap, minibuf, cmds,           window, frame, xfaces, font, fontset,         |
|  callint, menu, indent                      ftfont, fringe, image, lcms                   |
|            |                                              |                               |
|            v                                              v                               |
|  [M7 OS, IO, Process, Timers, Libs & ABI]   [M6 Unified Redisplay Engine]                 |
|  callproc, process, fileio, dired, atimer,  xdisp (39.9k LOC), dispnew                    |
|  filelock, inotify, thread, gnutls, json,                 |                               |
|  xml, sqlite, dbus, emacs-module.h,                       v                               |
|  lib-src/emacsclient                        [M8 Backends: TTY & PGTK]                     |
|                                             term, terminal, pgtkterm, pgtkfns,            |
|                                             pgtkim, pgtkmenu, pgtkselect, gtkutil         |
+-------------------------------------------------------------------------------------------+
```

### Domain Functional-Point & Contract Breakdown

| Domain | Scope | Slices | Total FPs | Contracts | Cross-File Seams | Primary Upstream C/H/Lisp Files |
|---|---|---:|---:|---:|---:|---|
| **M1** | Lisp Runtime, Eval, Bytecode, Native-Comp, Pdumper, CLI | 37 | 360 | 323 | 150+ | `alloc.c`, `eval.c`, `bytecode.c`, `data.c`, `fns.c`, `lread.c`, `print.c`, `comp.c`, `pdumper.c`, `emacs.c`, `loadup.el`, `startup.el`, `bytecomp.el`, `comp.el` |
| **M2** | Buffer, Gap, Markers, Undo, Intervals, Overlays, Coding, Bidi | 30 | 304 | 265 | 120+ | `buffer.c`, `insdel.c`, `editfns.c`, `marker.c`, `undo.c`, `intervals.c`, `itree.c`, `textprop.c`, `coding.c`, `charset.c`, `chartab.c`, `bidi.c`, `composite.c`, `mule.el` |
| **M3** | Search, Regex, Syntax Tables, Tree-sitter | 11 | 105 | 89 | 40+ | `search.c`, `regex-emacs.c`, `syntax.c`, `treesit.c`, `treesit.el`, `isearch.el`, `hideshow.el` |
| **M4** | Command Loop, Keymaps, Minibuffer, Interactive Dispatch | 20 | 185 | 149 | 80+ | `keyboard.c`, `keymap.c`, `minibuf.c`, `callint.c`, `cmds.c`, `indent.c`, `menu.c`, `minibuffer.el`, `simple.el` |
| **M5** | Windows, Frames, Faces, Fonts, Images, Color Management | 29 | 299 | 247 | 110+ | `window.c`, `frame.c`, `xfaces.c`, `font.c`, `fontset.c`, `ftfont.c`, `fringe.c`, `image.c`, `lcms.c`, `window.el`, `frame.el`, `faces.el` |
| **M6** | Unified Redisplay Engine | 22 | 205 | 165 | 90+ | `xdisp.c` (39,911 LOC), `dispnew.c`, `dispextern.h` |
| **M7** | OS, Files, Dired, Processes, Timers, Libs, Dynamic Modules, Client | 35 | 334 | 291 | 130+ | `callproc.c`, `process.c`, `fileio.c`, `dired.c`, `atimer.c`, `thread.c`, `sysdep.c`, `json.c`, `sqlite.c`, `xml.c`, `emacs-module.c/.h`, `lib-src/emacsclient.c`, `files.el`, `server.el` |
| **M8** | Terminal (`-nw`) & Wayland/GTK3 (`pgtk`) Backends | 20 | 211 | 148 | 80+ | `term.c`, `terminal.c`, `pgtkterm.c`, `pgtkfns.c`, `pgtkim.c`, `pgtkmenu.c`, `pgtkselect.c`, `gtkutil.c`, `term/xterm.el`, `term/tty-colors.el` |
| **Total** | **8 Domains** | **204** | **2,003** | **1,677** | **800+** | **180 files across 4 layers** |

---

## 3. Critical Cross-File Architectural Flows (Where Single-File Audits Fail)

1. **Interactive Completion Flow (Vertico + Orderless + Minibuffer):**
   `keyboard.c:command_loop_1` -> `keymap.c:read_key_sequence` -> `minibuf.c:read_minibuf` (`minibuffer-setup-hook`, `front-sticky`/`rear-nonsticky` prompt properties) -> `minibuffer.el` / `fileio.c:read-file-name-internal` -> `dired.c:file-name-all-completions` (**MUST filter via `completion-regexp-list` and `completion-ignore-case`**) -> `post-command-hook` updates `*Minibuf-1*` `after-string` overlay -> `window.c:window-text-height` + `xdisp.c:resize_mini_window` + `xdisp.c:load_overlay_strings` -> `dispnew.c` places terminal/GUI cursor at exact `(row, col)`.
2. **Folding & Virtual Text Rendering Flow (`z m` / `hideshow` / `org-fold` / `org-modern`):**
   `hideshow.el` / `org-fold` creates overlays/text-properties (`invisible`, `display`, `before-string`, `after-string`, `priority`) in `intervals.c` / `itree.c` -> `xdisp.c:handle_invisible_prop` resolves `buffer-invisibility-spec` (**custom string ellipsis `(sym . " [...] ")`** AND overlay `display` replacement strings like `[3 lines…]`, NOT hardcoded `"..."`) -> `xdisp.c:handle_display_prop` + `display-line-numbers` gutter width calculation -> `dispnew.c` incremental update.
3. **Batch CLI Streaming & Synchronous Subprocess Flow (`bdoom sync` / `doom doctor`):**
   `emacs.c` CLI arg loop (`noninteractive = t`) -> `print.c:strout`/`princ`/`message` writes directly to OS `stdout`/`stderr` (live incremental PTY delivery, zero exit-burst buffering) -> `callproc.c:call_process` uses `posix_spawn` + event-driven poll (zero `fork()` page-table copy, zero `sleep_ms(1)` spin) and `getenv-internal` honors negative custom ENV entries (`t`).
4. **Dynamic C-Module ABI & Daemon Client Flow:**
   `emacs-module.h` (`struct emacs_runtime`, `struct emacs_env_25..29`, `plugin_is_GPL_compatible`, non-local exit propagation, global refs) <-> `emacs-module.c`; `lib-src/emacsclient.c` <-> `lisp/server.el` (`-auth`, `-dir`, `-eval`, `-tty`, `-window-system`, quote escaping).
5. **Single-Thread Concurrency Invariant:**
   Upstream GNU Emacs executes Elisp evaluation and redisplay strictly on a single main thread (`thread.c` cooperative GIL). Responsiveness relies on non-blocking I/O multiplexing (`process.c` / `atimer.c`), incremental viewport-only redisplay (`xdisp.c`), and `QUIT` (`C-g`) polling inside long C loops (`keyboard.c`).

---

## 4. Explicit `Evidence v2` Blind-Spot Categories (Outside Automated Batch/PTY Probes)

Of the `1,677` extracted contracts, `151` are explicitly marked `doc_only` (non-batch-verifiable) and `320` noisy cheap-model probes were auto-rejected by Oracle calibration (`0%` false positives):
- **Wayland/PGTK GUI runtime (`M8`, `M5`):** `pgtkterm.c`, `pgtkfns.c`, `pgtkim.c`, `pgtkmenu.c`, `pgtkselect.c`, `gtkutil.c`, `image.c`, `fontset.c`, `ftfont.c` — requires a live GTK3/PGTK Oracle binary (our frozen `artifacts/oracle/install/bin/emacs` is compiled `--without-x`, creating `51` build-config divergences when compared against Bloodmacs's PGTK-enabled build).
- **C-ABI binary interop (`M7`):** `emacs-module.h` versioned struct layouts (`emacs_env_25..29`), `vterm` / third-party `.so` loading, and `module-not-gpl-compatible` error discrimination.
- **External daemon/CLI wire protocols (`M7`):** `lib-src/emacsclient.c` Unix-socket / TCP framing, `-nw`/`-c` frame handoff, and auxiliary binaries (`etags`, `ebrowse`, `hexl`, `movemail`).
- **Large-scale interactive responsiveness (`M4`/`M6`):** `C-g` interruption latency mid-C-loop, multi-megabyte org/JSON scrolling, and multi-window split interactions.
