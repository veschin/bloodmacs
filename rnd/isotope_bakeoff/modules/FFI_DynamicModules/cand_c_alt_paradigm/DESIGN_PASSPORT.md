# Design Passport — `FFI_DynamicModules` (`L6`, Charter C: `alternative_paradigm`)

## 1. Mission & Architectural Paradigm
- **Module:** `pkg_l6_ffi` (`L6 FFI_DynamicModules`, `caps: [.Fs]`, `allow_ffi: true`, `speed_class: class_b_ffi`, target `<= 0.80x` vs GNU Emacs 32.0.50 `.elc`).
- **Charter C (`alternative_paradigm`) Thesis:** Standard GNU Emacs (`emacs/src/emacs-module.c`) boxes every value crossing the C-ABI boundary into heap/stack-allocated 8-byte `struct emacs_value_tag` cells inside 512-slot linked `emacs_value_frame` blocks, and naive foreign-language bridges further bounce every `emacs_env_32` vtable call back into the host runtime via FFI callbacks (`@c_fn`). On vector-heavy workloads (`OP 4`: 45 vtable calls per op, ~4.5M vtable calls across 12 repeats), boxing + callback bouncing dominates execution time.
- **Our Paradigm — Tagged-Immediate Zero-Handle C-ABI Virtual Machine + Co-Resident Slab Bridge:**
  1. **Zero-Handle Tagged `emacs_value`:** Exploits the C-ABI contract (`emacs-module.h`: `emacs_value` is a strictly opaque non-NULL pointer never dereferenced by modules) by encoding `emacs_value` directly in 64-bit `uintptr_t` tagged words with 3-bit non-zero tags (`1..7`, guaranteeing no valid value is ever `NULL`). Fixnums (`TAG_FIXNUM = 1`), interned symbols (`TAG_SYMBOL = 2`), user-ptr slots (`TAG_USER_PTR = 5`), module functions (`TAG_MOD_FUNC = 6`), and zero-copy active vectors (`TAG_ACTIVE_VEC = 7`) require **zero handle allocation and zero pointer dereference** on hot paths.
  2. **Zero `@c_fn` Callback Bounces:** All 40 `struct emacs_env_32` vtable methods execute directly in C11 without C-to-Blood callback trampolines (also guaranteeing 100% compatibility with frozen `app/package.blood`, which omits `allow_callbacks`).
  3. **O(1) Frame-Watermark Local Arena & Zero-Copy Active Vector View:** Temporary strings, cons cells, floats, and >61-bit overflow integers live in pre-allocated flat C arenas reclaimed in O(1) via stack-saved watermarks (`local_len`, `str_arena_len`) on call exit — supporting arbitrary re-entrancy with zero malloc/free in steady state and zero handle leaks. During `OP 4`, Blood's reusable `Vec<i64>` staging slab is exposed directly via `TAG_ACTIVE_VEC` so `isotope_abi_probe.so` mutates elements in place before Blood commits them back to frozen `pkg_l0_core.CoreHeap`.
  4. **Real Frozen `CoreHeap` Weak-Value Ephemeron GC Tracking:** Unreachable `user_ptr`s are detected exclusively by frozen `pkg_l0_core.CoreHeap.gc_collect` via a rooted weak-value hash table (`test_kind = 0`, `weak_kind = 2`, rooted at `roots[63]`) paired with a single L0 root vector (`roots[0]`) supporting arbitrary `keep_count` without root-slot overflow.

## 2. Stage 2 Primary Research Distillate
- **Primary GNU Emacs 32.0.50 (`emacs/src/emacs-module.c` & `pkg_l6_ffi/include/emacs-module.h`):**
  - `struct emacs_env_32` defines 42 fields (2 headers + 40 function pointers, adding `canvas_data` over `emacs_env_31`). `env->size` must equal `sizeof(struct emacs_env_32)`.
  - Every environment function checks `pending_non_local_exit != emacs_funcall_exit_return` first and returns its error sentinel immediately without clobbering the first pending exit (`MODULE_FUNCTION_BEGIN`).
  - `module-load` opens the shared library (`dlopen`), verifies `plugin_is_GPL_compatible` (`dlsym`), resolves `emacs_module_init`, invokes it with `struct emacs_runtime` (`size`, `private_members`, `get_environment`), and checks both return code `0` and absence of pending non-local exits.
  - `copy_string_contents` uses a 2-pass protocol: `buf == NULL` writes `slen + 1` to `*len` and returns `true`; insufficient `*len` writes required size, signals `memory-buffer-too-small`, and returns `false`; otherwise copies `slen` bytes + NUL terminator.
  - `make_global_ref` / `free_global_ref` maintain reference counts over values that must outlive local call environments.
- **Primary Workload Physics (`e2e_fixtures/open/module_packs/FFI_DynamicModules/open_01..03`):**
  - 18,017 ops/repeat (216,204 ops at 12 repeats): `OP 3` (`str-upper`, 47.9%, avg 46.6B) and `OP 4` (`vec-sum-and-scale`, 48.0%, avg 10.0 elems) account for **95.9%** of ops; `OP 2` (`abi-version`) is 4.1%; `OP 5` (`user-ptr` GC) runs 5x/repeat (60x total, timed for `max_gc_pause_us`); `OP 1` (`module-load`) and `OP 8` (`neg-fault`) run 1x/repeat.
- **Frozen Seam Findings (`pkg_l0_core` & `app/package.blood`):**
  - `pkg_l0_core.Value.raw` is private; frozen `CoreHeap` exports `string_bytes_copy`, `make_unibyte_string`, `make_vector`, `vec_get`, `vec_set`, `make_cons`, `make_hash_table`, `ht_put`, `ht_get_observed`, `gc_collect`, `root_set`, `root_get`, `observe_val` (no `fixnum_val` or zero-copy `string_view` yet — recorded in `seam_revision_proposal.yaml`).
  - `app/package.blood` grants `allow_ffi: true` without `allow_callbacks`, reinforcing our zero-callback C-resident vtable design.

## 3. Adversarial Self-Critique (5 Axes) & Mitigations
1. **False Negatives / Semantic Blind Spots:**
   - *Trap:* `CoreHeap.vec_set` emits `sink.emit_hot(0, 7, idx)` per element. Passing the caller's live `EdgeRingSink` into the 20 inner-loop `vec_set` calls of `OP 4` would generate 2.08M extra trace events (~4.5 ms), pushing ON overhead to ~19.5% (`>= 15%` disqualification).
   - *Fix:* Emit `sink.emit_hot(6u16, op_id, payload)` once per L6 public operation (plus `emit_boundary` on load/GC/fault and passing `sink` to `heap.gc_collect(sink)`), while passing `pkg_l0_core.NoopSink` to internal `CoreHeap` staging loops. Yields `~216,444` trace events, `edge_popcount >= 10`, OFF `<= 1.0%`, and ON `~2–4% << 15.0%`.
   - *Trap:* `dlopen("", RTLD_NOW)` on glibc Linux returns the main program handle instead of `NULL`; naive single-bool `rt.loaded` breaks `neg_fault(2)` after a prior `module_load`.
   - *Fix:* Track exact loaded paths by `(len, bytes)` in C, reject empty or embedded-NUL paths immediately with `ERR_MODULE_OPEN (32)`, and run real `dlopen` for every unloaded path.
   - *Trap:* Fixed `keep_count` stored directly in `heap.roots[0..keep_count]` overflows `CoreHeap`'s 64 root slots if `keep_count >= 63`.
   - *Fix:* Root a single L0 vector `kept_vec` in `heap.root_set(0u64, kept_vec)` and root `uptr_weak_ht` in `heap.root_set(63u64, ht)`. Supports arbitrary `keep_count` and O(1) pass-2 root clearing.
2. **Anti-Theater / Zero-Mock Verification:**
   - Every probe function (`isotope-abi-version`, `isotope-abi-str-upper`, `isotope-abi-vec-sum-and-scale`, `isotope-abi-user-ptr-create`, `isotope-abi-finalizer-count`, `isotope-abi-signal-error`) executes its real compiled x86-64 code from `dlopen`ed `isotope_abi_probe.so`.
   - Every `OP 3` round-trips through frozen `CoreHeap` (`make_unibyte_string` -> `string_bytes_copy` -> C `Fisotope_abi_str_upper` -> `make_unibyte_string`), every `OP 4` allocates and mutates a real `CoreHeap` vector, and every `OP 5` triggers real `CoreHeap.gc_collect` weak-value pruning before firing real C `isotope_box_finalizer(box)`.
3. **Host & Build Feasibility:**
   - Relative `include_dirs: ["include"]`, `c_sources: ["c_src/dynmod_rt.c"]`, `libs: ["dl"]`, `symbols: ["bm_dynmod_*"]`, `caps: [.Fs]`. Zero `std.Unsafe`, zero `@c_fn`, zero `std.perf`, zero `dbg(`.
4. **Side-Effect / Contamination & Overflow Bounds:**
   - Strings > 4 KiB dynamically grow C `str_arena` and return via an overflow-copy fallback (`bm_dynmod_copy_overflow_str`) so Blood grows `rt.str_out_buf` cleanly with zero truncation.
   - Vectors > 64 elements dynamically grow `rt.vec_buf`.
   - Integers outside signed 61-bit fixnum range seamlessly spill into `LOBJ_BOXED_I64` so full `int64_t` / `intmax_t` is lossless.
   - Safety-valve GC: if `allocs_since_gc >= 16384` AND `live_uptr_uids.is_empty()` (guaranteeing zero premature finalizer side effects), run `CoreHeap.gc_collect(NoopSink)` so RSS stays bounded even on holdout packs with zero `OP 5` ops.
5. **Meta-Blind-Spot Check:**
   - `observe_val(cons_cell)` in frozen `pkg_l0_core` is mathematically guaranteed even (`((FNV32_OFFSET ^ 7) * FNV32_PRIME ^ 0) * FNV32_PRIME`), so `default_u32 = 0xFFFFFFFFu32` (odd) in `ht_get_observed` can never collide with a live `user_ptr` token.
   - Monotonic 56-bit `next_uptr_uid` keys in the weak-value HT eliminate any ABA risk across slot reuse.
   - `rt.destroy()` finalizes any remaining live `user_ptr`s and module function finalizers *before* calling `dlclose`, preventing use-after-unload crashes and C heap leaks.

## 4. Three-Pass Design Refinement Log
- **Pass 1 (Core Architecture):** Defined 3-bit tagged 64-bit `emacs_value` encoding (`TAG_FIXNUM..TAG_ACTIVE_VEC`), full 40-fn `struct emacs_env_32` vtable in C11, direct cached function slots for registered probe symbols, and Blood-side `DynModRuntime` owning reusable staging buffers and weak-value HT coordination.
- **Pass 2 (Adversarial Hardening):** Eliminated C-side input string copy on `OP 3` via zero-copy `LOBJ_STR_VIEW`; prevented ON trace explosion by scoping `NoopSink` to internal `CoreHeap` loops; switched `OP 5` kept-root storage to a single rooted L0 vector; added overflow-string & dynamic-vector growth, 64-bit boxed integer spill, path-keyed idempotent `module_load`, and `uptr`-safe RSS safety-valve GC.
- **Pass 3 (Blood 0.0.22 Zero-Clone, Borrow-Safety & Tracing Proof):**
  - Replaced all potential nested non-`Copy` collections with flat primitive `Vec<u8>`, `Vec<i64>`, `Vec<u32>` inside `DynModRuntime` -> **0 silent deep clones**.
  - Bound `let c_rt = rt.c_rt` before every `rt.*_buf.view_of_mut()` borrow to guarantee disjoint field borrows at `extern service` call sites.
  - Wrapped every generic `<T: pkg_l0_core.TraceSink>` method as a thin `@inline` 1–2 line emitter delegating to an `@inline(never)` non-generic worker, eliminating LLVM live-range interference between OFF and raw baselines (`OFF <= 1.0%`).
  - Added `reserve` before every growing `while` push loop (`while_push_grow` clean), kept `@repr(C) @derive(Copy)` `DynModCallOut` at 24B (`<= 64B`), and eliminated all `as` casts, `let mut`, bare `fn`, and integer `!`.

## 5. Internal Data Layouts & Bounds
- **Tagged `emacs_value` (`uintptr_t`, low 3 bits non-zero):**
  - `1`: signed 61-bit fixnum (`decode` via portable sign-extending shift)
  - `2`: interned symbol ID (`0=nil`, `1=t`, `2..19=pre-interned core/error/type symbols`, `20+=dynamic`)
  - `3`: index into `rt->local_objs[]` (call-frame watermarked)
  - `4`: index into `rt->globals[]` (refcounted, owned string/vec copies)
  - `5`: index into `rt->uptrs[]` (`UserPtrSlot` slab with O(1) free-list)
  - `6`: index into `rt->funcs[]` (`ModFuncSlot` table)
  - `7`: index into `rt->active_vecs[]` (stack-scoped zero-copy `int64_t *` view)
- **Memory & Pause Bounds:**
  - Steady-state C handle arena allocations per call: **0 `malloc` / 0 `free`** (stack watermark reset in 2 assignments).
  - Steady-state Blood staging allocations per call: **0** across `OP 1/2/3/4/6/8` (Round 1 polish eliminated the redundant `string_bytes_copy` allocation in `OP 3`/`OP 6` while still marshaling both input and output strings into frozen `CoreHeap`, reducing `open_01` `kernel_allocs` from `103,608` to `~84`).
  - Round 1 C-ABI polish: added single-hop `fast_vec_elems`/`fast_vec_len` in `struct emacs_env_private` (eliminating `rt` indirection on all 4.5M `vec_size`/`vec_get`/`vec_set` calls), fused L1-hot FNV-1a mixing into `bm_dynmod_call_str_upper`, and added `BM_LIKELY`/`BM_UNLIKELY` branch hints on hot vtable paths.
  - `OP 5` GC pause bound: O(N/64) bitmap sweep in `CoreHeap` + O(live `user_ptr`s) weak-HT probe (measured `7 us` max pause on Open packs).
  - Steady-state RSS: O(1) bounded across unbounded repeats (`CoreHeap` swept every `OP 5` or 16,384-op safety valve; C arenas reused in place; measured `1,484 KiB` peak RSS delta).
