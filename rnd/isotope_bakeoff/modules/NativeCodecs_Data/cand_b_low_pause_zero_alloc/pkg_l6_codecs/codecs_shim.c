#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <dlfcn.h>

#include <zlib.h>
#include <sqlite3.h>
#include <tree_sitter/api.h>
#include <libxml/parser.h>
#include <libxml/tree.h>

#define BM_FNV32_OFFSET 2166136261u
#define BM_FNV32_PRIME  16777619u

#define BM_ERR_NONE    0u
#define BM_ERR_SQLITE  21u
#define BM_ERR_ZLIB    22u
#define BM_ERR_XML     24u
#define BM_ERR_TREESIT 25u

#define BM_SQLITE_SLOTS 4u
#define BM_ZLIB_INIT_CAP (16u * 1024u)
#define BM_ZLIB_MAX_CAP  (64u * 1024u * 1024u)

typedef const TSLanguage *(*bm_ts_lang_fn)(void);

typedef void (*bm_xmlInitParser_fn)(void);
typedef xmlParserCtxtPtr (*bm_xmlNewParserCtxt_fn)(void);
typedef void (*bm_xmlFreeParserCtxt_fn)(xmlParserCtxtPtr);
typedef xmlDocPtr (*bm_xmlCtxtReadMemory_fn)(
    xmlParserCtxtPtr, const char *, int, const char *, const char *, int);
typedef xmlNodePtr (*bm_xmlDocGetRootElement_fn)(const xmlDoc *);
typedef void (*bm_xmlFreeDoc_fn)(xmlDocPtr);

typedef struct {
    sqlite3 *db;
    sqlite3_stmt *stmt_upsert;
    sqlite3_stmt *stmt_q0;
    sqlite3_stmt *stmt_q1;
    sqlite3_stmt *stmt_clear;
    int is_open;
} BmSqliteSlot;

typedef struct {
    BmSqliteSlot sql[BM_SQLITE_SLOTS];

    z_stream zstrm;
    int z_ready;
    uint8_t *z_buf;
    size_t z_cap;

    void *dl_ts;
    TSParser *ts_parser;

    void *dl_xml;
    int xml_attempted;
    xmlParserCtxtPtr xml_ctxt;
    bm_xmlInitParser_fn p_xmlInitParser;
    bm_xmlNewParserCtxt_fn p_xmlNewParserCtxt;
    bm_xmlFreeParserCtxt_fn p_xmlFreeParserCtxt;
    bm_xmlCtxtReadMemory_fn p_xmlCtxtReadMemory;
    bm_xmlDocGetRootElement_fn p_xmlDocGetRootElement;
    bm_xmlFreeDoc_fn p_xmlFreeDoc;
} BmCodecCtx;

static inline uint32_t bm_mix32(uint32_t h, uint32_t v) {
    return (h ^ v) * BM_FNV32_PRIME;
}

static inline uint32_t bm_hash_bytes32(uint32_t init, const uint8_t *bs, size_t n) {
    uint32_t h = init;
    for (size_t i = 0; i < n; i++) {
        h = (h ^ (uint32_t)bs[i]) * BM_FNV32_PRIME;
    }
    return h;
}

static inline uint32_t bm_hash_cstr32(uint32_t init, const char *s) {
    uint32_t h = init;
    if (!s) return h;
    const unsigned char *p = (const unsigned char *)s;
    while (*p) {
        h = (h ^ (uint32_t)(*p)) * BM_FNV32_PRIME;
        p++;
    }
    return h;
}

static inline uint64_t bm_pack(uint32_t err, uint32_t acc) {
    return (((uint64_t)err) << 32) | (uint64_t)acc;
}

static void bm_destroy_sqlite_slot(BmSqliteSlot *s) {
    s->is_open = 0;
    if (s->stmt_upsert) {
        sqlite3_finalize(s->stmt_upsert);
        s->stmt_upsert = NULL;
    }
    if (s->stmt_q0) {
        sqlite3_finalize(s->stmt_q0);
        s->stmt_q0 = NULL;
    }
    if (s->stmt_q1) {
        sqlite3_finalize(s->stmt_q1);
        s->stmt_q1 = NULL;
    }
    if (s->stmt_clear) {
        sqlite3_finalize(s->stmt_clear);
        s->stmt_clear = NULL;
    }
    if (s->db) {
        sqlite3_close(s->db);
        s->db = NULL;
    }
}

static int bm_ensure_libxml(BmCodecCtx *ctx) {
    if (ctx->xml_ctxt) return 1;
    if (ctx->xml_attempted) return 0;
    ctx->xml_attempted = 1;

    ctx->dl_xml = dlopen("/usr/lib/libxml2.so", RTLD_NOW);
    if (!ctx->dl_xml) ctx->dl_xml = dlopen("libxml2.so.16", RTLD_NOW);
    if (!ctx->dl_xml) ctx->dl_xml = dlopen("libxml2.so.2", RTLD_NOW);
    if (!ctx->dl_xml) return 0;

    ctx->p_xmlInitParser = (bm_xmlInitParser_fn)dlsym(ctx->dl_xml, "xmlInitParser");
    ctx->p_xmlNewParserCtxt = (bm_xmlNewParserCtxt_fn)dlsym(ctx->dl_xml, "xmlNewParserCtxt");
    ctx->p_xmlFreeParserCtxt = (bm_xmlFreeParserCtxt_fn)dlsym(ctx->dl_xml, "xmlFreeParserCtxt");
    ctx->p_xmlCtxtReadMemory = (bm_xmlCtxtReadMemory_fn)dlsym(ctx->dl_xml, "xmlCtxtReadMemory");
    ctx->p_xmlDocGetRootElement = (bm_xmlDocGetRootElement_fn)dlsym(ctx->dl_xml, "xmlDocGetRootElement");
    ctx->p_xmlFreeDoc = (bm_xmlFreeDoc_fn)dlsym(ctx->dl_xml, "xmlFreeDoc");

    if (!ctx->p_xmlNewParserCtxt || !ctx->p_xmlFreeParserCtxt ||
        !ctx->p_xmlCtxtReadMemory || !ctx->p_xmlDocGetRootElement || !ctx->p_xmlFreeDoc) {
        dlclose(ctx->dl_xml);
        ctx->dl_xml = NULL;
        return 0;
    }
    if (ctx->p_xmlInitParser) {
        ctx->p_xmlInitParser();
    }
    ctx->xml_ctxt = ctx->p_xmlNewParserCtxt();
    return ctx->xml_ctxt != NULL;
}

uint64_t bm_codecs_ctx_new(void) {
    BmCodecCtx *ctx = (BmCodecCtx *)calloc(1u, sizeof(BmCodecCtx));
    if (!ctx) return 0u;

    ctx->z_buf = (uint8_t *)malloc(BM_ZLIB_INIT_CAP);
    if (ctx->z_buf) {
        ctx->z_cap = BM_ZLIB_INIT_CAP;
    }

    ctx->zstrm.zalloc = Z_NULL;
    ctx->zstrm.zfree = Z_NULL;
    ctx->zstrm.opaque = Z_NULL;
    if (inflateInit2(&ctx->zstrm, MAX_WBITS + 32) == Z_OK) {
        ctx->z_ready = 1;
    }

    ctx->dl_ts = dlopen("/usr/lib/libtree-sitter-c.so", RTLD_NOW);
    if (!ctx->dl_ts) {
        ctx->dl_ts = dlopen("libtree-sitter-c.so", RTLD_NOW);
    }
    if (ctx->dl_ts) {
        bm_ts_lang_fn lang_fn = (bm_ts_lang_fn)dlsym(ctx->dl_ts, "tree_sitter_c");
        if (lang_fn) {
            const TSLanguage *lang = lang_fn();
            if (lang) {
                ctx->ts_parser = ts_parser_new();
                if (ctx->ts_parser) {
                    if (!ts_parser_set_language(ctx->ts_parser, lang)) {
                        ts_parser_delete(ctx->ts_parser);
                        ctx->ts_parser = NULL;
                    }
                }
            }
        }
    }

    return (uint64_t)(uintptr_t)ctx;
}

uint32_t bm_codecs_ctx_destroy(uint64_t raw_ctx) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx) return 0u;

    for (uint32_t i = 0; i < BM_SQLITE_SLOTS; i++) {
        bm_destroy_sqlite_slot(&ctx->sql[i]);
    }

    if (ctx->z_ready) {
        inflateEnd(&ctx->zstrm);
        ctx->z_ready = 0;
    }
    if (ctx->z_buf) {
        free(ctx->z_buf);
        ctx->z_buf = NULL;
        ctx->z_cap = 0;
    }

    if (ctx->ts_parser) {
        ts_parser_delete(ctx->ts_parser);
        ctx->ts_parser = NULL;
    }
    if (ctx->dl_ts) {
        dlclose(ctx->dl_ts);
        ctx->dl_ts = NULL;
    }

    if (ctx->xml_ctxt && ctx->p_xmlFreeParserCtxt) {
        ctx->p_xmlFreeParserCtxt(ctx->xml_ctxt);
        ctx->xml_ctxt = NULL;
    }
    if (ctx->dl_xml) {
        dlclose(ctx->dl_xml);
        ctx->dl_xml = NULL;
    }

    free(ctx);
    return 0u;
}

uint64_t bm_codecs_zlib_decompress_mix(
    uint64_t raw_ctx,
    const uint8_t *data,
    size_t len,
    uint32_t acc
) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || !data || len == 0u || len > (size_t)0xFFFFFFFFu) {
        return bm_pack(BM_ERR_ZLIB, acc);
    }

    if (!ctx->z_buf) {
        ctx->z_buf = (uint8_t *)malloc(BM_ZLIB_INIT_CAP);
        if (!ctx->z_buf) return bm_pack(BM_ERR_ZLIB, acc);
        ctx->z_cap = BM_ZLIB_INIT_CAP;
    }

    if (!ctx->z_ready) {
        memset(&ctx->zstrm, 0, sizeof(z_stream));
        if (inflateInit2(&ctx->zstrm, MAX_WBITS + 32) != Z_OK) {
            return bm_pack(BM_ERR_ZLIB, acc);
        }
        ctx->z_ready = 1;
    } else if (inflateReset(&ctx->zstrm) != Z_OK) {
        inflateEnd(&ctx->zstrm);
        memset(&ctx->zstrm, 0, sizeof(z_stream));
        if (inflateInit2(&ctx->zstrm, MAX_WBITS + 32) != Z_OK) {
            ctx->z_ready = 0;
            return bm_pack(BM_ERR_ZLIB, acc);
        }
    }

    ctx->zstrm.next_in = (Bytef *)data;
    ctx->zstrm.avail_in = (uInt)len;

    size_t produced = 0u;
    int flush_mode = Z_FINISH;
    for (;;) {
        if (produced == ctx->z_cap) {
            if (ctx->z_cap >= BM_ZLIB_MAX_CAP) {
                return bm_pack(BM_ERR_ZLIB, acc);
            }
            size_t next_cap = ctx->z_cap * 2u;
            if (next_cap > BM_ZLIB_MAX_CAP) next_cap = BM_ZLIB_MAX_CAP;
            uint8_t *nb = (uint8_t *)realloc(ctx->z_buf, next_cap);
            if (!nb) return bm_pack(BM_ERR_ZLIB, acc);
            ctx->z_buf = nb;
            ctx->z_cap = next_cap;
        }
        size_t avail = ctx->z_cap - produced;
        uInt chunk = (avail > (size_t)0xFFFFFFFFu) ? (uInt)0xFFFFFFFFu : (uInt)avail;
        ctx->zstrm.next_out = ctx->z_buf + produced;
        ctx->zstrm.avail_out = chunk;

        int ret = inflate(&ctx->zstrm, flush_mode);
        produced += (size_t)(chunk - ctx->zstrm.avail_out);

        if (ret == Z_STREAM_END) {
            break;
        }
        if ((ret == Z_BUF_ERROR && ctx->zstrm.avail_out == 0u) ||
            (ret == Z_OK && (ctx->zstrm.avail_out == 0u || ctx->zstrm.avail_in > 0u))) {
            flush_mode = Z_NO_FLUSH;
            continue;
        }
        return bm_pack(BM_ERR_ZLIB, acc);
    }

    uint32_t h = bm_mix32(acc, (uint32_t)produced);
    h = bm_hash_bytes32(h, ctx->z_buf, produced);
    return bm_pack(BM_ERR_NONE, h);
}

uint32_t bm_codecs_sqlite_open(uint64_t raw_ctx, uint64_t slot) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || slot >= BM_SQLITE_SLOTS) return BM_ERR_SQLITE;

    BmSqliteSlot *s = &ctx->sql[slot];

    /* Warm slot recycling: reset table via pre-compiled DELETE FROM kv with zero realloc/reprepare. */
    if (s->db && s->stmt_clear) {
        int rc = sqlite3_step(s->stmt_clear);
        sqlite3_reset(s->stmt_clear);
        if (rc == SQLITE_DONE) {
            s->is_open = 1;
            return BM_ERR_NONE;
        }
        bm_destroy_sqlite_slot(s);
    }

    int flags = SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE | SQLITE_OPEN_NOMUTEX;
    if (sqlite3_open_v2(":memory:", &s->db, flags, NULL) != SQLITE_OK) {
        bm_destroy_sqlite_slot(s);
        return BM_ERR_SQLITE;
    }

    /* Cap per-connection lookaside to 8 KiB (vs default 120 KiB) for minimal RSS delta. */
    sqlite3_db_config(s->db, SQLITE_DBCONFIG_LOOKASIDE, NULL, 128, 64);

    const char *ddl =
        "PRAGMA journal_mode=OFF;"
        "PRAGMA synchronous=OFF;"
        "PRAGMA locking_mode=EXCLUSIVE;"
        "PRAGMA cache_size=-128;"
        "CREATE TABLE kv(k INTEGER PRIMARY KEY, v TEXT, score INTEGER);";
    if (sqlite3_exec(s->db, ddl, NULL, NULL, NULL) != SQLITE_OK) {
        bm_destroy_sqlite_slot(s);
        return BM_ERR_SQLITE;
    }

    const char *sql_up = "INSERT OR REPLACE INTO kv VALUES (?, ?, ?)";
    const char *sql_q0 = "SELECT count(*), coalesce(sum(score),0) FROM kv WHERE score >= ?";
    const char *sql_q1 = "SELECT length(v), score FROM kv WHERE k = ?";
    const char *sql_clr = "DELETE FROM kv";

    if (sqlite3_prepare_v3(s->db, sql_up, -1, SQLITE_PREPARE_PERSISTENT, &s->stmt_upsert, NULL) != SQLITE_OK ||
        sqlite3_prepare_v3(s->db, sql_q0, -1, SQLITE_PREPARE_PERSISTENT, &s->stmt_q0, NULL) != SQLITE_OK ||
        sqlite3_prepare_v3(s->db, sql_q1, -1, SQLITE_PREPARE_PERSISTENT, &s->stmt_q1, NULL) != SQLITE_OK ||
        sqlite3_prepare_v3(s->db, sql_clr, -1, SQLITE_PREPARE_PERSISTENT, &s->stmt_clear, NULL) != SQLITE_OK) {
        bm_destroy_sqlite_slot(s);
        return BM_ERR_SQLITE;
    }

    s->is_open = 1;
    return BM_ERR_NONE;
}

uint32_t bm_codecs_sqlite_upsert(
    uint64_t raw_ctx,
    uint64_t slot,
    int64_t key,
    const uint8_t *val,
    size_t val_len,
    int64_t score
) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || slot >= BM_SQLITE_SLOTS) return BM_ERR_SQLITE;

    BmSqliteSlot *s = &ctx->sql[slot];
    if (!s->is_open || !s->stmt_upsert) return BM_ERR_SQLITE;

    sqlite3_stmt *st = s->stmt_upsert;
    const char *vptr = (val && val_len > 0u) ? (const char *)val : "";

    if (sqlite3_bind_int64(st, 1, (sqlite3_int64)key) != SQLITE_OK ||
        sqlite3_bind_text(st, 2, vptr, (int)val_len, SQLITE_STATIC) != SQLITE_OK ||
        sqlite3_bind_int64(st, 3, (sqlite3_int64)score) != SQLITE_OK) {
        sqlite3_reset(st);
        return BM_ERR_SQLITE;
    }

    int rc = sqlite3_step(st);
    sqlite3_reset(st);
    return (rc == SQLITE_DONE) ? BM_ERR_NONE : BM_ERR_SQLITE;
}

uint64_t bm_codecs_sqlite_query_mix(
    uint64_t raw_ctx,
    uint64_t slot,
    int64_t param,
    uint32_t mode,
    uint32_t acc
) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || slot >= BM_SQLITE_SLOTS) return bm_pack(BM_ERR_SQLITE, acc);

    BmSqliteSlot *s = &ctx->sql[slot];
    if (!s->is_open) return bm_pack(BM_ERR_SQLITE, acc);
    sqlite3_stmt *st = (mode == 0u) ? s->stmt_q0 : s->stmt_q1;
    if (!st) return bm_pack(BM_ERR_SQLITE, acc);

    if (sqlite3_bind_int64(st, 1, (sqlite3_int64)param) != SQLITE_OK) {
        sqlite3_reset(st);
        return bm_pack(BM_ERR_SQLITE, acc);
    }

    int rc = sqlite3_step(st);
    int64_t c0 = 0;
    int64_t c1 = 0;
    if (rc == SQLITE_ROW) {
        c0 = (int64_t)sqlite3_column_int64(st, 0);
        c1 = (int64_t)sqlite3_column_int64(st, 1);
    } else if (rc != SQLITE_DONE) {
        sqlite3_reset(st);
        return bm_pack(BM_ERR_SQLITE, acc);
    }
    sqlite3_reset(st);

    uint32_t h = bm_mix32(acc, (uint32_t)(uint64_t)c0);
    h = bm_mix32(h, (uint32_t)(uint64_t)c1);
    return bm_pack(BM_ERR_NONE, h);
}

uint32_t bm_codecs_sqlite_close(uint64_t raw_ctx, uint64_t slot) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || slot >= BM_SQLITE_SLOTS) return BM_ERR_SQLITE;
    /* Mark slot closed; actual sqlite3_finalize + sqlite3_close runs on ctx_destroy. */
    ctx->sql[slot].is_open = 0;
    return BM_ERR_NONE;
}

uint32_t bm_codecs_sqlite_neg_fault(uint64_t raw_ctx) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || !ctx->sql[0].is_open || !ctx->sql[0].db) return BM_ERR_SQLITE;

    sqlite3_stmt *bad = NULL;
    int rc = sqlite3_prepare_v2(
        ctx->sql[0].db,
        "SELECT * FROM nonexistent_w2_table",
        -1,
        &bad,
        NULL
    );
    if (bad) {
        sqlite3_finalize(bad);
    }
    return (rc != SQLITE_OK) ? BM_ERR_SQLITE : BM_ERR_NONE;
}

uint64_t bm_codecs_xml_fallback_mix(
    uint64_t raw_ctx,
    const uint8_t *data,
    size_t len,
    uint32_t acc
) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || !data || len == 0u || len > (size_t)0x7FFFFFFFu) {
        return bm_pack(BM_ERR_XML, acc);
    }
    if (!bm_ensure_libxml(ctx)) {
        return bm_pack(BM_ERR_XML, acc);
    }

    int opts = XML_PARSE_NONET | XML_PARSE_NOWARNING | XML_PARSE_NOBLANKS | XML_PARSE_NOERROR;
    xmlDocPtr doc = ctx->p_xmlCtxtReadMemory(
        ctx->xml_ctxt,
        (const char *)data,
        (int)len,
        "",
        "utf-8",
        opts
    );
    if (!doc) {
        return bm_pack(BM_ERR_XML, acc);
    }

    xmlNodePtr root = ctx->p_xmlDocGetRootElement(doc);
    if (!root || !root->name) {
        ctx->p_xmlFreeDoc(doc);
        return bm_pack(BM_ERR_XML, acc);
    }

    uint32_t rhash = bm_hash_cstr32(BM_FNV32_OFFSET, (const char *)root->name);
    uint64_t elems = 0u;
    uint64_t attrs = 0u;
    uint64_t text_bytes = 0u;

    /* O(1)-space parent-pointer iterative traversal (zero recursion, zero alloc). */
    xmlNodePtr cur = root;
    while (cur) {
        if (cur->type == XML_ELEMENT_NODE) {
            elems++;
            for (xmlAttrPtr a = cur->properties; a != NULL; a = a->next) {
                attrs++;
            }
            if (cur->children) {
                cur = cur->children;
                continue;
            }
        } else if ((cur->type == XML_TEXT_NODE || cur->type == XML_CDATA_SECTION_NODE) && cur->content) {
            text_bytes += (uint64_t)strlen((const char *)cur->content);
        }

        while (cur && cur != root && !cur->next) {
            cur = cur->parent;
        }
        if (!cur || cur == root) {
            break;
        }
        cur = cur->next;
    }

    ctx->p_xmlFreeDoc(doc);

    uint32_t h = bm_mix32(acc, rhash);
    h = bm_mix32(h, (uint32_t)elems);
    h = bm_mix32(h, (uint32_t)attrs);
    h = bm_mix32(h, (uint32_t)text_bytes);
    return bm_pack(BM_ERR_NONE, h);
}

uint64_t bm_codecs_treesit_parse_c_mix(
    uint64_t raw_ctx,
    const uint8_t *src,
    size_t len,
    uint32_t acc
) {
    BmCodecCtx *ctx = (BmCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || !ctx->ts_parser || len > (size_t)0xFFFFFFFFu) {
        return bm_pack(BM_ERR_TREESIT, acc);
    }

    const char *sptr = (src && len > 0u) ? (const char *)src : "";
    TSTree *tree = ts_parser_parse_string(ctx->ts_parser, NULL, sptr, (uint32_t)len);
    if (!tree) {
        return bm_pack(BM_ERR_TREESIT, acc);
    }

    TSNode root = ts_tree_root_node(tree);
    uint32_t cc = ts_node_child_count(root);
    uint32_t ncc = ts_node_named_child_count(root);
    uint32_t thash = BM_FNV32_OFFSET;

    if (ncc > 0u) {
        TSNode nc0 = ts_node_named_child(root, 0u);
        if (!ts_node_is_null(nc0)) {
            const char *ty = ts_node_type(nc0);
            if (ty) {
                thash = bm_hash_cstr32(BM_FNV32_OFFSET, ty);
            }
        }
    }

    ts_tree_delete(tree);

    uint32_t h = bm_mix32(acc, cc);
    h = bm_mix32(h, ncc);
    h = bm_mix32(h, thash);
    return bm_pack(BM_ERR_NONE, h);
}
