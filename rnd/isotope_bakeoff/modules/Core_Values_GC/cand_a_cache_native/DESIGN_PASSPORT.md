# Design Passport — `Core_Values_GC` (`L0`, Charter A: `cache_and_native_stack`)

## 1. Charter & Architectural Thesis
- **Assigned Charter:** `cache_and_native_stack` — maximize CPU L1/L2/L3 cache locality, flat contiguous memory layouts, branch predictability, and native Blood 0.0.22 zero-copy/ownership/monomorphization primitives across hot allocation, lookup, equality, arithmetic, and GC reclamation paths.
- **Measured Workload Physics (GNU Emacs 32.0.50 X-Ray Atlas + Open Packs):**
  - Ephemeral cons dominance: `68.0M` conses (`2,399.6/ms`), `98.2%` median (`100.0%` p90) death rate before next GC.
  - Raw unibyte strings: `17.5M` strings (`48.2B` avg), `0x00` and `0x80..0xFF` preserved verbatim, high `make_unibyte_string` + `concat_strings` bursts.
  - Vectors: mixed long-lived large vectors (`1K..2K` slots) and ephemeral short vectors (`~25` slots).
  - Hash tables: `eq` (dominant, including weak-key/weak-val tables), `eql`, and `equal` tables with dense `put`/`get_observed` traffic.
  - GC pauses: externally timed `max_gc_pause_us` on every `OP_GC_COLLECT`, plus flat steady-state RSS across repeated churn rounds.

## 2. Primary GNU Emacs 32.0.50 Research Findings
Verified directly against `emacs/src/{alloc,data,fns,bignum,floatfns}.c`:
1. **Boxed Identity for Floats & Bignums (`fns.c:2783` `Feql`, `fns.c:1866` `same_float`):**
   - Two separately allocated floats or bignums with equal values are `eql` and `equal`, **NOT** `eq` (only immediate fixnums and interned symbols share value identity under `eq`). NaN-boxing floats as immediates would violate Emacs 32 `eq` semantics and prevent weak-table GC reclamation of unreachable floats.
   - `(eql 0.0 -0.0)` is `nil`, `(equal 0.0 -0.0)` is `nil`, `(eql NaN NaN)` is `t`, `(equal NaN NaN)` is `t`.
2. **62-Bit Signed Fixnum Seam (`bignum.c:130` `make_integer_mpz`, `data.c:3254` `arith_driver`):**
   - Exact range `[-2^61, 2^61 - 1]`. Overflowing `+`, `-`, `*`, `/` promotes seamlessly to exact arbitrary-precision bignum; any result back inside fixnum range **demotes immediately** to fixnum so `eq` holds against equal fixnums. Division truncates toward zero (`mpz_tdiv_q`), and division by zero signals `ERR_ARITH`.
3. **Cyclic-Safe `equal` (`fns.c:2854` `internal_equal_1`, `fns.c:3020` `internal_equal_cycle`):**
   - Cons spines use zero-alloc Brent cycle detection; deep or general cyclic graphs (cons cars, self-referential vectors) use a coinductive `(o1, o2)` visited set.
4. **Ephemeron Weak Hash Tables (`fns.c:5272` `sweep_weak_table`):**
   - `weak_key`: keeps value alive iff key survives; deletes entry if key is unreachable.
   - `weak_val`: keeps key alive iff value survives; deletes entry if value is unreachable.
   - Requires a true fixpoint mark loop before pruning so transitive chains across multiple weak tables resolve identically to GNU Emacs 32.
5. **Symbols & Plists (`fns.c:2646` `Fget`, `fns.c:2727` `Fput`):**
   - Interned symbols (including `nil` and `t`) are permanently rooted in the obarray; uninterned symbols (`make-symbol`) are GC-reclaimable. Plist lookups match properties via `eq`.

## 3. Adversarial Self-Critique & 3 Refinement Passes

### Pass 1 (Baseline Typed Slabs)
- Initial sketch: 64-bit tagged `Value` with separate `Vec` pools per type (`Vec<ConsCell>`, `Vec<Vec<u8>>` for strings, `Vec<Vec<Value>>` for vectors, free-index `Vec<u32>` stacks, per-table open-addressed hash tables).

### Pass 2 (Adversarial Critique & Eliminating Allocation/Sweep Cliffs)
- **Attack 1 (String & Vector `malloc` Explosion):** `Vec<Vec<u8>>` and `Vec<Vec<Value>>` incur one OS heap allocation per string/vector and fragment RSS.
  - **Fix:** Replace per-object `Vec`s with flat contiguous arenas: `str_data: std.bytes.Bytes` + 16B `StrHeader` (`off, len, hash, pad`), `vec_slots: Vec<Value>` + 8B `VecHeader` (`off, len`), and `big_limbs: Vec<u64>` + 12B `BigHeader`. Use `Bytes.push_bytes` and zero-fill-free `Bytes.write_spare` + SIMD `SpareWriter.copy_within` for `concat_strings`.
- **Attack 2 (GC Pause Spike on 98% Ephemeral Conses):** Pushing 98,000 dead cons indices onto a `Vec<u32>` free stack during sweep adds ~100 us pause and scrambles allocation order (LIFO cache thrashing).
  - **Fix:** **64-bit Hardware-Bitmap Sweeper (`tzcnt` + `blsr` + Tail Truncate).** Sweep walks mark words from the top to O(1)-truncate dead tails, then computes `free_bits[w] = marks[w] ^ u64.MAX` in `O(N/64)` words (~1 us for 64K conses). Allocation extracts sequential L1-contiguous indices via `trailing_zeros()` + `clear_lowest()`, giving hardware-prefetcher-friendly sequential cons layout!
- **Attack 3 (Heavy Live-Set Compaction Thrash):** Unconditionally compacting `str_data`/`vec_slots` on every GC hurts heavy-live-set workloads (`holdout_01`).
  - **Fix:** **Compaction Threshold Hysteresis** — compact ping-pong arenas only when `dead >= live` (`>= 50%` waste) or dead bytes/slots exceed a modest cap (`64 KiB` / `16K` slots), achieving ~0 us pause on mostly-live sets and flat RSS on ephemeral churn.

### Pass 3 (Micro-Architectural Polish & Exact Parity Tightening)
- **Attack 4 (Fixnum Add/Sub Shift Overhead):** Decoding/encoding fixnums around `+`/`-` adds 3 shifts and 2 range branches.
  - **Fix:** Place 62-bit signed fixnums in bits `63..2` with tag `0b00` (`raw = n << 2`). Then `i64` signed overflow on `a_s + b_s` or `a_s - b_s` matches exact 62-bit overflow `[-2^61, 2^61 - 1]` with zero shifts and one branchless overflow predicate `((r ^ a) & (r ^ b)) < 0`!
- **Attack 5 (Symbol Plist Cons Churn & Obarray Allocation):** Allocating 2 cons cells per `sym_put_prop` pollutes the cons pool; using `Map<Vec<u8>, u32>` allocates on slice lookup.
  - **Fix:** Inline 1-entry `(prop0, val0)` cache directly inside `SymEntry` + flat `plist_extra: Vec<PlistNode>` overflow pool (0 cons churn, 1 cache-line hit for common 1-property symbols). Build a flat open-addressed obarray indexing directly into contiguous `sym_names: std.bytes.Bytes` for zero-alloc slice interning; isolate uninterned symbol names in compactable `usym_names: std.bytes.Bytes`.
- **Attack 6 (Hash Table Tombstone Degradation & Weak-GC Pause):** Open-addressed tables with tombstones degrade after weak-GC drops 90%+ entries.
  - **Fix:** Split `HtTable` into cache-dense 16B `entries: Vec<HtEntry>` (4 `(key, val)` pairs per 64B cache line, sentinel `VAL_EMPTY = 0x17u64`) + 4B `hashes: Vec<u32>` (16 hashes per cache line). Use **Knuth Algorithm R backward-shift deletion** (zero tombstones ever!) and direct in-place re-insertion on weak-table pruning.

### Pass 4 (Profile-Driven Open Polish)
- **Measured Hotspots on Open Packs:** `blood profile --alloc` showed 99.9% of `kernel_allocs` (`337K` on `open_01`, `584K` on `open_03`) came from temporary `Vec<u64>` allocations inside `int_arith_slow` (`mag_add`/`mag_sub`), and static analysis flagged `CoreHeap.ht_put` (`3973B`, `frame=440B`, `142` spills) due to inlining all 3 test modes + `ht_hash_key` into a single generic `<T: TraceSink>` body.
- **Fixes Applied:**
  1. **Zero-Alloc 1-Limb & 2-Limb Register Bignum Fast Paths + Reusable Heap Scratch (`core_num.blood`):** Added pure-register 64-bit (`<= 1` limb) and 128-bit (`<= 2` limb) bignum arithmetic paths (`add`/`sub`/`mul`/`div`) plus direct `alloc_bignum_1limb`/`alloc_bignum_2limbs` and reusable `CoreHeap.{num_la, num_lb, num_res}` scratch vectors for `>= 3` limbs -> eliminates `~99.9%` of runtime heap allocations.
  2. **Monomorphic Hot/Cold Outlining & Spill Elimination (`core_ht_eq.blood`, `core_alloc.blood`, `core_num.blood`):** Split `CoreHeap.ht_put` and `CoreHeap.ht_get_observed` into compact non-generic per-test workers (`ht_put_eq`/`ht_put_eql`/`ht_put_equal`, `ht_get_eq`/`ht_get_eql`/`ht_get_equal`) and made all `<T: TraceSink>` API entry points thin `@inline` shells that emit `sink.emit_hot` **before** calling non-generic workers (eliminating `sink` pointer spills across slow paths, cutting I-cache duplication 2x, and lowering both OFF latency and ON trace overhead). Raised initial `HtTable` capacity from `16` to `32` to halve early rehashes.

## 4. Value Encoding & Memory Layout

### 4.1 Opaque 64-Bit `Value` (`@derive(Copy)`)
| Low Tag Bits | Type | Payload | Notes |
|---|---|---|---|
| `..00` (2-bit) | 62-bit Signed Fixnum | `bits[63..2]` (`raw.to_i64() >> 2`) | Zero-shift `+`/`-` overflow test |
| `..01` (2-bit) | Cons cell | `cons_idx = raw >> 2` | Hottest heap type (1-cycle tag test) |
| `..10` (2-bit) | Unibyte String | `str_idx = raw >> 2` | 2nd hottest heap type |
| `000_11` (`0x03`) | Symbol | `sym_idx = raw >> 5` | `0 = nil (0x03)`, `1 = t (0x23)` |
| `001_11` (`0x07`) | Vector | `vec_idx = raw >> 5` | Index into `vec_hdrs` |
| `010_11` (`0x0B`) | Float (`f64`) | `flt_idx = raw >> 5` | Boxed for exact Emacs `eq` & GC |
| `011_11` (`0x0F`) | Bignum | `big_idx = raw >> 5` | Normalized sign-magnitude limbs |
| `100_11` (`0x13`) | HashTable | `ht_idx = raw >> 5` | Index into `hts` |
| `101_11` (`0x17`) | Internal `VAL_EMPTY` | Sentinel | Disjoint from all valid `Value`s |

### 4.2 Arena Struct Sizes & Cache Density
- `ConsCell`: 16 bytes (`car`, `cdr`) -> **4 cells / 64B cache line**.
- `StrHeader`: 16 bytes (`off`, `len`, `hash`, `alive_pad`) -> **4 headers / 64B cache line**; bytes in contiguous `str_data: std.bytes.Bytes`.
- `VecHeader`: 8 bytes (`off`, `len`) -> **8 headers / 64B cache line**; elements in contiguous `vec_slots: Vec<Value>`.
- `Float` pool: `Vec<f64>` (8 bytes/float -> **8 floats / 64B cache line**).
- `BigHeader`: 12->16 bytes (`off`, `len`, `neg`, `pad`); limbs in contiguous `big_limbs: Vec<u64>`.
- `SymEntry`: 32 bytes (`name_off`, `name_len`, `hash`, `interned`, `has_p0`, `plist_head`, `prop0`, `val0`) -> **2 symbols / 64B cache line**.
- `HtEntry`: 16 bytes (`key`, `val`) -> **4 entries / 64B cache line**, paired with `hashes: Vec<u32>` (16 hashes / cache line).

## 5. Worst-Case Complexity & Bounds
- `make_cons`, `make_float`, `car_or_cdr`, `vec_get`, `vec_set`: **O(1)** amortized (2-cycle bitmap extract fast path).
- `make_unibyte_string`, `concat_strings`: **O(len)** single `memcpy` / SIMD `SpareWriter.copy_within`, 0 per-string OS allocs.
- `ht_put`, `ht_get_observed`, `ht_remove`: **O(1)** expected (<=70% load, zero tombstones via backward-shift delete).
- `equal`: **O(min(|G1|, |G2|))** with zero-alloc Brent cycle detection on cons spines and coinductive `eq_seen` table for general cycles (guaranteed termination, bounded recursion depth 12 + explicit worklist).
- `gc_collect`: **O(Live + EphemeronEdges + N_slots/64 + CompactedLiveBytes)** with reusable scratch buffers (`0` GC heap allocations in steady state).
- Tracing: single monomorphized `sink.emit_hot(0u16, op_id, payload)` per API call (18 distinct `op_id`s + boundary events on GC/errors), 0 inner-loop trace emissions -> `<= 0%` OFF overhead, `< 10%` ON overhead, `edge_popcount >> 4`.

## 6. Blood 0.0.22 Anti-Clone & Purity Proof
- **Zero `let x = vec[i]` on non-`Copy` structs:** Only `HtTable` contains inner `Vec`s; every access indexes `h.hts[ti].entries[s]`, `h.hts[ti].hashes[s]`, `h.hts[ti].count` directly in place with `ti: u64` pre-bound to avoid BIR `BorrowedDef`.
- **Zero `[T; N]` inside structs stored in `Vec`:** All pools store flat `@derive(Copy)` scalar structs or contiguous `Vec`/`Bytes` slabs.
- **Zero hidden stdlib clones:** Zero calls to `Vec.get`, `Vec.slice`, `Vec.filter`, or `Map.keys`; bulk copies use `Bytes.push_bytes`, `SpareWriter.copy_within`, and `buf.copy_from_slice`.
- **Pure `caps: []`:** Zero `std.perf`, `std.sys`, `std.os.Libc`, `extern`, or `dbg(` anywhere in `pkg_l0_core/`.
- **All wrapping hash/bitmap/Smi functions annotated `@overflow(wrap)`**; all shifts and divisions guarded against `>= 64` and `0`.
