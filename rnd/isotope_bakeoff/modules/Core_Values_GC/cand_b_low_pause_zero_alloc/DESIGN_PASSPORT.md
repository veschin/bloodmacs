# DESIGN PASSPORT — `Core_Values_GC` (`cand_b_low_pause_zero_alloc`)

**Module:** `Core_Values_GC` (`L0`, `pkg_l0_core`, `caps: []`)  
**Optimization Charter:** Charter B — `worst_case_and_zero_alloc` (minimize `max_gc_pause_ms`, flat steady-state RSS delta under repeated partial-drop churn, zero steady-state OS `kernel_allocs`, and elimination of pathological asymptotic cliffs).

---

## 1. Primary Research Summary (GNU Emacs 32.0.50 + Measured Physics)

Primary C sources audited:
- `emacs/src/alloc.c` (`mark_and_sweep_weak_table_contents`, `weak_hash_tables`, exact reachability of interned vs uninterned symbols).
- `emacs/src/fns.c` (`Feql`, `Fequal`, `internal_equal_1`, `internal_equal_cycle`, `same_float`, `keep_entry_p`, `sweep_weak_table`, `Fget`/`Fput`/`plist_put`, `Fappend`, `Fnreverse`, `Flength`, `Fassq`, `Fassoc`).
- `emacs/src/data.c` & `emacs/src/bignum.c` (`arith_driver`, `bignum_arith_driver`, `make_integer_mpz` fixnum promotion/demotion, truncating division toward zero `mpz_tdiv_q`, `Qarith_error`).
- `emacs/src/floatfns.c` (IEEE-754 non-`-ffinite-math-only` preservation of `-0.0`, `+0.0`, and `NaN`).

Measured workload physics driving architectural choices:
- **Ephemeral dominance:** `68.0M` conses (`2,400/ms`) with `98.2%` median (`100%` p90) death rate before GC.
- **Short variable payloads:** `17.5M` strings (`48.2 B` weighted average) with raw unibyte `0x00`/`0x80..0xFF` bytes preserved verbatim, plus `54.8M` vector slots.
- **GC pause sensitivity:** `407` GC runs consuming `10.0%` of wall time in Emacs 32, amplified on partial-drop heavy live sets (`Holdout 01`) and dense weak-value/cyclic/bignum chains (`Holdout 02`).

---

## 2. Adversarial Critique & 3-Pass Design Refinement Log

### Pass 1 — Tagged `Value` Representation & `eq` Identity Trap
- **Initial idea:** Pack short strings (<= 7 bytes) or floats inline into 64-bit `Value` to avoid heap allocation.
- **Adversarial catch:** Violates GNU Emacs 32 `eq` semantics! `(eq (substring "abc" 0 3) (substring "abc" 0 3))` and `(eq (+ 0.5 0.5) (+ 0.5 0.5))` MUST evaluate to `nil` because freshly allocated strings and floats carry distinct object identity (`EQ(a, b)` compares pointers; only `eql`/`equal` compare floats by bits).
- **Refinement:** Reserve inline zero-alloc representation strictly for 62-bit signed fixnums (`[-2^61, 2^61 - 1]`). Give Conses (`01`) and Symbols (`10`, `0=nil`, `1=t`) dedicated 2-bit tags for 1-instruction dispatch, and place Strings/Vectors/Floats/Bignums/HashTables under tag `11` with 3-bit subtags (`low5`). Result: `eq(a, b)` is `a.raw == b.raw` (1 CPU instruction, 100% exact across all types).

### Pass 2 — GC Pause Spikes & Partial-Drop Fragmentation Cliffs
- **Attack A (Sweep cliff on dead capacity):** A naive mark-sweep GC scanning `0..peak_cap` slots or chaining dead objects onto intrusive free-lists touches `O(peak_cap)` cache lines on every GC pause—even after 99% of objects died.
- **Refinement A (64-wide Bitmap Sweep + High-Water-Mark Contraction):** Every fixed-metadata pool (`conses`, `floats`, `str_metas`, `vec_metas`, `bignums`) uses parallel `alloc_bits: Vec<u64>` and `mark_bits: Vec<u64>` plus `hwm_words: u64`. Sweeping 64 conses/floats executes `dead = alloc & ~mark; alloc = mark; mark = 0` (2 CPU instructions per 64 objects, zero dead-cell cache-line writes) and contracts `hwm_words` to the highest live word. Allocation pops bits in O(1) via `trailing_zeros` + `std.u64.clear_lowest`.
- **Attack B (Bump-arena RSS leak on partial drops):** Storing strings or vector payloads in a single bump arena prevents reclaiming memory whenever even 1% of scattered objects survive (`Holdout 01`), causing unbounded RSS growth—while compacting live bytes on every GC causes `O(live_bytes)` pause spikes.
- **Refinement B (Segregated Power-of-Two Flat Slabs):** Strings use 7 flat `ByteSlab` power-of-two size classes (`16, 32, 64, 128, 256, 512, 1024` bytes) + recycled `large_strs` (`> 1024 B`) + class `8` (`len == 0`, 0 bytes). Vectors use 11 flat `ValSlab` classes (`2, 4, 8, ..., 2048` `Value`s) + recycled `large_vecs` (`> 2048`) + class `12` (`len == 0`). Dead slots return to their class `free_slots: Vec<u32>` in O(1) during bitmap sweep: **0 bytes compacted, <= 2x worst-case internal fragmentation, 0 external fragmentation, and 0 steady-state OS `malloc`/`free` across repeated partial-drop rounds.**
- **Attack C (Interned symbol root scanning):** Scanning all interned symbols on every GC wastes pause time when only a small subset carry plists.
- **Refinement C (Sparse `interned_syms_with_plist`):** Only interned symbols whose plist has been mutated are tracked in `interned_syms_with_plist`. Uninterned symbols are excluded from this list and traced strictly when reached from the object graph; when dead, both their `SymMeta` slot and `ByteSlab` name bytes are reclaimed.

### Pass 3 — Pathological Inputs, Exact Parity & Zero-Alloc Scratch Discipline
- **Deep/Cyclic Graphs in `equal` and GC Marking:** Blood 0.0.22 has no guaranteed TCO. Both `gc_collect` and `equal` are 100% iterative over pre-allocated `CoreHeap` worklists (`gc_stack`, `eq_stack_a/b`), with `cdr`-spine tail loops achieving **O(1) stack space on arbitrary-length flat lists**. `equal` activates a generation-stamped (`eq_gen`) open-addressed visited-pair table (`eq_vis_a/b/gen`) lazily after 16 steps—O(1) clear via `eq_gen += 1`, zero `memset`, exact coinductive termination on mutually cyclic cons/vector rings (including unrolled rings `(1 . c1)` vs `(1 1 . c2)`).
- **Tombstone-Free Hash Tables:** Indexed separate chaining (`buckets`, parallel `keys`/`vals`/`hashes`/`nexts`, intrusive `free_head`) eliminates open-addressing tombstone cliffs under heavy `remhash`/weak-GC churn. Cached `hashes[ei]` accelerates `equal`-table probes and rehashes without recomputing structural hashes. Dead `HashTable` containers retain their backing `Vec` capacities and recycle via `ht_free_slots`.
- **Canonical NaN & Bignum Seam:** `make_float` / `float_arith` canonicalizes all `NaN` payloads to `0x7FF8000000000000` while preserving `+0.0` (`0x0`) and `-0.0` (`0x8000000000000000`), guaranteeing exact x86-64 Emacs 32 `(eql 0.0 -0.0) -> nil` and `(eql NaN NaN) -> t`. `BignumMeta` stores up to 128-bit magnitudes inline `(l0, l1)` (covering all `fixnum * fixnum` overflows with 0 auxiliary allocs) and spills `> 2` limbs to recycled `big_limbs` with exact Knuth Algorithm D division over pre-allocated scratch buffers (`bn_a/b/r/q/u/v`).

### Pass 4 — Profile-Guided Open Polish (Asymmetric Inlining & Spill Elimination)
- **Measured Open bottleneck:** Initial Open profile passed 100% parity with `gc_max = 0.040–0.058 ms`, `rss = 14,140 KiB`, `buf-copies = 0`, and `kernel_allocs = 267–368`, but measured `+16.58%` total ON trace overhead (`+19.14%` on `open_03`) with `CoreHeap.ht_put` blooming to `4348B / 4058B`, `frame=504B`, `spills=163`, `traps=38`.
- **Root cause:** Fat generic `<T: TraceSink>` methods caused (1) an asymmetric LLVM inlining cliff where `NoopSink` bodies inlined into `run_bop1_driver` while `EdgeRingSink` bodies exceeded the inline threshold and suffered out-of-line call + register-spill overhead, and (2) `ht_put`/`ht_get_observed` inlining `val_equal_raw` + `hash_val_equal_depth` + `str_hash32_cached` + `bignum_eq` into one 4.3 KiB frame.
- **Refinement:** Converted all 18 generic `<T: TraceSink>` public methods into 2-line `@inline(always)` wrappers (`sink.emit_hot(...)` + non-generic `*_impl`), eliminating generic code duplication and `sink` live-range overlap. Isolated cold paths (`val_equal_compound_slow`, `hash_val_equal_depth`, `hash_key_slow`, `key_matches_slow`, `str_hash32_slow`, `bignum_eq`, `bignum_hash32`, `int_arith_bignum_slow`, `extract_f64_slow`, `observe_val_raw`, `byte_slab_grow`, `val_slab_grow`) behind `@inline(never)` and added `@overflow(wrap)` on hash/slab/bitmap loops to cut traps and spills.

---

## 3. Opaque `Value` & `CoreHeap` Layout

| Type | `Value.raw` Encoding (64-bit `@derive(Copy)`) | Backing Storage in `CoreHeap` |
|---|---|---|
| Fixnum | `((n - MIN_FIX) & 0x3FFFFFFFFFFFFFFF) << 2` (`low2 = 00`) | Inline (0 heap bytes) |
| Cons | `(idx << 2) \| 1` (`low2 = 01`) | `conses: Vec<ConsCell>` (16B `@derive(Copy)`), bitmap-swept |
| Symbol | `(idx << 2) \| 2` (`low2 = 10`, `0=nil`, `1=t`) | `syms: Vec<SymMeta>` (24B Copy); interned names in `intern_names: Bytes`, uninterned names in `str_slabs` |
| String | `(idx << 5) \| 3` (`low5 = 3`) | `str_metas: Vec<StrMeta>` (16B Copy) + 7 `ByteSlab`s (`16..1024 B`) + recycled `large_strs` |
| Vector | `(idx << 5) \| 7` (`low5 = 7`) | `vec_metas: Vec<VecMeta>` (12B Copy) + 11 `ValSlab`s (`2..2048` slots) + recycled `large_vecs` |
| Float | `(idx << 5) \| 11` (`low5 = 11`) | `floats: Vec<u64>` (canonical NaN IEEE-754 bits), bitmap-swept |
| Bignum | `(idx << 5) \| 15` (`low5 = 15`) | `bignums: Vec<BignumMeta>` (32B Copy; inline 128-bit + recycled `big_limbs`) |
| HashTable | `(idx << 5) \| 19` (`low5 = 19`) | `hts: Vec<HashTable>` (indexed chaining, recycled via `ht_free_slots`) |

---

## 4. Exact Invariants & Worst-Case Asymptotic Bounds

| Operation / Subsystem | Time Complexity (Worst / Amortized) | Steady-State OS Allocs | Guarantee |
|---|---|---|---|
| `make_cons`, `make_float` | O(1) fast path (~3 insns) | `0` | Bitmap word pop; HWM tracked |
| `make_unibyte_string`, `concat_strings` | O(len) bulk `memcpy` | `0` | Segregated `ByteSlab`; `concat_buf` avoids aliasing |
| `make_vector`, `vec_get`, `vec_set` | O(len) / O(1) / O(1) | `0` | Segregated `ValSlab`; 2-phase bounds/type errors |
| `intern_or_make_symbol` | O(1) expected | `0` (interned hit / recycled uninterned) | Zero-alloc `[u8]` obarray lookup |
| `ht_put`, `ht_get_observed`, `ht_remove` | O(1) expected, 0 tombstone decay | `0` | Cached 32-bit avalanche hash + chaining |
| `int_arith` (`+`, `-`, `*`, `/`) | O(1) fixnum; O(m*n) Knuth D bignum | `0` | Exact `[-2^61, 2^61-1]` seam & demotion |
| `compare` (`eq` / `eql` / `equal`) | O(1) / O(1) / O(V + E) cyclic-safe | `0` | Iterative worklist + `eq_gen` O(1) visited table |
| `gc_collect` | O(live + hwm_words + weak_fixpoint) | `0` | 64-wide bitmap sweep, leaf short-circuit, HWM shrink |

All 2-phase error paths (`ERR_WRONG_TYPE`, `ERR_ARGS_OUT_OF_RANGE`, `ERR_ARITH`) record `h.err` without mutating any heap slot or root register.

---

## 5. Blood 0.0.22 Anti-Clone, Safety & Purity Checklist

- **Zero silent deep-clones:** Every non-`Copy` container (`str_slabs`, `val_slabs`, `hts`, `large_strs`, `large_vecs`, `big_limbs`) is indexed strictly in-place (`h.hts[hi].field`); only `<= 32B` `@derive(Copy)` metadata records (`Value`, `ConsCell`, `StrMeta`, `VecMeta`, `BignumMeta`, `SymMeta`) are copied into locals.
- **Zero `[T; N]` inside `Vec` structs:** All slab storage uses flat `std.bytes.Bytes` or `Vec<T>`.
- **Zero BIR `BorrowedDef` hazards:** All computed indices (`cons_idx`, `heap_idx`, `sym_idx`, `.to_u64()`) are bound to `let` locals before indexing nested struct fields.
- **Zero syntax/trap hazards:** No `let mut`, no bare `fn`, no `as` casts, bitwise NOT via `^ std.u64.MAX`, guarded `div`/shifts, `@overflow(wrap)` on all hash/wrapping paths, infallible `v[last]` + `v.truncate(last)` instead of `try v.pop()`.
- **Strict `caps: []` purity & file modularity:** Zero `std.perf`, `std.sys`, `std.os`, `extern`, or `dbg(`. Split cleanly across 5 sibling files in `pkg_l0_core/` (`value_heap.blood`, `slab_alloc.blood`, `num_arith.blood`, `eq_hash_seq.blood`, `gc_engine.blood`), each well under 1,200 LOC.
- **Zero-cost tracing:** 18 distinct `op_id`s (`1..18`), exactly 1 `sink.emit_hot` per public sink-taking method (none in inner loops) and `sink.emit_boundary` on `gc_collect`.
