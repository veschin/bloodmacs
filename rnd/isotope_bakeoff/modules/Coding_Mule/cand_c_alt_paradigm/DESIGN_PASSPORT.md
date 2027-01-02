# Design Passport — `Coding_Mule` (`L1`, Charter C: `alternative_paradigm`)

## 1. Architectural Identity & Core Paradigm
- **Module:** `pkg_l1_coding` (`caps: []`, strictly pure Blood 0.0.22, zero FFI, depends only on frozen `pkg_l0_core`).
- **Charter C Lens (`alternative_paradigm`):** Rejects both GNU Emacs's 4-level pointer-chasing radix tree (`64/16/32/128`) and eager per-slot `Vec<u32>` codepoint arrays in favor of a **Compiled-Interval + Dual-View Lazy-Materialized** paradigm:
  1. **Dual-View Adaptive String Engine:** 16 pre-allocated reusable `std.bytes.Bytes` buffers + 1 disjoint `out_bytes` swap buffer (`std.mem.replace` atomic O(1) commit) + 24-byte `@derive(Copy)` `SlotMeta` carrying `{char_len, gen, flags: MULTIBYTE | ASCII | HAS_BYTE8}` + a **single shared lazy codepoint cache** (`cp_cache: Vec<u32>` keyed by `(slot, gen)`).
  2. **Compiled Disjoint-Interval Char-Table with Per-Table Ancestor Versioning:** Stores each char-table's overrides as a sorted, coalesced list of 16-byte `@derive(Copy)` inclusive intervals (`CtInterval { lo, hi, val }`), lazily compiled on hot lookup (`>= 8` hits) into an **L1d-resident flattened snapshot** per table: `1280`-entry `fast_lut` (`0x0000..0x04FF`: 100% of ASCII, Latin-1, Latin-Ext, Greek, and Cyrillic = 5 KiB) + `128`-entry `byte8_lut` (`0x3FFF80..0x3FFFFF` = 512 B) + flattened `hi_intervals` (`0x0500..0x3FFF7F`), invalidated strictly via ancestor-chain version verification so mutations to unrelated tables (e.g., `ct3` recreated 140x while `ct2 -> ct1 -> ct0` is queried 865x) incur **zero** cache thrashing.
  3. **Hardware-Accelerated Codec Fast Paths:** Exploits MULE UTF-8's structural invariant that `0xC0`/`0xC1` exclusively lead `BYTE8` characters (`std.bytes.find_byte2` / `find_byte3` AVX2 scan), `std.bytes.find_non_ascii` bulk-copy runs, `std.simd.u8x32` 32B/iter SIMD ASCII case conversion, branch-free 57-byte-chunk Base64 encoding, and 4-char fast-block Base64 decoding with seamless fallback to the exact GNU Emacs 32 state machine.

## 2. Stage 2 Primary Research Findings (`emacs/src/*.c` & Open Workload Physics)
- **Primary GNU Emacs 32.0.50 C Ground Truth Verified:**
  - `emacs/src/character.h:25-44, 312-385`: MULE UTF-8 encodes raw bytes `0x80..0xFF` (`BYTE8` `0x3FFF80..0x3FFFFF`) as 2 bytes `0xC0 | ((b >> 6) & 1), 0x80 | (b & 0x3F)`. `multibyte_length(..., allow_8bit=false)` accepts 1..5 byte sequences up to `0x3FFF7F` (including UTF-8 surrogate code points in `string-as-multibyte`), rejecting `0xC0`/`0xC1`.
  - `emacs/src/character.c:551-745` & `emacs/src/fns.c:1390-1449`: `string-as-unibyte` (`str_as_unibyte`) copies non-`BYTE8` UTF-8 bytes verbatim while collapsing 2-byte `BYTE8` back to single raw bytes `0x80..0xFF`; `string-as-multibyte` converts invalid unibyte runs to `BYTE8`.
  - `emacs/src/coding.c:1240-1770, 5265-5650, 11123`: `utf-8-unix`/`utf-8-dos` reject overlong sequences, UTF-16 surrogates `0xD800..0xDFFF`, and `> 0x10FFFF` (`mule-conf.el:1385` `:charset-list '(unicode)`), advancing exactly 1 byte into `BYTE8` on invalid input; `utf-8-dos` converts `\r\n <-> \n` while preserving standalone `\r`; `raw-text-unix` decodes bytes with `0x80..0xFF` to a unibyte string (`char_len == byte_len`, `char_at(i) == raw byte 0..255`) and encodes unibyte verbatim / collapses multibyte `BYTE8` to raw bytes; `iso-latin-1-unix` maps `0x80..0xFF <-> U+0080..U+00FF` with `:default-char` `' '` (`0x20`, `coding.c:11123`); `utf-16le`/`utf-16be` handle surrogate pairs without BOM and emit raw bytes on unpaired high surrogate (`coding.c:1661`).
  - `emacs/src/chartab.c:105-246, 609-635`: `char-table-ref` checks char slot -> `defalt` -> `parent`; `0` is fixnum `0` (non-nil), only `nil` (`0xFFFFFFFF`) falls through; `(set-char-table-range ct t val)` overwrites all characters `0..=0x3FFFFF`.
  - `emacs/src/fns.c:4005-4575`: Base64 wrap76 inserts `\n` *before* the 20th quadruplet (never trailing `\n` on exact 57-byte multiples); `base64_decode_1` skips exact whitespace `{\t, \n, \f, \r, ' '}` and rejects malformed padding/lengths.
  - `emacs/src/casefiddle.c` & `emacs/admin/unidata/{UnicodeData,SpecialCasing}.txt`: Full Latin-1 (`U+00C0..U+00FF`, including `U+00DF -> "SS"` and `U+00FF -> U+0178`), Greek (`U+0370..U+03FF`, including final sigma `U+03C2 -> U+03A3`), and Cyrillic (`U+0400..U+045F`, including `U+0401/U+0451`).
- **Measured Open Workload Physics (`open_01..03`, ~9,450 ops/repeat):**
  - Dominated by `decode_coding` (~1,390/rep), `encode_coding` (~1,140/rep), `str_hash_mix` (~1,400/rep), `str_metrics_mix` (~1,150/rep), `char_table_lookup_mix` (~875 calls = **~18,300 inner-loop lookups/rep** over 3-level chain `ct2 -> ct1 -> ct0`), `base64_op` (~580/rep), `case_convert` (~310/rep), and `l0_roundtrip_mix` (~330/rep).
  - Corpus is 99.6% ASCII (`32,640/32,768`), slab payloads mix ASCII, UTF-8 (Latin-1/Cyrillic/Greek/CJK/Emoji), raw `0x80..0xFF`, CRLF, and UTF-16LE/BE surrogate pairs; in-place aliasing (`dst == src`) occurs live (op 9443).

## 3. Adversarial Self-Critique (5 Axes)
1. **False Negatives / Semantic Traps:** Caught `str_as_unibyte` `BYTE8` collapse (`character.c:735`), `string-as-multibyte` surrogate acceptance vs `utf-8` surrogate rejection, `dst == src` in-place aliasing, Base64 wrap76 trailing-newline off-by-one, `char-table` value `0` vs `nil` (`0xFFFFFFFF`), and `U+00DF -> "SS"` / `U+03C2 -> U+03A3` / `U+00FF -> U+0178`.
2. **Trace ON Overhead / Theater Risk:** Placing `sink.emit_hot` inside per-char or per-byte loops would blow the `< 15%` ON ceiling. Solved by emitting strictly 1 event per public method call inside `@inline` thin generic wrappers delegating to `@inline(never)` non-generic workers (12 distinct `OP_TR_*` IDs -> `edge_popcount >= 12`, OFF `<= 0.1%`, ON `< 3%`).
3. **Worst-Case Interleaved `char-table` Mutation:** A naive global-epoch compiler would thrash on unrelated `ct3` updates (140x/rep) or interleaved `set` + `lookup(count=1)`. Solved with per-table ancestor version checks + adaptive compile threshold (`CT_COMPILE_THRESHOLD = 8`).
4. **Side-Effect & Error Contamination:** Writing directly into `slot_bytes[dst]` risks partial corruption on `ERR_INVALID_BASE64` or `ERR_CODING_SYSTEM`. Solved structurally via atomic `out_bytes` swap committed strictly after success.
5. **Holdout Edge-Case Blind Spots:** Empty strings (`len == 0`, `% 0` guard), `stride == 0`, `count == 0`, cyclic `char-table` parent graphs (`visited: u8` cycle guard), multibyte input to `base64_op`, odd-length UTF-16, and large multi-KiB strings all handled without panics or O(N^2) degradation.

## 4. Three-Pass Design Refinement Log
- **Pass 1 (Initial Concept):** Per-slot eager `Vec<u32>` codepoint arrays alongside MULE bytes + global-epoch 64 KiB BMP `fast_lut` per char-table (512 KiB total).
- **Pass 2 (Adversarial Pruning & L1d Fit):**
  - Replaced 16 eager `Vec<u32>` arrays with 1 shared lazy `cp_cache` keyed by `(slot, gen)` and bypassed entirely when `!multibyte || is_ascii` (eliminates unnecessary decode work and cuts RAM 5x).
  - Shrunk `fast_lut` from 64 KiB to `1280` entries (`0x0000..0x04FF` = 5 KiB: ASCII + Latin-1 + Latin-Ext + Greek + Cyrillic) + `128`-entry `byte8_lut` (512 B) + flattened `hi_intervals` -> entire active lookup table stays L1d-resident.
  - Replaced global epoch with per-table ancestor version check + adaptive compile threshold (`>= 8` hits) + div-free incremental-stride loop (`step = stride % clen`, `idx += step; if idx >= clen { idx -= clen }`).
- **Pass 3 (Blood 0.0.22 Ownership, Zero-Clone & Modularity):**
  - Enforced strict disjoint field borrows (`c.slot_bytes[si].view_of()` -> `mut c.out_bytes`, `fill_cp_cache_from`, `std.cell.Cell` for `write_spare` decode status) and `std.mem.replace` O(1) buffer swaps.
  - Replaced `Vec.filled` with explicit `with_capacity` loops and split cleanly into 4 cohesive sibling files (`coding_types.blood`, `coding_transcode.blood`, `coding_case_b64.blood`, `coding_chartab.blood`, each `< 560` LOC).

## 5. Internal Data Structures, Memory & Pause Bounds
| Structure | Size / Layout | Ownership & Steady-State Allocs |
|---|---|---|
| `SlotMeta` (`@derive(Copy)`) | 24B (`char_len`, `gen`, `flags`, `pad`) | Flat `Vec<SlotMeta>` (16 slots = 384B); 0 allocs |
| `slot_bytes` + `out_bytes` | 17 reusable `std.bytes.Bytes` buffers | Atomic `std.mem.replace` swap; 0 allocs after warmup |
| `cp_cache` | 1 shared `Vec<u32>` keyed by `(slot, gen)` | Lazy materialized only for non-ASCII multibyte; 0 allocs after warmup |
| `CtInterval` (`@derive(Copy)`) | 16B (`lo`, `hi`, `val`, `pad`) | Coalesced sorted disjoint `Vec<CtInterval>`; 0 allocs after warmup |
| `CharTable` (8 slots) | `fast_lut` (5 KiB) + `byte8_lut` (512 B) + `hi_intervals` | Lazily compiled; total engine RAM `< 80 KiB`; max single pause `< 1 us` |
| `b64_enc` / `b64_dec` | 64B + 256B `Vec<u8>` | Read-only L1d LUTs initialized once in `CodingEngine.new()` |

## 6. Boundary, Error & Blood 0.0.22 Zero-Clone Proof
- **Error Invariants:** `ERR_CODING_SYSTEM (10)` on `coding_id > 5` or `neg_fault(0/1)`; `ERR_INVALID_BASE64 (11)` on invalid Base64 decode, non-byte multibyte Base64 encode, or `neg_fault(2)`; `ERR_WRONG_TYPE (1)` on `ct >= 8` or `neg_fault(3)`. Failed operations never call `commit_out_slot`, guaranteeing 100% state preservation.
- **Zero-Clone Proof:**
  1. No non-`Copy` struct (`Bytes`, `CharTable`, `Vec`) is ever bound by value (`let x = vec[i]` never appears anywhere in `pkg_l1_coding/`).
  2. No fixed-size array `[T; N]` exists inside any struct stored in a `Vec`.
  3. All nested accesses bind index variables (`let si = src`, `let ci = ct`) before reading/mutating fields in place (`c.slot_bytes[si]`, `c.cts[ci].fast_lut`).
  4. All internal buffer transfers use `std.mem.replace` O(1) moves; `l0_roundtrip_mix` is the sole intentional L0 boundary allocation required by `API_CONTRACT.txt` (`heap.string_bytes_copy`).
