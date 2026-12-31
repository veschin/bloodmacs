# Bloodmacs Architecture Evaluation and Full FP/Contract Diff vs GNU Emacs 32.0.50

**Baseline Audited:** Frozen `snapshot_w3` Bloodmacs binary (`main` commit `ae71fc7`, zero mixed development edits; Task 03 edits isolated on `stash/task-03-batch-callproc`).
**Oracle Audited Against:** Frozen GNU Emacs 32.0.50 (`artifacts/oracle/install/bin/emacs`, `--without-x`), plus `/usr/bin/emacs` (GTK3 Doom reference) for Task 01 live interactive stands.
**Machine-Verified Ledger:** `artifacts/audit/full_diff_ledger.json` (`0.0%` false-positive rate enforced via Oracle self-calibration) + `docs/audits/v3-behavior-first-traces.md`.
**Audit Execution Cost:** Stage 1 fleet (`204/204` slices, `180/180` files) completed in **142.5s** (`4.78M` fresh input / `0.36M` output `flash_lite` tokens); Stage 3 sequential 3-track differential judge (`1,526` runnable probes) completed in **182.0s**.

---

## 1. Executive Diff Summary (Full 4-Layer Surface)

| Metric | Count | Share / Note |
|---|---:|---|
| Compatibility files audited (4 layers) | 180 | 100% (`80 src/*.c`, `70 src/*.h`, `6 lib-src/*.c`, `24 core lisp/*.el`) |
| Functional Points (FPs) cataloged | 2,003 | Across domains `M1..M8` |
| Formal behavioral contracts extracted | 1,677 | `1,441` batch elisp + `10` PTY stream + `10` perf + `65` interactive PTY + `151` doc-only |
| Noisy cheap-model probes rejected by Oracle | 320 | Auto-filtered (`INVALID_PROBE`); **0.0% false positives** |
| Valid runnable probes evaluated | 1,206 | `79.0%` probe validity across all 3 tracks |
| Exact matches (`MATCH`) | 1,076 | `89.2%` raw runnable parity; **`94.5%` effective parity** excluding Oracle `--without-x` & volatile probes |
| Raw divergences flagged | 130 | Triaged deterministically into 5 categories below |
| **True Bloodmacs defects (automated 3-track)** | **63** | `55` functional/streaming/UI defects + `8` object printer format defects (`#<process NAME>`, `#<frame NAME>`) |
| **Additional live pain-stand defects (Task 01)** | **9** | Caught on real `bdoom sync` / `doom doctor` / Vertico `C-x C-f` / `z m` stands |
| **Non-defect comparison artifacts (separated)** | **67** | `51` Oracle `--without-x` vs Bloodmacs PGTK build diffs + `13` volatile timing/path probes (Bloodmacs 8–15x faster) + `3` float ULP (`1e-7`) |

---

## 2. Subsystem-by-Subsystem FP & Contract Diff Matrix (`M1..M8`)

*Effective valid probes = `valid_runnable - (ora_no_x + volatile + ulp)` so build-config and timestamp probes never distort real parity.*

| Domain | Subsystem | FPs | Contracts | Effective Valid | Match | Effective Parity, % | True Defects (Func/UI/Strm) | Printer Format Diffs | Oracle `--without-x` Diffs | Volatile / ULP | Doc-Only (Blind Spot) | Live Stand Gaps (Task 01) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **M1** | Lisp Runtime, Compiler, Pdumper, CLI | 360 | 323 | 227 | 217 | 95.6 | 10 | 0 | 0 | 6 | 23 | 1 (`doom doctor` `(listp :all)`) |
| **M2** | Buffer, Text, Coding, Intervals, Markers | 304 | 265 | 235 | 224 | 95.3 | 11 | 0 | 1 | 0 | 18 | 0 |
| **M3** | Search, Regex, Syntax, Tree-sitter | 105 | 89 | 65 | 65 | 100.0 | 0 | 0 | 0 | 0 | 4 | 0 |
| **M4** | Command Loop, Keymaps, Minibuffer | 185 | 149 | 96 | 88 | 91.7 | 8 | 0 | 0 | 0 | 6 | 1 (`KM-03` cursor col) |
| **M5** | Windows, Frames, Faces, Fonts, Images | 299 | 247 | 134 | 124 | 92.5 | 9 | 1 | 11 | 3 | 15 | 1 (`mb-height` off-by-1) |
| **M6** | Unified Redisplay Engine (`xdisp`/`dispnew`) | 205 | 165 | 129 | 125 | 96.9 | 4 | 0 | 1 | 0 | 15 | 4 (ellipsis, `invisible`+`display`, `org-modern`, gutter width, `XD-09`) |
| **M7** | OS, Files, Dired, Process, ABI, Client | 334 | 291 | 195 | 175 | 89.7 | 13 | 7 | 1 | 7 | 53 | 2 (`dired.c` `completion-regexp-list`, `call-process` 2.74x stderr) |
| **M8** | TTY & PGTK Backends | 211 | 148 | 58 | 58 | 100.0* | 0* | 0 | 37 | 0 | 17 | 0 (needs GTK3 Oracle) |
| **Total** | **All 8 Domains (`180` files)** | **2,003** | **1,677** | **1,139** | **1,076** | **94.5** | **55** | **8** | **51** | **16** | **151** | **9** |

*\*`M8` has `37` Oracle `--without-x` build-config diffs; manual inspection surfaced `4` real Bloodmacs PGTK validation defects (`pgtk-set-monitor-scale-factor` crash, `pgtk-use-im-context` void, `x-create-frame` & `pgtk-own-selection-internal` missing batch/frame guards) that require a GTK3-enabled Oracle for full automated M8 parity.*

---

## 3. Architectural Evaluation of Current Bloodmacs (`M1..M8`) vs Reference Model

### What Is Architecturally Strong
- **Core Elisp VM, GC, Compiler, Search & Regex (`M1`, `M3`):** 8-byte tagged `Value`, precise GC (`100%` `HostState` root coverage), zero-move `GapSliceView`, real `bytecomp.el` (`magit` 47/47 faster than Oracle), native `.eln` (`0.283x` vs `libgccjit`), and `100.0%` (`65/65`) search/regex/syntax/treesit parity.
- **Unified `std.sys.Poll` + `TimerHeap` Event Loop (`M7`):** `0.0 Hz` idle wakeups in `-nw` and clean event multiplexing foundations.

### Six Structural / Seam Weaknesses Exposed by the Diff
1. **File Completion & `dired.c`/`fileio.c` Seam (`M7` <-> `M4`, CRITICAL UX BREAK):**
   `file-name-all-completions`, `file-name-completion`, and `read-file-name-internal` ignore `completion-regexp-list` (breaking all Vertico + Orderless file completion in `C-x C-f` / `SPC .`), `file-attributes-lessp` crashes with `wrong-type-argument`, and `file-system-info` silently returns `nil`.
2. **Batch Streaming & Subprocess Spawn/Poll Split (`M1`/`M7`, CRITICAL CLI UX BREAK):**
   `--batch` output buffers in memory until CLI argument exit (`4` independent `STREAM_GAP` failures: `0.0 ms` vs `250.5 ms`), `call-process` with separate stderr falls back to `fork()` + `sleep_ms(1)` (`2.74x` slower on `50x git`), `getenv-internal` fails on negative custom ENV entries (`CP-09`), and `make-network-process` / `serial-process-configure` / `play-sound-internal` skip argument validation. *(Note: core fixes for streaming, `call-process`, and `CP-09` are already prototyped on `stash/task-03-batch-callproc`.)*
3. **Redisplay Property Composition & Minibuffer/Window Geometry Seam (`M5`/`M6`/`M4`, CRITICAL UI BREAK):**
   `window-text-height` is off by 1 row (`22` vs Oracle `23`), directly cascading into expanded minibuffer height (`19` vs `18`) and cursor placement divergences (`XD-09` row 20 vs 23, `KM-03` col 10 vs 27). In `xdisp.c`, `buffer-invisibility-spec` custom string ellipsis (`(org-fold-outline . " [...] ")`) and `invisible`+`display` overlays (`[3 lines…]`) are overwritten by hardcoded `"..."`, `org-modern` `display` breaks adjacent to folds, `display-line-numbers` gutter width is off by 1 column, `frame-or-buffer-changed-p` always returns `nil`, and `overlay-arrow-variable-list` omits `overlay-arrow-position`.
4. **Text Intervals, Markers, Coding/Charset Metadata & Face Table Fidelity (`M2`/`M5`):**
   `intervals.c` ignores `default-text-properties` fallback and multibyte interval length flag; `markers-in` returns `nil`; `frame-face-hash-table` returns an empty hash table; `coding-system-aliases` misses `cp65001` and `coding-system-plist`/`charset-plist` omit canonical fields; `internal-set-lisp-face-attribute` skips type validation; `tty-suppress-bold-inverse-default-colors` returns `nil`.
5. **Runtime Edge-Case Validation, Obarray Representation & Object Printer Parity (`M1`/`M4`/`M7`):**
   `obarray-clear` / `internal--obarray-buckets` expose `#s(obarray ...)` hash-table wrappers instead of native `#<obarray n=0>`; `fmakunbound` allows unbinding `nil`/`t`; `daemon-initialized` / `open-termscript` fail to signal errors outside daemon/TTY; `eval.c:signal` / `menu.c:x-popup-dialog` / `pgtk-set-monitor-scale-factor` crash or produce empty output on error paths; `print.c` prints `#<process>` and `#<frame>` without names (`8` defects) and differs on raw unibyte high-byte printing; `callint.c` interactive prefix-arg (`10`) and `minibuf.c` interactive `minibuffer-contents` failed Track-3 PTY probes; `doom doctor` aborts on `(listp :all)`.
6. **Oracle Verification Gap for GUI (`M8`/`M5`) & C-ABI (`M7`):**
   `artifacts/oracle/install/bin/emacs` is built `--without-x`, leaving `51` PGTK/GUI/image/fontset probes unverified against an automated GTK3 Oracle, and `151` `doc_only` contracts (including `emacs-module.h` dynamic module ABI and `lib-src/emacsclient.c` wire protocol) require dedicated ABI/daemon test harnesses.

---

## 4. Complete Root-Cause Defect Clusters (72 Actionable Gaps -> 11 Engineering Classes)

Every single one of the `63` automated true defects + `9` Task-01 live-stand defects maps cleanly into **11 orthogonal whole-class engineering clusters** ready for Stage 4 task slicing:

| Cluster | Priority | Domains | Verified Gaps | Concrete Root-Cause Scope |
|---|---|---|---:|---|
| **C1. Batch Streaming, Fast `call-process` & `CP-09`** | **P0** | M1, M7 | 7 | Unbuffered `--batch` PTY streaming (4 `STREAM_GAP`), `posix_spawn`+`Poll` `call-process` (2.74x stderr gap), `getenv-internal` negative entry (`stash/task-03-batch-callproc` ready to integrate & verify) |
| **C2. Vertico File Completion & Dired/Fileio Parity** | **P0** | M7, M4 | 5 | `dired.c` `file-name-all-completions` / `file-name-completion` + `fileio.c` `read-file-name-internal` `completion-regexp-list` filtering (fixes Vertico `C-x C-f`!), `file-attributes-lessp`, `file-system-info` |
| **C3. Window/Minibuffer Geometry & Cursor Parity** | **P0** | M5, M6, M4 | 7 | `window-text-height` off-by-1 (`22` vs `23`), `mb-height` off-by-1, `XD-09`/`KM-03` minibuffer overlay cursor `(row, col)`, `minibuf.c` PTY `minibuffer-contents`, `set-frame-width` TTY root error, `window-combination-limit` / `resize-mini-window-internal` error checks |
| **C4. Folding, Invisibility Ellipsis & `display` Composition** | **P0** | M6, M2 | 5 | `xdisp.c` custom string ellipsis in `buffer-invisibility-spec` (`" [...] "`), `invisible`+`display` overlays (`[3 lines…]`), `org-modern` adjacent `display`, `display-line-numbers` gutter width, `overlay-arrow-variable-list` |
| **C5. `doom doctor` `(listp :all)` & Core Lisp/Obarray/Eval Edge Cases** | **P1** | M1 | 9 | Isolate & fix `doom doctor` `(listp :all)`, native `#<obarray n=0>` + `internal--obarray-buckets`, `fmakunbound` `setting-constant`, `daemon-initialized` error, `eval.c:signal` / `bytecode.c` error handling, `alloc.c:garbage-collect-maybe`, `cl-lib`/`nadvice` parity |
| **C6. Intervals, Markers, Category & Coding/Charset Metadata** | **P1** | M2 | 11 | `intervals.c` `default-text-properties` fallback + multibyte length, `markers-in`, standard `category-table` slot, `coding.c` `cp65001` alias + `coding-system-plist`/`charset-plist`/`coding-system-priority-list`, `composite-get-gstring` error type, `casefiddle` non-contiguous region |
| **C7. Interactive Command Loop, Keymaps & `callint` Parity** | **P1** | M4 | 6 | `callint.c` interactive prefix-arg (`10`) PTY failure, `keyboard.c` `keyboard-translate-table` / `event-convert-list` / `internal-handle-focus-in` / `posn-point`, `menu.c:x-popup-dialog` error handling |
| **C8. Faces, Images & Redisplay State Flags** | **P1** | M5, M6 | 8 | `xfaces.c` populated `frame-face-hash-table`, `internal-set-lisp-face-attribute` validation, `tty-suppress-bold-inverse-default-colors`, `dispnew.c` `frame-or-buffer-changed-p` + `open-termscript` + `ding`, `image.c` `cross-disabled-images` + `xpm-image-p` |
| **C9. Object Printer Format & Unibyte Printing Parity** | **P2** | M1, M7, M5 | 8 | Print `#<process NAME>` and `#<frame NAME 0x...>` 1:1 with GNU Emacs (`process.c`/`frame.c` 8 diffs) + verify unibyte string print escaping |
| **C10. Process/JSON/Sound/Serial/Module Validation Parity** | **P2** | M7 | 6 | `make-network-process` arg validation, `json.c` `json-escape-sequence-error` & infinity error, `play-sound-internal` & `serial-process-configure` `malformed-keyword-arg-list`, `emacs-module.h` `module-not-gpl-compatible` + dynamic `.so` ABI harness |
| **C11. GTK3/PGTK Oracle Calibration & `emacsclient` Wire Audit** | **P2** | M8, M5, M7 | 4+ | Calibrate `51` PGTK/GUI probes against GTK3-enabled Oracle (`/usr/bin/emacs` or PGTK build), fix `pgtk-set-monitor-scale-factor` / `pgtk-use-im-context` / `x-create-frame` / `pgtk-own-selection-internal` guards, and verify `lib-src/emacsclient.c` daemon wire protocol end-to-end |

---

## 5. Recommended Stage 4 Development Wave Frame (Pending Owner Approval)

1. **Wave `D1` (User Pain Closure — P0 Clusters `C1..C4`):** immediately fixes `bdoom sync` streaming + speed (via `stash/task-03-batch-callproc`), Vertico `C-x C-f` file completion (`dired.c` `completion-regexp-list`), Vertico minibuffer height & cursor (`window-text-height` + `XD-09`/`KM-03`), and `z m` folding rendering (`org-fold` custom ellipsis + `[3 lines…]` overlay + `org-modern` + gutter width).
2. **Wave `D2` (Core, Text, Command Loop & Face Parity — P1 Clusters `C5..C8`):** closes `doom doctor` `(listp :all)`, `intervals`/`markers`/`coding`, `callint`/`keyboard`, and `frame-face-hash-table` / `dispnew` / `image`.
3. **Wave `D3` (Printer, Validation, C-ABI, `emacsclient` & GTK3 Oracle — P2 Clusters `C9..C11`):** closes remaining printer/validation parity, adds GTK3-Oracle GUI differential verification for `M8`, and adds live `emacs-module.h` `.so` + `emacsclient` protocol gates.
4. **Wave `D4` (Post-Parity Architecture — Beyond GNU Emacs Single-Thread Ceiling):** evaluate off-main-thread execution / background parsing / async rendering only after `D1..D3` achieve clean parity.
