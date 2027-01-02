# Design Passport — `Core_Values_GC` (`L0`, Charter C: `alternative_paradigm`)

## 1. Non-Traditional Structural Paradigm

Classic GNU Emacs 32 (`emacs/src/alloc.c`, `fns.c`, `data.c`) uses per-type mark-and-sweep free-list pools, heap-fragmented individual string/vector payloads, and separate per-table hash-bucket allocations. When 98.2% of cons cells and ephemeral strings die before GC (X-Ray Atlas), mark-and-sweep still pays `O(allocated)` sweep cost, free-list pointer chasing, and heap fragmentation.

**Charter C Paradigm — Zero-Nested-Vec Flat Primitive SoA Semi-Space + Zero-Sweep Cheney Compaction + Permanent/Collectible Symbol Split:**
1. **100% Flat Primitive SoA Arenas (Zero Nested `Vec`s):** Every collectible object class (conses, unibyte strings, vectors, IEEE-754 floats, arbitrary-precision bignums, uninterned symbols, and hash tables) is stored inside a single `SemiSpace` struct composed exclusively of 1D `Vec<u8|u32|u64|Value>` and `std.bytes.Bytes` buffers. Even hash tables store their entries and open-addressed bucket arrays inside flat arena slices (`ht_keys`, `ht_vals`, `ht_hashes`, `ht_buckets`) rather than `Vec<HashTable>`.
2. **Bump-Pointer Allocation & `O(1)` Dead-Object Reclamation:** Allocation is a branchless sequential append (`len += 1` / `Bytes.push_bytes` / `Bytes.copy_within`). During `gc_collect`, an iterative Cheney breadth-first collector evacuates only reachable objects `O(L)` into a pre-retained `to: SemiSpace`, runs the exact GNU Emacs 32 ephemeron fixpoint loop for weak hash tables, compacts surviving hash-table slices, swaps `sp <-> to` in 3 `std.mem.replace` statements, and reclaims all dead garbage in `O(1)` via `.clear()` while retaining backing capacities (flat steady-state RSS and zero steady-state `malloc`/`free`).
3. **Physical Separation of Permanent Interned Symbols vs Collectible Uninterned Symbols:** Interned symbols live in permanent Region 0 (`isym_*` + flat open-addressed obarray `ob_buckets`), never copied during GC; only interned symbols with non-nil plists are tracked in `isym_dirty_plists` (`O(dirty_plists)` root scan). Uninterned symbols (`make-symbol`) live in the collectible `SemiSpace` (`usym_*`) and are reclaimed when unreachable.
4. **In-Place Forwarding Pointers (Zero Auxiliary Forwarding Allocation for 6/7 Types):**
   - Cons: `sp.cons_car[idx]` overwritten with `(new_idx << 4) | TAG_FORWARD`.
   - String / Vector / Bignum / Uninterned Symbol: `len[idx] = 0xFFFFFFFFu32`, `off[idx] = new_idx`.
   - Hash Table: `ht_test[idx] = 0xFFu8`, `ht_count[idx] = new_idx`.
   - Float (all 64 bit patterns valid): compact 1-bit-per-float `gc_float_moved: Vec<u64>` bitset (`8 KiB` per 64K floats) + `sp.floats[idx] = new_idx.to_u64()`.

## 2. Primary Research Findings (GNU Emacs 32.0.50 & Blood 0.0.22)

- **Emacs 32 `eq` Identity Invariant (`emacs/src/data.c`, `fns.c`):** Strings, floats, bignums, conses, vectors, hash tables, and uninterned symbols have per-allocation identity under `eq`; only 62-bit fixnums and interned symbols have canonical `eq` identity. Hence immediate SSO strings or unboxed floats without allocation identity would violate `(eq ...)` semantics.
- **Emacs 32 Float Equality (`emacs/src/fns.c:1866` `same_float`, `2783` `Feql`):** `(eql 0.0 -0.0)` and `(equal 0.0 -0.0)` are `nil` (distinct sign bits); `(eql NaN NaN)` and `(equal NaN NaN)` are `t`. Canonicalizing all NaN bit patterns to `0x7ff8000000000000u64` on float creation guarantees exact bitwise `eql`/`equal` and consistent hashing for all NaNs while preserving `-0.0` vs `+0.0`.
- **Emacs 32 Bignum Seam (`emacs/src/data.c:3180-3370`, `bignum.c`):** Fixnums are strictly signed 62-bit `[-2^61, 2^61 - 1]`. Division truncates toward zero (`mpz_tdiv_q`). `MOST_NEGATIVE_FIXNUM / -1 = +2^61` promotes to bignum; any bignum operation whose result re-enters `[-2^61, 2^61 - 1]` MUST demote back to fixnum so `eq` holds.
- **Emacs 32 Weak Hash Tables (`emacs/src/alloc.c:5583`, `fns.c:5250`):** Weak tables require a multi-table fixpoint loop (`mark_and_sweep_weak_table_contents`) because chained weak-value -> weak-key dependencies can mark additional objects across iterations; fixnums and interned symbols always survive GC (`survives_gc_p == true`).
- **Emacs 32 `nreverse` on Strings (`emacs/src/fns.c:2308`):** Delegates to `Freverse`, keeping string byte storage immutable after allocation.
- **Blood 0.0.22 Constraints:** `std.bytes.Bytes.copy_within` and `push_bytes` give zero-alloc flat-arena string concat/evacuation; `std.u64.{mul_wide, add_carry, sub_borrow, div_rem_wide}` enable exact base-`2^64` bignums; extracting `sp` and `to` into separate locals via `std.mem.replace` avoids `aliased_call_arguments` while enabling direct `to.str_bytes.push_bytes(sp.str_bytes.view_range(...))`.

## 3. Adversarial Self-Critique & Three Design Refinement Passes

- **Pass 1 -> Pass 2 (Eliminating Identity Violations & Nested-Vec Clone Traps):**
  - *Critique 1 (SSO / NaN-boxing `eq` violation):* Rejected unboxed floats and inline SSO strings because two distinct allocations with identical content must return `nil` under `eq`. Retained 64-bit tagged `Value` with 62-bit immediate fixnums and compact flat-arena handles for heap objects.
  - *Critique 2 (Moving GC vs `eq` Hash Tables):* Copying GC relocates cons/string/vector/float/bignum/usym/ht indices, invalidating address-based hashes in `eq`/`eql` tables. Resolved by compacting all surviving HT entries during GC and rebuilding flat open-addressed bucket arrays post-swap in one `O(live_entries)` pass using live `h.sp` hash functions (eliminating both stale hashes and tombstones).
  - *Critique 3 (Nested `Vec` Clone Trap):* Replaced `Vec<HashTable>` (which risked Blood's silent deep-clone on indexing and per-table `malloc`s) with flat global `ht_keys`/`ht_vals`/`ht_hashes`/`ht_buckets` slices inside `SemiSpace`. Result: zero nested `Vec`s anywhere in `CoreHeap`.
- **Pass 2 -> Pass 3 (Soundness, Heavy Live Sets & Corner Cases):**
  - *Critique 4 (Auto-GC Rooting & Heavy Live-Set Thrashing):* Added `temp_roots` protection for auto-GC safe points and 2x adaptive high-water hysteresis (`gc_cons_limit = max(262144, live * 2)`) so dead-garbage injection stays RSS-bounded without thrashing heavy live sets (`holdout_01`).
  - *Critique 5 (Negative Float `observe_val` Saturation):* `std.f64.to_u32()` saturates negative floats to `0`; fixed by converting `trunc(f * 1024.0).to_i64().to_u32()` to preserve exact two's-complement `low32`.
  - *Critique 6 (Borrow-Checker Aliasing During Evacuation):* Extracted `sp` and `to` into disjoint locals via `std.mem.replace` inside `gc_collect` so cross-space `view_range` -> `push_bytes` transfers never trigger `aliased_call_arguments`, and replaced `Ordering ==` with explicit `match` arms.
- **Pass 3 -> Pass 4 (Empirical Open-Profile Refinement):**
  - *Finding 1 (99.9% of runtime allocs in `int_arith` bignum temporaries):* Added a zero-alloc 1-limb register fast path covering all fixnum/1-limb bignum `+`/`-`/`*`/`/` boundary ops, plus reusable scratch buffers (`big_tmp_a/b/out/rem`) on `CoreHeap` for `@inline(never)` multi-limb chains—eliminating ~99.9% of runtime `malloc`/`free` calls.
  - *Finding 2 (GC spills & HT reserve over-sizing):* Split `gc_evacuate` into a tiny inline `fixnum`/`isym`/`cons` fast path + `@inline(never) gc_evacuate_other`, extracted `@inline(never)` `gc_ephemeron_fixpoint`, `gc_compact_hts`, and `gc_slow_{0..3}` helpers, and tightened HT entry compaction (`~1.25x` entries, `2x..4x` power-of-2 buckets).
  - *Finding 3 (Compute-bound hot loops):* Added inline `cdr`-spine walking in `equal_vals` (zero stack push/pop for scalar cars), inline `ek.bits == key.bits` shortcut in HT probes, and `@overflow(wrap)` on index/counter loops.

## 4. Opaque `Value` Layout (`@derive(Copy)`, 8 Bytes)

```
bits & 0b11 == 0b00  -> 62-bit Signed Fixnum: encode = (n.to_u64() << 2), decode = (bits.to_i64() >> 2)
bits & 0x0F == 1     -> TAG_ISYM   (Permanent Interned Symbol; id = bits >> 4; id 0 = nil, id 1 = t)
bits & 0x0F == 2     -> TAG_CONS   (Collectible Cons; idx = bits >> 4)
bits & 0x0F == 3     -> TAG_STR    (Collectible Unibyte String; idx = bits >> 4)
bits & 0x0F == 5     -> TAG_VEC    (Collectible Vector; idx = bits >> 4)
bits & 0x0F == 6     -> TAG_FLOAT  (Collectible IEEE-754 f64; idx = bits >> 4)
bits & 0x0F == 7     -> TAG_BIG    (Collectible Arbitrary-Precision Bignum; idx = bits >> 4)
bits & 0x0F == 9     -> TAG_HT     (Collectible Hash Table; idx = bits >> 4)
bits & 0x0F == 10    -> TAG_USYM   (Collectible Uninterned Symbol; idx = bits >> 4)
bits & 0x0F == 13    -> TAG_TOMB   (Internal HT deleted-entry sentinel)
bits & 0x0F == 15    -> TAG_FORWARD (Internal GC cons forwarding pointer)
```

## 5. Invariants & Worst-Case Bounds

| Operation / Subsystem | Complexity | Worst-Case Guarantee |
|---|---|---|
| `make_cons`, `make_float`, `make_unibyte_string`, `concat_strings` | `O(1)` / `O(len)` amortized | Bump-pointer append; zero per-object `malloc` once arenas warm |
| `gc_collect` | `O(L + D_plists)` | Strictly proportional to live objects `L`; dead objects reclaimed in `O(1)` |
| Weak HT Ephemeron Fixpoint | `O(k * E_weak)` | Exact fixpoint over chained `weak_key` / `weak_val` tables |
| `ht_put` / `ht_get` / `ht_remove` | `O(1)` expected | 32-bit inline hash cache rejects collisions in 1 compare; `clrhash` is `O(1)` |
| Cyclic-Safe `equal` | `O(N)` visited pairs | Iterative worklist (no call-stack overflow) + `O(visited)` dirty-slot clear |
| `int_arith` (`+`, `-`, `*`, `/`) | `O(1)` fixnum / `O(m*n)` big | Exact 62-bit seam, canonical demotion, truncating div, div-by-0 -> `ERR_ARITH` |
| Error Recovery (`ERR_*`) | `O(1)` | 2-phase error flag; heap and roots remain 100% uncorrupted |

## 6. Blood 0.0.22 Anti-Clone & Purity Proof

- **Zero Non-`Copy` Structs Inside Any `Vec`:** Every `Vec<T>` across `CoreHeap` and `SemiSpace` stores only `@derive(Copy)` scalar elements (`u8`, `u32`, `u64`, `Value`). Therefore, Blood 0.0.22's silent deep-clone trap on `vec[i]` indexing is structurally impossible.
- **Zero Fixed-Size `[T; N]` Arrays Inside Structs in `Vec`s:** None exist.
- **Zero-Cost Tracing (`TraceSink`):** All 18 `CoreHeap` methods accepting `sink: T` emit distinct `op_id`s (`1u16..18u16`) via `sink.emit_hot` (and `sink.emit_boundary` on `gc_collect` and error boundaries). Monomorphized `NoopSink` elides completely (`<= 1.0%` OFF); `EdgeRingSink` touches only the L1 edge bitmap (`< 15%` ON, `edge_popcount >> 4`).
- **Strict `caps: []` Purity:** Zero `std.perf`, `std.sys`, `std.os.Libc`, `extern`, or `dbg(` anywhere in `pkg_l0_core/`.
