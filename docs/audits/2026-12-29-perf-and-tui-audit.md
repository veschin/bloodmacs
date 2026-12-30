# Bloodmacs Performance Profiling & Interactive TUI Parity Audit

**Date:** 2026-12-29  
**Targets:** `./artifacts/tools/bloodmacs` + `./artifacts/tools/bloodmacs.bdmp` vs `./artifacts/oracle/install/bin/emacs` (GNU Emacs 32.0.50)  
**Host:** Linux x86_64 (`amd-f26m68`, 8 CPUs), `blood 0.0.22 (#22a8a91f)`, `TERM=xterm-256color`, `120x35` tmux PTY  
**Infrastructure added:**
- `.agents/skills/bloodmacs-profile/` (`scout-env.py`, `profile-workflow.py`, `profile-elisp.py`)
- `.agents/skills/bloodmacs-debug/` (`tui-smoke-suite.py`, `capture-tui.py`, `trace-run.py`)

---

## 1. Executive Summary

While Bloodmacs beats C Emacs on tight microbenchmarks in `bench_gate` (e.g., `cons_walk_1M` 12%, `search_fwd_10mb` 10%, `re_search_10mb` 24%, `eval_defun_call_1k` 20%), **real user workflows (`bdoom`, cold spawns, macroexpand, byte-compile, `bdoom run -nw`) suffer from severe, previously unmeasured runtime allocation bugs and an incomplete TUI/GUI redisplay + command-loop pipeline**:

1. **14.96 GiB heap churn in a 130 ms `bdoom version` run (`core/runtime/reader.blood:1457`):** `read_from_bytes_pos_opts` pre-allocates `Vec<ReadFrame>` up to `16,384 * 24B = 384 KiB` on every single `(read ...)` call regardless of expression size.
2. **116.8 MiB / 900,550 heap allocations on EVERY cold start (`core/runtime/gc.blood:1698-1699` + unbaked `.bdmp`):** `Vm.equal` allocates two `Vec`s per call (`450,275x` during `post_init_expr`'s O(N^2) `coding-system-alist` loop because `bloodmacs--dump-post-inited` is `nil` in `bloodmacs.bdmp`).
3. **173.8 MiB wasted in `BcCache.new()` (`core/runtime/bytecode.blood:12832`):** `exec_bytecode` allocates and discards a fresh `192 KiB` `BcCache` (three `64 KiB` hash tables + 128 frames) on every top-level `.elc` `(byte-code ...)` form (`890x` in `doom version`, `352x` in `byte-compile-file seq.el`).
4. **Fake AOT `native-comp` overhead (`core/compiler/native_comp.blood`):** `(native-comp-available-p)` returns `t`, causing `bdoom sync` / `sync -u` to run GNU Emacs `comp.el` over Elisp packages to emit interpreted LIMPLE `.eln` (`BMELN001`) instead of native x86-64 machine code — paying compile latency without native speedup.
5. **Broken `bdoom run -nw` (4/10 vs Oracle 9/10 on warmed-Emacs TUI smoke suite):**
   - `cli/nw_loop.blood:528` (`render_vm_frame`) passes raw unstyled buffer bytes to `ui.redisplay.layout_text_into_desired` (`core/ui/redisplay.blood:448`), ignoring `display` properties (17 runs in `*doom*` -> zero centering, missing `SPC f r` shortcut hints), `face` properties (19 runs -> monochrome `rich_sgr=1` vs Oracle's `71` / system Emacs `31`), overlays, `invisible`, `window-margins`, and `menu-bar-mode`. (`cli/gui_loop.blood:838,913` overlays `face`/`font-lock-face`/image-only `display` via `apply_window_faces_and_images`, but still lacks non-image `display`, overlays, `invisible`, `window-margins`, `menu-bar-mode`, and box drawing.)
   - `cli/nw_loop.blood` and `cli/gui_loop.blood` have `0` calls to `pre-command-hook`, `post-command-hook`, or `tty-run-terminal-initialization`, and `nw_loop.blood:430` falls back to hardcoded `(Emacs)` mode-line when `format-mode-line` returns empty.
   - Pressing `RET` on `*doom*` dashboard buttons errors with `peculiar error: "No search pattern"`; `SPC` binds to `evil-forward-char` instead of Doom leader.
   - Startup blocks for `4.3–7.9 s` before first frame due to synchronous `straight` package rebuilds (`10` child `bloodmacs` + `10` `git` + `makeinfo`/`install-info`).
6. **Silent failure in `bdoom doctor`:** finishes in `228.6 ms` only because Doom loading fails early with `! Attempt to load DOOM failed (:all)`.

---

## 2. Measured Performance Profile (Bloodmacs vs GNU Emacs 32.0.50)

All measurements taken sequentially with `nice -n 19` using `bloodmacs-profile` scripts.

| Workflow | Bloodmacs (ms) | Oracle Emacs 32 (ms) | Ratio (BM/Emacs) | BM Insns / Emacs Insns | BM Heap Allocs / Bytes | Regime / Primary Bottleneck |
|---|---:|---:|---:|---|---|---|
| `cold-eval` (`--batch --eval '(+ 1 2)'`, ABBA 6+1w) | 20.04 | 16.20 | **1.24x** | 502.2M / 148.2M (3.39x) | 985.9K / 144.3 MiB | `ALLOCATOR_BOUND`: `Vm.equal` (900.5K allocs, 116.8 MiB) + `post_inited=nil` |
| `el-macroexpand` (300x `cl-loop`, ABBA 6+1w) | 28.14 | 24.09 | **1.17x** | 656.1M / 273.7M (2.40x) | 1.02M / **2,075.4 MiB** | `ALLOCATOR_BOUND`: `reader.blood:1457` (1,905.6 MiB in 7,634 calls) |
| `el-bytecomp` (`seq.el`, ABBA 6+1w) | 61.46 | 44.11 | **1.39x** | 1,079.9M / 516.8M (2.09x) | 1.22M / **11,528.0 MiB** | `FRONTEND_BOUND`: `reader.blood:1457` (11,249.4 MiB in 40,020 calls) + `BcCache.new` (68.8 MiB) |
| `doom-version` (`EMACS=... bin/doom version`, med of 3) | 131.18 | 76.85 | **1.71x** | 2,204M / n/a | 1.48M / **15,397.2 MiB** | `FRONTEND_BOUND`: `reader.blood:1457` (**14,957.3 MiB** in 55,369 calls) + `BcCache.new` (**173.8 MiB** in 890 calls) |
| `doom-cli-lib` (`early-init.el` + `doom-cli.el`, Elisp timed) | 83.77 | 58.18 | **1.44x** | n/a | 0 GCs / 2 GCs | `early-init.el` 70.6 ms vs 29.3 ms (2.41x); `lisp/doom` 9.5 ms vs 4.1 ms (2.32x) |
| `doom-boot-nw` (tmux 120x35 first render, with `strace`) | 7,915.73 | 523.94 | **15.11x** | n/a | 30 execve / 2 execve | `SUBPROCESS_BOUND`: 10 child `bloodmacs` + 10 `git` + 2 `makeinfo` (`straight` rebuilds in `config.el`) |
| `doom-boot-nw` (tmux 120x35 first render, no `strace`) | 4,323.62 | 211.04 | **20.49x** | n/a | n/a | Synchronous `straight` rebuilds + slow `.el` loading before `nw_loop` |
| `native-compile` single file (`seq.el -> .eln`, `-Q`) | 209.3 (260.8 wall) | 487.4 (528.7 wall) | 0.43x | n/a | 99.4 KB `.eln` (LIMPLE IR) | Faster than `libgccjit` on single file, but output is interpreted LIMPLE (`BMELN001`), NOT machine code |
| `doom-doctor` (`EMACS=... bin/doom doctor`) | 228.57 *(INVALID)* | 3,581.22 *(errored)* | n/a | n/a | 8 execve / 12 execve | Bloodmacs failed early: `! Attempt to load DOOM failed (:all)` |

### Top Runtime Allocation Hotspots (from `blood profile --alloc`)

| Rank | Source Site | Measured Churn | Root Cause |
|---:|---|---|---|
| 1 | `core/runtime/reader.blood:1457` (`read_from_bytes_pos_opts`) | **14,957.3 MiB** (`55,369x`) in `doom version`; **11,249.4 MiB** (`40,020x`) in `bytecomp` | `init_fc = min((n - start) >> 1, 16384)` allocates up to `384 KiB` of `ReadFrame` per `(read ...)` call on large buffers/files instead of starting at `32..64` (or reusing a scratch `Vec` on `Vm`). |
| 2 | `core/runtime/gc.blood:1698-1699` (`Vm.equal`) | **116.8 MiB** (`900,550x`) on every cold start (`(+ 1 2)`) | Allocates `sa`/`sb: Vec.with_capacity(16)` unconditionally on every `Vm.equal` call — even for flat strings/symbols/numbers — amplified by `post_init_expr`'s O(N^2) `coding-system-alist` loop because `bloodmacs--dump-post-inited` is `nil` in `bloodmacs.bdmp`. |
| 3 | `core/runtime/bytecode.blood:2870-2877` via `:12832` (`exec_bytecode`) | **173.8 MiB** (`890x`) in `doom version`; **68.8 MiB** (`352x`) in `bytecomp` | `exec_bytecode` calls `BcCache.new()` (`3 x 64 KiB` hash tables + 128 frames) and frees it on every top-level `.elc` `(byte-code ...)` instead of borrowing from `vm.bc_caches` via `pop_bc_cache`. |
| 4 | `bootstrap/dump.blood:1207,1270,1773,1301` (`load_seg_*`) | **14.4 MiB** (`~55,000x`) on every startup | Per-string (`37,891x`) and per-veclike (`15,630x`) heap `Vec` allocations during `.bdmp` deserialization instead of arena/contiguous slab backing. |
| 5 | `bench_gate` remaining >100% workloads | `mvp1_cold_start` 140%, `mvp1_ert_floatfns_29` 114%, `overlay_in_50k` 107%, `macroexpand_all_1k` 106% | Directly driven by #1, #2, and #3 above. |

### `bdoom sync` and `bdoom sync -u` Bottleneck Analysis

Both `bdoom sync` and `bdoom sync -u` execute Doom's CLI (`~/.config/emacs/bin/doom`), which:
1. Runs uncompiled `.el` CLI libraries (`early-init.el`, `doom.el`, `doom-cli.el`, `straight.el`) — directly hit by `reader.blood:1457` (multi-GB `ReadFrame` churn) and `BcCache.new()` (192 KiB/top-level form).
2. Spawns hundreds of child `bloodmacs -Q --batch` subprocesses (one per package for `straight` byte-compilation and autoloads) — every spawn pays the full `20.0 ms` + `985K` allocs penalty from `Vm.equal` + unbaked `bloodmacs--dump-post-inited`.
3. Triggers `native-compile-async` / `comp.el` because `(native-comp-available-p)` returns `t` (`core/host_ui_comp.blood:51`), spending minutes running `comp.el` LIMPLE passes on large files (e.g., `ja-dic.el`) to produce interpreted `BMELN001` files that yield zero native speedup at runtime.

---

## 3. Warmed-Emacs Differential TUI Smoke Suite Results

Executed via `python3 .agents/skills/bloodmacs-debug/scripts/tui-smoke-suite.py --mode all --table --wait-doom 15`.

### Vanilla (`-Q -nw`, 120x35 tmux PTY) — Oracle 9/9 vs Bloodmacs 7/9

| Scenario | Oracle Emacs 32 | Bloodmacs | Observed Bloodmacs Detail |
|---|---|---|---|
| `boot_and_open_file` | PASS | PASS | `boot_ms=104.42`, file text visible |
| `mode_line_real` | PASS | PASS | `-U::---  F1    sample.txt   All L1     (Text) --%-` |
| `ansi_sgr_present` | PASS | **FAIL** | `rich_sgr=1, unique_sgr=1` (only inverse mode-line; zero faces/colors) |
| `minibuffer_mx` | PASS | PASS | `echo='GNU Emacs 32.0.50 ...'` |
| `isearch_forward` | PASS | PASS | cursor `(0, 0) -> (15, 1)` |
| `edit_undo_save` | PASS | PASS | saved to disk, but note subtle undo-coalescing diff (`EDITED_TEMPalpha` vs Oracle `EDITED_alpha`) |
| `menu_bar_rendered` | PASS | **FAIL** | Row 0 is `alpha line one` (no `File Edit Options Buffers Tools Text Help` menu-bar) |
| `window_splits` | PASS | PASS | `C-x 2`, `C-x o`, `C-x 1` split/unsplit works |
| `clean_quit` | PASS | PASS | `C-x C-c` exits cleanly |

### Doom (`bdoom run -nw`, 120x35 tmux PTY) — Oracle 9/10 vs Bloodmacs 4/10

| Scenario | Oracle Emacs 32 | Bloodmacs | Observed Bloodmacs Detail |
|---|---|---|---|
| `boot_doom_first_frame` | PASS (211 ms) | PASS (4,324 ms) | 20.5x slower first render (`7,916 ms` under `strace`) |
| `dashboard_centered` | PASS (21 cols) | **FAIL** | `banner_leading_cols=0` (slammed flush-left) |
| `dashboard_buttons_and_hints` | PASS | **FAIL** | `items_visible=True`, `shortcut_hints_visible=False` (`SPC f r`, `SPC q l` missing) |
| `ansi_faces_and_colors` | PASS (`71` SGR / `11` uniq) | **FAIL** | `rich_sgr=1, unique_sgr=1` (completely monochrome buffer) |
| `mode_line_real` | PASS | **FAIL** | `-UUU:----F1  *doom*   L22 C3  (Emacs)` (hardcoded fallback) |
| `dashboard_navigation` | PASS | PASS | cursor `(4, 21) -> Down=(4, 24) -> j=(4, 27)` |
| `doom_leader_spc` | PASS | **FAIL** | `SPC` bound to `evil-forward-char` instead of Doom leader; `echo=''` |
| `minibuffer_mx` | FAIL *(Vertico active)* | PASS | Bloodmacs falls back to plain minibuffer (Vertico popup not active) |
| `dashboard_ret_button` | PASS | **FAIL** | Pressing `RET` signals `peculiar error: "No search pattern"` |
| `clean_quit` | PASS | PASS | `C-x C-c` exits cleanly |

---

## 4. Root-Cause Map of Broken `bdoom run -nw` (and `gui_loop.blood`)

Verified via `capture-tui.py --inspect` (`*doom*` VM state dump) and direct source inspection:

1. **Raw-bytes-only redisplay in `-nw` and partial GUI overlay (`cli/nw_loop.blood:528`, `cli/gui_loop.blood:364,826,838,909,913`, `core/ui/redisplay.blood:448`):**
   - `*doom*` buffer contains `61` text-property runs, `17` `display` property runs (centering spaces + right-aligned `SPC f r` / `SPC q l` hints), `19` `face` runs, and `8` `button` runs.
   - `cli/nw_loop.blood:528` (`render_vm_frame`) discards ALL text properties and overlays and feeds raw bytes to `layout_text_into_desired` (`core/ui/redisplay.blood:448`), which hardcodes `fg: COLOR_DEFAULT, bg: COLOR_DEFAULT, attrs: ATTR_NONE`.
   - `cli/gui_loop.blood:838,913` calls `apply_window_faces_and_images` (`:364`), which resolves `face`, `font-lock-face`, and `(display (image ...))` onto `eng.desired.cells`, but still omits non-image `display` (e.g. `(space :align-to ...)`), overlays (`before-string`/`after-string`/`face`), `invisible`, `window-margins`, `menu-bar-mode`, and `has_box` drawing.
   - **Impact:** Zero colors/faces in `-nw`, zero centering and missing shortcut hints in both `-nw` and GUI, broken `invisible` folding (Org-mode), missing overlays (`hl-line`, `which-key`, `vertico`, `evil` selection, `isearch` highlight), missing `window-margins`, `header-line-format`, and `menu-bar-mode`.
2. **Missing `pre-command-hook` and `post-command-hook` (`cli/nw_loop.blood`, `cli/gui_loop.blood`):**
   - `*doom*` has `pre-command-hook-len = 2` and `post-command-hook-len = 4`, yet neither `nw_loop.blood` nor `gui_loop.blood` ever invokes them (confirmed via `grep` across `cli/*.blood`: 0 matches).
   - **Impact:** Breaks Evil state/keymap normalization (`SPC` stays `evil-forward-char`), `which-key`, `vertico`, `corfu`, `hl-line`, and Doom hooks.
3. **Broken `mode-line-format` handling (`cli/nw_loop.blood:391-435`):**
   - `format-mode-line` returns `""` on `*doom*` (verified identical to `/usr/bin/emacs` 31.1 where Doom hides the mode-line via `mode-line-format = nil`), and `cli/nw_loop.blood:430` erroneously falls through to the hardcoded fallback `-UUU:----F1  *doom*   L22 C3  (Emacs)` instead of honoring `nil` (no mode-line).
4. **Startup ordering & missing terminal initialization (`cli/main.blood:1166-1190`, `cli/nw_loop.blood:830-879`):**
   - `emacs-startup-hook` and `window-setup-hook` run BEFORE `cli.nw_loop.run_nw` queries actual TTY dimensions (`query_tty_size()`), so `+doom-dashboard` lays out against stale default frame dimensions.
   - `tty-run-terminal-initialization` is never called (`term/xterm.el`, terminal color palette `tty-defined-color-alist`, `input-decode-map`).
5. **Dashboard button `RET` failure (`peculiar error: "No search pattern"`):**
   - Pressing `RET` on `Recently opened files` invokes `+dashboard/push-button` and immediately errors with `peculiar error: "No search pattern"` in the echo area.
6. **Synchronous startup package rebuilds (`4.3–7.9 s` blank screen):**
   - Bloodmacs executes `~/.config/doom/config.el:938-946` (`straight-use-package` for `ghostel`, `evil-ghostel`, `websocket`, `rexel`, `consult-rexel`, `rexmacs`), spawning `10` child `bloodmacs -Q --batch` + `10` `git` + `makeinfo`/`install-info` processes synchronously before entering `nw_loop`.

---

## 5. Prioritized Fix Roadmap (Measured Impact Order)

### Track P0 — Performance Fixes (Immediate Multi-Order Wins)
1. **Fix `core/runtime/reader.blood:1457` (`init_fc`):** Change initial `ReadFrame` capacity from `min((n-start)>>1, 16384)` (`384 KiB`) to `32` (or reuse a scratch `Vec<ReadFrame>` on `Vm`). Eliminates **14.96 GiB** churn in `doom version` and **11.25 GiB** in `bytecomp`.
2. **Fix `core/runtime/gc.blood:1698` (`Vm.equal`) + bake `bloodmacs--dump-post-inited` into `bloodmacs.bdmp`:** Add an inline zero-alloc fast path for strings/symbols/fixnums/non-containers before allocating `sa`/`sb`, and bake static post-init into `.bdmp`. Eliminates **900,550 allocations (116.8 MiB)** on every single `bloodmacs` process spawn -> cold start drops well below GNU Emacs `16.2 ms`.
3. **Fix `core/runtime/bytecode.blood:12832` (`exec_bytecode`):** Reuse pooled `vm.bc_caches` via `pop_bc_cache` instead of calling `BcCache.new()` (`192 KiB`) on every top-level `(byte-code ...)` form. Eliminates **173.8 MiB** in `doom version` and **68.8 MiB** in `bytecomp`.
4. **Gate fake AOT `native-comp` (`core/host_ui_comp.blood`):** Either default `native-comp-available-p` / async JIT compilation off until real x86-64 codegen exists (or make `comp.el` opt-in via env/flag while keeping `comp-tests` passing) so `bdoom sync` stops burning minutes compiling interpreted LIMPLE.

### Track P1 — Real TUI/GUI Parity Fixes (`bdoom run -nw` -> 10/10 Smoke Suite)
1. **Wire property- and overlay-aware redisplay into `core/ui/redisplay.blood` + `cli/nw_loop.blood` (and `cli/gui_loop.blood`):**
   - Evaluate `face` / `font-lock-face` -> ANSI 256/truecolor SGR + bold/italic/underline/inverse.
   - Evaluate `display` properties (`(space :align-to ...)`, `(space :width ...)`, string replacements), `invisible`, and overlays (`before-string`, `after-string`, `face`).
   - Support `window-margins`, `header-line-format`, `menu-bar-mode`, and respect buffer-local `mode-line-format = nil` (remove hardcoded `(Emacs)` fallback when `mode-line-format` is `nil`).
2. **Wire full Emacs command-loop hooks & TTY init (`cli/nw_loop.blood`, `cli/gui_loop.blood`, `cli/main.blood`):**
   - Query TTY size and initialize terminal (`tty-run-terminal-initialization`) BEFORE `emacs-startup-hook` / `window-setup-hook`.
   - Run `pre-command-hook` before `command-execute` and `post-command-hook` after `command-execute` (restoring Evil keymaps, `SPC` leader, `which-key`, `vertico`, `hl-line`).
3. **Fix `+dashboard/push-button` `RET` error (`No search pattern`) & `bdoom doctor` `(:all)` failure:**
   - Reproduce both directly with `trace-run.py` and `capture-tui.py --inspect`, add regression assertions to `tui-smoke-suite.py`, and fix root causes in `core/`.

---

## 6. Task 60 — Anti-Theater Claims-to-Binary Audit (`BP-03`)

Verified live on 2026-12-29 against `./artifacts/tools/bloodmacs`, `./artifacts/oracle/install/bin/emacs` (GNU Emacs 32.0.50, `--without-x`), and system `/usr/bin/emacs` (GNU Emacs 31.1 with GTK3/Cairo/HarfBuzz/Tree-sitter/Native-comp).

### 6.1 Closed `TODO.md` Gate Claims vs Live Binary Reality

| Closed Task | Claimed Status & Acceptance | Live Observed Reality | Disposition (`keep / wire / reopen`) |
|---|---|---|---|
| `45` (`cli/nw_loop.blood`) | Live interactive `-nw` command-loop 1:1 with GNU Emacs 32 | Missing `pre-command-hook` (`0` occurrences), `post-command-hook` (`0`), `tty-run-terminal-initialization` (`0`); `nw_loop.blood:528` passes raw unstyled bytes (`rich_sgr=1` vs `/usr/bin/emacs` `31`); `nw_loop.blood:430` hardcoded `(Emacs)` fallback violates `mode-line-format = nil`; no `menu-bar-mode` in `-Q` | `wire` (lift unified property/overlay redisplay + command hooks in Wave 2) |
| `47` (Doom `-nw` Gate) | Unmodified `bin/doom sync`, `doctor`, and `-nw` PASS faster than C Emacs | `bdoom doctor` crashes silently with `! Attempt to load DOOM failed (:all)`; `bdoom nw` takes `4,840 ms` vs `/usr/bin/emacs` `2,987 ms` (`1.62x` slower), monochrome (`rich_sgr=1` vs `31`), uncentered (`col=0`), missing `SPC f r` hints, `SPC` -> `evil-forward-char` (vs `(keymap doom/leader doom/leader)`), `RET` -> `peculiar error: "No search pattern"` | `wire` (fix CLI/allocs in Wave 1 + live Doom `-nw` parity in Wave 2 under warmed judge) |
| `48` (`WAVE-EXIT TUI`) | 100% TUI checkpoint complete | Only batch `emacs/test/src/*-tests.el` passed; interactive warmed TUI suite scores `7/9` Vanilla and `4/10` Doom | `reopen` (superseded by Wave 0–2 calibrated Real User Judge gate) |
| `56` (`pgtk_bridge.c` lifecycle) | Native GTK3/Cairo/Pango/HarfBuzz C-bridge & window lifecycle | Linked in `artifacts/tools/bloodmacs` (lazy `dlopen`), `readiness_report.sh` Axis 3 OK; no automated live Wayland smoke test yet | `keep` (preserve bridge; add automated live Wayland lifecycle check in Wave 3) |
| `57` (`cli/gui_loop.blood` renderer) | Full PGTK glyph/face/font/ligature/image/fringe/childframe renderer | `cli/gui_loop.blood:838,913` (`apply_window_faces_and_images` at `:364`) resolves `face`, `font-lock-face`, and `(display (image ...))`, but lacks non-image `display` (e.g. `:align-to`), overlays, `invisible`, `window-margins`, `menu-bar-mode`, `has_box` drawing, and automated GUI smoke verification | `wire` (unify with `core/ui/redisplay.blood` + add live `gui-smoke-suite.py` in Wave 3) |
| `58` (`cli/gui_loop.blood` input/daemon) | Live PGTK keyboard/mouse/scroll/clipboard/IME & `emacsclient -c` | `cli/gui_loop.blood` has `0` calls to `pre-command-hook` or `post-command-hook`; zero automated live GUI input/daemon smoke test | `wire` (share unified command loop hooks + verify live Wayland input/daemon in Wave 3) |

### 6.2 `README.md` Birth Defects Claims vs Live Code Reality

| # | Claimed Birth-Defect Fix (`README.md:45-52`) | Live Code Verification | Real Status |
|---:|---|---|---|
| 1 | Non-blocking async I/O | `epoll`/`posix_spawn` exist in `core/os/process.blood`, but UI loop still stalls on synchronous spawns and main-thread JSON/process parsing | **Partial** |
| 2 | O(viewport) layout + lazy `bidi` | `find_newline_simd` exists in `core/ui/redisplay.blood`, but `nw_loop` ignores faces/display/overlays, `gui_loop` ignores non-image display/overlays, and neither wires `bidi` to live screen | **Partial (unwired)** |
| 3 | 7x bitmap sweep + generational GC (`< 0.2 ms`) | `grep -i 'generat\|nursery\|write_barrier' core/runtime/gc.blood` = `0` matches; full stop-the-world mark-sweep only | **Not implemented** |
| 4 | Native zero-copy JSON/XML/SQLite parsers | Native parsers work (`1.7x-2x` faster than C), still synchronous in main thread | **Partial** |
| 5 | Multithreaded background `native-compile` | `core/compiler/native_comp.blood` uses `0` `PoolTasks`/threads and emits interpreted LIMPLE (`BMELN001`), not x86-64 machine code | **Not implemented (fake AOT)** |
| 6 | Flat verified `.bdmp` dump (`< 10 ms`) | Cold start regressed to `20.04 ms` (> Emacs `16.20 ms`) due to `55K` per-entry `Vec` allocs in `bootstrap/dump.blood` + `900.5K` allocs in `Vm.equal` (`post_inited=nil`) | **Regressed** |
| 7 | Iterative 100k-depth engine | Iterative stacks in `reader.blood` and `eval.blood` (`deep10k_read` 2x faster than C), though `reader.blood:1457` over-allocates `384 KiB` per call | **Done (needs alloc fix)** |
| 8 | Multithreaded `tree-sitter` | `core/host_ui_treesit_dbus.blood` uses `0` `PoolTasks`/threads; synchronous main-thread parsing | **Not implemented** |

### 6.3 Oracle Split Decision (Proven Live)

- **Core / Batch / Vanilla `-Q -nw` Oracle:** `./artifacts/oracle/install/bin/emacs` (GNU Emacs 32.0.50, `9/9` PASS on Vanilla `-Q -nw`).
- **Full Doom Interactive (`-nw` + Wayland GUI) Oracle:** `/usr/bin/emacs` (GNU Emacs 31.1 with GTK3/Cairo/HarfBuzz/Tree-sitter/Native-comp: boots real `~/.config/doom` with `warnings=""`, `sgr_rich=31`, `cursor=(38,22)`, `SPC -> (keymap doom/leader doom/leader)`, `mode-line-rendered=""`).

---

## 7. Task 61 — 3-Layer Real User Judge Design (`GUARD` + `TARGET` + `BENCH`)

### 7.1 Dual-Oracle Contract
1. **Vanilla `-Q -nw` & Batch/Bench Oracle:** `artifacts/oracle/install/bin/emacs` (GNU Emacs 32.0.50, `--without-x`) — guarantees 1:1 GNU Emacs 32 C-API and byte-compiled baseline parity.
2. **Full Doom Interactive (`-nw` & Wayland GUI) Oracle:** `/usr/bin/emacs` (GNU Emacs 31.1 with GTK3/Cairo/HarfBuzz/Tree-sitter/Native-comp) — avoids `--without-x` false warnings (`set-fringe-mode`) and proves 100% baseline pass on the owner's real `~/.config/doom` configuration (`--doom-emacs /usr/bin/emacs`).

### 7.2 Three Fitness Layers (`tui-smoke-suite.py` + `profile-workflow.py`)

| Layer | Purpose | Scenarios / Metrics | Exit Contract |
|---|---|---|---|
| **GUARD** (Regression Shield) | Must stay 100% PASS on every commit; any failure blocks merge | Vanilla `-Q -nw` (9 scenarios: boot/open, real mode-line, ANSI SGR faces, `M-x`, `C-s` isearch, edit/undo/save on disk, `menu-bar`, `C-x 2/o/1` splits, `C-x C-c` clean quit) + `scripts/judge.py verify-freeze` + `todo.py validate` | `exit 0` only if 100% GUARD pass |
| **TARGET** (Interactive Doom Parity) | Drives Waves 1–3 from current `4/10` to `100%` | Warmed Doom `-nw` (15+ scenarios: fast boot `<= 1500 ms`, centered banner, dashboard buttons + `SPC f r` hints, ANSI faces/colors, honest `mode-line-format` without `(Emacs)` fallback, `j/k/Down` nav, `RET` button activation without `No search pattern`, `SPC` Doom leader / `which-key`, `Evil` normal/insert/visual toggle + edit/save in temp file, `M-x` Vertico/minibuffer, `C-s` isearch, `C-x 2/o/1` splits, `SIGWINCH` resize, `C-g` cancel, `C-x C-c` clean quit) + `bdoom doctor` (0 `Attempt to load DOOM failed`) | `--strict` exits `0` iff Bloodmacs passes all TARGET checks; `--oracle-strict` exits `0` iff Oracle passes 100% |
| **BENCH** (End-to-End Perf & Allocs) | Prevents silent allocation/latency regressions | `profile-workflow.py`: `cold-eval` (`< 10 ms`, `<= 0.65x`, `0` `Vm.equal` allocs), `el-macroexpand` (`< 0.9x`), `el-bytecomp` (`< 0.9x`, `< 500 MiB`), `doom-version` (`< 0.85x`, `< 200 MiB`), `doom-boot-nw` (`< 1000 ms`, `<= 1` `bloodmacs` spawn), plus `./artifacts/tools/bench_gate --strict-all` (`66/66 < 1.0x`) | Machine-readable JSON + explicit threshold check |

### 7.3 Mandatory Calibration & Anti-Theater Rules
- **Oracle Calibration (`--oracle-strict`):** Oracle MUST score `100%` on Vanilla (`artifacts/oracle/install/bin/emacs`) and `100%` on Doom (`/usr/bin/emacs`). If Oracle fails a scenario, the test harness itself is defective and must be fixed before testing Bloodmacs.
- **Planted-Bad Calibration (`--planted-bad`):** Injects a deterministic failure (or evaluates against a broken/blank target) and MUST exit non-zero (`exit 2`) with the exact failing scenario listed in JSON and table output.
- **Isolation & Cleanup:** Every tmux session uses exact `=<session>` targeting (`has-session -t =...`, `kill-session -t =...`) inside `try/finally`, writes temporary files exclusively in `/tmp/bm_smoke_*` (deleted on exit), and never modifies `~/.config/emacs`, `~/.config/doom`, or repository files.

---

## 8. Task 63 — Root-Cause Probe of `bdoom doctor (:all)` & `straight` Startup Rebuilds (`Gemini Helium Medium` PoC #1)

### 8.1 `bdoom doctor` `! Attempt to load DOOM failed (:all)`
1. **Upstream Doom vs Emacs 32.0.50 behavior (verified 1:1 with Oracle Emacs 32.0.50):**
   - `~/.config/emacs/lisp/doom-emacs.el:329-331` unconditionally runs `(add-to-list 'trusted-content ...)` when `(boundp 'trusted-content)`.
   - Both Oracle GNU Emacs 32.0.50 and Bloodmacs set `*scratch*` buffer-local `trusted-content = :all` (`default-value = nil`). On GNU Emacs 32.0.50, `doom doctor` fails identically with `Wrong type argument: (listp :all)` (whereas `/usr/bin/emacs` 31.1 passes because Emacs 31.1 does not set `*scratch*` `trusted-content = :all`).
2. **Real Bloodmacs defect (`wrong-type-argument` missing predicate symbol):**
   - `core/runtime/subr_fns.blood:1113` (`subr_member`) calls 1-arg `sig_type(cur)` instead of `sig_wrong_type_pred(mut vm, "listp", cur)`, emitting `(wrong-type-argument :all)` instead of `(wrong-type-argument listp :all)`.
   - **Blast radius:** `95` `sig_type(` calls (`67` in `core/runtime/subr_fns.blood`, `28` in `core/runtime/load.blood`) and `48` `wrong_type(` calls across `core/runtime/` omit the predicate symbol.
   - **1-line repro:** `./artifacts/tools/bloodmacs -q --no-site-file --batch --eval "(condition-case ex (add-to-list 'trusted-content \"foo\") (error (message \"EX=%S\" ex)))"` -> Bloodmacs `EX=(wrong-type-argument :all)` vs Oracle 32.0.50 `EX=(wrong-type-argument listp :all)`.

### 8.2 `bdoom nw` Synchronous 10-Package `straight` Rebuilds (`4.3–7.9 s` Blank Startup)
1. **Exact root cause (NOT `file-attributes` / `fileio`!):**
   - `~/.config/doom/config.el:934-946` calls `(straight-use-package ...)` for 6 packages (`ghostel`, `evil-ghostel`, `websocket`, `rexel`, `consult-rexel`, `rexmacs`) + 4 transitive deps (`compat`, `goto-chg`, `evil`, `consult`) = 10 packages in `build-32.0.50/`.
   - `~/.config/emacs/.local/straight/` has `build-31.1-cache.el` (`96,013 B`, used by `/usr/bin/emacs` 31.1) and **NO `build-32.0.50-cache.el`**.
   - `straight--make-build-cache-available` (`straight.el:5008-5015`) defers `straight--save-build-cache` via `straight--transaction-finalize-at-top-level` (`straight.el:1545-1557`), attaching `straight--transaction-finalize` to:
     - `kill-emacs-hook` in batch mode (`straight.el:1556`), or
     - `post-command-hook` in interactive mode (`straight.el:1557`).
   - **Bloodmacs NEVER executes `kill-emacs-hook`** (`core/host.blood:1283` binds it to `nil`, `subr_kill_emacs` at `core/runtime/subr_data.blood:1823-1843` returns `.Exit(code)` directly, `cli/main.blood:1225` calls `_exit(0)`), and **interactive `-nw`/`gui` NEVER runs `post-command-hook`** (only the kbd-macro branch at `core/host_tui_keyboard.blood:1213` calls it).
   - **Blast radius:** Every package relying on `kill-emacs-hook` (`straight`, `savehist`, `recentf`, `saveplace`, `desktop`) silently drops exit-time state persistence in Bloodmacs.
   - **Minimal fix:** Run `kill-emacs-hook` in `subr_kill_emacs` (`core/runtime/subr_data.blood:1823`, 1:1 with `emacs.c:Fkill_emacs`) and run `post-command-hook` on interactive command-loop entry (`cli/nw_loop.blood` / `cli/gui_loop.blood`).

---

## 9. Task 64 — `RETRO-W0` Audit & `Gemini Helium` PoC #1 3-Axis Evaluation (`BP-08`, `BP-10`)

### 9.1 Business & Course Re-Evaluation
- Wave 0 prevented two major wasted Wave 1 guesses before editing a single line of Blood code:
  1. `bdoom nw` 4.3–7.9 s startup rebuilds are caused by missing `kill-emacs-hook` (`core/runtime/subr_data.blood:1823`) and missing interactive `post-command-hook` preventing `build-32.0.50-cache.el` persistence — NOT `fileio`/`file-attributes`.
  2. `bdoom doctor`'s `(:all)` error exposes two separate items: upstream Doom vs Emacs 32 `*scratch* trusted-content = :all` (identical on Oracle 32.0.50) and Bloodmacs's missing predicate symbol across `95` `sig_type(` + `48` `wrong_type(` calls (`core/runtime/subr_fns.blood:1113`).
  3. `cli/gui_loop.blood:364` already implements `apply_window_faces_and_images` for `face`/`font-lock-face`/image-only `display`, giving Wave 2 a direct foundation to unify `-nw` and `pgtk`.
- Real User Judge (`tui-smoke-suite.py`) is calibrated and honest:
  - **Vanilla (`-Q -nw`):** GNU Emacs 32 Oracle **9/9 (100%)** vs Bloodmacs **7/9**
  - **Doom (`-nw`):** `/usr/bin/emacs` 31.1 Oracle **15/15 (100%)** vs Bloodmacs **6/15**
  - **Negative calibration (`--planted-bad`):** **0/3** Vanilla + **0/8** Doom through real evaluators -> **`exit 2`**

### 9.2 `Gemini Helium` PoC #1 Three-Axis Verdict (`BP-10`)
- **Axis 1 (Engineering & Diagnostic Quality):**
  - `Gemini Helium (Medium)` on read-only diagnosis (Task 63): **PASS (High precision)** — exact `file:line`, Oracle comparison, blast-radius counts, zero hallucinations.
  - `Gemini Helium (Medium)` on bounded impl (Task 62): **PASS WITH GUARDRAILS** — strict file ownership, exact tmux `=session:` fix, 15/15 Oracle calibration, but initially produced 5 soft assertions (`doom_edit_undo_save` missing undo, negative-only `RET`, hardcoded `--planted-bad`) caught and hardened during Step 8 review.
  - `Gemini Helium (High)` as fresh Step 8 reviewer (Tasks 60, 61, 62, 63): **PASS (Outstanding)** — repeatedly caught real code/assertion defects (`cli/gui_loop.blood:364`, `Quit`-clear no-op in `eval_dashboard_ret`) with zero sycophancy.
- **Axis 2 (Speed & Host Discipline):** Zero competing builds, clean `share` worktree isolation; observed `ledger.jsonl` turnaround: Task 63 (`162 s`), Task 62 (`1,138 s` across 2 Step 8 review/fix hardening cycles).
- **Axis 3 (Oracle Parity & Regressions):** Zero regressions, `todo.py validate = 0`, `todo.py audit-links = 0`.
- **Wave 1+ Delegation Decision:** Neon (High) owns architecture, performance hot paths (`reader.blood`, `Vm.equal`, `.bdmp`, `BcCache`, `comp`), sequential builds/benchmarks, and merges. `Gemini Helium (Medium)` owns bounded read-only probes and narrowly scoped bugfix tasks (`kill-emacs-hook`, `sig_type` predicate sweep) with mandatory TDD + `Gemini Helium (High)` independent Step 8 review.





### 9.3 Complete Finding-to-Wave Traceability Matrix (Zero Orphan Gaps; Reconciled with `BP-02`)

Per Rolling Wave Rule (`rdd BP-02`), leaf `tasks/*.toml` files for Wave 1 are sliced at `65 WAVE-EXIT 0` (and Waves 2–4 at their respective `WAVE-EXIT` gates) rather than pre-written speculatively. Every finding from Probes 60 and 63 is mapped below to its mandatory target wave:

| Source | Finding | Disposition / Target Wave |
|---|---|---|
| Probe 60 (§6.1 `45`) | `cli/nw_loop.blood` raw-byte redisplay, missing hooks, hardcoded `(Emacs)`, no `menu-bar-mode` | `wire` -> **Wave 2** (Unified Display Engine & Command Loop) |
| Probe 60 (§6.1 `47`) | Doom `-nw` (`6/15`), `4.3-7.9 s` boot, `bdoom doctor` `(:all)`, `RET`/`SPC` failures | `wire` -> **Wave 1** (`kill-emacs-hook`, `sig_type`, perf) + **Wave 2** (TUI 15/15) |
| Probe 60 (§6.1 `48`) | Batch-only `WAVE-EXIT TUI` superseded by calibrated warmed Real User Judge | `reopen` (tracked via M1 Recovery Waves 0–2 while preserving historical DAG `[x]`) |
| Probe 60 (§6.1 `56`) | `pgtk_bridge.c` GTK3/Cairo/Pango lazy `dlopen` linked, lacks live Wayland smoke test | `keep` -> **Wave 3** (live Wayland `gui-smoke-suite.py`) |
| Probe 60 (§6.1 `57`) | `cli/gui_loop.blood:364` handles `face`/image only; lacks non-image `display`/overlays/`invisible`/`margins`/`has_box` | `wire` -> **Wave 3** (rewire onto Wave 2 unified `redisplay.blood`) |
| Probe 60 (§6.1 `58`) | `cli/gui_loop.blood` lacks `pre/post-command-hook` and automated live GUI input/daemon tests | `wire` -> **Wave 3** (shared command loop + `gui-smoke-suite.py`) |
| Probe 60 (§6.2 #1, #4, #8) | Sync main-thread I/O, JSON/XML/SQLite parsing, single-threaded `tree-sitter` | **Wave 4** (Birth Defects: `PoolTasks` async I/O, zero-copy JSON/LSP, multithreaded `tree-sitter`) |
| Probe 60 (§6.2 #2) | `find_newline_simd` O(viewport) + `bidi` unwired from live screen | **Wave 2** (wire into unified `redisplay.blood`) |
| Probe 60 (§6.2 #3) | Missing generational nursery GC (`< 0.2 ms` p99) | **Wave 4** (Birth Defects: generational GC) |
| Probe 60 (§6.2 #5) | Fake single-threaded LIMPLE AOT (`native-comp-available-p => t`) | **Wave 1** (default-off env gate) -> **Wave 4** (real multithreaded x86-64 JIT/AOT) |
| Probe 60 (§6.2 #6) | Cold start regressed to `20.0 ms` (`post_inited=nil` + `55K` `.bdmp` Vec allocs) | **Wave 1** (`Vm.equal` + bake `post_inited` `< 8 ms`) -> **Wave 4** (flat `.bdmp v2` `< 4 ms`) |
| Probe 60 (§6.2 #7) | `reader.blood:1457` allocates up to `384 KiB` per `(read ...)` (`14.96 GiB` in `doom version`) | **Wave 1** (fix `init_fc` over-allocation) |
| Probe 63 (§8.1) | Upstream Doom `add-to-list 'trusted-content` fails on Emacs 32.0.50 (1:1 Oracle); Bloodmacs drops `listp` predicate in `95` `sig_type(` + `48` `wrong_type(` calls (`subr_fns.blood:1113`) | **Wave 1** (sweep `sig_type`/`wrong_type` predicate parity; document upstream Emacs 32 Doom `trusted-content` behavior without mutating user Doom) |
| Probe 63 (§8.2) | `kill-emacs-hook` never runs (`subr_data.blood:1823`) & interactive `post-command-hook` missing (`nw_loop`/`gui_loop`), preventing `straight` `build-32.0.50-cache.el` persistence (`savehist`/`recentf`/`desktop` also affected) | **Wave 1** (`kill-emacs-hook` in `subr_kill_emacs` + `post-command-hook` entry hook -> `build-32.0.50-cache.el` persisted, `< 500 ms` warm boot) |

---

## 10. Task 66 — Wave 1 Performance Design, p50/p99 Baselines & Invariants (`packs/performance.md`)

### 10.1 Measured Pre-Wave-1 Baselines (10 Paired Runs + `profile-workflow.py --with-alloc`, `nice -n 19`)

| Workflow | Bloodmacs p50 (ms) | Bloodmacs p99 (ms) | Oracle Emacs 32 p50 (ms) | Oracle Emacs 32 p99 (ms) | Ratio p50 (BM/Emacs) | Bloodmacs Heap (MiB) | Dominant Bottleneck Site |
|---|---:|---:|---:|---:|---:|---:|---|
| `cold-eval` | 19.88 | 20.93 | 15.58 | 16.46 | 1.276 | 144.26 | `Vm.equal` (`core/runtime/gc.blood:1699-1700`, `116.8 MiB`, `900.6K` allocs) via unbaked `post_init_expr` |
| `el-macroexpand` | 27.11 | 27.47 | 23.50 | 24.27 | 1.154 | 2075.40 | `read_from_bytes_pos_opts` (`core/runtime/reader.blood:1451-1458`, `1905.6 MiB`, `7,634x` allocs) |
| `el-bytecomp` | 60.01 | 61.14 | 42.92 | 43.66 | 1.398 | 11527.98 | `read_from_bytes_pos_opts` (`core/runtime/reader.blood:1451-1458`, `11249.4 MiB`, `40,020x` allocs) + `BcCache.new` (`68.8 MiB`, `352x`) |
| `doom-version` | 129.96 | 131.22 | 79.07 | 79.98 | 1.644 | 15251.00 | `read_from_bytes_pos_opts` (`14957.3 MiB`, `55,369x`) + `BcCache.new` (`173.8 MiB`, `890x`) + `post_init_expr` |

### 10.2 Wave 1 Intermediate Task Milestones vs Final Stop-Tuning Bar

- **Final Stop-Tuning Bar (`AGENTS.md` §1.4 & `tasks/66`):** Stop micro-tuning any workload once it clears **`<= 0.80x` vs GNU Emacs 32** at both p50 and p99 with `RSS <= Oracle Emacs 32` and 100% guard tests passing.
- **Intermediate Per-Task Milestones** (each task removes one isolated bottleneck before the full Wave 1 stack combines at `76 WAVE-EXIT 1`):

| Task | Target Site | Intermediate p50 Milestone | Intermediate p99 Milestone | Allocation Budget |
|---|---|---:|---:|---|
| `67` | `core/runtime/reader.blood:1451-1458` (`init_fc` cap `32`) | `el-bytecomp < 42.0 ms` (`< 0.98x`) | `el-bytecomp < 43.5 ms` (`< 1.00x`) | `el-bytecomp < 500 MiB`, `el-macroexpand < 400 MiB` |
| `68` | `core/runtime/gc.blood:1696-1700` (`Vm.equal` zero-alloc fast path) | `cold-eval < 18.0 ms` (`50K` string-`equal` loop `< 0.80x`) | `cold-eval < 19.5 ms` (no tail regression) | `0` allocs inside `Vm.equal` for strings/immediates/mismatched tags |
| `69` | `cli/main.blood:945-1012` + `bootstrap/dump.blood:424-439` (`bloodmacs--dump-post-inited`) | `cold-eval < 10.0 ms` (`<= 0.65x`, clears `<= 0.80x` stop-tuning bar; `.bdmp v2` in Wave 4 targets `< 4 ms`) | `cold-eval < 10.5 ms` (`<= 0.65x`) | `< 30 MiB` total cold startup heap |
| `71` | `core/runtime/bytecode.blood:12824-12844` (`exec_bytecode` via `pop_bc_cache`) | `doom-version < 63.0 ms` (`<= 0.80x` vs Oracle `79.07 ms`) | `doom-version < 64.0 ms` (`<= 0.80x` vs Oracle `79.98 ms`) | `BcCache.new` drops from `352x`/`890x` to `<= 4x` |
| `72` | `core/host_ui_comp.blood:51,177,794-807,977` (`BLOODMACS_ENABLE_LIMPLE_COMP=1`) | `native-comp-available-p => nil` by default | n/a | `0` fake LIMPLE AOT passes during `doom sync` |
| `76` (`WAVE-EXIT 1`) | Full release `bloodmacs` + `bloodmacs.bdmp` + `bench_gate` | `cold-eval < 10.0 ms` (`<= 0.65x`), `el-macroexpand/el-bytecomp/doom-version <= 0.80x`, `bench_gate --strict-all` **66/66 < 1.0x** | all four workflows `<= 0.80x` Oracle p99 (stop-tuning bar) | `RSS <= C`, `--planted-slow` exits `2` |

### 10.3 Safety, Semantics, Tradeoffs, Cache-Invalidation & Rollback Design
1. **Task 67 (`core/runtime/reader.blood:1451-1458`):** Replace `init_fc = min((n - start) >> 1, 16384)` (and the `64` branch for `n <= start + 512`) with `init_fc: u64 = 32` (`768 B` initial buffer). Tradeoff: deeply nested S-expressions (>32 levels) pay standard `2x` amortized `Vec` growth (`log2(10000) ~ 9` reallocations once), while 99.9% of Elisp forms avoid `384 KiB` upfront allocation per `(read ...)`. Invariant: 100% iterative, 10,000+ nested parens and malformed syntax tests (`lread-tests.el`) pass identically.
2. **Task 68 (`core/runtime/gc.blood:1696-1700`):** Handle non-container pairs (immediates, symbols, floats, strings, mismatched tags) inline BEFORE creating `sa`/`sb`/`seen` `Vec`/`Set`s, while checking `is_sym_with_pos` first so `symbols-with-pos-enabled` stripping semantics are preserved 1:1. Tradeoff: adds ~20 lines of inline tag dispatch before the iterative loop to eliminate two heap allocations (`Vec.with_capacity(16)`) on every non-container `equal` call. Strings preserve exact `ba.eq(bb)` and `multibyte != multibyte => all_ascii(ba)` parity. Containers (`Cons`, `VecLike` vectors/records/closures/char-tables/bool-vectors/bignums) fall through unchanged to the iterative cycle-safe `seen` loop.
3. **Task 69 (`cli/main.blood:945-1012` + `bootstrap/dump.blood:424-439`):**
   - **What is baked during `--dump-out`:** static `coding-system-alist`, `prefer-coding-system 'utf-8`, `locale-coding-system`, `overlay-arrow-string`, `buffer-file-coding-system`, and `bloodmacs--dump-post-inited = t`. Tradeoff: slightly larger dump preparation time once at build time in exchange for eliminating per-process Elisp startup work (`~12 ms` saved per spawn).
   - **What MUST be added to the `dump_post_ready` fast path (`cli/main.blood:952-992`):** currently that branch only abbreviates `default-directory` against `HOME`, sets `*scratch*` buffer-local `trusted-content = :all` (keeping global default `nil`), and stamps `after-init-time`. Task 69 MUST ALSO compute `invocation-directory`-relative `data-directory`/`doc-directory`/`source-directory`/`configure-info-directory`/`charset-map-path` and honor `EMACSDATA`/`EMACSDOC` env overrides natively in Blood on every startup (so running from `/tmp` or with custom env vars matches GNU Emacs 32 1:1).
   - **Cache invalidation (`bootstrap/dump.blood:424-439`):** `current_build_fingerprint()` currently hashes only a static version string (`"bloodmacs-bdmp-build-fingerprint-v1|emacs-32.0.50|"`) plus ABI constants, NOT dump-schema changes. Task 69 MUST bump the fingerprint string (e.g. `v2|post-init`) so older pre-baked `.bdmp` images are deterministically rejected with `DumpError.BuildMismatch` rather than silently accepted with stale startup state.
4. **Task 71 (`core/runtime/bytecode.blood:12824-12844`, `:2936-2945`, `:9323-9329`, `core/host.blood:1065-1067`):**
   - Replace one-shot `BcCache.new()` in `exec_bytecode` with `pop_bc_cache(mut vm)` and push `cache` back onto `vm.bc_caches` before returning on EVERY exit path (`Ok`, `Signal`, `Throw`, `Quit`, `Exit`).
   - **Re-entrancy & `bc_active_depth` invariant:** currently neither `exec_bytecode` (`:12824`) nor `exec_bytecode_loop` (`:8698`) increments `vm.bc_active_depth` (only `exec_closure_mapcar_list` at `:13194` does). Task 71 MUST explicitly increment `vm.bc_active_depth += 1` before `exec_bytecode_loop` and decrement `vm.bc_active_depth -= 1` before pushing `cache` back, so nested `exec_bytecode` calls pop a distinct pooled cache and `after_gc_hook` (`core/host.blood:1065-1067`) never wipes `vm.bc_caches` while a frame is active.
   - **Cache invalidation & JIT cleanup invariant:** `pop_bc_cache` runs `sync_epochs`, which clears tables when `was_mut || insns.len() > 262144 || metas.len() > 2048` and moves old JIT pointers into `jit_retired` (drained in `exec_bytecode_loop_inner:9323-9329`). Because `exec_bytecode` appends anonymous (`vi = u64::MAX`) entries and `after_gc_hook` (`core/host.blood:1065-1067`) drops `vm.bc_caches` without freeing JIT code, Task 71 MUST free any `jit_code_ptrs`/`jit_retired` before clearing/dropping pooled caches (or drain `jit_retired` on return) and bound anonymous `exec_bytecode` meta growth so GC-only workloads cannot accumulate unbounded metas or leak JIT pages.
5. **Task 72 (`core/host_ui_comp.blood:51,177,794-807,977`):** Gate `native-comp-available-p` (`:977`) and `comp-libgccjit-version` (`:794-807`) so they return `nil` unless `BLOODMACS_ENABLE_LIMPLE_COMP=1` is set in the environment (and gate `(provide 'native-compile)` at `:177` accordingly if feature-tested by `comp.el` / Doom). Preserves full `comp-tests.el` regression testing when opted in while eliminating multi-minute fake LIMPLE AOT passes in `bdoom sync`.
6. **Rollback:** Each Wave 1 implementation task is isolated to 1–3 files (`67`–`73`: 1–2 files; `74`: 3 files — `subr_fns.blood`, `load.blood`, `subr_data.blood`) with an explicit `git checkout` + sequential release rebuild rollback recorded in `tasks/67..74.toml`.

---

## 11. Task 70 — `RETRO-W1A` Before/After Profile & Regression Audit (`BP-08`)

### 11.1 Measured Before vs After Wave 1A (`Tasks 67, 68, 69`, `profile-workflow.py --runs 6 --warmup 1 --with-alloc`, `nice -n 19`)

*Baseline note:* `Before` figures come from the paired `profile-workflow.py` ABBA baseline captured at Task 66 (`--runs 6 --warmup 1 --with-alloc`, paired against Oracle Emacs 32 in the same ABBA session); Section 10.1's `Before` table was a separate 10-run wall-clock p50/p99 sample. Both Oracle baselines (`Before Oracle` and `After Oracle`) are shown below for exact arithmetic verification.

| Workflow | Before BM (ms) | Before Oracle (ms) | Before Ratio | After BM (ms) | After Oracle (ms) | After Ratio (`verdict`) | Before Heap (MiB) | After Heap (MiB) | Before Insns (M) | After Insns (M) |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| `cold-eval` | 19.51 | 15.18 | 1.285 | **9.74** | 16.85 | **0.578** (`FASTER`) | 144.26 | **25.02** | 502.18 | **147.36** |
| `el-macroexpand` | 27.34 | 24.13 | 1.133 | **17.64** | 25.21 | **0.700** (`MIXED`, wall `< 0.80x`) | 2075.40 | **57.07** | 655.94 | **294.20** |
| `el-bytecomp` | 61.03 | 43.20 | 1.413 | **54.10** | 45.18 | 1.197 (`SLOWER`) | 11527.98 | **222.40** | 1080.09 | **792.66** |
| `doom-version` | 131.09 | 77.61 | 1.689 | **120.73** | 79.06 | 1.527 (`SLOWER`) | 15251.00 | **361.20** | n/a | **1813.00** |

- **Allocation collapse:** `el-bytecomp` heap churn dropped **51.8×** (`11,528.0 -> 222.40 MiB`), `doom-version` **42.2×** (`15,251.0 -> 361.20 MiB`, measured via `blood profile --alloc`), `el-macroexpand` **36.4×** (`2,075.4 -> 57.07 MiB`), and `cold-eval` **5.8×** (`144.26 -> 25.02 MiB`, `0` buf-copies, `0` allocs in `Vm.equal`).
- **`el-bytecomp` post-67 vs post-69 heap delta (`188.34 -> 222.40 MiB`, `+34.06 MiB`):** Baking `coding-system-alist` (`1,073` entries) and `prefer-coding-system 'utf-8` in Task 69 caused `bytecomp` to invoke additional Elisp/reader paths (`reader.blood:1456` `40,020x -> 55,307x` = `+11.3 MiB`, `BcCache.new` `352x -> 366x` = `+2.7 MiB`, plus `Vm.equal_containers` `8.6 MiB` and `std.map_init_first` `8.5 MiB`), still well below the `< 500 MiB` budget.
- **Two workflows already clear the `<= 0.80x` wall-time stop-tuning bar:** `cold-eval` (`0.578x`, `FASTER`, `RSS 39.5 <= 45.5 MiB`) and `el-macroexpand` (`0.700x` wall time, `MIXED` because `294.2M` vs `273.7M` insns and `1.42M` vs `1.56M` L1D misses, `RSS 39.8 <= 48.1 MiB`).

### 11.2 Rebuilt `bench_gate` Audit (`61/66 < 1.0x`, `geomean = 54%`, `RSS = 89.9 / 122.8 MiB`)
- Rebuilt `artifacts/tools/bench_gate` (`bench_gate.main --opt 3 --lto thin`) after Task 69 bumped `.bdmp` fingerprint to `v2|post-init` (the pre-Task-69 `bench_gate` binary live-verified `DumpError.BuildMismatch` on the new dump!).
- **Major wins (`55/66 -> 61/66 < 1.0x`):** `mvp1_cold_start` (`140% -> 63%`), `mvp1_ert_floatfns_29` (`114% -> 84%`), `overlay_in_50k` (`107% -> 86%`), `load_range_el_50` (`82%`), `batch_compile_3mod` (`38%`).
- **Calibration:** `BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bench_gate --planted-slow` exited **`2`** (`strict_lt_1x=5/66`, `geomean=449%`), Frozen Judge `scripts/judge.py verify-freeze` **PASS**.
- **Process/closure finding on Task 67 (`deep10k_read` gap):** Task 67 (`tasks/67:16`) required zero regression on `deep10k_read`, but was closed using only a correctness assertion without timing `bench_gate`'s `deep10k_read`. Rebuilding `bench_gate` here exposed a **`172%`** (`98 us` vs `57 us`) regression caused by `init_fc = 32` incurring 9 `Vec` reallocations on 10,000 consecutive `'('`. Fixing `deep10k_read` (lazy `Vec.new()` for atoms + leading-`'('` pre-reserve) is now a mandatory gate condition before closing `76 WAVE-EXIT 1`.
- **5 remaining workloads `>= 100%` (must clear `< 1.0x` before `76 WAVE-EXIT 1`):**
  1. `deep10k_read`: `98 us` vs `57 us` (`172%`) — Task 67 `init_fc = 32` reallocation regression; `el-bytecomp` and `doom-version` also still allocate `40.9–41.0 MiB` (`55.3K` calls) of 32-frame buffers on top-level atoms.
  2. `macroexpand_all_1k`: `114%` (`5,715` vs `4,984 us`).
  3. `sqlite_select_100k`: `109%` (`116,307` vs `105,950 us`).
  4. `cconv_frontend_5k`: `103%` (`18,114` vs `17,463 us`).
  5. `bytecomp_file_5k`: `101%` (`105,408` vs `103,448 us`).

### 11.3 Wave 1B Course Adjustments (Data-Driven)
1. **Top remaining allocation site across `doom-version`, `el-bytecomp`, and `el-macroexpand` is `BcCache.new`:** **`180.8 MiB` (`50%` of `doom-version`'s entire `361.2 MiB` heap across `890x` calls)**, `71.6 MiB` (`366x`) in `el-bytecomp`, and `18.8 MiB` (`96x`) in `el-macroexpand`. Task `71` directly eliminates this churn and will also pull `cconv_frontend_5k` (`103%`) and `bytecomp_file_5k` (`101%`) below `100%`.
2. **Proceed immediately with Tasks `71` (Neon), `72` (Neon — block deferred active Task `50` first for `disjoint_files` on `core/host_ui_comp.blood`), `73` (`Gemini Helium Medium`, `share` worktree), then `74` (`Gemini Helium Medium`, `share` worktree — strictly after `73` closes since both touch `core/runtime/subr_data.blood`).**
3. **Mandatory pre-`WAVE-EXIT 1` `bench_gate` closure plan (`deep10k_read`, `macroexpand_all_1k`, `sqlite_select_100k`):** Re-evaluate all 5 `>= 100%` workloads at `75 RETRO-W1B`; add a dedicated surgical fix (lazy atom `frames` + leading-`'('` pre-reserve in `reader.blood`, plus `macroexpand_all_1k` / `sqlite_select_100k` if still `>= 100%`) before closing `76 WAVE-EXIT 1` (`bench_gate --strict-all` **66/66 < 1.0x**).

---

## 12. Task 75 — `RETRO-W1B` Full CLI Profile, Persistence Audit & Helium `73`–`74` 3-Axis Evaluation (`BP-08`, `BP-10`)

### 12.1 Cumulative Wave 1 Before vs After Profile (`Tasks 67, 68, 69, 71, 72, 73, 74, 77`, final rebuilt `.bdmp`, `nice -n 19`)

*Host-load note:* During the `RETRO-W1B` run, an unrelated host process consumed `322%` CPU (`load average: 8.47` on an 8-core box), elevating absolute wall times for both Bloodmacs and Oracle Emacs 32 proportionally in paired ABBA runs; instruction counts, heap MiB, and allocation counts are deterministic.

| Workflow | Pre-W1 BM (ms) | Pre-W1 Ratio | Post-W1B BM (ms) | Post-W1B Oracle (ms) | Post-W1B Ratio | Pre-W1 Heap (MiB) | Post-W1B Heap (MiB) | Heap Reduction | Pre-W1 -> Post-W1B Insns (M) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `cold-eval` | 19.51 | 1.285 | 11.69 | 23.11 | **0.506** | 144.26 | **25.02** | **5.8×** | `502.18 -> 147.34` |
| `el-macroexpand` | 27.34 | 1.133 | 19.28 | 32.38 | **0.595** | 2075.40 | **31.25** | **66.4×** | `655.94 -> 292.16` |
| `el-bytecomp` | 61.03 | 1.413 | 55.96 | 58.18 | **0.962** | 11527.98 | **76.56** | **150.6×** | `1080.09 -> 710.03` |
| `doom-version` | 131.09 | 1.689 | 121.01 | 100.28 | **1.207** | 15251.00 | **114.60** | **133.1×** | `n/a -> 1770.00` |

- **All 5 primary Wave 1 allocation hotspots eliminated from top-15 sites:** `reader.blood:1456` (`14.96 GiB` / `11.25 GiB` -> gone), `Vm.equal` / `Vm.equal_containers` / `std.map_init_first` (`116.8 MiB` + `22.3 MiB` -> gone), `BcCache.new` (`173.8 MiB` / `68.8 MiB` -> gone), and `equal_including_props_impl` (`2.8 MiB` -> gone).
- **`kill-emacs-hook` persistence verified live:** Both explicit `(kill-emacs 0)` and implicit normal `--batch` exit execute `kill-emacs-hook` (isolated temp `build-32.0.50-cache.el` write verified: `KILL_EMACS_PERSIST_OK`), matching GNU Emacs 32 `emacs.c:Fkill_emacs` + `startup.el:command-line`.
- **Fake LIMPLE AOT disabled by default (Task 72):** `(native-comp-available-p)` returns `nil` by default (`bdoom doctor` confirms `"Emacs was not built with native compilation support"` — zero multi-minute fake LIMPLE passes during `bdoom sync`), while `BLOODMACS_ENABLE_LIMPLE_COMP=1` preserves `185/185` `comp-tests.el` PASS.
- **`wrong-type-argument` predicate parity (Task 74):** `0` remaining `sig_type(`/`wrong_type(` calls across `subr_fns.blood`, `load.blood`, `subr_data.blood`; `(add-to-list 'trusted-content "foo")` emits exact `(wrong-type-argument listp :all)`; `125/126` Oracle differential cases match (only intentional diff: `nreverse` pre-validates via `proper_list_len_checked` for non-corrupting cycle safety).
  - **Carried-forward out-of-file follow-up (documented, outside Task 74's 3-file scope):** Shadowed C subrs in `core/runtime/eval.blood:1541,2022,2034` (`makunbound`, `symbol-value`, `set`), `core/host_editor.blood:121-122` (`default-value`, `set-default`), and `core/host_os.blood:16` (`directory-files`) still emit 1-arg or empty `wrong-type-argument`; additionally, `caar`, `char-from-name`, `locate-file`, and `file-truename` are shadowed in `bloodmacs.bdmp` by byte-compiled Elisp closures whose bare 1-arg signal originates from raw/fused opcodes inside `core/runtime/bytecode.blood` (e.g. `:12529`, `:12543`), while their C subrs in `subr_fns.blood`/`subr_data.blood`/`load.blood` already emit full predicates.

### 12.2 `Gemini Helium (Medium)` Three-Axis Evaluation on Tasks `73` & `74` (`BP-10`)
- **Axis 1 (Engineering & Blood 0.0.22 Quality):**
  - **Task 73 (`core/runtime/subr_data.blood`, `569 s` start-to-done):** **PASS (First-try compile, 0 taboos)** — clean `bloodmacs--killing-emacs` recursion guard, proper `vm.roots_stack` rooting of string `arg`, reused `push_hook_list_roots`. Coordinator added implicit `--batch` exit wiring in `cli/main.blood:1494-1512` (verified against Oracle Emacs 32). Passed independent `Gemini Helium (High)` review on Round 1 (`12/12` Oracle scenarios, `64/64` `data-tests.el`).
  - **Task 74 (`subr_fns.blood`, `load.blood`, `subr_data.blood`, `680 s` start-to-done):** **PASS WITH STEP-8 HARDENING** — swept all `143` `sig_type`/`wrong_type` sites across 3 files blind without running a compiler with only **1 missing `mut vm`** (`subr_fns.blood:2698`). Independent `Gemini Helium (High)` review caught 3 real items on Round 1 (duplicate unrooted `sig_wrong_type_pred` vs existing `sig_wta_pred:621`, 6 hash-table subrs bypassing via `.TypeMismatch`, and `make-hash-table :size` / `rassq` / `rassoc` / `custom_ht_eval_hash` Oracle shapes); all fixed cleanly -> `125/126` Oracle match and `VERDICT: ACCEPT`.
- **Axis 2 (Host Discipline & Isolation):** Zero unauthorized builds inside subagents, strict `share` worktree isolation, 100% file-boundary compliance.
- **Axis 3 (Oracle Parity & Regressions):** Zero ERT regressions (`95/95` `fns-tests`, `64/64` `data-tests`, `55/55` `lread-tests`, `111/111` `bytecomp-tests`, `185/185` `comp-tests`).
- **Wave 2 Delegation Policy:** Continue delegating bounded single/multi-file C-primitive parity tasks to `Gemini Helium (Medium)` in `share` worktrees with mandatory coordinator build + `Gemini Helium (High)` Step 8 review.

### 12.3 Critical `RETRO-W1B` Technical Finding -> Mandatory Pre-`WAVE-EXIT 1` Task `78`
- Rebuilt `bench_gate` (`57/66 < 1.0x`, `geomean = 56%`, `RSS = 93.1 / 130.0 MiB` under `8.47` host load) proved `cconv_frontend_5k` (`103% -> 84%`) and `bytecomp_file_5k` (`101% -> 95%`) cleared `< 100%`, **but caught a real regression introduced by Task 71's unconditional `BcCache` lending in `core/runtime/bytecode.blood:5923-5931` (`call_slow_path`):**
  - Every non-inlined `eval_builtin` call in `call_slow_path` copied the `BcCache` struct (`~592 B` at 24 B `Vec`, up to `~752 B` at 32 B `Vec`, `bytecode.blood:2794-2827`) 3× (`std.mem.replace` + `push` + `pop` = `~1.8–2.3 KiB` stack memcpy per call), regressing `eval_let_mul_2k` (`143 -> 228 us`, `153%`), `eval_cond_case_1k` (`114 -> 165 us`, `122%`), `eval_catch_unwind_1k` (`82 -> 122 us`, `105%`), and adding overhead to `puthash_100k`/`buf_ins_del_1M`/`chartab_1M`/`el-bytecomp`/`doom-version` (`43K`–`93K` calls). Note: `dispatch_call_external` (`bytecode.blood:3739-3747`) uses the same unconditional replace/push/pop pattern and should be evaluated alongside `call_slow_path` in Task `78`.
  - `deep10k_read` also improved `172% -> 115%` (`66 vs 57 us`), `9 us` shy of `< 100%` because `reader.blood:1715-1727` scans the leading `'('` run twice.
- **Course correction before `76 WAVE-EXIT 1`:** Insert surgical **Task `78`** (`depends_on = ["G75"]`, `gate_out = "G78"`, blocking `76 WAVE-EXIT 1`) to gate `call_slow_path` `BcCache` lending strictly on re-entrant callback `subr_id`s (`subr_can_reenter_bc`), check `dispatch_call_external` (`:3739-3747`), and single-pass push the leading `'('` run in `reader.blood`.


---

## 13. Task 83 — `RETRO-P1` Machine-Extracted Parity Delta, Live TUI Smoke Delta, 440-File Corpus & Batch 1 Evaluation (`BP-08`, `BP-10`)

### 13.1 Machine-Extracted Engine & UI Parity Audit (`scripts/engine_parity_audit.py`)

Replacing all hand-written readiness estimates, `scripts/engine_parity_audit.py` measures 13 machine-extracted engine/UI layers directly from `emacs/src/*.c`, live `obarray` vs GNU Emacs 32.0.50 Oracle, `xdisp.c` render properties, and interactive loop hooks:

| Layer | Pre-Batch-1 (`45.0%`) | Post-Batch-1 (`53.6%`) | Delta |
|---|---:|---:|---|
| C primitives (`emacs/src/*.c` `DEFUN`) | `1516/1516` (`100.0%`) | `1516/1516` (`100.0%`) | `0` |
| Built-in faces (`face-list`) | `190/190` (`100.0%`) | `190/190` (`100.0%`) | `0` |
| Built-in features (`features`) | `107/109` (`98.2%`) | `107/109` (`98.2%`) | `Task 84` (`multi-tty`, `tty-child-frames`) |
| Default `frame-parameters` keys | `10/17` (`58.8%`) | `10/17` (`58.8%`) | `Task 84` (7 keys) |
| `system-configuration-features` tokens | `0/20` (`0.0%`) | `0/20` (`0.0%`) | `Task 84` (bottleneck) |
| Error symbols (`conditions` + `error-message`) | `32/95` (`33.7%`) | **`95/95` (`100.0%`)** | **`+66.3%` (Task 80)** |
| Global `defvar` default-value types | `2839/2920` (`97.2%`) | `2839/2920` (`97.2%`) | `Task 85` (`dump-mode=nil`, etc.) |
| C-invoked `*-hook` calls (`emacs/src/*.c`) | `9/23` (`39.1%`) | `9/23` (`39.1%`) | `Tasks 87–92` |
| C-invoked `*-function(s)` callbacks (Linux C) | `9/25` (`36.0%`) | `9/25` (`36.0%`) | `Tasks 87–92` |
| `xdisp.c` render properties wired in `-nw` | `0/28` (`0.0%`) | `1/28` (`3.6%`) | `+3.6%` (`Tasks 89–92`) |
| `xdisp.c` render properties wired in GUI | `2/28` (`7.1%`) | `2/28` (`7.1%`) | `Tasks 89–92` |
| Interactive loop hooks wired in `-nw` | `0/14` (`0.0%`) | **`6/14` (`42.9%`)** | **`+42.9%` (Task 79)** |
| Interactive loop hooks wired in GUI | `2/14` (`14.3%`) | `2/14` (`14.3%`) | `Task 87` |
| **TOTAL COMPOSITE PARITY (13 layers)** | **`45.0%`** | **`53.6%`** | **`+8.6%`** |

### 13.2 Live Interactive TUI Smoke Delta (`tui-smoke-suite.py --mode all --oracle-strict`)

- **Vanilla (`-Q -nw`):** Oracle **9/9 (100%)** vs Bloodmacs **9/9 (100%)** (up from `7/9`); `boot_ms` dropped **11×** (`2261.22 ms -> 208.03 ms`) after requiring `term/xterm` before binding `xterm-extra-capabilities`/`xterm-query-timeout`/`xterm-query-redisplay-timeout` to `nil`/`0`.
- **Doom (`-nw`):** Oracle **19/19 (100%)** (expanded with `doom_magit_status`, `doom_dired_open` classic+Dirvish, `doom_org_fold`, `doom_treesit_rust` + strict negative `--planted-bad` calibration `0/3` vanilla + `0/12` doom -> exit `2`) vs Bloodmacs **9/19**:
  - `boot_doom_first_frame`: dropped **2.4×** (`4011.57 ms -> 1647.17 ms`)
  - Turned **PASS**: `mode_line_real` (honest `nil` on `*doom*`, no `(Emacs)` fallback), `doom_edit_undo_save` (`DOOM_OK_DOOM_INIT_LINE`, `saved=True, undo=True` via Evil Escape + `input-decode-map` terminfo seed + `sit-for` stdin poll), `doom_isearch`, `doom_dired_open`
  - Remaining Doom gaps mapped cleanly to Batch 2+: display/faces (`dashboard_centered`, `dashboard_buttons_and_hints`, `ansi_faces_and_colors` -> `Tasks 89–92`), live Doom interactive bugs exposed by the expanded crawler (`doom_leader_spc`, `dashboard_ret_button`, `doom_window_splits`, `doom_magit_status` void `$`, `doom_org_fold` missing SPEC, `doom_treesit_rust` minibuffer/find-file).

### 13.3 Full 440-File `emacs/test/lisp/` Corpus Baseline & 4 Neon Architecture RFCs
- **440-file `emacs/test/lisp/` sweep:** **`400/440` PASS (`90.91%`)**, `14` `SKIP_ONLY`, `12` `FAIL`, `14` `TIMEOUT (12s)`, `0` `LOAD_ERR`, `0` `CRASH`; **`6,679/6,868` ERT PASS (`97.25%`)**, only `35` unexpected (top clusters: `eglot`/`vc` tilde+TRAMP -> `Task 86`, `xt-mouse` Y-off-by-1, GPG/EPG, `srecode`/`rmailmm`/`comp`).
- **Task 94 (`elc_loader.blood`, `bytecode.blood`) verified:** `read_elc_form` (`4.3 MiB`) and `decode_bytecode_impl` (`6.7 MiB`) eliminated from top-15 allocation sites on `early-init.el --alloc` (`83.2 -> 74.2 MiB`), `111/111` `bytecomp-tests` + `27/27` `eval-tests` PASS, `inherit_jit` shared-pointer UAF caught by Step 8 reviewer and fixed (`SECOND_CALL=50`, exit `0`; `jit_code_lens` ownership-transfer leak queued into Task 95).
- **4 Neon Architecture RFCs completed for Batch 2+:**
  1. **Task 95 (JIT-2 Inline Cons PoC):** Unified dual-path bump + 64-bit bitmap freelist (`JIT_RC_REFILL_CONS = 2`) for `QOP_CONS`, `QOP_LIST1..4`, `QOP_FUSED_REF_CONS`, `QOP_FUSED_DUP_REF_CONS_SET` — PoC implemented & `gcc`/`objdump`-verified (`_Static_assert(sizeof(BmJitCtx) == 152)`), ready for immediate coordinator harvest.
  2. **Task 96 (L1 Bytecode Core + Direct Call IC):** `objdump` proved `exec_bytecode_loop_inner` is `110.4 KiB` (`3.45×` L1I) with `11,000 B` stack frame and caught latent `QOP_NEGATE (75)` copy-paste bug (`bytecode.blood:11413`); 6-bucket `@inline(never)` split to `< 14 KiB` + 64B `JitCallIc` + `direct_entry`.
  3. **Tasks 89–92 (Unified `xdisp`):** `core/ui/redisplay.blood` hosts VM-aware `layout_window_xdisp` shared by `-nw` and PGTK GUI (`rgb_to_xterm256`, `fontified -> fontification-functions`, `FaceStyle <= 64B`, `(space :align-to/:width)`, overlays, `invisible`).
  4. **Task 97 (`.bdmp v2` + Fast `.el`/`.elc` Load):** Proved `eval_fast` is already `2.0–2.2×` faster than C `eval.c`; real `+23–34 ms` gap is throwaway 4-pass `validate_bytecode_obj` (`10.5 MiB`), `reader` unibyte allocs, and entry-point JIT for recursive `macroexp`/`pcase`, plus `.bdmp v2` (`BoolVectorInline`, `compact_pools_for_dump`, flat `CharTableData.leaf_vals`, COW `dump_str_arena`).

### 13.4 Batch 1 Three-Axis Review & Delegation Evaluation (`BP-10`)
- **Axis 1 (Engineering & Zero-Trust Review):** `Gemini Helium (Medium)` delivered rapid isolated edits across `79`–`82`; `Gemini Helium (High)` independent Step 8 review was **exceptional** — caught a real P0 UAF/SIGSEGV (exit `139`) in `BcCache.sync_epochs` (`Task 94`), `get_buf_var_val` buffer-local leak + unrooted `live_cmd` (`Task 79`), 4 exact `print.c` formatting divergences (`Task 80`), and 6 judge-hardening gaps (`Task 82`), then verified all fixes clean in Round 2 (`5/5 ACCEPT`).
- **Axis 2 (Host Discipline):** Strictly sequential `nice -n 19` builds (`BLOOD_JOBS=4 BLOOD_THREADS=4`), zero competing subagent builds.
- **Axis 3 (Oracle Parity & Regressions):** `0` ERT regressions across `data`, `treesit`, `keyboard`, `keymap`, `eval`, `bytecomp`; `scripts/judge.py verify-freeze` PASS; `todo.py validate` & `audit-links` EXIT `0`.
- **Next Batch (Immediate Parallel Fan-Out):**
  - 3 parallel `Gemini Helium (Medium)` workers in `share` worktrees: **Task `84`** (`config_features` 0/20->20/20 + `frame_parameters` 10/17->17/17 + `features` 107/109->109/109), **Task `86`** (`host_os` tilde/TRAMP -> `eglot-tests` 52/52), **Task `87`** (`gui_loop` hooks 2/14->11/14 + `down-mouse-1`).
  - Neon Coordinator track: harvest Architect #1's **Task `95`** JIT-2 inline cons PoC (`jit_x64.blood` + `abi_trampoline.c` + `bridge.blood` + `gc.blood` + `bytecode.blood`) and implement **Task `89`** unified `xdisp` `jit-lock` + ANSI 256/truecolor faces.


---

## 14. Task 102 — `RETRO-N2A` Scratch Bytecode Decoder, Surgical `BcCache`, and JIT-2 Inline `QOP_CONS`/`QOP_LIST1..4` Audit (`BP-08`)

### 14.1 Measured `bench_gate` Impact of Tasks `94` & `95` (`BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bench_gate`)

| Workload | Pre-Task-95 Ratio | Post-Task-95 Bloodmacs | Oracle Emacs 32 | Post-Task-95 Ratio | Speedup vs Emacs 32 |
|---|---:|---:|---:|---:|---:|
| `cons_alloc_1M` | `~52%` (`~4000 us`) | **`1539 us` (`1.5 ns/op`)** | `7761 us` (`7.7 ns/op`) | **`19%`** | **`5.0×` faster** |
| `freelist_500k_alloc` | `~53%` (`~2000 us`) | **`762 us` (`1.5 ns/op`)** | `3798 us` (`7.5 ns/op`) | **`20%`** | **`5.0×` faster** |
| `bump_realloc_1M` | `~50%` (`~3850 us`) | **`1494 us` (`1.4 ns/op`)** | `7697 us` (`7.6 ns/op`) | **`19%`** | **`5.2×` faster** |
| `deep10k_read` | `115%` (`66 us`) | **`29 us`** | `60 us` | **`47%`** | **`2.1×` faster** |
| `macroexpand_all_1k` | `114%` (`5715 us`) | `5697 us` | `5135 us` | `110%` | Needs **Task `96`** (recursive `QOP_CALL` IC + L1 core) |
| **Geomean (66 workloads)** | `56%` (`57/66`) | **`52%` (`60/66 < 1.0x`)** | `100%` | **`52%`** | **`1.92×` faster** (`RSS 90.1 / 123.1 MiB`) |

### 14.2 Allocation, GC Safety & Step 8 Independent Audit
- **Task `94` (`elc_loader.blood`, `bytecode.blood`):** `read_elc_form` (`4.3 MiB`) and `decode_bytecode_impl` (`6.7 MiB`) eliminated from top-15 allocation sites on `early-init.el --alloc` (`TASK94_ALLOC_OK`). Step 8 caught shared `inherit_jit` UAF (`exit 139`) -> fixed via `retire_jit_ptr_unique` + `jit_ptr_still_referenced` + `jit_code_lens` ownership transfer (verified live `SECOND_CALL=50`, `exit 0`).
- **Task `95` (`jit_x64.blood`, `abi_trampoline.c`, `bridge.blood`, `gc.blood`, `bytecode.blood`):** Unified dual-path inline x86-64 bump + 64-bit hardware bitmap freelist (`JIT_RC_REFILL_CONS = 2`) for `QOP_CONS`, `QOP_LIST1..4`, `QOP_FUSED_REF_CONS`, and `QOP_FUSED_DUP_REF_CONS_SET`. Independently verified by Step 8 (`ACCEPT` on Round 1 + R2 `try_jit_osr` `same_pc_refills < 2` forward-progress guard):
  - `10M` live cons stress (`10 × 100K × 10`): `memory-use-counts` exact (`152,675 -> 10,149,304 -> 149,246` post-GC).
  - `150`-offset `list2/3/4` GC boundary sweep & freelist-to-bump transitions: `0` torn lists, `0` leaked cells.
  - Guard suites: `4/4` `alloc-tests.el`, `111/111` `bytecomp-tests.el`, `27/27` `eval-tests.el` PASS.
- **Course Confirmation for Task `96`:** `macroexpand_all_1k` (`110%`) and `bytecomp_file_5k` (`103%`) are dominated by recursive Elisp function calls (`macroexp--all-forms`, `byte-compile-form`) and `exec_bytecode_loop_inner` (`110.4 KiB` = `3.45×` L1I). Proceeding directly to **Task `96`** (6-bucket `@inline(never)` L1 split to `< 14 KiB`, `QOP_NEGATE=75` fix, and 64B `JitCallIc` direct-call IC).


---

## 15. Task 88 — `RETRO-P2` Obarray, OS/TRAMP, GUI Loop Hooks & Unified Redisplay Faces Audit (`BP-08`)

### 15.1 Machine-Extracted Parity Trajectory (`python3 scripts/engine_parity_audit.py`)

| Parity Layer | Baseline (`9996dda` / `RETRO-P1`) | Post-Batch 2 (`115a219`) | Post-Batch 3 (`85` + `89`) | Delta (`P1 -> P2`) |
|---|---:|---:|---:|---:|
| `obarray_features` (`features`) | `107/109 (98.2%)` | `109/109 (100.0%)` | **`109/109 (100.0%)`** | `+1.8%` |
| `frame_parameters` | `10/17 (58.8%)` | `17/17 (100.0%)` | **`17/17 (100.0%)`** | `+41.2%` |
| `config_features` | `0/20 (0.0%)` | `19/20 (95.0%)` | **`19/20 (95.0%)`** | `+95.0%` |
| `obarray_defvars` | `2839/2920 (97.2%)` | `2839/2920 (97.2%)` | **`2884/2920 (98.8%)`** | `+1.6%` (`+45` defvars) |
| `c_callbacks` (`*-function(s)`) | `9/25 (36.0%)` | `10/25 (40.0%)` | **`11/25 (44.0%)`** | `+8.0%` |
| `xdisp_props_nw` | `1/28 (3.6%)` | `1/28 (3.6%)` | **`3/28 (10.7%)`** | `+7.1%` |
| `xdisp_props_gui` | `1/28 (3.6%)` | `1/28 (3.6%)` | **`3/28 (10.7%)`** | `+7.1%` |
| `loop_hooks_nw` | `6/14 (42.9%)` | `6/14 (42.9%)` | **`7/14 (50.0%)`** | `+7.1%` |
| `loop_hooks_gui` | `2/14 (14.3%)` | `12/14 (85.7%)` | **`12/14 (85.7%)`** | `+71.4%` |
| **TOTAL COMPOSITE PARITY (13 layers)** | **`53.6%`** | **`70.0%`** | **`71.8%`** | **`+18.2%`** (`+26.8%` from `45.0%` start) |

### 15.2 Three-Axis Audit of Helium Tasks `84`–`87` and Neon Task `89` (`BP-10`)
- **Axis 1 (Engineering & Zero-Trust Review):**
  - **Task `84` (`host_ui.blood`, `host.blood`):** `17/17` frame parameters, `109/109` features, `19/20` `system-configuration-features` (`NATIVE_COMP` honestly omitted until true `.eln`), `refresh_frame_live_buf_list` with zero `#<killed buffer>` leaks, `display_color_cells_ready` guard preserving `loadup.el` bootstrap.
  - **Task `85` (`host.blood`, `cli/main.blood`):** `dump-mode` reset to `nil` both pre-dump and post-dump while preserving `"pbootstrap"` during `loadup.el`; `init_c_default_defvars` vs `init_post_dump_defvars` split fixed premature `mule.el` `defcustom :set` on `keyboard-coding-system`; `terminal-frame`, `lisp-directory`, `font-*-table`, `coding-category-list`, and all `21` `coding-category-*` vars match Oracle 32.0.50 verbatim (`CC_EXACT_MATCH`, `2884/2920 = 98.8%`).
  - **Task `86` (`host_os.blood`, `host_os_fileio_ext.blood`, `load.blood`):** `HOME=""` (`/proc/self/cwd`) vs unset `HOME` (passwd UID fallback), TRAMP relative-path expansion, and `coding-system-list` (`1066` entries) lifted **`eglot-tests.el` to `52/52 PASS`** (including live `clangd` over TRAMP `/mock:`), `fileio-tests.el` `17/17 PASS`, `coding-tests.el` `9/9 PASS`.
  - **Task `87` (`gui_loop.blood`):** `loop_hooks_gui` jumped `2/14 -> 12/14 (85.7%)`, real GC-rooted Lisp mouse events (`down-mouse-1/2/3`, `mouse-1/2/3`), `.Exit` startup-hook propagation.
  - **Task `89` (`core/ui/redisplay.blood`, `cli/nw_loop.blood`):** `trigger_viewport_fontification` (`jit-lock` `fontified -> fontification-functions`, `<= 8192` chars, `<= 4` calls/frame, reentrancy guard, buffer restore) and zero-per-cell-alloc `apply_window_faces_nw` (`12B` `Copy` `FaceStyle`, `:inherit` chains, `face-remapping-alist`, 256-color + `COLORTERM=truecolor|24bit`, `mode-line`/`mode-line-inactive` + propertized `format-mode-line` runs). Turned Doom `-nw` **`ansi_faces_and_colors` PASS (`rich_sgr=65, unique_sgr=7`)** and Vanilla `9/9 PASS` (`rich_sgr=8, unique_sgr=6`) with zero regression on `tty_frame_200x60` (`38%`) and `tty_longline_500k` (`40%`).
- **Axis 2 (Oracle & Live Interactive Verification):**
  - Vanilla `-Q -nw`: **`9/9 PASS`** (`boot_ms=207.1 ms`).
  - Doom `-nw`: **`11/19 PASS`** (up from `9/19`; `boot_doom_first_frame=2059.7 ms`, `ansi_faces_and_colors PASS`, `clean_quit PASS`).
  - `data-tests.el` `64/64 PASS`, `eglot-tests.el` `52/52 PASS`, `terminal-tests.el` `1/1 PASS`, `scripts/judge.py verify-freeze` PASS.
- **Axis 3 (Course Correction & Next Focus):**
  - Bottleneck confirmed by `engine_parity_audit.py`: **`xdisp_props_nw` (`3/28 = 10.7%`)** -> immediate execution of **Tasks `90`–`92`** (`display (space :align-to/:width)` + string replacements -> `dashboard_centered` & `dashboard_buttons_and_hints` GREEN; overlays `before-string`/`after-string`/`priority`; `invisible`/`margins`/`line-prefix`/`wrap-prefix` + GUI unify).
  - **Task `96` (`jit_x64.blood`, `bytecode.blood`)** remains active `[-]` until `el-bytecomp` clears `< 0.80x` (currently `bc_fib_24=15%`, `bc_self_compiled=21%`, `bench_gate=58/66 geomean=52%`, `el-bytecomp=46.96 ms vs 42.69 ms Oracle .eln = 1.10x` — next step: inline `QOP_SWITCH (112)` + JIT fast subrs `131/124/125` + bump-slab `jit_alloc` to eliminate 258 `mmap`/`mprotect` syscalls).


---

## 16. Task 106 — `RETRO-P5` Hooks, Callbacks, Stub Elimination & Deep Architecture Probes Audit (`BP-08`)

### 16.1 Machine-Extracted Parity Trajectory (`python3 scripts/engine_parity_audit.py`)

| Parity Layer | `RETRO-P2` (`26d4de3`) | Post-Batch `103`–`105` | Delta (`P2 -> P5`) |
|---|---:|---:|---:|
| `loop_hooks_nw` (Interactive loop hooks in `-nw`) | `7/14 (50.0%)` | **`14/14 (100.0%)`** | **`+50.0%`** (`+7` hooks) |
| `c_hooks_all` (C-invoked `*-hook` calls) | `9/23 (39.1%)` | **`18/23 (78.3%)`** | **`+39.2%`** (`+9` hooks) |
| `c_callbacks` (C-invoked `*-function(s)`) | `11/25 (44.0%)` | **`20/25 (80.0%)`** | **`+36.0%`** (`+9` callbacks) |
| `obarray_defvars` | `2884/2920 (98.8%)` | **`2884/2920 (98.8%)`** | `0.0%` |
| `xdisp_props_nw` / `xdisp_props_gui` | `3/28 (10.7%)` | `3/28 (10.7%)` | Next wave (`90`–`92`, `110`) |
| **TOTAL COMPOSITE PARITY (13 layers)** | **`71.8%`** | **`81.5%`** | **`+9.7%`** (`+36.5%` from `45.0%` start) |

### 16.2 Three-Axis Audit of Helium Tasks `103`–`105` and Neon Probes `107`–`108` (`BP-10`)
- **Axis 1 (Engineering & Zero-Trust Review — all independently `ACCEPT`ed):**
  - **Task `103` (`cli/nw_loop.blood`):** All 7 remaining `-nw` interactive loop hooks (`pre-redisplay-function`, `window-buffer-change-functions`, `window-selection-change-functions`, `focus-in-hook`, `focus-out-hook`, `after-focus-change-function`, `tty-setup-hook`) wired with `clear_signal_state` error trapping, `.Exit` propagation, and re-entrancy guards (`loop_hooks_nw = 14/14 = 100.0%`).
  - **Task `104` (`core/host_ui.blood`, `core/host_tui_window_frame.blood`, `core/host_os.blood`, `core/runtime/subr_data.blood`, `core/host.blood`, `cli/main.blood`):** Wired `post-gc-hook` (live `sid 165` in `subr_data.blood`), `after-pdump-load-hook` (`cli/main.blood:823`), `activate-mark-hook`, `window-state-change-hook`, `menu-bar-update-hook`, `suspend-hook`/`suspend-resume-hook`, `mouse-leave-buffer-hook`, `delayed-warnings-hook` (`c_hooks_all = 18/23 = 78.3%`), and replaced 8 live no-op stubs (`discard-input`, `force-mode-line-update`, `redraw-frame`, `frame-or-buffer-changed-p` via private `bloodmacs--fobc-state`, `internal-lisp-face-empty-p`, `internal-merge-in-global-face`, `backtrace-frames`, `daemon-initialized`) with full GC rooting.
  - **Task `105` (`core/runtime/load.blood`, `core/runtime/eval.blood`, `core/host_tui_xdisp.blood`, `core/host_os.blood`, `core/host_tui_window_frame.blood`):** Wired `load-path-filter-function`, `load-source-file-function`, `internal--get-default-lexical-binding-function` (in both `eval-buffer` and direct `load`, 1:1 with `lread.c:1054-1066, 1521, 2413`), `set-message-function`, `clear-message-function`, `echo-area-clear-hook`, `select-safe-coding-system-function`, `write-region-post-annotation-function` (including unibyte fast path & `with-temp-file` nil bounds), `mouse-position-function`, and `x-popup-menu-function` (`c_callbacks = 20/25 = 80.0%`, zero dead helpers).
  - **Task `107` (`docs/rnd/2026-12-29-native-aot-x64-design.md`):** Empirical bailout audit of `el-bytecomp` + `objdump`-verified C/x86-64 PoC proving 14.8x faster strict W^X dual-mapped 256 KiB bump-slab (`0.028 ms` vs `0.407 ms`), `15.02 ns` re-entrant `BmJitFiber` host trampoline surviving live `Vec` reallocs, and `4.98 ns` native `QOP_VARBIND + QOP_SWITCH + QOP_UNBIND` to replace fake LIMPLE in Tasks `113`–`115` and unblock Task `50`.
  - **Task `108` (`docs/rnd/2026-12-29-xdisp-live-redisplay-design.md`):** Live Oracle `*doom*` inspection proving `line-prefix=(space :align-to (- center 39))` centering, 4-part `which-key` (`SPC`) root cause (`this-command-keys`, `timer-idle-list`/`current-idle-time`, `echo-keystrokes`, live `HostState.live_disp` + `std.mem.take` re-entrant `(redisplay)`/`sit-for`), and ready-to-implement Blood 0.0.22 unified `xdisp` blueprint for Tasks `90`, `110`, `91`, `92`.
- **Axis 2 (Oracle, ERT & `bench_gate` Verification):**
  - `emacs/test/src/lread-tests.el`: **`55/55 PASS`** (0 unexpected).
  - `emacs/test/src/data-tests.el`: **`64/64 PASS`** (0 unexpected, 1 expected failure).
  - `emacs/test/src/fileio-tests.el`: **`17/17 PASS`** (0 unexpected, 4 DOS/W32 skipped).
  - Vanilla `-Q -nw` strict smoke: **`9/9 PASS`** (`boot_ms=207.42 ms`, `rich_sgr=8`, `unique_sgr=6`).
  - Honest `bench_gate`: **`GATE: PASS`** (`geomean = 52% <= 80%`, `55/66 < 1.0x`, `RSS = 91.2 / 122.9 MiB`, `bc_fib_24 = 15%`, `bc_self_compiled = 21%`, `tty_scroll_10k = 32%`).
  - `scripts/judge.py verify-freeze`: **PASS** (`3` scripts intact).
- **Axis 3 (Course Confirmation — Immediate Next Wave):**
  - **Track A (`Task 90` -> `110` -> `91` -> `92` -> `111`):** Implement Architect B's unified `xdisp` (`display` + `line-prefix` -> `dashboard_centered` PASS) and live re-entrant `(redisplay)`/`which-key` -> `doom_leader_spc` PASS, lifting `xdisp_props_nw/gui` from `10.7% -> >= 71.4%` and Doom `-nw` to `19/19 PASS`.
  - **Track B (`Task 113` / `96` -> `114` -> `115` / `50`):** Implement Architect A's full-coverage x86-64 AOT codegen (bump-slab, 256B `BmJitCtx` + `BmJitFiber`, native `QOP_VARBIND/UNBIND`, `QOP_SWITCH`, Tier-1 C-subrs) + persistent `.beln`/`.bdmp` Segment 8 + real `native_comp.blood` replacing fake LIMPLE (`NATIVE_COMP 20/20`, `el-bytecomp < 0.75x`).



---

## 17. Task 101 — `RETRO-N1A` Unified `xdisp` (`display`, `line-prefix`, Live Re-entrant `(redisplay)`) & Doom `-nw` 17/19 Audit (`BP-08`)

### 17.1 Machine-Extracted Parity Trajectory (`python3 scripts/engine_parity_audit.py`)

| Parity Layer | `RETRO-P5` (`d7fe4ed`) | Post-Tasks `90` & `110` | Delta (`P5 -> N1A`) |
|---|---:|---:|---:|
| `xdisp_props_nw` (`xdisp.c` render props in `-nw`) | `3/28 (10.7%)` | **`13/28 (46.4%)`** | **`+35.7%`** (`+10` props) |
| `xdisp_props_gui` (`xdisp.c` render props in GUI) | `3/28 (10.7%)` | **`12/28 (42.9%)`** | **`+32.2%`** (`+9` props) |
| `loop_hooks_nw` (Interactive loop hooks in `-nw`) | `14/14 (100.0%)` | **`14/14 (100.0%)`** | `0.0%` (100% held) |
| **TOTAL COMPOSITE PARITY (13 layers)** | **`81.5%`** | **`86.7%`** | **`+5.2%`** |

### 17.2 Live Oracle & `bench_gate` Verification (`BP-10`)
- **Vanilla `-Q -nw` strict smoke (`tui-smoke-suite.py --mode vanilla --strict --table`):** **`9/9 PASS`** (`boot_ms=207.13 ms`, `rich_sgr=8`, `unique_sgr=6`).
- **Doom `-nw` live smoke (`tui-smoke-suite.py --mode doom --table --wait-doom 15`):** jumped from `5/19` to **`17/19 PASS`**:
  - Newly passing: `boot_doom_first_frame` (`1749 ms`), `dashboard_centered` (`banner_leading_cols=21`), `dashboard_buttons_and_hints` (`SPC f r` / `SPC q l` / `SPC o A`), `ansi_faces_and_colors` (`rich_sgr=70`, `unique_sgr=10`), `mode_line_real` (`*doom*`), `dashboard_navigation`, `doom_leader_spc` (`echo='SPC-'`, `leader_popup=True`), `minibuffer_mx`, `dashboard_ret_button`, `doom_window_splits`, `doom_treesit_rust` (`ts_rust='t'`), `doom_dired_open`.
  - Only 2 remaining Doom failures: `doom_org_fold` (needs `invisible` rendering in Task `92`) and `doom_magit_status` (stale pre-fix `magit-section.elc` on disk compiled before `load.blood` `read-symbol-shorthands` fix; fresh `byte-compile-file` on `magit-section.el` produces zero free `$` / `and$`).
- **Honest `bench_gate`:** **`GATE: PASS`** (`strict_lt_1x = 62/66`, `geomean = 51% <= 80%`, `RSS = 91,028 / 124,056 KiB`; `tty_frame_200x60 = 38%`, `tty_longline_500k = 40%`, `tty_scroll_10k = 33%` — zero regression!).
- **Zero-Trust Cleanup:** Deleted orphaned `apply_window_faces_nw` (348 lines), orphaned `flush_frame`, and unused `LiveDisplay` GUI scaffold fields (`LIVE_DISP_GUI`, `gui_*`) ahead of Task `92`.
- **Course Confirmation (Next Parallel Batch):**
  1. **Tasks `91` + `92`** (`core/ui/redisplay.blood`, `cli/gui_loop.blood`, `core/host_redisplay.blood`): overlays (`before-string`, `after-string`, `priority`, `window`, `cursor`), `invisible` + `buffer-invisibility-spec` + ellipsis (unlocks `doom_org_fold`), `window-margins`, `cursor-type`, and unify `cli/gui_loop.blood` onto `layout_window_xdisp` (`xdisp_props_nw/gui >= 20/28`, composite parity `> 90%`).
  2. **Task `96/113` Optimization** (`scratch/track_b_jit.patch`): apply `META_FLAG_JIT_USES_SPECPDL`, cost-benefit admission (eliminating the `tty_scroll_10k` / `bc_closure_100k` / `abi_ffi_100k` fiber-yield overhead), and IC limit `<= 2048` so `bench_gate` stays `GATE: PASS` (`<= 51%`) while `el-bytecomp < 0.85x`.

---

## 18. Final PGO+LTO Release Audit — `RETRO-AOT1` (`Task 119`) & `WAVE-EXIT 1` (`Task 76`)

### 18.1 Observed Performance & Memory Results (`artifacts/tools/bloodmacs`, `--opt 3 --lto thin --pgo=use`, `0 stale fn(s)`)

| Workload / Gate | Bloodmacs (PGO+LTO) | Oracle GNU Emacs 32.0.50 | Ratio (`BM / Emacs`) | Status |
|---|---:|---:|---:|---|
| `bench_gate --strict-all` (66 workloads, median 5) | `66/66 < 1.0x`, `geomean = 44%` | `100%` | **`0.44x`** (2.27x faster) | **PASS** (`rc=0`) |
| `bench_gate` post-GC `VmRSS` | `91,288 KiB` | `124,576 KiB` | **`0.73x`** (-27% RSS) | **PASS** |
| `bench_gate --planted-slow` calibration | `rc = 2` | — | Honest fail on planted slow | **PASS** (`rc=2`) |
| `cold-eval` (`(+ 1 2)`, ABBA 6+1w) | `3.624 ms` (`31.64 MiB`) | `15.580 ms` (`45.52 MiB`) | **`0.233x`** (4.30x faster) | **PASS** (`< 4.5 ms`) |
| `el-bytecomp` (`seq.el`, ABBA 6+1w) | `32.434 ms` (`31.89 MiB`) | `42.481 ms` (`51.51 MiB`) | **`0.764x`** (1.31x faster) | **PASS** (`< 0.80x` / `< 0.85x`; `0.6 ms` above T114 `< 0.75x`) |
| `doom-version` (med of 3) | `93.70 ms` | `76.84 ms` | `1.219x` | Blocked (`T97 < 0.85x`: uncompiled Doom `.el` vs `.eln`) |
| Interactive Doom `-nw` boot (`window-setup-hook`, 316 pkgs) | `1,600.7 ms` (`829` features, `0` err) | Sys Emacs 31.1 `.eln`: `5,718.0 ms` (`763` features) | **`0.280x`** (3.57x faster) | **PASS** |
| Canonical `bloodmacs.bdmp` size & `ldd` hygiene | `13 MiB` (`libc.so.6` + `linux-vdso` only) | — | `<= 20 MiB` | **PASS** |

Selected `bench_gate --strict-all` wins and tightest tails (`66/66 < 1.0x`):
- Top wins: `search_fwd_10mb = 10%`, `bc_loop_1M = 10%`, `bc_self_compiled = 11%`, `coding_50mb_utf8 = 12%`, `proc_pipe_100mb = 13%`, `cons_walk_1M = 14%`, `bc_fib_24 = 16%`, `bc_closure_100k = 16%`, `eval_defun_call_1k = 17%`, `batch_compile_3mod = 17%`, `subr_arith_20k = 18%`, `re_search_10mb = 19%`, `mvp1_cold_start = 21%`, `sqlite_select_100k = 33%`, `tty_scroll_10k = 32%`, `tty_frame_200x60 = 37%`.
- Tightest passing tails: `bytecomp_file_5k = 88%`, `macroexpand_all_1k = 92%`, `unicode_2k = 93%`, `zlib_decomp_10mb = 95%`, `proc_call_500 = 95%`, `chartab_1M = 96%`, `file_notify_200d = 99%` (`80%` on quiet run).

### 18.2 Parity, Interactive Smoke Suites, Oracle ERT & Step 8 Review
- **Machine Parity Audit (`python3 scripts/engine_parity_audit.py`):** **`91.2%` Composite Parity** (`C DEFUNs 1516/1516 100%`, `faces 190/190 100%`, `features 109/109 100%`, `frame_params 17/17 100%`, `config_features 20/20 100%` including `NATIVE_COMP`, `errors 95/95 100%`, `defvars 2884/2920 98.8%`, `loop_hooks_nw 14/14 100%`, `loop_hooks_gui 13/14 92.9%`).
- **Wayland PGTK GUI (`scripts/gui-smoke-suite.py --mode all --strict --table`):** **`32/32 PASS`** (`16/16` Vanilla in `139.94 ms`, `16/16` Doom in `1,560.61 ms`, `rc = 0`).
- **TUI `-nw` (`tui-smoke-suite.py --mode all --strict --oracle-strict --table --wait-doom 15`):** **`9/9` Vanilla PASS + `18/19` Doom PASS**. The sole failure (`doom_magit_status`) reproduces identically (`void-variable $`) on read-only Oracle GNU Emacs 32.0.50 against the owner's pre-existing `~/.config/emacs/.local/straight/build-32.0.50/magit-section/magit-section.elc` (compiled Dec 29 14:27 prior to the `read-symbol-shorthands` fix); compiling `magit-section.el` to `/tmp` with current Bloodmacs passes `magit-status-setup-buffer` (`rc = 0, lines = 51876`). Task `111` stays honestly `blocked` until the owner runs `bdoom sync`.
- **Oracle ERT & Blood Test Suites (100% PASS, 0 unexpected):** `bytecomp-tests.el` (`111/111`), `eval-tests.el` (`27/27`), `data-tests.el` (`64/64`), `fns-tests.el` (`95/95`), `lread-tests.el` (`55/55`), `buffer-tests.el` (`409/409`), `editfns-tests.el` (`36/36`), `fileio-tests.el` (`21/21`), `sqlite-tests.el` (`13/13`), `xdisp-tests.el` (`12/12`), `comp-tests.el` non-expensive (`185/185`), `tests/mvp3-p0-exit/bootstrap_dump_tests.blood` (`13/13`), `tests/ui-tty/ui_tty_tests.blood` (`15/15`), `scripts/judge.py verify-freeze` (`PASS`).
- **Independent Step 8 Zero-Trust Review:** Completed by fresh `Gemini Helium High` subagent (`63ed3422-a3a1-44d9-a0ff-b3e5ca23af1c`); initial `REJECT` caught 5 defects (including `.VectorArena`/`.ClosureArena` handling and `V_UNBOUND`/`subr_set_default` flag preservation), all 5 plus 4 whole-class siblings were fixed across 10 files, and re-verification returned **`FINAL VERDICT: ACCEPT`**.

### 18.3 Honest Gate Disposition
- **Closed (`done`):** `96`, `113`, `119` (`RETRO-AOT1`), `98`, `76` (`WAVE-EXIT 1`).
- **Honestly Blocked (No Threshold Weakening):**
  - `111` (and downstream `112`/`93`/`100`/`118`): owner needs one `bdoom sync` to rebuild stale read-only `~/.config/emacs/.local/straight/build-32.0.50/magit-section/magit-section.elc` (`18/19` currently PASS; `19/19` verified on fresh `/tmp` compile).
  - `114` (and downstream `115`/`50`/`116`): `el-bytecomp` measured `0.764x` vs `< 0.75x` gate (`0.6 ms` gap; real `.beln` cache, `.bdmp` baked native, `NATIVE_COMP 20/20`, `bootstrap_dump_tests 13/13`, and `comp-tests.el 185/185` already pass).
  - `97` (and downstream `99`): `cold-eval` passes at `3.624 ms (0.233x < 4.5 ms)`, while `doom-version` measures `93.70 ms (1.219x)` vs `< 0.85x` gate due to uncompiled Doom CLI `.el` execution vs Oracle `.eln`.

---

## 19. Post-`d3c5aa6` SIGPROF-Driven Engine Optimization Pass (`el-bytecomp 0.728x < 0.75x`, `doom-version 78.69 ms`, TimSort)

### 19.1 Verified Optimizations (Independent Step 8 Review `8192ae7d-2498-4374-a497-7dbac3e73744`: `FINAL VERDICT: ACCEPT`)
- **`core/runtime/bytecode.blood` + `cli/main.blood` + `core/runtime/gc.blood`:** Gated `aot_record_elc_miss` `.elc` byte-by-byte FNV-1a hashing on `vm.aot_save_state` (`BLOODMACS_SAVE_AOT_CACHE=1`), replaced 45 sequential `if r0.qop == ...` branches in `decode_bytecode_scratch` Pass 4 with a `match r0.qop` jump table preserving all 79/79 superinstructions, added `bc_hash` recheck on `vi_hash` direct-map collisions, and scaled `jit_seed_free_chunk` batch size from `4096 -> 32768`.
- **`core/runtime/elc_loader.blood` + `core/runtime/load.blood`:** Added `eager_validate: bool` (`true` for `load_elc` unit tests, `false` for live `.elc` loading matching GNU Emacs `lread.c`, preserving structural validation at load time and full opcode/stack validation lazily at first call in `decode_bytecode_scratch`).
- **`bootstrap/dump.blood` + `core/host_editor.blood`:** Computed exact `max_explicit_ch` in `compute_ct_max_explicit_ch` on `.bdmp` char-table load and added `syntax_non_ascii_root` multi-hop inheritance reuse in `sync_syntax_table_from_lisp`.
- **`core/runtime/subr_fns.blood`:** Replaced fixed-width merge sort with stable natural-run TimSort (`sort_indices_timsort` with binary prefix/suffix trim), cutting `doom-module-list` comparisons from `255 -> 67` (`21.46 ms -> 6.42 ms`, `subr_sort_10k` `37% -> 33%`), and 4x-unrolled the `SymWithPos` loop in `memq_fast_sympos`.
- **`core/runtime/tables.blood`:** Hoisted `ht_h2(h)` in `puthash_eq_table_if_plain` while preserving exact `remhash` empty-table `next_seq` reset semantics.

### 19.2 Final Observed Measurements (PGO+LTO Release Build, 2 Consecutive Clean Passes)
- **`bench_gate --strict-all`:** Pass 1 **`66/66 < 1.0x`, `geomean = 44%`, `RSS = 91,232 / 121,184 KiB`, `GATE: PASS`**; Pass 2 **`66/66 < 1.0x`, `geomean = 43%`, `RSS = 91,168 / 124,456 KiB`, `GATE: PASS`** (`puthash_100k = 84–93%`, `chartab_1M = 91–95%`, `subr_sort_10k = 33%`, `macroexpand_all_1k = 95%`, `bytecomp_file_5k = 95%`, `file_notify_200d = 67–83%`); `--planted-slow` exits **`2`**.
- **`el-bytecomp` (`seq.el`, ABBA 6+1w):** **`31.011 ms` vs `42.575 ms` = `0.728x`** (clears Task `114` `< 0.75x` gate; `bootstrap_dump_tests.blood` **`13/13 PASS`**, `comp-tests.el` non-expensive **`185/185 PASS`**, `NATIVE_COMP` **`20/20`**, Task `115` `fail_case` **PASS**; note `todo.py` has no `unblock` transition so `114`/`115`/`50` tracker closure awaits owner/tracker unblock).
- **`cold-eval` (`(+ 1 2)`, ABBA 6+1w):** **`4.135 ms` vs `15.845 ms` = `0.261x`** (`< 4.5 ms` PASS).
- **`doom-version` (med of 3):** **`78.69 ms` vs `77.73 ms` = `1.012x`** (direct binary ABBA **`75.80 ms` vs `76.63 ms`**, `-15.0 ms` speedup from `93.70 ms`; still above Task `97` `< 0.85x` gate).
- **Oracle ERT & Parity:** `bytecomp-tests.el` **`111/111`**, `fns-tests.el` **`95/95`**, `comp-tests.el` non-expensive **`185/185`**, `engine_parity_audit.py` **`91.2%`**, Wayland PGTK `gui-smoke-suite.py` **`32/32 PASS`**, `scripts/judge.py verify-freeze` **PASS**.


