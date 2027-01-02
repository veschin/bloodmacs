# DESIGN PASSPORT — `NativeCodecs_Data` (`L6`, Charter A: `cache_and_native_stack`)

## 1. Charter & Architectural Thesis
- **Module:** `NativeCodecs_Data` (`pkg_l6_codecs`, Layer 6, `caps: [.Fs]`, `allow_ffi: true`, `speed_class: class_b_ffi`, target `<= 0.80x` vs live GNU Emacs 32.0.50 `.elc`).
- **Charter A Lens (`cache_and_native_stack`):** Eliminate per-call heap churn, dynamic-library RSS bloat, mutex contention, and intermediate DOM/AST materialization by combining:
  1. **Pure native Blood 0.0.22** for zero-alloc RFC 8259 JSON parsing/canonical serialization and FIPS 180-4 SHA-256/SHA-512 hashing (cutting the 12-library `libgnutls.so` dependency chain completely).
  2. **Cache-dense C11 FFI context (`bm_codec_ctx_t`)** with persistent reusable state for authentic `libz`, `libsqlite3`, `libxml2`, and `libtree-sitter` + `libtree-sitter-c.so`.
  3. **Zero-branch monomorphized tracing** (`@inline` thin generic wrappers calling `@inline(never)` non-generic workers) for `0%` OFF overhead and `< 1%` ON overhead with `>= 8` distinct hot `op_id`s (`edge_popcount >> 4`).
- **Zero-Theater Integrity:** Every codec invocation executes the full parse, serialize, inflate, SQLite VDBE step, XML traversal, SHA digest, or `ts_parser_parse_string` pass over its input bytes — zero output memoization caches.

---

## 2. Stage 2 Primary Research Findings (`emacs/src/*.c`, Host Libraries & Open Workload Physics)

### 2.1 GNU Emacs 32.0.50 Primary C Semantics & Bottlenecks
1. **`emacs/src/json.c`:**
   - `json-parse-string` allocates Lisp hash tables, vectors, and strings on the GC heap while strictly validating UTF-8 (`0xC2..0xF4`, rejecting overlongs and UTF-16 surrogates) and RFC 8259 escapes (`\uXXXX` surrogate pairs).
   - `json_out_string` uses `json_plain_char[256]` (passes `0x20..0x7F` except `"` and `\` verbatim, passes valid UTF-8 `>= 0x80` verbatim, escapes `\b\t\n\f\r`, and formats other `< 0x20` controls as uppercase `\u00XX`).
2. **`emacs/src/decompress.c`:**
   - Calls `inflateInit2(&stream, MAX_WBITS + 32)` (auto-detecting RFC 1950 zlib and RFC 1952 gzip) and `inflateEnd(&stream)` on **every** `zlib-decompress-region` call, thrashing ~40 KiB of internal `inflate_state` allocations per call plus buffer gap edits.
   - Fails cleanly whenever `inflate_status != Z_STREAM_END`.
3. **`emacs/src/sqlite.c`:**
   - Opens databases with `SQLITE_OPEN_FULLMUTEX` (per-step mutex lock/unlock) and runs `sqlite3_prepare_v2` + `sqlite3_finalize` on **every** `sqlite-execute` and `sqlite-select` call (~14,000 SQL compilations per pack over 24 repeats).
   - Binds strings via `sqlite3_bind_text` (empty string `""` must pass a non-NULL pointer with length 0, otherwise SQLite binds SQL `NULL`).
4. **`emacs/src/xml.c`:**
   - Calls `xmlReadMemory(buf, len, "", "utf-8", XML_PARSE_NONET | XML_PARSE_NOWARNING | XML_PARSE_NOBLANKS | XML_PARSE_NOERROR)` on every call (allocating fresh parser context, hash dict, and heap DOM nodes), then `make_dom` builds Lisp cons/symbol/string trees and `xmlFreeDoc` frees the entire C DOM.
   - `XML_PARSE_NOBLANKS` drops element-only indentation whitespace via libxml2's `areBlanks()` heuristic; `xmlns` attributes move to `node->nsDef` rather than `node->properties`, and namespace prefixes are stripped from `node->name`.
5. **`emacs/src/gnutls.c` & Host `ldd` Audit:**
   - Linking `libgnutls.so` pulls in **12 shared libraries** (`libleancrypto`, `libp11-kit`, `libidn2`, `libunistring`, `libtasn1`, `libhogweed`, `libnettle`, `libgmp`, `libffi`, etc.), adding multi-MB RSS and ELF startup latency solely for SHA-256 and SHA-512.
   - Blood 0.0.22 `std.crypto.sha256` / `std.crypto.sha512` compute FIPS 180-4 digests directly on stack `[u8; 32]` / `[u8; 64]` with zero heap allocation and zero FFI/RSS overhead.
6. **`emacs/src/treesit.c` & `/usr/include/tree_sitter/api.h`:**
   - `libtree-sitter.so` has only 3 shared deps (`libc`, `ld-linux`, `vdso`).
   - Reusing a single `TSParser *` configured once with process-cached `dlopen("/usr/lib/libtree-sitter-c.so", RTLD_NOW)` -> `dlsym("tree_sitter_c")` eliminates repeated parser/language setup while calling authentic `ts_parser_parse_string(parser, NULL, src, len)` and `ts_tree_delete(tree)` per call.

### 2.2 Open Pack Workload Physics (`open_01..03`)
- Per pack (~2,100 ops × 24 repeats = ~50,000 ops): ~325 JSON parse + ~325 JSON roundtrip (61 B payloads), ~255 Zlib (33 B -> 154–220 B), ~300 SQLite upserts + ~300 SQLite queries across slots `0..3`, ~235 XML docs (103 B), ~200 SHA-256/512 hashes (61–192 B, ~650 KB total), ~115 Tree-Sitter C parses (98 B), and 1 negative fault (`kinds 0..3`) with post-fault recovery verification.

---

## 3. Adversarial Research Critique & Kill/Keep/Combine Decisions

| Candidate Idea | Adversarial Attack (False Negatives / Parity / RSS / Speed) | Verdict |
|---|---|---|
| Link `libgnutls.so` for SHA-256/512 | Pulls 12 shared libs into child RSS; FFI dispatch overhead on 61–192 B payloads. | **KILL** — use pure Blood `std.crypto.sha256`/`sha512`. |
| Hand-write C SHA-NI intrinsics | Unverifiable without local build; subtle shuffle/endian bugs risk Round 1 parity failure for `< 1 ms` potential gain. | **KILL** — `std.crypto` is FIPS 180-4 verified and `< 2%` of total runtime. |
| Pure Blood/C XML parser replacing `libxml2` completely | High Holdout parity risk on `XML_PARSE_NOBLANKS` `areBlanks()`, CRLF normalization, CDATA, comments, namespaces (`nsDef`), DTD entities, numeric char refs. | **KILL** as standalone; **COMBINE** as provably sound fast-path + exact `libxml2` fallback. |
| `XML_PARSE_COMPACT` on `libxml2` fallback | Alters internal short-text storage semantics in libxml2; unnecessary when fast-path already handles clean XML at ~80 ns. | **KILL** — keep exact 4 `emacs/src/xml.c` flags on fallback. |
| Stream-hash Zlib output directly in inflate loop | **Parity bug:** contract requires `mix32(acc, out_len)` **before** `hash_bytes32(acc, out)`, and FNV-1a is non-associative. | **KILL** — inflate into persistent reusable `zbuf` (16 KiB initial, geometric growth) then mix `out_len` + `zbuf`. |
| Output memoization cache for Tree-Sitter/Zlib/XML | Violates anti-theater integrity and fails unique Holdout/Metamorphic workloads. | **KILL** — execute authentic codec passes every call; cache only structural handles (`TSParser*`, `z_stream`, `sqlite3_stmt*`, `xmlParserCtxtPtr`). |

---

## 4. Three-Pass Design Refinement Log

### Pass 1 — Initial Hybrid Architecture
- Split `pkg_l6_codecs` into `codec_ffi.blood`, `codec_json.blood`, `codec_engine.blood`, and `c_codecs.c`.
- Pure Blood zero-alloc JSON parser/serializer + `std.crypto` SHA-256/512; C11 shim for `libz`, `libsqlite3`, `libxml2`, and `libtree-sitter`.
- Packed `u64` FFI return `((uint64_t)err << 32) | acc` eliminates out-pointer ABI overhead and keeps error + digest in `%rax`.

### Pass 2 — Parity & Edge-Case Hardening
- **SQLite3 empty text & fault recovery:** Guard `val_len == 0` with non-NULL `""` so SQLite binds empty `TEXT` (`length(v) == 0`) instead of `NULL`. Prepared statements use `SQLITE_PREPARE_PERSISTENT` + `SQLITE_OPEN_NOMUTEX` + `SQLITE_STATIC` binding (always `sqlite3_reset` before and after `sqlite3_step`). `neg_fault(1)` runs `sqlite3_prepare_v2(slot0, "SELECT * FROM nonexistent_w2_table", ...)` leaving slot 0 DB and cached statements intact.
- **XML fast-path soundness proof:** Accept fast-path ONLY when input has ASCII `[A-Za-z_][A-Za-z0-9._-]*` tags/attrs (no `:`, no `xmlns`), pairwise duplicate-free attributes (`<= 16` per element), mandatory whitespace before attributes, valid predefined entities (`&amp;&lt;&gt;&quot;&apos;`), no `\r`, no control chars, no `]]>`, no `<!`/`<?`, no bytes `>= 0x80`, matched tag stack (`<= 64` depth), strict EOF after root close, and **zero whitespace-only text nodes** (`!has_non_ws` triggers immediate fallback to `xmlCtxtReadMemory` with exact `emacs/src/xml.c` flags). Iterative DOM walk uses a 256-entry stack array with dynamic heap spill for arbitrary tree depth.
- **JSON strictness:** Reject leading zeros, trailing commas, unescaped `< 0x20`, lone UTF-16 surrogates, invalid UTF-8 sequences, and trailing non-whitespace bytes; support arbitrary key order, duplicate keys (last wins, matching Emacs hash-table), escaped keys, arbitrary nested `"vals"` elements, negative `i64` IDs, and `vals_count == 0` (`[]`).
- **Tree-Sitter empty root:** Guard `nc == 0` and `ts_node_is_null(c0)` to return `FNV32_OFFSET` cleanly.

### Pass 3 — Blood 0.0.22 Ownership, Register-Frame Isolation & Zero-Clone Audit
- Eliminated simultaneous disjoint-field borrow of `e.json_buf.view_of()` and `mut e.json_unesc` in `json_roundtrip_inner` by using a zero-cap local `Bytes.new()` (`capture_name = false`, zero heap allocation).
- Marked `json_parse_object`, `json_serialize_canonical`, and all `*_inner` workers `@inline(never)` while keeping public `<T: TraceSink>` wrappers `@inline` (1 trace emit + direct worker call), isolating `run_off` / `run_on` register frames so `NoopSink` compiles to `0` instructions.
- Audited all Blood 0.0.22 rules: zero `let mut`, zero `as` casts, zero `!int`, zero `vec[i]` non-`Copy` clones, zero `[T; N]` inside `Vec`, `caps: [.Fs]` unchanged, `c_flags: ["-I/usr/include/libxml2"]` only.

---

## 5. Internal Data Structures, Memory & Pause Bounds

### 5.1 Blood `CodecEngine` (Compact Owned Container)
```
CodecEngine {
    c_ctx: u64,               // Opaque pointer to C bm_codec_ctx_t
    err: u32,                 // Last error code (0, 20..25)
    json_buf: std.bytes.Bytes // Reusable 512 B serialization buffer (.clear() per call)
    json_unesc: std.bytes.Bytes // Reusable 256 B escape decode buffer (used only on '\\')
}
```
- **JSON parse result (`JsonObjResult`):** `@derive(Copy)`, 32 bytes (fits in registers; zero heap allocation; zero-copy `raw[name_start..name_start+name_len]` slice passed directly to `CoreHeap.make_unibyte_string`).

### 5.2 C11 `bm_codec_ctx_t` (Flat Cache-Dense Engine State)
- `slots[4]` (`bm_sqlite_slot_t`): 4 × 32 B = 128 B (2 cache lines) holding `db`, `stmt_upsert`, `stmt_q0`, `stmt_q1`.
- `zstrm` (`z_stream`) + `zbuf` (`uint8_t *`, 16 KiB initial, 2x geometric growth capped at 64 MiB): persistent across all inflate calls; zero per-call `inflateInit2`/`inflateEnd` churn.
- `xml_ctxt` (`xmlParserCtxtPtr`): lazily initialized only if XML fallback triggers; freed in `destroy()`.
- `ts_parser` (`TSParser *`): lazily initialized once on first `treesit_parse_c_mix`; process-cached `g_ts_c_lang` loaded once via `dlopen("/usr/lib/libtree-sitter-c.so", RTLD_NOW)`.
- **Memory & Pause Bounds:** Steady-state heap allocations per repeat = `0` in Blood (outside explicit L0 `CoreHeap.make_unibyte_string` contract calls), `0` in SQLite/Zlib/XML-fast-path/Crypto, and bounded immediate-free `TSTree` allocations in `libtree-sitter`. Zero GC pauses (`0 us`).

---

## 6. Blood 0.0.22 Zero-Clone & Tracing Proof
- **Zero-Clone:** `CodecEngine` holds no `Vec` of non-`Copy` structs and no `[T; N]` arrays. All input slices (`raw`, `name`, `compressed`, `val`, `data`, `src`) are borrowed read-only `[u8]`. `json_parse_object` returns a 32-byte `@derive(Copy)` `JsonObjResult`; unescaped strings slice `raw` directly without copying into `json_unesc`. `std.crypto.sha256`/`sha512` return stack arrays read via 4-byte `pack_le32` without heap copies.
- **Tracing:** All 11 `TraceSink`-bearing methods emit real `sink.emit_hot(6u16, TR_*, payload)` (8 hot ops: `TR_JSON_PARSE=1`, `TR_JSON_ROUNDTRIP=2`, `TR_ZLIB_DECOMP=3`, `TR_SQLITE_UPSERT=5`, `TR_SQLITE_QUERY=6`, `TR_XML_PARSE=8`, `TR_HASH_DIGEST=9`, `TR_TREESIT_C=10`) or `sink.emit_boundary(6u16, TR_*, payload)` (3 lifecycle/fault boundaries: `TR_SQLITE_OPEN=4`, `TR_SQLITE_CLOSE=7`, `TR_NEG_FAULT=11`). Zero branching on `sink`; `NoopSink` folds completely under `--lto thin`.

## 7. Round 1 Open-Profile Polish Pass
- **Observed Baseline (Round 1):** First-shot compile + 3/3 Open parity; total Open wall `raw=206.68 ms`, `off=203.06 ms` (`off_ov=-1.75%`), `on=200.46 ms` (`on_ov=-1.28%`); peak RSS `8,524 KiB` (`noop=5,836 KiB`, `delta=2,688 KiB`); `kernel_allocs=52`, `edge_popcount=18`.
- **Targeted Polish Changes:**
  1. **SQLite3 No-Journal + Single-Thread + Lazy Persistent Statements:** Added one-time `sqlite3_config(SQLITE_CONFIG_SINGLETHREAD)` + `sqlite3_config(SQLITE_CONFIG_MEMSTATUS, 0)`, combined `PRAGMA page_size=1024; PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA locking_mode=EXCLUSIVE;` with `CREATE TABLE` in one `sqlite3_exec`, deferred `SQLITE_PREPARE_PERSISTENT` statement preparation to first use per slot (skipping unused slots like slot 3), and removed redundant pre-bind `sqlite3_reset` calls.
  2. **Zlib & Tree-Sitter RSS/Hot-Loop Tightening:** Reduced initial `zbuf` to `4096 B` (1 OS page, geometric growth on demand), 4x-unrolled `bm_hash_bytes32`, and switched `dlopen` of `libtree-sitter-c.so` to `RTLD_LAZY` to avoid faulting unused relocation pages into child RSS delta.
  3. **JSON Hot Path:** Collapsed unescaped ASCII scan in `json_parse_string` to a single predicted branch, added upfront `out.reserve(...)`, and emitted 1-digit/2-digit `vals` entries directly without 64-bit decimal formatting calls.
  4. **Symmetric `libxml2` Linkage Preserved:** Kept `"xml2"` in `libs` deliberately so Holdout complex-XML fallback never spikes child RSS delta relative to `--noop-probe`.

