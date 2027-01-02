#define _GNU_SOURCE

#include <dlfcn.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

#include <zlib.h>
#include <sqlite3.h>
#include <libxml/parser.h>
#include <libxml/tree.h>
#include <tree_sitter/api.h>

/* Canonical error codes matching pkg_l6_codecs/API_CONTRACT.txt */
#define BM_ERR_NONE    0u
#define BM_ERR_JSON    20u
#define BM_ERR_SQLITE  21u
#define BM_ERR_ZLIB    22u
#define BM_ERR_CRYPTO  23u
#define BM_ERR_XML     24u
#define BM_ERR_TREESIT 25u

#define BM_FNV32_OFFSET 2166136261u
#define BM_FNV32_PRIME  16777619u

#define BM_SQLITE_SLOTS 4
#define BM_ZBUF_INIT_CAP 4096u
#define BM_ZBUF_MAX_CAP  (64u * 1024u * 1024u)

static inline uint32_t bm_mix32(uint32_t h, uint32_t v) {
    return (h ^ v) * BM_FNV32_PRIME;
}

static inline uint32_t bm_hash_bytes32(uint32_t init, const uint8_t *p, size_t n) {
    uint32_t h = init;
    size_t i = 0;
    for (; i + 4u <= n; i += 4u) {
        h = (h ^ (uint32_t)p[i]) * BM_FNV32_PRIME;
        h = (h ^ (uint32_t)p[i + 1u]) * BM_FNV32_PRIME;
        h = (h ^ (uint32_t)p[i + 2u]) * BM_FNV32_PRIME;
        h = (h ^ (uint32_t)p[i + 3u]) * BM_FNV32_PRIME;
    }
    for (; i < n; i++) {
        h = (h ^ (uint32_t)p[i]) * BM_FNV32_PRIME;
    }
    return h;
}

static inline uint64_t bm_pack_ok(uint32_t acc) {
    return (uint64_t)acc;
}

static inline uint64_t bm_pack_err(uint32_t err, uint32_t acc) {
    return (((uint64_t)err) << 32) | (uint64_t)acc;
}

typedef struct {
    sqlite3 *db;
    sqlite3_stmt *stmt_upsert;
    sqlite3_stmt *stmt_q0;
    sqlite3_stmt *stmt_q1;
} bm_sqlite_slot_t;

typedef struct {
    bm_sqlite_slot_t slots[BM_SQLITE_SLOTS];
    z_stream zstrm;
    int zstrm_ready;
    uint8_t *zbuf;
    size_t zbuf_cap;
    xmlParserCtxtPtr xml_ctxt;
    TSParser *ts_parser;
} bm_codec_ctx_t;

/* Process-cached Tree-Sitter C grammar handle (loaded once via dlopen) */
typedef const TSLanguage *(*bm_ts_lang_fn)(void);
static void *g_ts_c_dl = NULL;
static const TSLanguage *g_ts_c_lang = NULL;

static const TSLanguage *bm_load_ts_c_lang(void) {
    if (g_ts_c_lang != NULL) {
        return g_ts_c_lang;
    }
    void *h = dlopen("/usr/lib/libtree-sitter-c.so", RTLD_LAZY);
    if (h == NULL) {
        h = dlopen("libtree-sitter-c.so", RTLD_LAZY);
    }
    if (h == NULL) {
        return NULL;
    }
    bm_ts_lang_fn fn = (bm_ts_lang_fn)dlsym(h, "tree_sitter_c");
    if (fn == NULL) {
        dlclose(h);
        return NULL;
    }
    g_ts_c_dl = h;
    g_ts_c_lang = fn();
    return g_ts_c_lang;
}

static void bm_sqlite_slot_close_internal(bm_sqlite_slot_t *s) {
    if (s->stmt_upsert != NULL) {
        sqlite3_finalize(s->stmt_upsert);
        s->stmt_upsert = NULL;
    }
    if (s->stmt_q0 != NULL) {
        sqlite3_finalize(s->stmt_q0);
        s->stmt_q0 = NULL;
    }
    if (s->stmt_q1 != NULL) {
        sqlite3_finalize(s->stmt_q1);
        s->stmt_q1 = NULL;
    }
    if (s->db != NULL) {
        sqlite3_close(s->db);
        s->db = NULL;
    }
}

uint64_t bm_codec_ctx_new(void) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)calloc(1, sizeof(bm_codec_ctx_t));
    if (ctx == NULL) {
        return 0;
    }
    ctx->zbuf = (uint8_t *)malloc(BM_ZBUF_INIT_CAP);
    if (ctx->zbuf != NULL) {
        ctx->zbuf_cap = BM_ZBUF_INIT_CAP;
    }
    /* Match emacs/src/decompress.c: MAX_WBITS + 32 auto-detects RFC 1950 zlib & RFC 1952 gzip */
    if (inflateInit2(&ctx->zstrm, MAX_WBITS + 32) == Z_OK) {
        ctx->zstrm_ready = 1;
    }
    return (uint64_t)(uintptr_t)ctx;
}

void bm_codec_ctx_destroy(uint64_t ctx_raw) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL) {
        return;
    }
    for (int i = 0; i < BM_SQLITE_SLOTS; i++) {
        bm_sqlite_slot_close_internal(&ctx->slots[i]);
    }
    if (ctx->zstrm_ready) {
        inflateEnd(&ctx->zstrm);
        ctx->zstrm_ready = 0;
    }
    if (ctx->zbuf != NULL) {
        free(ctx->zbuf);
        ctx->zbuf = NULL;
    }
    if (ctx->xml_ctxt != NULL) {
        xmlFreeParserCtxt(ctx->xml_ctxt);
        ctx->xml_ctxt = NULL;
    }
    if (ctx->ts_parser != NULL) {
        ts_parser_delete(ctx->ts_parser);
        ctx->ts_parser = NULL;
    }
    free(ctx);
}

/* =========================================================================
 * 1. Zlib RFC 1950 / RFC 1952 Decompression (Persistent z_stream + Scratch)
 * ========================================================================= */
uint64_t bm_codec_zlib_mix(uint64_t ctx_raw, const uint8_t *in_ptr, size_t in_len, uint32_t acc) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL || !ctx->zstrm_ready || in_ptr == NULL || in_len == 0) {
        return bm_pack_err(BM_ERR_ZLIB, acc);
    }
    if (ctx->zbuf == NULL) {
        ctx->zbuf = (uint8_t *)malloc(BM_ZBUF_INIT_CAP);
        if (ctx->zbuf == NULL) {
            return bm_pack_err(BM_ERR_ZLIB, acc);
        }
        ctx->zbuf_cap = BM_ZBUF_INIT_CAP;
    }
    if (inflateReset(&ctx->zstrm) != Z_OK) {
        return bm_pack_err(BM_ERR_ZLIB, acc);
    }

    size_t in_pos = 0;
    size_t out_len = 0;
    int rc = Z_OK;

    for (;;) {
        if (ctx->zbuf_cap - out_len < 1024u) {
            size_t new_cap = ctx->zbuf_cap * 2u;
            if (new_cap < ctx->zbuf_cap || new_cap > BM_ZBUF_MAX_CAP) {
                return bm_pack_err(BM_ERR_ZLIB, acc);
            }
            uint8_t *nb = (uint8_t *)realloc(ctx->zbuf, new_cap);
            if (nb == NULL) {
                return bm_pack_err(BM_ERR_ZLIB, acc);
            }
            ctx->zbuf = nb;
            ctx->zbuf_cap = new_cap;
        }

        size_t rem_in = in_len - in_pos;
        uInt chunk_in = (rem_in > (size_t)UINT32_MAX) ? (uInt)UINT32_MAX : (uInt)rem_in;
        size_t rem_out = ctx->zbuf_cap - out_len;
        uInt chunk_out = (rem_out > (size_t)UINT32_MAX) ? (uInt)UINT32_MAX : (uInt)rem_out;

        ctx->zstrm.next_in = (Bytef *)(in_ptr + in_pos);
        ctx->zstrm.avail_in = chunk_in;
        ctx->zstrm.next_out = (Bytef *)(ctx->zbuf + out_len);
        ctx->zstrm.avail_out = chunk_out;

        rc = inflate(&ctx->zstrm, Z_NO_FLUSH);
        in_pos += (size_t)(chunk_in - ctx->zstrm.avail_in);
        out_len += (size_t)(chunk_out - ctx->zstrm.avail_out);

        if (rc == Z_STREAM_END) {
            break;
        }
        if (rc != Z_OK) {
            return bm_pack_err(BM_ERR_ZLIB, acc);
        }
        if (in_pos == in_len && ctx->zstrm.avail_out > 0) {
            /* Stream ended without Z_STREAM_END -> truncated / corrupt */
            return bm_pack_err(BM_ERR_ZLIB, acc);
        }
    }

    uint32_t h = bm_mix32(acc, (uint32_t)out_len);
    h = bm_hash_bytes32(h, ctx->zbuf, out_len);
    return bm_pack_ok(h);
}

/* =========================================================================
 * 2. SQLite3 In-Memory Slots (Single-Thread + No-Journal + Lazy Persistent Stmts)
 * ========================================================================= */
static int g_sqlite_configured = 0;

static void bm_sqlite_global_init(void) {
    if (!g_sqlite_configured) {
        g_sqlite_configured = 1;
        (void)sqlite3_config(SQLITE_CONFIG_SINGLETHREAD);
        (void)sqlite3_config(SQLITE_CONFIG_MEMSTATUS, 0);
    }
}

uint32_t bm_codec_sqlite_open(uint64_t ctx_raw, uint64_t slot) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL || slot >= BM_SQLITE_SLOTS) {
        return BM_ERR_SQLITE;
    }
    bm_sqlite_global_init();
    bm_sqlite_slot_t *s = &ctx->slots[slot];
    bm_sqlite_slot_close_internal(s);

    int flags = SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE | SQLITE_OPEN_NOMUTEX;
    if (sqlite3_open_v2(":memory:", &s->db, flags, NULL) != SQLITE_OK || s->db == NULL) {
        bm_sqlite_slot_close_internal(s);
        return BM_ERR_SQLITE;
    }

    static const char ddl[] =
        "PRAGMA page_size=1024;"
        "PRAGMA journal_mode=OFF;"
        "PRAGMA synchronous=OFF;"
        "PRAGMA locking_mode=EXCLUSIVE;"
        "CREATE TABLE kv(k INTEGER PRIMARY KEY, v TEXT, score INTEGER);";
    if (sqlite3_exec(s->db, ddl, NULL, NULL, NULL) != SQLITE_OK) {
        bm_sqlite_slot_close_internal(s);
        return BM_ERR_SQLITE;
    }

    return BM_ERR_NONE;
}

uint32_t bm_codec_sqlite_upsert(uint64_t ctx_raw, uint64_t slot, int64_t key,
                                const uint8_t *val_ptr, size_t val_len, int64_t score) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL || slot >= BM_SQLITE_SLOTS) {
        return BM_ERR_SQLITE;
    }
    bm_sqlite_slot_t *s = &ctx->slots[slot];
    if (s->db == NULL) {
        return BM_ERR_SQLITE;
    }
    sqlite3_stmt *stmt = s->stmt_upsert;
    if (stmt == NULL) {
        static const char sql_upsert[] = "INSERT OR REPLACE INTO kv VALUES (?, ?, ?)";
        if (sqlite3_prepare_v3(s->db, sql_upsert, (int)sizeof(sql_upsert) - 1,
                               SQLITE_PREPARE_PERSISTENT, &s->stmt_upsert, NULL) != SQLITE_OK) {
            return BM_ERR_SQLITE;
        }
        stmt = s->stmt_upsert;
    }
    const char *txt = (val_len > 0 && val_ptr != NULL) ? (const char *)val_ptr : "";
    if (sqlite3_bind_int64(stmt, 1, (sqlite3_int64)key) != SQLITE_OK ||
        sqlite3_bind_text(stmt, 2, txt, (int)val_len, SQLITE_STATIC) != SQLITE_OK ||
        sqlite3_bind_int64(stmt, 3, (sqlite3_int64)score) != SQLITE_OK) {
        sqlite3_reset(stmt);
        return BM_ERR_SQLITE;
    }
    int rc = sqlite3_step(stmt);
    sqlite3_reset(stmt);
    return (rc == SQLITE_DONE) ? BM_ERR_NONE : BM_ERR_SQLITE;
}

uint64_t bm_codec_sqlite_query_mix(uint64_t ctx_raw, uint64_t slot, int64_t param,
                                   uint32_t mode, uint32_t acc) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL || slot >= BM_SQLITE_SLOTS) {
        return bm_pack_err(BM_ERR_SQLITE, acc);
    }
    bm_sqlite_slot_t *s = &ctx->slots[slot];
    if (s->db == NULL) {
        return bm_pack_err(BM_ERR_SQLITE, acc);
    }
    sqlite3_stmt *stmt;
    if (mode == 0u) {
        stmt = s->stmt_q0;
        if (stmt == NULL) {
            static const char sql_q0[] =
                "SELECT count(*), coalesce(sum(score),0) FROM kv WHERE score >= ?";
            if (sqlite3_prepare_v3(s->db, sql_q0, (int)sizeof(sql_q0) - 1,
                                   SQLITE_PREPARE_PERSISTENT, &s->stmt_q0, NULL) != SQLITE_OK) {
                return bm_pack_err(BM_ERR_SQLITE, acc);
            }
            stmt = s->stmt_q0;
        }
    } else {
        stmt = s->stmt_q1;
        if (stmt == NULL) {
            static const char sql_q1[] = "SELECT length(v), score FROM kv WHERE k = ?";
            if (sqlite3_prepare_v3(s->db, sql_q1, (int)sizeof(sql_q1) - 1,
                                   SQLITE_PREPARE_PERSISTENT, &s->stmt_q1, NULL) != SQLITE_OK) {
                return bm_pack_err(BM_ERR_SQLITE, acc);
            }
            stmt = s->stmt_q1;
        }
    }
    if (sqlite3_bind_int64(stmt, 1, (sqlite3_int64)param) != SQLITE_OK) {
        sqlite3_reset(stmt);
        return bm_pack_err(BM_ERR_SQLITE, acc);
    }
    int rc = sqlite3_step(stmt);
    int64_t c0 = 0;
    int64_t c1 = 0;
    if (rc == SQLITE_ROW) {
        c0 = (int64_t)sqlite3_column_int64(stmt, 0);
        c1 = (int64_t)sqlite3_column_int64(stmt, 1);
    } else if (rc != SQLITE_DONE) {
        sqlite3_reset(stmt);
        return bm_pack_err(BM_ERR_SQLITE, acc);
    }
    sqlite3_reset(stmt);
    uint32_t h = bm_mix32(acc, (uint32_t)c0);
    h = bm_mix32(h, (uint32_t)c1);
    return bm_pack_ok(h);
}

uint32_t bm_codec_sqlite_close(uint64_t ctx_raw, uint64_t slot) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL || slot >= BM_SQLITE_SLOTS) {
        return BM_ERR_SQLITE;
    }
    bm_sqlite_slot_close_internal(&ctx->slots[slot]);
    return BM_ERR_NONE;
}

uint32_t bm_codec_sqlite_fault(uint64_t ctx_raw) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL || ctx->slots[0].db == NULL) {
        return BM_ERR_SQLITE;
    }
    sqlite3_stmt *bad = NULL;
    static const char sql_bad[] = "SELECT * FROM nonexistent_w2_table";
    int rc = sqlite3_prepare_v2(ctx->slots[0].db, sql_bad, (int)sizeof(sql_bad) - 1, &bad, NULL);
    if (bad != NULL) {
        sqlite3_finalize(bad);
    }
    return (rc != SQLITE_OK) ? BM_ERR_SQLITE : BM_ERR_NONE;
}

/* =========================================================================
 * 3. XML Parsing: Zero-Alloc Single-Pass Fast Path + Exact libxml2 Fallback
 * ========================================================================= */
static inline int bm_xml_is_ws(uint8_t c) {
    return c == ' ' || c == '\t' || c == '\n';
}

static inline int bm_xml_is_name_start(uint8_t c) {
    return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '_';
}

static inline int bm_xml_is_name_char(uint8_t c) {
    return bm_xml_is_name_start(c) || (c >= '0' && c <= '9') || c == '-' || c == '.';
}

typedef struct {
    const uint8_t *ptr;
    size_t len;
} bm_slice_t;

/* Match predefined XML 1.0 entity at p[pos] == '&'. Returns consumed length or 0 on fallback. */
static inline size_t bm_xml_match_predef_entity(const uint8_t *p, size_t pos, size_t len) {
    size_t rem = len - pos;
    if (rem >= 4 && p[pos + 1] == 'l' && p[pos + 2] == 't' && p[pos + 3] == ';') return 4;
    if (rem >= 4 && p[pos + 1] == 'g' && p[pos + 2] == 't' && p[pos + 3] == ';') return 4;
    if (rem >= 5 && p[pos + 1] == 'a' && p[pos + 2] == 'm' && p[pos + 3] == 'p' && p[pos + 4] == ';') return 5;
    if (rem >= 6 && p[pos + 1] == 'q' && p[pos + 2] == 'u' && p[pos + 3] == 'o' && p[pos + 4] == 't' && p[pos + 5] == ';') return 6;
    if (rem >= 6 && p[pos + 1] == 'a' && p[pos + 2] == 'p' && p[pos + 3] == 'o' && p[pos + 4] == 's' && p[pos + 5] == ';') return 6;
    return 0;
}

/*
 * Provably identical to libxml2 xmlReadMemory(..., XML_PARSE_NONET|XML_PARSE_NOWARNING|
 * XML_PARSE_NOBLANKS|XML_PARSE_NOERROR) on strictly well-formed, non-namespaced ASCII XML
 * without comments, CDATA, PIs, DOCTYPE, CR characters, or whitespace-only text nodes.
 * Returns 1 on exact fast-path completion, 0 to fall back to libxml2.
 */
static int bm_xml_fast_scan(const uint8_t *p, size_t len,
                            uint32_t *out_rhash, uint32_t *out_elems,
                            uint32_t *out_attrs, uint32_t *out_text) {
    if (len < 4 || p[0] != '<' || !bm_xml_is_name_start(p[1])) {
        return 0;
    }

    bm_slice_t stack[64];
    bm_slice_t seen_attrs[16];
    int depth = 0;
    int seen_root = 0;
    uint32_t rhash = BM_FNV32_OFFSET;
    uint32_t elems = 0;
    uint32_t attrs = 0;
    uint32_t text_bytes = 0;
    size_t pos = 0;

    while (pos < len) {
        if (p[pos] == '<') {
            pos++;
            if (pos >= len) return 0;
            if (p[pos] == '/') {
                /* Closing tag */
                pos++;
                if (depth <= 0) return 0;
                size_t name_start = pos;
                if (pos >= len || !bm_xml_is_name_start(p[pos])) return 0;
                pos++;
                while (pos < len && bm_xml_is_name_char(p[pos])) pos++;
                size_t name_len = pos - name_start;
                bm_slice_t top = stack[depth - 1];
                if (name_len != top.len || memcmp(p + name_start, top.ptr, name_len) != 0) {
                    return 0;
                }
                while (pos < len && bm_xml_is_ws(p[pos])) pos++;
                if (pos >= len || p[pos] != '>') return 0;
                pos++;
                depth--;
                if (depth == 0) {
                    /* Root closed; accept only if strictly at EOF */
                    if (pos != len) return 0;
                    break;
                }
            } else {
                /* Opening or self-closing tag */
                if (!bm_xml_is_name_start(p[pos])) return 0; /* rejects <! <? etc. */
                if (depth == 0 && seen_root) return 0;
                size_t name_start = pos;
                pos++;
                while (pos < len && bm_xml_is_name_char(p[pos])) pos++;
                size_t name_len = pos - name_start;
                if (pos >= len) return 0;
                if (p[pos] == ':') return 0; /* namespace prefix -> fallback */

                if (!seen_root) {
                    rhash = bm_hash_bytes32(BM_FNV32_OFFSET, p + name_start, name_len);
                    seen_root = 1;
                }
                elems++;

                /* Parse attributes */
                int nattrs_here = 0;
                for (;;) {
                    size_t ws_start = pos;
                    while (pos < len && bm_xml_is_ws(p[pos])) pos++;
                    if (pos >= len) return 0;
                    if (p[pos] == '>') {
                        pos++;
                        if (depth >= 64) return 0;
                        stack[depth].ptr = p + name_start;
                        stack[depth].len = name_len;
                        depth++;
                        break;
                    }
                    if (p[pos] == '/') {
                        if (pos + 1 >= len || p[pos + 1] != '>') return 0;
                        pos += 2;
                        if (depth == 0 && pos != len) return 0;
                        break;
                    }
                    /* Whitespace is mandatory before every attribute */
                    if (pos == ws_start) return 0;
                    if (!bm_xml_is_name_start(p[pos])) return 0;
                    size_t a_start = pos;
                    pos++;
                    while (pos < len && bm_xml_is_name_char(p[pos])) pos++;
                    size_t a_len = pos - a_start;
                    if (pos >= len || p[pos] == ':') return 0;
                    /* Reject xmlns attribute (libxml2 places it in nsDef, not properties) */
                    if (a_len == 5 && memcmp(p + a_start, "xmlns", 5) == 0) return 0;
                    /* Reject duplicate attributes */
                    if (nattrs_here >= 16) return 0;
                    for (int k = 0; k < nattrs_here; k++) {
                        if (seen_attrs[k].len == a_len &&
                            memcmp(seen_attrs[k].ptr, p + a_start, a_len) == 0) {
                            return 0;
                        }
                    }
                    seen_attrs[nattrs_here].ptr = p + a_start;
                    seen_attrs[nattrs_here].len = a_len;
                    nattrs_here++;

                    while (pos < len && bm_xml_is_ws(p[pos])) pos++;
                    if (pos >= len || p[pos] != '=') return 0;
                    pos++;
                    while (pos < len && bm_xml_is_ws(p[pos])) pos++;
                    if (pos >= len) return 0;
                    uint8_t quote = p[pos];
                    if (quote != '"' && quote != '\'') return 0;
                    pos++;
                    while (pos < len && p[pos] != quote) {
                        uint8_t c = p[pos];
                        if (c == '<' || c >= 0x80u || (c < 0x20u && c != '\t' && c != '\n')) {
                            return 0;
                        }
                        if (c == '&') {
                            size_t elen = bm_xml_match_predef_entity(p, pos, len);
                            if (elen == 0) return 0;
                            pos += elen;
                        } else {
                            pos++;
                        }
                    }
                    if (pos >= len) return 0;
                    pos++; /* consume closing quote */
                    attrs++;
                }
                if (depth == 0) {
                    if (pos != len) return 0;
                    break;
                }
            }
        } else {
            /* Character data between tags */
            if (depth <= 0) return 0;
            uint32_t decoded_len = 0;
            int has_non_ws = 0;
            while (pos < len && p[pos] != '<') {
                uint8_t c = p[pos];
                if (c >= 0x80u || (c < 0x20u && c != '\t' && c != '\n')) {
                    return 0;
                }
                if (c == '&') {
                    size_t elen = bm_xml_match_predef_entity(p, pos, len);
                    if (elen == 0) return 0;
                    pos += elen;
                    decoded_len++;
                    has_non_ws = 1;
                } else {
                    if (c == ']' && pos + 2 < len && p[pos + 1] == ']' && p[pos + 2] == '>') {
                        return 0; /* illegal ']]>' in character data */
                    }
                    if (!bm_xml_is_ws(c)) {
                        has_non_ws = 1;
                    }
                    pos++;
                    decoded_len++;
                }
            }
            if (pos >= len) return 0;
            if (decoded_len > 0) {
                if (!has_non_ws) {
                    /* Whitespace-only text node: fall back to libxml2 exact areBlanks() */
                    return 0;
                }
                text_bytes += decoded_len;
            }
        }
    }

    if (!seen_root || depth != 0 || pos != len) {
        return 0;
    }
    *out_rhash = rhash;
    *out_elems = elems;
    *out_attrs = attrs;
    *out_text = text_bytes;
    return 1;
}

uint64_t bm_codec_xml_mix(uint64_t ctx_raw, const uint8_t *raw_ptr, size_t raw_len, uint32_t acc) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL || raw_ptr == NULL || raw_len == 0) {
        return bm_pack_err(BM_ERR_XML, acc);
    }

    uint32_t rhash = BM_FNV32_OFFSET;
    uint32_t elems = 0;
    uint32_t attrs = 0;
    uint32_t text_bytes = 0;

    if (!bm_xml_fast_scan(raw_ptr, raw_len, &rhash, &elems, &attrs, &text_bytes)) {
        /* Exact libxml2 fallback matching emacs/src/xml.c flags */
        if (ctx->xml_ctxt == NULL) {
            ctx->xml_ctxt = xmlNewParserCtxt();
            if (ctx->xml_ctxt == NULL) {
                return bm_pack_err(BM_ERR_XML, acc);
            }
        }
        int opts = XML_PARSE_NONET | XML_PARSE_NOWARNING | XML_PARSE_NOBLANKS | XML_PARSE_NOERROR;
        xmlDocPtr doc = xmlCtxtReadMemory(ctx->xml_ctxt, (const char *)raw_ptr, (int)raw_len,
                                          "", "utf-8", opts);
        if (doc == NULL) {
            return bm_pack_err(BM_ERR_XML, acc);
        }
        xmlNodePtr root = xmlDocGetRootElement(doc);
        if (root == NULL) {
            xmlFreeDoc(doc);
            return bm_pack_err(BM_ERR_XML, acc);
        }

        if (root->name != NULL) {
            rhash = bm_hash_bytes32(BM_FNV32_OFFSET, (const uint8_t *)root->name,
                                    strlen((const char *)root->name));
        }

        /* Iterative DOM walk with stack buffer + heap spill for deep trees */
        xmlNodePtr inline_stack[256];
        xmlNodePtr *stk = inline_stack;
        size_t stk_cap = 256;
        size_t stk_len = 0;
        stk[stk_len++] = root;

        while (stk_len > 0) {
            xmlNodePtr cur = stk[--stk_len];
            if (cur->type == XML_ELEMENT_NODE) {
                elems++;
                for (xmlAttrPtr a = cur->properties; a != NULL; a = a->next) {
                    attrs++;
                }
                for (xmlNodePtr ch = cur->children; ch != NULL; ch = ch->next) {
                    if (ch->type == XML_ELEMENT_NODE) {
                        if (stk_len == stk_cap) {
                            size_t ncap = stk_cap * 2u;
                            xmlNodePtr *nstk;
                            if (stk == inline_stack) {
                                nstk = (xmlNodePtr *)malloc(ncap * sizeof(xmlNodePtr));
                                if (nstk != NULL) {
                                    memcpy(nstk, inline_stack, stk_len * sizeof(xmlNodePtr));
                                }
                            } else {
                                nstk = (xmlNodePtr *)realloc(stk, ncap * sizeof(xmlNodePtr));
                            }
                            if (nstk == NULL) {
                                if (stk != inline_stack) free(stk);
                                xmlFreeDoc(doc);
                                return bm_pack_err(BM_ERR_XML, acc);
                            }
                            stk = nstk;
                            stk_cap = ncap;
                        }
                        stk[stk_len++] = ch;
                    } else if (ch->type == XML_TEXT_NODE || ch->type == XML_CDATA_SECTION_NODE) {
                        if (ch->content != NULL) {
                            text_bytes += (uint32_t)strlen((const char *)ch->content);
                        }
                    }
                }
            }
        }

        if (stk != inline_stack) {
            free(stk);
        }
        xmlFreeDoc(doc);
    }

    uint32_t h = bm_mix32(acc, rhash);
    h = bm_mix32(h, elems);
    h = bm_mix32(h, attrs);
    h = bm_mix32(h, text_bytes);
    return bm_pack_ok(h);
}

/* =========================================================================
 * 4. Tree-Sitter C Parsing (Persistent TSParser + Cached dlopen Grammar)
 * ========================================================================= */
uint64_t bm_codec_treesit_c_mix(uint64_t ctx_raw, const uint8_t *src_ptr, size_t src_len,
                                uint32_t acc) {
    bm_codec_ctx_t *ctx = (bm_codec_ctx_t *)(uintptr_t)ctx_raw;
    if (ctx == NULL) {
        return bm_pack_err(BM_ERR_TREESIT, acc);
    }
    if (ctx->ts_parser == NULL) {
        const TSLanguage *lang = bm_load_ts_c_lang();
        if (lang == NULL) {
            return bm_pack_err(BM_ERR_TREESIT, acc);
        }
        TSParser *p = ts_parser_new();
        if (p == NULL) {
            return bm_pack_err(BM_ERR_TREESIT, acc);
        }
        if (!ts_parser_set_language(p, lang)) {
            ts_parser_delete(p);
            return bm_pack_err(BM_ERR_TREESIT, acc);
        }
        ctx->ts_parser = p;
    }

    const char *src = (src_len > 0 && src_ptr != NULL) ? (const char *)src_ptr : "";
    TSTree *tree = ts_parser_parse_string(ctx->ts_parser, NULL, src, (uint32_t)src_len);
    if (tree == NULL) {
        return bm_pack_err(BM_ERR_TREESIT, acc);
    }

    TSNode root = ts_tree_root_node(tree);
    uint32_t cc = ts_node_child_count(root);
    uint32_t nc = ts_node_named_child_count(root);
    uint32_t ty_hash = BM_FNV32_OFFSET;
    if (nc > 0u) {
        TSNode c0 = ts_node_named_child(root, 0u);
        if (!ts_node_is_null(c0)) {
            const char *ty = ts_node_type(c0);
            if (ty != NULL) {
                ty_hash = bm_hash_bytes32(BM_FNV32_OFFSET, (const uint8_t *)ty, strlen(ty));
            }
        }
    }

    ts_tree_delete(tree);

    uint32_t h = bm_mix32(acc, cc);
    h = bm_mix32(h, nc);
    h = bm_mix32(h, ty_hash);
    return bm_pack_ok(h);
}
