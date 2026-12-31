# V3 Behavior-First Live Pain Stands and Traces (Task 01)

**Date:** 2026-12-31
**Oracle Binaries (Read-Only):** `artifacts/oracle/install/bin/emacs` (vanilla GNU Emacs 32.0.50), `/usr/bin/emacs` (Doom `-nw` reference)
**Target Binary:** `artifacts/tools/bloodmacs` (V2 `snapshot_w3` baseline `d056f313`)
**Isolation:** Strictly headless PTY (`WAYLAND_DISPLAY` and `DISPLAY` unset), `nice -n 19`, `BLOOD_THREADS=1`, strictly read-only on Doom Emacs (`/home/veschin/.config/emacs`, `/home/veschin/.config/doom`) and Oracle Emacs.

---

## 1. Stand 1 — `bdoom sync` / `doom doctor` PTY Streaming & `call-process` Overhead

### Observed A/B Measurements

| Check | Oracle GNU Emacs 32.0.50 | Bloodmacs | Delta / Verdict |
|---|---:|---:|---|
| `doom doctor` PTY first byte, ms | 149.6 | 148.5 | — |
| `doom doctor` PTY streaming spread, ms | 3,615.5 (42 chunks) | 0.0 (1 chunk) | **STREAM_GAP:** buffered until exit |
| `doom doctor` output completeness, bytes | 2,758 | 1,388 (`rc=0`) | **SEMANTIC_GAP:** aborts mid-check with `! Attempt to load DOOM failed (listp :all)` |
| `--batch` `princ` + external `/bin/sleep 0.25` + `princ` PTY spread, ms | 250.5 (2 chunks, first 18.7 ms) | 0.0 (1 chunk, first 257.4 ms) | **STREAM_GAP:** batch output buffered until CLI arg completion |
| 50x `call-process` `git rev-parse` with combined stdout (`t`), ms | 20 | 26 | 1.30x |
| 50x `call-process` `git rev-parse` with separate stderr (`(list t FILE)`), ms | 23 | 63 | **PERF_GAP (2.74x slower):** `fork()` fallback + `sleep_ms(1)` spin |
| `getenv-internal` on negative ENV entry (`PoC B CP-09`) | `("bar" t "" nil)` | `("bar" nil "" nil)` | **SEMANTIC_GAP:** returns `nil` instead of `t` |

### Confirmed Root Causes & Hot C Files
1. **`emacs/src/print.c` + `emacs/src/emacs.c` (`cli/main_batch.blood`):** in `--batch` mode, stdout/stderr accumulates in memory and flushes only after a full CLI argument (`-l` / `--eval`) finishes, causing 1.9s+ silence on `bdoom sync` and 1-chunk burst on `doom doctor`.
2. **`emacs/src/callproc.c` + `emacs/src/process.c` (`core/os/process.blood`):** `posix_spawn` only runs for `/dev/null` output; pipe capture falls back to `fork()` and simultaneous stdout/stderr drain polls with `sleep_ms(1)` instead of `Poll`.
3. **`emacs/src/callproc.c` (`getenv-internal`):** negative custom-ENV entries without `'='` return `nil` instead of `t`.
4. **Uninvestigated `doom doctor` `(listp :all)` error:** reproduces directly under `doom doctor` (`> Checking Doom Emacs... ! Attempt to load DOOM failed (listp :all)`), pointing to a `core/` / `eval.c` / `fns.c` / `loadup` / Doom-macro or `cl-lib` seam to isolate in Wave 0.

---

## 2. Stand 2 — Real Vertico Autocomplete (`M-x` & `C-x C-f`) in Headless PTY

### Observed A/B Measurements

| Scenario (`120x35` headless PTY, Doom config) | Oracle Doom Reference | Bloodmacs | Verdict |
|---|---|---|---|
| `M-x` + `find-f` candidate count (`vertico--total`) | 73 (`find-file`, `find-function`, ...) | 74 (`find-file`, `find-function`, ...) | Filtering works on obarray |
| `M-x` + `find-f` minibuffer height & cursor row | height `18`, cursor `[17, 17]` | height `19`, cursor `[16, 17]` | **UI_GAP (off-by-1 row / height):** matches `PoC C XD-09` class |
| `C-x C-f` + `conf` candidate count (`vertico--total`) | **2** (`config.el`, `config.org`) | **12** (`init.el`, `config.el`, `custom.el`, ...) | **CRITICAL SEMANTIC_GAP:** zero filtering! |
| `C-x C-f` + `conf` + `TAB` result (`minibuffer-contents`) | `"~/.config/doom/config.el"` (`1` cand) | `"~/.config/doom/init.el"` (`12` cands) | **CRITICAL UX BREAK:** `TAB` inserts wrong file (`init.el`)! |

### Vanilla GNU Emacs 32.0.50 Minimal Reproducer (Zero Doom Dependency)
```elisp
(let ((completion-regexp-list '("conf")))
  (list 'rfn (sort (read-file-name-internal "~/.config/doom/" nil t) #'string<)
        'fn-all (sort (file-name-all-completions "" "~/.config/doom/") #'string<)
        'fn-comp (file-name-completion "" "~/.config/doom/")))
```
- **Oracle GNU Emacs 32.0.50:** `(rfn ("config.el" "config.org") fn-all ("config.el" "config.org") fn-comp "config.")`
- **Bloodmacs:** returns all 15 directory entries (`"../"`, `"./"`, `".git/"`, `"init.el"`, ...) and `fn-comp = ""`.

### Confirmed Root Causes & Hot C Files
1. **`emacs/src/dired.c` (`file-name-all-completions`, `file-name-completion`) + `emacs/src/fileio.c` (`read-file-name-internal`):** completely ignore `completion-regexp-list` (and must also be audited for `completion-ignore-case` and predicate handling). Because `orderless` filters file completions by binding `completion-regexp-list` and passing prefix `""`, **all Vertico + Orderless file completion (`C-x C-f`, `SPC .`, `SPC f f`) fails to filter**.
2. **`emacs/src/xdisp.c` (`resize_mini_window`, `load_overlay_strings`) + `emacs/src/minibuf.c`:** expanded multi-line `after-string` minibuffer computes `mb-height` off by 1 and places terminal cursor at wrong `(row, col)` (`XD-09` row 20 vs 23; `KM-03` col 10 vs 27).

---

## 3. Stand 3 — Real `z m` (`evil-close-folds`) & Folding Rendering / Responsiveness

### Observed A/B Measurements

| Scenario (`120x35` headless PTY / batch) | Oracle | Bloodmacs | Verdict |
|---|---|---|---|
| `config.org` (`40.7 KB`, `org-mode` + `org-modern`) `z m` wall time | 1,829.4 ms (settle 1,388.6 ms) | 854.4 ms (settle 413.6 ms) | Bloodmacs faster on `40 KB` file |
| `config.org` `z m` folded ellipsis rendering | `1  - Core [...]`, `228  - Editing and keys [...]` | `1  - Core...`, `228 * Editing and keys...` | **UI_GAP (2 defects):** ignores custom ellipsis string `(org-fold-outline . " [...] ")` in `buffer-invisibility-spec`, AND drops `org-modern` `display` replacement on folded line `228` |
| `config.el` (`38.3 KB`, `hs-minor-mode`) `z m` wall time | 2,015.2 ms (settle 1,574.4 ms) | 854.5 ms (settle 413.7 ms) | Bloodmacs faster (`89` overlays both) |
| `2,000`-block synthetic `.el` (`hs-hide-all`, `2,000` overlays, batch) | 73.7 ms | 58.2 ms | Bloodmacs faster |
| `2,000`-block `.el` interactive `-nw` `z m` + `5x j` + `z r` | `zm` 1,757 ms, `R01: 1 (defun fn-0 (x)[3 lines…])`, cur `[1, 6]` | `zm` 906 ms, `R01: 1 (defun fn-0 (x)...)`, cur `[1, 7]` | **UI_GAP (2 defects):** drops `hs-set-up-overlay` `display` property (`[3 lines…]`) on invisible overlays (renders hardcoded `...`), AND `display-line-numbers` column width off by 1 (`col 7` vs `col 6`) |
| `1.5 MiB` formatted JSON (`hs-hide-all`, batch) | 27.4 ms | 4.3 ms | Bloodmacs faster |

### Confirmed Root Causes & Architectural Boundary
1. **`emacs/src/xdisp.c` (`handle_invisible_prop`, `load_overlay_strings`, `handle_display_prop`):**
   - `buffer-invisibility-spec` custom string ellipsis entries like `(org-fold-outline . " [...] ")` are collapsed to hardcoded `"..."` instead of rendering the specified string (or `display-table` slot 4).
   - Overlays carrying BOTH `invisible` and `display` (used by Doom's `+fold-hideshow-set-up-overlay-fn` for `[3 lines…]`) lose their `display` replacement string and fall back to `"..."`.
   - `org-modern` heading `display` property breaks when adjacent to a folded invisible span (line 228 `* Editing` vs `- Editing`).
   - `display-line-numbers` gutter width differs by 1 column (`cur col 7` vs `col 6` on a 10,000-line buffer).
2. **Single-thread responsiveness boundary:** on `40 KB–1.5 MiB` buffers with up to `2,000` overlays, Bloodmacs executes `z m` faster than Oracle GNU Emacs, confirming that synchronous Elisp blocking during heavy tree-sitter/LSP/large-file folds is inherited from GNU Emacs's single-threaded Elisp VM. Wave-0 audit will additionally target `keyboard.c` (`C-g` / `quit-flag` / `input-pending-p` polling inside long C loops) and `intervals.c` / `itree.c` scaling so Bloodmacs never stalls worse than GNU Emacs, while off-main-thread execution remains a post-parity Wave `A3+` architecture topic.

---

## 4. Empirically Updated Hot C Files Map (Wave 0 Input for Task 06)

Based on the live behavior-first traces above, **`dired.c`** and **`fileio.c`** (root cause of Vertico file completion failure) are promoted into Wave 0 alongside the core interactive/IO/display files, replacing lower-signal batch candidates or expanding the Wave-0 hot contour to **16 hot C files** (or prioritizing the top 14 with `dired.c` + `fileio.c` mandatory):

| Priority | Upstream C File (`emacs/src/`) | Traced Live Failure / Seam | Target Tracks |
|---|---|---|---|
| **P0** | `dired.c` | `file-name-all-completions` / `file-name-completion` ignore `completion-regexp-list` (breaks Vertico + Orderless `C-x C-f`) | Track 1 |
| **P0** | `fileio.c` | `read-file-name-internal`, file name handlers, `substitute-in-file-name`, `expand-file-name` | Track 1 |
| **P0** | `xdisp.c` | Custom `buffer-invisibility-spec` string ellipsis, `invisible` + `display` overlay (`[3 lines…]`), `org-modern` `display` adjacent to fold, `display-line-numbers` gutter width, `resize_mini_window` height & cursor (`XD-09`) | Track 1 + Track 3 |
| **P0** | `minibuf.c` | `read_minibuf`, `minibuffer-setup-hook`, `completion-boundaries`, live hook cursor (`KM-03`) | Track 1 + Track 3 |
| **P0** | `keyboard.c` | `command_loop_1`, `post-command-hook`, `C-g` / `quit-flag` interruptibility in long loops, `read_key_sequence` | Track 1 + Track 3 |
| **P0** | `keymap.c` | `overriding-terminal-local-map`, minor-mode/evil-collection map precedence (`vertico-map`, `corfu-map`) | Track 1 + Track 3 |
| **P0** | `callproc.c` | `call-process` pipe/stderr spawn & poll overhead, `getenv-internal` negative entry (`CP-09`) | Track 1 + Track 2 |
| **P0** | `print.c` | Unbuffered incremental `--batch` PTY streaming (`princ`/`message`/`terpri`) | Track 1 + Track 2 |
| **P0** | `emacs.c` | `--batch` CLI argument loop, exit codes, startup/hook ordering | Track 1 + Track 2 |
| **P0** | `process.c` | Async subprocess pipe/PTY draining, filters, sentinels, `Poll` multiplexing | Track 1 + Track 2 |
| **P1** | `window.c` | Minibuffer window sizing, scrolling over folded/invisible lines, `window-text-pixel-size` | Track 1 + Track 3 |
| **P1** | `dispnew.c` | Incremental terminal redraw, cursor positioning after overlay updates | Track 3 |
| **P1** | `textprop.c` | Text property stickiness (`rear-nonsticky`, `front-sticky`, `invisible`, `display`, `cursor-intangible`) | Track 1 + Track 3 |
| **P1** | `intervals.c` / `itree.c` | Overlay interval tree ordering, priority tie-breaking, large-buffer overlay lookup | Track 1 + Track 2 |
| **P1** | `pgtkterm.c` | Wayland/PGTK GUI frame/childframe (`corfu`, `vertico`), cursor & input parity | Track 3 (Xvfb) |
