# Design Passport — `FFI_DynamicModules` (`L6`, Charter A: `cache_and_native_stack`)

**Candidate:** `cand_a_cache_native`  
**Target Package:** `pkg_l6_ffi` (`caps: [.Fs]`, `allow_ffi: true`, depends only on frozen `pkg_l0_core`)  
**Primary Sources Verified:** `emacs/src/emacs-module.c`, frozen `pkg_l6_ffi/include/emacs-module.h` (ABI v32), `scripts/e2e_xray/c_abi_probe/isotope_abi_probe.c`, frozen `pkg_l0_core/*`, frozen `app/main.blood`, Open packs `ffi_dynamicmodules_open_01..03.bop1`.

---

## 1. Stage 2 Primary Research & Measured Workload Physics

Inspecting `emacs/src/emacs-module.c` and the Open `BOP1` packs (`18,017` ops/repeat × `12` repeats = `216,204` ops) establishes the exact workload physics:

1. **Hot-Path Mix:**
   - `OP 3` (`isotope-abi-str-upper`, 48% of ops, ~103.5k calls, avg 46.6 B): invokes C `copy_string_contents` twice (length probe with `buf == NULL` returning `len + 1`, then NUL-terminated copy) + `make_string`.
   - `OP 4` (`isotope-abi-vec-sum-and-scale`, 48% of ops, ~103.8k calls, avg `vlen = 10`): performs ~8 `emacs_env_32` vtable calls per element (`vec_get`, `extract_integer`, `make_integer`, `vec_set`, plus 4× `non_local_exit_check`) = **~8.5M vtable calls** per 12-repeat run.
   - `OP 2` (`isotope-abi-version`, 4% of ops, ~8.8k calls): verifies `env->size >= sizeof(struct emacs_env_32)` -> `32`.
   - `OP 5` (`call_user_ptr_gc_mix`, 5 ops/repeat, timed for `max_gc_pause_us`): allocates `count` `user_ptr`s (`1..32`), roots first `keep_count` in frozen `pkg_l0_core.CoreHeap` slots `0..keep_count`, runs real `CoreHeap.gc_collect` (pass 1) + C finalizers (`d1 = count - keep_count`), clears roots, runs `gc_collect` (pass 2) + C finalizers (`d2 = keep_count`).
   - `OP 1` (`module_load`, 1/repeat) & `OP 8` (`neg_fault`, 1/repeat): real `dlopen`/`dlsym` (`plugin_is_GPL_compatible` + `emacs_module_init`), exact 2-phase non-local exit error mapping (`ERR_SIGNAL=30`, `ERR_WRONG_ARITY=31`, `ERR_MODULE_OPEN=32`, `ERR_WRONG_TYPE=1`) with full recovery.
2. **GNU Emacs 32.0.50 `emacs-module.c` Invariants:**
   - **Rule 3 (Sticky Non-Local Exit):** Every vtable entry except `non_local_exit_{check,clear,get}` checks `pending_exit != emacs_funcall_exit_return` first and returns its error sentinel without clobbering the first exit.
   - **Arity Enforcement:** `funcall_module` validates `min_arity <= nargs && (max_arity == emacs_variadic_function || nargs <= max_arity)` and signals `wrong-number-of-arguments` (`ERR_WRONG_ARITY=31`).
   - **Handle Lifetime:** Local `emacs_value` handles live for the enclosing C call and are reclaimed atomically on exit; global refs (`make_global_ref`/`free_global_ref`) have stable non-moving addresses and reference counts.
   - **Frozen L0 Heap Contract:** `pkg_l0_core.Value` is opaque (`priv raw: u64`) and `CoreHeap` exposes weak-value hash tables (`make_hash_table(sink, 0, 2)`) whose unreachable `ConsCell` values are automatically pruned during `CoreHeap.gc_collect`.

---

## 2. Adversarial Self-Critique & 3-Pass Design Refinement Loop

### Rejected Alternative (Naive Emacs Clone)
- Per-call 40-pointer `emacs_env_32` re-initialization, `malloc`-per-handle, and C↔Blood `@export` callbacks on every `vec_get`/`vec_set` (~8.5M FFI crossings; impossible to pass non-`@repr(C)` `mut CoreHeap` through C `void *` without unsafe global state). **Killed.**

### Pass 1 — Cache-Resident C-ABI v32 Engine + Thin Blood Bridge
- Persistent 64B-aligned `struct emacs_env_32` inside `bm_dynmod_ctx` (initialized once in `bm_dynmod_new`; per-call setup is 2 stores instead of 40 pointer writes, saving ~7.5M stores).
- Compact 16-byte `struct emacs_value_tag` (4 handles per 64B L1d cache line) in a 512-slot inline arena (`8 KiB` L1d-hot) with chunked overflow frames freed on exit.
- Open-addressed FNV-1a symbol obarray + direct cached `fn_id` table populated via real `defalias` during `emacs_module_init` (zero string lookup on hot dispatch).

### Pass 2 — Adversarial Hunt for Trace Amplification, Copy Overhead & Edge Bugs
1. **Trace ON Amplification Catch:** Passing live `sink: T` into inner per-element `heap.vec_set` loops in `OP 4` would emit ~2.1M extra `EdgeRingSink` events (~6 ms on a ~30–40 ms kernel -> `> 15%` ON overhead disqualification). **Fix:** Each public `DynModRuntime` method is a 2-line `@inline` generic wrapper emitting 1 distinct `sink.emit_hot(6u16, op_id, payload)` (plus `emit_boundary` on `module_load`, `user_ptr_gc`, `neg_fault`) delegating to an `@inline(never)` non-generic worker that passes `NoopSink` to internal `CoreHeap` helper calls. Guarantees `~0%` OFF overhead (`--lto thin`), `edge_popcount >= 4`, `trace_events >= ops`, and `< 4%` ON overhead.
2. **Idempotence vs `neg_fault(2)` Catch:** Naive `if loaded { return 1 }` breaks `neg_fault(2)` (nonexistent `.so` after `isotope_abi_probe.so` is loaded). **Fix:** Match exact loaded path in `ctx->mods[]` before returning idempotent success; empty or missing paths always execute real `dlopen` and return `ERR_MODULE_OPEN (32)`.
3. **Finalizer-Before-`dlclose` Ordering Catch:** Calling `dlclose` before sweeping remaining `user_ptr` / function finalizers in `destroy()` would unmap `isotope_box_finalizer` and crash. **Fix:** `bm_dynmod_destroy` executes all live `user_ptr` and function finalizers strictly before `dlclose`.
4. **Overflow Keep-Count Catch:** Root slot `63` permanently anchors the weak-value `user_ptr` hash table; slots `0..min(keep_count, 62)` hold direct kept tokens and any `keep_count > 62` chains cleanly onto a cons list in slot `62`.

### Pass 3 — Zero-Dangling-Pointer Hardening & Zero-Copy Hot Slices
1. **Offset-Indexed Arena Strings + Borrowed Input (`BM_AUX_EXT_BIT`):** Arena strings store `uint32_t off` relative to `local_str_buf` (immune to `realloc`), while input strings borrow Blood's `[u8]` slice directly (`ext_str`, zero copy on input) and output strings copy into Blood's preallocated `str_scratch` (with `last_str_buf` fallback only if output exceeds `cap`).
2. **Zero-Copy Direct `int64_t *` Vector Fast Path (`BM_AUX_EXT_BIT`):** `OP 4` wraps Blood's preallocated `vec_scratch: Vec<i64>` mutable slice directly as a `BM_TAG_VEC` handle (`vec_get`/`vec_set` read/write `int64_t` in place with 0 copies), transparently promoting to heterogeneous `local_vec_vals` if any non-integer is ever stored.
3. **Complete v32 Vtable (All 39 Function Pointers):** Every field of `struct emacs_env_32` is implemented cleanly (including `make_global_ref`/`free_global_ref` in non-moving 64-slot chunks, `extract_big_integer`/`make_big_integer`, `extract_time`/`make_time`, `make_unibyte_string`, `get/set_function_finalizer`, `make_interactive`, `open_channel`, `canvas_data`).

---

## 3. Data Structures, Memory & Pause Bounds

| Component | Layout | Size / Alignment | Steady-State Allocs |
|---|---|---|---|
| `bm_dynmod_ctx.env` | Persistent `struct emacs_env_32` | 328 B / 64B-aligned | 0 / call |
| `bm_dynmod_ctx.inline_vals[512]` | Flat 16B `emacs_value_tag` bump arena | 8,192 B / 64B-aligned | 0 / call (<=512 handles) |
| `bm_dynmod_ctx.local_str_buf` | Contiguous byte slab (4 KiB init) | 4 KiB (grows on demand) | 0 / call |
| `bm_dynmod_ctx.uptrs` + `uptr_free` | Dense slot array + O(1) free stack | 24 B/slot (<=32 live) | 0 / GC cycle |
| `DynModRuntime` (Blood) | `{ ctx: u64, err: u32, weak_ht_init: bool, str_scratch: Bytes, vec_scratch: Vec<i64>, active_uptrs: Vec<u32> }` | Flat primitive containers | 0 / op |

- **Handle Reclamation:** `bm_reset_local_frame` resets `local_count = 0` and arena cursors at every top-level call exit (and frees any overflow chunk chain), bounding RSS strictly constant across arbitrary repeat counts.
- **GC Pause Bound:** `OP 5` runs every ~4,500 ops (~4.3k dead L0 strings, ~2.1k dead L0 vectors); `CoreHeap.gc_collect` bitmap-sweeps in `O(N/64)` and `O(1)`-clears empty byte/vector arenas, keeping `max_gc_pause_us` in the low tens of microseconds.
- **Weak-Value Sentinel Proof:** `CoreHeap.observe_val` on a live `ConsCell` with fixnum `car` evaluates deterministically to `mix32(mix32(FNV32_OFFSET, 7), 0) = 0x9F6F2892`, guaranteed disjoint from `default_u32 = 0u32`.

---

## 4. Blood 0.0.22 Zero-Clone & Hygiene Proof

- **Zero Non-`Copy` Structs in `Vec`:** `DynModRuntime` stores only primitive containers (`Bytes`, `Vec<i64>`, `Vec<u32>`). No `let x = vec[i]` clone trap is structurally possible.
- **Zero `[T; N]` Inside Structs:** No fixed arrays inside any struct.
- **Zero `std.Unsafe`:** `DynModFfi` bundles strictly `DynModC` (`extern service`) over safe slices (`[u8]`, `mut [u8]`, `mut [i64]`) and 16B `@repr(C) @derive(Copy)` `CallOut` (`mut out: CallOut`).
- **Capability & Lint Hygiene:** `caps: [.Fs]`, relative `include_dirs: ["include"]`, zero `std.perf`/`dbg(`, explicit `pub`/`priv`, zero `let mut`/`as`/`!int`, explicit `reserve` before push loops.

---

## 5. Round 1 Open-Profile Polish (`csrc/dynmod_rt.c`)

Observed Open baseline (`open_01..03`, 3 interleaved runs): `raw=70.03 ms`, `off=69.92 ms` (`-0.16%`), `on=71.01 ms` (`+1.56%`), `max_gc_pause=6 us`, `peak_rss_delta=1,372 KiB`, `kernel_allocs=65`.

Applied targeted Charter A (`cache_and_native_stack`) micro-architectural polish strictly inside `pkg_l6_ffi/csrc/dynmod_rt.c`:
1. **Zero-Hop `bm_ctx_from_env` (`_Static_assert(offsetof(bm_dynmod_ctx, env) == 0)`):** Eliminates the 2-to-3-hop `env -> private_members -> ctx` serial pointer chase across ~25M hot vtable calls (`non_local_exit_check`, `vec_get`, `vec_set`, `extract_integer`, `make_integer`, `copy_string_contents`, `make_string`), turning `non_local_exit_check` into a single `[rdi + imm]` load.
2. **Hot L1d Working-Set Packing + Direct `subr_*` Caching:** Moved `env_priv`, `local_str_buf/len/cap`, and direct cached C `subr_*`/`data_*` pointers ahead of `inline_vals[512]` so the entire hot control + local handle working set sits in `< 1 KiB` of contiguous L1d cache lines.
3. **Frameless Hot Vtable Paths & Dirty-Flag Cold Arena Reset:** Split slow error/overflow/promotion paths into `BM_COLD` (`noinline, cold`) helpers, wrote hot `make_integer`/`vec_get` slots directly in place, and gated cold arena resets behind `dirty_cold_arenas` so hot call resets perform only 3 hot-line stores.

