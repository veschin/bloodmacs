/* Charter A (cache_and_native_stack):
 * Clean-room GNU Emacs 32.0.50 C-ABI v32 dynamic module runtime for pkg_l6_ffi.
 *
 * Key cache & native-stack optimizations (including Round 1 polish):
 *  - Persistent L1d-resident struct emacs_env_32 vtable at offset 0 of bm_dynmod_ctx
 *    (C11 6.7.2.1p15), allowing direct (struct bm_dynmod_ctx *)env addressing with
 *    ZERO env->private_members->ctx pointer chasing across 25M+ hot vtable calls.
 *  - Hot control block (env_priv, local_str_buf/len/cap, cached direct C subr pointers)
 *    packed tightly before inline_vals[512], placing the entire active working set
 *    into < 1 KiB of contiguous L1d cache lines.
 *  - 16-byte tagged struct emacs_value_tag (4 handles per 64B cache line) with direct
 *    in-place bump slot writes (2 stores for make_integer/vec_get) and cold-path
 *    noinline helpers so hot vtable functions avoid stack frames and register spills.
 *  - Dirty-flag gated cold arena reset (O(1) 3-store fast reset on hot paths).
 *  - Offset-indexed scratch string arena + zero-copy borrowed input strings
 *    (BM_AUX_EXT_BIT) and zero-copy direct int64_t* vector fast path with transparent
 *    heterogeneous promotion.
 *  - Open-addressed FNV-1a symbol obarray + direct cached C emacs_function dispatch
 *    resolved via genuine defalias during emacs_module_init.
 *  - Reusable user_ptr slot pool with O(1) free list; finalizers run strictly before dlclose.
 */

#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif

#include <emacs-module.h>

#include <dlfcn.h>
#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if defined(__GNUC__) || defined(__clang__)
#define BM_LIKELY(x)   __builtin_expect(!!(x), 1)
#define BM_UNLIKELY(x) __builtin_expect(!!(x), 0)
#define BM_ALIGNED(n)  __attribute__((aligned(n)))
#define BM_COLD        __attribute__((noinline, cold))
#else
#define BM_LIKELY(x)   (x)
#define BM_UNLIKELY(x) (x)
#define BM_ALIGNED(n)
#define BM_COLD
#endif

/* Error codes matching pkg_l6_ffi/API_CONTRACT.txt */
enum {
    BM_ERR_NONE        = 0u,
    BM_ERR_WRONG_TYPE  = 1u,
    BM_ERR_SIGNAL      = 30u,
    BM_ERR_WRONG_ARITY = 31u,
    BM_ERR_MODULE_OPEN = 32u
};

/* Compact 16-byte tagged Lisp handle (4 per 64B cache line). */
enum bm_val_tag {
    BM_TAG_NIL    = 0u,
    BM_TAG_INT    = 1u,
    BM_TAG_FLOAT  = 2u,
    BM_TAG_STR    = 3u,
    BM_TAG_VEC    = 4u,
    BM_TAG_SYM    = 5u,
    BM_TAG_FN     = 6u,
    BM_TAG_UPTR   = 7u,
    BM_TAG_CONS   = 8u,
    BM_TAG_TIME   = 9u,
    BM_TAG_BIGINT = 10u
};

#define BM_AUX_EXT_BIT   0x80000000u
#define BM_AUX_LEN_MASK  0x7FFFFFFFu
#define BM_LOCAL_INLINE  512u
#define BM_GLOBAL_CHUNK  64u

struct emacs_value_tag {
    uint32_t tag;
    uint32_t aux; /* str: bit31=external, low31=len; vec: bit31=i64_slice, low31=len; sym/fn/uptr/time/big: id */
    union {
        int64_t  i;
        double   f;
        uint32_t off;
        const char *ext_str;
        int64_t *i64_vec;
    } u;
};

struct bm_val_chunk {
    struct emacs_value_tag vals[BM_LOCAL_INLINE];
    uint32_t used;
    struct bm_val_chunk *next;
};

struct bm_global_entry {
    struct emacs_value_tag val;
    uint32_t refcount;
    uint32_t next_free;
};

struct bm_global_chunk {
    struct bm_global_entry entries[BM_GLOBAL_CHUNK];
    struct bm_global_chunk *next;
};

struct bm_sym_entry {
    uint32_t name_off;
    uint32_t name_len;
    uint64_t hash;
    int32_t  fn_id;   /* -1 if unbound, else index into ctx->fns */
    uint32_t flags;
};

struct bm_fn_entry {
    ptrdiff_t       min_arity;
    ptrdiff_t       max_arity;
    emacs_function  subr;
    void           *data;
    emacs_finalizer finalizer;
    uint8_t         interactive;
    uint8_t         alive;
};

struct bm_uptr_entry {
    emacs_finalizer fin;
    void           *ptr;
    uint8_t         alive;
};

struct bm_loaded_mod {
    char *path;
    void *dl_handle;
};

struct bm_cons_node {
    struct emacs_value_tag car;
    struct emacs_value_tag cdr;
};

struct bm_bigint_entry {
    int32_t  sign;
    uint32_t count;
    uint32_t limb_off;
};

struct bm_dynmod_ctx;

struct emacs_env_private {
    struct bm_dynmod_ctx   *ctx;
    enum emacs_funcall_exit pending_exit;
    uint32_t                local_count;
    uint8_t                 dirty_cold_arenas;
    struct bm_val_chunk    *overflow_head;
    struct bm_val_chunk    *overflow_cur;
    struct emacs_value_tag  exit_sym;
    struct emacs_value_tag  exit_data;
};

struct emacs_runtime_private {
    emacs_env *env;
};

struct bm_dynmod_ctx {
    /* Offset 0: MUST remain first member for zero-hop (struct bm_dynmod_ctx *)env cast */
    BM_ALIGNED(64) struct emacs_env_32      env;

    /* Hot L1d control lines: env_priv + hot string cursor + cached direct C subr pointers */
    BM_ALIGNED(64) struct emacs_env_private env_priv;
    char                   *local_str_buf;
    uint32_t                local_str_len;
    uint32_t                local_str_cap;
    uint32_t                pad_hot;
    emacs_function          subr_abi_version;
    void                   *data_abi_version;
    emacs_function          subr_str_upper;
    void                   *data_str_upper;
    emacs_function          subr_vec_sum_scale;
    void                   *data_vec_sum_scale;
    emacs_function          subr_uptr_create;
    void                   *data_uptr_create;
    emacs_function          subr_fin_count;
    void                   *data_fin_count;

    /* Hot L1d 512-slot inline value bump arena (4 handles per 64B cache line) */
    BM_ALIGNED(64) struct emacs_value_tag   inline_vals[BM_LOCAL_INLINE];

    /* Cold per-call bump arenas (touched only when dirty_cold_arenas != 0) */
    struct emacs_value_tag *local_vec_vals;
    uint32_t                local_vec_len;
    uint32_t                local_vec_cap;

    struct bm_cons_node    *local_cons;
    uint32_t                local_cons_len;
    uint32_t                local_cons_cap;

    struct timespec        *local_times;
    uint32_t                local_times_len;
    uint32_t                local_times_cap;

    struct bm_bigint_entry *local_bigs;
    uint32_t                local_bigs_len;
    uint32_t                local_bigs_cap;
    emacs_limb_t           *local_limbs;
    uint32_t                local_limbs_len;
    uint32_t                local_limbs_cap;

    /* Last string overflow spillover buffer (used only when result > Blood out_cap) */
    char                   *last_str_buf;
    uint32_t                last_str_len;
    uint32_t                last_str_cap;

    /* Stable chunked global reference pool */
    struct bm_global_chunk *global_head;
    uint32_t                global_count;
    uint32_t                global_free_head; /* UINT32_MAX = empty */

    /* Open-addressed symbol obarray */
    struct bm_sym_entry    *syms;
    uint32_t                sym_len;
    uint32_t                sym_cap;
    char                   *sym_names;
    uint32_t                sym_names_len;
    uint32_t                sym_names_cap;
    uint32_t               *ob_slots;
    uint32_t                ob_mask;

    /* Registered C module functions */
    struct bm_fn_entry     *fns;
    uint32_t                fn_len;
    uint32_t                fn_cap;

    /* Live user_ptr registry with O(1) free list */
    struct bm_uptr_entry   *uptrs;
    uint32_t                uptr_len;
    uint32_t                uptr_cap;
    uint32_t               *uptr_free;
    uint32_t                uptr_free_len;
    uint32_t                uptr_free_cap;

    /* Loaded dynamic modules (for idempotence + clean dlclose) */
    struct bm_loaded_mod   *mods;
    uint32_t                mod_len;
    uint32_t                mod_cap;

    /* Pre-interned well-known symbol IDs */
    uint32_t sym_nil;
    uint32_t sym_t;
    uint32_t sym_defalias;
    uint32_t sym_provide;
    uint32_t sym_list;
    uint32_t sym_cons;
    uint32_t sym_car;
    uint32_t sym_cdr;
    uint32_t sym_fboundp;
    uint32_t sym_symbol_function;
    uint32_t sym_symbol_name;
    uint32_t sym_vector;
    uint32_t sym_length;
    uint32_t sym_error;
    uint32_t sym_wrong_type_argument;
    uint32_t sym_wrong_number_of_arguments;
    uint32_t sym_args_out_of_range;
    uint32_t sym_overflow_error;
    uint32_t sym_memory_buffer_too_small;
    uint32_t sym_invalid_arity;
    uint32_t sym_module_open_failed;
    uint32_t sym_integer;
    uint32_t sym_float;
    uint32_t sym_string;
    uint32_t sym_sym_type;
    uint32_t sym_module_function;
    uint32_t sym_user_ptr;

    /* Direct cached fn_ids populated via genuine defalias during module_load */
    int32_t fn_abi_version;
    int32_t fn_str_upper;
    int32_t fn_vec_sum_scale;
    int32_t fn_uptr_create;
    int32_t fn_fin_count;
    int32_t fn_signal_error;
};

#if defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L
_Static_assert(offsetof(struct bm_dynmod_ctx, env) == 0,
               "bm_dynmod_ctx.env must be at offset 0");
#endif

typedef struct {
    int64_t  val;
    uint64_t out_len;
} bm_call_out_t;

static inline struct bm_dynmod_ctx *
bm_ctx_from_env(emacs_env *env)
{
    return (struct bm_dynmod_ctx *)env;
}

/* ------------------------------------------------------------------------- */
/* FNV-1a Hash & Symbol Obarray                                              */
/* ------------------------------------------------------------------------- */

static uint64_t
bm_hash_bytes(const char *s, size_t n)
{
    uint64_t h = 14695981039346656037ULL;
    for (size_t i = 0; i < n; i++) {
        h ^= (uint64_t)(unsigned char)s[i];
        h *= 1099511628211ULL;
    }
    return h ? h : 1ULL;
}

static bool
bm_ob_grow(struct bm_dynmod_ctx *ctx)
{
    uint32_t new_cap = (ctx->ob_mask + 1u) * 2u;
    uint32_t *ns = (uint32_t *)malloc((size_t)new_cap * sizeof(uint32_t));
    if (!ns) return false;
    memset(ns, 0xFF, (size_t)new_cap * sizeof(uint32_t));
    uint32_t new_mask = new_cap - 1u;
    for (uint32_t i = 0; i < ctx->sym_len; i++) {
        uint32_t slot = (uint32_t)ctx->syms[i].hash & new_mask;
        while (ns[slot] != UINT32_MAX) {
            slot = (slot + 1u) & new_mask;
        }
        ns[slot] = i;
    }
    free(ctx->ob_slots);
    ctx->ob_slots = ns;
    ctx->ob_mask = new_mask;
    return true;
}

static uint32_t
bm_intern_raw(struct bm_dynmod_ctx *ctx, const char *name, size_t nlen)
{
    uint64_t h = bm_hash_bytes(name, nlen);
    uint32_t mask = ctx->ob_mask;
    uint32_t slot = (uint32_t)h & mask;
    for (;;) {
        uint32_t id = ctx->ob_slots[slot];
        if (id == UINT32_MAX) break;
        struct bm_sym_entry *e = &ctx->syms[id];
        if (e->hash == h && e->name_len == (uint32_t)nlen &&
            memcmp(ctx->sym_names + e->name_off, name, nlen) == 0) {
            return id;
        }
        slot = (slot + 1u) & mask;
    }

    if ((ctx->sym_len + 1u) * 10u >= (ctx->ob_mask + 1u) * 7u) {
        if (!bm_ob_grow(ctx)) return ctx->sym_nil;
    }
    if (ctx->sym_len >= ctx->sym_cap) {
        uint32_t nc = ctx->sym_cap ? ctx->sym_cap * 2u : 128u;
        struct bm_sym_entry *ns = (struct bm_sym_entry *)realloc(
            ctx->syms, (size_t)nc * sizeof(struct bm_sym_entry));
        if (!ns) return ctx->sym_nil;
        ctx->syms = ns;
        ctx->sym_cap = nc;
    }
    uint32_t need_bytes = ctx->sym_names_len + (uint32_t)nlen + 1u;
    if (need_bytes > ctx->sym_names_cap) {
        uint32_t nc = ctx->sym_names_cap ? ctx->sym_names_cap * 2u : 2048u;
        while (nc < need_bytes) nc *= 2u;
        char *nb = (char *)realloc(ctx->sym_names, (size_t)nc);
        if (!nb) return ctx->sym_nil;
        ctx->sym_names = nb;
        ctx->sym_names_cap = nc;
    }

    uint32_t off = ctx->sym_names_len;
    if (nlen > 0) memcpy(ctx->sym_names + off, name, nlen);
    ctx->sym_names[off + nlen] = '\0';
    ctx->sym_names_len = off + (uint32_t)nlen + 1u;

    uint32_t new_id = ctx->sym_len++;
    ctx->syms[new_id].name_off = off;
    ctx->syms[new_id].name_len = (uint32_t)nlen;
    ctx->syms[new_id].hash = h;
    ctx->syms[new_id].fn_id = -1;
    ctx->syms[new_id].flags = 0u;

    mask = ctx->ob_mask;
    slot = (uint32_t)h & mask;
    while (ctx->ob_slots[slot] != UINT32_MAX) {
        slot = (slot + 1u) & mask;
    }
    ctx->ob_slots[slot] = new_id;
    return new_id;
}

static uint32_t
bm_intern_cstr(struct bm_dynmod_ctx *ctx, const char *name)
{
    return bm_intern_raw(ctx, name, strlen(name));
}

/* ------------------------------------------------------------------------- */
/* Local Handle Arena & Non-Local Exit Helpers                               */
/* ------------------------------------------------------------------------- */

static BM_COLD struct emacs_value_tag *
bm_alloc_local_slow(struct bm_dynmod_ctx *ctx)
{
    struct emacs_env_private *p = &ctx->env_priv;
    struct bm_val_chunk *cur = p->overflow_cur;
    if (!cur || cur->used >= BM_LOCAL_INLINE) {
        struct bm_val_chunk *ch = (struct bm_val_chunk *)malloc(sizeof(struct bm_val_chunk));
        if (!ch) return NULL;
        ch->used = 0u;
        ch->next = NULL;
        if (!p->overflow_head) {
            p->overflow_head = ch;
        } else {
            p->overflow_cur->next = ch;
        }
        p->overflow_cur = ch;
        p->dirty_cold_arenas = 1u;
        cur = ch;
    }
    return &cur->vals[cur->used++];
}

static inline emacs_value
bm_alloc_local(struct bm_dynmod_ctx *ctx, struct emacs_value_tag v)
{
    uint32_t idx = ctx->env_priv.local_count;
    if (BM_LIKELY(idx < BM_LOCAL_INLINE)) {
        ctx->env_priv.local_count = idx + 1u;
        ctx->inline_vals[idx] = v;
        return &ctx->inline_vals[idx];
    }
    struct emacs_value_tag *slot = bm_alloc_local_slow(ctx);
    if (!slot) return NULL;
    *slot = v;
    return slot;
}

static BM_COLD void
bm_free_overflow_chunks(struct emacs_env_private *p)
{
    struct bm_val_chunk *ch = p->overflow_head;
    while (ch) {
        struct bm_val_chunk *nxt = ch->next;
        free(ch);
        ch = nxt;
    }
    p->overflow_head = NULL;
    p->overflow_cur = NULL;
}

static BM_COLD void
bm_reset_cold_arenas(struct bm_dynmod_ctx *ctx)
{
    struct emacs_env_private *p = &ctx->env_priv;
    if (p->overflow_head != NULL) {
        bm_free_overflow_chunks(p);
    }
    ctx->local_vec_len = 0u;
    ctx->local_cons_len = 0u;
    ctx->local_times_len = 0u;
    ctx->local_bigs_len = 0u;
    ctx->local_limbs_len = 0u;
    p->dirty_cold_arenas = 0u;
}

static inline void
bm_reset_local_frame(struct bm_dynmod_ctx *ctx)
{
    ctx->env_priv.local_count = 0u;
    ctx->env_priv.pending_exit = emacs_funcall_exit_return;
    ctx->local_str_len = 0u;
    if (BM_UNLIKELY(ctx->env_priv.dirty_cold_arenas != 0u)) {
        bm_reset_cold_arenas(ctx);
    }
}

static inline struct emacs_value_tag
bm_make_nil_tag(void)
{
    struct emacs_value_tag v;
    v.tag = BM_TAG_NIL;
    v.aux = 0u;
    v.u.i = 0;
    return v;
}

static inline struct emacs_value_tag
bm_make_int_tag(int64_t n)
{
    struct emacs_value_tag v;
    v.tag = BM_TAG_INT;
    v.aux = 0u;
    v.u.i = n;
    return v;
}

static inline struct emacs_value_tag
bm_make_sym_tag(uint32_t sym_id)
{
    struct emacs_value_tag v;
    v.tag = BM_TAG_SYM;
    v.aux = sym_id;
    v.u.i = 0;
    return v;
}

static BM_COLD void
bm_set_signal_sym(struct bm_dynmod_ctx *ctx, uint32_t sym_id, struct emacs_value_tag data)
{
    struct emacs_env_private *p = &ctx->env_priv;
    if (p->pending_exit == emacs_funcall_exit_return) {
        p->pending_exit = emacs_funcall_exit_signal;
        p->exit_sym.tag = BM_TAG_SYM;
        p->exit_sym.aux = sym_id;
        p->exit_sym.u.i = 0;
        p->exit_data = data;
    }
}

static BM_COLD uint32_t
bm_grow_str_buf(struct bm_dynmod_ctx *ctx, uint32_t need)
{
    uint32_t nc = ctx->local_str_cap ? ctx->local_str_cap * 2u : 4096u;
    while (nc < need) nc *= 2u;
    char *nb = (char *)realloc(ctx->local_str_buf, (size_t)nc);
    if (!nb) return 0u;
    ctx->local_str_buf = nb;
    ctx->local_str_cap = nc;
    return 1u;
}

static inline uint32_t
bm_alloc_str_bytes(struct bm_dynmod_ctx *ctx, const char *src, uint32_t len)
{
    uint32_t off = ctx->local_str_len;
    uint32_t need = off + len + 1u;
    if (BM_UNLIKELY(need > ctx->local_str_cap)) {
        if (!bm_grow_str_buf(ctx, need)) return UINT32_MAX;
    }
    if (len > 0u && src != NULL) {
        memcpy(ctx->local_str_buf + off, src, (size_t)len);
    }
    ctx->local_str_buf[off + len] = '\0';
    ctx->local_str_len = need;
    return off;
}

static uint32_t
bm_alloc_cons_node(struct bm_dynmod_ctx *ctx, struct emacs_value_tag car, struct emacs_value_tag cdr)
{
    if (BM_UNLIKELY(ctx->local_cons_len >= ctx->local_cons_cap)) {
        uint32_t nc = ctx->local_cons_cap ? ctx->local_cons_cap * 2u : 64u;
        struct bm_cons_node *nb = (struct bm_cons_node *)realloc(
            ctx->local_cons, (size_t)nc * sizeof(struct bm_cons_node));
        if (!nb) return UINT32_MAX;
        ctx->local_cons = nb;
        ctx->local_cons_cap = nc;
    }
    ctx->env_priv.dirty_cold_arenas = 1u;
    uint32_t idx = ctx->local_cons_len++;
    ctx->local_cons[idx].car = car;
    ctx->local_cons[idx].cdr = cdr;
    return idx;
}

static BM_COLD uint32_t
bm_map_exit_err_slow(const struct bm_dynmod_ctx *ctx)
{
    const struct emacs_env_private *p = &ctx->env_priv;
    if (p->pending_exit == emacs_funcall_exit_signal && p->exit_sym.tag == BM_TAG_SYM) {
        uint32_t sid = p->exit_sym.aux;
        if (sid == ctx->sym_wrong_type_argument) {
            return BM_ERR_WRONG_TYPE;
        }
        if (sid == ctx->sym_wrong_number_of_arguments) {
            return BM_ERR_WRONG_ARITY;
        }
        if (sid == ctx->sym_module_open_failed) {
            return BM_ERR_MODULE_OPEN;
        }
    }
    return BM_ERR_SIGNAL;
}

static inline uint32_t
bm_map_exit_err(const struct bm_dynmod_ctx *ctx)
{
    if (BM_LIKELY(ctx->env_priv.pending_exit == emacs_funcall_exit_return)) {
        return BM_ERR_NONE;
    }
    return bm_map_exit_err_slow(ctx);
}

/* ------------------------------------------------------------------------- */
/* Complete GNU Emacs 32.0.50 emacs_env_32 Vtable Callbacks                  */
/* ------------------------------------------------------------------------- */

static emacs_env *
bm_rt_get_environment(struct emacs_runtime *runtime)
{
    return runtime->private_members->env;
}

static enum emacs_funcall_exit
bm_env_non_local_exit_check(emacs_env *env)
{
    return bm_ctx_from_env(env)->env_priv.pending_exit;
}

static void
bm_env_non_local_exit_clear(emacs_env *env)
{
    bm_ctx_from_env(env)->env_priv.pending_exit = emacs_funcall_exit_return;
}

static enum emacs_funcall_exit
bm_env_non_local_exit_get(emacs_env *env, emacs_value *symbol, emacs_value *data)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    struct emacs_env_private *p = &ctx->env_priv;
    enum emacs_funcall_exit ret = p->pending_exit;
    if (ret != emacs_funcall_exit_return) {
        *symbol = bm_alloc_local(ctx, p->exit_sym);
        *data = bm_alloc_local(ctx, p->exit_data);
    }
    return ret;
}

static void
bm_env_non_local_exit_signal(emacs_env *env, emacs_value symbol, emacs_value data)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    struct emacs_env_private *p = &ctx->env_priv;
    if (p->pending_exit == emacs_funcall_exit_return) {
        p->pending_exit = emacs_funcall_exit_signal;
        p->exit_sym = symbol ? *symbol : bm_make_sym_tag(ctx->sym_error);
        p->exit_data = data ? *data : bm_make_nil_tag();
    }
}

static void
bm_env_non_local_exit_throw(emacs_env *env, emacs_value tag, emacs_value value)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    struct emacs_env_private *p = &ctx->env_priv;
    if (p->pending_exit == emacs_funcall_exit_return) {
        p->pending_exit = emacs_funcall_exit_throw;
        p->exit_sym = tag ? *tag : bm_make_nil_tag();
        p->exit_data = value ? *value : bm_make_nil_tag();
    }
}

static struct bm_global_entry *
bm_global_entry_at(struct bm_dynmod_ctx *ctx, uint32_t gidx)
{
    uint32_t chunk_i = gidx / BM_GLOBAL_CHUNK;
    uint32_t slot_i = gidx % BM_GLOBAL_CHUNK;
    struct bm_global_chunk *ch = ctx->global_head;
    while (ch && chunk_i > 0u) {
        ch = ch->next;
        chunk_i--;
    }
    return ch ? &ch->entries[slot_i] : NULL;
}

static emacs_value
bm_env_make_global_ref(emacs_env *env, emacs_value value)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    struct emacs_value_tag v = value ? *value : bm_make_nil_tag();

    if (ctx->global_free_head != UINT32_MAX) {
        uint32_t idx = ctx->global_free_head;
        struct bm_global_entry *ge = bm_global_entry_at(ctx, idx);
        if (ge) {
            ctx->global_free_head = ge->next_free;
            ge->val = v;
            ge->refcount = 1u;
            ge->next_free = UINT32_MAX;
            return &ge->val;
        }
    }

    uint32_t new_idx = ctx->global_count;
    uint32_t chunk_i = new_idx / BM_GLOBAL_CHUNK;
    uint32_t slot_i = new_idx % BM_GLOBAL_CHUNK;
    struct bm_global_chunk **pp = &ctx->global_head;
    for (uint32_t c = 0; c < chunk_i; c++) {
        if (!*pp) break;
        pp = &(*pp)->next;
    }
    if (!*pp) {
        struct bm_global_chunk *ch = (struct bm_global_chunk *)calloc(1u, sizeof(struct bm_global_chunk));
        if (!ch) {
            bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
            return NULL;
        }
        *pp = ch;
    }
    ctx->global_count = new_idx + 1u;
    struct bm_global_entry *ge = &(*pp)->entries[slot_i];
    ge->val = v;
    ge->refcount = 1u;
    ge->next_free = UINT32_MAX;
    return &ge->val;
}

static void
bm_env_free_global_ref(emacs_env *env, emacs_value global_value)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return;
    if (!global_value) return;
    uint32_t base = 0u;
    for (struct bm_global_chunk *ch = ctx->global_head; ch != NULL; ch = ch->next) {
        for (uint32_t i = 0u; i < BM_GLOBAL_CHUNK; i++) {
            if (&ch->entries[i].val == global_value) {
                if (ch->entries[i].refcount > 0u) {
                    ch->entries[i].refcount--;
                    if (ch->entries[i].refcount == 0u) {
                        ch->entries[i].next_free = ctx->global_free_head;
                        ctx->global_free_head = base + i;
                    }
                }
                return;
            }
        }
        base += BM_GLOBAL_CHUNK;
    }
}

static emacs_value
bm_env_make_function(emacs_env *env, ptrdiff_t min_arity, ptrdiff_t max_arity,
                     emacs_function func, const char *docstring, void *data)
{
    (void)docstring;
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;

    if (min_arity < 0 ||
        (max_arity < 0 ? (max_arity != emacs_variadic_function) : (min_arity > max_arity))) {
        bm_set_signal_sym(ctx, ctx->sym_invalid_arity, bm_make_nil_tag());
        return NULL;
    }

    if (ctx->fn_len >= ctx->fn_cap) {
        uint32_t nc = ctx->fn_cap ? ctx->fn_cap * 2u : 32u;
        struct bm_fn_entry *nf = (struct bm_fn_entry *)realloc(
            ctx->fns, (size_t)nc * sizeof(struct bm_fn_entry));
        if (!nf) {
            bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
            return NULL;
        }
        ctx->fns = nf;
        ctx->fn_cap = nc;
    }
    uint32_t id = ctx->fn_len++;
    ctx->fns[id].min_arity = min_arity;
    ctx->fns[id].max_arity = max_arity;
    ctx->fns[id].subr = func;
    ctx->fns[id].data = data;
    ctx->fns[id].finalizer = NULL;
    ctx->fns[id].interactive = 0u;
    ctx->fns[id].alive = 1u;

    struct emacs_value_tag v;
    v.tag = BM_TAG_FN;
    v.aux = id;
    v.u.i = 0;
    return bm_alloc_local(ctx, v);
}

static emacs_value
bm_invoke_fn_entry(struct bm_dynmod_ctx *ctx, uint32_t fn_id,
                   ptrdiff_t nargs, emacs_value *args)
{
    if (fn_id >= ctx->fn_len || !ctx->fns[fn_id].alive) {
        bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
        return NULL;
    }
    struct bm_fn_entry *fe = &ctx->fns[fn_id];
    if (nargs < fe->min_arity ||
        (fe->max_arity != emacs_variadic_function && nargs > fe->max_arity)) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_number_of_arguments, bm_make_int_tag((int64_t)nargs));
        return NULL;
    }
    return fe->subr(&ctx->env, nargs, args, fe->data);
}

static emacs_value
bm_env_funcall(emacs_env *env, emacs_value func, ptrdiff_t nargs, emacs_value *args)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    if (!func) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return NULL;
    }

    if (func->tag == BM_TAG_FN) {
        return bm_invoke_fn_entry(ctx, func->aux, nargs, args);
    }

    if (func->tag == BM_TAG_SYM) {
        uint32_t sid = func->aux;
        if (sid == ctx->sym_defalias) {
            if (nargs < 2 || !args[0] || args[0]->tag != BM_TAG_SYM || !args[1] || args[1]->tag != BM_TAG_FN) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
                return NULL;
            }
            uint32_t target_sym = args[0]->aux;
            if (target_sym < ctx->sym_len) {
                ctx->syms[target_sym].fn_id = (int32_t)args[1]->aux;
            }
            return args[1];
        }
        if (sid == ctx->sym_provide) {
            if (nargs < 1 || !args[0]) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_number_of_arguments, bm_make_int_tag((int64_t)nargs));
                return NULL;
            }
            return args[0];
        }
        if (sid == ctx->sym_list) {
            struct emacs_value_tag acc = bm_make_nil_tag();
            for (ptrdiff_t i = nargs - 1; i >= 0; i--) {
                struct emacs_value_tag elem = args[i] ? *args[i] : bm_make_nil_tag();
                uint32_t ci = bm_alloc_cons_node(ctx, elem, acc);
                if (ci == UINT32_MAX) {
                    bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
                    return NULL;
                }
                acc.tag = BM_TAG_CONS;
                acc.aux = ci;
                acc.u.i = 0;
            }
            return bm_alloc_local(ctx, acc);
        }
        if (sid == ctx->sym_cons) {
            if (nargs != 2) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_number_of_arguments, bm_make_int_tag((int64_t)nargs));
                return NULL;
            }
            uint32_t ci = bm_alloc_cons_node(ctx, args[0] ? *args[0] : bm_make_nil_tag(),
                                             args[1] ? *args[1] : bm_make_nil_tag());
            if (ci == UINT32_MAX) {
                bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
                return NULL;
            }
            struct emacs_value_tag v;
            v.tag = BM_TAG_CONS;
            v.aux = ci;
            v.u.i = 0;
            return bm_alloc_local(ctx, v);
        }
        if (sid == ctx->sym_car || sid == ctx->sym_cdr) {
            if (nargs != 1) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_number_of_arguments, bm_make_int_tag((int64_t)nargs));
                return NULL;
            }
            if (!args[0] || args[0]->tag == BM_TAG_NIL ||
                (args[0]->tag == BM_TAG_SYM && args[0]->aux == ctx->sym_nil)) {
                return bm_alloc_local(ctx, bm_make_nil_tag());
            }
            if (args[0]->tag != BM_TAG_CONS || args[0]->aux >= ctx->local_cons_len) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
                return NULL;
            }
            struct bm_cons_node *cn = &ctx->local_cons[args[0]->aux];
            return bm_alloc_local(ctx, (sid == ctx->sym_car) ? cn->car : cn->cdr);
        }
        if (sid == ctx->sym_fboundp) {
            if (nargs != 1 || !args[0] || args[0]->tag != BM_TAG_SYM) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
                return NULL;
            }
            uint32_t q = args[0]->aux;
            bool bound = (q < ctx->sym_len && ctx->syms[q].fn_id >= 0);
            return bm_alloc_local(ctx, bound ? bm_make_sym_tag(ctx->sym_t) : bm_make_nil_tag());
        }
        if (sid == ctx->sym_symbol_function) {
            if (nargs != 1 || !args[0] || args[0]->tag != BM_TAG_SYM) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
                return NULL;
            }
            uint32_t q = args[0]->aux;
            if (q < ctx->sym_len && ctx->syms[q].fn_id >= 0) {
                struct emacs_value_tag v;
                v.tag = BM_TAG_FN;
                v.aux = (uint32_t)ctx->syms[q].fn_id;
                v.u.i = 0;
                return bm_alloc_local(ctx, v);
            }
            return bm_alloc_local(ctx, bm_make_nil_tag());
        }
        if (sid == ctx->sym_symbol_name) {
            if (nargs != 1 || !args[0] || args[0]->tag != BM_TAG_SYM) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
                return NULL;
            }
            uint32_t q = args[0]->aux;
            const char *s = ctx->sym_names + ctx->syms[q].name_off;
            uint32_t slen = ctx->syms[q].name_len;
            uint32_t off = bm_alloc_str_bytes(ctx, s, slen);
            if (off == UINT32_MAX) {
                bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
                return NULL;
            }
            struct emacs_value_tag v;
            v.tag = BM_TAG_STR;
            v.aux = slen;
            v.u.off = off;
            return bm_alloc_local(ctx, v);
        }
        if (sid == ctx->sym_vector) {
            uint32_t n = (nargs > 0) ? (uint32_t)nargs : 0u;
            uint32_t need = ctx->local_vec_len + n;
            if (need > ctx->local_vec_cap) {
                uint32_t nc = ctx->local_vec_cap ? ctx->local_vec_cap * 2u : 64u;
                while (nc < need) nc *= 2u;
                struct emacs_value_tag *nv = (struct emacs_value_tag *)realloc(
                    ctx->local_vec_vals, (size_t)nc * sizeof(struct emacs_value_tag));
                if (!nv) {
                    bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
                    return NULL;
                }
                ctx->local_vec_vals = nv;
                ctx->local_vec_cap = nc;
            }
            ctx->env_priv.dirty_cold_arenas = 1u;
            uint32_t off = ctx->local_vec_len;
            for (uint32_t i = 0u; i < n; i++) {
                ctx->local_vec_vals[off + i] = args[i] ? *args[i] : bm_make_nil_tag();
            }
            ctx->local_vec_len = off + n;
            struct emacs_value_tag v;
            v.tag = BM_TAG_VEC;
            v.aux = n;
            v.u.off = off;
            return bm_alloc_local(ctx, v);
        }
        if (sid == ctx->sym_length) {
            if (nargs != 1 || !args[0]) {
                bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
                return NULL;
            }
            if (args[0]->tag == BM_TAG_STR || args[0]->tag == BM_TAG_VEC) {
                return bm_alloc_local(ctx, bm_make_int_tag((int64_t)(args[0]->aux & BM_AUX_LEN_MASK)));
            }
            if (args[0]->tag == BM_TAG_NIL || (args[0]->tag == BM_TAG_SYM && args[0]->aux == ctx->sym_nil)) {
                return bm_alloc_local(ctx, bm_make_int_tag(0));
            }
            if (args[0]->tag == BM_TAG_CONS) {
                int64_t cnt = 0;
                struct emacs_value_tag cur = *args[0];
                while (cur.tag == BM_TAG_CONS && cur.aux < ctx->local_cons_len) {
                    cnt++;
                    cur = ctx->local_cons[cur.aux].cdr;
                }
                return bm_alloc_local(ctx, bm_make_int_tag(cnt));
            }
            bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
            return NULL;
        }
        if (sid < ctx->sym_len && ctx->syms[sid].fn_id >= 0) {
            return bm_invoke_fn_entry(ctx, (uint32_t)ctx->syms[sid].fn_id, nargs, args);
        }
    }

    bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
    return NULL;
}

static emacs_value
bm_env_intern(emacs_env *env, const char *name)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    uint32_t sid = bm_intern_cstr(ctx, name);
    return bm_alloc_local(ctx, bm_make_sym_tag(sid));
}

static emacs_value
bm_env_type_of(emacs_env *env, emacs_value arg)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    uint32_t tsym = ctx->sym_sym_type;
    if (arg) {
        switch (arg->tag) {
            case BM_TAG_INT:
            case BM_TAG_BIGINT: tsym = ctx->sym_integer; break;
            case BM_TAG_FLOAT:  tsym = ctx->sym_float; break;
            case BM_TAG_STR:    tsym = ctx->sym_string; break;
            case BM_TAG_VEC:    tsym = ctx->sym_vector; break;
            case BM_TAG_CONS:   tsym = ctx->sym_cons; break;
            case BM_TAG_FN:     tsym = ctx->sym_module_function; break;
            case BM_TAG_UPTR:   tsym = ctx->sym_user_ptr; break;
            case BM_TAG_NIL:
            case BM_TAG_SYM:
            default:            tsym = ctx->sym_sym_type; break;
        }
    }
    return bm_alloc_local(ctx, bm_make_sym_tag(tsym));
}

static bool
bm_env_is_not_nil(emacs_env *env, emacs_value arg)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return false;
    if (!arg) return false;
    if (arg->tag == BM_TAG_NIL) return false;
    if (arg->tag == BM_TAG_SYM && arg->aux == ctx->sym_nil) return false;
    return true;
}

static bool
bm_env_eq(emacs_env *env, emacs_value a, emacs_value b)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return false;
    if (a == b) return true;
    bool a_nil = (!a || a->tag == BM_TAG_NIL || (a->tag == BM_TAG_SYM && a->aux == ctx->sym_nil));
    bool b_nil = (!b || b->tag == BM_TAG_NIL || (b->tag == BM_TAG_SYM && b->aux == ctx->sym_nil));
    if (a_nil || b_nil) return a_nil == b_nil;
    if (a->tag != b->tag) return false;
    switch (a->tag) {
        case BM_TAG_INT:  return a->u.i == b->u.i;
        case BM_TAG_SYM:
        case BM_TAG_FN:
        case BM_TAG_UPTR:
        case BM_TAG_CONS: return a->aux == b->aux;
        default:          return a == b;
    }
}

static BM_COLD intmax_t
bm_extract_integer_slow(struct bm_dynmod_ctx *ctx)
{
    if (ctx->env_priv.pending_exit == emacs_funcall_exit_return) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
    }
    return 0;
}

static intmax_t
bm_env_extract_integer(emacs_env *env, emacs_value arg)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_LIKELY(ctx->env_priv.pending_exit == emacs_funcall_exit_return &&
                  arg != NULL && arg->tag == BM_TAG_INT)) {
        return (intmax_t)arg->u.i;
    }
    return bm_extract_integer_slow(ctx);
}

static BM_COLD emacs_value
bm_make_integer_slow(struct bm_dynmod_ctx *ctx, intmax_t n)
{
    if (ctx->env_priv.pending_exit != emacs_funcall_exit_return) return NULL;
    struct emacs_value_tag *slot = bm_alloc_local_slow(ctx);
    if (!slot) return NULL;
    slot->tag = BM_TAG_INT;
    slot->aux = 0u;
    slot->u.i = (int64_t)n;
    return slot;
}

static emacs_value
bm_env_make_integer(emacs_env *env, intmax_t n)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    uint32_t idx = ctx->env_priv.local_count;
    if (BM_LIKELY(ctx->env_priv.pending_exit == emacs_funcall_exit_return &&
                  idx < BM_LOCAL_INLINE)) {
        ctx->env_priv.local_count = idx + 1u;
        struct emacs_value_tag *slot = &ctx->inline_vals[idx];
        slot->tag = BM_TAG_INT;
        slot->aux = 0u;
        slot->u.i = (int64_t)n;
        return slot;
    }
    return bm_make_integer_slow(ctx, n);
}

static double
bm_env_extract_float(emacs_env *env, emacs_value arg)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return 0.0;
    if (BM_LIKELY(arg != NULL && arg->tag == BM_TAG_FLOAT)) {
        return arg->u.f;
    }
    bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
    return 0.0;
}

static emacs_value
bm_env_make_float(emacs_env *env, double d)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    struct emacs_value_tag v;
    v.tag = BM_TAG_FLOAT;
    v.aux = 0u;
    v.u.f = d;
    return bm_alloc_local(ctx, v);
}

static BM_COLD bool
bm_copy_string_err(struct bm_dynmod_ctx *ctx, uint32_t sym_id, int64_t arg)
{
    if (ctx->env_priv.pending_exit == emacs_funcall_exit_return) {
        bm_set_signal_sym(ctx, sym_id, bm_make_int_tag(arg));
    }
    return false;
}

static bool
bm_env_copy_string_contents(emacs_env *env, emacs_value value, char *buf, ptrdiff_t *len)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return false;
    if (BM_UNLIKELY(!value || value->tag != BM_TAG_STR)) {
        return bm_copy_string_err(ctx, ctx->sym_wrong_type_argument, 0);
    }
    uint32_t slen = value->aux & BM_AUX_LEN_MASK;
    ptrdiff_t required = (ptrdiff_t)slen + 1;
    if (buf == NULL) {
        *len = required;
        return true;
    }
    if (BM_UNLIKELY(*len < required)) {
        *len = required;
        return bm_copy_string_err(ctx, ctx->sym_memory_buffer_too_small, (int64_t)required);
    }
    const char *src = (value->aux & BM_AUX_EXT_BIT)
        ? value->u.ext_str
        : (ctx->local_str_buf + value->u.off);
    if (slen > 0u) {
        memcpy(buf, src, (size_t)slen);
    }
    buf[slen] = '\0';
    *len = required;
    return true;
}

static emacs_value
bm_env_make_string(emacs_env *env, const char *str, ptrdiff_t len)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    if (BM_UNLIKELY(len < 0 || (uint64_t)len > (uint64_t)BM_AUX_LEN_MASK)) {
        bm_set_signal_sym(ctx, ctx->sym_overflow_error, bm_make_nil_tag());
        return NULL;
    }
    uint32_t ulen = (uint32_t)len;
    uint32_t off = bm_alloc_str_bytes(ctx, str, ulen);
    if (BM_UNLIKELY(off == UINT32_MAX)) {
        bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
        return NULL;
    }
    uint32_t idx = ctx->env_priv.local_count;
    if (BM_LIKELY(idx < BM_LOCAL_INLINE)) {
        ctx->env_priv.local_count = idx + 1u;
        struct emacs_value_tag *slot = &ctx->inline_vals[idx];
        slot->tag = BM_TAG_STR;
        slot->aux = ulen;
        slot->u.off = off;
        return slot;
    }
    struct emacs_value_tag *slot = bm_alloc_local_slow(ctx);
    if (!slot) return NULL;
    slot->tag = BM_TAG_STR;
    slot->aux = ulen;
    slot->u.off = off;
    return slot;
}

static emacs_value
bm_env_make_unibyte_string(emacs_env *env, const char *str, ptrdiff_t len)
{
    return bm_env_make_string(env, str, len);
}

static emacs_value
bm_env_make_user_ptr(emacs_env *env, emacs_finalizer fin, void *ptr)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;

    uint32_t uid;
    if (ctx->uptr_free_len > 0u) {
        uid = ctx->uptr_free[--ctx->uptr_free_len];
    } else {
        if (ctx->uptr_len >= ctx->uptr_cap) {
            uint32_t nc = ctx->uptr_cap ? ctx->uptr_cap * 2u : 64u;
            struct bm_uptr_entry *nu = (struct bm_uptr_entry *)realloc(
                ctx->uptrs, (size_t)nc * sizeof(struct bm_uptr_entry));
            if (!nu) {
                bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
                return NULL;
            }
            ctx->uptrs = nu;
            ctx->uptr_cap = nc;
        }
        uid = ctx->uptr_len++;
    }
    ctx->uptrs[uid].fin = fin;
    ctx->uptrs[uid].ptr = ptr;
    ctx->uptrs[uid].alive = 1u;

    struct emacs_value_tag v;
    v.tag = BM_TAG_UPTR;
    v.aux = uid;
    v.u.i = 0;
    return bm_alloc_local(ctx, v);
}

static void *
bm_env_get_user_ptr(emacs_env *env, emacs_value arg)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    if (BM_UNLIKELY(!arg || arg->tag != BM_TAG_UPTR || arg->aux >= ctx->uptr_len || !ctx->uptrs[arg->aux].alive)) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return NULL;
    }
    return ctx->uptrs[arg->aux].ptr;
}

static void
bm_env_set_user_ptr(emacs_env *env, emacs_value arg, void *ptr)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return;
    if (BM_UNLIKELY(!arg || arg->tag != BM_TAG_UPTR || arg->aux >= ctx->uptr_len || !ctx->uptrs[arg->aux].alive)) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return;
    }
    ctx->uptrs[arg->aux].ptr = ptr;
}

static emacs_finalizer
bm_env_get_user_finalizer(emacs_env *env, emacs_value arg)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    if (BM_UNLIKELY(!arg || arg->tag != BM_TAG_UPTR || arg->aux >= ctx->uptr_len || !ctx->uptrs[arg->aux].alive)) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return NULL;
    }
    return ctx->uptrs[arg->aux].fin;
}

static void
bm_env_set_user_finalizer(emacs_env *env, emacs_value arg, emacs_finalizer fin)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return;
    if (BM_UNLIKELY(!arg || arg->tag != BM_TAG_UPTR || arg->aux >= ctx->uptr_len || !ctx->uptrs[arg->aux].alive)) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return;
    }
    ctx->uptrs[arg->aux].fin = fin;
}

static ptrdiff_t
bm_env_vec_size(emacs_env *env, emacs_value vector)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_LIKELY(ctx->env_priv.pending_exit == emacs_funcall_exit_return &&
                  vector != NULL && vector->tag == BM_TAG_VEC)) {
        return (ptrdiff_t)(vector->aux & BM_AUX_LEN_MASK);
    }
    if (ctx->env_priv.pending_exit == emacs_funcall_exit_return) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
    }
    return 0;
}

static BM_COLD emacs_value
bm_vec_get_slow(struct bm_dynmod_ctx *ctx, emacs_value vector, ptrdiff_t index)
{
    if (ctx->env_priv.pending_exit != emacs_funcall_exit_return) return NULL;
    if (!vector || vector->tag != BM_TAG_VEC) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return NULL;
    }
    uint32_t vlen = vector->aux & BM_AUX_LEN_MASK;
    if (index < 0 || (uint64_t)index >= (uint64_t)vlen) {
        bm_set_signal_sym(ctx, ctx->sym_args_out_of_range, bm_make_int_tag((int64_t)index));
        return NULL;
    }
    if ((vector->aux & BM_AUX_EXT_BIT) != 0u) {
        return bm_alloc_local(ctx, bm_make_int_tag(vector->u.i64_vec[index]));
    }
    return bm_alloc_local(ctx, ctx->local_vec_vals[vector->u.off + (uint32_t)index]);
}

static emacs_value
bm_env_vec_get(emacs_env *env, emacs_value vector, ptrdiff_t index)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    uint32_t idx = ctx->env_priv.local_count;
    if (BM_LIKELY(ctx->env_priv.pending_exit == emacs_funcall_exit_return &&
                  vector != NULL && vector->tag == BM_TAG_VEC &&
                  (vector->aux & BM_AUX_EXT_BIT) != 0u &&
                  (uint64_t)index < (uint64_t)(vector->aux & BM_AUX_LEN_MASK) &&
                  idx < BM_LOCAL_INLINE)) {
        ctx->env_priv.local_count = idx + 1u;
        struct emacs_value_tag *slot = &ctx->inline_vals[idx];
        slot->tag = BM_TAG_INT;
        slot->aux = 0u;
        slot->u.i = vector->u.i64_vec[index];
        return slot;
    }
    return bm_vec_get_slow(ctx, vector, index);
}

static BM_COLD void
bm_promote_i64_vec(struct bm_dynmod_ctx *ctx, emacs_value vector)
{
    uint32_t vlen = vector->aux & BM_AUX_LEN_MASK;
    uint32_t need = ctx->local_vec_len + vlen;
    if (need > ctx->local_vec_cap) {
        uint32_t nc = ctx->local_vec_cap ? ctx->local_vec_cap * 2u : 64u;
        while (nc < need) nc *= 2u;
        struct emacs_value_tag *nv = (struct emacs_value_tag *)realloc(
            ctx->local_vec_vals, (size_t)nc * sizeof(struct emacs_value_tag));
        if (!nv) {
            bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
            return;
        }
        ctx->local_vec_vals = nv;
        ctx->local_vec_cap = nc;
    }
    ctx->env_priv.dirty_cold_arenas = 1u;
    uint32_t off = ctx->local_vec_len;
    for (uint32_t i = 0u; i < vlen; i++) {
        ctx->local_vec_vals[off + i] = bm_make_int_tag(vector->u.i64_vec[i]);
    }
    ctx->local_vec_len = off + vlen;
    vector->aux = vlen;
    vector->u.off = off;
}

static BM_COLD void
bm_vec_set_slow(struct bm_dynmod_ctx *ctx, emacs_value vector, ptrdiff_t index, emacs_value value)
{
    if (ctx->env_priv.pending_exit != emacs_funcall_exit_return) return;
    if (!vector || vector->tag != BM_TAG_VEC) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return;
    }
    uint32_t vlen = vector->aux & BM_AUX_LEN_MASK;
    if (index < 0 || (uint64_t)index >= (uint64_t)vlen) {
        bm_set_signal_sym(ctx, ctx->sym_args_out_of_range, bm_make_int_tag((int64_t)index));
        return;
    }
    if ((vector->aux & BM_AUX_EXT_BIT) != 0u) {
        bm_promote_i64_vec(ctx, vector);
        if (ctx->env_priv.pending_exit != emacs_funcall_exit_return) return;
    }
    ctx->local_vec_vals[vector->u.off + (uint32_t)index] = value ? *value : bm_make_nil_tag();
}

static void
bm_env_vec_set(emacs_env *env, emacs_value vector, ptrdiff_t index, emacs_value value)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_LIKELY(ctx->env_priv.pending_exit == emacs_funcall_exit_return &&
                  vector != NULL && vector->tag == BM_TAG_VEC &&
                  (vector->aux & BM_AUX_EXT_BIT) != 0u &&
                  (uint64_t)index < (uint64_t)(vector->aux & BM_AUX_LEN_MASK) &&
                  value != NULL && value->tag == BM_TAG_INT)) {
        vector->u.i64_vec[index] = value->u.i;
        return;
    }
    bm_vec_set_slow(ctx, vector, index, value);
}

static bool
bm_env_should_quit(emacs_env *env)
{
    (void)env;
    return false;
}

static enum emacs_process_input_result
bm_env_process_input(emacs_env *env)
{
    if (BM_UNLIKELY(bm_ctx_from_env(env)->env_priv.pending_exit != emacs_funcall_exit_return)) {
        return emacs_process_input_quit;
    }
    return emacs_process_input_continue;
}

static struct timespec
bm_env_extract_time(emacs_env *env, emacs_value arg)
{
    struct timespec z = { 0, 0 };
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return z;
    if (arg && arg->tag == BM_TAG_TIME && arg->aux < ctx->local_times_len) {
        return ctx->local_times[arg->aux];
    }
    if (arg && arg->tag == BM_TAG_INT) {
        z.tv_sec = (time_t)arg->u.i;
        z.tv_nsec = 0;
        return z;
    }
    bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
    return z;
}

static emacs_value
bm_env_make_time(emacs_env *env, struct timespec t)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    if (ctx->local_times_len >= ctx->local_times_cap) {
        uint32_t nc = ctx->local_times_cap ? ctx->local_times_cap * 2u : 16u;
        struct timespec *nt = (struct timespec *)realloc(ctx->local_times, (size_t)nc * sizeof(struct timespec));
        if (!nt) {
            bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
            return NULL;
        }
        ctx->local_times = nt;
        ctx->local_times_cap = nc;
    }
    ctx->env_priv.dirty_cold_arenas = 1u;
    uint32_t id = ctx->local_times_len++;
    ctx->local_times[id] = t;
    struct emacs_value_tag v;
    v.tag = BM_TAG_TIME;
    v.aux = id;
    v.u.i = 0;
    return bm_alloc_local(ctx, v);
}

static bool
bm_env_extract_big_integer(emacs_env *env, emacs_value arg, int *sign,
                           ptrdiff_t *count, emacs_limb_t *magnitude)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return false;
    if (!arg || (arg->tag != BM_TAG_INT && arg->tag != BM_TAG_BIGINT)) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return false;
    }
    int dummy = 0;
    if (!sign) sign = &dummy;
    if (arg->tag == BM_TAG_INT) {
        int64_t x = arg->u.i;
        *sign = (x > 0) - (x < 0);
        if (x == 0 || count == NULL) return true;
        if (magnitude == NULL) {
            *count = 1;
            return true;
        }
        if (*count < 1) {
            *count = 1;
            bm_set_signal_sym(ctx, ctx->sym_memory_buffer_too_small, bm_make_int_tag(1));
            return false;
        }
        uint64_t u = (x > 0) ? (uint64_t)x : (uint64_t)(-(uint64_t)x);
        magnitude[0] = (emacs_limb_t)u;
        return true;
    }
    struct bm_bigint_entry *be = &ctx->local_bigs[arg->aux];
    *sign = (int)be->sign;
    if (count == NULL) return true;
    if (magnitude == NULL) {
        *count = (ptrdiff_t)be->count;
        return true;
    }
    if (*count < (ptrdiff_t)be->count) {
        *count = (ptrdiff_t)be->count;
        bm_set_signal_sym(ctx, ctx->sym_memory_buffer_too_small, bm_make_int_tag((int64_t)be->count));
        return false;
    }
    if (be->count > 0u) {
        memcpy(magnitude, ctx->local_limbs + be->limb_off, (size_t)be->count * sizeof(emacs_limb_t));
    }
    return true;
}

static emacs_value
bm_env_make_big_integer(emacs_env *env, int sign, ptrdiff_t count, const emacs_limb_t *magnitude)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    while (count > 0 && magnitude[count - 1] == 0) count--;
    if (sign == 0 || count <= 0) {
        return bm_alloc_local(ctx, bm_make_int_tag(0));
    }
    if (count == 1) {
        uint64_t m = (uint64_t)magnitude[0];
        if (sign > 0 && m <= (uint64_t)INT64_MAX) {
            return bm_alloc_local(ctx, bm_make_int_tag((int64_t)m));
        }
        if (sign < 0 && m <= (uint64_t)INT64_MAX + 1ULL) {
            int64_t v = (m == (uint64_t)INT64_MAX + 1ULL) ? INT64_MIN : -(int64_t)m;
            return bm_alloc_local(ctx, bm_make_int_tag(v));
        }
    }
    if (ctx->local_bigs_len >= ctx->local_bigs_cap) {
        uint32_t nc = ctx->local_bigs_cap ? ctx->local_bigs_cap * 2u : 16u;
        struct bm_bigint_entry *nb = (struct bm_bigint_entry *)realloc(
            ctx->local_bigs, (size_t)nc * sizeof(struct bm_bigint_entry));
        if (!nb) {
            bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
            return NULL;
        }
        ctx->local_bigs = nb;
        ctx->local_bigs_cap = nc;
    }
    uint32_t need = ctx->local_limbs_len + (uint32_t)count;
    if (need > ctx->local_limbs_cap) {
        uint32_t nc = ctx->local_limbs_cap ? ctx->local_limbs_cap * 2u : 32u;
        while (nc < need) nc *= 2u;
        emacs_limb_t *nl = (emacs_limb_t *)realloc(ctx->local_limbs, (size_t)nc * sizeof(emacs_limb_t));
        if (!nl) {
            bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
            return NULL;
        }
        ctx->local_limbs = nl;
        ctx->local_limbs_cap = nc;
    }
    ctx->env_priv.dirty_cold_arenas = 1u;
    uint32_t off = ctx->local_limbs_len;
    memcpy(ctx->local_limbs + off, magnitude, (size_t)count * sizeof(emacs_limb_t));
    ctx->local_limbs_len = off + (uint32_t)count;

    uint32_t id = ctx->local_bigs_len++;
    ctx->local_bigs[id].sign = (sign > 0) ? 1 : -1;
    ctx->local_bigs[id].count = (uint32_t)count;
    ctx->local_bigs[id].limb_off = off;

    struct emacs_value_tag v;
    v.tag = BM_TAG_BIGINT;
    v.aux = id;
    v.u.i = 0;
    return bm_alloc_local(ctx, v);
}

static emacs_finalizer
bm_env_get_function_finalizer(emacs_env *env, emacs_value arg)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    if (!arg || arg->tag != BM_TAG_FN || arg->aux >= ctx->fn_len) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return NULL;
    }
    return ctx->fns[arg->aux].finalizer;
}

static void
bm_env_set_function_finalizer(emacs_env *env, emacs_value arg, emacs_finalizer fin)
{
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return;
    if (!arg || arg->tag != BM_TAG_FN || arg->aux >= ctx->fn_len) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return;
    }
    ctx->fns[arg->aux].finalizer = fin;
}

static int
bm_env_open_channel(emacs_env *env, emacs_value pipe_process)
{
    (void)pipe_process;
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return -1;
    bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
    return -1;
}

static void
bm_env_make_interactive(emacs_env *env, emacs_value function, emacs_value spec)
{
    (void)spec;
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return;
    if (!function || function->tag != BM_TAG_FN || function->aux >= ctx->fn_len) {
        bm_set_signal_sym(ctx, ctx->sym_wrong_type_argument, bm_make_nil_tag());
        return;
    }
    ctx->fns[function->aux].interactive = 1u;
}

static uint32_t *
bm_env_canvas_data(emacs_env *env, emacs_value canvas)
{
    (void)canvas;
    struct bm_dynmod_ctx *ctx = bm_ctx_from_env(env);
    if (BM_UNLIKELY(ctx->env_priv.pending_exit != emacs_funcall_exit_return)) return NULL;
    bm_set_signal_sym(ctx, ctx->sym_error, bm_make_nil_tag());
    return NULL;
}

/* ------------------------------------------------------------------------- */
/* Blood FFI Entrypoints (bm_dynmod_*)                                       */
/* ------------------------------------------------------------------------- */

uint64_t
bm_dynmod_new(void)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)calloc(1u, sizeof(struct bm_dynmod_ctx));
    if (!ctx) return 0u;

    /* Initialize persistent emacs_env_32 vtable ONCE (hot in L1d) */
    ctx->env_priv.ctx = ctx;
    ctx->env_priv.pending_exit = emacs_funcall_exit_return;
    ctx->env_priv.local_count = 0u;
    ctx->env_priv.dirty_cold_arenas = 0u;

    ctx->env.size = (ptrdiff_t)sizeof(struct emacs_env_32);
    ctx->env.private_members = &ctx->env_priv;
    ctx->env.make_global_ref = bm_env_make_global_ref;
    ctx->env.free_global_ref = bm_env_free_global_ref;
    ctx->env.non_local_exit_check = bm_env_non_local_exit_check;
    ctx->env.non_local_exit_clear = bm_env_non_local_exit_clear;
    ctx->env.non_local_exit_get = bm_env_non_local_exit_get;
    ctx->env.non_local_exit_signal = bm_env_non_local_exit_signal;
    ctx->env.non_local_exit_throw = bm_env_non_local_exit_throw;
    ctx->env.make_function = bm_env_make_function;
    ctx->env.funcall = bm_env_funcall;
    ctx->env.intern = bm_env_intern;
    ctx->env.type_of = bm_env_type_of;
    ctx->env.is_not_nil = bm_env_is_not_nil;
    ctx->env.eq = bm_env_eq;
    ctx->env.extract_integer = bm_env_extract_integer;
    ctx->env.make_integer = bm_env_make_integer;
    ctx->env.extract_float = bm_env_extract_float;
    ctx->env.make_float = bm_env_make_float;
    ctx->env.copy_string_contents = bm_env_copy_string_contents;
    ctx->env.make_string = bm_env_make_string;
    ctx->env.make_user_ptr = bm_env_make_user_ptr;
    ctx->env.get_user_ptr = bm_env_get_user_ptr;
    ctx->env.set_user_ptr = bm_env_set_user_ptr;
    ctx->env.get_user_finalizer = bm_env_get_user_finalizer;
    ctx->env.set_user_finalizer = bm_env_set_user_finalizer;
    ctx->env.vec_get = bm_env_vec_get;
    ctx->env.vec_set = bm_env_vec_set;
    ctx->env.vec_size = bm_env_vec_size;
    ctx->env.should_quit = bm_env_should_quit;
    ctx->env.process_input = bm_env_process_input;
    ctx->env.extract_time = bm_env_extract_time;
    ctx->env.make_time = bm_env_make_time;
    ctx->env.extract_big_integer = bm_env_extract_big_integer;
    ctx->env.make_big_integer = bm_env_make_big_integer;
    ctx->env.get_function_finalizer = bm_env_get_function_finalizer;
    ctx->env.set_function_finalizer = bm_env_set_function_finalizer;
    ctx->env.open_channel = bm_env_open_channel;
    ctx->env.make_interactive = bm_env_make_interactive;
    ctx->env.make_unibyte_string = bm_env_make_unibyte_string;
    ctx->env.canvas_data = bm_env_canvas_data;

    /* Pre-allocate scratch arenas so steady-state calls perform 0 mallocs */
    ctx->local_str_cap = 4096u;
    ctx->local_str_buf = (char *)malloc(ctx->local_str_cap);
    if (!ctx->local_str_buf) {
        free(ctx);
        return 0u;
    }
    ctx->global_free_head = UINT32_MAX;

    uint32_t ob_init = 256u;
    ctx->ob_slots = (uint32_t *)malloc((size_t)ob_init * sizeof(uint32_t));
    if (!ctx->ob_slots) {
        free(ctx->local_str_buf);
        free(ctx);
        return 0u;
    }
    memset(ctx->ob_slots, 0xFF, (size_t)ob_init * sizeof(uint32_t));
    ctx->ob_mask = ob_init - 1u;

    /* Pre-intern well-known symbols */
    ctx->sym_nil = bm_intern_cstr(ctx, "nil");
    ctx->sym_t = bm_intern_cstr(ctx, "t");
    ctx->sym_defalias = bm_intern_cstr(ctx, "defalias");
    ctx->sym_provide = bm_intern_cstr(ctx, "provide");
    ctx->sym_list = bm_intern_cstr(ctx, "list");
    ctx->sym_cons = bm_intern_cstr(ctx, "cons");
    ctx->sym_car = bm_intern_cstr(ctx, "car");
    ctx->sym_cdr = bm_intern_cstr(ctx, "cdr");
    ctx->sym_fboundp = bm_intern_cstr(ctx, "fboundp");
    ctx->sym_symbol_function = bm_intern_cstr(ctx, "symbol-function");
    ctx->sym_symbol_name = bm_intern_cstr(ctx, "symbol-name");
    ctx->sym_vector = bm_intern_cstr(ctx, "vector");
    ctx->sym_length = bm_intern_cstr(ctx, "length");
    ctx->sym_error = bm_intern_cstr(ctx, "error");
    ctx->sym_wrong_type_argument = bm_intern_cstr(ctx, "wrong-type-argument");
    ctx->sym_wrong_number_of_arguments = bm_intern_cstr(ctx, "wrong-number-of-arguments");
    ctx->sym_args_out_of_range = bm_intern_cstr(ctx, "args-out-of-range");
    ctx->sym_overflow_error = bm_intern_cstr(ctx, "overflow-error");
    ctx->sym_memory_buffer_too_small = bm_intern_cstr(ctx, "memory-buffer-too-small");
    ctx->sym_invalid_arity = bm_intern_cstr(ctx, "invalid-arity");
    ctx->sym_module_open_failed = bm_intern_cstr(ctx, "module-open-failed");
    ctx->sym_integer = bm_intern_cstr(ctx, "integer");
    ctx->sym_float = bm_intern_cstr(ctx, "float");
    ctx->sym_string = bm_intern_cstr(ctx, "string");
    ctx->sym_sym_type = bm_intern_cstr(ctx, "symbol");
    ctx->sym_module_function = bm_intern_cstr(ctx, "module-function");
    ctx->sym_user_ptr = bm_intern_cstr(ctx, "user-ptr");

    ctx->fn_abi_version = -1;
    ctx->fn_str_upper = -1;
    ctx->fn_vec_sum_scale = -1;
    ctx->fn_uptr_create = -1;
    ctx->fn_fin_count = -1;
    ctx->fn_signal_error = -1;

    return (uint64_t)(uintptr_t)ctx;
}

void
bm_dynmod_destroy(uint64_t rt_raw)
{
    if (!rt_raw) return;
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;

    /* Run any remaining live user_ptr and function finalizers BEFORE dlclose! */
    for (uint32_t i = 0u; i < ctx->uptr_len; i++) {
        if (ctx->uptrs[i].alive) {
            emacs_finalizer fin = ctx->uptrs[i].fin;
            void *ptr = ctx->uptrs[i].ptr;
            ctx->uptrs[i].alive = 0u;
            ctx->uptrs[i].fin = NULL;
            ctx->uptrs[i].ptr = NULL;
            if (fin) fin(ptr);
        }
    }
    for (uint32_t i = 0u; i < ctx->fn_len; i++) {
        if (ctx->fns[i].alive && ctx->fns[i].finalizer) {
            ctx->fns[i].finalizer(ctx->fns[i].data);
            ctx->fns[i].finalizer = NULL;
        }
    }

    for (uint32_t i = 0u; i < ctx->mod_len; i++) {
        if (ctx->mods[i].dl_handle) dlclose(ctx->mods[i].dl_handle);
        free(ctx->mods[i].path);
    }
    free(ctx->mods);

    bm_free_overflow_chunks(&ctx->env_priv);
    struct bm_global_chunk *gch = ctx->global_head;
    while (gch) {
        struct bm_global_chunk *nxt = gch->next;
        free(gch);
        gch = nxt;
    }

    free(ctx->local_str_buf);
    free(ctx->local_vec_vals);
    free(ctx->local_cons);
    free(ctx->local_times);
    free(ctx->local_bigs);
    free(ctx->local_limbs);
    free(ctx->last_str_buf);
    free(ctx->syms);
    free(ctx->sym_names);
    free(ctx->ob_slots);
    free(ctx->fns);
    free(ctx->uptrs);
    free(ctx->uptr_free);
    free(ctx);
}

static int32_t
bm_lookup_sym_fn(struct bm_dynmod_ctx *ctx, const char *name)
{
    uint32_t sid = bm_intern_cstr(ctx, name);
    return (sid < ctx->sym_len) ? ctx->syms[sid].fn_id : -1;
}

static void
bm_cache_hot_subrs(struct bm_dynmod_ctx *ctx)
{
    ctx->fn_abi_version = bm_lookup_sym_fn(ctx, "isotope-abi-version");
    ctx->fn_str_upper = bm_lookup_sym_fn(ctx, "isotope-abi-str-upper");
    ctx->fn_vec_sum_scale = bm_lookup_sym_fn(ctx, "isotope-abi-vec-sum-and-scale");
    ctx->fn_uptr_create = bm_lookup_sym_fn(ctx, "isotope-abi-user-ptr-create");
    ctx->fn_fin_count = bm_lookup_sym_fn(ctx, "isotope-abi-finalizer-count");
    ctx->fn_signal_error = bm_lookup_sym_fn(ctx, "isotope-abi-signal-error");

    ctx->subr_abi_version = (ctx->fn_abi_version >= 0) ? ctx->fns[ctx->fn_abi_version].subr : NULL;
    ctx->data_abi_version = (ctx->fn_abi_version >= 0) ? ctx->fns[ctx->fn_abi_version].data : NULL;
    ctx->subr_str_upper = (ctx->fn_str_upper >= 0) ? ctx->fns[ctx->fn_str_upper].subr : NULL;
    ctx->data_str_upper = (ctx->fn_str_upper >= 0) ? ctx->fns[ctx->fn_str_upper].data : NULL;
    ctx->subr_vec_sum_scale = (ctx->fn_vec_sum_scale >= 0) ? ctx->fns[ctx->fn_vec_sum_scale].subr : NULL;
    ctx->data_vec_sum_scale = (ctx->fn_vec_sum_scale >= 0) ? ctx->fns[ctx->fn_vec_sum_scale].data : NULL;
    ctx->subr_uptr_create = (ctx->fn_uptr_create >= 0) ? ctx->fns[ctx->fn_uptr_create].subr : NULL;
    ctx->data_uptr_create = (ctx->fn_uptr_create >= 0) ? ctx->fns[ctx->fn_uptr_create].data : NULL;
    ctx->subr_fin_count = (ctx->fn_fin_count >= 0) ? ctx->fns[ctx->fn_fin_count].subr : NULL;
    ctx->data_fin_count = (ctx->fn_fin_count >= 0) ? ctx->fns[ctx->fn_fin_count].data : NULL;
}

uint32_t
bm_dynmod_module_load(uint64_t rt_raw, const uint8_t *path_ptr, size_t path_len)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    if (!ctx || !path_ptr || path_len == 0u) return BM_ERR_MODULE_OPEN;

    char path_stack[512];
    char *path_c = path_stack;
    if (path_len + 1u > sizeof(path_stack)) {
        path_c = (char *)malloc(path_len + 1u);
        if (!path_c) return BM_ERR_MODULE_OPEN;
    }
    memcpy(path_c, path_ptr, path_len);
    path_c[path_len] = '\0';

    /* Idempotent check by exact path */
    for (uint32_t i = 0u; i < ctx->mod_len; i++) {
        if (strcmp(ctx->mods[i].path, path_c) == 0) {
            if (path_c != path_stack) free(path_c);
            return BM_ERR_NONE;
        }
    }

    void *handle = dlopen(path_c, RTLD_LAZY | RTLD_LOCAL);
    if (!handle) {
        if (path_c != path_stack) free(path_c);
        return BM_ERR_MODULE_OPEN;
    }

    void *gpl_sym = dlsym(handle, "plugin_is_GPL_compatible");
    if (!gpl_sym) {
        dlclose(handle);
        if (path_c != path_stack) free(path_c);
        return BM_ERR_MODULE_OPEN;
    }

    typedef int (*init_fn_t)(struct emacs_runtime *);
    union { void *p; init_fn_t fn; } init_sym;
    init_sym.p = dlsym(handle, "emacs_module_init");
    if (!init_sym.fn) {
        dlclose(handle);
        if (path_c != path_stack) free(path_c);
        return BM_ERR_MODULE_OPEN;
    }

    bm_reset_local_frame(ctx);
    struct emacs_runtime_private rt_priv;
    rt_priv.env = &ctx->env;
    struct emacs_runtime rt_pub;
    rt_pub.size = (ptrdiff_t)sizeof(struct emacs_runtime);
    rt_pub.private_members = &rt_priv;
    rt_pub.get_environment = bm_rt_get_environment;

    int rc = init_sym.fn(&rt_pub);
    uint32_t exit_err = bm_map_exit_err(ctx);
    bm_reset_local_frame(ctx);

    if (rc != 0 || exit_err != BM_ERR_NONE) {
        dlclose(handle);
        if (path_c != path_stack) free(path_c);
        return (exit_err != BM_ERR_NONE) ? exit_err : BM_ERR_MODULE_OPEN;
    }

    if (ctx->mod_len >= ctx->mod_cap) {
        uint32_t nc = ctx->mod_cap ? ctx->mod_cap * 2u : 8u;
        struct bm_loaded_mod *nm = (struct bm_loaded_mod *)realloc(
            ctx->mods, (size_t)nc * sizeof(struct bm_loaded_mod));
        if (!nm) {
            dlclose(handle);
            if (path_c != path_stack) free(path_c);
            return BM_ERR_MODULE_OPEN;
        }
        ctx->mods = nm;
        ctx->mod_cap = nc;
    }
    char *saved_path = (char *)malloc(path_len + 1u);
    if (!saved_path) {
        dlclose(handle);
        if (path_c != path_stack) free(path_c);
        return BM_ERR_MODULE_OPEN;
    }
    memcpy(saved_path, path_c, path_len + 1u);
    ctx->mods[ctx->mod_len].path = saved_path;
    ctx->mods[ctx->mod_len].dl_handle = handle;
    ctx->mod_len++;

    if (path_c != path_stack) free(path_c);

    /* Refresh hot direct subr cache from real defalias bindings */
    bm_cache_hot_subrs(ctx);

    return BM_ERR_NONE;
}

uint32_t
bm_dynmod_call_abi_version(uint64_t rt_raw, bm_call_out_t *out)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    if (BM_UNLIKELY(!ctx || !ctx->subr_abi_version)) {
        out->val = 0;
        out->out_len = 0u;
        return BM_ERR_SIGNAL;
    }

    ctx->env_priv.local_count = 0u;
    ctx->env_priv.pending_exit = emacs_funcall_exit_return;

    emacs_value res = ctx->subr_abi_version(&ctx->env, 0, NULL, ctx->data_abi_version);
    uint32_t err = bm_map_exit_err(ctx);
    out->val = (BM_LIKELY(err == BM_ERR_NONE && res != NULL && res->tag == BM_TAG_INT)) ? res->u.i : 0;
    out->out_len = 0u;
    bm_reset_local_frame(ctx);
    return err;
}

uint32_t
bm_dynmod_call_str_upper(uint64_t rt_raw,
                         const uint8_t *in_ptr, size_t in_len,
                         uint8_t *out_ptr, size_t out_cap,
                         bm_call_out_t *out)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    if (BM_UNLIKELY(!ctx || !ctx->subr_str_upper)) {
        out->val = 0;
        out->out_len = 0u;
        return BM_ERR_SIGNAL;
    }

    /* Direct slot 0 write for zero-copy borrowed external string handle */
    ctx->env_priv.local_count = 1u;
    ctx->env_priv.pending_exit = emacs_funcall_exit_return;
    ctx->local_str_len = 0u;

    struct emacs_value_tag *arg0 = &ctx->inline_vals[0];
    arg0->tag = BM_TAG_STR;
    arg0->aux = BM_AUX_EXT_BIT | (uint32_t)(in_len & (size_t)BM_AUX_LEN_MASK);
    arg0->u.ext_str = (in_ptr != NULL) ? (const char *)in_ptr : "";
    emacs_value args[1] = { arg0 };

    emacs_value res = ctx->subr_str_upper(&ctx->env, 1, args, ctx->data_str_upper);
    uint32_t err = bm_map_exit_err(ctx);
    if (BM_LIKELY(err == BM_ERR_NONE && res != NULL && res->tag == BM_TAG_STR)) {
        uint32_t rlen = res->aux & BM_AUX_LEN_MASK;
        const char *rsrc = (res->aux & BM_AUX_EXT_BIT)
            ? res->u.ext_str
            : (ctx->local_str_buf + res->u.off);
        out->out_len = (uint64_t)rlen;
        if (BM_LIKELY((size_t)rlen <= out_cap)) {
            if (rlen > 0u) memcpy(out_ptr, rsrc, (size_t)rlen);
        } else {
            if (rlen > ctx->last_str_cap) {
                char *nb = (char *)realloc(ctx->last_str_buf, (size_t)rlen);
                if (nb) {
                    ctx->last_str_buf = nb;
                    ctx->last_str_cap = rlen;
                }
            }
            if (ctx->last_str_buf && rlen <= ctx->last_str_cap) {
                memcpy(ctx->last_str_buf, rsrc, (size_t)rlen);
                ctx->last_str_len = rlen;
            }
        }
    } else if (err == BM_ERR_NONE) {
        out->out_len = 0u;
        err = BM_ERR_WRONG_TYPE;
    }

    bm_reset_local_frame(ctx);
    return err;
}

uint64_t
bm_dynmod_copy_last_str(uint64_t rt_raw, uint8_t *out_ptr, size_t out_cap)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    if (!ctx || !ctx->last_str_buf) return 0u;
    size_t n = (size_t)ctx->last_str_len;
    if (n > out_cap) n = out_cap;
    if (n > 0u) memcpy(out_ptr, ctx->last_str_buf, n);
    return (uint64_t)n;
}

uint32_t
bm_dynmod_call_vec_sum_scale(uint64_t rt_raw,
                             int64_t *elems_ptr, size_t elems_len,
                             int64_t factor,
                             bm_call_out_t *out)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    if (BM_UNLIKELY(!ctx || !ctx->subr_vec_sum_scale)) {
        out->val = 0;
        out->out_len = 0u;
        return BM_ERR_SIGNAL;
    }

    /* Direct slot 0 & slot 1 writes for zero-copy i64 slice vector + factor */
    ctx->env_priv.local_count = 2u;
    ctx->env_priv.pending_exit = emacs_funcall_exit_return;

    struct emacs_value_tag *arg0 = &ctx->inline_vals[0];
    arg0->tag = BM_TAG_VEC;
    arg0->aux = BM_AUX_EXT_BIT | (uint32_t)(elems_len & (size_t)BM_AUX_LEN_MASK);
    arg0->u.i64_vec = elems_ptr;

    struct emacs_value_tag *arg1 = &ctx->inline_vals[1];
    arg1->tag = BM_TAG_INT;
    arg1->aux = 0u;
    arg1->u.i = factor;

    emacs_value args[2] = { arg0, arg1 };

    emacs_value res = ctx->subr_vec_sum_scale(&ctx->env, 2, args, ctx->data_vec_sum_scale);
    uint32_t err = bm_map_exit_err(ctx);
    if (BM_LIKELY(err == BM_ERR_NONE && res != NULL && res->tag == BM_TAG_INT)) {
        out->val = res->u.i;
    } else if (err == BM_ERR_NONE) {
        out->val = 0;
        err = BM_ERR_WRONG_TYPE;
    }

    bm_reset_local_frame(ctx);
    return err;
}

uint32_t
bm_dynmod_call_finalizer_count(uint64_t rt_raw, bm_call_out_t *out)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    out->val = 0;
    out->out_len = 0u;
    if (BM_UNLIKELY(!ctx || !ctx->subr_fin_count)) return BM_ERR_SIGNAL;

    ctx->env_priv.local_count = 0u;
    ctx->env_priv.pending_exit = emacs_funcall_exit_return;

    emacs_value res = ctx->subr_fin_count(&ctx->env, 0, NULL, ctx->data_fin_count);
    uint32_t err = bm_map_exit_err(ctx);
    if (BM_LIKELY(err == BM_ERR_NONE && res != NULL && res->tag == BM_TAG_INT)) {
        out->val = res->u.i;
    }

    bm_reset_local_frame(ctx);
    return err;
}

uint32_t
bm_dynmod_call_user_ptr_create(uint64_t rt_raw, int64_t seed, bm_call_out_t *out)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    out->val = 0;
    out->out_len = 0u;
    if (BM_UNLIKELY(!ctx || !ctx->subr_uptr_create)) return BM_ERR_SIGNAL;

    ctx->env_priv.local_count = 1u;
    ctx->env_priv.pending_exit = emacs_funcall_exit_return;

    struct emacs_value_tag *arg0 = &ctx->inline_vals[0];
    arg0->tag = BM_TAG_INT;
    arg0->aux = 0u;
    arg0->u.i = seed;
    emacs_value args[1] = { arg0 };

    emacs_value res = ctx->subr_uptr_create(&ctx->env, 1, args, ctx->data_uptr_create);
    uint32_t err = bm_map_exit_err(ctx);
    if (BM_LIKELY(err == BM_ERR_NONE && res != NULL && res->tag == BM_TAG_UPTR)) {
        out->val = (int64_t)res->aux;
    } else if (err == BM_ERR_NONE) {
        err = BM_ERR_WRONG_TYPE;
    }

    bm_reset_local_frame(ctx);
    return err;
}

void
bm_dynmod_finalize_user_ptr(uint64_t rt_raw, uint32_t uid)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    if (BM_UNLIKELY(!ctx || uid >= ctx->uptr_len)) return;
    if (!ctx->uptrs[uid].alive) return;

    emacs_finalizer fin = ctx->uptrs[uid].fin;
    void *ptr = ctx->uptrs[uid].ptr;
    ctx->uptrs[uid].alive = 0u;
    ctx->uptrs[uid].fin = NULL;
    ctx->uptrs[uid].ptr = NULL;

    /* Fire genuine C finalizer callback (e.g. isotope_box_finalizer) */
    if (fin) {
        fin(ptr);
    }

    if (ctx->uptr_free_len >= ctx->uptr_free_cap) {
        uint32_t nc = ctx->uptr_free_cap ? ctx->uptr_free_cap * 2u : 64u;
        uint32_t *nf = (uint32_t *)realloc(ctx->uptr_free, (size_t)nc * sizeof(uint32_t));
        if (!nf) return;
        ctx->uptr_free = nf;
        ctx->uptr_free_cap = nc;
    }
    ctx->uptr_free[ctx->uptr_free_len++] = uid;
}

uint32_t
bm_dynmod_neg_fault(uint64_t rt_raw, uint32_t fault_kind,
                    const uint8_t *payload_ptr, size_t payload_len)
{
    struct bm_dynmod_ctx *ctx = (struct bm_dynmod_ctx *)(uintptr_t)rt_raw;
    if (!ctx) return BM_ERR_SIGNAL;

    if (fault_kind == 2u) {
        /* Genuine dlopen failure on nonexistent .so path */
        return bm_dynmod_module_load(rt_raw, payload_ptr, payload_len);
    }

    bm_reset_local_frame(ctx);
    uint32_t err = BM_ERR_NONE;

    if (fault_kind == 0u) {
        /* Call isotope-abi-signal-error(payload) -> ERR_SIGNAL (30) */
        if (ctx->fn_signal_error < 0) {
            err = BM_ERR_SIGNAL;
        } else {
            struct emacs_value_tag stag;
            stag.tag = BM_TAG_STR;
            stag.aux = BM_AUX_EXT_BIT | (uint32_t)(payload_len & (size_t)BM_AUX_LEN_MASK);
            stag.u.ext_str = (payload_ptr != NULL) ? (const char *)payload_ptr : "";
            emacs_value a0 = bm_alloc_local(ctx, stag);
            emacs_value args[1] = { a0 };
            (void)bm_invoke_fn_entry(ctx, (uint32_t)ctx->fn_signal_error, 1, args);
            err = bm_map_exit_err(ctx);
        }
    } else if (fault_kind == 1u) {
        /* Call isotope-abi-str-upper with 2 args -> ERR_WRONG_ARITY (31) */
        if (ctx->fn_str_upper < 0) {
            err = BM_ERR_WRONG_ARITY;
        } else {
            struct emacs_value_tag stag;
            stag.tag = BM_TAG_STR;
            stag.aux = BM_AUX_EXT_BIT | (uint32_t)(payload_len & (size_t)BM_AUX_LEN_MASK);
            stag.u.ext_str = (payload_ptr != NULL) ? (const char *)payload_ptr : "";
            emacs_value a0 = bm_alloc_local(ctx, stag);
            emacs_value a1 = bm_alloc_local(ctx, stag);
            emacs_value args[2] = { a0, a1 };
            (void)bm_invoke_fn_entry(ctx, (uint32_t)ctx->fn_str_upper, 2, args);
            err = bm_map_exit_err(ctx);
        }
    } else {
        /* fault_kind == 3: call isotope-abi-str-upper(42) -> ERR_WRONG_TYPE (1) */
        if (ctx->fn_str_upper < 0) {
            err = BM_ERR_WRONG_TYPE;
        } else {
            emacs_value a0 = bm_alloc_local(ctx, bm_make_int_tag(42));
            emacs_value args[1] = { a0 };
            (void)bm_invoke_fn_entry(ctx, (uint32_t)ctx->fn_str_upper, 1, args);
            err = bm_map_exit_err(ctx);
        }
    }

    bm_reset_local_frame(ctx);
    return err;
}
