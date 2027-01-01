# As-Is Bloodmacs Forensics: UI, OS, ABI, CLI, and Platform Boundary

This document audits the operational perimeter of As-Is Bloodmacs (`core/ui`, `core/os`, `core/abi`, `core/libs`, `core/host*` glue, and `cli`) together with its read-only architectural boundary against the `fLP` engine (`flp/`) and the six P4+ platform vectors (`docs/design/`). All file counts, line counts, Blood 0.0.22 feature counts, and reproducible vanilla benchmark measurements come verbatim from `artifacts/audit/bloodmacs_arch_xray.json` and live source verification.

![Bloodmacs UI, OS, ABI, and Platform Boundary](diagrams/bloodmacs-ui-os-platform.svg)

## Scope (core/ui, core/os, core/abi, core/libs, cli, flp boundary)

Across the `130` production files (`289,442` LOC) in the Bloodmacs workspace, this forensic audit covers `72` production files totaling `143,423` LOC (`49.6%` of production code), plus the `25`-file (`11,611` LOC) read-only `flp/` workspace boundary and the `2`-file (`tests/d4-scheduler/`) formal scheduler verification suite.

| Subsystem Group | Files | LOC | Share of Scope | Primary Role & Live Entry Seam |
|---|---:|---:|---:|---|
| `core/ui/*` | 10 | 11,566 | 8.1% | Pure `DisplayList`, TTY ANSI diff, PGTK color/fringe math, keymap/minibuf/window/frame types |
| `core/host_ui*`, `core/host_tui*`, `core/host_redisplay.blood` | 12 | 51,520 | 35.9% | Elisp subr glue, unified `recursive-edit`, 8 ms preemption pump, viewport redisplay coordinator |
| `core/os/*` | 12 | 11,722 | 8.2% | `std.sys.Poll` + `TimerHeap` event loop, zero-fork `git_fast`, `TaskRegistry`, net/PTY/inotify |
| `core/host_os*` | 5 | 24,126 | 16.8% | Elisp OS, file I/O, coding, environment, time, and process subr glue wired into `Vm` / `HostState` |
| `core/abi/*` (Blood + 4 C bridges) | 7 | 14,010 | 9.8% | `extern service AbiBridge`, `emacs-module.h` ABI, stackful fibers, lazy `dlopen` PGTK/SQLite/GnuTLS |
| `core/libs/*` | 7 | 11,029 | 7.7% | AVX-512 `json_simd`, SQLite native + legacy bridges, tree-sitter, XML, zlib bridges |
| `core/host_libs*` | 2 | 9,961 | 6.9% | Cooperative threads (`thread.c`), SQLite cursor handles, GnuTLS/JSON/XML/zlib subrs |
| `core/host.blood` + `core/package.blood` | 2 | 3,630 | 2.5% | `HostState` god-struct, ambient capability grants, Linux/macOS C-bridge build manifest |
| `cli/*` | 15 | 5,859 | 4.1% | CLI parsing, `--batch` + `PoolTasks`, `-nw` TTY loop, PGTK GUI loop, Unix daemon & client |
| **In-Scope Production Total** | **72** | **143,423** | **100.0%** | **Wired into `./artifacts/tools/bloodmacs` via `core/package.blood` and `cli/main.blood`** |
| `flp/*` (Read-Only Boundary) | 25 | 11,611 | External | Separate Blood workspace (`core`, `elisp`, `cli`); bridges to Bloodmacs only via batch CLI spawn |

### Structural Asymmetry: Glue-to-Subsystem Ratio (`2.6 : 1`)

A central architectural pathology is immediately visible in the line-count distribution:
- Pure-Blood domain subsystems in scope (`core/ui/*`, `core/os/*`, `core/libs/*`) total **`29` files / `34,317` LOC**.
- Elisp host-glue files in scope (`core/host.blood`, `core/host_ui*`, `core/host_tui*`, `core/host_redisplay.blood`, `core/host_os*`, `core/host_libs*`) consume **`20` files / `89,184` LOC** — **`2.6x` larger** than the underlying implementations they expose.
- Adding the sibling editor glue monolith `core/host_editor.blood` (`12,143` LOC) demonstrates that `host_*.blood` files have absorbed Lisp argument coercion, legacy GNU Emacs compatibility quirks, and direct mutable state management instead of staying thin translation shims.

| Oversized In-Scope File (`> 1,500` LOC Cap) | LOC | Over Cap | `Vec` Alloc Sites | Coupling & Architectural Debt Summary |
|---|---:|---:|---:|---|
| `core/host_os.blood` (`core/host_os.blood:11-59`) | 14,178 | `9.5x` | 97 | Monolithic OS/file/env/time/process subr hub touching `HostState`, `Poll`, `TimerHeap`, and `AbiBridge` |
| `core/host_ui.blood` (`core/host_ui.blood:16-59`) | 10,201 | `6.8x` | 48 | Mixes keymaps, windows, frames, minibuffer, completion, and core `subr.el` C-primitives in one file |
| `core/host_tui_keyboard.blood` (`core/host_tui_keyboard.blood:120-160`) | 7,006 | `4.7x` | 42 | Combines keyboard subrs, unified `recursive-edit`, TTY/GUI wait loops, and 8 ms preemption micro-pump |
| `core/host_tui_keymap.blood` (`core/host_tui_keymap.blood:62-65`) | 6,463 | `4.3x` | 19 | Overrides older `host_ui` keymap subrs; duplicates modifier masks and traversal limits |
| `core/host_libs_ext.blood` (`core/host_libs_ext.blood:26-59`) | 6,121 | `4.1x` | 74 | Bundles cooperative Lisp threads (`thread.c`), SQLite cursor overrides, and GnuTLS subrs |
| `core/host_ui_treesit_dbus.blood` (`core/host_ui_treesit_dbus.blood:154`) | 5,453 | `3.6x` | 28 | Packs 58 `treesit.c`, 6 `dbusbind.c`, and `sound.c` primitives directly over `AbiBridge` |
| `core/ui/redisplay.blood` (`core/ui/redisplay.blood:225-279`) | 4,987 | `3.3x` | 12 | Combines `DisplayList`, glyph matrix, xdisp layout, face/cursor math, and ANSI diff in one module |
| `core/host_tui_window_frame.blood` | 4,812 | `3.2x` | 7 | Window/frame subrs coupled to `HostState.frame` and PGTK window-ID maps |
| `core/host_tui_xdisp.blood` | 4,624 | `3.1x` | 22 | Display/face/property subrs sharing `HostState` mutable maps |
| `core/libs/sqlite_bridge.blood` | 4,355 | `2.9x` | 186 | Legacy SQLite implementation still retained alongside `706`-LOC `sqlite_native.blood` |
| `core/host_ui_pgtk.blood` (`core/host_ui_pgtk.blood:135`) | 4,140 | `2.8x` | 15 | 120 Linux PGTK, `xfaces`, `font`, `fontset`, `fringe`, `image`, and `lcms2` subrs |
| `core/host.blood` (`core/host.blood:197-274`) | 3,577 | `2.4x` | 49 | Central `HostState` god-struct with 70+ fields holding every non-VM runtime subsystem |

## Command Loop, Preemption, Display, and Backends

### Verified Strengths to Preserve

1. **Unified Interactive Command Loop and Exact `recursive-edit` Unwinding:**
   - Both `-nw` TTY (`cli/nw_loop.blood:10-48`) and PGTK GUI (`cli/gui_loop.blood:14-43`) feed into one shared interactive command loop in `core/host_tui_keyboard.blood:120-160` rather than maintaining a parallel readline loop.
   - `resolve_exit_throw` (`core/host_tui_keyboard.blood:3862-3874`) mirrors GNU Emacs `keyboard.c:recursive_edit_1` by popping the current level's `'exit` catch handler before invoking a thrown callable (such as `(minibuffer-quit-recursive-edit N)`), enabling clean multi-level minibuffer unwinding.
2. **Zero-Allocation, Zero-Lisp 8 ms Preemption Micro-Pump:**
   - `preempt_micro_pump_slow` (`core/host_tui_keyboard.blood:6924-7006`) executes at bytecode and eval safe-points on an `8_000_000u64` ns (`8 ms`, `PREEMPT_INTERVAL_NS`) monotonic clock gate.
   - It never invokes GC, Lisp hooks, or timers (making it safe while `vm.bc_stack` is moved out of `Vm`).
   - In TTY mode it drains up to 64 bytes from `FD 0` only when at least 64 bytes remain in the pre-allocated `256`-byte `tty_typeahead` ring (`PREEMPT_TYPEAHEAD_CAP`), guaranteeing zero heap allocations and zero dropped keystrokes.
   - In GUI mode it invokes `AbiBridge.pgtk_maybe_pump()` to answer Wayland compositor pings and scan for `C-g`.
   - On `C-g` it unconditionally latches `SYM_QUIT_FLAG = V_T` even when `inhibit-quit` is non-nil (exact GNU Emacs semantics), and repaints only the lightweight task progress badge when background tasks are active.
3. **Pure Viewport-Only Incremental `DisplayList` and Zero-GUI-Stdout-Leak Invariant:**
   - `DisplayList` (`core/ui/redisplay.blood:225-279`) owns flat reusable `rows`, `spans`, `utf8_buf`, and `prev_hashes` arenas with `4 x std.simd.u8x32` (128 bytes/iter AVX2) newline scanning (`core/ui/redisplay.blood:500-511`).
   - `core/host_redisplay.blood:20-30`, `core/host_redisplay.blood:838-845`, and `core/host_redisplay.blood:2163-2175` enforce a two-phase borrow-safe redisplay protocol: Phase A executes all Elisp hooks/mode-line formatting/fontification, then extracts at most `VIEWPORT_MAX_BYTES = 65536` bytes per window via a 40-byte `Copy` `ViewportSliceInfo`, eliminating whole-buffer copies on multi-megabyte files.
   - Phase B computes diffs into `DisplayList` (`core/ui/redisplay.blood:1562-1600`) and flushes either TTY ANSI (`core/ui/tty.blood:103-146`, `core/ui/tty.blood:165-199`) or PGTK Cairo surfaces (`core/host_redisplay.blood:66-149`).
   - Both `core/host_redisplay.blood:2556-2590` and `core/host_os.blood:790-795` check `internal--pgtk-active` before emitting any TTY escape sequence to `FD 1`, preserving the zero-GUI-stdout-leak invariant.
4. **Clean Official-Header Lazy-`dlopen` Linux PGTK C-Bridge:**
   - `core/abi/c_bridge/pgtk_bridge.c:49-108` and `core/abi/c_bridge/pgtk_bridge.c:524-555` compile directly against official `<gtk/gtk.h>`, `<gdk/gdk.h>`, `<pango/pangocairo.h>`, and `<fontconfig/fontconfig.h>` headers — achieving **zero hardcoded `GdkEvent*` byte offsets** (`ev->state`, `ev->keyval`, `ev->hardware_keycode` accessed via typed C structs).
   - Every GTK3/GDK3/Cairo/Pango/GLib/Pixbuf symbol is loaded lazily via `dlopen()` (`p_*` function pointers in `core/abi/c_bridge/pgtk_bridge.c:95-180`) with zero direct `DT_NEEDED` dependencies, so `--batch` and `-nw` pay zero GTK3 startup time and zero extra RAM.
   - Full `GtkIMContext` IME filtering (`core/abi/c_bridge/pgtk_bridge.c:540-546`), HiDPI scale-factor notifications (`core/abi/c_bridge/pgtk_bridge.c:427-450`), `CAIRO_FORMAT_A1` fringe bitmaps packed in `core/ui/pgtk.blood:636-640`, and an 8 ms throttled `maybe_pump_wayland_ping` (`core/abi/c_bridge/pgtk_bridge.c:399-406`) are already operational.

### Verified Structural Debt in UI, Display, and CLI

1. **Unenforced `@budget` Claims in Redisplay:**
   - `core/ui/redisplay.blood:1561-1565` documents `diff_to_ansi` as ready for `@budget(max_heap_allocs: 0)` inside a doc comment, yet the Blood 0.0.22 feature census proves **zero** active compiler-checked `@budget` attributes exist anywhere in production code. Steady-state allocation regressions can enter silently.
2. **Linux-Only GUI Coupling (`macOS` and `Windows` Unbacked):**
   - `core/package.blood:19-51` compiles `pgtk_bridge.c` exclusively under `linux:` with `21` hardcoded `/usr/include/*` Linux paths.
   - The `macos:` link block omits `pgtk_bridge.c` completely (`c_sources` lists only `abi_trampoline.c`, `sqlite_bridge.c`, `gnutls_bridge.c`), and no `windows:` block exists at all.
   - `cli/gui_loop.blood:14-43` and `cli/daemon.blood:427-480` embed PGTK event integer constants and `internal--pgtk-active` checks directly in the CLI layer instead of targeting a backend-agnostic `DisplayBackend` interface.
3. **Bloated and Duplicated `cli/` Package (`15` Files, `5,859` LOC):**
   - Instead of a thin composition root (`<= 600` LOC), `cli/` spans 15 files (`cli/main.blood`, `cli/main_batch.blood` at `1,166` LOC, `cli/gui_layout.blood` at `549` LOC, `cli/daemon.blood` at `549` LOC, `cli/gui_loop.blood` at `534` LOC, `cli/main_session.blood` at `489` LOC, `cli/gui_events.blood` at `451` LOC, `cli/gui_render.blood` at `425` LOC, `cli/args.blood` at `408` LOC, plus 6 smaller files).
   - Identical Lisp symbol helpers (`bytes_to_str_lossy`, `set_sym_special`, `get_sym_val_or_nil`, `is_sym_fbound`, `format_control_err`) are copy-pasted across `cli/nw_loop.blood:60-120`, `cli/gui_loop.blood:45-120`, and `cli/main.blood:26-40`.
   - `cli/main_batch.blood:85-160` maintains a manual zero-`Env` mirror (`sync_worker_host_after_dump_load`) of `core.host.sync_host_after_dump_load` solely to run inside `PoolTasks` workers without tripping capability checks.

## OS I/O, Process, Scheduler, and C-Bridge Forensics

### Verified Strengths to Preserve

1. **Zero-Busy-Wait `std.sys.Poll` + `TimerHeap` Multiplexing (`0.0 Hz` Idle):**
   - `ProcessTable` (`core/os/process.blood:179-192`) owns a `std.sys.Poller` (`epoll`) integrated with `TimerQueue` inside `accept_process_output_with` (`core/os/process.blood:2086-2180`).
   - Exact blocking timeout calculation `min(user_rem, timer_rem)` lets idle sessions sleep indefinitely (`0.0 Hz` idle wakeups), with a bounded 2 ms reap cap only when a child closes stdio before `waitpid` observes its exit.
   - `PollTimerWheel` (`core/os/timers.blood:684-744`) wraps Blood 0.0.22's 4-ary `std.sys.TimerHeap` with zero heap allocation per wait.
   - Non-blocking TCP connect and async TLS negotiation (`core/os/net.blood:305-336`, `core/os/net.blood:1145-1185`) drive the same `std.sys.Poll` primitive.
2. **Zero-Fork Pure-Blood Git Fast Path (`0.101x` vs Oracle):**
   - `os_layer.git_fast.try_fast_git` (`core/os/git_fast.blood:111-120`, `core/os/git_fast.blood:412-425`), hooked into `call-process` at `core/host_os.blood:9487-9492`, resolves exact read-only `git [-C <dir>] rev-parse` and `symbolic-ref` invocations directly from `.git/HEAD` and ref files via `std.sys.Fs`.
   - Any ambiguity, env override, `.git` worktree file, reftable repository, or unrecognized flag returns `.None` and falls back to real OS `git` via `posix_spawnp`.
3. **AVX-512 JSON Scanning and Lazy-`dlopen` SQLite / GnuTLS Bridges:**
   - `libs.json_simd` (`core/libs/json_simd.blood:11-48`) scans RFC 8259 whitespace and clean ASCII strings at 64 bytes per iteration using `std.simd.u8x64` with a 16-byte scalar fast path for short keys.
   - `core/abi/c_bridge/sqlite_bridge.c:15-44` (`core/libs/sqlite_native.blood:11-36`) and `core/abi/c_bridge/gnutls_bridge.c:15-44` defer `libsqlite3.so.0` and `libgnutls.so.30` loading to first use via `dlopen()`, eliminating eager ELF constructor overhead on startup.
4. **Formally Model-Checked `TaskRegistry` (`pkg/verify`) and Batch `PoolTasks`:**
   - `os_layer.scheduler.TaskRegistry` (`core/os/scheduler.blood:17-38`, `core/os/scheduler.blood:67-76`, `core/os/scheduler.blood:94-180`) implements bounded worker tracking (`DEFAULT_PHYSICAL_WORKERS = 8`), immutable COW `snap_rev` commit guards, and `waker_pending` signaling.
   - `tests/d4-scheduler/scheduler_tests.blood:10-65` and `tests/d4-scheduler/scheduler_tests.blood:210-240` formally verify three safety invariants (`cow_commit`, `progress_badge`, `waker`) and temporal liveness under `pkg/verify`, validated against three planted mutations (`bug_lost_wakeup`, `bug_stale_overwrite`, `bug_leak_counter`).
   - `cli/main_init.blood:178-183` provides `std.tasks.PoolTasks`, and `cli/main_batch.blood:376-385` shards parallel batch bytecode/autoload jobs across `std.tasks.for_n_bounded`.

### Forensic Dissection of `abi_trampoline.c` (`5,723` LOC, `147` Exports) and Omnipotent `AbiBridge`

Forensic inspection reveals that `core/abi/c_bridge/abi_trampoline.c` is not a focused `emacs-module.h` bridge; it has accumulated **ten distinct subsystems** (`147` exported `bm_abi_*` functions) all exposed through a single ambient `extern service AbiBridge` (`core/abi/bridge.blood:49-145`, `core/abi/bridge.blood:203-210`):

| Section in `abi_trampoline.c` | Line Span | Responsibility | Portability & Security Risk |
|---|---|---|---|
| `emacs-module.h` ABI & 64-Depth Fiber Pool | `core/abi/c_bridge/abi_trampoline.c:96-149`, `255-345` | Exact 24B `emacs_runtime`, 328B 41-slot `emacs_env_32`, `BmFastSlot`, x86-64 `bm_swap_stack` / `ucontext.h` RPC trampoline | x86-64 inline assembly + deprecated `ucontext.h` fallback; tightly couples module re-entrancy to thread-local C stacks |
| POSIX Pipe, PTY, Serial, Batch Stdio & Spawn | `1144-1630` | `posix_spawnp`, `waitpid`, `kill`, `poll`, raw stdout/stdin helpers | Direct POSIX syscalls bypassing Blood `std.sys.Process` / capability interception |
| POSIX PTY / TTY / Serial / Network Sockets | `1631-2550` | `termios`, `ioctl` winsize, TCP/Unix socket bind/connect/accept | Duplicates/bypasses `std.sys.Net`; POSIX-only socket & termios assumptions |
| Cooperative Lisp Thread Coroutines (`thread.c`) | `core/abi/c_bridge/abi_trampoline.c:2555-2578` | `16` x `2 MiB` stackful `BmCoopSlot` continuations (`32 MiB` max stack reservation) | Single-threaded cooperative emulation on raw C stacks (`core/host_libs_ext.blood:26-59`); fragile under GC/unwinding |
| System `libz.so.1` Inflate Fast Path | `3245-3420` | Lazy `dlopen` zlib inflate bridge (`decompress.c`) | Benign library wrapper bundled with raw process-spawn authority |
| W^X x86-64 Dual-Mapped JIT Slab + `BmJitFiber` | `core/abi/c_bridge/abi_trampoline.c:3780-3809` | Dual-mapped `256 KiB` bump-slab + `64` x `512 KiB` `BmJitFiberSlot` (`32 MiB` max) host-call trampoline | x86-64 SysV ABI assembly hard-coded inside the shared ABI monolith |
| System & Daemon Fork Helpers | `core/abi/c_bridge/abi_trampoline.c:4265-4317` | `getuid`, `getpid`, `chmod`, `statvfs`, `umask`, `bm_abi_daemon_fork` (`fork` + `setsid` + `/dev/null`) | Unix-only daemonization; conflated with generic system metadata queries |
| Dynamic `libtree-sitter` C Bridge | `4318-5070` | Lazy `dlopen` `treesit.c` grammar/parser/query bridge | Large parser FFI surface fused into core trampoline |
| Dynamic `libdbus-1` C Bridge | `5071-5670` | Lazy `dlopen` Linux D-Bus bridge (`dbusbind.c`) | Linux-specific IPC inside cross-platform ABI file |
| `.bdmp v2` SHA-256 & Native-Endian Bulk Copy | `5671-5723` | Integrity hashing and raw memory copy for dump load/save | Pure utility coupled into omnipotent FFI service |

### Additional OS & Concurrency Debt Findings

- **Unwired Interactive Multi-Core Execution:** Although `core/host_ui_tasks.blood:12-35` registers `list-background-tasks`, `cancel-background-task`, `cancel-all-background-tasks`, and `bloodmacs-task-progress-indicator`, and `core/host_redisplay.blood:2163-2175` renders active badges, **zero live interactive commands call `vm.host[0].tasks.submit(...)`**. Real multi-core `PoolTasks` execution occurs only in batch mode (`cli/main_batch.blood:376-385`).
- **Dual SQLite Subsystems in `HostState`:** `core/host.blood:228-230` simultaneously holds both the legacy `4,355`-LOC `libs.sqlite_bridge.SqlitePool` (`186` `Vec` allocation sites) and the real `706`-LOC `libs.sqlite_native.NativeSqlitePool` (`core/libs/sqlite_native.blood:11-36`), adding unnecessary state, code size, and GC surface.
- **Unix-Only Daemon Coupled to Linux GUI:** `cli/daemon.blood:427-480` and `cli/daemon_client.blood:6-12` bind POSIX Unix domain sockets (`0700`/`0600`), fork via `bm_abi_daemon_fork`, and directly poll `AbiBridge.pgtk_poll_event` inside the daemon loop, preventing clean Windows/macOS portability and decoupling.

## Platform Integration Boundary (fLP and 6 Vectors)

Bloodmacs's higher-level product architecture (`docs/design/README.md:30-47`) composes a shared **Supervisor** and six orthogonal P4+ vectors (**Inspector**, **Mutator**, **Generator**, **Lens**, **AI-Native**, and **Language Pack**) strictly above **`fLP`** (`fLSP`, `fREPL`, `fRefactor`, `fSynth`, `fFormat`). Under `flp/`, `fLP` already exists as an executable **`25`-file, `11,611`-LOC** pure-Blood workspace (`flp/workspace.blood:1-9` with members `core`, `elisp`, `cli`), backed by 16 falsifiable empirical hypotheses (`H01..H16`) in `docs/design/FLP_VISION.md`.

### The Present Disconnect: Process-Spawn Only

Inspection of `flp/elisp/repl_bridge.blood:88-100` confirms that **`flp/` has zero in-process or VM-level linkage into Bloodmacs `core/`**. Every live Elisp probe spawns an external OS process (`timeout <t> <bin_path> -Q --batch --eval <expr>`), incurring process startup cost and forfeiting shared live session state, incremental buffer access, and zero-copy observability.

### Three Proven VM-Level Requirements Missing from Bloodmacs `core/`

Empirical experiments `H09`, `H10`, and `H12` in `docs/design/FLP_VISION.md` proved three non-negotiable VM/OS boundary capabilities that current Bloodmacs `core/` lacks entirely:

| Requirement ID | Proven Empirical Law (`FLP_VISION.md`) | What Exists in `flp/` Today | Exact Gap in As-Is Bloodmacs `core/` |
|---|---|---|---|
| **H09: COW Fork + In-VM Undo Journal** | OS COW `fork()` (`0.185 ms` p50, `0.228 ms` p95) isolates unrecoverable crashes/infinite loops, while an in-VM undo journal (`3.8-12.9 us` p95) handles routine speculative rollback of `fset`/`setq`/`advice-add` with `0` drift (`docs/design/FLP_VISION.md:132`, `docs/design/FLP_VISION.md:158`) | External `timeout` batch spawn harness in `flp/elisp/repl_bridge.blood:88-100` | `core/` has **no VM-level state undo journal** for symbol cells, function bindings, hooks, or advice, and **no reusable COW `fork()` sandbox** separate from `bm_abi_daemon_fork` (`core/abi/c_bridge/abi_trampoline.c:4305-4317`, which calls `setsid()` and redirects stdio to `/dev/null`) |
| **H10: Fail-Closed VM/OS Capability Containment** | Mocking only L1-extracted primitives via Elisp `cl-letf` leaked real `git` subprocesses and `meta.sqlite` disk writes; containment MUST fail closed at the VM/OS capability boundary blocking ALL OS/FS/Net/Proc/SQLite primitives by default (`docs/design/FLP_VISION.md:133`, `docs/design/FLP_VISION.md:159`) | Stateful 6-archetype `MockWorld` (`DB`, `Broker`, `API`, `FS`, `KV`, `Clock/Env`) with `fail_closed: true` (`flp/core/mocks.blood:22-35`) | `core/package.blood:5` grants ambient `[.Fs, .Env, .Clock, .Process, .Net, .Stdio, .Scheduler]` plus omnipotent `AbiBridge` (`core/abi/bridge.blood:203-210`); `host_os.blood`, `host_libs_ext.blood`, and `git_fast.blood` execute real I/O with **zero per-VM capability sandbox interceptor** |
| **H12: Native VM-Dispatch 64 KiB Edge Bitmap** | Elisp bytecode path instrumentation incurred `175.75%-396.74%` overhead, while `EXPLAIN` + `Auto-Degrade` capped `N = 100,000` dumps to `82.5 KiB` (`100%` error retention); always-on `64 KiB` edge bitmap + Ball-Larus `path_id` counters MUST live inside native VM dispatch (`docs/design/FLP_VISION.md:135`, `docs/design/FLP_VISION.md:160`) | Budgeted snapshot engine (`SNAP_EDGE_BITMAP_BYTES = 65536u64`), `CauseSpan` 256-slot scalar ring, and `Auto-Degrade` state machine (`flp/core/snapshot.blood:12-27`) | Bloodmacs bytecode VM and x86-64 JIT dispatch have **zero** native `64 KiB` edge-bitmap slot, **zero** Ball-Larus `path_id` counter, and **zero** `CauseId` propagation register across hooks, `advice-add`, timers, and indirect `funcall` |

### Boundary Requirements Across All Six P4+ Vectors and Supervisor

| Platform Component (`docs/design/README.md:30-47`) | Required Core / Host Primitive | Current Status in Bloodmacs `core/` |
|---|---|---|
| **Supervisor** | Global host RAM/disk ceiling, live background task orchestration, cancellation, and shared DataLake RAM store | Partial: `TaskRegistry` exists (`core/os/scheduler.blood:30-38`) but has no live interactive submit path and no global RAM/disk quota enforcement |
| **Inspector** | Non-blocking parallel `meta.stats` and read-only external probes without freezing UI redisplay | Missing: interactive commands are single-threaded; `PoolTasks` only runs in batch mode (`cli/main_batch.blood:376-385`) |
| **Mutator** | `dry-run` blast-radius preview and fail-closed containment preventing accidental live writes during simulation | Missing: no VM/OS fail-closed capability gate (`H10`) or transactional rollback boundary (`H09`) |
| **Generator** | Streaming deterministic synthetic data generation feeding `fREPL` / `fSynth` without GC pauses | Partial: `flp/core/synth.blood` exists out-of-process; no zero-copy stream channel into Bloodmacs buffers or VM |
| **Lens** | Virtual read-only overlay projections (inline `fREPL` stickers, effect badges, table/graph views) with exact screen-to-byte mapping and `0` buffer mutation | Missing: `DisplayList` (`core/ui/redisplay.blood:225-279`) supports Emacs text properties/overlays but has no native virtual Lens projection hook |
| **AI-Native** | Outcome-first forked execution, visual overlay diffs, visible cursor, and background action timelapse | Missing: depends directly on `H09` COW fork, `H10` fail-closed auto-mocks, and Lens virtual overlays |
| **Language Pack (`fLP`)** | Native in-process attachment for `fLSP`, `fREPL`, `fRefactor`, `fSynth`, `fFormat` over live COW buffer snapshots and `H09`/`H10`/`H12` VM hooks | Disconnected: separate `flp/` workspace communicating only via `timeout bloodmacs -Q --batch` (`flp/elisp/repl_bridge.blood:88-100`) |

## Measured Profiles and Root Causes

All benchmark figures below are reproduced directly from `artifacts/audit/bloodmacs_arch_xray.json` (`live_profiles`) against unmodified GNU Emacs 32.0.50 Oracle on reproducible vanilla workloads.

| Reproducible Vanilla Profile | Bloodmacs | Oracle Emacs 32 | Time Ratio (`BM / Ora`) | Memory (`BM` vs `Ora` RSS) | Verified Root Cause (UI / OS / ABI / Libs / CLI) |
|---|---:|---:|---:|---|---|
| `cold_batch_Q` (`-Q --batch`) | `4.83 ms` | `15.42 ms` | `0.313x` | `38.78` vs `46.39 MiB` (`0.836x`) | Lazy `dlopen` for PGTK/SQLite/GnuTLS (`core/abi/c_bridge/pgtk_bridge.c:60-108`, `gnutls_bridge.c`, `sqlite_bridge.c`) avoids eager ELF constructors; fast `.bdmp` load |
| `pty_interactive_responsiveness` (`-Q -nw` first frame) | `9.51 ms` | `9.90 ms` | `0.961x` | N/A (live PTY latency) | Pure viewport-only `DisplayList` (`core/ui/redisplay.blood:225-279`) + `TtySession` ANSI diff (`core/ui/tty.blood:165-199`) outperforms Oracle first frame |
| `git_150_repos_head` (150 repos) | `7.69 ms` | `76.09 ms` | `0.101x` | `40.37` vs `47.04 MiB` (`0.858x`) | Zero-fork `os_layer.git_fast.try_fast_git` (`core/os/git_fast.blood:412-425`) replaces 150 `posix_spawnp` + `exec` cycles with direct `.git/HEAD` filesystem reads |
| `json_parse_10mb` (LSP payload) | `43.21 ms` | `95.79 ms` | `0.451x` | `79.12` vs `125.24 MiB` (`0.632x`) | AVX-512 `u8x64` structural scanner (`core/libs/json_simd.blood:11-48`) plus compact tagged Lisp allocations |
| `org_50mb_scan` (890k lines) | `26.61 ms` | `174.75 ms` | `0.152x` | `89.41` vs `93.51 MiB` (`0.956x`) | Native SIMD buffer scanning (`u8x64` / `u8x32`) avoiding legacy regex backtracking |
| `org_50k_overview` (50k lines) | `78.60 ms` | `161.40 ms` | `0.487x` | `83.14` vs `75.87 MiB` (`1.096x`) | Fast native scan, offset slightly by `+9.6%` RSS from interval/overlay slab overhead |
| `scan_1679_autoloads` (1,679 `.el` files) | `190.40 ms` | `283.16 ms` | `0.672x` | `58.45` vs `52.47 MiB` (`1.114x`) | `PoolTasks` parallel batch sharding (`cli/main_batch.blood:376-385`); `+11.4%` RSS caused by cloning full `Vm` + `HostState` per worker (`cli/main_batch.blood:85-160`) |
| `byte_compile_batch` (`cl-seq.el`) | `27.96 ms` | `40.78 ms` | `0.686x` | N/A | Fast bytecode emission and reader; single-threaded for single-file compilation |
| `elisp_benchmarks` regressions (`6/14` > `1.0x`: `map-closure`, `dhrystone`, `pidigits`, `listlen-tc`, `pack-unpack`, `elb-eieio`) | `1.169x-1.724x` | `1.000x` | `> 1.0x` | Up to `206.53` vs `53.08 MiB` (`3.891x` on `elb-eieio`) | Primarily VM/GC/JIT dispatch & allocation (detailed in `01-engine-compiler-bootstrap-forensics.md`), compounded at the ABI seam by `64`-slot `512 KiB` `BmJitFiberSlot` host-call trampolines (`core/abi/c_bridge/abi_trampoline.c:3780-3809`) |

### Cross-Cutting Root Causes

1. **Ambient FFI & Capability Monolith (`AbiBridge` + `abi_trampoline.c`):** Funneling `147` unrelated C exports through one `5,723`-LOC C file and one `extern service AbiBridge` turns every OS/UI/library call into an unconstrained syscall boundary. This single design choice simultaneously blocks `fLP` fail-closed containment (`H10`), entangles x86-64 JIT/module/thread fiber stacks, and prevents symmetric macOS/Windows backends.
2. **God-Object Host Glue (`89,184` LOC in-scope + `HostState`):** Concentrating Lisp subr validation, compatibility semantics, and 70+ mutable fields inside `HostState` (`core/host.blood:197-274`) and `4k-14k`-LOC `host_*.blood` files forces per-worker state cloning in `cli/main_batch.blood:85-160` (`+11.4%` RSS on `scan_1679_autoloads`), drives `Vec` allocation proliferation (`2,153` call sites workspace-wide), and prevents clean separation between Isotope Core and the Emacs Compatibility Layer.
3. **Half-Wired Multi-Core & Platform Hooks:** Bloodmacs already possesses formally verified scheduler invariants (`tests/d4-scheduler/scheduler_tests.blood:10-65`), a zero-wakeup `Poll`/`TimerHeap` loop, and an out-of-process `11.6k`-LOC `fLP` engine, yet lacks the narrow in-process seams (`H09`, `H10`, `H12`, interactive `TaskRegistry.submit`, and `DisplayList` Lens overlays) required to unify them without process spawning.

## Subsystem Disposition

Each in-scope subsystem receives an explicit disposition for Epic 3 (To-Be Isotope) so verified strengths are retained intact while every structural, portability, and platform-boundary defect is targeted directly.

| Subsystem / Component | Current Footprint | Disposition | Concrete Rationale & To-Be Boundary Requirement |
|---|---:|---|---|
| `core/ui/redisplay.blood` (`DisplayList`), `core/ui/tty.blood`, `core/ui/pgtk.blood` | `6,238` LOC | **Keep & Extend** | Proven viewport-only `DisplayList` (`9.51 ms` PTY first frame) and `CAIRO_FORMAT_A1` fringe packing; add compiler-enforced `@budget(max_heap_allocs: 0)`, virtual Lens overlay hooks (`fFormat`/`fREPL`), and split `redisplay.blood` (`4,987` LOC) below `1,500` LOC |
| `core/os/process.blood`, `timers.blood`, `git_fast.blood`, `net.blood`, `scheduler.blood` | `6,305` LOC | **Keep & Wire** | Proven `std.sys.Poll` + `TimerHeap` (`0.0 Hz` idle), `0.101x` zero-fork `git_fast`, and `pkg/verify`-proven `TaskRegistry`; wire live interactive `PoolTasks` submission and route all OS I/O through a fail-closed capability gate (`H10`) |
| `core/libs/json_simd.blood`, `sqlite_native.blood`, `treesit.blood`, `xml_bridge.blood`, `zlib_bridge.blood` | `4,219` LOC | **Keep** | Proven `0.451x` AVX-512 JSON parse and clean lazy-`dlopen` native bridges; retain behind narrow per-capability FFI traits |
| `core/libs/sqlite_bridge.blood` | `4,355` LOC | **Delete** | Legacy pure-Blood SQLite bridge superseded by `706`-LOC `sqlite_native.blood` + `sqlite_bridge.c`; carries `186` `Vec` alloc sites and duplicates state in `HostState` |
| `core/abi/c_bridge/pgtk_bridge.c`, `sqlite_bridge.c`, `gnutls_bridge.c` | `3,093` LOC | **Keep (Linux) & Abstract** | Zero raw `GdkEvent` offsets, lazy `dlopen`, Wayland ping pump, `GtkIMContext`, HiDPI; define a platform-neutral `DisplayBackend` contract so macOS (`AppKit`/`Metal`) and Windows (`Win32`/`Direct2D`) plug in beside Linux PGTK |
| `core/abi/c_bridge/abi_trampoline.c` + `core/abi/bridge.blood` | `6,611` LOC | **Refactor / Split** | Split the 10-subsystem `5,723`-LOC C monolith and omnipotent `AbiBridge` into narrow capability-scoped FFI services (`ModuleAbi`, `JitMem`, `TtySys`, `ProcSys`, `NetSys`, `TreeSitterSys`, `DbusSys`), isolating `emacs-module.h` stackful fibers inside the Compatibility Layer |
| `core/host_os*`, `core/host_ui*`, `core/host_tui*`, `core/host_libs*`, `core/host_redisplay.blood`, `core/host.blood` | `89,184` LOC | **Refactor / Isolate** | Decompose `4k-14k`-LOC god-objects and the monolithic `HostState` struct into `<= 1,500`-LOC domain modules inside an isolated Emacs Compatibility Layer, preserving unified `recursive-edit` and the 8 ms `preempt_micro_pump_slow` |
| `cli/*` (`15` files incl. `daemon.blood`, `main_batch.blood`, `gui_loop.blood`, `nw_loop.blood`) | `5,859` LOC | **Refactor** | Deduplicate Lisp-symbol helpers out of `cli/`, decouple daemon IPC from Linux PGTK polling and Unix-only `fork()`, and shrink `cli/` into a thin composition root wiring `PoolTasks`, display backend selection, and `fLP` host attachment |
| `flp/` + `docs/design/` Platform Boundary (`H09`, `H10`, `H12`) | `11,611` LOC (`flp/`) | **Integrate (First-Class)** | Replace external `timeout bloodmacs -Q --batch` spawning (`flp/elisp/repl_bridge.blood:88-100`) with first-class Isotope VM/Host contracts: `H09` COW fork + undo journal, `H10` fail-closed capability gate, `H12` native `64 KiB` edge bitmap + `CauseId`, and COW buffer snapshots for all 6 P4+ vectors |
