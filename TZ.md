# TZ — bloodmacs: Native Rewrite of GNU Emacs 32.0.50 Core in Blood

Product: `bloodmacs`. Clean-room native replacement of the GNU Emacs 32.0.50 C core (commit `6e3df2a4b3e`, `emacs/src/*.c`) in the Blood 0.0.22 programming language.
Boundaries: Blood implements native C primitives (`DEFUN`: 927 Core + 369 TUI + 220 UI = 1,516 unique Linux DEFUNs across 73 active C files) and the bytecode VM/compiler; unmodified `emacs/lisp/`, external `.el`/`.elc` packages, and unmodified Doom Emacs execute directly on top without changes.
Non-goals: `.bel` dialect, secondary Lisp dialect, fake `compat/` shims, and rewriting `.el` libraries/modes in Blood.

## Functional Requirements

- FR-01. Elisp runtime: 8-byte tagged `Value` (62-bit fixnum), symbols, obarray, hash/char tables, zero-copy reader, printer, `format`, evaluator, macros, closures, control flow, and backtrace diagnostics.
- FR-02. Elisp compiler and bytecode VM: macro expansion, lexical closure conversion (`cconv`), optimization, and `.elc` bytecode with bidirectional compatibility against GNU Emacs 32.0.50.
- FR-03. Text and buffers: positions, text properties, overlays, markers, undo, narrowing, multibyte internal encoding, coding systems, and charsets.
- FR-04. Search, regular expressions, syntax tables, case folding, and text replacement.
- FR-05. Files, directories, file name handlers, filesystem notifications (`inotify`), processes, PTYs, networking, TLS, timers, threads, and OS services.
- FR-06. Command loop, keymaps, minibuffer, windows/frames, `bidi`, TTY redisplay (`-nw`), and graphical UI (`pgtk`).
- FR-07. Build, unmodified `emacs/lisp/loadup.el` (108 files), CLI, `--batch`, compact `.bdmp` dump, `--daemon`, `emacsclient`, and `lib-src`.
- FR-08. Packages: unmodified `startup.el`, `package.el`, `use-package.el`, `straight.el`, autoloads, and `load-path`.
- FR-09. Internal verification gate on unmodified Doom Emacs (`bin/doom sync`, `bin/doom doctor`, `-nw`, modules) without modifying Doom and without mentioning personal checkpoints in public `README.md`.
- FR-10. Dynamic C ABI modules (`emacs-module.h`) and native Elisp compilation (`comp.c`).
- FR-11. Unmodified `emacs/lisp/` standard library executes directly on top of Bloodmacs native C primitives and bytecode VM (2026-12-26 revision: rewriting `.el` libraries and modes in Blood is permanently canceled and prohibited).
- FR-12. Linux GUI (`pgtk`, `xfaces`/`font`, `image`), incremental `treesit.c`, D-Bus, media, and cross-platform adapters (macOS, Windows).

## Non-Functional Requirements

- NFR-01. 100% behavioral parity with GNU Emacs 32.0.50 on unmodified `emacs/test/src/*-tests.el`, `emacs/test/lisp/`, packages, and negative/edge scenarios.
- NFR-02. Pure Blood in the native core; zero C core, zero `.bel`, zero `compat/` shims, and zero unwired libraries outside the live VM.
- NFR-03. Honest end-to-end performance budgets against byte-compiled GNU Emacs 32.0.50 on the same host (`< 1.0x` wall time, target `<= 0.80x`, `RSS <= C`).
- NFR-04. Data durability under `kill -9`, `ENOSPC`, read-only filesystems, dropped network connections, invalid encodings, and migration.
- NFR-05. Memory safety and explicit ownership; precise GC with complete rooting of `Vm` and `HostState`, zero use-after-free.
- NFR-06. Oracle and TDD corpus: `emacs/test` (49 `src/*-tests.el` = 1,012 ERT, `lisp/emacs-lisp` = 1,161+ ERT, 6,914 ERT total) is read-only and verified 1:1.
- NFR-07. Sequential acceptance waves (`Core Checkpoint` -> `Sterile Core 100%` -> `TUI Checkpoint` -> `UI Checkpoint`) with mandatory `WAVE-EXIT` gates, rollback paths, and blocking on open defects.
- NFR-08. Reproducible offline builds on Blood 0.0.22: two-tier sequential host discipline — fast `--dev` (`~2s` incremental) for inner dev loops and sequential single-build `BLOOD_JOBS=4 BLOOD_THREADS=4 BLOOD_CPU=native nice -n 19` for `--opt 3 --lto thin` gate builds (never parallel builds across agents).
- NFR-09. Mandatory blocking `RETRO` tasks embedded in the `TODO.md` DAG every 2-3 implementation tasks (auditing course alignment, scenarios, performance profile, Zero-Trust links, and debt).
- NFR-10. Zero-Trust engineering policy: every file, module, and metric has a documented reason (`TZ`), runnable verification command, live link into `./artifacts/tools/bloodmacs`, `todo.py validate` exit 0, two distinct clean passes, and an independent anti-theater review. All repository artifacts (`TZ.md`, `TODO.md`, `tasks/`, `scenarios/`, `docs/`, `rnd/`, `card.json`) are maintained strictly in English.

## 2026-12-25 — Platform and Gate Architecture Revision

- FR-12 scope: target release platforms are **Linux, macOS, and Windows**; Haiku, Android, MS-DOS, and Xwidgets remain out of release blockers until Blood targets exist.
- NFR-03 gate: automated `bench_gate` (`blood build --opt 3 --lto thin`, median of 5 runs) blocks closure with exit code 2 on `>= 1.0x` slowdown vs GNU Emacs 32.0.50 or RSS regression.

## 2026-12-26 — Zero-Trust Revision, Cancellation of `.el` Rewrites, and Acceptance Waves

- FR-11 revision: rewriting built-in `.el` libraries/modes (`subr`, `simple`, `Org`, `Dired`, `VC`, `Calc`) in Blood is **canceled**. Only the C core (`emacs/src/*.c`: `927 Core + 369 TUI + 220 UI = 1,516` Linux `DEFUN`s) is implemented in Blood; unmodified `emacs/lisp/` runs on top.
- Zero-Trust policy (`NFR-10`): every module must be wired as live `subr` primitives in `./artifacts/tools/bloodmacs`, verified against real oracle tests, and linked in `todo.py validate` / `todo.py audit-links`.
- Plan organized into sequential acceptance waves with blocking `RETRO` and `WAVE-EXIT` gates.

## 2026-12-28 — Honest End-to-End `bench_gate`, Sterile Core 100% Atomic Decomposition, and Fast Build Loop

- Honest subprocess `bench_gate` (`scripts/bench_gate/main.blood`): runs and prints **all 66** identical byte-compiled Elisp/CLI workloads + post-GC `VmRSS` on `./artifacts/tools/bloodmacs` vs read-only `artifacts/oracle/install/bin/emacs` (which ships with ~3,070 `.eln` native-compiled functions):
  - **Waves 1–2 (`./artifacts/tools/bench_gate`):** requires 100% checksum match, `post_gc_rss_kib <= C`, `mvp1_cold_start < 20 ms` and `< C`, `geomean <= 0.80x` (`<= 80%`) across all 66 workloads, zero regressions, and guaranteed `exit 2` on `--planted-slow`.
  - **Wave 3 (`G50` `comp.c` + `G53` `--pgo`, `./artifacts/tools/bench_gate --strict-all`):** strict `< 1.0x` on **every** individual workload (66/66).
- **Sterile Core 100% & Atomic Decomposition (Owner Directive 2026-12-28):**
  - Monolithic open tasks (`21..30`) are decomposed into atomic, single-concern tasks (`21..55`) starting with **Wave 1.5 — Sterile Core 100%** (`21..36`) to eliminate every remaining Core runtime, reader, bytecode, SQLite, EIEIO/CL, and syntax/editing parity gap before Wave 2 TUI (`37..48`) and Wave 3 UI (`49..55`).
  - All project artifacts are standardized to **English only**.
  - Build workflow adopts two-tier discipline (`NFR-08`): `blood build --dev` (`~2s` incremental) for rapid inner debugging and sequential `BLOOD_JOBS=4 BLOOD_THREADS=4 BLOOD_CPU=native nice -n 19` for `--opt 3 --lto thin` gate builds.

## 2026-12-29 — Warmed Interactive User-Scenario Judge, Allocation Budgets & Unified Display Engine

- Interactive parity gate (`FR-06`, `FR-09`, `FR-12`, `NFR-01`): batch `emacs/test/` parity alone is insufficient for live TUI (`-nw`) and Wayland PGTK GUI acceptance. All interactive releases must pass automated differential smoke suites on warmed Bloodmacs against GNU Emacs covering faces/SGR colors, `display` properties (centering and shortcut hints), `invisible` folding, overlays (`before-string`/`after-string`/`face`), `window-margins`, `menu-bar-mode`, honest buffer-local `mode-line-format`, `tty-run-terminal-initialization`, `pre-command-hook`/`post-command-hook`, Evil/leader keymaps, Vertico/Consult/Corfu search and completion, daily modes (Org, Magit, Dired, Tree-sitter, Eglot, dynamic C-module terminals), and live Wayland PGTK windows (`childframe`, fringes, mouse, clipboard, `emacsclient -c`), with calibrated `--planted-bad` non-zero failure verification.
- End-to-end runtime allocation & CLI budgets (`NFR-03`): real user CLI workflows (`cold-eval`, `el-macroexpand`, `el-bytecomp`, `doom version`, `doom doctor`, `doom sync`, `doom-boot-nw`) are measured A/B via `blood profile --bin --against --alloc` and `strace -f -e trace=execve`, requiring cold start `< 8 ms`, zero quadratic reader/equal/cache allocation churn, and strictly faster wall time than GNU Emacs 32.0.50.
- Unified display architecture (`FR-06`, `FR-12`): TTY (`-nw`) and Wayland PGTK GUI share a single property- and overlay-aware display engine and command loop in `core/` so interactive features and hooks never diverge between terminal and graphical backends.
- Role delegation contract (`NFR-10`): architecture, performance engineering, sequential release builds, and gate verification stay owned by the primary coordinator, while bounded small implementation slices and read-only diagnostic probes may be delegated to calibrated worker subagents in isolated workspaces under strict 3-axis Zero-Trust evaluation.

## 2026-12-30 — V2 Clean-Room Architectural Redesign, YAML Fitness Contracts & Vanilla Emacs Parity Reset

- **Architectural Redesign Mandate (`FR-01..12`, `NFR-01..10`):** following the full 105-file forensic audit (`artifacts/audit/baseline_b0.json`) and 5 verified Blood 0.0.22 architectural PoCs, Bloodmacs transitions to a modular 8-module architecture (`M1` Lisp Runtime, `M2` Buffer & Text, `M3` Search/Regex/Syntax, `M4` Command Loop & Minibuffer, `M5` Windows/Frames/Faces, `M6` Unified Redisplay Engine, `M7` OS/IO/Process/Timers over `std.sys.Poll`, `M8` TTY & PGTK Backends over official GTK3/Pango/Fontconfig headers) mapped 1:1 to vanilla GNU Emacs 32.0.50 (`emacs/src/*.c`).
- **Vanilla Emacs First (Zero Distribution-Specific Hacks):** every functional fix, primitive, and verification check MUST target vanilla GNU Emacs 32.0.50 semantics (`emacs -Q` / `emacs -Q -nw` / unmodified `emacs/test/`). Third-party distributions and packages (Evil, Vertico, Corfu, Magit, Org, Eglot, Doom Emacs) act solely as downstream integration validation and never dictate ad-hoc workarounds in core primitives.
- **Executable YAML Architecture & Fitness Contracts (`docs/arch/*.yaml`):** every module boundary, dependency direction, pure-layer capability restriction (`caps: []` plus static ban on `needs { Stdio/Fs/Poll }` and `extern` FFI inside pure packages), file size cap (`<= 1,500` LOC via same-namespace sibling splitting), zero-alloc hot-path `@budget`, fail-loud ban on silent stubs, and 5-axis non-compensatory Pareto ratchet against `artifacts/audit/baseline_b0.json` (`scripts/audit/measure_delta.py`) is encoded in machine-checked YAML and validated by a calibrated checker (`--planted-bad` exits non-zero).
- **Rolling-Wave Slicing (`W0 -> Re-eval & PoC Decision -> W1+`):** v1 history is preserved immutably on branch `archive/v1-pre-redesign`. Active execution uses atomic TOML v3 work items (`tasks/NN-slug.toml`) starting with Wave `W0` (hygiene, YAML contracts, fail-loud cleanup, 460/460 upstream ERT parity, live `-Q -nw` parity, and `GapSliceView` cliff elimination). Deeper structural waves (`W1+`) are sliced strictly after `W0` acceptance based on measured `measure_delta.py` + YAML violation reports and targeted PoC decisions.

## 2026-12-31 — V3 Contract-Driven Differential Audit, Three-Track Judge & Real-World UX Parity

- **Archive & Immutable Baseline:** V2 (`W0..W3`, `31/31` tasks closed, `artifacts/audit/snapshot_w3.json`) is archived immutably on branch `archive/v2-w0-w3`. `snapshot_w3.json` becomes the non-regression baseline for all V3 waves (`0` regressions on `461/461` ERT, `40/40` invariants, `0/500` diff-fuzz, `66/66` `bench_gate --strict-all`).
- **Contract-Driven Differential Reverse Engineering (`docs/audits/differential-contract-re.md`):** surface registration (`1,515/1,515 DEFUN`) and batch ERT parity leave interactive, streaming, and seam blind spots. V3 adopts a 6-step deductive audit pipeline combining *behavior-first* real-scenario tracing, deterministic *summary-first* C-source slicing (`80` active Linux C files, `321,886` LOC, `172` slices), blind parallel low-cost contract mining (`Gemini Helium (Low)`), Oracle GNU Emacs 32.0.50 self-calibration (`0%` false-positive guarantee), a 3-track differential judge (Track 1 `--batch` semantics, Track 2 PTY streaming without `sleep-for` flush masking + load timing, Track 3 interactive `80x24` VT100 PTY screen + keystroke + cursor parity), and explicit `Evidence v2` per-file blind-spot accounting (`covered_batch / covered_pty / uncovered`).
- **Real-World UX & Responsiveness Mandate (`FR-05`, `FR-06`, `FR-09`, `NFR-01`, `NFR-03`):** V3 prioritizes live failing user workflows first — incremental unbuffered `--batch` PTY output and fast `posix_spawn` + `poll()` `call-process` (`bdoom sync`), full interactive minibuffer/overlay/completion parity (Vertico), and fast, interruptible folding/invisibility (`z m` + `C-g`) — fixing every root cause cleanly for vanilla GNU Emacs 32.0.50 first.
- **V3 Rolling Wave Frame (`A0..A3`):**
  - **Wave `A0` (active):** 3 behavior-first live pain stands, permanent 3-track audit engine, immediate confirmed fixes (`bdoom sync` streaming + `call-process` + `getenv-internal` + minibuffer overlay cursor), and Wave-0 parallel Helium fleet (`14` hot files, `111,237` LOC, `52` batch/stream + `14` PTY slices) producing the verified Wave-0 root-cause defect ledger.
  - **Wave `A1` (sliced at `WAVE-EXIT A0`):** whole-class fixes for all confirmed Wave-0 root causes (including real Vertico and `z m`), graduation of Wave-0 probes into the permanent regression shield, and live acceptance on all 3 user stands.
  - **Wave `A2` (sliced at `WAVE-EXIT A1`):** Wave-1 Helium fleet (`+22` remaining interactive/editor/OS files = `45` slices, reaching `36/80` files) and whole-class defect closure.
  - **Wave `A3` (sliced at `WAVE-EXIT A2`):** Wave-2 Helium fleet (`+44` remaining Linux-core files = `75` slices, reaching `80/80` = `100%` of active Linux GNU Emacs 32.0.50 C core), full differential closure, and post-parity off-main-thread architecture evaluation beyond GNU Emacs's single-thread ceiling.
