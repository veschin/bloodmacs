# DESIGN PASSPORT — `NativeCodecs_Data` (`L6`, Charter B: `worst_case_and_zero_alloc`)

## 1. Mission & Optimization Charter
- **Module:** `pkg_l6_codecs` (`NativeCodecs_Data`, Layer 6, `class_b_ffi`, `caps: [.Fs]`, `allow_ffi: true`).
- **Charter B (`worst_case_and_zero_alloc`):** Eliminate per-operation Blood heap allocations (`0` allocs on all hot ops outside frozen `CoreHeap.make_unibyte_string`), minimize C heap/FFI churn, cap worst-case pause spikes via pre-allocated reusable buffers and persistent codec contexts, and strip heavy unused shared libraries from `DT_NEEDED` to minimize peak RSS delta and `--noop-probe` latency.

## 2. Stage 2 Primary Research Findings (`emacs/src/*.c` & Host Physics)
1. **GNU Emacs 32.0.50 `emacs/src/json.c`:**
   - `Fjson_parse_string` uses `:object-type 'hash-table` by default (last key wins on duplicates), validates full RFC 8259 syntax including strict `\uXXXX` UTF-16 surrogate pairs, rejects trailing content after root value, and enforces bounded nesting depth.
   - `json_out_string` emits printable ASCII (`0x20..0x7F` except `"` and `\`) and valid UTF-8 raw, escapes `\"`, `\\`, `\b`, `\t`, `\n`, `\f`, `\r`, and formats other controls `< 0x20` as uppercase `\u00XX`.
2. **GNU Emacs 32.0.50 `emacs/src/decompress.c` & Host `libz`:**
   - `Fzlib_decompress_region` initializes `inflateInit2(&stream, MAX_WBITS + 32)` (auto-detecting both RFC 1950 zlib and RFC 1952 gzip) and stops as soon as `inflate` returns `Z_STREAM_END`.
   - Host `/usr/lib/libz.so` is `libz.so.1.3.1.zlib-ng` (AVX2/AVX-512 SIMD inflate + Adler-32) depending solely on `libc.so.6`. Reusing one persistent `z_stream` via `inflateReset` eliminates per-call `inflate_state` + 32 KiB window allocations.
3. **GNU Emacs 32.0.50 `emacs/src/sqlite.c` & Host `libsqlite3`:**
   - Emacs `Fsqlite_execute`/`Fsqlite_select` call `sqlite3_prepare_v2` + `sqlite3_finalize` on every call (~14,400 redundant VDBE compilations across 24 repeats).
   - Open fixture physics show `63..64` distinct keys, `~300` upserts vs `~80` Mode-0 scans + `~220` Mode-1 PK lookups across slots `{0, 3}`. Pre-compiling 3 `SQLITE_PREPARE_PERSISTENT` statements per slot (`stmt_upsert`, `stmt_q0`, `stmt_q1`) with `SQLITE_OPEN_NOMUTEX`, `PRAGMA journal_mode=OFF; synchronous=OFF; locking_mode=EXCLUSIVE`, and `SQLITE_STATIC` + `sqlite3_reset` + `sqlite3_clear_bindings` eliminates SQLite mutex, rollback-journal, and statement-recompilation churn without secondary-index write amplification.
4. **GNU Emacs 32.0.50 `emacs/src/xml.c` & Host `libxml2`:**
   - Emacs calls `xmlReadMemory(..., "utf-8", XML_PARSE_NONET|XML_PARSE_NOWARNING|XML_PARSE_NOBLANKS|XML_PARSE_NOERROR)` and walks `XML_ELEMENT_NODE` (counting elements + `node->properties` attributes) and `XML_TEXT_NODE | XML_CDATA_SECTION_NODE` (`node->content` bytes).
   - Host `ldd /usr/lib/libxml2.so` (`libxml2.so.16`) reveals transitive links to `libicuuc.so.78`, `libicudata.so.78`, `libstdc++.so.6`, and `libgcc_s.so.1`.
5. **GNU Emacs 32.0.50 `emacs/src/gnutls.c` vs Blood `std.crypto`:**
   - Host `ldd /usr/lib/libgnutls.so` drags in 9 extra libraries (`libleancrypto`, `libp11-kit`, `libidn2`, `libunistring`, `libtasn1`, `libhogweed`, `libnettle`, `libgmp`, `libffi`) plus ELF constructors.
   - Blood 0.0.22 `std.crypto.sha256` / `std.crypto.sha512` compute exact FIPS 180-4 digests directly on the stack (`[u8; 32]` / `[u8; 64]`) with 0 heap allocations, 0 FFI overhead, and 0 shared libraries.
6. **GNU Emacs 32.0.50 `emacs/src/treesit.c` & Host `libtree-sitter`:**
   - `/usr/lib/libtree-sitter.so` depends solely on `libc.so.6`; C grammar loads via `dlopen("/usr/lib/libtree-sitter-c.so", RTLD_NOW)` -> `dlsym("tree_sitter_c")`. One persistent `TSParser *` reused across calls with immediate `ts_tree_delete` bounds memory and eliminates parser re-init.

## 3. Adversarial Research Critique (5-Axis Breakdown)
1. **False Negatives / Parity Blind Spots:**
   - *XML namespaces & `XML_PARSE_NOBLANKS`:* In `libxml2`, `xmlns` declarations move from `node->properties` to `node->nsDef`, and `XML_PARSE_NOBLANKS` applies subtle heuristics to whitespace-only text nodes. **Resolution:** The pure-Blood streaming XML fast path strictly validates unambiguous well-formed XML (no `:`, no `xmlns`, no `<!`/`<?`, no `\r`, no whitespace-only interior text nodes, only standard 5 predefined + valid non-whitespace numeric entities, verified open/close tag stack) and delegates all other inputs to lazily `dlopen`ed real `libxml2` (`xmlCtxtReadMemory` with exact Emacs 32 flags).
   - *Empty slice passed to SQLite `sqlite3_bind_text`:* Passing `NULL` with `len=0` binds SQL `NULL` rather than `""`. **Resolution:** Always pass `(val && val_len > 0) ? (const char*)val : ""`.
   - *Truncated zlib stream:* `inflate` returning `Z_OK` with `avail_in == 0 && avail_out > 0` must fail with `ERR_ZLIB (22)`.
   - *JSON edge cases:* Negative `i64` IDs, escaped keys (`\u0069d`), escaped `"name"` values with UTF-16 surrogate pairs, arbitrary key order, duplicate keys (last wins), nested arrays/objects in `"vals"`, and trailing-comma/trailing-token rejection are all handled in strict single-pass RFC 8259 parsing.
2. **False Positives / Anti-Theater:** Every codec executes real parsing, serialization, decompression, SQLite VDBE execution, FIPS 180-4 hashing, and tree-sitter C parsing. `json_roundtrip_mix` genuinely serializes into `json_ser_buf` and genuinely re-parses it. `neg_fault` genuinely exercises each failing subsystem without hardcoded fallbacks.
3. **Host Feasibility:** `package.blood` keeps `caps: [.Fs]`, uses `c_flags: ["-O3", "-I/usr/include/libxml2"]` (never absolute `include_dirs`), links only `["z", "sqlite3", "tree-sitter"]` (glibc 2.44 provides `dlopen` in `libc`), and exports `pub bundle CodecFfi = { CodecNative }` with zero `std.Unsafe`.
4. **Side-Effect / Contamination Risk:** No process-global allocator hooks (`ts_set_allocator`), no global `xmlCleanupParser` teardown, and full RAII cleanup in `CodecEngine.destroy()` (`sqlite3_finalize` -> `sqlite3_close`, `inflateEnd`, `ts_parser_delete` -> `dlclose`, `xmlFreeParserCtxt` -> `dlclose`).
5. **Meta-Blind-Spot Check:** Register-spill / trace OFF overhead eliminated by delegating every thin generic `<T: TraceSink>` wrapper to non-generic workers with distinct `op_id`s (`1..11`).

## 4. Incremental 3-Pass Design Refinement Log
- **Pass 1 (Initial Hybrid Architecture):** Pure-Blood JSON + SHA-256/512; C shim for zlib (`inflateReset`), SQLite3 (3 persistent prepared statements/slot), libxml2 (`xmlCtxtReadMemory`), and tree-sitter-c (persistent `TSParser`).
- **Pass 2 (RSS, Cardinality & Borrow Audit):**
  - Inspected `ldd` trees: removed `libgnutls` completely (pure Blood `std.crypto`) and switched `libxml2` to compile-time header types + lazy `dlopen` fallback behind a mathematically verified pure-Blood XML 1.0 streaming fast path, cutting `DT_NEEDED` down to `{libz, libsqlite3, libtree-sitter, libc}`.
  - Audited Open SQLite key cardinality (`~64` distinct keys, 4x more upserts than Mode-0 queries): killed speculative secondary index on `score` and added `PRAGMA journal_mode=OFF; synchronous=OFF; locking_mode=EXCLUSIVE` instead.
  - Added `O(1)`-space parent-pointer iterative DOM walk in `bm_codecs_xml_fallback_mix` (zero recursion, zero stack-overflow risk on deep XML).
- **Pass 3 (Blood 0.0.22 Zero-Clone, Ownership & Syntax Hardening):**
  - Eliminated cross-field borrow overlap in `json_roundtrip_work` by adding dedicated `json_parse_roundtrip_fields(b: [u8])` requiring no `mut` scratch buffer.
  - Pre-allocated `xml_tag_stack` (`Vec.with_capacity(64)` + push loop, packing `(off << 32) | len` into one `u64` slot) once in `CodecEngine.new()` for O(1) indexed tag-stack verification with 0 runtime allocations.
  - Packed C shim results into a single register `u64` (`(err_code << 32) | acc`) so zero struct-ABI or pointer-out-param overhead occurs across FFI.
  - Replaced all `while true` loops with structured loop flags to avoid unreachable-code lint warnings.
- **Pass 4 (Round 1 Symmetric Open Polish — Throughput & RSS Tightening):**
  - Observed Open baseline (3 packs, 3/3 parity): `off=198.89 ms` (`off_ov=-0.33%`, `on_ov=+1.07%`), `peak RSS=5,676 KiB` (`delta=2,772 KiB`), `kernel_allocs=54`.
  - Added SQLite3 warm per-slot connection recycling (`sqlite_close` marks `is_open = 0`; `sqlite_open` resets the table via a 4th `SQLITE_PREPARE_PERSISTENT` statement `DELETE FROM kv`, while `destroy()` finalizes all 4 statements and calls `sqlite3_close`), eliminating 46/48 open+DDL+reprepare+close cycles per pack and heap fragmentation; added `SQLITE_DBCONFIG_LOOKASIDE` (8 KiB vs 120 KiB default) and `PRAGMA cache_size=-128`, and dropped redundant pre-bind `sqlite3_reset`/`sqlite3_clear_bindings`.
  - Switched `bm_codecs_zlib_decompress_mix` to one-shot `Z_FINISH` (`16 KiB` initial scratch) with seamless `Z_NO_FLUSH` + 2x growth fallback on `avail_out == 0`, avoiding zlib's 32 KiB sliding-window allocation and copy on normal streams.
  - Added `@overflow(wrap)` across all tight JSON and XML byte-scanning loops and packed XML tag `(off, len)` into a single `Vec<u64>` (3 Blood allocs total in `CodecEngine.new()`, 0 per-op allocs).

## 5. Internal Data Structures, Memory & Pause Bounds
| Component | Storage / Handle | Init Allocation | Per-Op Blood Allocs | Per-Op C Allocs | Worst-Case Bound |
|---|---|---|---|---|---|
| `CodecEngine` (Blood) | `json_ser_buf` (4 KiB `Bytes`), `json_unesc_buf` (1 KiB `Bytes`), `xml_tag_{offs,lens}` (2x64 `u64`) | 4 Blood allocs once in `new()` | `0` (excl. contract `CoreHeap.make_unibyte_string`) | `0` | O(N) single-pass, max JSON depth 128, XML fast-stack 64 |
| `BmCodecCtx` (Zlib) | Persistent `z_stream` + `z_buf` (64 KiB initial, 64 MiB hard cap) | 1 `calloc` + 1 `malloc(64 KiB)` + 1 `inflateInit2` | `0` | `0` warm (`inflateReset`) | O(out_len) single-pass + FNV-1a |
| `BmCodecCtx` (SQLite) | 4 `BmSqliteSlot`s, each owning `sqlite3*` + 3 `SQLITE_PREPARE_PERSISTENT` stmts | On `sqlite_open` only | `0` | `0` stmt prep / `SQLITE_STATIC` bind | O(1) PK lookup, O(rows) in-RAM scan |
| `BmCodecCtx` (XML) | Pure-Blood streaming fast path; lazy `dlopen("libxml2.so")` + persistent `xmlParserCtxtPtr` | `0` on clean XML | `0` | `0` fast path; `xmlFreeDoc` immediate on fallback | O(N) time, O(1) stack on fallback |
| `Hash` (SHA-256/512) | Stack `[u8; 32]` / `[u8; 64]` via `std.crypto.sha256/sha512` | `0` | `0` | `0` | O(N) single-pass |
| `BmCodecCtx` (Tree-Sitter) | `dlopen("libtree-sitter-c.so")` + persistent `TSParser*` | 1 `dlopen` + 1 `ts_parser_new` | `0` | Per-parse `TSTree` freed immediately via `ts_tree_delete` | O(N) C parse, zero leaks |

## 6. Blood 0.0.22 Zero-Clone & Zero-Cost Tracing Proof
- **Zero hidden deep-clones:** No `Vec` of non-`Copy` structs exists in `pkg_l6_codecs`; `xml_tag_offs` and `xml_tag_lens` store `Copy` `u64` primitives updated in place (`tag_offs[depth] = tstart`). Unescaped JSON `"name"` passes zero-copy `raw[start..end]` directly to `heap.make_unibyte_string`.
- **Zero `[T; N]` struct-in-Vec copy trap:** No fixed-size arrays live inside any struct.
- **Zero `std.Unsafe`:** Opaque C context crosses FFI as a plain `u64`; slices pass via Blood's native `(ptr, size_t)` ABI.
- **Zero-cost tracing:** All 11 public generic `<T: pkg_l0_core.TraceSink>` methods emit exactly 1 `sink.emit_hot(6u16, op_id, payload)` (or `emit_boundary` on `sqlite_open`, `sqlite_close`, `neg_fault`) with 11 distinct `op_id`s (`1u16..11u16`) and immediately delegate to non-generic workers, ensuring `NoopSink` compiles away completely under `--lto thin` (`<= 1.0%` OFF) and `< 1%` ON overhead with `edge_popcount >> 4`.
