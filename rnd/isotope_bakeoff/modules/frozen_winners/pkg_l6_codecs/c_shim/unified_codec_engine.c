// Charter C (alternative_paradigm — Pivoted Unified Arena-Backed C11 Native Codec Engine):
// All 6 GNU Emacs 32 native data codec families unified inside a single stateful C11 engine:
//   1. JSON: SWAR 64-bit single-pass RFC 8259 scanner + fast-LUT canonical roundtrip serializer
//   2. Zlib: Persistent z_stream (zlib-ng SIMD, inflateReset) + reusable arena buffer + L1 FNV-1a
//   3. SQLite3: Single-transaction (BEGIN-held) NOMUTEX + SQLITE_PREPARE_PERSISTENT + SQLITE_STATIC
//   4. XML: 256B-LUT + SWAR 8-byte Zero-DOM streaming scanner + lazy-dlopen libxml2 fallback
//   5. Crypto: Self-contained unrolled C11 FIPS 180-4 SHA-256 & SHA-512 (zero libgnutls link)
//   6. Tree-Sitter-C: Lazy-dlopen libtree-sitter-c.so + persistent TSParser*
// Links ONLY libz, libsqlite3, libtree-sitter (zero eager libxml2/ICU/libstdc++/libgnutls).

#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <dlfcn.h>

#include <zlib.h>
#include <sqlite3.h>
#include <tree_sitter/api.h>
#include <libxml/parser.h>
#include <libxml/tree.h>

#define UC_FNV32_OFFSET 2166136261u
#define UC_FNV32_PRIME  16777619u

#define UC_ERR_NONE     0u
#define UC_ERR_JSON     20u
#define UC_ERR_SQLITE   21u
#define UC_ERR_ZLIB     22u
#define UC_ERR_CRYPTO   23u
#define UC_ERR_XML      24u
#define UC_ERR_TREESIT  25u

#define UC_DB_SLOTS     4
#define UC_ZBUF_INIT    16384u
#define UC_ZBUF_MAX     (256u * 1024u * 1024u)
#define UC_JSON_DEPTH   512
#define UC_XML_DEPTH    64
#define UC_XML_ATTRS    8

// Size-class freelist pool for Tree-Sitter (buckets 16..4096B, 16B-aligned headers).
#define TS_POOL_MAGIC   0x54535031u
#define TS_POOL_BUCKETS 9
#define TS_CHUNK_SIZE   65536u

typedef struct TsPoolHdr {
    struct TsPoolHdr *next;
    uint32_t magic;
    uint32_t bucket;
} TsPoolHdr;

typedef struct TsChunk {
    struct TsChunk *next;
    size_t used;
    uint8_t data[TS_CHUNK_SIZE];
} TsChunk;

static TsPoolHdr *g_ts_fl[TS_POOL_BUCKETS];
static TsChunk *g_ts_chunks = NULL;
static int g_ts_alloc_installed = 0;
static uint32_t g_ts_active_ctx = 0u; /* Single-threaded Emacs main-thread contract */

static void ts_pool_release_all(void) {
    TsChunk *c = g_ts_chunks;
    while (c) {
        TsChunk *nxt = c->next;
        free(c);
        c = nxt;
    }
    g_ts_chunks = NULL;
    memset(g_ts_fl, 0, sizeof(g_ts_fl));
    if (g_ts_alloc_installed) {
        ts_set_allocator(malloc, calloc, realloc, free);
        g_ts_alloc_installed = 0;
    }
}

static inline uint32_t ts_bucket_for(size_t sz) {
    if (sz <= 16u) return 0u;
    if (sz <= 32u) return 1u;
    if (sz <= 64u) return 2u;
    if (sz <= 128u) return 3u;
    if (sz <= 256u) return 4u;
    if (sz <= 512u) return 5u;
    if (sz <= 1024u) return 6u;
    if (sz <= 2048u) return 7u;
    return 8u;
}

static void *ts_pool_malloc(size_t sz) {
    if (sz == 0u) sz = 1u;
    if (sz > SIZE_MAX - sizeof(TsPoolHdr)) return NULL;
    if (sz > 4096u) {
        TsPoolHdr *h = (TsPoolHdr *)malloc(sizeof(TsPoolHdr) + sz);
        if (!h) return NULL;
        h->next = NULL;
        h->magic = 0u;
        h->bucket = 0u;
        return (void *)(h + 1);
    }
    uint32_t b = ts_bucket_for(sz);
    TsPoolHdr *h = g_ts_fl[b];
    if (h) {
        g_ts_fl[b] = h->next;
        return (void *)(h + 1);
    }
    size_t stride = sizeof(TsPoolHdr) + ((size_t)16u << b);
    if (!g_ts_chunks || g_ts_chunks->used + stride > TS_CHUNK_SIZE) {
        TsChunk *c = (TsChunk *)malloc(sizeof(TsChunk));
        if (!c) return NULL;
        c->next = g_ts_chunks;
        c->used = 0u;
        g_ts_chunks = c;
    }
    h = (TsPoolHdr *)(g_ts_chunks->data + g_ts_chunks->used);
    g_ts_chunks->used += stride;
    h->next = NULL;
    h->magic = TS_POOL_MAGIC;
    h->bucket = b;
    return (void *)(h + 1);
}

static void *ts_pool_calloc(size_t nmemb, size_t sz) {
    if (nmemb && sz > SIZE_MAX / nmemb) return NULL;
    size_t total = nmemb * sz;
    void *p = ts_pool_malloc(total);
    if (p && total) memset(p, 0, total);
    return p;
}

static void ts_pool_free(void *p) {
    if (!p) return;
    TsPoolHdr *h = ((TsPoolHdr *)p) - 1;
    if (h->magic == TS_POOL_MAGIC) {
        uint32_t b = h->bucket;
        h->next = g_ts_fl[b];
        g_ts_fl[b] = h;
        return;
    }
    free(h);
}

static void *ts_pool_realloc(void *p, size_t new_sz) {
    if (!p) return ts_pool_malloc(new_sz);
    if (new_sz == 0u) {
        ts_pool_free(p);
        return NULL;
    }
    TsPoolHdr *h = ((TsPoolHdr *)p) - 1;
    if (h->magic == TS_POOL_MAGIC) {
        size_t cap = (size_t)16u << h->bucket;
        if (new_sz <= cap) return p;
        void *np = ts_pool_malloc(new_sz);
        if (!np) return NULL;
        memcpy(np, p, cap);
        ts_pool_free(p);
        return np;
    }
    if (new_sz > SIZE_MAX - sizeof(TsPoolHdr)) return NULL;
    TsPoolHdr *nh = (TsPoolHdr *)realloc(h, sizeof(TsPoolHdr) + new_sz);
    if (!nh) return NULL;
    nh->magic = 0u;
    return (void *)(nh + 1);
}

static inline uint32_t uc_mix32(uint32_t h, uint32_t v) {
    return (h ^ v) * UC_FNV32_PRIME;
}

static inline uint32_t uc_hash_bytes32(uint32_t init, const uint8_t *bs, size_t len) {
    uint32_t h = init;
    for (size_t i = 0; i < len; i++) {
        h = (h ^ (uint32_t)bs[i]) * UC_FNV32_PRIME;
    }
    return h;
}

static inline uint64_t uc_pack(uint32_t err, uint32_t acc) {
    return ((uint64_t)err << 32) | (uint64_t)acc;
}

static inline uint32_t uc_be32(const uint8_t *p) {
    uint32_t v;
    memcpy(&v, p, 4);
    return __builtin_bswap32(v);
}

static inline uint64_t uc_be64(const uint8_t *p) {
    uint64_t v;
    memcpy(&v, p, 8);
    return __builtin_bswap64(v);
}

// Flat 32-byte @repr(C) output struct matching Blood JsonParseOut layout identically.
typedef struct {
    uint32_t err;
    uint32_t new_acc;
    uint64_t name_off;
    uint64_t name_len;
    uint32_t in_scratch;
    uint32_t has_name;
} UcJsonParseOut;

typedef struct {
    uint8_t *data;
    size_t len;
    size_t cap;
} UcBuf;

static int ucbuf_reserve(UcBuf *b, size_t add) {
    if (b->len + add <= b->cap) {
        return 1;
    }
    size_t ncap = b->cap ? b->cap * 2u : 256u;
    while (ncap < b->len + add) {
        if (ncap > (SIZE_MAX / 2u)) {
            return 0;
        }
        ncap *= 2u;
    }
    uint8_t *nd = (uint8_t *)realloc(b->data, ncap);
    if (!nd) {
        return 0;
    }
    b->data = nd;
    b->cap = ncap;
    return 1;
}

static inline int ucbuf_push(UcBuf *b, uint8_t c) {
    if (b->len >= b->cap && !ucbuf_reserve(b, 1u)) {
        return 0;
    }
    b->data[b->len++] = c;
    return 1;
}

static inline int ucbuf_push_bytes(UcBuf *b, const void *src, size_t n) {
    if (n == 0) {
        return 1;
    }
    if (b->len + n > b->cap && !ucbuf_reserve(b, n)) {
        return 0;
    }
    memcpy(b->data + b->len, src, n);
    b->len += n;
    return 1;
}

typedef struct {
    sqlite3 *db;
    sqlite3_stmt *stmt_upsert;
    sqlite3_stmt *stmt_q0;
    sqlite3_stmt *stmt_q1;
} SqliteSlot;

typedef const TSLanguage *(*ts_lang_c_fn)(void);
typedef xmlParserCtxtPtr (*xml_new_ctxt_fn)(void);
typedef xmlDocPtr (*xml_ctxt_read_mem_fn)(xmlParserCtxtPtr, const char *, int, const char *, const char *, int);
typedef xmlNodePtr (*xml_doc_root_fn)(const xmlDoc *);
typedef void (*xml_free_doc_fn)(xmlDocPtr);
typedef void (*xml_free_ctxt_fn)(xmlParserCtxtPtr);

typedef struct {
    // Reusable JSON arena buffers (isolated name vs key vs serializer out).
    UcBuf json_name;
    UcBuf json_key;
    UcBuf json_out;

    // Persistent RFC 1950/1952 zlib inflate engine + growable output slab.
    z_stream zstrm;
    int zstrm_ready;
    uint8_t *zbuf;
    size_t zcap;

    // 4 persistent BEGIN-transaction NOMUTEX SQLite3 slots.
    SqliteSlot dbs[UC_DB_SLOTS];

    // Persistent Tree-Sitter-C parser (lazy-loaded once).
    void *ts_dl;
    TSParser *ts_parser;
    int ts_init_tried;

    // Lazy-loaded libxml2 fallback (zero RSS/startup unless exotic XML arrives).
    void *xml_dl;
    xmlParserCtxtPtr xml_ctxt;
    xml_new_ctxt_fn fn_xmlNewParserCtxt;
    xml_ctxt_read_mem_fn fn_xmlCtxtReadMemory;
    xml_doc_root_fn fn_xmlDocGetRootElement;
    xml_free_doc_fn fn_xmlFreeDoc;
    xml_free_ctxt_fn fn_xmlFreeParserCtxt;
    int xml_init_tried;
} UnifiedCodecCtx;

static void sqlite_slot_close_internal(SqliteSlot *s) {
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
    if (s->db) {
        sqlite3_close(s->db);
        s->db = NULL;
    }
}

uint64_t c_uc_ctx_new(void) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)calloc(1, sizeof(UnifiedCodecCtx));
    if (!ctx) {
        return 0;
    }
    (void)ucbuf_reserve(&ctx->json_name, 256u);
    (void)ucbuf_reserve(&ctx->json_key, 64u);
    (void)ucbuf_reserve(&ctx->json_out, 1024u);
    ctx->zbuf = (uint8_t *)malloc(UC_ZBUF_INIT);
    if (ctx->zbuf) {
        ctx->zcap = UC_ZBUF_INIT;
    }
    memset(&ctx->zstrm, 0, sizeof(ctx->zstrm));
    if (inflateInit2(&ctx->zstrm, MAX_WBITS + 32) == Z_OK) {
        ctx->zstrm_ready = 1;
    }
    return (uint64_t)(uintptr_t)ctx;
}

void c_uc_ctx_destroy(uint64_t raw_ctx) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx) {
        return;
    }
    for (int i = 0; i < UC_DB_SLOTS; i++) {
        sqlite_slot_close_internal(&ctx->dbs[i]);
    }
    if (ctx->zstrm_ready) {
        inflateEnd(&ctx->zstrm);
        ctx->zstrm_ready = 0;
    }
    free(ctx->zbuf);
    free(ctx->json_name.data);
    free(ctx->json_key.data);
    free(ctx->json_out.data);
    if (ctx->ts_parser) {
        ts_parser_delete(ctx->ts_parser);
        ctx->ts_parser = NULL;
        if (g_ts_active_ctx > 0u) {
            g_ts_active_ctx--;
            if (g_ts_active_ctx == 0u) {
                ts_pool_release_all();
            }
        }
    }
    if (ctx->ts_dl) {
        dlclose(ctx->ts_dl);
        ctx->ts_dl = NULL;
    }
    if (ctx->xml_ctxt && ctx->fn_xmlFreeParserCtxt) {
        ctx->fn_xmlFreeParserCtxt(ctx->xml_ctxt);
        ctx->xml_ctxt = NULL;
    }
    if (ctx->xml_dl) {
        dlclose(ctx->xml_dl);
        ctx->xml_dl = NULL;
    }
    free(ctx);
}

// ============================================================================
// PILLAR 1: SWAR 64-bit Single-Pass RFC 8259 JSON Parser & Canonical Serializer
// ============================================================================

static inline int swar_json_has_special(uint64_t w) {
    const uint64_t hi = 0x8080808080808080ULL;
    const uint64_t lo = 0x0101010101010101ULL;
    if (w & hi) {
        return 1;
    }
    uint64_t ctrl = (w - 0x2020202020202020ULL) & hi;
    uint64_t xq = w ^ (lo * 0x22u);
    uint64_t quote = (xq - lo) & ~xq & hi;
    uint64_t xb = w ^ (lo * 0x5Cu);
    uint64_t bslash = (xb - lo) & ~xb & hi;
    return (ctrl | quote | bslash) != 0;
}

static inline const uint8_t *json_skip_ws(const uint8_t *p, const uint8_t *end) {
    while (p < end && (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r')) {
        p++;
    }
    return p;
}

static inline uint32_t hex_nib(uint8_t b) {
    if (b >= '0' && b <= '9') return (uint32_t)(b - '0');
    if (b >= 'A' && b <= 'F') return (uint32_t)(b - 'A' + 10);
    if (b >= 'a' && b <= 'f') return (uint32_t)(b - 'a' + 10);
    return 16u;
}

static inline uint32_t json_parse_hex4(const uint8_t *p, const uint8_t *end) {
    if (p + 4 > end) return 0x10000u;
    uint32_t h0 = hex_nib(p[0]), h1 = hex_nib(p[1]), h2 = hex_nib(p[2]), h3 = hex_nib(p[3]);
    if ((h0 | h1 | h2 | h3) >= 16u) return 0x10000u;
    return (h0 << 12) | (h1 << 8) | (h2 << 4) | h3;
}

static const uint8_t *uc_validate_utf8_step(const uint8_t *p, const uint8_t *end) {
    uint8_t c0 = *p;
    if (c0 <= 0xC1u) return NULL;
    if (c0 <= 0xDFu) {
        if (p + 2 > end || (p[1] & 0xC0u) != 0x80u) return NULL;
        return p + 2;
    }
    if (c0 <= 0xEFu) {
        if (p + 3 > end || (p[1] & 0xC0u) != 0x80u || (p[2] & 0xC0u) != 0x80u) return NULL;
        uint32_t v = ((uint32_t)(c0 & 0x0Fu) << 12) | ((uint32_t)(p[1] & 0x3Fu) << 6) | (uint32_t)(p[2] & 0x3Fu);
        if (v < 0x800u || (v >= 0xD800u && v <= 0xDFFFu)) return NULL;
        return p + 3;
    }
    if (c0 <= 0xF4u) {
        if (p + 4 > end || (p[1] & 0xC0u) != 0x80u || (p[2] & 0xC0u) != 0x80u || (p[3] & 0xC0u) != 0x80u) return NULL;
        uint32_t v = ((uint32_t)(c0 & 0x07u) << 18) | ((uint32_t)(p[1] & 0x3Fu) << 12)
                   | ((uint32_t)(p[2] & 0x3Fu) << 6) | (uint32_t)(p[3] & 0x3Fu);
        if (v < 0x10000u || v > 0x10FFFFu) return NULL;
        return p + 4;
    }
    return NULL;
}

static int ucbuf_push_utf8(UcBuf *b, uint32_t cp) {
    if (cp < 0x80u) {
        return ucbuf_push(b, (uint8_t)cp);
    }
    if (cp < 0x800u) {
        uint8_t tmp[2] = { (uint8_t)(0xC0u | (cp >> 6)), (uint8_t)(0x80u | (cp & 0x3Fu)) };
        return ucbuf_push_bytes(b, tmp, 2);
    }
    if (cp < 0x10000u) {
        uint8_t tmp[3] = {
            (uint8_t)(0xE0u | (cp >> 12)),
            (uint8_t)(0x80u | ((cp >> 6) & 0x3Fu)),
            (uint8_t)(0x80u | (cp & 0x3Fu))
        };
        return ucbuf_push_bytes(b, tmp, 3);
    }
    uint8_t tmp[4] = {
        (uint8_t)(0xF0u | (cp >> 18)),
        (uint8_t)(0x80u | ((cp >> 12) & 0x3Fu)),
        (uint8_t)(0x80u | ((cp >> 6) & 0x3Fu)),
        (uint8_t)(0x80u | (cp & 0x3Fu))
    };
    return ucbuf_push_bytes(b, tmp, 4);
}

static const uint8_t *json_scan_string(
    const uint8_t *p,
    const uint8_t *end,
    UcBuf *out,
    const uint8_t **raw_start_out,
    size_t *len_out,
    int *in_scratch_out
) {
    if (p >= end || *p != '"') {
        return NULL;
    }
    const uint8_t *start = p + 1;
    p = start;

    // SWAR 8-byte fast path for plain ASCII strings.
    while (p + 8 <= end) {
        uint64_t w;
        memcpy(&w, p, 8);
        if (swar_json_has_special(w)) {
            break;
        }
        p += 8;
    }
    while (p < end) {
        uint8_t b = *p;
        if (b == '"') {
            if (raw_start_out) *raw_start_out = start;
            if (len_out) *len_out = (size_t)(p - start);
            if (in_scratch_out) *in_scratch_out = 0;
            return p + 1;
        }
        if (b >= 0x20u && b < 0x80u && b != '\\') {
            p++;
            continue;
        }
        break;
    }
    if (p >= end) {
        return NULL;
    }

    // Slow path: escapes or non-ASCII UTF-8.
    if (out) {
        out->len = 0;
        if (p > start && !ucbuf_push_bytes(out, start, (size_t)(p - start))) {
            return NULL;
        }
    }
    while (p < end) {
        uint8_t b = *p;
        if (b == '"') {
            if (out) {
                if (raw_start_out) *raw_start_out = out->data;
                if (len_out) *len_out = out->len;
                if (in_scratch_out) *in_scratch_out = 1;
            }
            return p + 1;
        }
        if (b >= 0x20u && b < 0x80u && b != '\\') {
            if (out && !ucbuf_push(out, b)) return NULL;
            p++;
        } else if (b == '\\') {
            p++;
            if (p >= end) return NULL;
            uint8_t e = *p++;
            uint8_t ch;
            switch (e) {
                case '"':  ch = '"'; break;
                case '\\': ch = '\\'; break;
                case '/':  ch = '/'; break;
                case 'b':  ch = '\b'; break;
                case 'f':  ch = '\f'; break;
                case 'n':  ch = '\n'; break;
                case 'r':  ch = '\r'; break;
                case 't':  ch = '\t'; break;
                case 'u': {
                    uint32_t u1 = json_parse_hex4(p, end);
                    if (u1 >= 0x10000u) return NULL;
                    p += 4;
                    uint32_t cp = u1;
                    if (u1 >= 0xD800u && u1 < 0xDC00u) {
                        if (p + 6 > end || p[0] != '\\' || p[1] != 'u') return NULL;
                        uint32_t u2 = json_parse_hex4(p + 2, end);
                        if (u2 < 0xDC00u || u2 >= 0xE000u) return NULL;
                        p += 6;
                        cp = 0x10000u + (((u1 - 0xD800u) << 10) | (u2 - 0xDC00u));
                    } else if (u1 >= 0xDC00u && u1 < 0xE000u) {
                        return NULL;
                    }
                    if (out && !ucbuf_push_utf8(out, cp)) return NULL;
                    continue;
                }
                default:
                    return NULL;
            }
            if (out && !ucbuf_push(out, ch)) return NULL;
        } else if (b >= 0x80u) {
            const uint8_t *np = uc_validate_utf8_step(p, end);
            if (!np) return NULL;
            if (out && !ucbuf_push_bytes(out, p, (size_t)(np - p))) return NULL;
            p = np;
        } else {
            return NULL;
        }
    }
    return NULL;
}

static inline int json_is_tok_char(uint8_t c) {
    return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-';
}

static const uint8_t *json_parse_number(const uint8_t *p, const uint8_t *end, int64_t *val_out) {
    if (p >= end) return NULL;
    int neg = 0;
    if (*p == '-') {
        neg = 1;
        p++;
    }
    if (p >= end || *p < '0' || *p > '9') return NULL;
    uint64_t mag = (uint64_t)(*p - '0');
    uint8_t d0 = *p++;
    if (d0 == '0') {
        if (p < end && *p >= '0' && *p <= '9') return NULL;
    } else {
        while (p < end && *p >= '0' && *p <= '9') {
            mag = mag * 10ULL + (uint64_t)(*p - '0');
            p++;
        }
    }
    int is_float = 0;
    if (p < end && *p == '.') {
        is_float = 1;
        p++;
        if (p >= end || *p < '0' || *p > '9') return NULL;
        while (p < end && *p >= '0' && *p <= '9') p++;
    }
    int64_t exp_val = 0;
    int exp_neg = 0;
    if (p < end && (*p == 'e' || *p == 'E')) {
        p++;
        if (p < end && (*p == '+' || *p == '-')) {
            exp_neg = (*p == '-');
            p++;
        }
        if (p >= end || *p < '0' || *p > '9') return NULL;
        while (p < end && *p >= '0' && *p <= '9') {
            if (exp_val < 1000) exp_val = exp_val * 10 + (int64_t)(*p - '0');
            p++;
        }
        if (!is_float && !exp_neg && exp_val > 0 && exp_val <= 18) {
            for (int64_t ei = 0; ei < exp_val; ei++) {
                if (mag > UINT64_MAX / 10ULL) break;
                mag *= 10ULL;
            }
        }
    }
    if (val_out) {
        *val_out = neg ? (int64_t)(0ULL - mag) : (int64_t)mag;
    }
    return p;
}

static const uint8_t *json_skip_value(const uint8_t *p, const uint8_t *end, int depth);

static const uint8_t *json_parse_array(const uint8_t *p, const uint8_t *end, int depth, uint64_t *count_out) {
    if (p >= end || *p != '[' || depth > UC_JSON_DEPTH) return NULL;
    p = json_skip_ws(p + 1, end);
    if (p < end && *p == ']') {
        if (count_out) *count_out = 0;
        return p + 1;
    }
    uint64_t cnt = 0;
    for (;;) {
        p = json_skip_value(p, end, depth + 1);
        if (!p) return NULL;
        cnt++;
        p = json_skip_ws(p, end);
        if (p >= end) return NULL;
        if (*p == ']') {
            if (count_out) *count_out = cnt;
            return p + 1;
        }
        if (*p != ',') return NULL;
        p = json_skip_ws(p + 1, end);
    }
}

static const uint8_t *json_skip_value(const uint8_t *p, const uint8_t *end, int depth) {
    p = json_skip_ws(p, end);
    if (p >= end || depth > UC_JSON_DEPTH) return NULL;
    uint8_t b = *p;
    if (b == '"') return json_scan_string(p, end, NULL, NULL, NULL, NULL);
    if ((b >= '0' && b <= '9') || b == '-') return json_parse_number(p, end, NULL);
    if (b == 't') {
        if (p + 4 <= end && memcmp(p, "true", 4) == 0 && (p + 4 == end || !json_is_tok_char(p[4]))) return p + 4;
        return NULL;
    }
    if (b == 'f') {
        if (p + 5 <= end && memcmp(p, "false", 5) == 0 && (p + 5 == end || !json_is_tok_char(p[5]))) return p + 5;
        return NULL;
    }
    if (b == 'n') {
        if (p + 4 <= end && memcmp(p, "null", 4) == 0 && (p + 4 == end || !json_is_tok_char(p[4]))) return p + 4;
        return NULL;
    }
    if (b == '[') return json_parse_array(p, end, depth + 1, NULL);
    if (b == '{') {
        p = json_skip_ws(p + 1, end);
        if (p < end && *p == '}') return p + 1;
        for (;;) {
            if (p >= end || *p != '"') return NULL;
            p = json_scan_string(p, end, NULL, NULL, NULL, NULL);
            if (!p) return NULL;
            p = json_skip_ws(p, end);
            if (p >= end || *p != ':') return NULL;
            p = json_skip_value(p + 1, end, depth + 1);
            if (!p) return NULL;
            p = json_skip_ws(p, end);
            if (p >= end) return NULL;
            if (*p == '}') return p + 1;
            if (*p != ',') return NULL;
            p = json_skip_ws(p + 1, end);
        }
    }
    return NULL;
}

typedef struct {
    int ok;
    int64_t id_val;
    uint64_t name_off;
    uint64_t name_len;
    int name_in_scratch;
    int has_name;
    uint64_t vals_len;
    int ok_val;
} UcJsonObj;

static int uc_json_parse_object(UnifiedCodecCtx *ctx, const uint8_t *raw, size_t len, UcJsonObj *o) {
    memset(o, 0, sizeof(*o));
    const uint8_t *end = raw + len;
    const uint8_t *p = json_skip_ws(raw, end);
    if (p >= end || *p != '{') return 0;
    p = json_skip_ws(p + 1, end);
    if (p >= end) return 0;
    if (*p == '}') {
        p = json_skip_ws(p + 1, end);
        o->ok = (p == end);
        return o->ok;
    }
    for (;;) {
        if (p >= end || *p != '"') return 0;
        const uint8_t *kptr = NULL;
        size_t klen = 0;
        int kin_s = 0;
        p = json_scan_string(p, end, &ctx->json_key, &kptr, &klen, &kin_s);
        if (!p) return 0;
        int kind = 0;
        if (klen == 2) {
            if (kptr[0] == 'i' && kptr[1] == 'd') kind = 1;
            else if (kptr[0] == 'o' && kptr[1] == 'k') kind = 4;
        } else if (klen == 4) {
            if (memcmp(kptr, "name", 4) == 0) kind = 2;
            else if (memcmp(kptr, "vals", 4) == 0) kind = 3;
        }

        p = json_skip_ws(p, end);
        if (p >= end || *p != ':') return 0;
        p = json_skip_ws(p + 1, end);
        if (p >= end) return 0;

        if (kind == 1) {
            int64_t iv = 0;
            const uint8_t *np = json_parse_number(p, end, &iv);
            if (np) {
                o->id_val = iv;
                p = np;
            } else {
                p = json_skip_value(p, end, 1);
                if (!p) return 0;
            }
        } else if (kind == 2) {
            if (*p == '"') {
                const uint8_t *nptr = NULL;
                size_t nlen = 0;
                int nin_s = 0;
                p = json_scan_string(p, end, &ctx->json_name, &nptr, &nlen, &nin_s);
                if (!p) return 0;
                o->has_name = 1;
                o->name_in_scratch = nin_s;
                o->name_off = nin_s ? 0ULL : (uint64_t)(nptr - raw);
                o->name_len = (uint64_t)nlen;
            } else {
                o->has_name = 0;
                o->name_len = 0;
                p = json_skip_value(p, end, 1);
                if (!p) return 0;
            }
        } else if (kind == 3) {
            if (*p == '[') {
                uint64_t vc = 0;
                p = json_parse_array(p, end, 1, &vc);
                if (!p) return 0;
                o->vals_len = vc;
            } else {
                p = json_skip_value(p, end, 1);
                if (!p) return 0;
            }
        } else if (kind == 4) {
            if (*p == 't' && p + 4 <= end && memcmp(p, "true", 4) == 0 && (p + 4 == end || !json_is_tok_char(p[4]))) {
                o->ok_val = 1;
                p += 4;
            } else if (*p == 'f' && p + 5 <= end && memcmp(p, "false", 5) == 0 && (p + 5 == end || !json_is_tok_char(p[5]))) {
                o->ok_val = 0;
                p += 5;
            } else {
                p = json_skip_value(p, end, 1);
                if (!p) return 0;
                o->ok_val = 0;
            }
        } else {
            p = json_skip_value(p, end, 1);
            if (!p) return 0;
        }

        p = json_skip_ws(p, end);
        if (p >= end) return 0;
        if (*p == '}') {
            p = json_skip_ws(p + 1, end);
            o->ok = (p == end);
            return o->ok;
        }
        if (*p != ',') return 0;
        p = json_skip_ws(p + 1, end);
    }
}

void c_uc_json_parse_mix(
    uint64_t raw_ctx,
    const uint8_t *raw,
    size_t len,
    uint32_t acc,
    UcJsonParseOut *out
) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    out->err = UC_ERR_JSON;
    out->new_acc = acc;
    out->name_off = 0;
    out->name_len = 0;
    out->in_scratch = 0;
    out->has_name = 0;
    if (!ctx || (!raw && len > 0)) {
        return;
    }
    UcJsonObj o;
    const uint8_t *safe = len ? raw : (const uint8_t *)"";
    if (!uc_json_parse_object(ctx, safe, len, &o)) {
        return;
    }
    uint32_t h = uc_mix32(acc, (uint32_t)o.id_val);
    h = uc_mix32(h, (uint32_t)o.name_len);
    h = uc_mix32(h, (uint32_t)o.vals_len);
    h = uc_mix32(h, o.ok_val ? 1u : 0u);
    out->err = UC_ERR_NONE;
    out->new_acc = h;
    out->name_off = o.name_off;
    out->name_len = o.name_len;
    out->in_scratch = (uint32_t)o.name_in_scratch;
    out->has_name = (uint32_t)o.has_name;
}

void c_uc_copy_json_name(uint64_t raw_ctx, uint8_t *dst, size_t dst_len) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || !dst || dst_len == 0) return;
    size_t n = ctx->json_name.len < dst_len ? ctx->json_name.len : dst_len;
    if (n > 0) {
        memcpy(dst, ctx->json_name.data, n);
    }
}

static const char DIGITS2[201] =
    "0001020304050607080910111213141516171819"
    "2021222324252627282930313233343536373839"
    "4041424344454647484950515253545556575859"
    "6061626364656667686970717273747576777879"
    "8081828384858687888990919293949596979899";

static int ucbuf_push_u64(UcBuf *b, uint64_t v) {
    char tmp[24];
    char *p = tmp + 24;
    while (v >= 100ULL) {
        uint64_t q = v / 100ULL;
        uint32_t r = (uint32_t)(v - q * 100ULL) * 2u;
        p -= 2;
        p[0] = DIGITS2[r];
        p[1] = DIGITS2[r + 1u];
        v = q;
    }
    if (v >= 10ULL) {
        uint32_t r = (uint32_t)v * 2u;
        p -= 2;
        p[0] = DIGITS2[r];
        p[1] = DIGITS2[r + 1u];
    } else {
        *(--p) = (char)('0' + v);
    }
    return ucbuf_push_bytes(b, p, (size_t)(tmp + 24 - p));
}

static int ucbuf_push_i64(UcBuf *b, int64_t v) {
    if (v < 0) {
        if (!ucbuf_push(b, '-')) return 0;
        return ucbuf_push_u64(b, 0ULL - (uint64_t)v);
    }
    return ucbuf_push_u64(b, (uint64_t)v);
}

static int ucbuf_push_json_escaped(UcBuf *b, const uint8_t *s, size_t len) {
    static const char HEX[16] = "0123456789ABCDEF";
    if (!ucbuf_push(b, '"')) return 0;
    const uint8_t *p = s;
    const uint8_t *end = s + len;
    while (p < end) {
        const uint8_t *run = p;
        while (p + 8 <= end) {
            uint64_t w;
            memcpy(&w, p, 8);
            if (swar_json_has_special(w)) break;
            p += 8;
        }
        while (p < end && *p >= 0x20u && *p != '"' && *p != '\\') {
            p++;
        }
        if (p > run && !ucbuf_push_bytes(b, run, (size_t)(p - run))) return 0;
        if (p < end) {
            uint8_t c = *p++;
            if (!ucbuf_push(b, '\\')) return 0;
            switch (c) {
                case '"':  if (!ucbuf_push(b, '"'))  return 0; break;
                case '\\': if (!ucbuf_push(b, '\\')) return 0; break;
                case '\b': if (!ucbuf_push(b, 'b'))  return 0; break;
                case '\t': if (!ucbuf_push(b, 't'))  return 0; break;
                case '\n': if (!ucbuf_push(b, 'n'))  return 0; break;
                case '\f': if (!ucbuf_push(b, 'f'))  return 0; break;
                case '\r': if (!ucbuf_push(b, 'r'))  return 0; break;
                default: {
                    uint8_t uesc[5] = { 'u', '0', '0', (uint8_t)HEX[c >> 4], (uint8_t)HEX[c & 0xFu] };
                    if (!ucbuf_push_bytes(b, uesc, 5)) return 0;
                    break;
                }
            }
        }
    }
    return ucbuf_push(b, '"');
}

uint64_t c_uc_json_roundtrip_mix(
    uint64_t raw_ctx,
    int64_t id_val,
    uint64_t vals_count,
    const uint8_t *name,
    size_t name_len,
    uint32_t acc
) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx) return uc_pack(UC_ERR_JSON, acc);
    UcBuf *out = &ctx->json_out;
    out->len = 0;
    const uint8_t *safe_name = (name_len > 0 && name != NULL) ? name : (const uint8_t *)"";

    if (!ucbuf_push_bytes(out, "{\"id\":", 6) ||
        !ucbuf_push_i64(out, id_val) ||
        !ucbuf_push_bytes(out, ",\"name\":", 8) ||
        !ucbuf_push_json_escaped(out, safe_name, name_len) ||
        !ucbuf_push_bytes(out, ",\"vals\":[", 9)) {
        return uc_pack(UC_ERR_JSON, acc);
    }
    for (uint64_t k = 1; k <= vals_count; k++) {
        if (k > 1 && !ucbuf_push(out, ',')) return uc_pack(UC_ERR_JSON, acc);
        if (!ucbuf_push_u64(out, k)) return uc_pack(UC_ERR_JSON, acc);
    }
    if (!ucbuf_push_bytes(out, "],\"ok\":true}", 12)) {
        return uc_pack(UC_ERR_JSON, acc);
    }

    UcJsonObj parsed;
    if (!uc_json_parse_object(ctx, out->data, out->len, &parsed)) {
        return uc_pack(UC_ERR_JSON, acc);
    }
    uint32_t h = uc_mix32(acc, (uint32_t)out->len);
    h = uc_mix32(h, (uint32_t)parsed.id_val);
    h = uc_mix32(h, (uint32_t)parsed.vals_len);
    return uc_pack(UC_ERR_NONE, h);
}

uint32_t c_uc_json_validate(const uint8_t *raw, size_t len) {
    if (!raw && len > 0) return UC_ERR_JSON;
    const uint8_t *safe = len ? raw : (const uint8_t *)"";
    const uint8_t *end = safe + len;
    const uint8_t *p = json_skip_value(safe, end, 0);
    if (!p) return UC_ERR_JSON;
    p = json_skip_ws(p, end);
    return (p == end) ? UC_ERR_NONE : UC_ERR_JSON;
}

// ============================================================================
// PILLAR 2: Persistent RFC 1950/1952 Zlib Inflate + L1-Fused FNV-1a
// ============================================================================

static int zstrm_reset_safe(UnifiedCodecCtx *ctx) {
    if (ctx->zstrm_ready) {
        if (inflateReset(&ctx->zstrm) == Z_OK) return 1;
        inflateEnd(&ctx->zstrm);
        ctx->zstrm_ready = 0;
    }
    memset(&ctx->zstrm, 0, sizeof(ctx->zstrm));
    if (inflateInit2(&ctx->zstrm, MAX_WBITS + 32) == Z_OK) {
        ctx->zstrm_ready = 1;
        return 1;
    }
    return 0;
}

uint64_t c_uc_zlib_mix(uint64_t raw_ctx, const uint8_t *data, size_t len, uint32_t acc) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || !data || len == 0 || !zstrm_reset_safe(ctx)) {
        return uc_pack(UC_ERR_ZLIB, acc);
    }
    if (!ctx->zbuf) {
        ctx->zbuf = (uint8_t *)malloc(UC_ZBUF_INIT);
        if (!ctx->zbuf) return uc_pack(UC_ERR_ZLIB, acc);
        ctx->zcap = UC_ZBUF_INIT;
    }

    size_t in_pos = 0;
    size_t out_len = 0;
    ctx->zstrm.next_in = (Bytef *)data;
    ctx->zstrm.avail_in = (uInt)(len > UINT_MAX ? UINT_MAX : len);
    in_pos = ctx->zstrm.avail_in;

    for (;;) {
        if (ctx->zcap - out_len < 4096u) {
            if (ctx->zcap >= UC_ZBUF_MAX) {
                zstrm_reset_safe(ctx);
                return uc_pack(UC_ERR_ZLIB, acc);
            }
            size_t new_cap = ctx->zcap * 2u;
            if (new_cap > UC_ZBUF_MAX) new_cap = UC_ZBUF_MAX;
            uint8_t *nb = (uint8_t *)realloc(ctx->zbuf, new_cap);
            if (!nb) {
                zstrm_reset_safe(ctx);
                return uc_pack(UC_ERR_ZLIB, acc);
            }
            ctx->zbuf = nb;
            ctx->zcap = new_cap;
        }
        size_t avail = ctx->zcap - out_len;
        uInt chunk_out = (uInt)(avail > UINT_MAX ? UINT_MAX : avail);
        ctx->zstrm.next_out = ctx->zbuf + out_len;
        ctx->zstrm.avail_out = chunk_out;

        if (ctx->zstrm.avail_in == 0 && in_pos < len) {
            size_t rem = len - in_pos;
            uInt chunk_in = (uInt)(rem > UINT_MAX ? UINT_MAX : rem);
            ctx->zstrm.next_in = (Bytef *)(data + in_pos);
            ctx->zstrm.avail_in = chunk_in;
            in_pos += chunk_in;
        }

        // Use Z_FINISH when all input is supplied so zlib-ng skips sliding-window allocation/copy.
        int flush = (in_pos >= len) ? Z_FINISH : Z_NO_FLUSH;
        int ret = inflate(&ctx->zstrm, flush);
        out_len += (size_t)(chunk_out - ctx->zstrm.avail_out);

        if (ret == Z_STREAM_END) break;
        if (ret == Z_OK) {
            if (ctx->zstrm.avail_in == 0 && in_pos >= len && ctx->zstrm.avail_out > 0) {
                zstrm_reset_safe(ctx);
                return uc_pack(UC_ERR_ZLIB, acc);
            }
            continue;
        }
        if (ret == Z_BUF_ERROR && (ctx->zstrm.avail_out == 0 || (ctx->zstrm.avail_in == 0 && in_pos < len))) {
            continue;
        }
        zstrm_reset_safe(ctx);
        return uc_pack(UC_ERR_ZLIB, acc);
    }

    uint32_t h = uc_mix32(acc, (uint32_t)out_len);
    h = uc_hash_bytes32(h, ctx->zbuf, out_len);
    return uc_pack(UC_ERR_NONE, h);
}

// ============================================================================
// PILLAR 3: Single-Transaction (BEGIN-Held) NOMUTEX SQLite3 Persistent VMs
// ============================================================================

uint32_t c_uc_sqlite_open(uint64_t raw_ctx, uint64_t slot) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || slot >= UC_DB_SLOTS) return UC_ERR_SQLITE;
    SqliteSlot *s = &ctx->dbs[slot];
    sqlite_slot_close_internal(s);

    if (sqlite3_open_v2(":memory:", &s->db,
                        SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE | SQLITE_OPEN_NOMUTEX,
                        NULL) != SQLITE_OK || !s->db) {
        sqlite_slot_close_internal(s);
        return UC_ERR_SQLITE;
    }

    // Open an explicit transaction so all upserts avoid per-row autocommit overhead
    // while remaining 100% visible to queries on the same connection.
    int rc = sqlite3_exec(
        s->db,
        "PRAGMA journal_mode=OFF;"
        "PRAGMA synchronous=OFF;"
        "PRAGMA temp_store=MEMORY;"
        "PRAGMA locking_mode=EXCLUSIVE;"
        "PRAGMA automatic_index=OFF;"
        "PRAGMA cell_size_check=OFF;"
        "PRAGMA ignore_check_constraints=ON;"
        "CREATE TABLE kv(k INTEGER PRIMARY KEY, v TEXT, score INTEGER);"
        "BEGIN;",
        NULL, NULL, NULL
    );
    if (rc != SQLITE_OK) {
        sqlite_slot_close_internal(s);
        return UC_ERR_SQLITE;
    }

    static const char SQL_UPSERT[] = "INSERT OR REPLACE INTO kv VALUES (?, ?, ?)";
    static const char SQL_Q0[]     = "SELECT count(*), coalesce(sum(score),0) FROM kv WHERE score >= ?";
    static const char SQL_Q1[]     = "SELECT length(v), score FROM kv WHERE k = ?";

    if (sqlite3_prepare_v3(s->db, SQL_UPSERT, (int)(sizeof(SQL_UPSERT) - 1), SQLITE_PREPARE_PERSISTENT, &s->stmt_upsert, NULL) != SQLITE_OK ||
        sqlite3_prepare_v3(s->db, SQL_Q0, (int)(sizeof(SQL_Q0) - 1), SQLITE_PREPARE_PERSISTENT, &s->stmt_q0, NULL) != SQLITE_OK ||
        sqlite3_prepare_v3(s->db, SQL_Q1, (int)(sizeof(SQL_Q1) - 1), SQLITE_PREPARE_PERSISTENT, &s->stmt_q1, NULL) != SQLITE_OK) {
        sqlite_slot_close_internal(s);
        return UC_ERR_SQLITE;
    }
    return UC_ERR_NONE;
}

uint32_t c_uc_sqlite_upsert(
    uint64_t raw_ctx,
    uint64_t slot,
    int64_t key,
    const uint8_t *val,
    size_t val_len,
    int64_t score
) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || slot >= UC_DB_SLOTS) return UC_ERR_SQLITE;
    sqlite3_stmt *st = ctx->dbs[slot].stmt_upsert;
    if (!st) return UC_ERR_SQLITE;
    if (val_len > (size_t)INT_MAX) return UC_ERR_SQLITE;

    const char *vptr = (val_len > 0 && val != NULL) ? (const char *)val : "";
    if (sqlite3_bind_int64(st, 1, (sqlite3_int64)key) != SQLITE_OK ||
        sqlite3_bind_text(st, 2, vptr, (int)val_len, SQLITE_STATIC) != SQLITE_OK ||
        sqlite3_bind_int64(st, 3, (sqlite3_int64)score) != SQLITE_OK) {
        sqlite3_reset(st);
        return UC_ERR_SQLITE;
    }
    int rc = sqlite3_step(st);
    sqlite3_reset(st);
    return (rc == SQLITE_DONE) ? UC_ERR_NONE : UC_ERR_SQLITE;
}

uint64_t c_uc_sqlite_query_mix(
    uint64_t raw_ctx,
    uint64_t slot,
    int64_t param,
    uint32_t mode,
    uint32_t acc
) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || slot >= UC_DB_SLOTS) return uc_pack(UC_ERR_SQLITE, acc);
    SqliteSlot *s = &ctx->dbs[slot];
    sqlite3_stmt *st = (mode == 0u) ? s->stmt_q0 : s->stmt_q1;
    if (!st) return uc_pack(UC_ERR_SQLITE, acc);

    if (sqlite3_bind_int64(st, 1, (sqlite3_int64)param) != SQLITE_OK) {
        sqlite3_reset(st);
        return uc_pack(UC_ERR_SQLITE, acc);
    }
    int rc = sqlite3_step(st);
    int64_t c0 = 0, c1 = 0;
    if (rc == SQLITE_ROW) {
        c0 = (int64_t)sqlite3_column_int64(st, 0);
        c1 = (int64_t)sqlite3_column_int64(st, 1);
    } else if (rc != SQLITE_DONE) {
        sqlite3_reset(st);
        return uc_pack(UC_ERR_SQLITE, acc);
    }
    sqlite3_reset(st);
    uint32_t h = uc_mix32(acc, (uint32_t)c0);
    h = uc_mix32(h, (uint32_t)c1);
    return uc_pack(UC_ERR_NONE, h);
}

void c_uc_sqlite_close(uint64_t raw_ctx, uint64_t slot) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || slot >= UC_DB_SLOTS) return;
    sqlite_slot_close_internal(&ctx->dbs[slot]);
}

uint32_t c_uc_sqlite_neg_fault(uint64_t raw_ctx) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || !ctx->dbs[0].db) return UC_ERR_SQLITE;
    sqlite3_stmt *tmp = NULL;
    int rc = sqlite3_prepare_v2(ctx->dbs[0].db, "SELECT * FROM nonexistent_w2_table", -1, &tmp, NULL);
    if (tmp) sqlite3_finalize(tmp);
    return (rc != SQLITE_OK) ? UC_ERR_SQLITE : UC_ERR_NONE;
}

// ============================================================================
// PILLAR 4: C11 256B-LUT + SWAR Zero-DOM XML 1.0 Scanner + Lazy LibXML2 Fallback
// ============================================================================

// Bit 0: XML whitespace; Bit 1: ASCII NameStartChar (no ':'); Bit 2: ASCII NameChar (no ':').
static const uint8_t XML_CTBL[256] = {
    0,0,0,0,0,0,0,0, 0,1,1,0,0,1,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0,
    1,0,0,0,0,0,0,0, 0,0,0,0,0,4,4,0, 4,4,4,4,4,4,4,4, 4,4,0,0,0,0,0,0,
    0,6,6,6,6,6,6,6, 6,6,6,6,6,6,6,6, 6,6,6,6,6,6,6,6, 6,6,6,0,0,0,0,6,
    0,6,6,6,6,6,6,6, 6,6,6,6,6,6,6,6, 6,6,6,6,6,6,6,6, 6,6,6,0,0,0,0,0,
    0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0,
    0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0,
    0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0,
    0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0, 0,0,0,0,0,0,0,0
};

static inline int swar_xml_plain_nonws(uint64_t w) {
    const uint64_t hi = 0x8080808080808080ULL;
    const uint64_t lo = 0x0101010101010101ULL;
    if (w & hi) return 0;
    // Reject any byte <= 0x20 (control + space), guaranteeing non-whitespace ASCII 0x21..0x7F.
    if ((w - 0x2121212121212121ULL) & hi) return 0;
    uint64_t xlt = w ^ (lo * 0x3Cu); // '<'
    uint64_t xam = w ^ (lo * 0x26u); // '&'
    uint64_t xrb = w ^ (lo * 0x5Du); // ']'
    uint64_t bad = (((xlt - lo) & ~xlt) | ((xam - lo) & ~xam) | ((xrb - lo) & ~xrb)) & hi;
    return bad == 0;
}

static const uint8_t *xml_decode_entity_c(const uint8_t *p, const uint8_t *end, uint32_t *out_bytes, int *is_ws) {
    p++; // skip '&'
    if (p >= end) return NULL;
    if (*p == '#') {
        p++;
        if (p >= end) return NULL;
        uint32_t cp = 0;
        int digits = 0;
        if (*p == 'x') {
            p++;
            while (p < end && *p != ';') {
                uint32_t d = hex_nib(*p++);
                if (d >= 16u || cp > 0x10FFFFu) return NULL;
                cp = (cp << 4) | d;
                digits++;
            }
        } else {
            while (p < end && *p != ';') {
                uint8_t b = *p++;
                if (b < '0' || b > '9' || cp > 0x10FFFFu) return NULL;
                cp = cp * 10u + (uint32_t)(b - '0');
                digits++;
            }
        }
        if (!digits || p >= end || *p != ';') return NULL;
        int valid = (cp == 9u || cp == 10u || (cp >= 32u && cp <= 0xD7FFu) ||
                     (cp >= 0xE000u && cp <= 0xFFFDu) || (cp >= 0x10000u && cp <= 0x10FFFFu));
        if (!valid) return NULL;
        *is_ws = (cp == 32u || cp == 9u || cp == 10u);
        *out_bytes = (cp < 0x80u) ? 1u : (cp < 0x800u) ? 2u : (cp < 0x10000u) ? 3u : 4u;
        return p + 1;
    }
    const uint8_t *st = p;
    while (p < end && *p != ';') {
        if ((size_t)(p - st) > 5u) return NULL;
        p++;
    }
    if (p >= end || *p != ';') return NULL;
    size_t el = (size_t)(p - st);
    *is_ws = 0;
    *out_bytes = 1u;
    if (el == 2 && (st[0] == 'l' || st[0] == 'g') && st[1] == 't') return p + 1;
    if (el == 3 && memcmp(st, "amp", 3) == 0) return p + 1;
    if (el == 4 && (memcmp(st, "quot", 4) == 0 || memcmp(st, "apos", 4) == 0)) return p + 1;
    return NULL;
}

static int xml_fast_scan_c(const uint8_t *raw, size_t len, uint32_t *rhash_out, uint32_t *elems_out, uint32_t *attrs_out, uint32_t *tbytes_out) {
    if (len == 0 || len > 0xFFFFFFFFu) return 0;
    const uint8_t *end = raw + len;
    const uint8_t *p = raw;
    while (p < end && (XML_CTBL[*p] & 1u)) p++;
    if (p >= end || *p != '<') return 0;

    const uint8_t *tag_ptr[UC_XML_DEPTH];
    uint32_t tag_len[UC_XML_DEPTH];
    const uint8_t *attr_ptr[UC_XML_ATTRS];
    uint32_t attr_len[UC_XML_ATTRS];

    int depth = 0;
    int root_closed = 0;
    uint32_t rhash = UC_FNV32_OFFSET;
    uint32_t elems = 0;
    uint32_t attrs = 0;
    uint32_t tbytes = 0;

    while (p < end) {
        if (*p == '<') {
            if (p + 1 >= end) return 0;
            uint8_t c1 = p[1];
            if (c1 == '?' || c1 == '!') return 0;
            if (c1 == '/') {
                if (depth == 0) return 0;
                p += 2;
                if (p >= end || !(XML_CTBL[*p] & 2u)) return 0;
                const uint8_t *ns = p++;
                while (p < end && (XML_CTBL[*p] & 4u)) p++;
                uint32_t nl = (uint32_t)(p - ns);
                while (p < end && (XML_CTBL[*p] & 1u)) p++;
                if (p >= end || *p != '>') return 0;
                p++;
                depth--;
                if (tag_len[depth] != nl || memcmp(tag_ptr[depth], ns, nl) != 0) return 0;
                if (depth == 0) {
                    root_closed = 1;
                    break;
                }
            } else {
                if (depth >= UC_XML_DEPTH) return 0;
                p++;
                if (p >= end || !(XML_CTBL[*p] & 2u)) return 0;
                const uint8_t *ns = p++;
                while (p < end && (XML_CTBL[*p] & 4u)) p++;
                uint32_t nl = (uint32_t)(p - ns);
                if (elems == 0) {
                    rhash = uc_hash_bytes32(UC_FNV32_OFFSET, ns, nl);
                }
                elems++;

                int nattrs = 0;
                int closed_tag = 0;
                int self_closing = 0;
                while (p < end) {
                    const uint8_t *ws0 = p;
                    while (p < end && (XML_CTBL[*p] & 1u)) p++;
                    int had_ws = (p > ws0);
                    if (p >= end) return 0;
                    if (*p == '>') {
                        p++;
                        closed_tag = 1;
                        break;
                    }
                    if (*p == '/') {
                        if (p + 1 >= end || p[1] != '>') return 0;
                        p += 2;
                        closed_tag = 1;
                        self_closing = 1;
                        break;
                    }
                    if (!had_ws || !(XML_CTBL[*p] & 2u)) return 0;
                    const uint8_t *as = p++;
                    while (p < end && (XML_CTBL[*p] & 4u)) p++;
                    uint32_t al = (uint32_t)(p - as);
                    if ((al == 5 && memcmp(as, "xmlns", 5) == 0) || nattrs >= UC_XML_ATTRS) return 0;
                    for (int k = 0; k < nattrs; k++) {
                        if (attr_len[k] == al && memcmp(attr_ptr[k], as, al) == 0) return 0;
                    }
                    attr_ptr[nattrs] = as;
                    attr_len[nattrs] = al;
                    nattrs++;

                    while (p < end && (XML_CTBL[*p] & 1u)) p++;
                    if (p >= end || *p != '=') return 0;
                    p++;
                    while (p < end && (XML_CTBL[*p] & 1u)) p++;
                    if (p >= end || (*p != '"' && *p != '\'')) return 0;
                    uint8_t q = *p++;
                    int closed_v = 0;
                    while (p < end) {
                        uint8_t vb = *p;
                        if (vb == q) {
                            p++;
                            closed_v = 1;
                            break;
                        }
                        if (vb == '<' || (vb < 0x20u && vb != '\t' && vb != '\n')) return 0;
                        if (vb == '&') {
                            uint32_t ob;
                            int iw;
                            p = xml_decode_entity_c(p, end, &ob, &iw);
                            if (!p) return 0;
                        } else if (vb >= 0x80u) {
                            p = uc_validate_utf8_step(p, end);
                            if (!p) return 0;
                        } else {
                            p++;
                        }
                    }
                    if (!closed_v) return 0;
                    attrs++;
                }
                if (!closed_tag) return 0;
                if (self_closing) {
                    if (depth == 0) {
                        root_closed = 1;
                        break;
                    }
                } else {
                    tag_ptr[depth] = ns;
                    tag_len[depth] = nl;
                    depth++;
                }
            }
        } else {
            if (depth == 0) return 0;
            uint32_t seg = 0;
            int has_non_ws = 0;
            while (p < end && *p != '<') {
                while (p + 8 <= end) {
                    uint64_t w;
                    memcpy(&w, p, 8);
                    if (!swar_xml_plain_nonws(w)) break;
                    p += 8;
                    seg += 8u;
                    has_non_ws = 1;
                }
                if (p >= end || *p == '<') break;
                uint8_t tb = *p;
                if (tb < 0x20u && tb != '\t' && tb != '\n') return 0;
                if (tb == '&') {
                    uint32_t ob = 0;
                    int iw = 0;
                    p = xml_decode_entity_c(p, end, &ob, &iw);
                    if (!p) return 0;
                    seg += ob;
                    if (!iw) has_non_ws = 1;
                } else if (tb == ']') {
                    if (p + 2 < end && p[1] == ']' && p[2] == '>') return 0;
                    seg++;
                    has_non_ws = 1;
                    p++;
                } else if (tb >= 0x80u) {
                    const uint8_t *np = uc_validate_utf8_step(p, end);
                    if (!np) return 0;
                    seg += (uint32_t)(np - p);
                    has_non_ws = 1;
                    p = np;
                } else {
                    if (!(XML_CTBL[tb] & 1u)) has_non_ws = 1;
                    seg++;
                    p++;
                }
            }
            if (seg > 0) {
                if (!has_non_ws) return 0; // Defer whitespace-only nodes to libxml2 XML_PARSE_NOBLANKS
                tbytes += seg;
            }
        }
    }

    if (!root_closed || depth != 0 || elems == 0) return 0;
    while (p < end && (XML_CTBL[*p] & 1u)) p++;
    if (p != end) return 0;

    *rhash_out = rhash;
    *elems_out = elems;
    *attrs_out = attrs;
    *tbytes_out = tbytes;
    return 1;
}

static int ensure_libxml2(UnifiedCodecCtx *ctx) {
    if (ctx->xml_ctxt) return 1;
    if (ctx->xml_init_tried) return 0;
    ctx->xml_init_tried = 1;
    void *dl = dlopen("libxml2.so", RTLD_LAZY);
    if (!dl) dl = dlopen("libxml2.so.16", RTLD_LAZY);
    if (!dl) dl = dlopen("libxml2.so.2", RTLD_LAZY);
    if (!dl) return 0;
    ctx->xml_dl = dl;
    ctx->fn_xmlNewParserCtxt = (xml_new_ctxt_fn)dlsym(dl, "xmlNewParserCtxt");
    ctx->fn_xmlCtxtReadMemory = (xml_ctxt_read_mem_fn)dlsym(dl, "xmlCtxtReadMemory");
    ctx->fn_xmlDocGetRootElement = (xml_doc_root_fn)dlsym(dl, "xmlDocGetRootElement");
    ctx->fn_xmlFreeDoc = (xml_free_doc_fn)dlsym(dl, "xmlFreeDoc");
    ctx->fn_xmlFreeParserCtxt = (xml_free_ctxt_fn)dlsym(dl, "xmlFreeParserCtxt");
    if (!ctx->fn_xmlNewParserCtxt || !ctx->fn_xmlCtxtReadMemory ||
        !ctx->fn_xmlDocGetRootElement || !ctx->fn_xmlFreeDoc || !ctx->fn_xmlFreeParserCtxt) {
        dlclose(dl);
        ctx->xml_dl = NULL;
        return 0;
    }
    ctx->xml_ctxt = ctx->fn_xmlNewParserCtxt();
    return ctx->xml_ctxt != NULL;
}

static void walk_xml_node(const xmlNode *node, uint32_t *elems, uint32_t *attrs, uint32_t *tbytes) {
    for (const xmlNode *cur = node; cur != NULL; cur = cur->next) {
        if (cur->type == XML_ELEMENT_NODE) {
            (*elems)++;
            for (const xmlAttr *a = cur->properties; a != NULL; a = a->next) (*attrs)++;
            if (cur->children) walk_xml_node(cur->children, elems, attrs, tbytes);
        } else if (cur->type == XML_TEXT_NODE || cur->type == XML_CDATA_SECTION_NODE) {
            if (cur->content) *tbytes += (uint32_t)strlen((const char *)cur->content);
        }
    }
}

uint64_t c_uc_xml_parse_mix(uint64_t raw_ctx, const uint8_t *raw, size_t len, uint32_t acc) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx) return uc_pack(UC_ERR_XML, acc);
    const uint8_t *safe = (len > 0 && raw != NULL) ? raw : (const uint8_t *)"";

    uint32_t rhash = 0, elems = 0, attrs = 0, tbytes = 0;
    if (xml_fast_scan_c(safe, len, &rhash, &elems, &attrs, &tbytes)) {
        uint32_t h = uc_mix32(acc, rhash);
        h = uc_mix32(h, elems);
        h = uc_mix32(h, attrs);
        h = uc_mix32(h, tbytes);
        return uc_pack(UC_ERR_NONE, h);
    }

    if (!ensure_libxml2(ctx)) return uc_pack(UC_ERR_XML, acc);
    if (len > (size_t)INT_MAX) return uc_pack(UC_ERR_XML, acc);
    int opts = XML_PARSE_NONET | XML_PARSE_NOWARNING | XML_PARSE_NOBLANKS | XML_PARSE_NOERROR;
    xmlDocPtr doc = ctx->fn_xmlCtxtReadMemory(ctx->xml_ctxt, (const char *)safe, (int)len, "", "utf-8", opts);
    if (!doc) return uc_pack(UC_ERR_XML, acc);
    xmlNodePtr root = ctx->fn_xmlDocGetRootElement(doc);
    if (!root || !root->name) {
        ctx->fn_xmlFreeDoc(doc);
        return uc_pack(UC_ERR_XML, acc);
    }
    rhash = uc_hash_bytes32(UC_FNV32_OFFSET, (const uint8_t *)root->name, strlen((const char *)root->name));
    elems = 1;
    attrs = 0;
    tbytes = 0;
    for (const xmlAttr *a = root->properties; a != NULL; a = a->next) attrs++;
    if (root->children) walk_xml_node(root->children, &elems, &attrs, &tbytes);
    ctx->fn_xmlFreeDoc(doc);

    uint32_t h = uc_mix32(acc, rhash);
    h = uc_mix32(h, elems);
    h = uc_mix32(h, attrs);
    h = uc_mix32(h, tbytes);
    return uc_pack(UC_ERR_NONE, h);
}

// ============================================================================
// PILLAR 5: Self-Contained C11 FIPS 180-4 SHA-256 & SHA-512 (Zero libgnutls)
// ============================================================================

static inline uint32_t rotr32(uint32_t x, uint32_t n) { return (x >> n) | (x << (32u - n)); }
static inline uint64_t rotr64(uint64_t x, uint32_t n) { return (x >> n) | (x << (64u - n)); }

static const uint32_t K256[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u,
    0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u,
    0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
    0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u,
    0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u,
    0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u,
    0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u,
    0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
    0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u
};

static const uint64_t K512[80] = {
    0x428a2f98d728ae22ULL, 0x7137449123ef65cdULL, 0xb5c0fbcfec4d3b2fULL, 0xe9b5dba58189dbbcULL,
    0x3956c25bf348b538ULL, 0x59f111f1b605d019ULL, 0x923f82a4af194f9bULL, 0xab1c5ed5da6d8118ULL,
    0xd807aa98a3030242ULL, 0x12835b0145706fbeULL, 0x243185be4ee4b28cULL, 0x550c7dc3d5ffb4e2ULL,
    0x72be5d74f27b896fULL, 0x80deb1fe3b1696b1ULL, 0x9bdc06a725c71235ULL, 0xc19bf174cf692694ULL,
    0xe49b69c19ef14ad2ULL, 0xefbe4786384f25e3ULL, 0x0fc19dc68b8cd5b5ULL, 0x240ca1cc77ac9c65ULL,
    0x2de92c6f592b0275ULL, 0x4a7484aa6ea6e483ULL, 0x5cb0a9dcbd41fbd4ULL, 0x76f988da831153b5ULL,
    0x983e5152ee66dfabULL, 0xa831c66d2db43210ULL, 0xb00327c898fb213fULL, 0xbf597fc7beef0ee4ULL,
    0xc6e00bf33da88fc2ULL, 0xd5a79147930aa725ULL, 0x06ca6351e003826fULL, 0x142929670a0e6e70ULL,
    0x27b70a8546d22ffcULL, 0x2e1b21385c26c926ULL, 0x4d2c6dfc5ac42aedULL, 0x53380d139d95b3dfULL,
    0x650a73548baf63deULL, 0x766a0abb3c77b2a8ULL, 0x81c2c92e47edaee6ULL, 0x92722c851482353bULL,
    0xa2bfe8a14cf10364ULL, 0xa81a664bbc423001ULL, 0xc24b8b70d0f89791ULL, 0xc76c51a30654be30ULL,
    0xd192e819d6ef5218ULL, 0xd69906245565a910ULL, 0xf40e35855771202aULL, 0x106aa07032bbd1b8ULL,
    0x19a4c116b8d2d0c8ULL, 0x1e376c085141ab53ULL, 0x2748774cdf8eeb99ULL, 0x34b0bcb5e19b48a8ULL,
    0x391c0cb3c5c95a63ULL, 0x4ed8aa4ae3418acbULL, 0x5b9cca4f7763e373ULL, 0x682e6ff3d6b2b8a3ULL,
    0x748f82ee5defb2fcULL, 0x78a5636f43172f60ULL, 0x84c87814a1f0ab72ULL, 0x8cc702081a6439ecULL,
    0x90befffa23631e28ULL, 0xa4506cebde82bde9ULL, 0xbef9a3f7b2c67915ULL, 0xc67178f2e372532bULL,
    0xca273eceea26619cULL, 0xd186b8c721c0c207ULL, 0xeada7dd6cde0eb1eULL, 0xf57d4f7fee6ed178ULL,
    0x06f067aa72176fbaULL, 0x0a637dc5a2c898a6ULL, 0x113f9804bef90daeULL, 0x1b710b35131c471bULL,
    0x28db77f523047d84ULL, 0x32caab7b40c72493ULL, 0x3c9ebe0a15c9bebcULL, 0x431d67c49c100d4cULL,
    0x4cc5d4becb3e42b6ULL, 0x597f299cfc657e2aULL, 0x5fcb6fab3ad6faecULL, 0x6c44198c4a475817ULL
};

#define UC_SHA256_RND(a, b, c, d, e, f, g, h, idx) do { \
    uint32_t _t1 = (h) + (rotr32((e), 6u) ^ rotr32((e), 11u) ^ rotr32((e), 25u)) \
                 + (((e) & (f)) ^ (~(e) & (g))) + K256[(idx)] + w[(idx)]; \
    uint32_t _t2 = (rotr32((a), 2u) ^ rotr32((a), 13u) ^ rotr32((a), 22u)) \
                 + (((a) & (b)) ^ ((a) & (c)) ^ ((b) & (c))); \
    (d) += _t1; \
    (h) = _t1 + _t2; \
} while (0)

static void sha256_compress(uint32_t *restrict st, const uint8_t *restrict blk) {
    uint32_t w[64];
    for (int i = 0; i < 16; i++) {
        w[i] = uc_be32(blk + i * 4);
    }
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = rotr32(w[i - 15], 7u) ^ rotr32(w[i - 15], 18u) ^ (w[i - 15] >> 3u);
        uint32_t s1 = rotr32(w[i - 2], 17u) ^ rotr32(w[i - 2], 19u) ^ (w[i - 2] >> 10u);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = st[0], b = st[1], c = st[2], d = st[3];
    uint32_t e = st[4], f = st[5], g = st[6], h = st[7];
    for (int i = 0; i < 64; i += 8) {
        UC_SHA256_RND(a, b, c, d, e, f, g, h, i + 0);
        UC_SHA256_RND(h, a, b, c, d, e, f, g, i + 1);
        UC_SHA256_RND(g, h, a, b, c, d, e, f, i + 2);
        UC_SHA256_RND(f, g, h, a, b, c, d, e, i + 3);
        UC_SHA256_RND(e, f, g, h, a, b, c, d, i + 4);
        UC_SHA256_RND(d, e, f, g, h, a, b, c, i + 5);
        UC_SHA256_RND(c, d, e, f, g, h, a, b, i + 6);
        UC_SHA256_RND(b, c, d, e, f, g, h, a, i + 7);
    }
    st[0] += a; st[1] += b; st[2] += c; st[3] += d;
    st[4] += e; st[5] += f; st[6] += g; st[7] += h;
}

#define UC_SHA512_RND(a, b, c, d, e, f, g, h, idx) do { \
    uint64_t _t1 = (h) + (rotr64((e), 14u) ^ rotr64((e), 18u) ^ rotr64((e), 41u)) \
                 + (((e) & (f)) ^ (~(e) & (g))) + K512[(idx)] + w[(idx)]; \
    uint64_t _t2 = (rotr64((a), 28u) ^ rotr64((a), 34u) ^ rotr64((a), 39u)) \
                 + (((a) & (b)) ^ ((a) & (c)) ^ ((b) & (c))); \
    (d) += _t1; \
    (h) = _t1 + _t2; \
} while (0)

static void sha512_compress(uint64_t *restrict st, const uint8_t *restrict blk) {
    uint64_t w[80];
    for (int i = 0; i < 16; i++) {
        w[i] = uc_be64(blk + i * 8);
    }
    for (int i = 16; i < 80; i++) {
        uint64_t s0 = rotr64(w[i - 15], 1u) ^ rotr64(w[i - 15], 8u) ^ (w[i - 15] >> 7u);
        uint64_t s1 = rotr64(w[i - 2], 19u) ^ rotr64(w[i - 2], 61u) ^ (w[i - 2] >> 6u);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint64_t a = st[0], b = st[1], c = st[2], d = st[3];
    uint64_t e = st[4], f = st[5], g = st[6], h = st[7];
    for (int i = 0; i < 80; i += 8) {
        UC_SHA512_RND(a, b, c, d, e, f, g, h, i + 0);
        UC_SHA512_RND(h, a, b, c, d, e, f, g, i + 1);
        UC_SHA512_RND(g, h, a, b, c, d, e, f, i + 2);
        UC_SHA512_RND(f, g, h, a, b, c, d, e, i + 3);
        UC_SHA512_RND(e, f, g, h, a, b, c, d, i + 4);
        UC_SHA512_RND(d, e, f, g, h, a, b, c, i + 5);
        UC_SHA512_RND(c, d, e, f, g, h, a, b, i + 6);
        UC_SHA512_RND(b, c, d, e, f, g, h, a, i + 7);
    }
    st[0] += a; st[1] += b; st[2] += c; st[3] += d;
    st[4] += e; st[5] += f; st[6] += g; st[7] += h;
}

uint32_t c_uc_hash_digest_mix(const uint8_t *data, size_t len, uint32_t is_sha512, uint32_t acc) {
    const uint8_t *safe = (len > 0 && data != NULL) ? data : (const uint8_t *)"";
    if (!is_sha512) {
        uint32_t st[8] = {
            0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
            0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u
        };
        size_t pos = 0;
        while (pos + 64u <= len) {
            sha256_compress(st, safe + pos);
            pos += 64u;
        }
        uint8_t blk[64];
        size_t rem = len - pos;
        if (rem > 0) memcpy(blk, safe + pos, rem);
        blk[rem++] = 0x80u;
        if (rem > 56u) {
            memset(blk + rem, 0, 64u - rem);
            sha256_compress(st, blk);
            rem = 0;
        }
        memset(blk + rem, 0, 56u - rem);
        uint64_t bitlen = __builtin_bswap64((uint64_t)len * 8ULL);
        memcpy(blk + 56u, &bitlen, 8u);
        sha256_compress(st, blk);

        uint32_t w0 = __builtin_bswap32(st[0]);
        uint32_t w1 = __builtin_bswap32(st[1]);
        uint32_t wl = __builtin_bswap32(st[7]);
        uint32_t h = uc_mix32(acc, 32u);
        h = uc_mix32(h, w0);
        h = uc_mix32(h, w1);
        return uc_mix32(h, wl);
    }

    uint64_t st[8] = {
        0x6a09e667f3bcc908ULL, 0xbb67ae8584caa73bULL, 0x3c6ef372fe94f82bULL, 0xa54ff53a5f1d36f1ULL,
        0x510e527fade682d1ULL, 0x9b05688c2b3e6c1fULL, 0x1f83d9abfb41bd6bULL, 0x5be0cd19137e2179ULL
    };
    size_t pos = 0;
    while (pos + 128u <= len) {
        sha512_compress(st, safe + pos);
        pos += 128u;
    }
    uint8_t blk[128];
    size_t rem = len - pos;
    if (rem > 0) memcpy(blk, safe + pos, rem);
    blk[rem++] = 0x80u;
    if (rem > 112u) {
        memset(blk + rem, 0, 128u - rem);
        sha512_compress(st, blk);
        rem = 0;
    }
    memset(blk + rem, 0, 112u - rem);
    uint64_t bit_hi = __builtin_bswap64((uint64_t)len >> 61u);
    uint64_t bit_lo = __builtin_bswap64((uint64_t)len << 3u);
    memcpy(blk + 112u, &bit_hi, 8u);
    memcpy(blk + 120u, &bit_lo, 8u);
    sha512_compress(st, blk);

    uint32_t w0 = __builtin_bswap32((uint32_t)(st[0] >> 32u));
    uint32_t w1 = __builtin_bswap32((uint32_t)(st[0] & 0xFFFFFFFFULL));
    uint32_t wl = __builtin_bswap32((uint32_t)(st[7] & 0xFFFFFFFFULL));
    uint32_t h = uc_mix32(acc, 64u);
    h = uc_mix32(h, w0);
    h = uc_mix32(h, w1);
    return uc_mix32(h, wl);
}

// ============================================================================
// PILLAR 6: Persistent Tree-Sitter-C Parser (Lazy dlopen)
// ============================================================================

static int ensure_treesit_c(UnifiedCodecCtx *ctx) {
    if (ctx->ts_parser) return 1;
    if (ctx->ts_init_tried) return 0;
    ctx->ts_init_tried = 1;
    void *dl = dlopen("/usr/lib/libtree-sitter-c.so", RTLD_NOW);
    if (!dl) dl = dlopen("libtree-sitter-c.so", RTLD_NOW);
    if (!dl) return 0;
    ts_lang_c_fn lang_fn = (ts_lang_c_fn)dlsym(dl, "tree_sitter_c");
    if (!lang_fn) {
        dlclose(dl);
        return 0;
    }
    const TSLanguage *lang = lang_fn();
    if (!lang) {
        dlclose(dl);
        return 0;
    }
    if (!g_ts_alloc_installed) {
        ts_set_allocator(ts_pool_malloc, ts_pool_calloc, ts_pool_realloc, ts_pool_free);
        g_ts_alloc_installed = 1;
    }
    TSParser *p = ts_parser_new();
    if (!p || !ts_parser_set_language(p, lang)) {
        if (p) ts_parser_delete(p);
        dlclose(dl);
        return 0;
    }
    ctx->ts_dl = dl;
    ctx->ts_parser = p;
    g_ts_active_ctx++;
    return 1;
}

uint64_t c_uc_treesit_parse_c_mix(uint64_t raw_ctx, const uint8_t *src, size_t len, uint32_t acc) {
    UnifiedCodecCtx *ctx = (UnifiedCodecCtx *)(uintptr_t)raw_ctx;
    if (!ctx || len > (size_t)UINT32_MAX || !ensure_treesit_c(ctx)) return uc_pack(UC_ERR_TREESIT, acc);
    const char *ptr = (len > 0 && src != NULL) ? (const char *)src : "";
    TSTree *tree = ts_parser_parse_string(ctx->ts_parser, NULL, ptr, (uint32_t)len);
    if (!tree) return uc_pack(UC_ERR_TREESIT, acc);

    TSNode root = ts_tree_root_node(tree);
    uint32_t cc = ts_node_child_count(root);
    uint32_t nc = ts_node_named_child_count(root);
    uint32_t fhash = UC_FNV32_OFFSET;
    if (nc > 0u) {
        TSNode first = ts_node_named_child(root, 0u);
        if (!ts_node_is_null(first)) {
            const char *ty = ts_node_type(first);
            if (ty) {
                fhash = uc_hash_bytes32(UC_FNV32_OFFSET, (const uint8_t *)ty, strlen(ty));
            }
        }
    }
    ts_tree_delete(tree);

    uint32_t h = uc_mix32(acc, cc);
    h = uc_mix32(h, nc);
    h = uc_mix32(h, fhash);
    return uc_pack(UC_ERR_NONE, h);
}
