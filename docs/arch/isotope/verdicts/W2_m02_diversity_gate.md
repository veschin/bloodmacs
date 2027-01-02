# Pre-Build Diversity Gate — `W2-M02` (`L1 Coding_Mule`)

**Date:** 2027-01-02  
**Verdict:** `DIVERSITY_GATE: PASS` (`3/3` genuinely orthogonal architectures; zero clone convergence)

## Orthogonality Audit Across `A`, `B`, `C`

| Dimension | `cand_a_cache_native` (Charter A) | `cand_b_low_pause_zero_alloc` (Charter B) | `cand_c_alt_paradigm` (Charter C) |
|---|---|---|---|
| **Hierarchical `char-table` Engine** | **2-tier adaptive**: `8x16` flat inline range slab (2 KiB) promoting at `>16` ranges to a **flat-slab 4-level radix tree (`64/16/32/128`)** with `CtCell { val, sub }` + node free-lists | **2x64-bit ASCII bitmasks** (O(1) zero-memset `make`) + **strictly sorted coalesced disjoint `CharRange` array** (`O(log R)` binary search, zero-alloc `ct_scratch` swap) | **Compiled-Interval L1d Snapshot**: lazily flattens active parent chain into **`1,280`-entry `0x0000..0x04FF` LUT (5 KiB: ASCII+Latin+Greek+Cyrillic) + `128`-entry `BYTE8` LUT (512 B)** + flattened `hi_intervals` |
| **Multibyte Indexing (`char_at`)** | **`u8x32` SIMD continuation-byte popcount skipping** (`32 - bitmask(0x80..0xBF).popcount()`) + reusable `scratch_cps` | Hard-capped `8 KiB` (`2,048` `u32`) `cp_cache` with AVX2 `find_non_ascii` linear fallback | Single shared `(slot, gen)`-keyed lazy `cp_cache` bypassed whenever `!multibyte \|\| is_ascii` |
| **Casefold & Base64 Pipeline** | `std.simd.u8x32` branchless ASCII casefold + 57B-chunked zero-branch wrap76 + fast-quad Base64 decode | Scalar + exact Emacs 32 Latin-1/Greek/Cyrillic (incl. final sigma) + 4-byte branchless Base64 decode | `std.simd.u8x32` ASCII casefold + `HAS_BYTE8` zero-parse memcpy + `Cell`-guarded `write_spare` Base64 decode |
| **Cache Coherency & Memory** | Ancestor-coherent 128-entry ASCII cache (`hits >= 2`) | Fixed ~31.7 KiB pre-sized pool, lazy 128-entry ASCII cache (`hits >= 32`) | Per-table ancestor version check, adaptive compile (`hits >= 8`), `< 80 KiB` total |

**Conclusion:** Three clearly distinct architectures competing across radix-tree vs sorted-interval vs compiled-snapshot `char-table` designs and SIMD vs bounded-cache multibyte indexing. Proceed to sequential Open-only compile & parity stabilization.
