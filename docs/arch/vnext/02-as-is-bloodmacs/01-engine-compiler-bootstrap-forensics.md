# As-Is Bloodmacs Forensics: Engine, Compiler, Bootstrap, Editor, and Text

This architectural forensic audit dissects the core execution, compilation, bootstrap, memory, text, and search subsystems of As-Is Bloodmacs (`Blood 0.0.22`). Every structural inventory count, language-feature census figure, and benchmark ratio is grounded directly in the machine-extracted X-ray (`artifacts/audit/bloodmacs_arch_xray.json`) and live-verified Blood source files.

![Bloodmacs Engine, Compiler, and Bootstrap Pipeline](diagrams/bloodmacs-engine-pipeline.svg)

## Scope (core/runtime, core/compiler, compiler, vm, bootstrap, core/editor, core/text)

Across the `5` production workspace packages (`130` files, `289,442` LOC total), the headless engine, compilation, bootstrap, and text-processing subsystems span `54` `.blood` files totaling `125,634` LOC (`43.4%` of production code), `954` `Vec.new`/`Vec.with_capacity` allocation call sites (out of `2,153` workspace-wide), and `25` oversized files exceeding the `1,500`-LOC maintainability cap.

| Subsystem | Package | Files | Total LOC | `Vec` Alloc Sites | Files `>1,500` LOC | CLI Reachability & Largest Files |
|---|---|---:|---:|---:|---:|---|
| **`core/runtime`** | `core` | 21 | 71,852 | 454 | 14 | Live; `bytecode.blood` (`21,236`), `eval.blood` (`7,894`), `subr_fns.blood` (`5,092`), `gc.blood` (`4,928`), `load.blood` (`4,650`) |
| **`core/compiler`** | `core` | 3 | 16,144 | 93 | 2 | Live; `jit_x64.blood` (`9,905`), `native_comp.blood` (`5,249`), `aot_cache.blood` (`990`) |
| **`compiler/`** | `compiler` | 8 | 7,714 | 76 | 1 | **Phantom dep** in `cli/package.blood:8` (`0` CLI call sites); `frontend.blood` (`2,312`), `codegen.blood` (`1,457`), `opt.blood` (`1,237`) |
| **`vm/`** | `vm` | 3 | 663 | 2 | 0 | **Unreachable** (`reachable_from_cli: false`); `bytecode.blood` (`425`), `elc_loader.blood` (`229`), `package.blood` (`9`) |
| **`bootstrap/`** | `bootstrap` | 3 | 3,792 | 111 | 1 | Live; `dump.blood` (`3,248`, `109` `Vec` alloc sites), `loadup.blood` (`535`), `package.blood` (`9`) |
| **`core/editor`** | `core` | 11 | 18,710 | 158 | 6 | Live; `regex.blood` (`3,982`), `syntax.blood` (`2,953`), `intervals.blood` (`2,521`), `buffer.blood` (`2,198`), `overlay.blood` (`1,729`), `gap.blood` (`1,616`) |
| **`core/text`** | `core` | 5 | 6,759 | 60 | 1 | Live; `coding_full.blood` (`2,780`), `bidi.blood` (`1,336`), `unicode_props.blood` (`1,273`), `ccl.blood` (`1,171`), `tables_data.blood` (`199`) |
| **Scope Total** | **4 pkgs** | **54** | **125,634** | **954** | **25** | **`43.4%` of `289,442` total workspace LOC (`130` files)** |

### Unwired & Phantom Packages Uncovered by X-Ray

1. **Phantom `compiler/` Dependency (`7,714` LOC):** `cli/package.blood:7-10` declares `compiler` (`compiler/package.blood:1-9`) as a workspace dependency, causing package-graph reachability scans to mark it `reachable_from_cli: true`. In reality, static call-graph inspection shows **zero** call sites to `compiler.frontend`, `compiler.ir`, `compiler.opt`, `compiler.codegen`, `compiler.elc_emit`, or `compiler.diag` anywhere in `cli/`, `core/`, or `bootstrap/`. All live batch byte-compilation executes unmodified GNU Emacs `emacs/lisp/emacs-lisp/bytecomp.el` on top of Bloodmacs' Elisp VM, while `compiler/` (`compiler/ir.blood:32-40`, `compiler/diag.blood:290-361`) is exercised exclusively by legacy unit tests (`tests/compiler/`, `tests/mvp2-compiler/`, `tests/mvp3-p0-exit/`).
2. **Completely Dead `vm/` Package (`663` LOC):** `vm/package.blood:1-9` is omitted from `cli/package.blood:6-11` (`reachable_from_cli: false`). Both `vm/bytecode.blood:382-418` and `vm/elc_loader.blood:181-225` are obsolete forwarding wrappers around `core/runtime/bytecode.blood` and `core/runtime/elc_loader.blood`, invoked only by `tests/vm-bytecode/` and `tests/mvp2-compiler/`.
3. **Oversized Monolith Concentration:** Almost half (`25` of `54`) of the files in engine scope exceed the `1,500`-LOC maintainability ceiling. Five engine files alone — `core/runtime/bytecode.blood` (`21,236` LOC), `core/compiler/jit_x64.blood` (`9,905` LOC), `core/runtime/eval.blood` (`7,894` LOC), `core/compiler/native_comp.blood` (`5,249` LOC), and `core/runtime/gc.blood` (`4,928` LOC) — account for `49,212` LOC (`39.2%` of engine scope) and concentrate `329` `Vec` allocation call sites.

### Top-10 Oversized Engine Files (`> 1,500` LOC Cap)

| File | Package | LOC | Cap Multiple | `Vec` Alloc Sites | Concentrated Responsibilities |
|---|---|---:|---:|---:|---|
| `core/runtime/bytecode.blood` | `core` | 21,236 | `14.2x` | 105 | `QuickCode` decoder, validator, interpreter loop, superinstructions, JIT marshaling, fiber unwind, `.beln` cache |
| `core/compiler/jit_x64.blood` | `core` | 9,905 | `6.6x` | 38 | x86-64 assembler, `JitLayout` probe, Tier-1 intrinsics, inline cons allocator, `mapc`/`mapcar` emitter, fiber yields |
| `core/runtime/eval.blood` | `core` | 7,894 | `5.3x` | 17 | Tree-walk evaluator, special forms, dynamic `specpdl`, `funcall`/`apply`, signal/backtrace dispatch |
| `core/compiler/native_comp.blood` | `core` | 5,249 | `3.5x` | 41 | Direct LIMPLE-to-x86-64 AOT backend, `"BMELN003"` serialization, `native-comp-unit` / `native-comp-function` records |
| `core/runtime/subr_fns.blood` | `core` | 5,092 | `3.4x` | 22 | List, hash-table, sequence, sorting, and `equal`/`sxhash` core primitives |
| `core/runtime/gc.blood` | `core` | 4,928 | `3.3x` | 128 | `Vm` slab definitions, explicit root marking, full-slab mark-sweep, `compact_cons`, adaptive GC thresholds |
| `core/runtime/load.blood` | `core` | 4,650 | `3.1x` | 13 | `load` path resolution, `.el`/`.elc`/`.eln` dispatch, `readevalloop`, `autoload` handling |
| `core/runtime/printer.blood` | `core` | 4,503 | `3.0x` | 9 | `prin1`/`princ`/`print`, circle detection, unreadable hooks, print-var caching |
| `core/editor/regex.blood` | `core` | 3,982 | `2.7x` | 55 | Emacs regex parser, compiler, 256-slot LRU cache, iterative scalar backtracking VM |
| `bootstrap/dump.blood` | `bootstrap` | 3,248 | `2.2x` | 109 | `BDMP0002` serializer/loader, FIPS SHA-256 / fast-hash256 verification, 9-segment copy-on-load deserialization |

## Data Layout, Memory, and Blood 0.0.22 Reality

### 8-Byte Tagged `Value` and Typed Slab Layout

Bloodmacs replaces GNU Emacs's pointer-tagged `Lisp_Object` and conservative C-stack GC with an explicit-root, index-tagged `u64` value representation (`core/runtime/value.blood:20-52`) indexing dense typed slabs on `Vm` (`core/runtime/gc.blood:31-75`):

- **62-bit Fixnums & Immediates (`core/runtime/value.blood:20-48`):** Low 2 bits `0b10` encode signed 62-bit fixnums `[-2^61, 2^61 - 1]` (`mk_fix`/`as_fix`), matching GNU Emacs 32.0.50 exact integer range. Low 3 bits `000` hold `V_NIL = 0`, `V_T = 8`, `V_UNBOUND = 16`, and immediate `Subr(u16)` handles (`(id + 32) << 3` at `core/runtime/value.blood:31-38`).
- **Cons Slab (`16` Bytes/Cell, `core/runtime/pool.blood:39-44`):** `Cons` is `@repr(C)` `@derive(Copy)` (`car: u64`, `cdr: u64`, 4 cells per 64-byte cache line), addressed via `(id << 4) | 3` (`core/runtime/value.blood:61-72`) and recycled through a 64-bit hardware bitmap freelist (`vm.cons_free_bits`, `tzcnt`/`blsr`) plus a bump pointer (`core/runtime/gc.blood:46-57`).
- **Symbol Table (`32` Bytes/Cell, `core/runtime/symbol.blood:116-123`):** `SymbolCell` is `@repr(C)` `@derive(Copy)` (`val`, `func`, `plist`, `flags: u32`, `_pad: u32` — 2 cells per cache line) with 16 bitflags (`core/runtime/symbol.blood:4-19`) and parallel `sym_names`, `sym_hashes`, and `dump_sym_arena` (`core/runtime/gc.blood:68-74`).
- **Strings (`RawStr`, `core/runtime/pool.blood:55-62`):** Stores `{ bytes: Vec<u8>, arena_off: u32, arena_len: u32, multibyte: bool, alive: bool, has_props: bool }`. Dumped strings reference read-only slices of `vm.dump_str_arena` (`core/runtime/gc.blood:61`) and materialize an owned `Vec<u8>` only on mutation (COW).
- **VecLikes (`VecLikeData`, `core/runtime/pool.blood:102-127`):** A tagged enum inside `vm.veclikes: Vec<VecLikeData>` (`core/runtime/gc.blood:62`) unifying `Bignum(BigInt)`, `Vector(Vec<u64>)`, `Record(Vec<u64>)`, `Closure(Vec<u64>)`, `WeakTable`, `BoolVector`, `SymWithPos`, arena-backed COW variants (`VectorArena`, `ClosureArena`, `BoolVectorArena`), and `u32` handles into dedicated `hash_tables`, `char_tables`, `json_tapes`, and `HostState` slabs.
- **Stop-the-World Mark-and-Sweep GC (`core/runtime/pool.blood:161-165`, `core/runtime/gc.blood:429-475`):** Uses explicit `roots_globals`, `roots_stack`, `specpdl`, `lex_stack`, `arg_stack`, `bc_stack`, `handlers`, and `HostState` roots (`core/runtime/gc.blood:88-100`) with 1-bit `MarkBits` bitsets (`dirty_words` high-water optimization). There is **no generational nursery** and **no moving collector** (only an explicit `compact_cons` routine); every collection marks the entire live graph and linearly sweeps `floats`, `strings`, and `veclikes` (`core/runtime/gc.blood:4177-4306`).

### Honest Blood 0.0.22 Feature Census and `RawStr` Constraint

| Blood 0.0.22 Capability | Workspace Matches | Files | Engineering Reality in As-Is Bloodmacs |
|---|---:|---:|---|
| **`@derive(std.SoA)`** | `0` | `0` | Completely unused. `VecLikeData`, `RawStr`, `Buffer`, and `IntervalNode` remain AoS `Vec<Struct>` slabs, forcing wide cache-line reads during GC sweep and metadata scans. |
| **`std.mem.Arena`** | `0` | `0` | Completely unused. Short-lived compiler, reader, dump-load, and regex allocations hit the general allocator directly. |
| **`Vec.new` / `Vec.with_capacity`** | `2,153` | `97` | `954` sites in engine scope alone (`128` in `core/runtime/gc.blood`, `109` in `bootstrap/dump.blood`, `105` in `core/runtime/bytecode.blood`, `55` in `core/editor/regex.blood`). Every mutable `Record`, `Vector`, `Closure`, `BigInt`, and `RawStr` owns an independent heap `Vec`. |
| **`RawStr` (`Vec<u8>`) vs UTF-8 `str`** | `27` | `4` | **Mandatory constraint, not accidental debt:** Emacs internal multibyte strings encode raw unmapped bytes `0x80..0xFF` as 22-bit characters `0x3FFF80..0x3FFFFF` (`0xC0`/`0xC1` + continuation byte, `core/editor/gap.blood:127-155`, `core/editor/regex.blood:16-18`) and unibyte strings carry arbitrary binary bytes plus NULs. Blood's `str` enforces strict valid UTF-8 and rejects invalid byte sequences (`std.Malformed`), making naive replacement of `RawStr` with `str` semantically invalid for GNU Emacs parity. |
| **`std.simd.u8x64` / `u8x32`** | `110` / `28` | `8` / `2` | Adopted in `core/editor/search.blood` (`41`+`15`), `core/libs/json_simd.blood` (`30`), `core/editor/simd_index.blood` (`28`), `core/ui/redisplay.blood` (`13`), `core/editor/gap.blood` (`3`), `core/text/coding_full.blood` (`3`), `core/text/unicode_props.blood` (`3`), `core/editor/buffer.blood` (`1`), `core/libs/json_bridge.blood` (`1`). **Absent (`0` hits)** in `reader.blood`, `regex.blood`, and `syntax.blood`. |
| **`@budget(...)`** | `1` | `1` | Applied only once (`core/ui/redisplay.blood`); `0` `@budget` guards exist on `bytecode.blood`, `gc.blood`, `jit_x64.blood`, or `dump.blood`. |
| **`PoolTasks`** | `2` | `2` | Used only in `cli/main_batch.blood` and `cli/main_init.blood` (parallel autoload scan); `0` usage in `core/runtime/`, `core/compiler/`, `core/editor/`, or `core/text/`. |

### GC Threshold Inflation, Retention Mechanics, and `BigInt` Churn

To avoid thrashing full-slab stop-the-world sweeps, `core/runtime/gc.blood:429-438` sets collection floors far above GNU Emacs's `800 KiB` default `gc-cons-threshold`:

- `GC_CONS_FLOOR = 983,040` cells (~`15` MiB of cons cells),
- `GC_SLAB_FLOOR = 196,608` slots for `strings` and `veclikes` (~`7.5` MiB of enum headers alone, excluding inner `Vec` allocations),
- `GC_BYTES_FLOOR = 50,331,648` bytes (`48` MiB allocated payload before triggering an automatic byte-budget sweep),
- **Permanent short-string retention (`core/runtime/gc.blood:4195-4198`):** During `strings` sweep, dead strings with `bytes.len() <= 64` execute `bytes.clear()` instead of dropping their backing allocation (`Vec.new()`), permanently pinning small heap allocations inside recycled slab slots.
- **Non-shrinking slabs & per-object `Vec` headers (`core/runtime/gc.blood:4220-4306`):** `vm.veclikes` and `vm.strings` never shrink capacity after high-water bursts, and every live `Record(Vec<u64>)`, `Vector(Vec<u64>)`, `Closure(Vec<u64>)`, and `BigInt { limbs: Vec<u32> }` (`core/runtime/value.blood:163-167`) owns a separate system-malloc backing buffer.

## Execution Pipeline, JIT Boundaries, and Bootstrap Load

### Multi-Tier Execution & Compilation Architecture

Bloodmacs executes Elisp across four cooperating tiers wired inside `core/runtime/` and `core/compiler/`:

1. **Iterative Reader & Tree-Walk Evaluator (`core/runtime/reader.blood:28-74`, `core/runtime/eval.blood:2803-2840`):** `core/runtime/reader.blood` (`3,121` LOC) uses an explicit `@derive(Copy)` `ReadFrame` stack and lazy `LabelMap` (zero recursion, safe to 100k+ depth) directly over `[u8]` slices. `core/runtime/eval.blood` (`7,894` LOC) interprets uncompiled forms, dispatches immediate `Subr`s, routes `.elc` closures into `core/runtime/bytecode.blood`, and routes `.eln` closures into `compiler.native_comp.call_native_comp_function` (`core/runtime/eval.blood:2812`).
2. **Monolithic Bytecode VM (`core/runtime/bytecode.blood`, `21,236` LOC):** Decodes Emacs bytecode into packed 64-bit `QuickCode` instructions with superinstructions, an ephemeral closure template pool (`resolve_tmpl_ephem_in_place` at `core/runtime/bytecode.blood:5367-5405`), in-place `mapcar`/`mapc` interpreter frames (`core/runtime/bytecode.blood:8299-8315`), and shared `vm.specpdl`/`vm.bc_stack`/`vm.handlers`. Because `21,236` LOC live in one single file — mixing decoding, validation, interpreter dispatch, superinstructions, JIT marshaling, fiber unwinding, and `.beln` AOT cache management — it is `14.1x` over the `1,500`-LOC boundary and the single highest-entropy file in the repository.
3. **x86-64 Baseline Template JIT (`core/compiler/jit_x64.blood`, `9,905` LOC):** Compiles validated `QuickCode` to W^X (`mmap(RW)` -> `mprotect(RX)`) machine code using runtime-probed struct offsets (`JitLayout` at `core/compiler/jit_x64.blood:200-217`), pinned registers (`rbp`/`rbx` stack, `r12` `BmJitCtx*`, `r13` `cons`, `r14` `consts`, `r15` `syms`), inline cons bump/bitmap allocation, and a C fiber trampoline (`core/abi/c_bridge/abi_trampoline.c`, `AbiBridge.jit_enter_fiber` at `core/runtime/bytecode.blood:12885`) handling `9` `JIT_HOST_*` yield opcodes (`core/compiler/jit_x64.blood:35-44`) across `16` `emit_host_call` sites (`core/compiler/jit_x64.blood:6362-6422`) and `21` fiber fallback references.
4. **Native `.eln` Compiler & Persistent `.beln` AOT Cache (`core/compiler/native_comp.blood`, `5,249` LOC; `core/compiler/aot_cache.blood`, `990` LOC):** Replaces GNU Emacs's `libgccjit` DSO pipeline with a direct LIMPLE-to-x86-64 codegen writing `"BMELN003"` files backed by `"BMAOT001"` relocatable units (`AotReloc`, `AotFuncEntry`, `AotUnit` at `core/compiler/aot_cache.blood:30-99`). `native-comp-unit` and `native-comp-function` are GC-traced Lisp `Record` objects (`core/compiler/native_comp.blood:30-56`), keeping `NativeCompState` (`core/compiler/native_comp.blood:115-128`) free of raw Lisp pointers.

### JIT-to-Fiber Round-Trip and Platform VM Hooks Gap

When a JIT-compiled closure invokes a non-Tier-1 operation (`JIT_HOST_SUBR_CALL`, `JIT_HOST_GENERAL_CALL`, `JIT_HOST_SWITCH_SLOW`, `JIT_HOST_VARBIND_SLOW`, `JIT_HOST_UNBIND_SLOW`, `JIT_HOST_PUSH_HANDLER`, `JIT_HOST_POP_HANDLER`, `JIT_HOST_UNWIND_PROTECT`, or `JIT_HOST_COLD_QOP` at `core/compiler/jit_x64.blood:35-44`), execution executes a full host round-trip:

1. Machine code saves `rbx`/`rsp` into `BmJitCtx` and yields `JIT_RC_HOST_CALL = 4` (`core/compiler/jit_x64.blood:31`) across `abi_trampoline.c` back into Blood's `core/runtime/bytecode.blood` loop.
2. Blood re-attaches `vm.bc_stack`, `insns`, `consts`, and `frames` (which were detached via `std.mem.take` during dispatch), runs the host subr or slow binding path, and checks for non-local exits (`Throw`/`Signal`/`Quit`).
3. On normal return (`core/runtime/bytecode.blood:13653-13665`), Blood refreshes `jit_ctx.flags` (`sympos_active`, `quit_pending`, `overriding-plist-environment`, `mut_epoch`), re-checks `specpdl` headroom, detaches `Vec`s again, and resumes the C fiber.

At the same time, `artifacts/audit/bloodmacs_arch_xray.json` (`flp_platform_boundary.vm_level_requirements_from_flp_vision`) records three VM-level hooks required by downstream platform tooling that do **not** exist anywhere in `core/runtime/bytecode.blood` or `core/compiler/jit_x64.blood`:

- **H09:** OS COW `fork()` plus an in-VM undo journal for speculative evaluation rollback.
- **H10:** Fail-closed capability containment at the VM/OS boundary for automated mocks.
- **H12:** A native `64 KiB` edge-bitmap and `path_id` tracker directly inside the VM dispatch loop (avoiding `175%–397%` Elisp-level instrumentation overhead).

### Hard Structural Limits Inside `jit_x64.blood`

Code forensics exposed four concrete boundaries inside `core/compiler/jit_x64.blood` that directly govern real-world performance regressions:

| JIT Boundary | Verified Source Anchor | Hard Mechanism | Runtime Consequence |
|---|---|---|---|
| **Native `mapc`/`mapcar` `256`-Element Cap** | `core/compiler/jit_x64.blood:5599-5616`, `core/compiler/jit_x64.blood:6918` | Pre-validation loop counts down `r8d = 256`; any list longer than `256` elements jumps unconditionally to fallback bailout. Disabled entirely if `uses_host \|\| has_funcall_ic \|\| record_relocs`. | `map-closure` (`50,000`-element list) **never** stays in native `mapc`; it bails every call to interpreter `BcMapState` frame stepping (`1.724x` slower than Oracle `.eln`). |
| **Zero TCO & `max_jit_depth <= 200`** | `core/compiler/jit_x64.blood:63-66`, `core/compiler/jit_x64.blood:3075-3087` | Nested JIT->JIT calls increment `CTX_JIT_DEPTH` and bail (`JIT_RC_NESTED_BAIL = 3`) once `jit_depth >= max_jit_depth` (`<= 200`). No self-tail-call loop lowering exists. | `listlen-tc` (`10,000`-frame tail recursion) exhausts the `200`-frame JIT cap on every call, unwinding into the interpreter for `9,800` frames (`1.252x` slower than Oracle). |
| **Funcall-IC vs Host/Specpdl Mutual Exclusion** | `core/compiler/jit_x64.blood:6920-6922` | `if has_funcall_ic && (uses_host \|\| uses_specpdl) { return .None }` rejects JIT compilation outright. | Functions combining dynamic `let` bindings (`specpdl`) or non-inlined C subr calls with indirect funcalls fall back completely to the bytecode interpreter. |
| **Fiber Host-Call Yield & Epoch Re-Sync** | `core/compiler/jit_x64.blood:6370-6423`, `core/runtime/bytecode.blood:13653-13665`, `core/runtime/bytecode.blood:20517-20519` | Non-Tier-1 subrs (e.g., `store-substring`, general calls, slow `switch`) yield through `JIT_RC_HOST_CALL = 4` across the C fiber stack, re-syncing `gc_epoch`/`mut_epoch`/`flags`/`specpdl` on every return; AOT `.bdmp` Segment 8 skips all `META_FLAG_JIT_USES_HOST` functions. | Call- and string-mutation-heavy loops (`dhrystone`, `elb-eieio`) pay repeated fiber-switch and epoch-sync overhead and cannot be pre-baked into `.bdmp` Segment 8. |

### Bootstrap Image (`.bdmp v2`) and Cold Startup Reality

`bootstrap/dump.blood` (`3,248` LOC) and `bootstrap/loadup.blood` (`535` LOC, `run_loadup_detailed` at `bootstrap/loadup.blood:445-495`) manage the `BDMP0002` binary image (`bootstrap/dump.blood:19-36`, `9` segments: `Cons`, `Floats`, `Strings`, `VecLikes`, `Symbols`, `Obarray`, `HashTables`, `CharTables`, and optional `SEG_AOT_NATIVE = 8`). Although v2 already consolidates string, vector, closure, and symbol payloads into flat COW arenas (`dump_str_arena`, `dump_vl_arena`, `dump_sym_arena`), `load_vm_from_bytes_fast_with_aot` (`bootstrap/dump.blood:3035-3086`) still reads the full image into memory, hashes the entire payload (`fast_hash256` or `sha256`), and deserializes/copies every segment into freshly allocated heap `Vec`s (`bootstrap/dump.blood:1377-1438` allocates `Vec.with_capacity(count + 16384)` and copies `raw[p..p + arena_len].to_vec()`, contributing `109` `Vec` allocation sites — the top startup allocation hotspot). Despite this copy-on-load overhead, avoiding GNU Emacs `pdumper` pointer relocation and `dlopen` of `.eln` DSOs gives Bloodmacs a `3.2x` cold-start win (`4.83 ms` vs `15.42 ms` on `cold_batch_Q`, `38.78 MiB` vs `46.39 MiB` RSS).

## Text, Search, and SIMD Reality

`core/editor/` (`11` files, `18,710` LOC) and `core/text/` (`5` files, `6,759` LOC) combine modern zero-move SIMD kernels on buffer scanning with legacy scalar or allocation-heavy paths in regex, syntax parsing, and Elisp reading:

- **Zero-Move Contiguous Gap Buffer (`core/editor/gap.blood:15-30`, `core/editor/gap.blood:1464-1505`):** `GapBuf` stores raw bytes in one `Vec<u8>` with lazy newline offset caches (`line_starts`) and multibyte checkpoints (`mb_ck_byte`/`mb_ck_char`). `GapBuf.accessible_view` returns a 48-byte `@derive(Copy)` 2-segment `GapSliceView` (`[seg1_lo..seg1_hi)` + `[seg2_lo..seg2_hi)`) so read-only search, line counting, and redisplay never trigger `move_gap` `memmove` copies.
- **Buffer Metadata Structures (`core/editor/buffer.blood:14-55`, `core/editor/intervals.blood:14-35`, `core/editor/overlay.blood:15-37`, `core/editor/marker.blood:12-28`):** `LazyExcursion` avoids marker pool churn on `save-excursion`, while `IntervalTree`, `OverlayTree`, and `MarkerPool` mirror GNU Emacs's separate metadata trees in dense Blood `Vec` pools (still AoS, `0` `@derive(std.SoA)`).
- **Verified AVX-512 (`u8x64`) & AVX2 (`u8x32`) Kernels:**
  - `core/editor/simd_index.blood:24-76` (`28` `u8x64` hits): zero-alloc 64-byte newline counting (`count_newlines_avx512`) and `n`-th newline jump (`find_nth_newline_avx512`) using `popcount`/`trailing_zeros`/`clear_lowest`, directly driving Bloodmacs' `6.6x` speedup on `org_50mb_scan` (`26.61 ms` vs `174.75 ms`).
  - `core/editor/search.blood:121-150` (`41` `u8x64` + `15` `u8x32` hits): two-byte first+last needle probing with case-folding ASCII fast paths (`to_ascii_lower`).
  - `core/text/coding_full.blood:1302-1310` (`3` `u8x64` hits) and `core/text/unicode_props.blood:50-55` (`3` `u8x64` hits): 64-byte pure-ASCII fast-path validation before entering full coding (`core/text/coding_full.blood:13-25`), bidi (`core/text/bidi.blood:46-50`), or CCL (`core/text/ccl.blood:85-100`) state machines.
- **Scalar Gaps & Remaining Debt:** `core/editor/regex.blood` (`3,982` LOC, `55` `Vec` alloc sites) uses an iterative backtracking bytecode VM (`Op` at `core/editor/regex.blood:40-75`) bounded by `DEFAULT_MAX_STEPS = 10,000,000` and `DEFAULT_MAX_STACK = 65,536` (`core/editor/regex.blood:7-10`) with **zero** SIMD literal-prefix acceleration inside the matcher itself (`0` `u8x64`/`u8x32` hits). Likewise, `core/editor/syntax.blood` (`2,953` LOC, `core/editor/syntax.blood:10-42`) and `core/runtime/reader.blood` (`3,121` LOC) execute strictly scalar byte-by-byte loops with zero SIMD token/delimiter skipping.

### Editor, Text, and Reader SIMD vs Scalar Coverage

| Component | File | LOC | `u8x64` Hits | `u8x32` Hits | `Vec` Sites | Hot-Path Architecture |
|---|---|---:|---:|---:|---:|---|
| **Line / Heading Index** | `core/editor/simd_index.blood` | 323 | 28 | 0 | 0 | Pure 0-alloc AVX-512 newline/byte scanning over `GapSliceView` |
| **Literal Search** | `core/editor/search.blood` | 1,322 | 41 | 15 | 1 | Two-byte `u8x64`/`u8x32` first+last needle filter + ASCII case-fold |
| **Gap Buffer** | `core/editor/gap.blood` | 1,616 | 3 | 0 | 4 | Single `Vec<u8>` + zero-move 2-segment `GapSliceView` + multibyte checkpoints |
| **Coding & Unicode** | `core/text/coding_full.blood`, `core/text/unicode_props.blood` | 4,053 | 6 | 0 | 18 | `u8x64` pure-ASCII fast path ahead of full multibyte/raw-byte codecs |
| **Regex Matcher** | `core/editor/regex.blood` | 3,982 | 0 | 0 | 55 | Scalar iterative bytecode NFA with bounded step/stack budgets |
| **Syntax Scanner** | `core/editor/syntax.blood` | 2,953 | 0 | 0 | 19 | Scalar `parse-partial-sexp` / `scan-lists` / `forward-comment` byte loop |
| **Elisp Reader** | `core/runtime/reader.blood` | 3,121 | 0 | 0 | 16 | Iterative `[u8]` tokenizer with zero SIMD whitespace/string-escape skipping |

## Measured Profiles and Root Causes

All timings and RSS figures below come verbatim from reproducible vanilla A/B profiles recorded in `artifacts/audit/bloodmacs_arch_xray.json` against GNU Emacs 32.0.50 (`artifacts/oracle/install/bin/emacs`, native-comp enabled).

### Table 1: Reproducible Vanilla Wins (Bloodmacs `< 1.0x` Oracle)

| Benchmark | Bloodmacs (ms) | Oracle (ms) | Time Ratio (BM/Ora) | Bloodmacs RSS (MiB) | Oracle RSS (MiB) | Verified Engineering Driver |
|---|---:|---:|---:|---:|---:|---|
| **`org_50mb_scan`** | `26.61` | `174.75` | **`0.152x`** | `89.41` | `93.51` | Zero-move `GapSliceView` + `u8x64` AVX-512 (`core/editor/simd_index.blood:24-76`) |
| **`cold_batch_Q`** | `4.83` | `15.42` | **`0.313x`** | `38.78` | `46.39` | `.bdmp v2` flat arenas (`bootstrap/dump.blood:3035-3086`); zero `pdumper` rebasing or `.eln` `dlopen` |
| **`fib_28`** | `12.32` | `33.88` | **`0.364x`** | — | — | Pure fiber-free x86-64 JIT (`core/compiler/jit_x64.blood:3075-3087`, direct JIT->JIT self-calls `< 200` depth) |
| **`string_concat_50k`** | `12.70` | `34.71` | **`0.366x`** | — | — | Contiguous `RawStr` `Vec<u8>` buffer growth + direct subr dispatch |
| **`subr_mix_200k`** | `8.56` | `22.96` | **`0.373x`** | — | — | Immediate `Subr(u16)` tag (`core/runtime/value.blood:31-38`) + Tier-1 inlined JIT primitives |
| **`json_parse_10mb`** | `43.21` | `95.79` | **`0.451x`** | `79.12` | `125.24` | Lazy `JsonTape` + `u8x64` `json_simd.blood` structural scanning (`0.632x` RAM) |
| **`org_50k_overview`** | `78.60` | `161.40` | **`0.487x`** | `83.14` | `75.87` | SIMD line scanning + `OverlayTree` / `IntervalTree` dense pools |
| **`source_el_load`** | `13.07` | `25.19` | **`0.519x`** | — | — | Iterative zero-copy `[u8]` `core/runtime/reader.blood:28-74` + dense `SymbolCell` obarray |
| **`unwind_protect_100k`** | `22.54` | `36.93` | **`0.610x`** | — | — | Explicit `vm.specpdl` stack unwind without `setjmp`/`longjmp` C-stack frame setup |
| **`byte_compile_batch`** | `27.96` | `40.78` | **`0.686x`** | — | — | Unmodified `bytecomp.el` running on Bloodmacs `QuickCode` VM + ephemeral closure template pool |
| **`elb-pcase` / `bubble-no-cons`** | `201.10` / `489.41` | `2,598.87` / `3,231.92` | **`0.077x` / `0.151x`** | `38.56` / `40.42` | `46.60` / `48.15` | Pure Tier-1 x86-64 JIT hot loops (`0` GCs, `0` host-call fiber yields) |
| **`inclist` / `fibn` / `bubble` / `flet` / `nbody`** | `602.99` / `109.74` / `540.78` / `801.04` / `2,001.24` | `3,750.36` / `628.92` / `2,207.09` / `2,586.11` / `2,875.29` | **`0.161x`–`0.696x`** | `38.73`–`54.24` | `46.38`–`49.55` | Pure JIT cons/fixnum/float loops (`inclist-type-hints` also `0.159x`: `603.92 ms` vs `3,803.16 ms`) |

### Table 2: Verified Regressions (`elisp_benchmarks`, `6/14` Slower Than Oracle `> 1.0x`)

| Benchmark | Bloodmacs (ms) | Oracle (ms) | Time Ratio | BM RSS (MiB) | Ora RSS (MiB) | Mem Ratio | BM / Ora GCs | Verified Root Cause in Source |
|---|---:|---:|---:|---:|---:|---:|---|---|
| **`map-closure`** | `3,584.99` | `2,078.91` | **`1.724x`** | `38.33` | `49.04` | `0.782x` | `0 / 0` | `core/compiler/jit_x64.blood:5599-5616` caps native `mapc` pre-validation at `256` elements; `50,000`-element list unconditionally bails out to bytecode interpreter `BcMapState` (`core/runtime/bytecode.blood:8299-8315`) for `125M` closure calls vs Oracle native `.eln` closure code. |
| **`dhrystone`** | `2,028.82` | `1,287.47` | **`1.576x`** | `38.62` | `46.79` | `0.825x` | `0 / 0` | Heavy `store-substring` + multi-function calls + `cl-case` (`switch`) force Tier-2 `JIT_HOST_SUBR_CALL` / `JIT_HOST_GENERAL_CALL` (`core/compiler/jit_x64.blood:6370-6423`) through the C fiber trampoline (`core/runtime/bytecode.blood:12885`) with `BmJitCtx` epoch re-sync (`core/runtime/bytecode.blood:13653-13665`), plus JIT rejection when funcall-IC meets host/specpdl (`core/compiler/jit_x64.blood:6920-6922`). |
| **`pidigits`** | `3,816.11` | `2,795.51` | **`1.365x`** | `191.43` | `101.68` | **`1.883x`** | `300 / 286` | Pure-Blood base-`2^32` `BigInt` (`core/runtime/value.blood:163-167`, Karatsuba `>= 48` limbs at `core/runtime/value.blood:575-605`, Knuth D at `core/runtime/subr_arith.blood:488-528`) allocates a fresh `Vec<u32>` + `VecLikeData.Bignum` per op vs GNU GMP 64-bit assembly + 5 reusable `mpz_t` scratch registers; `300` full-slab GCs burn `694.58 ms` and spike RSS to `191.43 MiB`. |
| **`listlen-tc`** | `1,190.70` | `951.20` | **`1.252x`** | `38.81` | `50.20` | `0.773x` | `0 / 0` | Zero self-tail-call optimization in `jit_x64.blood`; recursion hits `CTX_MAX_JIT_DEPTH <= 200` (`core/compiler/jit_x64.blood:63-66`, `core/compiler/jit_x64.blood:3075-3087`) on a `10,000`-element list, triggering `JIT_RC_NESTED_BAIL = 3` and running the remaining `9,800` frames in the bytecode interpreter (`100M` calls total). |
| **`pack-unpack`** | `296.72` | `250.08` | **`1.187x`** | `97.93` | `47.82` | **`2.048x`** | `1 / 35` | `bindat-pack`/`bindat-unpack` churns short `RawStr` (`Vec<u8>`), small `Vector(Vec<u64>)`, and cons cells inside closure-driven loops; `GC_BYTES_FLOOR = 48 MiB` & `GC_SLAB_FLOOR = 196,608` (`core/runtime/gc.blood:429-438`) delay collection until `1` GC vs Oracle's `35`, while `core/runtime/gc.blood:4195-4198` retains dead `<= 64B` string `Vec` capacities permanently. |
| **`elb-eieio`** | `876.52` | `749.71` | **`1.169x`** | **`206.53`** | `53.08` | **`3.891x`** | `9 / 54` | `500,000` `make-instance` calls allocate `Record(Vec<u64>)` (`core/runtime/pool.blood:108-115`) plus generic-method dispatch closures/vectors; each `Record` pays a separate system `malloc` `Vec` + 40B `VecLikeData` slot, while inflated `GC_BYTES_FLOOR`/`GC_SLAB_FLOOR` (`core/runtime/gc.blood:429-438`) fire only `9` sweeps vs `54` in Oracle, ballooning peak RSS to **`206.53 MiB`** (`3.891x`). |

### Root-Cause Synthesis Across All Six Regressions

Every measured regression traces back to exactly **three** structural architectural causes rather than isolated micro-bugs:

1. **No Generational Nursery + Per-Object Heap `Vec` Ownership (`elb-eieio` `3.891x` RAM, `pack-unpack` `2.048x` RAM, `pidigits` `1.883x` RAM):** Storing `Record(Vec<u64>)`, `Vector(Vec<u64>)`, `RawStr { bytes: Vec<u8> }`, and `BigInt { limbs: Vec<u32> }` as independent heap allocations inside non-generational full-sweep slabs forces high stop-the-world floors (`48 MiB` / `196k` slots) to hide sweep pauses, trading CPU pauses for `2x–3.9x` memory blowup.
2. **Baseline Template JIT Ceiling (`map-closure` `1.724x`, `dhrystone` `1.576x`, `listlen-tc` `1.252x`):** A single-pass bytecode template emitter without an SSA/register-allocating IR, without tail-call lowering, capped at `256`-element `mapc` and `200`-frame call depth, and reliant on C-fiber yields for non-inlined subrs cannot match `libgccjit` on polymorphic closures, deep tail recursion, or call-dense workloads.
3. **Pure-Blood 32-Bit Bignums Without Scratch Reuse (`pidigits` `1.365x` time, `1.883x` RAM):** Base-`2^32` limbs allocating a new `Vec<u32>` per arithmetic op cannot match GMP's 64-bit assembly kernels and reusable `mpz_t` scratch registers.

## Subsystem Disposition

| Subsystem | Package | LOC | Disposition | Forensic Rationale and Target Direction |
|---|---|---:|---|---|
| **`vm/`** | `vm` | 663 | **Delete** | Completely unreachable from `cli/` (`reachable_from_cli: false`); duplicate forwarding layer over `core/runtime/bytecode.blood` and `core/runtime/elc_loader.blood`. Remove package and migrate legacy tests to `core/runtime`. |
| **`compiler/`** | `compiler` | 7,714 | **Delete** | Phantom dependency in `cli/package.blood:8` with `0` production call sites (`bytecomp.el` handles all live byte-compilation). Delete dead duplicate bytecode compiler or archive outside production workspace. |
| **`core/runtime/bytecode.blood`** | `core` | 21,236 | **Rewrite** | Unmaintainable `21.2k`-LOC monolith (`14.1x` over cap) entangling VM dispatch, JIT marshaling, fiber unwind, and AOT cache management; lacks native `64 KiB` edge-bitmap hooks required by platform testing (`H12`) and COW undo journaling (`H09`). |
| **`core/runtime/gc.blood` & `pool.blood`** | `core` | 5,191 | **Rewrite** | Stop-the-world non-generational full-slab sweep + per-object `Vec` ownership directly drives `3.89x` (`elb-eieio`), `2.05x` (`pack-unpack`), and `1.88x` (`pidigits`) RSS blowups. Replace with generational nursery / arena-backed compacting storage while preserving `RawStr` raw-byte semantics. |
| **`core/runtime/value.blood` & `subr_arith.blood`** | `core` | 2,913 | **Refactor** | Keep 8-byte tagged `Value` and 62-bit fixnum encoding (`0.373x` `subr_mix_200k`); replace or accelerate base-`2^32` allocating `BigInt` (`pidigits` `1.365x`) with 64-bit limbs + scratch reuse or optional GMP fast path. |
| **`core/runtime/eval.blood`, `reader.blood`, `load.blood`, `subr_*`** | `core` | 38,512 | **Refactor** | Keep iterative zero-copy `reader.blood`, explicit `specpdl`, and `SymbolCell` (`0.313x–0.610x` wins); decompose oversized files (`>1,500` LOC) and add SIMD delimiter scanning in `reader.blood`. |
| **`core/compiler/` (`jit_x64`, `native_comp`, `aot_cache`)** | `core` | 16,144 | **Refactor** | Keep W^X RX slab discipline, runtime `JitLayout` probing, and `"BMAOT001"` relocatable cache; eliminate the `256`-elem `mapc` cap, `200`-depth TCO gap, and fiber-yield bottleneck (`map-closure`, `dhrystone`, `listlen-tc`) via structured IR / proper TCO & inline subr ABI. |
| **`bootstrap/` (`dump.blood`, `loadup.blood`)** | `bootstrap` | 3,792 | **Refactor** | Keep `BDMP0002` flat COW arena architecture (`4.83 ms` `cold_batch_Q`); eliminate the `109` copy-on-load `Vec` allocations (`bootstrap/dump.blood:1377-1438`) via direct `mmap` read-only segment mapping. |
| **`core/editor/` (`gap`, `simd_index`, `search`, `buffer`, `intervals`, `overlay`, `regex`, `syntax`)** | `core` | 18,710 | **Keep / Refactor** | **Keep** `GapSliceView` + `simd_index.blood` + `search.blood` (`0.152x` `org_50mb_scan`); **Refactor** `regex.blood` (`3,982` LOC) and `syntax.blood` (`2,953` LOC) to add SIMD literal/delimiter pre-scans, reduce `Vec` churn, and evaluate `@derive(std.SoA)` on metadata pools. |
| **`core/text/` (`coding_full`, `unicode_props`, `bidi`, `ccl`, `tables_data`)** | `core` | 6,759 | **Keep** | Clean, well-bounded Emacs multibyte/raw-byte/bidi/coding engine with `u8x64` ASCII fast paths; split `coding_full.blood` (`2,780` LOC) under the `1,500`-LOC cap during routine hygiene. |
