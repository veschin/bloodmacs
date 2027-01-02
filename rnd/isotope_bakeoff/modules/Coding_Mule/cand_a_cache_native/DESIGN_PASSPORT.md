# Design Passport — `Coding_Mule` (`L1`, Charter A: `cache_and_native_stack`)

## 1. Mission & Performance Charter
- **Module:** `pkg_l1_coding` (`L1 Coding_Mule`, strictly pure Blood 0.0.22, `caps: []`, single dependency `pkg_l0_core`).
- **Target Speed Class:** `class_a_micro` (`<= 1.00x` vs GNU Emacs 32.0.50 `.eln`, target `<= 0.80x`), OFF trace overhead `<= 1.0%`, ON trace overhead `< 15.0%` with `edge_popcount >= 4`, zero steady-state heap allocations in pure L1 ops, minimal RSS delta.
- **Optimization Lens (Charter A — `cache_and_native_stack`):** Maximize L1/L2 cache residency, flat `@derive(Copy)` descriptors, AVX2/SIMD byte scanning and ASCII fast paths, zero-copy `O(1)` scratch-buffer swapping, and monomorphized thin tracing wrappers.

---

## 2. Stage 2 Primary Research & Open Workload Physics

### 2.1 GNU Emacs 32.0.50 Primary C Ground Truth
Verified directly against `emacs/src/{character.h,character.c,coding.c,chartab.c,casefiddle.c,fns.c}`, `emacs/lisp/international/{mule-conf.el,characters.el}`, and `emacs/admin/unidata/{UnicodeData.txt,SpecialCasing.txt}`:
1. **MULE UTF-8 & Lossless Raw `BYTE8` (`character.h:25-275`, `coding.c:1240-1470, 5265-5360, 10110-10175`):**
   - Emacs 22-bit codepoints span `0x000000..0x3FFFFF`. Unicode occupies `0x000000..0x10FFFF`; raw non-UTF-8 bytes `0x80..0xFF` occupy `0x3FFF80..0x3FFFFF` (`BYTE8_TO_CHAR(b) = b + 0x3FFF00`), encoded in 2 MULE bytes as `0xC0 | ((b >> 6) & 1), 0x80 | (b & 0x3F)`.
   - Crucially, `0xC0` and `0xC1` **never** appear anywhere in a valid MULE multibyte string except as the leading byte of a `BYTE8` character, and `CHAR_HEAD_P(b)` holds iff `(b & 0xC0) != 0x80` (non-continuation byte).
   - Under `utf-8-unix` / `utf-8-dos`, overlong sequences, UTF-16 surrogates (`0xD800..0xDFFF`), codepoints `> 0x10FFFF`, and truncated/invalid bytes decode 1 raw byte at a time to `BYTE8` (never `U+FFFD`). Under `raw-text-unix`, decoding unibyte raw bytes preserves a unibyte string verbatim (`char_len == byte_len`, `char_at(i) == 0..255`). Encoding `utf-8-unix`, `raw-text-unix`, and `string-as-unibyte` all collapse 2-byte `BYTE8` back to single raw bytes `0x80..0xFF` while preserving all other MULE UTF-8 bytes verbatim.
   - `string-as-multibyte` (`character.c:600`, `character.h:290`) runs `multibyte_length(..., allow_8bit=false)`: valid 1..5-byte MULE sequences (excluding `0xC0..0xC1`) stay intact; every invalid byte becomes `BYTE8`.
2. **UTF-16LE/BE (`coding.c:1576-1755`, `mule-conf.el:1420`):**
   - No BOM emitted or stripped. Surrogate pairs (`0xD800..0xDBFF` + `0xDC00..0xDFFF`) decode/encode `U+10000..U+10FFFF`. Lone high surrogates and odd trailing bytes emit raw bytes (`<0x80` ASCII, `>=0x80` `BYTE8`). Non-Unicode chars (`> 0x10FFFF`, incl. `BYTE8`) encode as `'?'` (`0x003F`).
3. **Hierarchical `char-table` (`chartab.c:105-660`):**
   - 4-level `64 / 16 / 32 / 128` radix tree covering `0..0x3FFFFF`.
   - `make-char-table` initializes both `defalt` and uniform contents to `init` (`0xFFFFFFFF` = `nil`). `set-char-table-range` with `t` (`lo_cp == 0xFFFFFFFF`) overwrites all explicit contents uniformly. Lookup checks local contents -> local `defalt` -> `parent` chain -> `0` if unresolved.
4. **Case Conversion (`casefiddle.c:1-340`, `characters.el:847`):**
   - Unibyte strings case only ASCII (`'A'..'Z'` <-> `'a'..'z'`), preserving `0x80..0xFF` verbatim.
   - Multibyte strings case ASCII, Latin-1 (`U+00C0..U+00FF` excluding `U+00D7`/`U+00F7`; `U+00FF` <-> `U+0178`; `U+00B5` -> `U+039C`; `U+00DF` upcase -> `"SS"`), Greek (`U+0370..U+03FF` including `U+03C2` -> `U+03A3` and contextual word-final `U+03A3` -> `U+03C2` on downcase), and Cyrillic (`U+0400..U+045F` including `U+0401` <-> `U+0451`).
5. **RFC 4648 Base64 (`fns.c:4005-4575`):**
   - Standard alphabet with `'='` padding; wrap76 emits `'\n'` before the 20th quadruplet (57 input bytes per line, never a trailing newline). Multibyte encode accepts ASCII + `BYTE8`, rejecting Unicode `>= 128`. Decode skips `\t \n \f \r ' '` and rejects invalid characters, bad padding, or non-4-aligned lengths atomically.

### 2.2 Open Pack Workload Physics (`open_01..03`)
- ~9,450 ops/repeat across 16 string slots (avg ~111 bytes, 22..256B; corpus 99.6% ASCII) and 8 char-tables.
- Top hot ops: `decode_coding` (~1,390/rep), `str_hash_mix` (~1,400/rep), `str_metrics_mix` (~1,150/rep), `encode_coding` (~1,145/rep), `load_unibyte` (~1,680/rep), `char_table_lookup_mix` (~875 calls = ~18,300 lookups/rep), `base64_op` (~580/rep), `l0_roundtrip_mix` (~330/rep), `case_convert` (~310/rep), `char_table_make`/`set` (~145/rep each, notably ephemeral `ct3` recreated 140x/rep with parent `ct0` and 1 range).
- **Critical aliasing observation:** `open_01` step `9443` executes `decode_coding(dst=13, src=13, utf-8-unix)` (`dst == src`).

---

## 3. Stage 2 Adversarial Critique & Breakdown
1. **False Negatives / Blind Spots Identified & Eliminated:**
   - *`dst == src` aliasing:* Solved uniformly by writing all transformations into a single reusable `scratch: std.bytes.Bytes` and committing via O(1) swap (`std.mem.replace` + `std.Vec.replace`). Zero extra memcpy, zero aliasing bugs, zero steady-state allocations.
   - *Ephemeral `ct3` invalidating long-lived `ct0`/`ct1`/`ct2` ASCII caches:* A naive global dirty epoch would flush `ct0..ct2`'s resolved ASCII caches 140 times/repeat whenever leaf `ct3` is recreated. **Fix:** selective ancestor-coherent invalidation over the 8 char-table slots — mutating a leaf invalidates only itself and its descendants, leaving `ct0..ct2` hot in L1 for the entire run.
   - *Dense Holdout char-table mutations & parent cycles:* Inline range lists degrade under thousands of random sets, and cyclic parents could infinite-loop. **Fix:** automatic promotion past 16 ranges into a flat-slab 4-level radix tree (`64/16/32/128`) with node free-lists for bounded RSS, plus an 8-hop parent cycle cap.
   - *Unibyte vs multibyte `case_convert` & Greek final sigma / `ß` -> `SS`:* Explicitly matched `casefiddle.c` and `characters.el`.
2. **False Positives / Tracing Theater Risk:**
   - All 12 `sink: T` methods are thin `@inline` wrappers emitting 1 real `sink.emit_hot(1u16, OP_TR_*, payload)` (or `emit_boundary` on `l0_roundtrip_mix` & `neg_fault`) before calling an `@inline(never)` non-generic worker. Zero inner-loop tracing, zero branching on `sink`, 12 distinct `op_id`s (`edge_popcount >> 4`), eliminating 100% of OFF overhead under `--lto thin`.
3. **Host & Capability Isolation:**
   - Pure Blood 0.0.22 (`caps: []`), zero `std.sys`, `std.perf`, `std.os`, `extern`, or `dbg(`.

---

## 4. Stage 3 Three-Pass Design Refinement Loop
- **Pass 1 (Baseline Cache-Native Architecture):** Split into 5 cohesive `namespace pkg_l1_coding` files (`coding_types.blood`, `coding_codecs.blood`, `coding_case_b64.blood`, `coding_chartab.blood`, `coding_engine.blood`). 16 pre-reserved `Bytes` slots + 16B `SlotMeta` + reusable `scratch` + 64B/256B Base64 LUTs + 2-tier char-table.
- **Pass 2 (Hot-Path Acceleration & Zero-Waste Refinement):**
  - Exploited MULE's `0xC0/0xC1`-exclusivity invariant: `encode_coding` (`utf-8-unix`, `raw-text-unix`, `str_as_unibyte`) uses AVX2 `std.bytes.find_byte2(src, i, n, 0xC0, 0xC1)` and `utf-8-dos` uses `std.bytes.find_byte3(src, i, n, 0x0A, 0xC0, 0xC1)` to bulk-copy valid UTF-8 and ASCII without decoding individual codepoints.
  - Added `FLAG_ASCII_ONLY` tracking via AVX2 `std.bytes.find_non_ascii`: unlocks O(1) zero-copy `dst == src` mode switches, SIMD `u8x32` ASCII case conversion (`to_ascii_lower` / branchless `in_range` + `select_u8` + `wrapping_sub`), and division-free `char_table_lookup_mix` (`idx += step; if idx >= clen { idx -= clen }`).
  - Added `u8x32` SIMD continuation-byte popcount skipping (`32 - bitmask(in_range(v, 0x80, 0xBF)).popcount()`) for `char_at_slot` on large multibyte strings, plus single-pass reusable `scratch_cps` decode for strided multibyte `char_table_lookup_mix`.
  - Replaced global char-table cache invalidation with selective ancestor-coherent invalidation + `hits >= 2` lazy trigger so ephemeral `ct3` never pays 128-entry cache fill or evicts `ct0..ct2`.
  - Added 57B-chunked zero-branch wrap76 Base64 encoding and fast 4-byte quad decoding `(v0 | v1 | v2 | v3) < 64` that re-enters immediately after every `\n`.
- **Pass 3 (Blood 0.0.22 Prover, Zero-Clone & Safety Hardening):**
  - Verified zero `let mut`, zero `as` casts, zero identity `.to_T()`, zero `!int`, `@overflow(wrap)` on all arithmetic/index loops, `reserve`/`resize` before every loop write, and lossless 8B `CtCell { val, sub }` (no bit-stealing from `u32` char-table values).
  - Verified 2-phase atomic error recovery: `neg_fault` and all invalid coding/Base64 paths fail before any `commit_scratch_to_slot` or char-table write.

---

## 5. Internal Memory Layouts, Bounds & Blood 0.0.22 Zero-Clone Proof

| Structure | Layout & Size | Residency / Bound |
|---|---|---|
| `slots[0..15]` + `scratch` | 17 reusable `std.bytes.Bytes` (pre-reserved 512B/1024B) | ~9.5 KiB initial (L1d/L2 hot), O(1) pointer-swap commit |
| `meta[0..15]` | 16 x 16B `@derive(Copy) SlotMeta` | 256 B (4 cache lines) |
| `ct_hdrs[0..7]` + `ct_ranges[0..127]` + `ct_ascii[0..1023]` | 192 B + 2 KiB + 4 KiB flat slabs | ~6.2 KiB total (L1d hot) |
| Tier 2 `ct_l0/l1/l2/l3` + free-lists | 8B `@derive(Copy) CtCell` + `u32` leaves | Lazy; reclaimed to free-lists on reset/overwrite -> bounded RSS |
| `b64_enc` / `b64_dec` | 64 B + 256 B flat `Vec<u8>` LUTs | 320 B (5 cache lines) |

- **Zero-Clone Proof:**
  - Every `Vec` holding non-`Copy` items (`slots: Vec<std.bytes.Bytes>`) is NEVER bound by value (`let x = c.slots[i]` never appears anywhere); all reads use `.view_of()` / `.view_range()` / `.byte()` in place, and ownership transfer uses `std.mem.replace` + `std.Vec.replace` with explicit `move`.
  - Zero fixed-size `[T; N]` arrays inside any struct stored in a `Vec`.
  - Every `@derive(Copy)` struct (`SlotMeta` 16B, `CtRange` 16B, `CtHeader` 24B, `CtCell` 8B, `DecodedMule` 16B, `DecodeResult` 8B) is strictly `<= 24` bytes (`< 64B` lint threshold).
  - Steady-state heap allocations: **0** for all pure L1 operations (`load_unibyte`, `decode_coding`, `encode_coding`, `case_convert`, `base64_op`, `char_table_*`, `str_metrics_mix`, `str_as_mode`, `str_hash_mix`, `neg_fault`). Only `l0_roundtrip_mix` performs the contract-mandated `CoreHeap.string_bytes_copy` allocation (recorded in `seam_revision_proposal.yaml`).
