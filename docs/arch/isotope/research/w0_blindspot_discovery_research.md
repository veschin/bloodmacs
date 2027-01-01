# W0 Stage 2a — Research Track A: Systematic Blind-Spot Discovery in GNU Emacs 32.0.50 & Packages

- **Stage:** W0 Stage 2a (`Task 02`, read-only research)
- **Date:** 2027-01-02
- **Scope:** Answer Track A research questions `RQ-A1..RQ-A5` from [`w0_stage1_analytics.yaml`](file:///home/veschin/work/bloodmacs/docs/arch/isotope/w0_stage1_analytics.yaml)
- **Handoff Target:** Blocking adversarial critique in `Task 04` (no single winner is pre-selected here)
- **Oracle Boundary:** Read-only pinned GNU Emacs `32.0.50` at `artifacts/oracle/install/bin/emacs-32.0.50` (`--without-x`; system `/usr/bin/emacs` is `31.1` and MUST NEVER be used as a 32.0.50 oracle)

---

## 1. Verified Host & Oracle Facts (Ground Truth)

All statements below were measured directly on this Linux host via read-only inspection commands before evaluating any method:

| Property | Verified Value | Measurement / Source |
|---|---|---|
| Oracle ELF binary | `20M`, ELF64 PIE x86-64, **not stripped**, full DWARF `debug_info` | `file`, `ls -lh`, `readelf -S` on `artifacts/oracle/install/bin/emacs-32.0.50` |
| Oracle configure options | `--prefix=.../artifacts/oracle/install --with-x=no --without-compress-install` | `(princ system-configuration-options)` |
| Oracle compiled features | `ACL DBUS GMP GNUTLS GPM LCMS2 LIBSYSTEMD LIBXML2 MODULES NATIVE_COMP NOTIFY INOTIFY PDUMPER SECCOMP SOUND SQLITE3 THREADS TREE_SITTER XIM ZLIB` | `(princ system-configuration-features)` |
| Oracle `.pdmp` dump | `17M` (`emacs-*.pdmp`) | `ls -lh artifacts/oracle/install/libexec/.../*.pdmp` |
| Oracle `.eln` files installed | `174` under `artifacts/oracle/install` | `find artifacts/oracle/install -name '*.eln' \| wc -l` |
| Oracle `F*` C functions (`.symtab`) | `2,198` (`787` local `t`, `784` `F*.cold` split blocks) | `nm` |
| Oracle `F*` symbols in `.dynsym` | **`0`** (only **`6`** `T/D` symbols total: `error`, `re_compile_pattern`, `re_match_2`, `re_search`, `re_search_2`, `re_set_registers`) | `nm -D` |
| Oracle `S*` `Lisp_Subr` structs | **`1,412`**, ALL in writable **`.data`** (`d`), not `.rodata` | `nm` + `readelf -S` |
| Live `subr-primitive-p` symbols | **`1,412`** (`21` `special-form-p`, **`83`** `byte-opcode`, **`109`** `byte-compile` incl. all 83 `byte-opcode` + `26` custom emitters) | `-Q --batch` after `(require 'bytecomp)` |
| Native-comp subr trampolines | Enabled (`native-comp-enable-subr-trampolines = t`); `82` `subr--trampoline-*.eln` cached under `~/.config/emacs/eln-cache/32.0.50-abc02232/` | `-Q --batch` + `ls` |
| `bytecode.c` / `bytecomp.el` | `169` `CASE (B...)` handlers, `63` distinct `F*(` calls inside `emacs/src/bytecode.c`, `262` `byte-defop` entries | `grep` |
| `emacs/src/` build state | `0` `.o` files; `152` `*.c` files; `VPATH = $(srcdir)` in `emacs/src/Makefile.in:35` | `ls`, `grep` |
| `emacs-module.h` | `artifacts/oracle/install/include/emacs-module.h` (`49,460` B, `typedef struct emacs_env_32 emacs_env;` at line 72, `struct emacs_env_32` at line 1291) | `ls -la`, `grep` |
| Installed corpora | `1,679` `emacs/lisp/*.el`; `498` `*-tests.el` (`500` incl. `*-test.el`, `709` total `.el`, `25M`) in `emacs/test/`; `976`-line `emacs/etc/NEWS` + `NEWS.1-17..NEWS.31`; `303` repos in `straight/repos/` (`162–164` with tests, `1,243–1,277` files depending on filter); `build-32.0.50` has `1,816` `.el` / `1,412` `.elc` | `find`, `wc`, python scan |
| Disk / CPU / `ptrace` | `16` cores, `233G` free on `/home`, `14G` tmpfs `/tmp`, `yama/ptrace_scope = 1` | `nproc`, `df -h`, `/proc/sys/kernel/yama/ptrace_scope` |
| Available tools | `gcc 16.2.1` (`--coverage` smoke PASS), `clang 23.1.7`, `gcov 16.2.1`, `llvm-cov` + `llvm-profdata` (`LLVM 23.1.7`), `gdb 18.1` (Python `3.14.10`), `strace 7.4`, `nm`, `objdump`, `readelf`, `tmux`, `xvfb-run`, `blood 0.0.22` | `--version`, smoke run |
| Unavailable tools | `perf`, `ltrace`, `bpftrace`, `uftrace`, `ctags`, `cscope`, `gcovr`, `lcov` | `which` |

### Key Verified Discovery Affecting Existing Telemetry (`xray_probe.el`)

Inspecting `scripts/e2e_xray/xray_probe.el` alongside `bytecomp.el` exposes **two immediate defects** in the current 26-op probe:

1. **98.2% unwatched:** `xray_probe.el` attaches `advice-add` to exactly `26` symbols (`require`, `load`, `call-process`, `start-process`, `insert-file-contents`, `write-region`, `expand-file-name`, `file-exists-p`, `file-attributes`, `insert`, `delete-region`, `replace-match`, `re-search-forward`, `re-search-backward`, `looking-at`, `string-match`, `parse-partial-sexp`, `put-text-property`, `add-text-properties`, `get-text-property`, `next-single-property-change`, `make-overlay`, `overlay-put`, `overlays-in`, `set-marker`, `narrow-to-region`), leaving `1,386 / 1,412` live C-primitives blind.
2. **Bytecode bypass on its own watched ops:** `4` of those `26` watched ops (`insert`, `delete-region`, `set-marker`, `narrow-to-region`) are in the verified `83`-symbol `byte-opcode` set. Byte-compiled `.elc` and native-compiled `.eln` code emit dedicated opcodes (`Binsert`, `Bdelete_region`, `Bset_marker`, `Bnarrow_to_region`) that bypass Elisp function-cell `advice-add` completely unless invoked dynamically via `funcall`/`apply`.

### Empirical Crash Proof: `advice-add` on Core Primitives Segfaults `NATIVE_COMP` Emacs 32.0.50

Running `(advice-add 'list :before (lambda (&rest _) nil) '((name . test-adv)))` followed by `advice-remove` on `artifacts/oracle/install/bin/emacs -Q --batch` produced:

```text
Warning (emacs): Redefining ‘null’ might break native compilation of trampolines.
Fatal error 11: Segmentation fault
...
/home/veschin/.config/emacs/eln-cache/32.0.50-abc02232/subr--trampoline-6c697374_list_0.eln(F2d2d616e6f6e796d6f75732d6c616d626461___anonymous_lambda_0+0xe)
/home/veschin/.config/emacs/eln-cache/32.0.50-abc02232/subr--trampoline-6c697374_list_0.eln(F2d2d616e6f6e796d6f75732d6c616d626461___anonymous_lambda_0+0x25)
[infinite recursion -> stack overflow SIGSEGV]
```

Any naive method proposing "just `advice-add` all `1,412` `subr-primitive-p` symbols" is therefore **empirically broken** on this exact Emacs 32.0.50 `NATIVE_COMP` build.

---

## 2. Candidate Discovery Method Families (Answers to `RQ-A1..RQ-A4`)

Seven genuinely distinct method families are evaluated below. No single family solves all blind spots (`BS-01..BS-07`); each is documented with its exact mechanism, verified host feasibility, cost, signal, and explicit **Failure Modes** for `Task 04`.

### M1 — Out-of-Tree Instrumented Coverage Build (`gcov` / `llvm-cov`) [`RQ-A1`]

- **Mechanism:** Configure and compile a separate, disposable **out-of-tree** build directory (e.g., `/tmp/emacs32-cov` or `artifacts/oracle-cov/`, never mutating `emacs/` or `artifacts/oracle/`) using `emacs/configure` (`VPATH = $(srcdir)` verified in `emacs/src/Makefile.in:35`) with coverage instrumentation flags:
  - **GCC `gcov` path:** `../emacs/configure --with-x=no --without-compress-install --with-native-compilation=no CFLAGS='-O0 -g --coverage' LDFLAGS='--coverage'` (or `-O1 --coverage` if `-O0` bootstrap is too slow; exact flags must be verified during PoC because GCC `--coverage` works at both `-O0` and `-O2`, though `-O2` skews line attribution).
  - **Clang `llvm-cov` path:** `CC=clang ../emacs/configure --with-x=no --without-compress-install --with-native-compilation=no CFLAGS='-O1 -g -fprofile-instr-generate -fcoverage-mapping' LDFLAGS='-fprofile-instr-generate -fcoverage-mapping'` followed by `llvm-profdata merge` and `llvm-cov export -format=text`.
  - Use `GCOV_PREFIX=<scenario_dir> GCOV_PREFIX_STRIP=...` (GCC) or `LLVM_PROFILE_FILE=<scenario_dir>/%p.profraw` (Clang) so every E2E scenario writes an **isolated** per-scenario execution trace covering **every C line, branch, C-to-C call, `F*` entry, `CASE (B...)` bytecode opcode handler, and error escape path** in `emacs/src/*.c`.
  - Because `gcovr` and `lcov` are absent, post-processing uses `gcov --json-format` (or `gcov -b -c` / `llvm-cov export`) parsed by stdlib Python.
- **Host Feasibility:** **High (verified prerequisites).** `emacs/` is `2.0G` with `0` `.o` files; `gcc 16.2.1 --coverage` smoke test generated `.gcno` + `.gcda` cleanly; `clang 23.1.7`, `llvm-cov`, and `llvm-profdata` are installed; `233G` disk free on `/home` (`14G` tmpfs on `/tmp`).
- **Expected Cost (Estimates — NOT yet measured on Emacs):** Full out-of-tree Emacs build (single-threaded, `nice -n 19`) ~4–12 min depending on `-O0`/`-O1` and disabling `NATIVE_COMP`; build tree ~600 MB–1.2 GB; runtime overhead ~1.5x–3x slower than uninstrumented oracle; `.gcda` dump per scenario ~1–5 MB (or small `.profraw`). Must run **separately** from timing benchmarks (`XRAY_MODE=clean` stays untouched).
- **Signal Produced:**
  - Exact line & branch hit counts for all `97` active Linux C-files (`331,055` LOC), including the `17` omitted files (`macros.c`, `gfilenotify.c`, `region-cache.c`, `scroll.c`, `sort.c`, `systhread.c`, `dynlib.c`, `bignum.c`).
  - True dynamic hit counts for **every** `CASE (B...)` bytecode opcode (even inlined `Bcar` and `Bpoint`!) and **every** C-to-C helper (`internal_lisp_condition_case`, `signal_after_change`, `find_file_name_handler`).
  - Per-branch cold-path gap map (`BS-05`): directly identifies which error/escape branches inside `Fread`, `Finsert`, `Fwrite_region`, `Fcall_process`, and `Fbyte_code` have `0` hits across all 33 scenarios.
- **Critical Bootstrap Detail:** Uninstrumented `temacs` vs instrumented `pdumper`: during `make`, Emacs runs `temacs` to dump `emacs.pdmp` — if `GCOV_PREFIX` is not cleared or `.gcda` files are not purged after build, **bootstrap/loadup hits contaminate scenario 0**! Also, **disabling `NATIVE_COMP`** changes execution routing from `.eln` machine code back to `bytecode.c` / `Ffuncall`, which must be modeled explicitly rather than hidden.

#### Failure Modes (M1)
- **False negatives:** Compiling with `--with-native-compilation=no` leaves `comp.c` and native-compiled `.eln` trampoline/dispatch paths at `0%` hit even when production Oracle executes them. Similarly, `--with-x=no` leaves all `~114` GUI-only DEFUNs and PGTK/Cairo display code unmeasurable.
- **False positives / theater risk:** Hitting line 1 of `F*` or a C helper during `emacs.pdmp` loadup / `--batch` startup (`get_minibuffer`, `normal-top-level`) produces inflated primitive-hit numerators unless **delta-baseline subtraction** (run empty `--eval 'nil'` under identical flags and subtract) or per-scenario reset (`__gcov_reset` / `__gcov_dump` via an injected `emacs-module` C helper or `SIGUSR1` handler) is enforced. Line coverage also overstates semantic coverage when a `switch`/condition branch is exercised only on the happy path.
- **Contamination & overhead:** Coverage counters inflate wall time, memory footprint, and CPU cache pressure; timing/alloc telemetry (`cost`, `allocations`) from an instrumented build is invalid. `atexit()` `.gcda` flushing is **lost on `SIGKILL` / `_exit()` / hard crash**, creating blind spots specifically on crash and durability scenarios!
- **Host feasibility traps:** Out-of-tree `emacs/configure` may fail if `emacs/` lacks generated `autogen.sh` artifacts or expects `emacs-module.h.in` (not found at that exact path in `emacs/src/` — must check exact build recipe used for `artifacts/oracle/` before relying on it). Building under `nice -n 19 JOBS=1` adds several minutes of one-time setup, and parallel scenario writes to the **same** `.gcda` paths corrupt counters (strict sequential per-scenario `GCOV_PREFIX` required). `gcov` lacks `gcovr`/`lcov` on host, so tooling must parse raw `gcov --json-format` or `llvm-cov export` JSON.

---

### M2 — Unstripped ELF / DWARF `gdb` Python & `.data` `S*` Subr-Table Hit-Counting on Existing Oracle [`RQ-A1`]

- **Mechanism (3 distinct sub-mechanisms on `artifacts/oracle/install/bin/emacs-32.0.50`):**
  1. **`LD_PRELOAD` interposition on `F*` symbols — VERIFIED DEAD:** `nm -D artifacts/oracle/install/bin/emacs-32.0.50` proves **`0`** `F*` symbols are exported in `.dynsym` (only `6` exported symbols total: `error` and 5 `re_*` functions). Internal calls go directly via PC-relative `call` instructions. `LD_PRELOAD` **cannot** intercept `F*` primitives on the existing oracle binary.
  2. **`gdb` Python 3.14 batch breakpoints on `F*` / `bytecode.c` lines:** `gdb 18.1` runs under `yama/ptrace_scope = 1` when launching the oracle as its child. Verified live: `b Fsqlite_open` resolved to `sqlite.c:288`; `b Fcar` resolved to **3 locations** (main + cold/clone splits) and captured full backtraces. A GDB Python script can install silent breakpoints (`Breakpoint.silent = True`, incrementing a dict and returning `False` from `stop()`) on all `2,198` `F*` entries — or better, set breakpoints **only** when entering the measured step (via a breakpoint/marker call) to exclude startup noise.
  3. **In-process `.data` `S*` `Lisp_Subr` pointer patching (via `emacs-module.h` v32 `.so` or `gdb`):** All **`1,412`** `S*` structs (`struct Lisp_Subr` in `emacs/src/lisp.h:2184-2201`) sit in writable **`.data`** (`d 1412`), holding a C function pointer union (`a0..a8`, `aUNEVALLED`, `aMANY`). An in-process C module (or GDB init) can wrap each `subr->function` slot in a tiny assembly/C counting trampoline that increments a `uint64_t hits[1412]` array and tail-calls the original `F*` address, then dumps the array at scenario end — **zero `advice-add` Elisp mutation, zero `subr--trampoline-*.eln` recursion crash, near-zero overhead for Lisp-dispatched calls!**
- **Host Feasibility:** **Mixed (verified).**
  - `LD_PRELOAD` for `F*`: **INFEASIBLE** (`0` `.dynsym` `F*` exports).
  - `gdb` Python 3.14: **FEASIBLE** (verified live; no sudo needed under `ptrace_scope = 1` for child processes).
  - `.data` `S*` patching: **TECHNICALLY FEASIBLE** in `.data`, **not yet prototyped** (requires verifying `pdumper` does not copy `struct Lisp_Subr` into immutable/separate heap pages and requires `x86-64` ABI-exact trampolines for `a0..a8`, `aUNEVALLED`, `aMANY`).
- **Expected Cost:**
  - `gdb` with `1,412`–`2,198` software breakpoints (`int3`): **severe** on hot primitives (`Fcar`, `Fcons`, `Ffuncall`) — every hit traps kernel <-> GDB via `ptrace` (~10–30 µs/trap estimate), turning a `0.1 s` scenario with 1M `Fcons` calls into **10–30+ seconds**! Viable only for **cold/rare** primitives (once hit, call `bp.enabled = False` **hit-once latching** — after first hit, zero further trap overhead!).
  - `.data` `S*` trampolines: nanoseconds per call (<5% overhead estimate), plus a small compiled C/asm `.so` helper.
- **Signal Produced:**
  - **Hit-once GDB breakpoints** give exact **boolean reachability** (`0` vs `>=1` hit) for all `2,198` `F*` functions **on the exact uninstrumented production oracle binary** (including `NATIVE_COMP`, `MODULES`, `THREADS`, `.pdmp`), distinguishing startup hits from step hits!
  - **`.data` `S*` trampolines** count Lisp-dispatched calls cleanly (including all `21` special forms? Only when interpreted; compiled special forms bypass `S*`!) without altering Elisp symbol function cells or triggering `subr-trampoline` crashes.

#### Failure Modes (M2)
- **False negatives:**
  - `LD_PRELOAD` yields **100% false negatives** on `F*` primitives (0 exported symbols).
  - `.data` `S*` patching **completely misses**: (a) direct C-to-C calls (`Fgoto_char(...)`, `Finsert(...)`, `Fcons(...)` inside `bytecode.c` and C internals — `63` `F*(` sites in `bytecode.c` alone), (b) **inlined bytecode opcodes** that never call `F*` at all (`Bcar` line 658 uses `XCAR`, `Bpoint` line 1412 uses `PT`), and (c) native-compiled `.eln` direct C/trampoline calls or inlined primitives!
  - Even `gdb` breakpoints on `F*` **miss inlined C helpers and `Bcar`/`Bpoint`** (`bytecode.c` never jumps to `Fcar` or `Fpoint`), and `-O2` GCC optimization folds/inlines some `F*` calls and splits `784` `F*.cold` blocks (so a breakpoint on `Ffoo` must bind all GDB locations).
- **False positives / theater risk:** Startup hits trigger breakpoints inside `make_frame`/`get_minibuffer` (`Fcar` fired in `minibuf.c:1055` during our tiny `(car '(1 2))` probe before user code even ran!). Counting hits without step-window gating inflates coverage with loadup noise.
- **Contamination & overhead:** Unlatched GDB breakpoints on hot functions stall interactive PTY timings and timeout subprocess/daemon workflows. `gdb` alters signal delivery (`SIGQUIT`, `SIGPIPE`, `SIGINT`/`C-g`, `SIGKILL`) and thread scheduling unless explicitly configured (`handle ... nostop noprint pass`). Modifying `.data` `S*` structs with a buggy trampoline risks corrupting GC/vector headers or violating `pdumper` assumptions on `S*` identity comparisons (`EQ(sym, ...)` or `SUBR_P`).
- **Host feasibility traps:** `yama/ptrace_scope = 1` prevents attaching GDB to an already-running `--daemon` spawned outside GDB (daemon must be launched **under** GDB or with a child-tracing wrapper). `perf`, `ltrace`, `bpftrace`, and `uftrace` are all **absent** on this host, so hardware-assisted low-overhead branch/call tracing is unavailable.

---

### M3 — Elisp-Level Instrumentation: `advice-add`, Bytecode Disassembly & Built-in Profilers [`RQ-A1`]

- **Mechanism (3 distinct sub-techniques inside Elisp):**
  1. **Selective `advice-add`:** Attach `:before` counters only to a **safe allowlist** of non-special-form, non-trampoline-recursive C-primitives — explicitly **excluding** the `21` special forms (`and`, `catch`, `cond`, `condition-case`, `defconst`, `defvar`, `function`, `if`, `interactive`, `let`, `let*`, `or`, `prog1`, `progn`, `quote`, `save-current-buffer`, `save-excursion`, `save-restriction`, `setq`, `unwind-protect`, `while`) and core bootstrap primitives (`list`, `null`, `car`, `cdr`, `cons`, `eq`, etc.) that crash `subr--trampoline-*.eln` under `NATIVE_COMP`.
  2. **Bytecode vector & constant-pool static inspection (`.elc` / `byte-code-function-p` / `disassemble`):** Every compiled `.elc` function is a vector whose slot 1 is the raw opcode byte string and slot 2 is the constants vector (symbols called via `Bcall`). Parsing **actual loaded/executed** byte-code vectors extracts: (a) which of the `83` `byte-opcode` primitives are emitted, and (b) which `F*` symbols appear in constant pools. (Note: `disassemble` in `emacs/lisp/emacs-lisp/disass.el` decodes opcodes cleanly, and raw byte-string scanning in Python/Elisp is 100x faster.)
  3. **Built-in sampling/tracing libraries:**
     - `profiler.el` (`profiler-cpu-log`, `profiler-memory-log`): already used by `xray_probe.el`; default `profiler-sampling-interval = 1000000` ns (**1 ms**!). Only sees **heavy** Lisp/C frames caught by the 1 ms SIGPROF timer (and allocation-heavy frames for memory log).
     - `elp.el` (Emacs Lisp Profiler): wraps symbol function cells just like `advice-add` — hits the same `NATIVE_COMP` trampoline and bytecode-bypass traps.
     - `trace.el` (`trace-function`): slow, writes formatted trace buffers, unsuited for bulk primitive tracking.
- **Host Feasibility:** **High for bytecode scanning + `profiler.el`; BROKEN for blanket `advice-add` / `elp`.** Verified directly: `advice-add` on `list` segfaults Emacs 32.0.50 in `subr--trampoline-*.eln`, and `83` `byte-opcode` + `26` `byte-compile`-only C-primitives (`109` total) bypass normal symbol dispatch when compiled.
- **Expected Cost:** Bytecode static scan of `1,412` `.elc` files in `build-32.0.50` + `emacs/lisp/` takes ~1–3 s in Python; `profiler.el` adds minor sampling overhead (already live in `XRAY_MODE=profile`); selective `advice-add` adds Lisp-call overhead on every advised primitive.
- **Signal Produced:**
  - Static bytecode scanning reveals **which** of the `83` `byte-opcode` primitives and `1,329` remaining C-primitives are **statically reachable** inside compiled Doom and Emacs Lisp code (even when `advice-add` cannot see them).
  - `profiler.el` gives root-to-leaf CPU/memory call-stacks identifying *where* time and bytes go (already powering `GLOBAL_ARCHITECTURE_ATLAS.json`), complementing binary hit-counts.
  - Selective `advice-add` remains useful only for **rich argument/payload capture** on high-level I/O/subprocess/regex boundaries (e.g., exact `git` subcommands, exact regex strings, `parse-partial-sexp` spans).

#### Failure Modes (M3)
- **False negatives:**
  - `advice-add` / `elp` **blindly miss** all `83` `byte-opcode` primitives when called from `.elc`/`.eln`, all `26` `byte-compile`-only special forms/emitters, all C-to-C internal calls (`redisplay`, `Ffuncall`, `signal_after_change`), and any primitive skipped to avoid `subr--trampoline-*.eln` crashes.
  - `profiler.el` at `1 ms` sampling (`profiler-sampling-interval = 1000000`) **completely misses** rare, fast, or cold primitives (<1 ms total runtime) — precisely where the 1% semantic edge cases live!
  - Static bytecode scanning misses dynamically constructed calls (`(funcall (intern ...) ...)`), `eval`, `command-execute` keymaps, C-to-C calls, and `.eln`-only functions without `.elc` source (`1,816` `.el` vs `1,412` `.elc` in `build-32.0.50`).
- **False positives / theater risk:** Static bytecode scanning conflates **dead code present in a loaded `.elc` file** (e.g., rarely used commands or platform branches) with **dynamically executed behavior** — claiming "X/1,412 primitives covered" from constant pools is textbook theater.
- **Contamination & overhead:** Blanket `advice-add` **segfaults** Emacs 32.0.50 via infinite recursion in `subr--trampoline-*.eln`. Advising even non-crashing hot ops (e.g., `expand-file-name`, `get-text-property`, `re-search-forward`) massively perturbs allocations and GC unless isolated to a dedicated `ops` pass (and `xray--in-probe` re-entrancy guards are fragile if any advised primitive executes inside the guard before binding).
- **Host feasibility traps:** `native-comp-enable-subr-trampolines` is `t` and `82` trampolines are already pre-cached in `~/.config/emacs/eln-cache/`. Even setting `native-comp-jit-compilation` to `nil` does not undo pre-dumped/pre-cached trampolines.

---

### M4 — Package Execution vs Transitive `require`-Only Detection [`RQ-A2`]

- **Mechanism:** Replace `(featurep pkg)` / `features`-list presence counting (which currently claims `155/305` Doom packages "covered") with a **4-tier activation ledger** across all `305` working Doom packages (`build-32.0.50`: `1,816` `.el`, `1,412` `.elc`, `1,438`-edge dependency graph in `doom_311_audit.yaml`) and `1,679` `emacs/lisp/*.el` files:
  - **Tier 0 — Absent:** Package file never loaded.
  - **Tier 1 — Transitive Load Only:** File entered `load-history` / `features` solely via `require`/`autoload`, with `0` package-defined functions invoked outside top-level `(load ...)` initialization.
  - **Tier 2 — Programmatic API Exercised:** ≥1 non-top-level `defun`/`defmethod`/compiled function whose defining file belongs to `pkg` (`load-history` maps every `defun` symbol back to its exact `.el`/`.elc` file!) executed after scenario setup.
  - **Tier 3 — Interactive Command / Mode / Hook Exercised:** ≥1 `commandp` interactive command, major/minor mode activation, or registered hook callback owned by `pkg` ran in an E2E step (`post-command-hook` / `pre-command-hook` / `command-execute` / `load-history` reverse index).
  - **Implementation options (competing candidates for Stage 4):**
    - *M4a — Load-history + `call-interactively` / `advice-add` on package-owned `defun`s:* Safe relative to M3 because package `defun`s are Elisp/`.eln` functions, **not** C-primitive trampolines! (Still guard against advising autoload stubs or macro functions.)
    - *M4b — Sampled call-stack attribution:* Join `profiler-cpu-log` / `profiler-memory-log` frames against the `load-history` symbol→file→package map (zero function-wrapping mutation, low overhead, misses fast commands).
    - *M4c — Instrumented bytecode/interpreter trace (or GDB frame PC→`.eln` mapping):* Zero Elisp mutation; requires either M1 (`emacs/src/eval.c` `funcall_lambda` logging `SYMBOL_NAME`!) or debug-info lookup of `.eln` addresses.
- **Host Feasibility:** **High.** `load-history` is built into Emacs 32.0.50 and works across all `305` working Doom packages and `1,679` `emacs/lisp/` files without modifying package trees. Note `4` Doom packages fail batch load (`vterm`, `aidermacs`, `mu4e-compat`, `company-coq`) and `2` are asset-only — these `6` must stay explicitly partitioned in the denominator (`305` working vs `311` built).
- **Expected Cost:** Building the `load-history` → package index takes `< 200 ms` per scenario; wrapping only **package-defined non-macro `defun`s** (or hook-based logging in `eval.c` under M1) scales cleanly across a 33–100+ scenario suite.
- **Signal Produced:** Directly kills the `BS-03` loaded-vs-exercised illusion — turns `"155/305 packages in features"` into an honest funnel: `Absent / Tier-1 Load-Only / Tier-2 API / Tier-3 Interactive` per Doom package AND per `emacs/lisp/` library!

#### Failure Modes (M4)
- **False negatives:** `M4b` (`profiler.el` sampling) misses fast (<1 ms) interactive commands and one-shot keymap invocations. `M4a` misses **inlined `defsubst` / `cl-defsubst` / macro-expanded** helpers and **anonymous lambdas** stored in hooks, timers, or keymaps (whose `load-history` symbol is absent, though `cl-generic` methods and named callbacks work). Autoload stubs replaced on first call drop naive pre-load advice unless re-applied on `after-load-functions`.
- **False positives / theater risk:** Top-level `(defcustom ...)`, `(add-hook ...)`, and `(require ...)` evaluation during package load must NOT count as Tier 2/3 execution. Calling a trivial predicate (`evil-normal-state-p` or `magit-toplevel`) once during another package's hook must not inflate a package to "workflow covered" — distinguish **trivial getter** vs **interactive command / workflow mutation**.
- **Contamination & overhead:** Wrapping thousands of Doom `defun`s via `advice-add` breaks `eq` identity tests (`(eq (symbol-function 'foo) saved-fn)`), breaks `interactive-form` checks if mis-wrapped, and can double load time or break `byte-compile` / `native-comp` assumptions in packages that inspect `symbol-function` or `advice-member-p` (e.g., `doom`, `straight`, `evil`, `smartparens`). Also, `4` packages requiring external/TTY deps (`vterm`, etc.) remain blind unless tested under M6 contours or explicit mocks-free setup.
- **Host feasibility traps:** Doom's `build-32.0.50` mixes `.el` (`1,816`) and `.elc` (`1,412`), and user `.eln` cache holds native-compiled files. `load-history` records `.elc` / `.el` paths reliably, whereas `.eln` filenames strip directory hierarchy unless mapped via `comp-eln-to-el` / `load-history` correlation.

---

### M5 — Upstream Specification & Corpus Mining (`emacs/test/`, `NEWS`, `straight/repos/`) [`RQ-A3`]

- **Mechanism:** Mine three untouched read-only specification corpora already on disk to discover **missing E2E workflow seeds** and **rare 1% semantic invariants (`BS-05`)** *without* turning them into ERT unit-test theater:
  1. **`emacs/test/` (`498` `*-tests.el`, `500` incl. `*-test.el`, `709` total `.el`, `25M`):**
     - **Do NOT** import `ert-run-test` pass/fail counters as E2E traces (explicitly prohibited by `AGENTS.md §0.2 B.2`).
     - Instead, extract a **semantic-invariant & edge-case catalog** indexed by C-primitive/module: parse `(should-error ...)`, `(narrow-to-region ...)`, `set-marker-insertion-type`, `after-change-functions`, `raw-byte` / `\377` / `unibyte` / `coding-system`, `file-name-handler-alist`, `recursive-edit`, `unwind-protect`, `quit-flag` / `C-g`, `max-specpdl-size`, `max-lisp-eval-depth`, `make-thread`, `sqlite-*`, `treesit-*`, `module-*`, and `daemon`/`server` tests under `emacs/test/src/`, `emacs/test/lisp/`, `emacs/test/lib-src/`.
     - Use test setup fixtures (`emacs/test/data/`, `with-temp-file`, multi-step workflows) as **seeds** to author deterministic multi-step X-ray E2E scenarios whose outputs match the real Oracle black-box state.
  2. **`emacs/etc/NEWS` (`976` lines for 32.0.50) & `NEWS.28..31`:**
     - Extract every newly introduced/changed Emacs 28–32 primitive, behavior change, and incompatible edge case (e.g., `treesit`, `sqlite`, `json`, `emacs-module.h` v32 extensions, `pixel-scroll`, `tab-bar`, `vc`, `comp`, `coding`). Cross-reference against `artifacts/oracle/install/bin/emacs` to catch **32.0.50-specific delta traps** that older mental models or Emacs 27/28 assumptions miss!
  3. **`/home/veschin/.config/emacs/.local/straight/repos/` (`303` repos; `162–164` repos with `1,243–1,277` upstream test files; top corpora: `org-gtd.el` 140, `flycheck` 122, `dag-draw.el` 97, `org` 82, `cider` 73, `el-get` 63, `smartparens` 54, `rexmacs` 47, `ghostel` 46, `projectile` 37):**
     - Mine **autoloaded interactive entrypoints** (`;;;###autoload`), keymaps, and multi-step integration tests (skipping pure unit assertions) specifically targeting the **`150/305` uncovered Doom packages** (`BS-03`) and packages currently stuck at Tier-1 load-only.
     - Rank candidate workflows by **novel C-primitive reach** (prefer scenarios hitting `0`-hit primitives/branches from M1/M2 over redundant `org`/`magit` repeats).
- **Host Feasibility:** **High (all read-only on disk, zero network needed).** Total `emacs/test/` is only `25M` (`709` `.el` files); `straight/repos/` test scan completed in `< 1 s` in Python.
- **Expected Cost:** Static extraction & indexing script ~5–20 s total; authoring high-signal multi-step E2E scenarios from mined seeds is the real bottleneck (hence strict ranking by **uncovered C-primitive / branch / package delta**).
- **Signal Produced:** High-precision inventory of **rare 1% semantic invariants**, **32.0.50 version-specific deltas**, and **real user-facing package workflows** grounded in upstream author intent rather than agent imagination.

#### Failure Modes (M5)
- **False negatives:** Upstream tests under-test **cross-package interaction bugs** (e.g., `evil` + `smartparens` + `undo-fu` + `corfu` + `company`), **huge-file/long-line pathology** (`3.79M`-char single lines), and **interactive terminal/GUI timing races** (`PTY`, `daemon`, `SIGKILL`). Also, `139–141 / 303` `straight/repos/` ship **no upstream tests at all** — mining tests alone leaves ~46% of Doom repos dark.
- **False positives / theater risk:** Copying raw ERT test assertions into the E2E suite recreates **ERT unit-test theater** (`AGENTS.md §0.2 B.2`). Regex/keyword mining generates huge noise (e.g., comments, mocked `cl-letf` stubs, skipped `ert-skip` tests gated on unavailable network/external daemons like `cider`/nREPL or `gpg`).
- **Contamination & overhead:** Some upstream tests mutate `$HOME`, invoke network calls, spawn external binaries (`git`, `rg`, `python`, `rustc`, `emacs --daemon`), or depend on wall-clock time / `random` (breaking deterministic `contract` hashing per `AGENTS.md §0.2 B.4`). All mined seeds must run strictly isolated (`-Q`, temp `HOME`, closed `stdin`, timeouts, deterministic fixtures).
- **Host feasibility traps:** `emacs/` is not tracked inside Bloodmacs git `HEAD` (so `vc-git` seeds must target repo-tracked files like `AGENTS.md`/`TZ.md`). Upstream `NEWS` items for GUI-only features cannot run on `--without-x` Oracle.

---

### M6 — Structured Multi-Contour & Adversarial Fault-Injection Matrix [`RQ-A4`]

- **Mechanism:** Explicitly break the `100% --batch` monoculture (`BS-04`: `0 / 4` non-batch contours in `e2e_xray_out/`) and force rare escape paths (`BS-05`) via a **5-cell declarative matrix** where every cell produces real Oracle reference traces (and feeds M1/M2 coverage deltas):

| Cell | Contour | Concrete Host Mechanism (Verified) | Primary Blind Spots Exposed |
|---|---|---|---|
| **C1** | Interactive `80×24` PTY | Reuse `scripts/audit/pty_screen_judge.py` (`MiniVT100(cols=80, rows=24)`, `TIOCSCTTY`, `encode_key()`, headless `DISPLAY`/`WAYLAND_DISPLAY` unset). Record final screen grid, cursor `(row, col)`, and ANSI/redraw deltas across real keystrokes (`M-x`, minibuffer `recursive-edit`, incremental `isearch`, `completion`, `C-g` mid-command, `C-x o` window splits, narrow/widen, `kbd-macro` `C-x (` / `C-x )` / `C-x e` hitting `macros.c`). | `keyboard.c`, `term.c`, `dispnew.c`, `xdisp.c`, `minibuf.c`, `window.c`, `scroll.c`, `macros.c`, keymap dispatch, `pre/post-command-hook`. |
| **C2** | Live `--daemon` + `emacsclient` | Launch `artifacts/oracle/install/bin/emacs --daemon=<sock>` in an isolated temp socket dir (`XDG_RUNTIME_DIR`), drive sequential `artifacts/oracle/install/bin/emacsclient --socket-name=<sock> --eval ...` and `-t` (TTY client attach/detach), then clean `kill-emacs` via `emacsclient` (with hard timeout + `SIGTERM` trap). | `emacsclient` Unix-socket IPC (`server.el`), multi-frame lifecycle, `make-frame-on-display` / TTY client handoff, idle timer wakeups, lingering process cleanup, `--daemon` state persistence across requests. |
| **C3** | Compiled `emacs-module.h` v32 `.so` + Threads | Compile a tiny test C module against verified `artifacts/oracle/install/include/emacs-module.h` (`struct emacs_env_32`, `49,460` B) with `gcc -shared -fPIC`. Exercise `module-load`, `make_function`, `copy_string_contents`, `make_user_ptr` + finalizer GC, `non_local_exit_signal`/`throw`, `open_channel` (pipe fd), `vec_get`/`vec_set`, plus concurrent `make-thread` / `make-mutex` / `make-condition-variable` / `thread-signal` / `thread-join` (`systhread.c`, `thread.c`) and `dynlib.c`. | `emacs-module.c`, `dynlib.c`, `thread.c`, `systhread.c`, GC rooting of module values across allocations, GIL/thread handoff, non-local exits across C-ABI boundaries. |
| **C4** | Negative & Durability Fault-Injection | Deterministic matrix of **9 adversarial fault probes**: (1) raw non-UTF-8 bytes (`#x3FFF80..#x3FFFFF`) round-trip through unibyte/multibyte buffer + `write-region` + `insert-file-contents` + regex; (2) `narrow-to-region` + markers (`insertion-type` `nil` vs `t`) + edits at narrowing boundaries; (3) re-entrant `after-change-functions` / `before-change-functions` mutating the same buffer or signaling error; (4) `file-name-handler-alist` custom VFS handler intercepting `expand-file-name`/`file-exists-p`/`insert-file-contents` + dynamic binding + `unwind-protect`; (5) read-only FS (`chmod 0555` temp dir / `chmod 0444` file, `ENOSPC` / `EACCES` / `ENOENT` error classes); (6) `SIGKILL` / non-zero exit / huge binary stdout on async `start-process` + sentinel ordering; (7) **corrupt / truncated `.elc`** (bad magic, truncated vector, invalid opcode) and failing `.el` load recovery; (8) `max-specpdl-size` and `max-lisp-eval-depth` overflow + `unwind-protect` cleanup verification; (9) **mid-loop `C-g` (`quit-flag` / `SIGUSR2` / PTY `0x07`)** inside tight Elisp loop + `inhibit-quit` + `with-local-quit`, plus fixing/triaging existing failing `w4_03_whichkey_hydra_transient_menus.el` step 4 (`BS-07`). | `coding.c`, `charset.c`, `chartab.c`, `marker.c`, `insdel.c`, `fileio.c`, `process.c`, `lread.c`, `bytecode.c`, `eval.c` error/unwind/quit recovery, durability under real OS failures. |
| **C5** | GUI Oracle Boundary (Honest Gap, NOT Faked) | Canonical oracle is `--without-x`, leaving **`~114` GUI-only Linux DEFUNs** (`pgtk*`/`cairo`/`image`/`xfaces`/`font`/`fringe`/`tool-bar`/`menu-bar`/pixel scroll) unrunnable today. **Rule:** tag all GUI-only primitives/contours explicitly as `ORACLE_BLOCKED_NEEDS_PGTK_32_0_50` until a dedicated read-only pinned `32.0.50` PGTK oracle is built from `emacs/` and driven under `xvfb-run` / headless Wayland (`weston` / `dbus-run-session`). NEVER substitute `/usr/bin/emacs` (`31.1`) or fake GUI pass states! | Honest boundary tracking for `BS-07` (`114 / 1,526` DEFUNs = `7.5%`). |

- **Host Feasibility:** **C1–C4: High** (`pty_screen_judge.py`, `emacsclient`, `emacs-module.h` v32, `gcc`, `tmux`, `xvfb-run` all verified on disk). **C5:** Blocked on building a separate pinned PGTK `32.0.50` oracle (out of scope for read-only W0 Stage 2).
- **Expected Cost:** C1 PTY runs ~0.5–3 s/scenario; C2 `--daemon` lifecycle ~0.5–2 s/scenario; C3 `.so` compile ~0.2 s once + <1 s run; C4 fault probes ~0.1–2 s each. Total matrix runtime (estimates): `< 60 s` sequential.
- **Signal Produced:** Directly moves `non_batch_contours` from `0/4` to `4/4` (with C5 honestly tracked separately), exercises `dynlib.c`, `emacs-module.c`, `thread.c`, `systhread.c`, `macros.c`, `scroll.c`, `term.c`, `server.el`, and exercises OS-level error/signal/durability branches unreachable by `--batch` happy paths.

#### Failure Modes (M6)
- **False negatives:** Static finite matrices miss **combinatorial** faults (e.g., `make-thread` + `narrow-to-region` + `after-change-functions` + `C-g` simultaneously, or `emacsclient` detach while a `process-sentinel` fires inside `recursive-edit`). Without a PGTK `32.0.50` oracle (C5), `~114` GUI DEFUNs plus Wayland/GTK compositor/IME/clipboard/pixel-scroll/font-fallback remain **100% blind**.
- **False positives / theater risk:** Checking only exit code `0` on PTY/daemon/module scripts proves nothing — C1 must assert `MiniVT100` grid + cursor `(row, col)` with Oracle self-calibration; C2 must assert state mutation across separate client connections; C3 must assert real C-ABI return values, GC finalizer execution, and error propagation; C4 must assert exact error symbols (`file-error`, `error`, `overflow-error`, `quit`) and **post-fault recoverability** (subsequent healthy commands still work!). Note also `chmod 0555` fails to deny writes if accidentally run as `root` (must check `os.geteuid() != 0`).
- **Contamination & overhead:** Orphaned `--daemon` processes, stale Unix sockets, leftover temp files, or lingering background threads pollute subsequent runs unless isolated per-case in `mkdtemp` with `try/finally` process-group `SIGKILL` cleanup. PTY timing waits (`select`/sleep) introduce **flakiness** across slow/fast runs (especially under M1 `gcov` or M2 `gdb`). `SIGKILL` tests interact badly with M1 `gcov` (`.gcda` not flushed on killed child, though parent Emacs still flushes).
- **Host feasibility traps:** `w4_03_whichkey_hydra_transient_menus.el` already fails on step 4 (`Wrong type argument: number-or-marker-p, t`), proving interactive-menu simulation in `--batch` has hidden fragility. C4 `ENOSPC` cannot be safely induced on `/home` (`233G` free) without a tiny loop/tmpfs mount or `LD_PRELOAD` `write()` syscall fault injection (non-root cannot mount). Running C3 `emacs-module` tests under `SECCOMP` or restricted env needs verification.

---

### M7 — External Syscall & Shared-Library Boundary Tracing (`strace` + `LD_PRELOAD` on External Libs) [`RQ-A1` / `RQ-A4` Complement]

- **Mechanism:** Although `LD_PRELOAD` **fails** for internal `F*` symbols (`0` `.dynsym` exports), it **succeeds** for dynamically linked **external libraries** (`libc`, `libsqlite3`, `libtree-sitter`, `libgnutls`, `libxml2`, `libz`, `libgmp`, `liblcms2`, `libdbus-1`, `libsystemd`), and `strace 7.4` (verified working) captures **every Linux syscall** (`openat`, `stat`, `read`, `write`, `clone`/`clone3`, `inotify_*`, `socket`/`connect`, `poll`/`ppoll`, `futex`, `execve`/`vfork`, `wait4`, `kill`, `seccomp`, `mmap`).
  - Combining `strace -f -e trace=...` with a tiny `LD_PRELOAD` fault injector targeting libc I/O (`write` returning `ENOSPC`, `openat` returning `EACCES`/`EMFILE`, `read` returning `EINTR` or short read!) enables deterministic non-root durability testing for C4 without mounts or disk exhaustion!
- **Host Feasibility:** **High (verified).** `strace 7.4` ran cleanly (`+++ exited with 0 +++`); `emacs-32.0.50` is dynamically linked PIE (`ld-linux-x86-64.so.2`).
- **Expected Cost:** `strace` adds ~2x–10x syscall overhead (heavy on `openat`-dense package loads — recall `4.51M` syscalls / `86.5%` `openat` in `GLOBAL_ARCHITECTURE_ATLAS.json`); `LD_PRELOAD` external-lib interceptor is near-zero overhead (<2% estimate).
- **Signal Produced:** Independent **OS-level ground truth** that catches silent Elisp/C workarounds, verifies real `inotify`/`DBUS`/`sqlite3`/`gnutls`/`tree-sitter`/`pthread` activation, quantifies true syscall cost, and cleanly injects `ENOSPC`/`EINTR`/`EACCES`/short-read faults in C4.

#### Failure Modes (M7)
- **False negatives:** Completely blind to **pure in-memory** C-primitives (`Fcar`, `Fcons`, `Faset`, `Fregexp`, `Fparse_partial_sexp`, `Fnarrow_to_region`, bytecode opcodes) — cannot measure `X / 1,412` C-primitive coverage at all.
- **False positives / theater risk:** External library calls triggered during glibc/dynamic-linker/locale/fontconfig startup or `pdumper` load must be excluded from scenario signals; counting `openat` fails without separating benign `load-path` probing (`ENOENT`) from real file-error handling.
- **Contamination & overhead:** `strace` uses `ptrace` — **cannot attach simultaneously with `gdb` (M2)** on the same process (`EBUSY` / one tracer per process under Linux)! Heavy `strace` logging alters timing races in PTY, `--daemon`, and `make-thread` tests. `LD_PRELOAD` fault injection that fails indiscriminately breaks libc startup/ELF loading unless armed via env flag + path filter / call-count trigger.
- **Host feasibility traps:** `ltrace` is absent on this host. `strace` interacts subtly with `SECCOMP` and `vfork`/`clone` flags (`-f` required for subprocesses and threads).

---

## 3. Comparative Summary Matrix (Handoff to Task 04 Adversarial Critique)

| Method | Measures `X/1,412` C-Prims? | Sees `Bcar`/`Bpoint` Opcodes? | Sees C-to-C Calls? | Runs on Unmodified Oracle? | Host Ready Today? | Runtime Overhead (Est. unless noted) | Top Structural Risk for Task 04 |
|---|---|---|---|---|---|---|---|
| **M1** Out-of-tree `gcov`/`llvm-cov` | **Yes (exact)** | **Yes** | **Yes** | No (separate build) | Likely (`gcc --coverage` OK; check `configure` deps) | 1.5x–3x; 4–12 min build | `NATIVE_COMP` off skew; `.gcda` lost on `SIGKILL`; startup noise |
| **M2a** `LD_PRELOAD` on `F*` | **No (0/1,412)** | No | No | Yes | **DEAD** (`0` `.dynsym` `F*`) | N/A | **Immediate Kill candidate** for `F*` tracing |
| **M2b** `gdb` Py hit-once BPs | Partial (non-inlined `F*`) | No | Yes (non-inlined) | **Yes** | **Yes** (verified live) | Low if latched; huge if unlatched | Misses `Bcar`/`Bpoint` & inlined C; `SIG*`/timing perturbation; no daemon attach |
| **M2c** `.data` `S*` trampolines | Partial (Lisp-dispatched) | No | No | Yes (patched RAM) | Unprototyped | <5% | Misses `63` `bytecode.c` `F*` calls, `Bcar`/`Bpoint`, `.eln`; ABI/GC risk |
| **M3a** Blanket `advice-add` / `elp` | **No (crashes!)** | No | No | Yes | **BROKEN** (verified SIGSEGV!) | High | **Immediate Kill candidate** for blanket primitives (`subr--trampoline-*.eln`) |
| **M3b** Bytecode static scan | Static reach only | Yes (static) | No | Yes | **Yes** | ~1–3 s | Dead-code false positives; misses dynamic calls & `.eln`-only |
| **M3c** `profiler.el` (1 ms) | Heavy frames only | No | Rare | Yes | **Yes** (live) | Low | Misses <1 ms rare/cold primitives (`BS-05`) |
| **M4** 4-tier Pkg Execution (`load-history`) | Package layer (`RQ-A2`) | N/A | N/A | Yes | **Yes** | Low–Med | Top-level load false positives; `advice` identity breaks; `defsubst`/lambdas |
| **M5** Upstream Corpus Mining | Guides expansion (`RQ-A3`) | N/A | N/A | Yes (read-only) | **Yes** (`<1 s` index) | Low scan; high authoring | ERT theater risk; 139–141 repos lack tests; cross-pkg gaps |
| **M6** Multi-Contour & Fault Matrix | Drives contours (`RQ-A4`) | Indirect | Indirect | Yes (C1–C4); C5 blocked | C1–C4 **Yes**; C5 **No** | `<60 s` total | Exit-0 theater; flakiness; orphan daemons; ~114 GUI DEFUNs still dark |
| **M7** `strace` + ext-lib `LD_PRELOAD` | No (OS/ext libs only) | No | No | Yes | **Yes** (`strace 7.4` OK) | 2x–10x (`strace`), <2% (`LD_PRELOAD`) | Blind to in-memory primitives; collides with `gdb` (`ptrace` exclusivity) |

---

## 4. Stage 4 Planted Blind-Spot Calibration Benchmark Proposal (`RQ-A5`)

To prevent selecting a discovery pipeline on prose rubrics or "fantasy points", Stage 4 MUST evaluate competing candidate pipelines (e.g., *Candidate A: M3 selective advice + profiler*, *Candidate B: M2b GDB hit-once + M3b bytecode + M4*, *Candidate C: M1 gcov/llvm-cov + M4 + M6 + M7*, etc.) against a **Planted Blind-Spot Calibration Benchmark** containing **`8` ground-truth planted blind spots** across a controlled mini-corpus (so true recall, false-positive rate, and overhead are **objectively measured**):

| ID | Planted Ground-Truth Blind Spot | How It Is Planted in Calibration Mini-Corpus | Naive Static / Shallow-Advice Pipeline Result (Expected) | Real Discovery Pipeline Must Report |
|---|---|---|---|---|
| **PB-01** | **Bytecode-inlined primitive (`Bcar` / `Bpoint`)** | Byte-compiled `.elc` helper invokes `(car ...)` and `(point)` 500x; **no** interpreted call and **no** dynamic `funcall`. | **MISS** (`advice-add` bypassed; `Fcar`/`Fpoint` not called by `bytecode.c`). | **HIT** (bytecode opcode executed / `bytecode.c` `CASE (Bcar)` & `CASE (Bpoint)` line hit). |
| **PB-02** | **C-to-C internal primitive call (`Finsert` / `Fgoto_char` / `Fcons` via `bytecode.c` or C helper)** | Compiled code triggers `Finsert` via `Binsert` and `Fcons` via `Bcons`, plus `signal_after_change` inside `insdel.c` with no Elisp `advice` entrypoint hit. | **MISS** (`advice-add` on `insert` bypassed by `Binsert`; `.data` `S*` trampoline bypassed by direct C call). | **HIT** (reports `insert`/`cons` and internal `after-change` C helper as dynamically exercised). |
| **PB-03** | **Rare <1 ms one-shot primitive (`sqlite-open` or `treesit-language-available-p` called once)** | Single fast call (<0.2 ms) hidden inside a 500 ms regex/buffer loop. | **MISS** (`profiler.el` at `1 ms` sampling misses it statistically; un-advised by 26-op probe). | **HIT** (deterministic `1/1` detection, 0% sampling drop). |
| **PB-04** | **Transitive `require`-only decoy package (False-Positive Trap)** | Load a real Doom package (e.g., via `(require '...)`) whose code defines 20 commands, then execute **zero** of its API or interactive commands. | **FALSE POSITIVE** (feature-presence check counts package as "covered"). | **Tier-1 `LOAD_ONLY`** (MUST NOT be scored as Tier-2 API or Tier-3 interactive exercised!). |
| **PB-05** | **Dead code in loaded `.elc` decoy (Static-Scan Trap)** | Load a byte-compiled file containing an **unreachable** `(defun never-called () (xml-parse-region ...))` branch gated behind `(if nil ...)`. | **FALSE POSITIVE** (static bytecode constant scanner marks `xml-parse-region` as "covered"). | **`0` dynamic hits** (unexercised; NOT counted in dynamic numerator). |
| **PB-06** | **Startup/Loadup noise trap (False-Positive Trap)** | Empty scenario `(--eval 'nil')` vs real scenario calling one rare primitive; check whether startup hits inside `get_minibuffer` (`Fcar`) or `loadup` contaminate the delta report. | **FALSE POSITIVE** (attributes Emacs startup C hits to the scenario body). | **Clean delta isolation** (empty scenario reports `0` scenario-attributed hits beyond baseline). |
| **PB-07** | **Non-batch contour blind spot (`emacs-module` `.so` + `PTY` `macros.c` + `--daemon`)** | Corpus omitting C1/C2/C3 vs corpus including 1 tiny PTY `C-x (` macro, 1 `--daemon` IPC, 1 `emacs-module.h` v32 `.so` call. | **MISS** (batch-only pipeline cannot detect missing contours or reports them green via `--batch` stubs). | **Exact contour gap delta** (`0/3` -> `3/3`, explicitly listing `dynlib.c`, `emacs-module.c`, `macros.c`, `server.el` moving `0` -> `>0`). |
| **PB-08** | **Negative escape path (`SIGKILL` subprocess + corrupt `.elc` + `ENOSPC` / raw non-UTF-8 byte `#x3FFF80`)** | 4 tiny fault fixtures: killed child, truncated `.elc`, injected write error, raw byte round-trip. | **MISS** (happy-path exit-0 check passes without seeing escape branch; `gcov` without parent/child isolation loses killed-child trace). | **HIT** (explicitly records escape-branch hits AND verifies post-fault recoverability; reports exact gap if child `.gcda` lost on `SIGKILL`). |

### Objective Calibration Scoring Formula (Zero Fantasy Points)

Every candidate pipeline in Stage 4 runs sequentially (`nice -n 19`) over the identical calibration mini-corpus and is scored on **5 raw measured metrics** (non-compensatory — a single fatal crash or unmitigated false-positive disqualifies a candidate):

1. **Planted True-Positive Recall:** `detected / 5` on `{PB-01, PB-02, PB-03, PB-07, PB-08}`.
2. **Planted False-Positive Rate:** `false_hits / 3` on `{PB-04, PB-05, PB-06}` (target: **`0 / 3`**).
3. **Hard Crash / Semantics Corruption Count:** must be **`0`** (any segfault like `subr--trampoline-*.eln` or broken Oracle return value disqualifies).
4. **Wall-Clock Overhead Factor:** `instrumented_wall_ms / clean_oracle_wall_ms` measured on a fixed real scenario (e.g., 1 `magit` + 1 `c-mode` step).
5. **One-Time Setup & Disk Cost:** measured build/compile wall seconds and disk MB.

---

## 5. Open Questions Reserved for Task 04 (Adversarial Research Critique)

1. **Kill decisions:** Should `M2a` (`LD_PRELOAD` for `F*`) and `M3a` (blanket `advice-add`/`elp`) be formally **KILLED** on day one based on verified `0` `.dynsym` exports and the verified `subr--trampoline-*.eln` segfault?
2. **`NATIVE_COMP` blind-spot gap in M1:** If M1 disables `NATIVE_COMP` to avoid losing `.eln` visibility, what exact Oracle code paths become unreachable, and must M1 be paired with `M2b` (hit-once GDB on the production `NATIVE_COMP` oracle) or an external check?
3. **Build feasibility check for M1:** Verify before committing Stage 4 budget whether `emacs/` can configure/build out-of-tree cleanly without touching `emacs/` (specifically checking `emacs-module.h` generation and `libgccjit`/dependencies).
4. **Step-window isolation:** How should M1/M2 separate `temacs`/`.pdmp` loadup and `-Q --batch` boot hits from scenario-body hits without modifying `emacs/` source or breaking `SIGKILL` flushing?
5. **C-primitive vs branch denominator:** Should W0/W1 track `X / 1,412` live `--without-x` C-primitives, `X / 1,526` total Linux DEFUNs (with `~114` explicitly flagged `PGTK-pending`), **and** `emacs/src/*.c` branch coverage simultaneously so hitting line 1 of `Finsert` never hides unexercised cold escape branches?
6. **Meta-blind-spot check:** What problem classes did ALL 7 methods above omit (e.g., **timing/latency regressions**, **memory/GC retention leaks**, **multi-package interaction matrices**, **non-English/Unicode/BiDi/RTL shaping**, **long-running session drift over hours**, **Doom startup `init.el` / user config integration**)?
