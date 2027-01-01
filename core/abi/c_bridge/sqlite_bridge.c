/* Real SQLite3 C bridge for Bloodmacs (lazy dlopen libsqlite3.so.0, 1:1 emacs/src/sqlite.c).
 * Zero link-time dependency; supports full SQLite 3 binary file format (org-roam, emacsql, multisession).
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct sqlite3 sqlite3;
typedef struct sqlite3_stmt sqlite3_stmt;

#define BM_SQLITE_OK 0
#define BM_SQLITE_BUSY 5
#define BM_SQLITE_LOCKED 6
#define BM_SQLITE_ROW 100
#define BM_SQLITE_DONE 101

#define BM_SQLITE_OPEN_READONLY  0x00000001
#define BM_SQLITE_OPEN_READWRITE 0x00000002
#define BM_SQLITE_OPEN_CREATE    0x00000004
#define BM_SQLITE_OPEN_URI       0x00000040
#define BM_SQLITE_OPEN_MEMORY    0x00000080
#define BM_SQLITE_OPEN_FULLMUTEX 0x00010000

#define BM_SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION 1005
#define BM_SQLITE_TRANSIENT ((void (*)(void *))-1)

typedef const char *(*fn_libversion)(void);
typedef int (*fn_open_v2)(const char *, sqlite3 **, int, const char *);
typedef int (*fn_close_v2)(sqlite3 *);
typedef int (*fn_close)(sqlite3 *);
typedef const char *(*fn_errmsg)(sqlite3 *);
typedef const char *(*fn_errstr)(int);
typedef int (*fn_extended_errcode)(sqlite3 *);
typedef int (*fn_changes)(sqlite3 *);
typedef int (*fn_exec)(sqlite3 *, const char *, int (*)(void *, int, char **, char **), void *, char **);
typedef int (*fn_prepare_v2)(sqlite3 *, const char *, int, sqlite3_stmt **, const char **);
typedef int (*fn_step)(sqlite3_stmt *);
typedef int (*fn_finalize)(sqlite3_stmt *);
typedef int (*fn_reset)(sqlite3_stmt *);
typedef int (*fn_clear_bindings)(sqlite3_stmt *);
typedef int (*fn_column_count)(sqlite3_stmt *);
typedef const char *(*fn_column_name)(sqlite3_stmt *, int);
typedef int (*fn_column_type)(sqlite3_stmt *, int);
typedef int64_t (*fn_column_int64)(sqlite3_stmt *, int);
typedef double (*fn_column_double)(sqlite3_stmt *, int);
typedef const unsigned char *(*fn_column_text)(sqlite3_stmt *, int);
typedef const void *(*fn_column_blob)(sqlite3_stmt *, int);
typedef int (*fn_column_bytes)(sqlite3_stmt *, int);
typedef int (*fn_bind_null)(sqlite3_stmt *, int);
typedef int (*fn_bind_int64)(sqlite3_stmt *, int, int64_t);
typedef int (*fn_bind_double)(sqlite3_stmt *, int, double);
typedef int (*fn_bind_text)(sqlite3_stmt *, int, const char *, int, void (*)(void *));
typedef int (*fn_bind_blob)(sqlite3_stmt *, int, const void *, int, void (*)(void *));
typedef int (*fn_load_extension)(sqlite3 *, const char *, const char *, char **);
typedef int (*fn_db_config)(sqlite3 *, int, ...);
typedef void (*fn_free)(void *);

static pthread_once_t S_once = PTHREAD_ONCE_INIT;

static struct {
    int ok;
    void *dl;
    _Atomic uint64_t mem_seq;
    fn_libversion libversion;
    fn_open_v2 open_v2;
    fn_close_v2 close_v2;
    fn_close close_fn;
    fn_errmsg errmsg;
    fn_errstr errstr;
    fn_extended_errcode extended_errcode;
    fn_changes changes;
    fn_exec exec;
    fn_prepare_v2 prepare_v2;
    fn_step step;
    fn_finalize finalize;
    fn_reset reset;
    fn_clear_bindings clear_bindings;
    fn_column_count column_count;
    fn_column_name column_name;
    fn_column_type column_type;
    fn_column_int64 column_int64;
    fn_column_double column_double;
    fn_column_text column_text;
    fn_column_blob column_blob;
    fn_column_bytes column_bytes;
    fn_bind_null bind_null;
    fn_bind_int64 bind_int64;
    fn_bind_double bind_double;
    fn_bind_text bind_text;
    fn_bind_blob bind_blob;
    fn_load_extension load_extension;
    fn_db_config db_config;
    fn_free free_fn;
} S;

static void ensure_sqlite_once(void) {
    S.dl = dlopen("libsqlite3.so.0", RTLD_LAZY | RTLD_LOCAL);
    if (!S.dl) S.dl = dlopen("libsqlite3.so", RTLD_LAZY | RTLD_LOCAL);
    if (!S.dl) S.dl = dlopen("libsqlite3.dylib", RTLD_LAZY | RTLD_LOCAL);
    if (!S.dl) return;

#define LOAD_SYM(field, name) do { S.field = (typeof(S.field))dlsym(S.dl, name); } while (0)
    LOAD_SYM(libversion, "sqlite3_libversion");
    LOAD_SYM(open_v2, "sqlite3_open_v2");
    LOAD_SYM(close_v2, "sqlite3_close_v2");
    LOAD_SYM(close_fn, "sqlite3_close");
    LOAD_SYM(errmsg, "sqlite3_errmsg");
    LOAD_SYM(errstr, "sqlite3_errstr");
    LOAD_SYM(extended_errcode, "sqlite3_extended_errcode");
    LOAD_SYM(changes, "sqlite3_changes");
    LOAD_SYM(exec, "sqlite3_exec");
    LOAD_SYM(prepare_v2, "sqlite3_prepare_v2");
    LOAD_SYM(step, "sqlite3_step");
    LOAD_SYM(finalize, "sqlite3_finalize");
    LOAD_SYM(reset, "sqlite3_reset");
    LOAD_SYM(clear_bindings, "sqlite3_clear_bindings");
    LOAD_SYM(column_count, "sqlite3_column_count");
    LOAD_SYM(column_name, "sqlite3_column_name");
    LOAD_SYM(column_type, "sqlite3_column_type");
    LOAD_SYM(column_int64, "sqlite3_column_int64");
    LOAD_SYM(column_double, "sqlite3_column_double");
    LOAD_SYM(column_text, "sqlite3_column_text");
    LOAD_SYM(column_blob, "sqlite3_column_blob");
    LOAD_SYM(column_bytes, "sqlite3_column_bytes");
    LOAD_SYM(bind_null, "sqlite3_bind_null");
    LOAD_SYM(bind_int64, "sqlite3_bind_int64");
    LOAD_SYM(bind_double, "sqlite3_bind_double");
    LOAD_SYM(bind_text, "sqlite3_bind_text");
    LOAD_SYM(bind_blob, "sqlite3_bind_blob");
    LOAD_SYM(load_extension, "sqlite3_load_extension");
    LOAD_SYM(db_config, "sqlite3_db_config");
    LOAD_SYM(free_fn, "sqlite3_free");
#undef LOAD_SYM

    S.ok = (S.libversion && S.open_v2 && (S.close_v2 || S.close_fn) &&
            S.errmsg && S.changes && S.exec && S.prepare_v2 && S.step &&
            S.finalize && S.column_count && S.column_name && S.column_type &&
            S.column_int64 && S.column_double && S.column_text && S.column_blob &&
            S.column_bytes && S.bind_null && S.bind_int64 && S.bind_double &&
            S.bind_text && S.bind_blob) ? 1 : 0;
}

static int ensure_sqlite(void) {
    (void)pthread_once(&S_once, ensure_sqlite_once);
    return S.ok;
}

static void copy_cstr(const char *src, uint8_t *buf, uint64_t cap, uint64_t *out_len) {
    if (!src) {
        if (out_len) *out_len = 0;
        return;
    }
    uint64_t n = (uint64_t)strlen(src);
    if (out_len) *out_len = n;
    if (buf && cap > 0) {
        uint64_t cp = n < cap ? n : cap;
        memcpy(buf, src, (size_t)cp);
    }
}

/* 16-slot prepared-statement cache (eliminates redundant sqlite3_prepare_v2 SQL re-parsing). */
#define BM_STMT_CACHE_SIZE 16
#define BM_STMT_CACHE_MAX_SQL 256

typedef struct {
    sqlite3 *db;
    uint64_t sql_hash;
    size_t sql_len;
    char sql[BM_STMT_CACHE_MAX_SQL];
    sqlite3_stmt *stmt;
    int in_use;
    uint64_t lru_tick;
} bm_stmt_cache_slot;

static pthread_mutex_t bm_stmt_cache_mu = PTHREAD_MUTEX_INITIALIZER;
static bm_stmt_cache_slot bm_stmt_cache[BM_STMT_CACHE_SIZE];
static uint64_t bm_stmt_cache_clock = 0;

static uint64_t bm_fnv1a64(const uint8_t *p, uint64_t n) {
    uint64_t h = 14695981039346656037ULL;
    for (uint64_t i = 0; i < n; i++) {
        h ^= (uint64_t)p[i];
        h *= 1099511628211ULL;
    }
    return h;
}

static void bm_stmt_cache_invalidate_db(sqlite3 *db) {
    pthread_mutex_lock(&bm_stmt_cache_mu);
    for (int i = 0; i < BM_STMT_CACHE_SIZE; i++) {
        if (bm_stmt_cache[i].db == db && bm_stmt_cache[i].stmt) {
            if (!bm_stmt_cache[i].in_use) {
                S.finalize(bm_stmt_cache[i].stmt);
            }
            /* If in_use, detaching ensures bm_abi_sqlite_finalize finalizes it. */
            bm_stmt_cache[i].db = NULL;
            bm_stmt_cache[i].stmt = NULL;
            bm_stmt_cache[i].in_use = 0;
            bm_stmt_cache[i].sql_len = 0;
            bm_stmt_cache[i].sql_hash = 0;
        }
    }
    pthread_mutex_unlock(&bm_stmt_cache_mu);
}

static void bm_stmt_cache_detach_stmt(sqlite3_stmt *stmt) {
    pthread_mutex_lock(&bm_stmt_cache_mu);
    for (int i = 0; i < BM_STMT_CACHE_SIZE; i++) {
        if (bm_stmt_cache[i].stmt == stmt) {
            bm_stmt_cache[i].db = NULL;
            bm_stmt_cache[i].stmt = NULL;
            bm_stmt_cache[i].in_use = 0;
            bm_stmt_cache[i].sql_len = 0;
            bm_stmt_cache[i].sql_hash = 0;
            pthread_mutex_unlock(&bm_stmt_cache_mu);
            return;
        }
    }
    pthread_mutex_unlock(&bm_stmt_cache_mu);
}

/* Returns 1 if query is a simple cacheable DML/query statement (SELECT/WITH/INSERT/UPDATE/DELETE),
 * 0 if it is a transaction/other statement, -1 if it may alter schema/DB config (must invalidate cache). */
static int bm_classify_sql(const uint8_t *p, uint64_t n) {
    uint64_t i = 0;
    while (i < n && (p[i] == ' ' || p[i] == '\t' || p[i] == '\n' || p[i] == '\r')) i++;
    if (i >= n) return 0;
    uint8_t c0 = p[i];
    if (c0 >= 'a' && c0 <= 'z') c0 = (uint8_t)(c0 - 32);
    if (c0 == 'S') {
        if (i + 1 < n && (p[i + 1] == 'E' || p[i + 1] == 'e')) return 1; /* SELECT */
        return 0; /* SAVEPOINT */
    }
    if (c0 == 'I' || c0 == 'U' || c0 == 'W') return 1; /* INSERT / UPDATE / WITH */
    if (c0 == 'D') {
        if (i + 2 < n && (p[i + 1] == 'E' || p[i + 1] == 'e') && (p[i + 2] == 'L' || p[i + 2] == 'l')) {
            return 1; /* DELETE */
        }
        return -1; /* DROP / DETACH */
    }
    if (c0 == 'C') {
        if (i + 1 < n && (p[i + 1] == 'O' || p[i + 1] == 'o')) return 0; /* COMMIT */
        return -1; /* CREATE */
    }
    if (c0 == 'A' || c0 == 'P' || c0 == 'V') return -1; /* ALTER / ATTACH / ANALYZE / PRAGMA / VACUUM */
    if (c0 == 'R') {
        if (i + 2 < n && (p[i + 1] == 'E' || p[i + 1] == 'e') && (p[i + 2] == 'I' || p[i + 2] == 'i')) {
            return -1; /* REINDEX */
        }
        return 0; /* ROLLBACK / RELEASE / REPLACE */
    }
    return 0;
}

int32_t bm_abi_sqlite_available(void) {
    return ensure_sqlite();
}

int32_t bm_abi_sqlite_version(uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (!ensure_sqlite()) {
        copy_cstr("3.46.0", out_buf, out_cap, out_len);
        return 0;
    }
    copy_cstr(S.libversion(), out_buf, out_cap, out_len);
    return 1;
}

int64_t bm_abi_sqlite_open(const uint8_t *path_ptr, uint64_t path_len, int32_t readonly, int32_t disable_uri) {
    if (!ensure_sqlite()) return 0;
    int flags = readonly ? BM_SQLITE_OPEN_READONLY : (BM_SQLITE_OPEN_CREATE | BM_SQLITE_OPEN_READWRITE);
    flags |= BM_SQLITE_OPEN_FULLMUTEX;
    if (!disable_uri) flags |= BM_SQLITE_OPEN_URI;

    char mem_buf[64];
    char *heap_path = NULL;
    const char *use_path = NULL;
    if (!path_ptr || path_len == 0) {
        uint64_t seq = atomic_fetch_add_explicit(&S.mem_seq, 1ULL, memory_order_relaxed) + 1ULL;
        snprintf(mem_buf, sizeof(mem_buf), ":memory:%llu", (unsigned long long)seq);
        flags |= BM_SQLITE_OPEN_MEMORY;
        use_path = mem_buf;
    } else {
        heap_path = (char *)malloc((size_t)path_len + 1);
        if (!heap_path) return 0;
        memcpy(heap_path, path_ptr, (size_t)path_len);
        heap_path[path_len] = '\0';
        use_path = heap_path;
    }

    sqlite3 *db = NULL;
    int rc = S.open_v2(use_path, &db, flags, NULL);
    free(heap_path);
    if (rc != BM_SQLITE_OK) {
        if (db) {
            if (S.close_v2) S.close_v2(db); else S.close_fn(db);
        }
        return 0;
    }
    return (int64_t)(uintptr_t)db;
}

int32_t bm_abi_sqlite_close(int64_t db_h) {
    if (!ensure_sqlite() || db_h == 0) return 1;
    sqlite3 *db = (sqlite3 *)(uintptr_t)db_h;
    bm_stmt_cache_invalidate_db(db);
    if (S.close_v2) S.close_v2(db); else S.close_fn(db);
    return 1;
}

int32_t bm_abi_sqlite_exec(int64_t db_h, const uint8_t *sql_ptr, uint64_t sql_len) {
    if (!ensure_sqlite() || db_h == 0) return 0;
    sqlite3 *db = (sqlite3 *)(uintptr_t)db_h;
    bm_stmt_cache_invalidate_db(db);
    char *sql = (char *)malloc((size_t)sql_len + 1);
    if (!sql) return 0;
    if (sql_len > 0 && sql_ptr) memcpy(sql, sql_ptr, (size_t)sql_len);
    sql[sql_len] = '\0';
    int rc = S.exec(db, sql, NULL, NULL, NULL);
    free(sql);
    return rc == BM_SQLITE_OK ? 1 : 0;
}

int64_t bm_abi_sqlite_prepare(
    int64_t db_h,
    const uint8_t *sql_ptr,
    uint64_t sql_len,
    int32_t *out_rc,
    int32_t *out_ext,
    uint8_t *err_buf,
    uint64_t err_cap,
    uint64_t *out_err_len
) {
    if (out_rc) *out_rc = 0;
    if (out_ext) *out_ext = 0;
    if (out_err_len) *out_err_len = 0;
    if (!ensure_sqlite() || db_h == 0) return 0;
    sqlite3 *db = (sqlite3 *)(uintptr_t)db_h;

    int can_cache = (S.reset && S.clear_bindings && sql_ptr && sql_len > 0 && sql_len <= BM_STMT_CACHE_MAX_SQL);
    int cls = (sql_ptr && sql_len > 0) ? bm_classify_sql(sql_ptr, sql_len) : 0;
    if (cls < 0) {
        bm_stmt_cache_invalidate_db(db);
        can_cache = 0;
    } else if (cls == 0) {
        can_cache = 0;
    }

    uint64_t h = 0;
    if (can_cache) {
        h = bm_fnv1a64(sql_ptr, sql_len);
        pthread_mutex_lock(&bm_stmt_cache_mu);
        for (int i = 0; i < BM_STMT_CACHE_SIZE; i++) {
            bm_stmt_cache_slot *slot = &bm_stmt_cache[i];
            if (slot->db == db && !slot->in_use && slot->stmt &&
                slot->sql_hash == h && slot->sql_len == (size_t)sql_len &&
                memcmp(slot->sql, sql_ptr, (size_t)sql_len) == 0) {
                sqlite3_stmt *cached = slot->stmt;
                slot->in_use = 1;
                slot->lru_tick = ++bm_stmt_cache_clock;
                S.reset(cached);
                S.clear_bindings(cached);
                pthread_mutex_unlock(&bm_stmt_cache_mu);
                return (int64_t)(uintptr_t)cached;
            }
        }
        pthread_mutex_unlock(&bm_stmt_cache_mu);
    }

    sqlite3_stmt *stmt = NULL;
    const char *sql = (sql_ptr && sql_len > 0) ? (const char *)sql_ptr : "";
    int rc = S.prepare_v2(db, sql, (int)sql_len, &stmt, NULL);
    if (rc != BM_SQLITE_OK) {
        if (stmt) S.finalize(stmt);
        if (out_rc) *out_rc = rc;
        if (out_ext && S.extended_errcode) *out_ext = S.extended_errcode(db);
        copy_cstr(S.errmsg(db), err_buf, err_cap, out_err_len);
        return 0;
    }

    if (can_cache && stmt) {
        sqlite3_stmt *evicted = NULL;
        pthread_mutex_lock(&bm_stmt_cache_mu);
        int victim = -1;
        uint64_t best_tick = UINT64_MAX;
        for (int i = 0; i < BM_STMT_CACHE_SIZE; i++) {
            if (!bm_stmt_cache[i].stmt) {
                victim = i;
                break;
            }
            if (!bm_stmt_cache[i].in_use && bm_stmt_cache[i].lru_tick < best_tick) {
                best_tick = bm_stmt_cache[i].lru_tick;
                victim = i;
            }
        }
        if (victim >= 0) {
            evicted = bm_stmt_cache[victim].stmt;
            bm_stmt_cache[victim].db = db;
            bm_stmt_cache[victim].sql_hash = h;
            bm_stmt_cache[victim].sql_len = (size_t)sql_len;
            memcpy(bm_stmt_cache[victim].sql, sql_ptr, (size_t)sql_len);
            bm_stmt_cache[victim].stmt = stmt;
            bm_stmt_cache[victim].in_use = 1;
            bm_stmt_cache[victim].lru_tick = ++bm_stmt_cache_clock;
        }
        pthread_mutex_unlock(&bm_stmt_cache_mu);
        if (evicted) {
            S.finalize(evicted);
        }
    }
    return (int64_t)(uintptr_t)stmt;
}

int32_t bm_abi_sqlite_bind_null(int64_t stmt_h, int32_t idx) {
    if (!ensure_sqlite() || stmt_h == 0) return -1;
    return S.bind_null((sqlite3_stmt *)(uintptr_t)stmt_h, idx);
}

int32_t bm_abi_sqlite_bind_int64(int64_t stmt_h, int32_t idx, int64_t val) {
    if (!ensure_sqlite() || stmt_h == 0) return -1;
    return S.bind_int64((sqlite3_stmt *)(uintptr_t)stmt_h, idx, val);
}

int32_t bm_abi_sqlite_bind_double(int64_t stmt_h, int32_t idx, double val) {
    if (!ensure_sqlite() || stmt_h == 0) return -1;
    return S.bind_double((sqlite3_stmt *)(uintptr_t)stmt_h, idx, val);
}

int32_t bm_abi_sqlite_bind_text(int64_t stmt_h, int32_t idx, const uint8_t *ptr, uint64_t len) {
    if (!ensure_sqlite() || stmt_h == 0) return -1;
    return S.bind_text((sqlite3_stmt *)(uintptr_t)stmt_h, idx, ptr ? (const char *)ptr : "", (int)len, BM_SQLITE_TRANSIENT);
}

int32_t bm_abi_sqlite_bind_blob(int64_t stmt_h, int32_t idx, const uint8_t *ptr, uint64_t len) {
    if (!ensure_sqlite() || stmt_h == 0) return -1;
    return S.bind_blob((sqlite3_stmt *)(uintptr_t)stmt_h, idx, ptr ? (const void *)ptr : "", (int)len, BM_SQLITE_TRANSIENT);
}

int32_t bm_abi_sqlite_step(
    int64_t stmt_h,
    int64_t db_h,
    uint8_t *err_buf,
    uint64_t err_cap,
    uint64_t *out_err_len
) {
    if (out_err_len) *out_err_len = 0;
    if (!ensure_sqlite() || stmt_h == 0) return -1;
    sqlite3_stmt *stmt = (sqlite3_stmt *)(uintptr_t)stmt_h;
    int rc = S.step(stmt);
    if (rc != BM_SQLITE_ROW && rc != BM_SQLITE_DONE && rc != BM_SQLITE_OK) {
        bm_stmt_cache_detach_stmt(stmt);
        if (db_h != 0) {
            copy_cstr(S.errmsg((sqlite3 *)(uintptr_t)db_h), err_buf, err_cap, out_err_len);
        }
    }
    return rc;
}

int64_t bm_abi_sqlite_changes(int64_t db_h) {
    if (!ensure_sqlite() || db_h == 0) return 0;
    return (int64_t)S.changes((sqlite3 *)(uintptr_t)db_h);
}

int32_t bm_abi_sqlite_col_count(int64_t stmt_h) {
    if (!ensure_sqlite() || stmt_h == 0) return 0;
    return S.column_count((sqlite3_stmt *)(uintptr_t)stmt_h);
}

int32_t bm_abi_sqlite_col_name(int64_t stmt_h, int32_t col, uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (!ensure_sqlite() || stmt_h == 0) {
        if (out_len) *out_len = 0;
        return 0;
    }
    copy_cstr(S.column_name((sqlite3_stmt *)(uintptr_t)stmt_h, col), out_buf, out_cap, out_len);
    return 1;
}

int32_t bm_abi_sqlite_col_type(int64_t stmt_h, int32_t col) {
    if (!ensure_sqlite() || stmt_h == 0) return 5;
    return S.column_type((sqlite3_stmt *)(uintptr_t)stmt_h, col);
}

int64_t bm_abi_sqlite_col_int64(int64_t stmt_h, int32_t col) {
    if (!ensure_sqlite() || stmt_h == 0) return 0;
    return S.column_int64((sqlite3_stmt *)(uintptr_t)stmt_h, col);
}

double bm_abi_sqlite_col_double(int64_t stmt_h, int32_t col) {
    if (!ensure_sqlite() || stmt_h == 0) return 0.0;
    return S.column_double((sqlite3_stmt *)(uintptr_t)stmt_h, col);
}

int32_t bm_abi_sqlite_col_bytes_len(int64_t stmt_h, int32_t col) {
    if (!ensure_sqlite() || stmt_h == 0) return 0;
    return S.column_bytes((sqlite3_stmt *)(uintptr_t)stmt_h, col);
}

int32_t bm_abi_sqlite_col_bytes_copy(int64_t stmt_h, int32_t col, int32_t is_blob, uint8_t *out_buf, uint64_t out_cap) {
    if (!ensure_sqlite() || stmt_h == 0) return 0;
    sqlite3_stmt *stmt = (sqlite3_stmt *)(uintptr_t)stmt_h;
    const void *p = is_blob ? S.column_blob(stmt, col) : (const void *)S.column_text(stmt, col);
    int n = S.column_bytes(stmt, col);
    if (n <= 0 || !p) return 0;
    uint64_t cp = (uint64_t)n < out_cap ? (uint64_t)n : out_cap;
    if (out_buf && cp > 0) memcpy(out_buf, p, (size_t)cp);
    return (int32_t)cp;
}

int32_t bm_abi_sqlite_finalize(int64_t stmt_h) {
    if (!ensure_sqlite() || stmt_h == 0) return 0;
    sqlite3_stmt *stmt = (sqlite3_stmt *)(uintptr_t)stmt_h;
    if (S.reset && S.clear_bindings) {
        pthread_mutex_lock(&bm_stmt_cache_mu);
        for (int i = 0; i < BM_STMT_CACHE_SIZE; i++) {
            if (bm_stmt_cache[i].stmt == stmt) {
                S.reset(stmt);
                S.clear_bindings(stmt);
                bm_stmt_cache[i].in_use = 0;
                pthread_mutex_unlock(&bm_stmt_cache_mu);
                return BM_SQLITE_OK;
            }
        }
        pthread_mutex_unlock(&bm_stmt_cache_mu);
    }
    return S.finalize(stmt);
}

int32_t bm_abi_sqlite_errmsg(int64_t db_h, uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (!ensure_sqlite() || db_h == 0) {
        if (out_len) *out_len = 0;
        return 0;
    }
    copy_cstr(S.errmsg((sqlite3 *)(uintptr_t)db_h), out_buf, out_cap, out_len);
    return 1;
}

int32_t bm_abi_sqlite_load_ext(
    int64_t db_h,
    const uint8_t *path_ptr,
    uint64_t path_len,
    uint8_t *err_buf,
    uint64_t err_cap,
    uint64_t *out_err_len
) {
    if (out_err_len) *out_err_len = 0;
    if (!ensure_sqlite() || db_h == 0 || !S.load_extension) return -1;
    sqlite3 *db = (sqlite3 *)(uintptr_t)db_h;
    if (S.db_config) {
        S.db_config(db, BM_SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION, 1, (int *)NULL);
    }
    char *path = (char *)malloc((size_t)path_len + 1);
    if (!path) return -1;
    if (path_len > 0 && path_ptr) memcpy(path, path_ptr, (size_t)path_len);
    path[path_len] = '\0';
    char *err = NULL;
    int rc = S.load_extension(db, path, NULL, &err);
    free(path);
    if (err) {
        copy_cstr(err, err_buf, err_cap, out_err_len);
        if (S.free_fn) S.free_fn(err);
    }
    return rc;
}
