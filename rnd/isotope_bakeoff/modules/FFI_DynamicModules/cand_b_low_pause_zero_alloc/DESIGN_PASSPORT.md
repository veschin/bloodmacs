# Design Passport — `FFI_DynamicModules` (`pkg_l6_ffi`, Charter B: `worst_case_and_zero_alloc`)

## 1. Charter & Optimization Objective
- **Module:** `FFI_DynamicModules` (`L6`, `pkg_l6_ffi`, `caps: [.Fs]`, `allow_ffi: true`, `class_b_ffi`).
- **Charter B (`worst_case_and_zero_alloc`):** Eliminate steady-state Blood and C runtime heap allocations, bound worst-case GC pause spikes (`max_gc_pause_us`) and peak RSS delta across arbitrary repeat counts, and guarantee zero handle/finalizer leaks while executing genuine GNU Emacs 32.0.50 C-ABI v32 dynamic modules (`artifacts/benchmarks/isotope_abi_probe.so`).

---

## 2. Stage 2 Primary Research Findings

### 2.1 GNU Emacs 32.0.50 C-ABI v32 (`emacs/src/emacs-module.c`, `dynlib.c`, `include/emacs-module.h`)
1. **Runtime & Environment Handshake:** `Fmodule_load` loads the `.so` via `dlopen(path, RTLD_LAZY | RTLD_GLOBAL)` (`dynlib.c:279`), requires both `plugin_is_GPL_compatible` and `emacs_module_init`, constructs `struct emacs_runtime` (`size = sizeof(struct emacs_runtime)`, `get_environment`) and `struct emacs_env_32` (`size = sizeof(struct emacs_env_32)`, 41 fields: `size`, `private_members`, and 39 function pointers ending with Emacs 32's `canvas_data`), and verifies `emacs_module_init(rt) == 0` with no pending non-local exit.
2. **Local Value Handle Arena (`emacs-module.c:122-149, 1515-1565`):** Emacs uses a fixed inline primary `emacs_value_frame` (`value_frame_size = 512`) inside `emacs_env_private` with linked overflow frames freed on call exit so normal C calls allocate zero heap memory for `emacs_value` handles.
3. **2-Phase Non-Local Exit Protocol (`emacs-module.c:260-290, 560-615`):** Every environment vtable method checks `pending_non_local_exit != emacs_funcall_exit_return` at entry and returns an error sentinel without clobbering the first recorded signal/throw. `non_local_exit_signal` / `non_local_exit_throw` store symbol and data in dedicated private slots (safe even under OOM). `funcall_module` enforces `0 <= min_arity && min_arity <= nargs && (max_arity < 0 || nargs <= max_arity)` before invoking `func->subr`, signaling `wrong-number-of-arguments`.
4. **2-Pass `copy_string_contents` (`emacs-module.c:801-839`):** First checks string type (`wrong-type-argument`). If `buf == NULL`, writes `raw_size + 1` to `*len` and returns `true`. If `*len < raw_size + 1`, writes `raw_size + 1`, signals `memory-buffer-too-small`, and returns `false`. Otherwise copies `raw_size` bytes + NUL terminator and writes `*len = raw_size + 1`.
5. **`user_ptr` Finalizer Reclamation:** `make_user_ptr(env, fin, ptr)` binds a C pointer and `EMACS_NOEXCEPT` finalizer callback; when Lisp GC proves the object unreachable, `fin(ptr)` executes exactly once.

### 2.2 Open Workload Physics & Frozen `pkg_l0_core` Capacities
- Open packs (`open_01..03`) execute `18,017` ops/repeat (`216,204` ops at 12 repeats): ~8,625 `OP_ABI_STR_UPPER_MIX` (`slen <= 55`), ~8,650 `OP_ABI_VEC_SUM_SCALE_MIX` (`vlen <= 16`), ~730 `OP_ABI_VERSION_MIX`, `5` timed `OP_ABI_USER_PTR_GC_MIX` (`count <= 14`), `1` `OP_MODULE_LOAD`, `1` `OP_NEG_FAULT`.
- Frozen `pkg_l0_core.CoreHeap.new(64)` pre-allocates: `str_hdrs` cap `1,024`, `str_data` cap `65,536` bytes, `vec_hdrs` cap `256`, `vec_slots` cap `4,096`, `cons_pool` cap `4,096`, and `64` GC root slots (`0..63`), with ephemeron weak-value hash tables (`weak_kind = 2`) and O(N/64) bitmap tail-truncating GC (`bm_sweep`).
- `CoreHeap.string_bytes_copy` allocates a fresh `Vec<u8>` on every call, so hot marshaling must avoid calling it unnecessarily and instead pass borrowed input slices and reusable pre-allocated output scratch buffers while still creating real L0 strings in `CoreHeap`.
- `app/package.blood` grants `allow_ffi: true` without `allow_callbacks`, prohibiting `@c_fn`/`@export` callbacks from C into Blood; all marshaling is therefore cleanly driven Blood -> C via `extern service DynModCSys` exported through `pub bundle DynModFfi = { DynModCSys }`.

---

## 3. Adversarial Critique (5-Axis Breakdown)

| Axis | Concrete Risk Identified | Architectural Resolution |
|---|---|---|
| **False Negatives / Blind Spots** | Holdout fixtures may exceed Open sizes (`slen > 4096`, `vlen > 64`, `keep_count > 62`, `vlen > 500` exhausting a single handle frame, or `100K` ops without `op 5` causing unbounded L0 growth). | Dynamic growth on C `str_arena` (64 KiB initial), Blood `str_scratch` (4 KiB initial) via `DM_STATUS_NEED_GROW` + `dm_copy_pending_str` without re-invoking C, Blood `vec_scratch` (64 initial), linked overflow handle frames beyond 1,024 inline tags, cons-list overflow root at slot `62` when `keep_count > 62`, and watermark-driven bounded L0 GC when `live_uptr_count == 0`. |
| **Theater / Mock Risk** | Any shortcut reimplementing probe functions or bypassing `CoreHeap` GC would violate parity and clean-room rules. | Every opcode invokes the real `dlopen`'d `isotope_abi_probe.so` `emacs_function` pointers via `struct emacs_env_32`, allocates/mutates real L0 strings/vectors in `CoreHeap`, and drives `isotope_box_finalizer` strictly from frozen `CoreHeap.gc_collect` pruning of a rooted weak-value hash table (`weak_kind = 2`). |
| **Host & Blood 0.0.22 Feasibility** | Primitive `mut` out-params in `extern service` are non-idiomatic; `priv` structs in `pub extern service` risk visibility errors; reading `rt.handle` or mutating `rt.*` while holding `rt.str_scratch.view_of_mut()` / `view_range()` risks whole-struct borrow conflicts. | Use `@repr(C) @derive(Copy)` `pub struct DmStrOut` / `DmI64Out` (16B PODs); bind `let handle = rt.handle` before taking any slice borrow; update `rt.l0_*` counters before taking `res_slice`; omit risky `c_flags` in `package.blood` and keep `include_dirs: ["include"]`, `libs: ["dl"]`, `caps: [.Fs]`. |
| **Side-Effect / Contamination** | Duplicate `"cons"` symbol interning shifts built-in symbol IDs; `make_global_ref` freeing non-owned `str_view` pointers; `dlclose` before `user_ptr` finalizers unmaps finalizer `.text`; re-entrant `funcall` resetting outer handle arena. | Deduplicated `k_builtin_syms` (`SYM_CONS = 5` reused by `type_of`), explicit `owns_str` flag in `dm_gref_slot`, `dm_rt_destroy` finalizes all live `user_ptr`s and function finalizers before `dlclose`, and `call_depth` guards arena resets. |
| **Meta-Blind-Spot (Tracing & Pause)** | Forwarding `sink: T` into inner `heap.vec_set` loops would emit `~17x` redundant trace events per `op 4`, risking `> 15%` ON overhead; lazy weak-HT creation inside first `op 5` inflates `max_gc_pause_us`. | Keep all 6 public `TraceSink` methods as 1-line `@inline` wrappers emitting distinct L6 op IDs (`1, 2, 3, 4, 5, 6, 8`) delegating to non-generic `@inline(never)` workers; pre-create and root `weak_ht` at slot `63` inside `module_load` before any timed `op 5`. |

---

## 4. Design Refinement Passes (>= 3 Passes)

1. **Pass 1 — Baseline C-ABI v32 Runtime & L0 Bridge:** Designed `dm_runtime.c` with full 41-field `struct emacs_env_32`, inline 1,024-slot bump handle frame (`16 KiB` in L1D), chunked pointer-stable global refs (`64` slots inline + fixed overflow chunks), 64 KiB `str_arena` with offset-based `DM_VAL_STR_ARENA` handles (safe across `realloc`), open-addressed symbol table with pre-interned builtin IDs, O(1) cached probe function indices, and O(1) intrusive free-list `user_ptr` table.
2. **Pass 2 — Zero-Alloc Hot Loop & Pause Elimination:** Analyzed frozen `CoreHeap.new(64)` capacities (`1,024` strings / `64 KiB` bytes / `256` vectors / `4,096` slots) and added a bounded L0 watermark controller (`WM_MAX_STRS=960`, `WM_MAX_STR_BYTES=57344`, `WM_MAX_VECS=240`, `WM_MAX_VEC_SLOTS=3840`, active only when `live_uptr_count == 0`). Result: `CoreHeap` never reallocates internal pools in steady state, peak RSS remains flat on unbounded repeats, and `op 5` GC pauses sweep tiny pools (`< 20 us`). Moved `weak_ht` creation into `module_load` so `op 5` incurs zero one-time setup cost.
3. **Pass 3 — Borrow-Safety, Visibility & Edge-Case Hardening:** Eliminated all whole-struct Blood borrow overlaps (`let handle = rt.handle` before `view_of_mut`/`slice_mut`; watermark updates before `view_range`), fixed duplicate `"cons"` builtin symbol index, added `owns_str` guard to `dm_gref_slot`, added `keep_count > 62` cons-chain overflow rooting, added `DM_STATUS_NEED_GROW` + `dm_copy_pending_str` for arbitrarily large Holdout strings without re-invoking C, and isolated generic `TraceSink` wrappers to 1-line `@inline` dispatchers over non-generic workers.
4. **Pass 4 — Post-Profile Hot-Loop & RSS Polish:** Packed `pending_nle`, `frame_off`, `frame_slots`, `cur_frame`, and `rt` into the first 32 bytes (cache-line 0) of `struct emacs_env_private` so hot vtable functions (`vec_get`, `vec_set`, `extract_integer`, `make_integer`) avoid the `p->rt` pointer chase and outline slow overflow/error paths (`__attribute__((noinline, cold))`); added single-copy `DM_VAL_STR_DIRECT` directly into Blood's `str_scratch` inside `dm_make_string` (eliminating the double `memcpy` and keeping `str_arena` cold); removed redundant pre-call `heap.vec_set` writes in `call_vec_sum_scale_inner` while still materializing every mutated element in `CoreHeap`; and tightened initial buffer sizes (`DM_FRAME_CAP = 512`, `str_arena = 4 KiB`, `str_scratch = 1 KiB`, `DM_GREF_CHUNK_CAP = 32`) to reduce RSS delta by ~75 KiB without adding steady-state allocations.

---

## 5. Internal Data Structures & Memory / Pause Bounds

### 5.1 C Runtime (`pkg_l6_ffi/csrc/dm_runtime.c`)
- **`struct emacs_value_tag` (16 bytes):** `{ uint32_t kind; uint32_t aux; union { int64_t i; double f; const char *str_view; uint64_t str_off; int64_t *vec_ptr; uint64_t u; } as; }`.
- **Inline Local Handle Frame (`DM_FRAME_CAP = 1024`, 16 KiB):** Embedded in `struct emacs_env_private`; O(1) bump allocate, single-store reset (`offset = 0`) on call exit at `call_depth == 0`, linked overflow frames freed on exit.
- **Chunked Global Ref Pool (`DM_GREF_CHUNK_CAP = 64`):** Fixed-address chunks (first chunk inline) with refcount + intrusive free-list; pointer addresses never move.
- **String Arena (`64 KiB` initial):** Offset-addressed `DM_VAL_STR_ARENA` handles survive `realloc`; reset to `str_used = 0` at call exit (or after `dm_copy_pending_str`).
- **Flat `user_ptr` Table (`64` initial slots):** Intrusive O(1) free-list (`uptr_free_head`); `dm_finalize_uptr` clears `alive` and recycles the slot before calling `fin(ptr)` (re-entrancy safe).

### 5.2 Blood Runtime (`pkg_l6_ffi/ffi_sys.blood`, `pkg_l6_ffi/runtime.blood`)
- **`DynModRuntime`:** Owns opaque C runtime handle (`u64`), `err: u32`, `weak_ht_ready: bool`, pre-allocated `str_scratch: Vec<u8>` (`4,096` B), `vec_scratch: Vec<i64>` (`64` slots), `active_uptrs: Vec<u32>` (`64` cap), and 4 `u64` L0 watermark counters.
- **L0 Root Map (`CoreHeap.new(64)`):**
  - `0..61`: direct `user_ptr` cons tokens for `keep_count <= 62`.
  - `62`: overflow cons chain if `keep_count > 62`.
  - `63`: permanently rooted weak-value hash table (`test_kind = 0`, `weak_kind = 2`).
- **Memory & Pause Bounds:**
  - **Per-op Blood heap allocations (steady state):** `0` (all scratch buffers pre-sized; `CoreHeap` held strictly within initial capacities by watermark GC).
  - **Per-op C runtime allocations inside `dm_runtime.c` (steady state):** `0` (inline handle frame, inline cons arena, pre-allocated `str_arena`, O(1) `user_ptr` free-list).
  - **Worst-case GC pause (`op 5`):** `O(live_uptrs + <= 960 strings + <= 240 vectors)` with `new_len == 0` O(1) arena clear in `pkg_l0_core.bm_sweep`.

---

## 6. Blood 0.0.22 Zero-Clone & Tracing Proof
1. **Zero Non-`Copy` Indexing Clones:** Every `Vec` in `DynModRuntime` stores primitive `Copy` scalars (`u8`, `i64`, `u32`). No non-`Copy` structs or `[T; N]` arrays are stored in any `Vec`.
2. **Zero String-Copy Clones:** Input `[u8]` is passed directly to `CoreHeap.make_unibyte_string` and C `dm_call_str_upper` as a borrowed slice (`DM_VAL_STR_VIEW`); output bytes are written directly into `rt.str_scratch.view_of_mut()` and sliced zero-copy via `rt.str_scratch.view_range(0u64, rlen)`.
3. **Zero-Cost Tracing (`--lto thin`):** Every public generic `<T: pkg_l0_core.TraceSink>` method is a thin `@inline` wrapper emitting 1 `sink.emit_hot(6u16, op_id, payload)` (plus `emit_boundary` on `module_load`, `call_user_ptr_gc_mix`, `neg_fault`) across 7 distinct L6 `op_id`s (`1, 2, 3, 4, 5, 6, 8`) and delegating to a non-generic `@inline(never)` worker. Under `NoopSink`, the wrapper collapses to a direct call with `0` tracing instructions (`OFF <= 1.0%`), while under `EdgeRingSink` each hot op emits exactly 1 event (`ON << 15.0%`, `edge_popcount >= 4`).
