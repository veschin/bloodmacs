# As-Is GNU Emacs 32.0.50: Core Runtime, Text, Search, and OS/FFI (M1, M2, M3, M7)

This architectural blueprint dissects the non-UI execution foundation of GNU Emacs 32.0.50 across domains **M1** (Elisp runtime, reader, bytecode VM, native compilation, GC, pdumper), **M2** (buffers, gap editing, markers, text properties, overlays, coding, charsets), **M3** (regex, syntax tables, tree-sitter), and **M7** (file I/O, subprocesses, timers, cooperative threads, dynamic modules, and `emacsclient`).

Every section maintains a strict boundary between:

- **Outer Chemistry:** the observable Elisp primitives, dynamic hooks, binary formats, module ABI, and IPC protocols relied on by `emacs/lisp/` (`1,679` `.el` files, `2,040,513` LOC) and external packages.
- **Legacy C Nucleus:** the internal C data layouts, stop-the-world conservative GC, single-GIL cooperative scheduler, and `FD_SETSIZE` polling machinery that a clean-room engine may replace wholesale.

![Emacs Core Runtime, Text, and OS Execution Flow](diagrams/emacs-core-runtime-os.svg)

## Scope and Domain Coverage (M1, M2, M3, M7)

Across the full `152` `emacs/src/*.c` (`521,165` LOC), `98` `emacs/src/*.h` (`48,796` LOC), and `12` `emacs/lib-src/*.c` (`20,825` LOC) corpus recorded in `artifacts/audit/emacs32_arch_digest.json`, domains `M1`, `M2`, `M3`, and `M7` form the headless core engine. In a cold `-Q --batch` oracle session, this engine exposes `1,412` live C subrs, `3,906` live `.eln` native subrs, and `17,830` interned obarray symbols.

### Active V3-Passported C Files vs Omitted Active Linux C Files

| Domain | V3 Active C Files | V3 Active C LOC | Scanned `DEFUN`s | Scanned `DEFVAR`s | V3 Passports (Slices / FPs / Contracts) | Omitted Active Linux C Files |
|---|---:|---:|---:|---:|---|---|
| **M1** (Runtime, VM, GC, Native, Pdumper) | 13 | 52,121 | 395 | 145 | 37 / 360 / 323 | `bignum.c`, `doprnt.c`, `sort.c`, `vm-limit.c` |
| **M2** (Buffers, Text Props, Overlays, Coding) | 19 | 51,681 | 285 | 151 | 30 / 304 / 265 | `region-cache.c` |
| **M3** (Regex, Syntax, Tree-sitter) | 4 | 18,880 | 98 | 18 | 11 / 105 / 89 | none |
| **M7** (File I/O, Process, Timers, Threads, FFI) | 18 | 42,434 | 231 | 59 | 35 / 334 / 291 | `dynlib.c`, `gfilenotify.c`, `systhread.c` |
| **Total (M1+M2+M3+M7)** | **54** | **165,116** | **1,009** | **373** | **113 / 1,103 / 968** | **8 files (4,623 LOC, 4 DEFUNs)** |

### Reconciliation of Active Linux C Files Omitted from V3

V3's 80-file C passport set omitted `17` active Linux C files across the whole editor, of which `8` (`4,623` LOC, `4` `DEFUN`s) are mandatory runtime dependencies inside `M1`, `M2`, and `M7`:

| File | Domain | LOC | `DEFUN`s | Runtime Role and Verified Anchor |
|---|---|---:|---:|---|
| `emacs/src/bignum.c` | M1 | 618 | 0 | Wraps GNU GMP (`mpz_t mpz[5]` scratch pool at `emacs/src/bignum.c:37`, initialized in `init_bignum` at `emacs/src/bignum.c:52-68` and promoted via `make_bignum` at `emacs/src/bignum.c:112`) for every integer exceeding 62-bit fixnum bounds. |
| `emacs/src/doprnt.c` | M1 | 607 | 0 | Implements multibyte-aware `doprnt` string formatting (`emacs/src/doprnt.c:187`) invoked by `format`, `message`, and C-level diagnostic builders. |
| `emacs/src/sort.c` | M1 | 1,177 | 0 | Implements the stable `tim_sort` engine (`emacs/src/sort.c:1081`) called directly by `Fsort` (`emacs/src/fns.c:2448`) for lists and vectors. |
| `emacs/src/vm-limit.c` | M1 | 201 | 0 | Installs `check_memory_limits` (`emacs/src/vm-limit.c:131`) via `memory_warnings` (`emacs/src/vm-limit.c:192-197`, hooking `__after_morecore_hook`) to warn on `RLIMIT_AS`/`RLIMIT_DATA` exhaustion prior to hard `memory-full` signals. |
| `emacs/src/region-cache.c` | M2 | 789 | 0 | Maintains dirty vs known-clean buffer spans (`struct region_cache` at `emacs/src/region-cache.c:70`, `invalidate_region_cache` at `emacs/src/region-cache.c:464`, `know_region_cache` at `emacs/src/region-cache.c:672`) consumed by newline and bidirectional layout caches. |
| `emacs/src/dynlib.c` | M7 | 340 | 0 | Portable `dlopen`/`dlsym`/`dlclose` abstraction (`dynlib_open`, `dynlib_sym`, `dynlib_close` at `emacs/src/dynlib.c:277-320`) shared by native `.eln` units (`comp.c`), dynamic C modules (`emacs-module.c`), and tree-sitter grammars (`treesit.c`). |
| `emacs/src/gfilenotify.c` | M7 | 338 | 4 | GLib `GFileMonitor` backend (`dir_monitor_callback` at `emacs/src/gfilenotify.c:36`, `gfile-add-watch` at `emacs/src/gfilenotify.c:126` plus `gfile-rm-watch`, `gfile-valid-p`, `gfile-monitor-name`) used on desktop Linux builds as an alternative to `inotify.c`. |
| `emacs/src/systhread.c` | M7 | 553 | 0 | OS thread synchronization adapter (`sys_mutex_lock` at `emacs/src/systhread.c:139`, `sys_cond_wait` at `emacs/src/systhread.c:168`, `sys_thread_create` at `emacs/src/systhread.c:245`) wrapping POSIX `pthread` and Win32 primitives beneath `thread.c`. |

Additionally, `emacs/lib-src/emacsclient.c` (`2,532` LOC) defines the external daemon wire protocol (`main` at `emacs/lib-src/emacsclient.c:2162`, `set_local_socket` at `emacs/lib-src/emacsclient.c:1666-1703`, `set_tcp_socket` at `emacs/lib-src/emacsclient.c:1238`, and `send_to_emacs` at `emacs/lib-src/emacsclient.c:880`), while `emacs/lib-src/seccomp-filter.c` (`409` LOC) generates optional Linux BPF sandbox profiles for minimal batch executions.

## Outer Chemistry (Mandatory Compatibility Surface)

Unmodified `emacs/lisp/`, external MELPA/ELPA packages, tree-sitter grammars, and native dynamic C modules depend exclusively on the behavioral contracts summarized below. Replacing internal representations is safe if and only if these externally observable invariants hold bit-for-bit.

| Domain | Observable Contract Surface | Primary Anchors | Mandatory Invariants |
|---|---|---|---|
| **M1: Evaluation & Values** | Exact 62-bit fixnums with seamless GMP bignum promotion, dynamic (`specbind`) + lexical closures, `symbol-value`/`set` redirection, `obarray` interning, weak & custom hash tables, `load` / `readevalloop`, `condition-case` + `handler-bind`, `catch`/`throw`, `unwind-protect` | `emacs/src/eval.c:2612`, `emacs/src/eval.c:3178`, `emacs/src/data.c:1629`, `emacs/src/data.c:1688`, `emacs/src/lread.c:1071`, `emacs/src/lread.c:2164`, `emacs/src/fns.c:5758` | `eq` identity holds for fixnums and interned symbols (`intern_c_string_1` at `emacs/src/lread.c:4737`); variable watchers (`symbol_trapped_write`), buffer-local forwarding (`symbol_redirect`), and `post-gc-hook` (`emacs/src/alloc.c:5913-5917`) fire in exact order. |
| **M1: Bytecode, Native & Dump** | `.elc` bytecode format (`exec_byte_code`), `.eln` native compilation units (`load_comp_unit`), portable `.pdmp` image resurrection (`pdumper_load`), and process shutdown (`shut_down_emacs`) | `emacs/src/bytecode.c:484-515`, `emacs/src/comp.c:5245-5295`, `emacs/src/pdumper.c:5627-5670`, `emacs/src/emacs.c:1320`, `emacs/src/emacs.c:3100` | Bytecode and native `.eln` functions remain mutually callable through `funcall_general`; `dump-emacs-portable` preserves interned symbols, char-tables, hash tables, and loaded compilation unit metadata across cold startups. |
| **M2: Buffers & Metadata** | Unibyte raw-byte vs Emacs-internal multibyte encoding (preserving raw `0x80..0xFF` bytes without U+FFFD corruption), indirect buffer text sharing, sticky text properties, overlay priority & evaporation, undo boundaries, coding-system detection and conversion | `emacs/src/buffer.c:809`, `emacs/src/buffer.c:1908`, `emacs/src/buffer.c:3674`, `emacs/src/textprop.c:598`, `emacs/src/textprop.c:1334`, `emacs/src/coding.c:5675`, `emacs/src/coding.c:6510` | Indirect buffers (`make-indirect-buffer`) share underlying `struct buffer_text`, intervals, and markers while keeping independent `point`, narrowing (`begv`/`zv`), overlays, and buffer-local variables; `before-change-functions`, `after-change-functions`, and `first-change-hook` preserve exact arguments and call counts. |
| **M3: Search, Syntax & AST** | Emacs regex dialect (`\(`, `\|`, `\_<`, `\s-`, `\c`), `match-data` save/restore, `syntax-table` & `parse-partial-sexp` state vectors, incremental Tree-sitter parser queries and language loading | `emacs/src/regex-emacs.c:1757`, `emacs/src/regex-emacs.c:3475`, `emacs/src/syntax.c:2678`, `emacs/src/syntax.c:3198`, `emacs/src/treesit.c:818`, `emacs/src/treesit.c:1958` | Regex matching honors `case-fold-search`, buffer syntax tables, and `syntax-table` text properties (`parse-sexp-lookup-properties`); `treesit` loads shared grammar libraries dynamically via `treesit_load_language` and parses lazily on query. |
| **M7: OS, IPC, Libraries & FFI** | Magic `file-name-handler-alist` interception on all file ops, async subprocess/PTY/network/serial filters & sentinels, `inotify`/`gfilenotify`, native `sqlite`/`json`/`gnutls`, cooperative GIL threads, versioned `emacs_env_25`..`emacs_env_32` C module ABI, `emacsclient` daemon protocol | `emacs/src/fileio.c:378-403`, `emacs/src/fileio.c:4101`, `emacs/src/fileio.c:5506`, `emacs/src/process.c:1820`, `emacs/src/inotify.c:370`, `emacs/src/sqlite.c:280`, `emacs/src/json.c:1663`, `emacs/src/gnutls.c:1917`, `emacs/src/emacs-module.in.h:173-240`, `emacs/src/module-env-32.h:11-12` | Every file primitive consults `find-file-name-handler` unless masked by `inhibit-file-name-handlers`; Emacs 32 adds `canvas_data` (row-major ARGB32 pixel buffer pointer) in `module-env-32.h`; `emacsclient` negotiates UNIX (`$XDG_RUNTIME_DIR/emacs/<name>`) or TCP auth sockets via quoted line commands. |

### Key Surface Subtleties Verified in GNU Emacs 32.0.50

1. **Emacs 32 Module ABI Expansion:** `emacs/src/emacs-module.in.h:218-235` defines `struct emacs_env_32`, pulling in `emacs/src/module-env-32.h:11-12` (`uint32_t *(*canvas_data) (emacs_env *env, emacs_value canvas)`), which exposes direct row-major ARGB32 pixel access to dynamic modules while keeping `module-env-29.h` through `module-env-31.h` empty.
2. **Non-Unwinding `handler-bind`:** Alongside classic `condition-case` unwinding, `signal_or_quit` (`emacs/src/eval.c:2036-2040`) dispatches `HANDLER_BIND` callbacks dynamically *before* unwinding `specpdl`, allowing debuggers and callers to inspect the live call stack before deciding whether to propagate or recover.
3. **Dual File-Notify Backends on Linux:** Both `inotify.c` (`inotify_callback` at `emacs/src/inotify.c:327`) and `gfilenotify.c` (`dir_monitor_callback` at `emacs/src/gfilenotify.c:36`) exist in the active Linux source tree; Lisp `filenotify.el` selects whichever primitive set the binary compiled in.
4. **Built-in Native Parsers and TLS:** Emacs 32 embeds first-class C bindings for `sqlite3` (`sqlite-open` at `emacs/src/sqlite.c:280`, `sqlite-select` at `emacs/src/sqlite.c:579`), fast native JSON (`json-parse-string` at `emacs/src/json.c:1663`, `json-serialize` at `emacs/src/json.c:587`), and TLS (`gnutls-boot` at `emacs/src/gnutls.c:1917`), all operating directly on Emacs strings/buffers and raising standard Elisp signals on failure.

### Mandatory C-Triggered Hook Surface (`M1/M2/M7`)

Several Lisp hooks are invoked directly from C primitives rather than Elisp wrappers and form part of the non-negotiable Outer Chemistry:

| Hook Variable | Domain | Verified C Anchor | Trigger Semantics |
|---|---|---|---|
| `post-gc-hook` | M1 | `emacs/src/alloc.c:5913-5917` | Runs via `safe_run_hooks` after `gc_sweep` completes with GC inhibited. |
| `signal-hook-function` | M1 | `emacs/src/eval.c:1990-2001` | Intercepts non-OOM signals before `handlerlist` unwind (used by `edebug`). |
| `kill-emacs-hook` | M1 | `emacs/src/emacs.c:3536` | Runs during normal `kill-emacs` shutdown prior to `shut_down_emacs`. |
| `before-change-functions` | M2 | `emacs/src/insdel.c:2351-2353` | Runs before every buffer text edit with `(beg end)`. |
| `after-change-functions` | M2 | `emacs/src/insdel.c:2394-2447` | Runs after every buffer text edit with `(beg end old-len)`. |
| `first-change-hook` | M2 | `emacs/src/buffer.c:5774` | Fires once when an unmodified buffer transitions to modified state. |
| `change-major-mode-hook` | M2 | `emacs/src/buffer.c:6026` | Fires when `kill-all-local-variables` resets major-mode state. |
| `buffer-list-update-hook` | M2 | `emacs/src/buffer.c:561-566`, `emacs/src/buffer.c:6032` | Fires on buffer creation, bury, select, or kill unless `inhibit_buffer_hooks` is set. |
| `clone-indirect-buffer-hook` | M2 | `emacs/src/buffer.c:6063` | Fires after `make-indirect-buffer` creates an indirect buffer view. |
| `inhibit-point-motion-hooks` | M2 | `emacs/src/intervals.c:1939` | Gates legacy `point-entered`/`point-left` interval motion callbacks. |

## Legacy C Nucleus (Replaceable Internals)

Beneath the Outer Chemistry sits a four-decade-old C nucleus whose internal memory structures, control-flow mechanisms, and global locks are completely opaque to well-behaved Elisp packages.

| Subsystem | Legacy C Implementation Mechanism | Verified Source Anchor | Architectural Liability |
|---|---|---|---|
| **Tagged Values & Symbols** | 3-bit LSB tagged `Lisp_Object` (`Symbol=0`, `Int0=2`/`Int1=6`, `Cons=3`, `String=4`, `Vectorlike=5`, `Float=7`), `enum pvec_type` pseudovector headers, and 4-mode `symbol_redirect` (`PLAINVAL`, `VARALIAS`, `LOCALIZED`, `FORWARDED`) | `emacs/src/lisp.h:507-534`, `emacs/src/lisp.h:784-843`, `emacs/src/lisp.h:993` | Pointer-tagged C allocations fragment across per-type block pools, precluding compacting/generational moving GC and forcing raw pointer-range checks during conservative stack scans. |
| **Dynamic Binding & Handlers** | Per-thread `union specbinding` stack (`specpdl`) and C-stack-resident `struct handler` chain unwound via `sys_setjmp`/`sys_longjmp` | `emacs/src/lisp.h:3601-3636`, `emacs/src/lisp.h:3868`, `emacs/src/thread.h:62-135`, `emacs/src/eval.c:3687`, `emacs/src/eval.c:3971` | Non-local exits unwind native C stack frames directly via `longjmp`, locking Lisp control flow to OS C stacks and preventing lightweight fibers or stackless resumption. |
| **Bytecode & Native Comp** | Direct-threaded computed-goto C interpreter (`exec_byte_code` + `bc_frame` stack, `CASE (Bvarref)` dispatch) plus ahead-of-time LIMPLE-to-`libgccjit` DSOs (`.eln`) loaded via `dlopen` | `emacs/src/bytecode.c:484-515`, `emacs/src/bytecode.c:584-596`, `emacs/src/bytecode.c:624-629`, `emacs/src/comp.c:2230`, `emacs/src/comp.c:5245-5295` | `.eln` DSOs embed static relocation tables (`d_reloc`, `f_reloc`) that cannot be safely rewritten if `dlopen` returns an already-resident handle; `libgccjit` compilation is heavy AOT without runtime type feedback. |
| **Stop-the-World GC & Pdumper** | Non-moving mark-and-sweep collector with conservative C stack scanning (`mark_maybe_pointer`) and whole-heap `gc_sweep`; `pdumper` maps a flat image with boot-time `dump_do_dump_relocation` and separate dump mark bitsets | `emacs/src/alloc.c:4780`, `emacs/src/alloc.c:5706-5738`, `emacs/src/alloc.c:6654`, `emacs/src/alloc.c:7026`, `emacs/src/pdumper.c:361`, `emacs/src/pdumper.c:5349` | Pause duration scales linearly with live heap and C stack depth; conservative pinning retains dead subgraphs; dump relocation dirties CoW pages during cold startup. |
| **Buffer, Markers & Intervals** | Contiguous `malloc` gap buffer (`struct buffer_text`), singly-linked marker list (`struct Lisp_Marker *markers`), weight-balanced `struct interval` tree for text properties, and Red-Black `struct itree_tree` with lazy `offset`/`otick` for overlays | `emacs/src/buffer.h:244-305`, `emacs/src/buffer.h:328`, `emacs/src/buffer.h:728`, `emacs/src/insdel.c:94`, `emacs/src/insdel.c:611`, `emacs/src/intervals.h:29-66`, `emacs/src/itree.h:40-101` | Distant edits trigger `memmove` in `move_gap_both`; marker updates traverse $O(M)$ linked nodes per edit; text properties and overlays duplicate interval indexing in two incompatible tree implementations. |
| **Regex & Syntax Global State** | Backtracking NFA interpreter (`re_match_2_internal`) with 4x exponential failure stack (`GROW_FAIL_STACK`); process-global mutable `struct gl_state_s gl_state` for syntax table caching | `emacs/src/regex-emacs.c:965-1019`, `emacs/src/regex-emacs.c:4465`, `emacs/src/syntax.c:207`, `emacs/src/syntax.c:335` | Pathological patterns exhaust `emacs_re_max_failures` and abort matching (`return -2`); global `gl_state` prevents concurrent or re-entrant syntax analysis across buffers. |
| **Process Mux & GIL Threads** | Single-GIL cooperative threads (`acquire_global_lock`/`release_global_lock`) releasing the lock only inside `really_call_select`; `pselect` over static `FD_SETSIZE` arrays (`chan_process[FD_SETSIZE]`); `SIGALRM`-driven `atimer`s | `emacs/src/process.c:304-319`, `emacs/src/process.c:5596-5613`, `emacs/src/atimer.c:111`, `emacs/src/atimer.c:453`, `emacs/src/thread.c:83`, `emacs/src/thread.c:160`, `emacs/src/thread.c:623-678` | Hard `FD_SETSIZE` (typically `1024`) FD cap; $O(\text{max\_fd})$ `fd_set` marshaling per poll; zero multi-core Elisp parallelism; `SIGALRM` interrupts mandate `block_input()` brackets throughout C code. |

### Memory Pools and Allocator Segregation (`alloc.c` + `pdumper.c`)

Emacs segregates Lisp heap objects into distinct fixed-type C block allocators rather than a unified bump-allocated nursery:

- **Cons cells (`struct cons_block` at `emacs/src/alloc.c:2472`):** Allocated in page-aligned arrays threaded onto a singly-linked free list; GC marks individual cells in-place and sweeps entire blocks back onto the free list.
- **Strings (`struct string_block` at `emacs/src/alloc.c:1368`):** Separates fixed-size `Lisp_String` headers from variable-length `sdata` byte arenas, compacting live string byte data during `gc_sweep` while leaving headers pinned.
- **Vectors & Pseudovectors (`struct vector_block` at `emacs/src/alloc.c:2779`, `allocate_vectorlike` at `emacs/src/alloc.c:3281`):** Small vectors pack into shared blocks while large vectors, buffers, hash tables, processes, and threads allocate directly from system `malloc` and link into the sweep chain.
- **Intervals (`make_interval` at `emacs/src/alloc.c:1200`):** Text-property tree nodes occupy a dedicated block pool separate from both `Lisp_Cons` and `struct itree_node` overlays.
- **Portable Dump Pages (`pdumper_load` at `emacs/src/pdumper.c:5627-5670`):** Objects baked into `.pdmp` live outside normal allocator blocks in `mmap`-backed hot/cold segments tracked by separate external mark bitsets (`mark_bits[2]`), so GC never frees or relocates dumped objects.

## State Machines, Memory, and Execution Flows

### 1. Startup, Dump Resurrection, and Dual Execution Dispatch (M1)

Process startup enters `main` (`emacs/src/emacs.c:1320`), parses early flags, and calls `pdumper_load` (`emacs/src/pdumper.c:5627-5670`) to map the pre-dumped `.pdmp` universe. `pdumper_load` validates `struct dump_header` (`emacs/src/pdumper.c:361`), maps read-only and private copy-on-write sections, initializes two dump GC mark bitsets (`mark_bits[2]`), and executes `dump_do_dump_relocation` (`emacs/src/pdumper.c:5349`) to rebase all internal Lisp pointers and C function pointers to the current ASLR base address.

Native `.eln` units resurrected from the dump or loaded dynamically via `Fload` (`emacs/src/lread.c:1071`) execute `load_comp_unit` (`emacs/src/comp.c:5245-5295`):

1. Resolves compilation unit metadata via `dynlib_sym` (`emacs/src/dynlib.c:291`).
2. Checks `comp_u->loaded_once` (`emacs/src/comp.c:5265-5279`) so repeat `dlopen` loads never clobber live static relocation pointers (`d_reloc`) held in active stack registers.
3. Guards recursive loads with `record_unwind_protect (unset_cu_load_ongoing, ...)` (`emacs/src/comp.c:5283-5287`), refreshes `freloc_check_fill`, and runs `top_level_run` or `late_top_level_run`.

During execution, `eval_sub` (`emacs/src/eval.c:2612`) evaluates interpreted AST forms and routes all function applications through `funcall_general` (`emacs/src/eval.c:3178`):

- **C primitives (`Lisp_Subr`):** direct indirect call into compiled C `DEFUN`s (`1,412` live in `-Q --batch`).
- **Bytecode closures:** invokes `exec_byte_code` (`emacs/src/bytecode.c:484-515`), allocating a `bc_frame` sized by `maxdepth` and executing computed-goto opcodes (`emacs/src/bytecode.c:584-596`, `emacs/src/bytecode.c:624-629`).
- **Native `.eln` subrs:** invokes `libgccjit`-emitted machine code (`3,906` live in `-Q --batch`) compiled from LIMPLE IR (`emit_limple_insn` at `emacs/src/comp.c:2230`).

Symbol reads (`find_symbol_value` at `emacs/src/data.c:1629`) and writes (`set_internal` at `emacs/src/data.c:1688`) dispatch on the 2-bit `symbol_redirect` enum (`emacs/src/lisp.h:784-790`), chasing `SYMBOL_VARALIAS` chains, resolving buffer-local `blv` cells, forwarding to C globals/buffer slots via `lispfwd`, and triggering variable watchers whenever `trapped_write == SYMBOL_TRAPPED_WRITE` (`emacs/src/lisp.h:792-797`).

### 2. Buffer Mutation, Hook Ordering, and Tree-sitter Synchronization (M2+M3)

Every buffer insertion (`insert_1_both` at `emacs/src/insdel.c:897`) or deletion (`del_range_2` at `emacs/src/insdel.c:2004`) traverses a strict seven-stage state machine:

| Step | Operation | Verified Anchor | Side Effects and Invariants |
|---|---|---|---|
| **1** | Pre-edit authorization & lock check | `emacs/src/insdel.c:2138` | `prepare_to_modify_buffer_1` checks `buffer-read-only`, interval `write_protect` (`emacs/src/intervals.h:60`), file lock status, and triggers `first-change-hook` on clean-to-dirty transition. |
| **2** | Fire `before-change-functions` | `emacs/src/insdel.c:2351-2353` | Calls registered hooks with `(beg end)` unless `inhibit-modification-hooks` is non-nil; hooks that signal errors are removed from the list to prevent infinite edit wedges. |
| **3** | Reposition and grow gap | `emacs/src/insdel.c:94`, `emacs/src/insdel.c:611` | `move_gap_both` shifts buffer bytes across the distance to `charpos`/`bytepos`; `make_gap_1` reallocates the buffer payload if `gap_size < nbytes` (protected from GC shrinking via `inhibit_shrinking` at `emacs/src/buffer.h:304`). |
| **4** | Update coordinates, metadata & caches | `emacs/src/buffer.h:299`, `emacs/src/intervals.h:29-66`, `emacs/src/itree.h:85-101`, `emacs/src/region-cache.c:464` | Walks `struct buffer_text.markers` singly-linked list, updates weight-balanced `struct interval` `total_length`, shifts Red-Black overlay subtrees lazily via `itree_tree.otick` + `offset`, invalidates `region_cache`, and narrows `beg_unchanged`/`end_unchanged` (`emacs/src/buffer.h:275`). |
| **5** | Record undo & Tree-sitter delta | `emacs/src/buffer.h:754`, `emacs/src/treesit.c:1601-1615` | Appends undo deltas to `undo_list_` (unless `undo_list == t`) and calls `treesit_record_change` to deliver byte and line/column edit ranges to every attached parser without reparsing synchronously. |
| **6** | Fire `after-change-functions` | `emacs/src/insdel.c:2394-2447` | `signal_after_change` invokes hooks with `(beg end old-len)` and manages `combine_after_change_calls` coalescing boundaries. |
| **7** | Lazy downstream consumption | `emacs/src/treesit.c:1685`, `emacs/src/treesit.c:1958`, `emacs/src/coding.c:7386`, `emacs/src/coding.c:7806` | `treesit_ensure_parsed` synchronizes visible ranges (`treesit_sync_visible_region`) and invokes `ts_parser_parse` only on AST query; file and process I/O boundaries run `decode_coding` and `encode_coding`. |

### 3. Multibyte Coordinates, Char-Tables, and Coding Pipeline (M2)

`struct buffer_text` (`emacs/src/buffer.h:244-275`) maintains parallel character and byte coordinates (`gpt`/`gpt_byte`, `z`/`z_byte`, `gap_size`) alongside four distinct modification counters:

- `modiff`: incremented on every logical text or property mutation; compared against `save_modiff` to determine buffer-modified status.
- `chars_modiff`: updated strictly on character edits, letting text-property changes skip character-only caches.
- `overlay_modiff`: updated on overlay geometry or property edits to drive redisplay invalidation independently of text edits.
- `compact`: records the `modiff` value at the last `compact_buffer` pass during GC.

Character property dispatch (syntax classes, case tables, category tables, translation tables) resolves 22-bit Emacs character codes (`0..0x3FFFFF`, including raw 8-bit bytes `0x3FFF80..0x3FFFFF`) through four-level trie `char-table` objects (`make-char-table` at `emacs/src/chartab.c:106`, `char_table_ref` at `emacs/src/chartab.c:228`) and dynamically registered `charset` tables (`define-charset-internal` at `emacs/src/charset.c:839`). At every file, subprocess, or clipboard boundary, `setup_coding_system` (`emacs/src/coding.c:5675`) configures a `struct coding_system` state machine that optionally runs `detect_coding` (`emacs/src/coding.c:6510`) before streaming chunks through `decode_coding` (`emacs/src/coding.c:7386`) or `encode_coding` (`emacs/src/coding.c:7806`).

### 4. OS Event Loop, File-Name Handlers, Cooperative GIL, and Daemon IPC (M7)

`wait_reading_process_output` (`emacs/src/process.c:5390`) orchestrates asynchronous process I/O, network sockets, file notifications, and timer wakeups:

1. **FD Set Construction:** Copies active descriptor masks and clears `child_signal_read_fd` (`emacs/src/process.c:5596-5600`) after asserting `fd < FD_SETSIZE`.
2. **GIL Release & Blocking Wait:** Calls `thread_select (pselect, ...)` (`emacs/src/process.c:5602-5606`). Inside `thread_select` (`emacs/src/thread.c:653-678`), `flush_stack_call_func` spills callee-saved registers onto the C stack so GC can scan the blocked thread, calls `really_call_select` (`emacs/src/thread.c:623-650`), drops the global lock (`release_global_lock` at `emacs/src/thread.c:83`), blocks in `pselect`, and re-acquires the lock (`acquire_global_lock` at `emacs/src/thread.c:160`) before resuming Lisp.
3. **Output Dispatch & Coding:** `read_and_dispose_of_process_output` (`emacs/src/process.c:6584`) reads chunks (optionally coalesced via `adaptive_read_buffering` at `emacs/src/process.h:160`), decodes bytes through `proc_decode_coding_system[fd]` (`emacs/src/process.c:319`), and invokes either the Lisp process filter or direct buffer insertion. Writes flow out through `send_process` (`emacs/src/process.c:6778`).
4. **Subprocess Spawning:** Synchronous `call_process` (`emacs/src/callproc.c:356`) and asynchronous `make-process` (`emacs/src/process.c:1820`) prefer `posix_spawn` (`emacs_posix_spawn_init_actions` at `emacs/src/callproc.c:1331`, `emacs_spawn` at `emacs/src/callproc.c:1444`) to avoid copying multi-hundred-megabyte page tables during `fork`.
5. **Dynamic C Module Boundary:** `module-load` (`emacs/src/emacs-module.c:1233`) loads shared objects via `dynlib_open` (`emacs/src/dynlib.c:277`), resolves `emacs_module_init` (`emacs/src/emacs-module.in.h:238`), and passes `struct emacs_runtime` (`emacs/src/emacs-module.in.h:81`). Every callback verifies GIL ownership (`module_assert_thread` at `emacs/src/emacs-module.c:1375`) and traps Lisp signals/throws into `env` status fields (`module_handle_nonlocal_exit` at `emacs/src/emacs-module.c:1686`).
6. **Magic File-Name Handler Dispatch:** Every file operation (`insert-file-contents` at `emacs/src/fileio.c:4101`, `write-region` at `emacs/src/fileio.c:5506`, stat, rename, delete) calls `find-file-name-handler` (`emacs/src/fileio.c:378-403`), scanning `Vfile_name_handler_alist` regexps while skipping handlers listed in `Vinhibit_file_name_handlers` whenever `operation` equals `Vinhibit_file_name_operation` (`emacs/src/fileio.c:398-399`). This single interception point enables TRAMP, archive-mode, and compressed-file I/O purely in Elisp.
7. **Daemon IPC (`emacsclient`):** External clients (`emacs/lib-src/emacsclient.c:2162`) connect over UNIX domain sockets via `set_local_socket` (`emacs/lib-src/emacsclient.c:1666-1703`, preferring `$XDG_RUNTIME_DIR/emacs/<name>` before `$TMPDIR`) or authenticated TCP via `set_tcp_socket` (`emacs/lib-src/emacsclient.c:1238`), streaming escaped commands (`-eval`, `-file`, `-tty`) through `send_to_emacs` (`emacs/lib-src/emacsclient.c:880`) directly into the daemon's `process.c` network server filter.

## Failure, Signal, Quit, and GC Semantics

Emacs enforces hard non-reentrancy boundaries across asynchronous input, signals, garbage collection, and foreign module frames. Violating these invariants causes immediate process aborts rather than recoverable errors.

| Mechanism | Trigger & Check Points | Exact Control-Flow Semantics | Hard Invariants / Failure Modes |
|---|---|---|---|
| **Cooperative Quit (`C-g`)** | Async input sets `Vquit_flag`; polled by `maybe_quit` at bytecode backward branches (`emacs/src/bytecode.c:784`, `emacs/src/bytecode.c:869`), `eval_sub`, and I/O loops | `probably_quit` (`emacs/src/eval.c:1912-1920`) inhibits GC, checks `!NILP(Vquit_flag) && NILP(Vinhibit_quit)`, and calls `process_quit_flag` (`emacs/src/eval.c:1900-1909`), which dispatches `kill-emacs`, `throw-on-input`, or `quit ()` | While `Vinhibit_quit` is non-nil, `Vquit_flag` stays latched until quit is uninhibited; `pending_signals` drains queued async signal handlers at the same safe point. |
| **Error Signaling & `handler-bind`** | `Fsignal` (`emacs/src/eval.c:1922-1953`) or C `xsignal*` enters `signal_or_quit` (`emacs/src/eval.c:1986-2040`) | Invokes `Vsignal_hook_function` (unless OOM), resolves `error-conditions` plist, records `Vsignaling_function`, executes matching `HANDLER_BIND` callbacks *in place without unwinding*, then unwinds `specpdl` via `unbind_to` (`emacs/src/eval.c:3971`) to the matching `CONDITION_CASE` / `CATCHER_ALL` | **Hard abort** (`emacs_abort ()`) if `gc_in_progress || waiting_for_input` at `emacs/src/eval.c:1986-1987`; unhandled signals in `noninteractive` batch mode exit with non-zero status. |
| **Stop-the-World GC** | Allocation counter `consing_until_gc <= 0` at safe points or explicit `garbage-collect` (`emacs/src/alloc.c:5706-5917`) | Compacts buffer gaps (`compact_buffer`), sets `consing_until_gc = HI_THRESHOLD`, marks static roots, all thread stacks (`mark_maybe_pointer` at `emacs/src/alloc.c:4780`), buffers, terminals, and display roots (`mark_object` at `emacs/src/alloc.c:6654`), compacts font caches & `undo_list`, queues `doomed_finalizers`, sweeps weak tables (`mark_and_sweep_weak_table_contents`), runs `gc_sweep` (`emacs/src/alloc.c:7026`), runs finalizers, and runs `post-gc-hook` (`emacs/src/alloc.c:5913-5917`) with GC inhibited | Any Lisp evaluation or `Fsignal` while `gc_in_progress` is fatal; pre-allocated `Vmemory_full` suppresses echo-area `push_message` consing during OOM GC (`emacs/src/alloc.c:5742-5748`); `vm-limit.c` (`emacs/src/vm-limit.c:131`) warns before hard allocation failure. |
| **Async Timers & Child Signals** | `SIGALRM` via `setitimer`/`timer_create` (`emacs/src/atimer.c:111`), `SIGCHLD` via self-pipe `child_signal_read_fd` (`emacs/src/process.c:5596`) | Signal handler records pending timers; `do_pending_atimers` (`emacs/src/atimer.c:453`) runs callbacks only when `input_blocked_p ()` is false | Lisp execution inside POSIX signal handlers is strictly forbidden; C code mutating heap or display structures must bracket critical sections with `block_input()`/`unblock_input()`. |
| **Dynamic Module Isolation** | Any `emacs_env` call from a loaded `.so` (`emacs/src/emacs-module.c:1375`, `emacs/src/emacs-module.c:1686`) | `module_assert_thread` verifies GIL ownership; `internal_catch` and `internal_condition_case` (`emacs/src/eval.c:1406`, `emacs/src/eval.c:1723`) capture non-local exits into `env` slots so `longjmp` never unwinds across foreign C/Rust/C++ frames | Invoking `emacs_env` from a non-GIL worker thread aborts immediately; modules must check `non_local_exit_check` after every API call or subsequent calls become no-ops. |

### Unwind-Protect and `specpdl` Cleanup Guarantees

Every dynamic binding, `save-excursion`, `unwind-protect`, and internal C cleanup guard pushes a typed frame onto the per-thread `specpdl` stack (`union specbinding` at `emacs/src/lisp.h:3601-3636`, rooted via `struct thread_state.m_specpdl` at `emacs/src/thread.h:130-135`):

- **Exact LIFO Restoration (`unbind_to` at `emacs/src/eval.c:3971`):** Both normal returns and non-local exits (`Fsignal`, `Fthrow`, `quit`) pop `specpdl` entries in strict reverse order, restoring dynamic variables (`specbind` at `emacs/src/eval.c:3687`), buffer excursions (`unwind_excursion`), and C resource pointers (`unwind_ptr` / `unwind_int` / `unwind_intmax`).
- **GC Rooting of In-Flight Unwind State:** Because GC can trigger while `specpdl` holds live Lisp arguments or C heap structures referencing Lisp objects, `unwind_array` and `unwind_ptr.mark` callbacks (`emacs/src/lisp.h:3612-3622`) participate directly in `garbage_collect` root marking.
- **Quit Suppression During Cleanup:** `unbind_to` temporarily inhibits `quit` while executing cleanup forms so that a second `C-g` cannot abandon partially restored dynamic bindings or leave locks/buffers corrupted.
- **Thread Exit Propagation:** When a secondary thread terminates with an uncaught signal (`run_thread` at `emacs/src/thread.c:780`), its `struct thread_state` latches `error_symbol` and `error_data` (`emacs/src/thread.h:85-86`) rather than crashing the process, re-signaling only if another thread joins it.

## Structural Bottlenecks

Six structural bottlenecks in the GNU Emacs 32.0.50 `M1+M2+M3+M7` nucleus impose hard ceilings on interactive latency, throughput, and scalability:

| ID | Bottleneck | Root Mechanism & Verified Citation | Observable Impact |
|---|---|---|---|
| **E1-SB1** | **Stop-the-World Non-Generational Conservative GC** | `garbage_collect` (`emacs/src/alloc.c:5706-5867`) traces the entire live heap plus conservative C stacks (`mark_maybe_pointer` at `emacs/src/alloc.c:4780`) and sweeps every allocator block (`gc_sweep` at `emacs/src/alloc.c:7026`) while `gc_in_progress` freezes all execution and redisplay. | Multi-hundred-millisecond UI pauses in long-lived sessions (`100+` MiB live objects), driving users to raise `gc-cons-threshold` at the cost of severe RSS bloat. |
| **E1-SB2** | **Single Global Interpreter Lock (Cooperative Threads)** | `acquire_global_lock` / `release_global_lock` (`emacs/src/thread.c:83`, `emacs/src/thread.c:160`) serialize all Elisp execution; threads yield only explicitly (`thread-yield` at `emacs/src/thread.c:753`) or while blocked inside `thread_select` (`emacs/src/thread.c:653-678`). | CPU-bound Lisp workloads (LSP JSON decoding, large file parsing, byte-compilation, syntax scanning) block keystrokes on 1 core while all other CPU cores sit idle. |
| **E1-SB3** | **Gap Buffer `memmove` & $O(M)$ Marker Traversal** | `move_gap_both` (`emacs/src/insdel.c:94`) shifts contiguous bytes across edit distance, `make_gap_1` (`emacs/src/insdel.c:611`) reallocates the entire buffer, and `struct buffer_text.markers` (`emacs/src/buffer.h:299`) is a singly-linked list scanned on every edit. | Quadratic edit degradation on large (`>10` MiB) buffers with alternating distant edits or thousands of live markers (diagnostics, folding ranges, org headings). |
| **E1-SB4** | **`FD_SETSIZE` Ceiling & $O(N)$ `pselect` Polling** | Static `FD_SETSIZE`-bounded process arrays (`emacs/src/process.c:304-319`, `emacs/src/process.c:5597`) and full `fd_set` marshaling on every `wait_reading_process_output` iteration (`emacs/src/process.c:5602-5606`). | Hard ceiling of `1024` managed FDs on standard glibc Linux builds and linear poll-set rebuild overhead under high LSP, socket, and async subprocess fanout. |
| **E1-SB5** | **Backtracking NFA Regex & Process-Global `gl_state`** | `re_match_2_internal` (`emacs/src/regex-emacs.c:4465`) allocates an exponentially growing failure stack (`GROW_FAIL_STACK` at `emacs/src/regex-emacs.c:965-1019`); `syntax.c` stores active parse state in global `gl_state` (`emacs/src/syntax.c:207`). | Minified single-line files trigger catastrophic regex backtracking or failure-stack overflow (`return -2`), while global `gl_state` forbids parallel buffer analysis. |
| **E1-SB6** | **Heavy AOT `.eln` Toolchain & Non-Relocatable `dlopen` Units** | `comp.c` relies on out-of-band `libgccjit` compilation (`emacs/src/comp.c:2230`) producing OS shared libraries whose static relocation pointers (`emacs/src/comp.c:5265-5279`) cannot be hot-patched once `dlopen` caches the handle. | High compilation latency, disk footprint, and RSS overhead across hundreds of `.eln` DSOs (`3,906` `.eln` subrs in `-Q --batch`) with no runtime inline caching or adaptive tiering. |

### Architectural Boundary Takeaways for Downstream Epics

- **Separability:** All six bottlenecks (`E1-SB1`..`E1-SB6`) live strictly inside the **Legacy C Nucleus**; none of their internal C structs (`struct cons_block`, `struct buffer_text`, `chan_process[FD_SETSIZE]`, `gl_state`, or `libgccjit` `.eln` relocations) are part of the Elisp Outer Chemistry.
- **Exact Preservation Targets:** Any replacement runtime must preserve 62-bit fixnum + GMP bignum transparency, raw-byte multibyte preservation, indirect buffer text sharing, the exact 7-stage `insdel` hook ordering, `file-name-handler-alist` interception, `handler-bind` non-unwinding dispatch, and the `emacs_env_25`..`emacs_env_32` C module ABI.
- **Parallelism Prerequisite:** Eliminating `E1-SB2` and `E1-SB5` requires isolating mutable buffer/syntax/GC state from process-global C variables (`gl_state`, `specpdl`, `gc_in_progress`) while keeping Elisp-visible single-buffer mutation semantics deterministic.
