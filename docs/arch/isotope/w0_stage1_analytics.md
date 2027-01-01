# Wave W0 Stage 1 — Analytics: Problem Discovery, Real Denominators & Research Agenda

## 1. Verified Baseline Denominators (Pinned GNU Emacs 32.0.50)
All measurements below were extracted directly from disk artifacts and live queries against `artifacts/oracle/install/bin/emacs` (`GNU Emacs 32.0.50`, unstripped ELF with DWARF `debug_info`, `--without-x`, `MODULES`, `THREADS`, `SQLITE3`, `TREE_SITTER`, `GNUTLS`, `DBUS`, `INOTIFY`, `LIBXML2`, `NATIVE_COMP`, `SECCOMP`, `SOUND`, `ZLIB`, `GMP`, `LCMS2`, plus `emacsclient`):

| Dimension | Measured Numerator | True Denominator | Current Gap / Observation |
|---|---:|---:|---|
| Active Linux C-files (`emacs/src/*.c`) | 80 (V3 passports) | 97 (80 + 17 omitted) | 17 active Linux C-files (`9,169` LOC, `10` DEFUNs incl. `macros.c`, `gfilenotify.c`, `region-cache.c`, `scroll.c`, `sort.c`, `systhread.c`, `dynlib.c`, `bignum.c`) were excluded from V3 passports |
| Active Linux C-primitives (`DEFUN`) | 1,412 live `--without-x` | 1,526 total Linux (1,516 V3 + 10 omitted) | ~114 GUI-only Linux DEFUNs require a future dedicated pinned 32.0.50 PGTK oracle (never system Emacs 31.1) |
| Live C-primitives watched by `xray_probe.el` | 26 | 1,412 live C-primitives | **98.2% (1,386) of live C-primitives are completely unwatched** in current ops traces |
| Live `subrp` breakdown in `-Q --batch` | 1,412 C-primitives | 5,318 total `subrp` | Remaining 3,906 are native-compiled `.eln` Elisp functions (`subr-primitive-p` cleanly separates them) |
| Validated E2E X-ray scenarios | 33 | 34 authored (`w4_03` FAIL) | 165 steps, 705 unique features, 100% `--batch` only |
| Working Doom Emacs packages in E2E | 155 | 305 working (311 built) | **150/305 (49.2%) completely uncovered**; loaded-vs-exercised distinction currently unmeasured |
| Non-batch & negative contours in X-ray corpus | 0 | 4 required | Interactive 80x24 PTY, `--daemon`+`emacsclient`, compiled `.so` C-ABI v32 + threads, negative/durability paths all missing from `e2e_xray_out/` |
| Untapped upstream test corpora on disk | 0 mined | 498 `emacs/test/*-tests.el` + 1,277 files in 164/303 `straight/repos` | High-value source of real workflows and rare semantic invariants currently unused |

## 2. Verified Host Tooling Constraints
- **Available on host:** `gcc`, `clang`, `gcov`, `llvm-cov`, `nm`, `objdump`, `readelf`, `strace`, `gdb`, `tmux`, `xvfb-run`, `blood 0.0.22`.
- **Unavailable on host:** `perf`, `ltrace`, `bpftrace`, `uftrace`, `ctags`, `cscope`.
- **Key structural discovery:** `artifacts/oracle/install/bin/emacs-32.0.50` is **not stripped** and contains full DWARF `debug_info` (`10,706` symbols, `2,198` `F*` C functions, `1,412` `S*` subr structs), and `emacs/configure` is present read-only on disk. Stage 2 research can therefore rigorously compare pure-Elisp tracing, static+dynamic binary/DWARF inspection, and out-of-tree instrumented coverage builds (`gcov`/`llvm-cov`) without assuming unavailable tools like `perf` or `bpftrace`.

## 3. Isolated Blind-Spot Classes (`BS-01..BS-07`)
1. **`BS-01` C-Primitive Execution Blindness:** `xray_probe.el` only advises 26 hardcoded functions; dynamic hit rate across the remaining 1,386 live C-primitives is unknown.
2. **`BS-02` Bytecode-Opcode & C-to-C Call Blindness:** Hot primitives compiled to dedicated opcodes (`car`, `cdr`, `cons`, `point`, `goto-char`, `insert`, `concat`, `aref`, `aset`) or invoked C-to-C (`Ffuncall`, hooks, redisplay, C-ABI callbacks) bypass naive Elisp `advice-add` and naive bytecode symbol scans.
3. **`BS-03` Loaded-vs-Exercised Package Illusion:** Counting `features` hits transitive `require` loads without proving any interactive command or real package workflow ran.
4. **`BS-04` Zero Non-Batch Execution Contours:** All 33 validated traces ran in `--batch`; interactive PTY, `--daemon`+`emacsclient`, compiled `.so` C-ABI v32 + threads, and negative/durability paths are absent.
5. **`BS-05` Rare 1% Emacs Semantic Escape Paths & Negative Durability:** Raw non-UTF-8 bytes, narrowing + marker insertion-type, re-entrant `after-change-functions`, `file-name-handler-alist`, dynamic binding + `C-g`, read-only FS, SIGKILL subprocess, corrupt `.elc`, and recursion/specpdl overflow are not tracked at branch/invariant level.
6. **`BS-06` Dropped Cross-Cutting Layers & 17 Omitted Linux C-Files:** Prior 6-module drafts missed Input/Command-Loop/Keymaps, Coding/Mule/CharTables, Native Codecs, Threads/Timers, Observability, and 17 active Linux C-files (`macros.c`, `gfilenotify.c`, `region-cache.c`, `scroll.c`, `sort.c`, `systhread.c`, `dynlib.c`, `bignum.c`, etc.).
7. **`BS-07` Broken Scenario & GUI Oracle Boundary:** `w4_03` fails on step 4; canonical oracle is `--without-x` so GUI-only DEFUNs must be tracked honestly rather than faked or mixed with system Emacs 31.1.

## 4. Stage 2 Research Agenda (Zero Pre-Selected Solutions)
- **Track A (`Task 02` — Blind-Spot Discovery Research):** Answer `RQ-A1..RQ-A5` (C-level coverage/instrumentation vs Elisp tracing vs upstream test/NEWS mining vs fault-injection/multi-contour matrices + Stage 4 Planted Blind-Spot Benchmark design).
- **Track B (`Task 03` — Bottom-Up Decomposition Research):** Answer `RQ-B1..RQ-B4` (static C call-graph & shared-state clustering vs dynamic E2E co-occurrence vs domain-data-authority partitioning for all `1,526` DEFUNs / `97` active Linux C-files with `0` orphans and explicit cross-cutting layers).
- **Mandatory Blocking Gate (`Task 04` — Adversarial Research Critique & Breakdown):** Subject EVERY method from Tracks A and B to a 5-point stress test (false negatives, false positives/theater, verified host feasibility, side-effect risk, meta-blind-spot hunt) before Stage 3 Solution Design.
