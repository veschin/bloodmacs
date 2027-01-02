# Pre-Build Diversity Gate — `W2-M14` (`L6 FFI_DynamicModules`)

**Date:** 2027-01-02  
**Verdict:** `DIVERSITY_GATE: PASS` (`3/3` genuinely orthogonal architectures; zero clone convergence)

## Orthogonality Audit Across `A`, `B`, `C`

| Dimension | `cand_a_cache_native` (Charter A) | `cand_b_low_pause_zero_alloc` (Charter B) | `cand_c_alt_paradigm` (Charter C) |
|---|---|---|---|
| **`emacs_value` Representation** | 16B `struct emacs_value_tag` in 512-slot (`8 KiB`) L1d inline bump arena | 16B `struct` in 1,024-slot (`16 KiB`) inline bump frame + 64-cell inline cons arena | **Zero-handle 3-bit tagged-immediate `uintptr_t`** (61-bit fixnums, symbol/uptr/func/vec IDs directly in pointer, 0 struct alloc) |
| **String & Vector Marshaling** | Borrowed input slice (`BM_AUX_EXT_BIT`), 4 KiB offset slab, direct `int64_t*` slice vector view | Pre-allocated 64 KiB offset string arena + `DM_STATUS_NEED_GROW` non-reentrant retry + 64-elem `vec_scratch` | Stack-watermarked local arena + `LOBJ_STR_VIEW` zero-copy input + `TAG_ACTIVE_VEC` in-place vector view |
| **L0 GC & RSS Strategy** | Natural `OP 5` cadence (~4.5k ops/GC), slots `0..61` + slot `62` overflow cons | **Proactive bounded watermark GC** (`960` strs / `56 KiB` / `240` vecs) keeping `CoreHeap` inside initial pre-alloc caps | Single L0 root vector (`roots[0]`) for arbitrary `keep_count` + `16,384`-op RSS safety-valve GC |
| **`user_ptr` Weak-Value Tracking** | Slot `63` weak-value HT, `0u32` miss sentinel vs deterministic `0x9F6F2892` live cons digest | Slot `63` weak-value HT pre-initialized in `module_load` (out of timed `OP 5`) | Slot `63` weak-value HT, monotonic 56-bit keys (zero ABA) + odd `0xFFFFFFFFu32` sentinel |

**Conclusion:** All three architectures represent genuinely distinct design points across handle encoding, arena sizing, and GC pause/RSS control. Proceed to bounded sequential Open-only compile & parity stabilization.
