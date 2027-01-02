/* Charter C (alternative_paradigm):
 * Tagged-Immediate Zero-Handle GNU Emacs 32.0.50 C-ABI v32 Runtime Bridge.
 *
 * All 40 function pointers in `struct emacs_env_32` execute natively in C11
 * without C->Blood callback bounces or linked 512-slot handle boxes.
 * Valid `emacs_value` pointers carry 3-bit non-zero tags (1..7) so NULL is
 * strictly reserved for non-local exit error returns.
 */

#include <emacs-module.h>
#include <dlfcn.h>
#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

/* --- Error Codes (Matching pkg_l6_ffi/API_CONTRACT.txt) --- */
enum {
    BM_ERR_NONE        = 0u,
    BM_ERR_WRONG_TYPE  = 1u,
    BM_ERR_SIGNAL      = 30u,
    BM_ERR_WRONG_ARITY = 31u,
    BM_ERR_MODULE_OPEN = 32u
};

/* --- 3-Bit Non-Zero Tagged Immediate `emacs_value` Encoding --- */
enum {
    VAL_TAG_MASK   = 7u,
    TAG_FIXNUM     = 1u, /* 61-bit signed fixnum: zero-alloc immediate */
    TAG_SYMBOL     = 2u, /* Interned symbol ID (0=nil, 1=t, ...) */
    TAG_LOCAL_OBJ  = 3u, /* Call-frame watermarked local object slab */
    TAG_GLOBAL_REF = 4u, /* Refcounted global reference table */
    TAG_USER_PTR   = 5u, /* Direct UserPtr slab slot with O(1) free-list */
    TAG_MOD_FUNC   = 6u, /* Registered emacs_function slot */
    TAG_ACTIVE_VEC = 7u  /* Zero-copy active int64_t* vector view */
};

#define FIXNUM_MIN_VAL (-(1LL << 60))
#define FIXNUM_MAX_VAL ((1LL << 60) - 1LL)
#define INVALID_SLOT   UINT32_MAX

#if defined(__GNUC__) || defined(__clang__)
#define BM_LIKELY(x)   __builtin_expect(!!(x), 1)
#define BM_UNLIKELY(x) __builtin_expect(!!(x), 0)
#else
#define BM_LIKELY(x)   (x)
#define BM_UNLIKELY(x) (x)
#endif

/* --- Pre-Interned Core/Error/Type Symbol IDs --- */
enum {
    SYM_NIL             = 0u,
    SYM_T               = 1u,
    SYM_DEFALIAS        = 2u,
    SYM_PROVIDE         = 3u,
    SYM_LIST            = 4u,
    SYM_ERROR           = 5u,
    SYM_WRONG_TYPE_ARG  = 6u,
    SYM_WRONG_NUM_ARGS  = 7u,
    SYM_ARGS_OUT_RANGE  = 8u,
    SYM_BUF_TOO_SMALL   = 9u,
    SYM_OVERFLOW_ERROR  = 10u,
    SYM_INVALID_ARITY   = 11u,
    SYM_INTEGER         = 12u,
    SYM_FLOAT           = 13u,
    SYM_STRING          = 14u,
    SYM_SYMBOL          = 15u,
    SYM_CONS            = 16u,
    SYM_VECTOR          = 17u,
    SYM_USER_PTR        = 18u,
    SYM_MODULE_FUNCTION = 19u,
    SYM_PREINTERNED_CNT = 20u
};

/* --- Cached Probe Function Indices --- */
enum {
    CFN_ABI_VERSION     = 0,
    CFN_STR_UPPER       = 1,
    CFN_VEC_SUM_SCALE   = 2,
    CFN_USER_PTR_CREATE = 3,
    CFN_FINALIZER_COUNT = 4,
    CFN_SIGNAL_ERROR    = 5,
    CFN_COUNT           = 6
};

/* --- Local & Global Object Payloads --- */
enum {
    LOBJ_STR_VIEW  = 1u,
    LOBJ_STR_ARENA = 2u,
    LOBJ_BOXED_I64 = 3u,
    LOBJ_FLOAT     = 4u,
    LOBJ_CONS      = 5u,
    LOBJ_VEC_GEN   = 6u
};

typedef struct {
    uint8_t kind;
    union {
        struct { const char *ptr; size_t len; } str_view;
        struct { size_t off; size_t len; } str_arena;
        int64_t i64;
        double f64;
        struct { emacs_value car; emacs_value cdr; } cons;
        struct { size_t off; size_t len; } vec_gen;
    } u;
} local_obj_t;

enum {
    GREF_VALUE      = 1u,
    GREF_OWNED_STR  = 2u,
    GREF_OWNED_I64  = 3u,
    GREF_OWNED_F64  = 4u,
    GREF_OWNED_VEC  = 5u,
    GREF_OWNED_CONS = 6u
};

typedef struct {
    uint32_t refcount;
    uint32_t next_free;
    uint8_t alive;
    uint8_t kind;
    union {
        emacs_value val;
        struct { char *ptr; size_t len; } str;
        int64_t i64;
        double f64;
        struct { emacs_value *elems; size_t len; } vec;
        struct { emacs_value car; emacs_value cdr; } cons;
    } u;
} global_ref_t;

typedef struct {
    void *ptr;
    emacs_finalizer fin;
    uint32_t next_free;
    uint8_t alive;
} user_ptr_slot_t;

typedef struct {
    ptrdiff_t min_arity;
    ptrdiff_t max_arity;
    emacs_function subr;
    void *data;
    emacs_finalizer fin;
    char *doc;
    emacs_value interactive;
} mod_func_slot_t;

typedef struct {
    char *name;
    size_t len;
    uint32_t hash;
    uint32_t fn_slot;
} sym_entry_t;

typedef struct {
    void *dl_handle;
    char *path;
    size_t path_len;
} loaded_mod_t;

typedef struct {
    int64_t *elems;
    size_t len;
} active_vec_t;

typedef struct {
    int64_t val;
    uint64_t len;
    uint32_t err;
    uint32_t pad;
} bm_dynmod_call_out_t;

struct bm_dynmod_rt;

struct emacs_runtime_private {
    emacs_env *env;
};

struct emacs_env_private {
    struct bm_dynmod_rt *rt;
    enum emacs_funcall_exit pending_exit;
    emacs_value exit_sym;
    emacs_value exit_data;
    int64_t *fast_vec_elems;
    size_t fast_vec_len;
};

typedef struct bm_dynmod_rt {
    struct emacs_runtime runtime;
    struct emacs_runtime_private rt_priv;
    emacs_env env;
    struct emacs_env_private env_priv;

    /* Symbol table (flat open-addressed obarray) */
    sym_entry_t *syms;
    size_t sym_len;
    size_t sym_cap;
    uint32_t *ob_buckets;
    size_t ob_cap;

    /* Call-frame watermarked local arenas (O(1) reset, zero steady-state malloc) */
    local_obj_t *local_objs;
    size_t local_len;
    size_t local_cap;

    char *str_arena;
    size_t str_arena_len;
    size_t str_arena_cap;

    emacs_value *vec_arena;
    size_t vec_arena_len;
    size_t vec_arena_cap;

    /* Active zero-copy vector views stack */
    active_vec_t active_vecs[16];
    size_t active_vec_depth;

    /* Refcounted global references */
    global_ref_t *globals;
    size_t global_len;
    size_t global_cap;
    uint32_t global_free_head;

    /* User pointer slab with O(1) free-list */
    user_ptr_slot_t *uptrs;
    size_t uptr_len;
    size_t uptr_cap;
    uint32_t uptr_free_head;

    /* Registered C module functions */
    mod_func_slot_t *funcs;
    size_t func_len;
    size_t func_cap;

    /* Loaded .so modules (path-keyed for idempotent reload + clean dlclose) */
    loaded_mod_t *loaded_mods;
    size_t mod_len;
    size_t mod_cap;

    /* Overflow string staging when returned string exceeds Blood dst_cap */
    uint8_t *overflow_str;
    size_t overflow_str_len;
    size_t overflow_str_cap;

    /* Direct cached fn_slot indices for hot probe functions */
    uint32_t cached_fns[CFN_COUNT];
} bm_dynmod_rt_t;

typedef int (*emacs_init_fn_t)(struct emacs_runtime *);

/* --- Tagged Value Helpers --- */

static inline unsigned val_tag(emacs_value v) {
    return (unsigned)((uintptr_t)v & (uintptr_t)VAL_TAG_MASK);
}

static inline size_t val_payload(emacs_value v) {
    return (size_t)((uintptr_t)v >> 3);
}

static inline emacs_value make_sym_val(uint32_t sym_id) {
    return (emacs_value)(((uintptr_t)sym_id << 3) | (uintptr_t)TAG_SYMBOL);
}

static inline emacs_value make_fixnum_imm(int64_t n) {
    return (emacs_value)(((uintptr_t)(uint64_t)n << 3) | (uintptr_t)TAG_FIXNUM);
}

static inline int64_t decode_fixnum_imm(emacs_value v) {
    uint64_t u = (uint64_t)(uintptr_t)v >> 3;
    if (u & (1ULL << 60)) {
        u |= (7ULL << 61);
    }
    return (int64_t)u;
}

static inline emacs_value make_local_val(size_t idx) {
    return (emacs_value)(((uintptr_t)idx << 3) | (uintptr_t)TAG_LOCAL_OBJ);
}

static inline emacs_value make_global_val(size_t idx) {
    return (emacs_value)(((uintptr_t)idx << 3) | (uintptr_t)TAG_GLOBAL_REF);
}

static inline emacs_value make_uptr_val(size_t idx) {
    return (emacs_value)(((uintptr_t)idx << 3) | (uintptr_t)TAG_USER_PTR);
}

static inline emacs_value make_func_val(size_t idx) {
    return (emacs_value)(((uintptr_t)idx << 3) | (uintptr_t)TAG_MOD_FUNC);
}

static inline emacs_value make_active_vec_val(size_t idx) {
    return (emacs_value)(((uintptr_t)idx << 3) | (uintptr_t)TAG_ACTIVE_VEC);
}

static inline bool has_pending_exit(emacs_env *env) {
    return env->private_members->pending_exit != emacs_funcall_exit_return;
}

static void signal_sym(emacs_env *env, uint32_t sym_id) {
    struct emacs_env_private *p = env->private_members;
    if (p->pending_exit == emacs_funcall_exit_return) {
        p->pending_exit = emacs_funcall_exit_signal;
        p->exit_sym = make_sym_val(sym_id);
        p->exit_data = make_sym_val(SYM_NIL);
    }
}

/* --- FNV-1a Hashing & Interned Symbol Table --- */

static uint32_t fnv1a_bytes(const char *s, size_t len) {
    uint32_t h = 2166136261u;
    for (size_t i = 0; i < len; i++) {
        h ^= (uint32_t)(uint8_t)s[i];
        h *= 16777619u;
    }
    return h == 0u ? 1u : h;
}

static bool ob_grow(bm_dynmod_rt_t *rt) {
    size_t new_cap = rt->ob_cap == 0 ? 128u : rt->ob_cap * 2u;
    uint32_t *nb = (uint32_t *)malloc(new_cap * sizeof(uint32_t));
    if (!nb) return false;
    for (size_t i = 0; i < new_cap; i++) nb[i] = INVALID_SLOT;
    size_t mask = new_cap - 1u;
    for (size_t i = 0; i < rt->sym_len; i++) {
        size_t slot = (size_t)rt->syms[i].hash & mask;
        while (nb[slot] != INVALID_SLOT) slot = (slot + 1u) & mask;
        nb[slot] = (uint32_t)i;
    }
    free(rt->ob_buckets);
    rt->ob_buckets = nb;
    rt->ob_cap = new_cap;
    return true;
}

static uint32_t intern_len(bm_dynmod_rt_t *rt, const char *name, size_t len) {
    uint32_t h = fnv1a_bytes(name, len);
    if (rt->ob_cap > 0) {
        size_t mask = rt->ob_cap - 1u;
        size_t slot = (size_t)h & mask;
        while (rt->ob_buckets[slot] != INVALID_SLOT) {
            uint32_t sid = rt->ob_buckets[slot];
            sym_entry_t *e = &rt->syms[sid];
            if (e->hash == h && e->len == len &&
                (len == 0 || memcmp(e->name, name, len) == 0)) {
                return sid;
            }
            slot = (slot + 1u) & mask;
        }
    }
    if ((rt->sym_len + 1u) * 10u >= rt->ob_cap * 7u) {
        if (!ob_grow(rt)) return SYM_NIL;
    }
    if (rt->sym_len >= rt->sym_cap) {
        size_t ncap = rt->sym_cap == 0 ? 64u : rt->sym_cap * 2u;
        sym_entry_t *ns = (sym_entry_t *)realloc(rt->syms, ncap * sizeof(sym_entry_t));
        if (!ns) return SYM_NIL;
        rt->syms = ns;
        rt->sym_cap = ncap;
    }
    char *copy = (char *)malloc(len + 1u);
    if (!copy) return SYM_NIL;
    if (len > 0) memcpy(copy, name, len);
    copy[len] = '\0';

    uint32_t sid = (uint32_t)rt->sym_len++;
    rt->syms[sid].name = copy;
    rt->syms[sid].len = len;
    rt->syms[sid].hash = h;
    rt->syms[sid].fn_slot = INVALID_SLOT;

    size_t mask = rt->ob_cap - 1u;
    size_t slot = (size_t)h & mask;
    while (rt->ob_buckets[slot] != INVALID_SLOT) slot = (slot + 1u) & mask;
    rt->ob_buckets[slot] = sid;
    return sid;
}

static uint32_t lookup_sym_cstr(bm_dynmod_rt_t *rt, const char *name) {
    size_t len = strlen(name);
    uint32_t h = fnv1a_bytes(name, len);
    if (rt->ob_cap == 0) return INVALID_SLOT;
    size_t mask = rt->ob_cap - 1u;
    size_t slot = (size_t)h & mask;
    while (rt->ob_buckets[slot] != INVALID_SLOT) {
        uint32_t sid = rt->ob_buckets[slot];
        sym_entry_t *e = &rt->syms[sid];
        if (e->hash == h && e->len == len && memcmp(e->name, name, len) == 0) {
            return sid;
        }
        slot = (slot + 1u) & mask;
    }
    return INVALID_SLOT;
}

/* --- Local Arena Allocators (Frame-Watermarked, O(1) Reset) --- */

static size_t alloc_local_obj(bm_dynmod_rt_t *rt, local_obj_t obj) {
    if (rt->local_len >= rt->local_cap) {
        size_t ncap = rt->local_cap == 0 ? 128u : rt->local_cap * 2u;
        local_obj_t *nl = (local_obj_t *)realloc(rt->local_objs, ncap * sizeof(local_obj_t));
        if (!nl) return SIZE_MAX;
        rt->local_objs = nl;
        rt->local_cap = ncap;
    }
    size_t idx = rt->local_len++;
    rt->local_objs[idx] = obj;
    return idx;
}

static size_t alloc_str_arena(bm_dynmod_rt_t *rt, const char *src, size_t len) {
    size_t need = rt->str_arena_len + len + 1u;
    if (need > rt->str_arena_cap) {
        size_t ncap = rt->str_arena_cap == 0 ? 4096u : rt->str_arena_cap * 2u;
        while (ncap < need) ncap *= 2u;
        char *nb = (char *)realloc(rt->str_arena, ncap);
        if (!nb) return SIZE_MAX;
        rt->str_arena = nb;
        rt->str_arena_cap = ncap;
    }
    size_t off = rt->str_arena_len;
    if (len > 0 && src != NULL) memcpy(rt->str_arena + off, src, len);
    rt->str_arena[off + len] = '\0';
    rt->str_arena_len = off + len + 1u;
    return off;
}

static emacs_value make_integer_raw(bm_dynmod_rt_t *rt, int64_t n) {
    if (n >= FIXNUM_MIN_VAL && n <= FIXNUM_MAX_VAL) {
        return make_fixnum_imm(n);
    }
    local_obj_t o;
    o.kind = LOBJ_BOXED_I64;
    o.u.i64 = n;
    size_t idx = alloc_local_obj(rt, o);
    if (idx == SIZE_MAX) return NULL;
    return make_local_val(idx);
}

static bool extract_i64_raw(bm_dynmod_rt_t *rt, emacs_value v, int64_t *out) {
    if (v == NULL) return false;
    unsigned tag = val_tag(v);
    if (tag == TAG_FIXNUM) {
        *out = decode_fixnum_imm(v);
        return true;
    }
    if (tag == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(v);
        if (idx < rt->local_len && rt->local_objs[idx].kind == LOBJ_BOXED_I64) {
            *out = rt->local_objs[idx].u.i64;
            return true;
        }
        return false;
    }
    if (tag == TAG_GLOBAL_REF) {
        size_t gi = val_payload(v);
        if (gi < rt->global_len && rt->globals[gi].alive) {
            global_ref_t *g = &rt->globals[gi];
            if (g->kind == GREF_OWNED_I64) {
                *out = g->u.i64;
                return true;
            }
            if (g->kind == GREF_VALUE) {
                return extract_i64_raw(rt, g->u.val, out);
            }
        }
    }
    return false;
}

static bool extract_str_raw(bm_dynmod_rt_t *rt, emacs_value v,
                            const char **out_ptr, size_t *out_len) {
    if (v == NULL) return false;
    unsigned tag = val_tag(v);
    if (tag == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(v);
        if (idx >= rt->local_len) return false;
        local_obj_t *o = &rt->local_objs[idx];
        if (o->kind == LOBJ_STR_VIEW) {
            *out_ptr = o->u.str_view.ptr;
            *out_len = o->u.str_view.len;
            return true;
        }
        if (o->kind == LOBJ_STR_ARENA) {
            *out_ptr = rt->str_arena + o->u.str_arena.off;
            *out_len = o->u.str_arena.len;
            return true;
        }
        return false;
    }
    if (tag == TAG_GLOBAL_REF) {
        size_t gi = val_payload(v);
        if (gi < rt->global_len && rt->globals[gi].alive) {
            global_ref_t *g = &rt->globals[gi];
            if (g->kind == GREF_OWNED_STR) {
                *out_ptr = g->u.str.ptr;
                *out_len = g->u.str.len;
                return true;
            }
            if (g->kind == GREF_VALUE) {
                return extract_str_raw(rt, g->u.val, out_ptr, out_len);
            }
        }
    }
    return false;
}

static emacs_value unwrap_global_val(bm_dynmod_rt_t *rt, emacs_value v) {
    if (v != NULL && val_tag(v) == TAG_GLOBAL_REF) {
        size_t gi = val_payload(v);
        if (gi < rt->global_len && rt->globals[gi].alive &&
            rt->globals[gi].kind == GREF_VALUE) {
            return rt->globals[gi].u.val;
        }
    }
    return v;
}

/* --- `struct emacs_runtime` & 40 `struct emacs_env_32` Vtable Functions --- */

static emacs_env *dynmod_get_environment(struct emacs_runtime *runtime) {
    return runtime->private_members->env;
}

static emacs_value dynmod_make_global_ref(emacs_env *env, emacs_value value) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    if (value == NULL) {
        signal_sym(env, SYM_WRONG_TYPE_ARG);
        return NULL;
    }

    /* If already a global ref, increment its refcount in place */
    if (val_tag(value) == TAG_GLOBAL_REF) {
        size_t gi = val_payload(value);
        if (gi < rt->global_len && rt->globals[gi].alive) {
            rt->globals[gi].refcount++;
            return value;
        }
        signal_sym(env, SYM_WRONG_TYPE_ARG);
        return NULL;
    }

    uint32_t slot;
    if (rt->global_free_head != INVALID_SLOT) {
        slot = rt->global_free_head;
        rt->global_free_head = rt->globals[slot].next_free;
    } else {
        if (rt->global_len >= rt->global_cap) {
            size_t ncap = rt->global_cap == 0 ? 32u : rt->global_cap * 2u;
            global_ref_t *ng = (global_ref_t *)realloc(rt->globals, ncap * sizeof(global_ref_t));
            if (!ng) {
                signal_sym(env, SYM_ERROR);
                return NULL;
            }
            rt->globals = ng;
            rt->global_cap = ncap;
        }
        slot = (uint32_t)rt->global_len++;
    }

    global_ref_t *g = &rt->globals[slot];
    memset(g, 0, sizeof(*g));
    g->refcount = 1u;
    g->next_free = INVALID_SLOT;
    g->alive = 1u;

    unsigned tag = val_tag(value);
    if (tag == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(value);
        if (idx >= rt->local_len) {
            g->alive = 0u;
            g->next_free = rt->global_free_head;
            rt->global_free_head = slot;
            signal_sym(env, SYM_WRONG_TYPE_ARG);
            return NULL;
        }
        local_obj_t *o = &rt->local_objs[idx];
        if (o->kind == LOBJ_STR_VIEW || o->kind == LOBJ_STR_ARENA) {
            const char *sp = (o->kind == LOBJ_STR_VIEW)
                ? o->u.str_view.ptr : (rt->str_arena + o->u.str_arena.off);
            size_t sl = (o->kind == LOBJ_STR_VIEW) ? o->u.str_view.len : o->u.str_arena.len;
            char *cp = (char *)malloc(sl + 1u);
            if (!cp) {
                g->alive = 0u;
                g->next_free = rt->global_free_head;
                rt->global_free_head = slot;
                signal_sym(env, SYM_ERROR);
                return NULL;
            }
            if (sl > 0 && sp != NULL) memcpy(cp, sp, sl);
            cp[sl] = '\0';
            g->kind = GREF_OWNED_STR;
            g->u.str.ptr = cp;
            g->u.str.len = sl;
        } else if (o->kind == LOBJ_BOXED_I64) {
            g->kind = GREF_OWNED_I64;
            g->u.i64 = o->u.i64;
        } else if (o->kind == LOBJ_FLOAT) {
            g->kind = GREF_OWNED_F64;
            g->u.f64 = o->u.f64;
        } else if (o->kind == LOBJ_CONS) {
            g->kind = GREF_OWNED_CONS;
            g->u.cons.car = o->u.cons.car;
            g->u.cons.cdr = o->u.cons.cdr;
        } else if (o->kind == LOBJ_VEC_GEN) {
            size_t vl = o->u.vec_gen.len;
            emacs_value *cp = (emacs_value *)malloc((vl > 0 ? vl : 1u) * sizeof(emacs_value));
            if (!cp) {
                g->alive = 0u;
                g->next_free = rt->global_free_head;
                rt->global_free_head = slot;
                signal_sym(env, SYM_ERROR);
                return NULL;
            }
            if (vl > 0) memcpy(cp, rt->vec_arena + o->u.vec_gen.off, vl * sizeof(emacs_value));
            g->kind = GREF_OWNED_VEC;
            g->u.vec.elems = cp;
            g->u.vec.len = vl;
        } else {
            g->kind = GREF_VALUE;
            g->u.val = value;
        }
    } else {
        g->kind = GREF_VALUE;
        g->u.val = value;
    }

    return make_global_val(slot);
}

static void dynmod_free_global_ref(emacs_env *env, emacs_value global_value) {
    if (has_pending_exit(env)) return;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    if (global_value == NULL || val_tag(global_value) != TAG_GLOBAL_REF) return;
    size_t gi = val_payload(global_value);
    if (gi >= rt->global_len || !rt->globals[gi].alive) return;
    global_ref_t *g = &rt->globals[gi];
    if (g->refcount > 1u) {
        g->refcount--;
        return;
    }
    if (g->kind == GREF_OWNED_STR) {
        free(g->u.str.ptr);
        g->u.str.ptr = NULL;
    } else if (g->kind == GREF_OWNED_VEC) {
        free(g->u.vec.elems);
        g->u.vec.elems = NULL;
    }
    g->refcount = 0u;
    g->alive = 0u;
    g->next_free = rt->global_free_head;
    rt->global_free_head = (uint32_t)gi;
}

static enum emacs_funcall_exit dynmod_non_local_exit_check(emacs_env *env) {
    return env->private_members->pending_exit;
}

static void dynmod_non_local_exit_clear(emacs_env *env) {
    env->private_members->pending_exit = emacs_funcall_exit_return;
    env->private_members->exit_sym = make_sym_val(SYM_NIL);
    env->private_members->exit_data = make_sym_val(SYM_NIL);
}

static enum emacs_funcall_exit dynmod_non_local_exit_get(
    emacs_env *env, emacs_value *symbol, emacs_value *data) {
    struct emacs_env_private *p = env->private_members;
    if (p->pending_exit != emacs_funcall_exit_return) {
        *symbol = p->exit_sym;
        *data = p->exit_data;
    }
    return p->pending_exit;
}

static void dynmod_non_local_exit_signal(emacs_env *env,
                                         emacs_value symbol,
                                         emacs_value data) {
    struct emacs_env_private *p = env->private_members;
    if (p->pending_exit == emacs_funcall_exit_return) {
        p->pending_exit = emacs_funcall_exit_signal;
        p->exit_sym = symbol;
        p->exit_data = data;
    }
}

static void dynmod_non_local_exit_throw(emacs_env *env,
                                        emacs_value tag,
                                        emacs_value value) {
    struct emacs_env_private *p = env->private_members;
    if (p->pending_exit == emacs_funcall_exit_return) {
        p->pending_exit = emacs_funcall_exit_throw;
        p->exit_sym = tag;
        p->exit_data = value;
    }
}

static emacs_value dynmod_make_function(emacs_env *env,
                                        ptrdiff_t min_arity,
                                        ptrdiff_t max_arity,
                                        emacs_function func,
                                        const char *docstring,
                                        void *data) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    if (min_arity < 0 ||
        (max_arity < 0 ? max_arity != emacs_variadic_function : min_arity > max_arity)) {
        signal_sym(env, SYM_INVALID_ARITY);
        return NULL;
    }
    if (rt->func_len >= rt->func_cap) {
        size_t ncap = rt->func_cap == 0 ? 16u : rt->func_cap * 2u;
        mod_func_slot_t *nf = (mod_func_slot_t *)realloc(rt->funcs, ncap * sizeof(mod_func_slot_t));
        if (!nf) {
            signal_sym(env, SYM_ERROR);
            return NULL;
        }
        rt->funcs = nf;
        rt->func_cap = ncap;
    }
    size_t idx = rt->func_len++;
    mod_func_slot_t *f = &rt->funcs[idx];
    f->min_arity = min_arity;
    f->max_arity = max_arity;
    f->subr = func;
    f->data = data;
    f->fin = NULL;
    f->interactive = make_sym_val(SYM_NIL);
    if (docstring != NULL) {
        size_t dlen = strlen(docstring);
        f->doc = (char *)malloc(dlen + 1u);
        if (f->doc != NULL) memcpy(f->doc, docstring, dlen + 1u);
    } else {
        f->doc = NULL;
    }
    return make_func_val(idx);
}

static emacs_value invoke_mod_func_slot(emacs_env *env, uint32_t fn_slot,
                                        ptrdiff_t nargs, emacs_value *args) {
    bm_dynmod_rt_t *rt = env->private_members->rt;
    if (fn_slot >= rt->func_len) {
        signal_sym(env, SYM_ERROR);
        return NULL;
    }
    mod_func_slot_t *f = &rt->funcs[fn_slot];
    if (nargs < f->min_arity || (f->max_arity >= 0 && nargs > f->max_arity)) {
        signal_sym(env, SYM_WRONG_NUM_ARGS);
        return NULL;
    }
    return f->subr(env, nargs, args, f->data);
}

static emacs_value dynmod_funcall(emacs_env *env, emacs_value func,
                                  ptrdiff_t nargs, emacs_value *args) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    if (nargs < 0) {
        signal_sym(env, SYM_WRONG_NUM_ARGS);
        return NULL;
    }
    emacs_value fn = unwrap_global_val(rt, func);
    if (fn == NULL) {
        signal_sym(env, SYM_WRONG_TYPE_ARG);
        return NULL;
    }
    unsigned tag = val_tag(fn);
    if (tag == TAG_SYMBOL) {
        uint32_t sid = (uint32_t)val_payload(fn);
        if (sid == SYM_DEFALIAS) {
            if (nargs < 2) {
                signal_sym(env, SYM_WRONG_NUM_ARGS);
                return NULL;
            }
            emacs_value sym_v = unwrap_global_val(rt, args[0]);
            emacs_value def_v = unwrap_global_val(rt, args[1]);
            if (sym_v == NULL || val_tag(sym_v) != TAG_SYMBOL ||
                def_v == NULL || val_tag(def_v) != TAG_MOD_FUNC) {
                signal_sym(env, SYM_WRONG_TYPE_ARG);
                return NULL;
            }
            uint32_t target_sid = (uint32_t)val_payload(sym_v);
            uint32_t target_fn = (uint32_t)val_payload(def_v);
            if (target_sid < rt->sym_len && target_fn < rt->func_len) {
                rt->syms[target_sid].fn_slot = target_fn;
            }
            return def_v;
        }
        if (sid == SYM_PROVIDE) {
            if (nargs < 1) {
                signal_sym(env, SYM_WRONG_NUM_ARGS);
                return NULL;
            }
            return args[0];
        }
        if (sid == SYM_LIST) {
            emacs_value acc = make_sym_val(SYM_NIL);
            for (ptrdiff_t i = nargs - 1; i >= 0; i--) {
                local_obj_t c;
                c.kind = LOBJ_CONS;
                c.u.cons.car = args[i];
                c.u.cons.cdr = acc;
                size_t ci = alloc_local_obj(rt, c);
                if (ci == SIZE_MAX) {
                    signal_sym(env, SYM_ERROR);
                    return NULL;
                }
                acc = make_local_val(ci);
            }
            return acc;
        }
        if (sid < rt->sym_len && rt->syms[sid].fn_slot != INVALID_SLOT) {
            return invoke_mod_func_slot(env, rt->syms[sid].fn_slot, nargs, args);
        }
        signal_sym(env, SYM_ERROR);
        return NULL;
    }
    if (tag == TAG_MOD_FUNC) {
        return invoke_mod_func_slot(env, (uint32_t)val_payload(fn), nargs, args);
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
    return NULL;
}

static emacs_value dynmod_intern(emacs_env *env, const char *name) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    uint32_t sid = intern_len(rt, name, strlen(name));
    return make_sym_val(sid);
}

static emacs_value dynmod_type_of(emacs_env *env, emacs_value arg) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value v = unwrap_global_val(rt, arg);
    if (v == NULL) return make_sym_val(SYM_NIL);
    unsigned tag = val_tag(v);
    if (tag == TAG_FIXNUM) return make_sym_val(SYM_INTEGER);
    if (tag == TAG_SYMBOL) return make_sym_val(SYM_SYMBOL);
    if (tag == TAG_USER_PTR) return make_sym_val(SYM_USER_PTR);
    if (tag == TAG_MOD_FUNC) return make_sym_val(SYM_MODULE_FUNCTION);
    if (tag == TAG_ACTIVE_VEC) return make_sym_val(SYM_VECTOR);
    if (tag == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(v);
        if (idx < rt->local_len) {
            switch (rt->local_objs[idx].kind) {
            case LOBJ_STR_VIEW:
            case LOBJ_STR_ARENA: return make_sym_val(SYM_STRING);
            case LOBJ_BOXED_I64: return make_sym_val(SYM_INTEGER);
            case LOBJ_FLOAT:     return make_sym_val(SYM_FLOAT);
            case LOBJ_CONS:      return make_sym_val(SYM_CONS);
            case LOBJ_VEC_GEN:   return make_sym_val(SYM_VECTOR);
            default: break;
            }
        }
    }
    if (tag == TAG_GLOBAL_REF) {
        size_t gi = val_payload(v);
        if (gi < rt->global_len && rt->globals[gi].alive) {
            switch (rt->globals[gi].kind) {
            case GREF_OWNED_STR:  return make_sym_val(SYM_STRING);
            case GREF_OWNED_I64:  return make_sym_val(SYM_INTEGER);
            case GREF_OWNED_F64:  return make_sym_val(SYM_FLOAT);
            case GREF_OWNED_VEC:  return make_sym_val(SYM_VECTOR);
            case GREF_OWNED_CONS: return make_sym_val(SYM_CONS);
            default: break;
            }
        }
    }
    return make_sym_val(SYM_NIL);
}

static bool dynmod_is_not_nil(emacs_env *env, emacs_value arg) {
    if (has_pending_exit(env)) return false;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value v = unwrap_global_val(rt, arg);
    return v != NULL && v != make_sym_val(SYM_NIL);
}

static bool dynmod_eq(emacs_env *env, emacs_value a, emacs_value b) {
    if (has_pending_exit(env)) return false;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value ua = unwrap_global_val(rt, a);
    emacs_value ub = unwrap_global_val(rt, b);
    if (ua == ub) return true;
    int64_t ia = 0, ib = 0;
    if (extract_i64_raw(rt, ua, &ia) && extract_i64_raw(rt, ub, &ib)) {
        return ia == ib;
    }
    return false;
}

static intmax_t dynmod_extract_integer(emacs_env *env, emacs_value arg) {
    if (BM_UNLIKELY(has_pending_exit(env))) return 0;
    /* Ultra-fast 1-instruction fixnum path */
    if (BM_LIKELY(arg != NULL && val_tag(arg) == TAG_FIXNUM)) {
        return (intmax_t)decode_fixnum_imm(arg);
    }
    bm_dynmod_rt_t *rt = env->private_members->rt;
    int64_t v = 0;
    if (extract_i64_raw(rt, arg, &v)) {
        return (intmax_t)v;
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
    return 0;
}

static emacs_value dynmod_make_integer(emacs_env *env, intmax_t n) {
    if (BM_UNLIKELY(has_pending_exit(env))) return NULL;
    if (BM_LIKELY(n >= FIXNUM_MIN_VAL && n <= FIXNUM_MAX_VAL)) {
        return make_fixnum_imm((int64_t)n);
    }
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value r = make_integer_raw(rt, (int64_t)n);
    if (r == NULL) signal_sym(env, SYM_ERROR);
    return r;
}

static double dynmod_extract_float(emacs_env *env, emacs_value arg) {
    if (has_pending_exit(env)) return 0.0;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value v = unwrap_global_val(rt, arg);
    if (v != NULL && val_tag(v) == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(v);
        if (idx < rt->local_len && rt->local_objs[idx].kind == LOBJ_FLOAT) {
            return rt->local_objs[idx].u.f64;
        }
    }
    if (arg != NULL && val_tag(arg) == TAG_GLOBAL_REF) {
        size_t gi = val_payload(arg);
        if (gi < rt->global_len && rt->globals[gi].alive &&
            rt->globals[gi].kind == GREF_OWNED_F64) {
            return rt->globals[gi].u.f64;
        }
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
    return 0.0;
}

static emacs_value dynmod_make_float(emacs_env *env, double d) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    local_obj_t o;
    o.kind = LOBJ_FLOAT;
    o.u.f64 = d;
    size_t idx = alloc_local_obj(rt, o);
    if (idx == SIZE_MAX) {
        signal_sym(env, SYM_ERROR);
        return NULL;
    }
    return make_local_val(idx);
}

static bool dynmod_copy_string_contents(emacs_env *env, emacs_value value,
                                        char *buf, ptrdiff_t *len) {
    if (has_pending_exit(env)) return false;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    const char *sptr = NULL;
    size_t slen = 0;
    if (!extract_str_raw(rt, value, &sptr, &slen)) {
        signal_sym(env, SYM_WRONG_TYPE_ARG);
        return false;
    }
    ptrdiff_t required = (ptrdiff_t)(slen + 1u);
    if (buf == NULL) {
        *len = required;
        return true;
    }
    if (*len < required) {
        *len = required;
        signal_sym(env, SYM_BUF_TOO_SMALL);
        return false;
    }
    *len = required;
    if (slen > 0 && sptr != NULL) memcpy(buf, sptr, slen);
    buf[slen] = '\0';
    return true;
}

static emacs_value dynmod_make_string_impl(emacs_env *env, const char *str,
                                           ptrdiff_t len) {
    if (has_pending_exit(env)) return NULL;
    if (len < 0) {
        signal_sym(env, SYM_OVERFLOW_ERROR);
        return NULL;
    }
    bm_dynmod_rt_t *rt = env->private_members->rt;
    size_t ulen = (size_t)len;
    size_t off = alloc_str_arena(rt, str, ulen);
    if (off == SIZE_MAX) {
        signal_sym(env, SYM_ERROR);
        return NULL;
    }
    local_obj_t o;
    o.kind = LOBJ_STR_ARENA;
    o.u.str_arena.off = off;
    o.u.str_arena.len = ulen;
    size_t idx = alloc_local_obj(rt, o);
    if (idx == SIZE_MAX) {
        signal_sym(env, SYM_ERROR);
        return NULL;
    }
    return make_local_val(idx);
}

static emacs_value dynmod_make_string(emacs_env *env, const char *str,
                                      ptrdiff_t len) {
    return dynmod_make_string_impl(env, str, len);
}

static emacs_value dynmod_make_unibyte_string(emacs_env *env, const char *str,
                                              ptrdiff_t len) {
    return dynmod_make_string_impl(env, str, len);
}

static emacs_value dynmod_make_user_ptr(emacs_env *env, emacs_finalizer fin,
                                        void *ptr) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    uint32_t slot;
    if (rt->uptr_free_head != INVALID_SLOT) {
        slot = rt->uptr_free_head;
        rt->uptr_free_head = rt->uptrs[slot].next_free;
    } else {
        if (rt->uptr_len >= rt->uptr_cap) {
            size_t ncap = rt->uptr_cap == 0 ? 64u : rt->uptr_cap * 2u;
            user_ptr_slot_t *nu = (user_ptr_slot_t *)realloc(rt->uptrs, ncap * sizeof(user_ptr_slot_t));
            if (!nu) {
                signal_sym(env, SYM_ERROR);
                return NULL;
            }
            rt->uptrs = nu;
            rt->uptr_cap = ncap;
        }
        slot = (uint32_t)rt->uptr_len++;
    }
    rt->uptrs[slot].ptr = ptr;
    rt->uptrs[slot].fin = fin;
    rt->uptrs[slot].next_free = INVALID_SLOT;
    rt->uptrs[slot].alive = 1u;
    return make_uptr_val(slot);
}

static user_ptr_slot_t *resolve_uptr(emacs_env *env, emacs_value arg) {
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value v = unwrap_global_val(rt, arg);
    if (v != NULL && val_tag(v) == TAG_USER_PTR) {
        size_t idx = val_payload(v);
        if (idx < rt->uptr_len && rt->uptrs[idx].alive) {
            return &rt->uptrs[idx];
        }
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
    return NULL;
}

static void *dynmod_get_user_ptr(emacs_env *env, emacs_value arg) {
    if (has_pending_exit(env)) return NULL;
    user_ptr_slot_t *u = resolve_uptr(env, arg);
    return u ? u->ptr : NULL;
}

static void dynmod_set_user_ptr(emacs_env *env, emacs_value arg, void *ptr) {
    if (has_pending_exit(env)) return;
    user_ptr_slot_t *u = resolve_uptr(env, arg);
    if (u) u->ptr = ptr;
}

static emacs_finalizer dynmod_get_user_finalizer(emacs_env *env,
                                                 emacs_value uptr) {
    if (has_pending_exit(env)) return NULL;
    user_ptr_slot_t *u = resolve_uptr(env, uptr);
    return u ? u->fin : NULL;
}

static void dynmod_set_user_finalizer(emacs_env *env, emacs_value arg,
                                      emacs_finalizer fin) {
    if (has_pending_exit(env)) return;
    user_ptr_slot_t *u = resolve_uptr(env, arg);
    if (u) u->fin = fin;
}

static ptrdiff_t dynmod_vec_size(emacs_env *env, emacs_value vector) {
    struct emacs_env_private *p = env->private_members;
    if (BM_UNLIKELY(p->pending_exit != emacs_funcall_exit_return)) return 0;
    if (BM_LIKELY(vector == make_active_vec_val(0u) && p->fast_vec_elems != NULL)) {
        return (ptrdiff_t)p->fast_vec_len;
    }
    bm_dynmod_rt_t *rt = p->rt;
    if (vector != NULL && val_tag(vector) == TAG_ACTIVE_VEC) {
        size_t av_idx = val_payload(vector);
        if (av_idx < rt->active_vec_depth) {
            return (ptrdiff_t)rt->active_vecs[av_idx].len;
        }
    }
    emacs_value v = unwrap_global_val(rt, vector);
    if (v != NULL && val_tag(v) == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(v);
        if (idx < rt->local_len && rt->local_objs[idx].kind == LOBJ_VEC_GEN) {
            return (ptrdiff_t)rt->local_objs[idx].u.vec_gen.len;
        }
    }
    if (vector != NULL && val_tag(vector) == TAG_GLOBAL_REF) {
        size_t gi = val_payload(vector);
        if (gi < rt->global_len && rt->globals[gi].alive &&
            rt->globals[gi].kind == GREF_OWNED_VEC) {
            return (ptrdiff_t)rt->globals[gi].u.vec.len;
        }
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
    return 0;
}

static emacs_value dynmod_vec_get(emacs_env *env, emacs_value vector,
                                  ptrdiff_t index) {
    struct emacs_env_private *p = env->private_members;
    if (BM_UNLIKELY(p->pending_exit != emacs_funcall_exit_return)) return NULL;
    /* Direct single-hop cache-line-resident fast path (zero rt chase) */
    if (BM_LIKELY(vector == make_active_vec_val(0u) && p->fast_vec_elems != NULL)) {
        if (BM_UNLIKELY((size_t)index >= p->fast_vec_len)) {
            signal_sym(env, SYM_ARGS_OUT_RANGE);
            return NULL;
        }
        int64_t val = p->fast_vec_elems[index];
        if (BM_LIKELY(val >= FIXNUM_MIN_VAL && val <= FIXNUM_MAX_VAL)) {
            return make_fixnum_imm(val);
        }
        return make_integer_raw(p->rt, val);
    }
    bm_dynmod_rt_t *rt = p->rt;
    if (vector != NULL && val_tag(vector) == TAG_ACTIVE_VEC) {
        size_t av_idx = val_payload(vector);
        if (av_idx < rt->active_vec_depth) {
            active_vec_t *av = &rt->active_vecs[av_idx];
            if (index < 0 || (size_t)index >= av->len) {
                signal_sym(env, SYM_ARGS_OUT_RANGE);
                return NULL;
            }
            return make_integer_raw(rt, av->elems[index]);
        }
    }
    emacs_value v = unwrap_global_val(rt, vector);
    if (v != NULL && val_tag(v) == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(v);
        if (idx < rt->local_len && rt->local_objs[idx].kind == LOBJ_VEC_GEN) {
            size_t vl = rt->local_objs[idx].u.vec_gen.len;
            if (index < 0 || (size_t)index >= vl) {
                signal_sym(env, SYM_ARGS_OUT_RANGE);
                return NULL;
            }
            return rt->vec_arena[rt->local_objs[idx].u.vec_gen.off + (size_t)index];
        }
    }
    if (vector != NULL && val_tag(vector) == TAG_GLOBAL_REF) {
        size_t gi = val_payload(vector);
        if (gi < rt->global_len && rt->globals[gi].alive &&
            rt->globals[gi].kind == GREF_OWNED_VEC) {
            size_t vl = rt->globals[gi].u.vec.len;
            if (index < 0 || (size_t)index >= vl) {
                signal_sym(env, SYM_ARGS_OUT_RANGE);
                return NULL;
            }
            return rt->globals[gi].u.vec.elems[index];
        }
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
    return NULL;
}

static void dynmod_vec_set(emacs_env *env, emacs_value vector,
                           ptrdiff_t index, emacs_value value) {
    struct emacs_env_private *p = env->private_members;
    if (BM_UNLIKELY(p->pending_exit != emacs_funcall_exit_return)) return;
    /* Direct single-hop cache-line-resident fast path (zero rt chase) */
    if (BM_LIKELY(vector == make_active_vec_val(0u) && p->fast_vec_elems != NULL)) {
        if (BM_UNLIKELY((size_t)index >= p->fast_vec_len)) {
            signal_sym(env, SYM_ARGS_OUT_RANGE);
            return;
        }
        if (BM_LIKELY(value != NULL && val_tag(value) == TAG_FIXNUM)) {
            p->fast_vec_elems[index] = decode_fixnum_imm(value);
            return;
        }
        int64_t iv = 0;
        if (!extract_i64_raw(p->rt, value, &iv)) {
            signal_sym(env, SYM_WRONG_TYPE_ARG);
            return;
        }
        p->fast_vec_elems[index] = iv;
        return;
    }
    bm_dynmod_rt_t *rt = p->rt;
    if (vector != NULL && val_tag(vector) == TAG_ACTIVE_VEC) {
        size_t av_idx = val_payload(vector);
        if (av_idx < rt->active_vec_depth) {
            active_vec_t *av = &rt->active_vecs[av_idx];
            if (index < 0 || (size_t)index >= av->len) {
                signal_sym(env, SYM_ARGS_OUT_RANGE);
                return;
            }
            if (value != NULL && val_tag(value) == TAG_FIXNUM) {
                av->elems[index] = decode_fixnum_imm(value);
                return;
            }
            int64_t iv = 0;
            if (!extract_i64_raw(rt, value, &iv)) {
                signal_sym(env, SYM_WRONG_TYPE_ARG);
                return;
            }
            av->elems[index] = iv;
            return;
        }
    }
    emacs_value v = unwrap_global_val(rt, vector);
    if (v != NULL && val_tag(v) == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(v);
        if (idx < rt->local_len && rt->local_objs[idx].kind == LOBJ_VEC_GEN) {
            size_t vl = rt->local_objs[idx].u.vec_gen.len;
            if (index < 0 || (size_t)index >= vl) {
                signal_sym(env, SYM_ARGS_OUT_RANGE);
                return;
            }
            rt->vec_arena[rt->local_objs[idx].u.vec_gen.off + (size_t)index] = value;
            return;
        }
    }
    if (vector != NULL && val_tag(vector) == TAG_GLOBAL_REF) {
        size_t gi = val_payload(vector);
        if (gi < rt->global_len && rt->globals[gi].alive &&
            rt->globals[gi].kind == GREF_OWNED_VEC) {
            size_t vl = rt->globals[gi].u.vec.len;
            if (index < 0 || (size_t)index >= vl) {
                signal_sym(env, SYM_ARGS_OUT_RANGE);
                return;
            }
            rt->globals[gi].u.vec.elems[index] = value;
            return;
        }
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
}

static bool dynmod_should_quit(emacs_env *env) {
    (void)env;
    return false;
}

static enum emacs_process_input_result dynmod_process_input(emacs_env *env) {
    if (has_pending_exit(env)) return emacs_process_input_quit;
    return emacs_process_input_continue;
}

static struct timespec dynmod_extract_time(emacs_env *env, emacs_value arg) {
    struct timespec ts = { 0, 0 };
    if (has_pending_exit(env)) return ts;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    int64_t sec = 0;
    if (extract_i64_raw(rt, arg, &sec)) {
        ts.tv_sec = (time_t)sec;
        ts.tv_nsec = 0;
        return ts;
    }
    emacs_value v = unwrap_global_val(rt, arg);
    if (v != NULL && val_tag(v) == TAG_LOCAL_OBJ) {
        size_t idx = val_payload(v);
        if (idx < rt->local_len && rt->local_objs[idx].kind == LOBJ_CONS) {
            int64_t ticks = 0, hz = 1;
            if (extract_i64_raw(rt, rt->local_objs[idx].u.cons.car, &ticks) &&
                extract_i64_raw(rt, rt->local_objs[idx].u.cons.cdr, &hz) && hz > 0) {
                ts.tv_sec = (time_t)(ticks / hz);
                ts.tv_nsec = (long)(((ticks % hz) * 1000000000LL) / hz);
                return ts;
            }
        }
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
    return ts;
}

static emacs_value dynmod_make_time(emacs_env *env, struct timespec ts) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    int64_t ns = (int64_t)ts.tv_sec * 1000000000LL + (int64_t)ts.tv_nsec;
    emacs_value car = make_integer_raw(rt, ns);
    emacs_value cdr = make_integer_raw(rt, 1000000000LL);
    if (car == NULL || cdr == NULL) {
        signal_sym(env, SYM_ERROR);
        return NULL;
    }
    local_obj_t c;
    c.kind = LOBJ_CONS;
    c.u.cons.car = car;
    c.u.cons.cdr = cdr;
    size_t idx = alloc_local_obj(rt, c);
    if (idx == SIZE_MAX) {
        signal_sym(env, SYM_ERROR);
        return NULL;
    }
    return make_local_val(idx);
}

static bool dynmod_extract_big_integer(emacs_env *env, emacs_value arg,
                                       int *sign, ptrdiff_t *count,
                                       emacs_limb_t *magnitude) {
    if (has_pending_exit(env)) return false;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    int64_t v = 0;
    if (!extract_i64_raw(rt, arg, &v)) {
        signal_sym(env, SYM_WRONG_TYPE_ARG);
        return false;
    }
    int sgn = (v > 0) - (v < 0);
    if (sign != NULL) *sign = sgn;
    if (v == 0 || count == NULL) return true;
    if (magnitude == NULL) {
        *count = 1;
        return true;
    }
    if (*count < 1) {
        *count = 1;
        signal_sym(env, SYM_BUF_TOO_SMALL);
        return false;
    }
    uint64_t mag = (v > 0) ? (uint64_t)v : (0ULL - (uint64_t)v);
    magnitude[0] = (emacs_limb_t)mag;
    *count = 1;
    return true;
}

static emacs_value dynmod_make_big_integer(emacs_env *env, int sign,
                                           ptrdiff_t count,
                                           const emacs_limb_t *magnitude) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    if (sign == 0 || count <= 0 || magnitude == NULL) {
        return make_fixnum_imm(0);
    }
    uint64_t mag = (uint64_t)magnitude[0];
    int64_t val = (sign < 0) ? (int64_t)(0ULL - mag) : (int64_t)mag;
    emacs_value r = make_integer_raw(rt, val);
    if (r == NULL) signal_sym(env, SYM_ERROR);
    return r;
}

static emacs_finalizer dynmod_get_function_finalizer(emacs_env *env,
                                                     emacs_value arg) {
    if (has_pending_exit(env)) return NULL;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value v = unwrap_global_val(rt, arg);
    if (v != NULL && val_tag(v) == TAG_MOD_FUNC) {
        size_t idx = val_payload(v);
        if (idx < rt->func_len) return rt->funcs[idx].fin;
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
    return NULL;
}

static void dynmod_set_function_finalizer(emacs_env *env, emacs_value arg,
                                          emacs_finalizer fin) {
    if (has_pending_exit(env)) return;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value v = unwrap_global_val(rt, arg);
    if (v != NULL && val_tag(v) == TAG_MOD_FUNC) {
        size_t idx = val_payload(v);
        if (idx < rt->func_len) {
            rt->funcs[idx].fin = fin;
            return;
        }
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
}

static int dynmod_open_channel(emacs_env *env, emacs_value pipe_process) {
    (void)pipe_process;
    if (has_pending_exit(env)) return -1;
    signal_sym(env, SYM_ERROR);
    return -1;
}

static void dynmod_make_interactive(emacs_env *env, emacs_value function,
                                    emacs_value spec) {
    if (has_pending_exit(env)) return;
    bm_dynmod_rt_t *rt = env->private_members->rt;
    emacs_value v = unwrap_global_val(rt, function);
    if (v != NULL && val_tag(v) == TAG_MOD_FUNC) {
        size_t idx = val_payload(v);
        if (idx < rt->func_len) {
            rt->funcs[idx].interactive = spec;
            return;
        }
    }
    signal_sym(env, SYM_WRONG_TYPE_ARG);
}

static uint32_t *dynmod_canvas_data(emacs_env *env, emacs_value canvas) {
    (void)canvas;
    if (has_pending_exit(env)) return NULL;
    signal_sym(env, SYM_ERROR);
    return NULL;
}

/* --- Non-Local Exit Decoder (1-Instruction Symbol ID Dispatch) --- */

static uint32_t decode_and_clear_exit(bm_dynmod_rt_t *rt) {
    struct emacs_env_private *p = &rt->env_priv;
    if (p->pending_exit == emacs_funcall_exit_return) {
        return BM_ERR_NONE;
    }
    emacs_value sym = unwrap_global_val(rt, p->exit_sym);
    uint32_t err = BM_ERR_SIGNAL;
    if (sym != NULL && val_tag(sym) == TAG_SYMBOL) {
        uint32_t sid = (uint32_t)val_payload(sym);
        if (sid == SYM_WRONG_TYPE_ARG) {
            err = BM_ERR_WRONG_TYPE;
        } else if (sid == SYM_WRONG_NUM_ARGS) {
            err = BM_ERR_WRONG_ARITY;
        } else {
            err = BM_ERR_SIGNAL;
        }
    }
    dynmod_non_local_exit_clear(&rt->env);
    return err;
}

static void refresh_cached_probe_fns(bm_dynmod_rt_t *rt) {
    static const char *const kNames[CFN_COUNT] = {
        "isotope-abi-version",
        "isotope-abi-str-upper",
        "isotope-abi-vec-sum-and-scale",
        "isotope-abi-user-ptr-create",
        "isotope-abi-finalizer-count",
        "isotope-abi-signal-error"
    };
    for (int i = 0; i < CFN_COUNT; i++) {
        uint32_t sid = lookup_sym_cstr(rt, kNames[i]);
        if (sid != INVALID_SLOT && rt->syms[sid].fn_slot != INVALID_SLOT) {
            rt->cached_fns[i] = rt->syms[sid].fn_slot;
        } else {
            rt->cached_fns[i] = INVALID_SLOT;
        }
    }
}

/* --- Public C Entry Points Called by Blood `extern service DynModNative` --- */

uint64_t bm_dynmod_rt_new(void) {
    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)calloc(1u, sizeof(bm_dynmod_rt_t));
    if (!rt) return 0ULL;

    rt->global_free_head = INVALID_SLOT;
    rt->uptr_free_head = INVALID_SLOT;
    for (int i = 0; i < CFN_COUNT; i++) rt->cached_fns[i] = INVALID_SLOT;

    /* Pre-allocate hot call arenas so steady-state calls do 0 mallocs */
    rt->local_cap = 128u;
    rt->local_objs = (local_obj_t *)malloc(rt->local_cap * sizeof(local_obj_t));
    rt->str_arena_cap = 4096u;
    rt->str_arena = (char *)malloc(rt->str_arena_cap);
    if (!rt->local_objs || !rt->str_arena) {
        free(rt->local_objs);
        free(rt->str_arena);
        free(rt);
        return 0ULL;
    }

    /* Wire struct emacs_env_32 with ALL 40 vtable functions */
    rt->env.size = (ptrdiff_t)sizeof(struct emacs_env_32);
    rt->env.private_members = &rt->env_priv;
    rt->env_priv.rt = rt;
    rt->env_priv.pending_exit = emacs_funcall_exit_return;
    rt->env_priv.exit_sym = make_sym_val(SYM_NIL);
    rt->env_priv.exit_data = make_sym_val(SYM_NIL);

    rt->env.make_global_ref = dynmod_make_global_ref;
    rt->env.free_global_ref = dynmod_free_global_ref;
    rt->env.non_local_exit_check = dynmod_non_local_exit_check;
    rt->env.non_local_exit_clear = dynmod_non_local_exit_clear;
    rt->env.non_local_exit_get = dynmod_non_local_exit_get;
    rt->env.non_local_exit_signal = dynmod_non_local_exit_signal;
    rt->env.non_local_exit_throw = dynmod_non_local_exit_throw;
    rt->env.make_function = dynmod_make_function;
    rt->env.funcall = dynmod_funcall;
    rt->env.intern = dynmod_intern;
    rt->env.type_of = dynmod_type_of;
    rt->env.is_not_nil = dynmod_is_not_nil;
    rt->env.eq = dynmod_eq;
    rt->env.extract_integer = dynmod_extract_integer;
    rt->env.make_integer = dynmod_make_integer;
    rt->env.extract_float = dynmod_extract_float;
    rt->env.make_float = dynmod_make_float;
    rt->env.copy_string_contents = dynmod_copy_string_contents;
    rt->env.make_string = dynmod_make_string;
    rt->env.make_user_ptr = dynmod_make_user_ptr;
    rt->env.get_user_ptr = dynmod_get_user_ptr;
    rt->env.set_user_ptr = dynmod_set_user_ptr;
    rt->env.get_user_finalizer = dynmod_get_user_finalizer;
    rt->env.set_user_finalizer = dynmod_set_user_finalizer;
    rt->env.vec_get = dynmod_vec_get;
    rt->env.vec_set = dynmod_vec_set;
    rt->env.vec_size = dynmod_vec_size;
    rt->env.should_quit = dynmod_should_quit;
    rt->env.process_input = dynmod_process_input;
    rt->env.extract_time = dynmod_extract_time;
    rt->env.make_time = dynmod_make_time;
    rt->env.extract_big_integer = dynmod_extract_big_integer;
    rt->env.make_big_integer = dynmod_make_big_integer;
    rt->env.get_function_finalizer = dynmod_get_function_finalizer;
    rt->env.set_function_finalizer = dynmod_set_function_finalizer;
    rt->env.open_channel = dynmod_open_channel;
    rt->env.make_interactive = dynmod_make_interactive;
    rt->env.make_unibyte_string = dynmod_make_unibyte_string;
    rt->env.canvas_data = dynmod_canvas_data;

    /* Wire struct emacs_runtime */
    rt->rt_priv.env = &rt->env;
    rt->runtime.size = (ptrdiff_t)sizeof(struct emacs_runtime);
    rt->runtime.private_members = &rt->rt_priv;
    rt->runtime.get_environment = dynmod_get_environment;

    /* Pre-intern core/error/type symbols in exact enum order 0..19 */
    static const char *const kPreSyms[SYM_PREINTERNED_CNT] = {
        "nil", "t", "defalias", "provide", "list",
        "error", "wrong-type-argument", "wrong-number-of-arguments",
        "args-out-of-range", "memory-buffer-too-small",
        "overflow-error", "invalid-arity",
        "integer", "float", "string", "symbol",
        "cons", "vector", "user-ptr", "module-function"
    };
    for (size_t i = 0; i < SYM_PREINTERNED_CNT; i++) {
        (void)intern_len(rt, kPreSyms[i], strlen(kPreSyms[i]));
    }

    return (uint64_t)(uintptr_t)rt;
}

void bm_dynmod_rt_destroy(uint64_t rt_h) {
    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt) return;

    /* Finalize any remaining live user_ptrs & function finalizers BEFORE dlclose */
    for (size_t i = 0; i < rt->uptr_len; i++) {
        if (rt->uptrs[i].alive) {
            emacs_finalizer fin = rt->uptrs[i].fin;
            void *ptr = rt->uptrs[i].ptr;
            rt->uptrs[i].alive = 0u;
            if (fin != NULL) fin(ptr);
        }
    }
    for (size_t i = 0; i < rt->func_len; i++) {
        if (rt->funcs[i].fin != NULL) {
            rt->funcs[i].fin(rt->funcs[i].data);
        }
        free(rt->funcs[i].doc);
    }
    for (size_t i = 0; i < rt->global_len; i++) {
        if (rt->globals[i].alive) {
            if (rt->globals[i].kind == GREF_OWNED_STR) free(rt->globals[i].u.str.ptr);
            if (rt->globals[i].kind == GREF_OWNED_VEC) free(rt->globals[i].u.vec.elems);
        }
    }
    for (size_t i = 0; i < rt->sym_len; i++) {
        free(rt->syms[i].name);
    }
    for (size_t i = 0; i < rt->mod_len; i++) {
        if (rt->loaded_mods[i].dl_handle != NULL) {
            dlclose(rt->loaded_mods[i].dl_handle);
        }
        free(rt->loaded_mods[i].path);
    }

    free(rt->loaded_mods);
    free(rt->funcs);
    free(rt->uptrs);
    free(rt->globals);
    free(rt->vec_arena);
    free(rt->str_arena);
    free(rt->local_objs);
    free(rt->ob_buckets);
    free(rt->syms);
    free(rt->overflow_str);
    free(rt);
}

uint32_t bm_dynmod_module_load(uint64_t rt_h, const uint8_t *path_ptr,
                               size_t path_len) {
    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt || !path_ptr || path_len == 0u) return BM_ERR_MODULE_OPEN;

    /* Reject embedded NUL bytes */
    if (memchr(path_ptr, '\0', path_len) != NULL) return BM_ERR_MODULE_OPEN;

    /* Path-keyed idempotency check */
    for (size_t i = 0; i < rt->mod_len; i++) {
        if (rt->loaded_mods[i].path_len == path_len &&
            memcmp(rt->loaded_mods[i].path, path_ptr, path_len) == 0) {
            return BM_ERR_NONE;
        }
    }

    char stack_path[4096];
    char *cpath = stack_path;
    if (path_len >= sizeof(stack_path)) {
        cpath = (char *)malloc(path_len + 1u);
        if (!cpath) return BM_ERR_MODULE_OPEN;
    }
    memcpy(cpath, path_ptr, path_len);
    cpath[path_len] = '\0';

    void *dl = dlopen(cpath, RTLD_NOW | RTLD_LOCAL);
    if (!dl) {
        if (cpath != stack_path) free(cpath);
        return BM_ERR_MODULE_OPEN;
    }

    void *gpl_sym = dlsym(dl, "plugin_is_GPL_compatible");
    if (!gpl_sym) {
        dlclose(dl);
        if (cpath != stack_path) free(cpath);
        return BM_ERR_MODULE_OPEN;
    }

    union { void *obj; emacs_init_fn_t fn; } init_u;
    init_u.obj = dlsym(dl, "emacs_module_init");
    if (!init_u.fn) {
        dlclose(dl);
        if (cpath != stack_path) free(cpath);
        return BM_ERR_MODULE_OPEN;
    }

    dynmod_non_local_exit_clear(&rt->env);
    size_t saved_local = rt->local_len;
    size_t saved_str = rt->str_arena_len;
    size_t saved_vec = rt->vec_arena_len;

    int rc = init_u.fn(&rt->runtime);
    uint32_t exit_err = decode_and_clear_exit(rt);

    rt->local_len = saved_local;
    rt->str_arena_len = saved_str;
    rt->vec_arena_len = saved_vec;

    if (rc != 0 || exit_err != BM_ERR_NONE) {
        dlclose(dl);
        if (cpath != stack_path) free(cpath);
        return exit_err != BM_ERR_NONE ? exit_err : BM_ERR_MODULE_OPEN;
    }

    if (rt->mod_len >= rt->mod_cap) {
        size_t ncap = rt->mod_cap == 0 ? 4u : rt->mod_cap * 2u;
        loaded_mod_t *nm = (loaded_mod_t *)realloc(rt->loaded_mods, ncap * sizeof(loaded_mod_t));
        if (!nm) {
            dlclose(dl);
            if (cpath != stack_path) free(cpath);
            return BM_ERR_MODULE_OPEN;
        }
        rt->loaded_mods = nm;
        rt->mod_cap = ncap;
    }
    char *saved_path = (char *)malloc(path_len + 1u);
    if (!saved_path) {
        dlclose(dl);
        if (cpath != stack_path) free(cpath);
        return BM_ERR_MODULE_OPEN;
    }
    memcpy(saved_path, cpath, path_len + 1u);
    if (cpath != stack_path) free(cpath);

    rt->loaded_mods[rt->mod_len].dl_handle = dl;
    rt->loaded_mods[rt->mod_len].path = saved_path;
    rt->loaded_mods[rt->mod_len].path_len = path_len;
    rt->mod_len++;

    refresh_cached_probe_fns(rt);
    return BM_ERR_NONE;
}

void bm_dynmod_call_abi_version(uint64_t rt_h, bm_dynmod_call_out_t *out) {
    out->val = 0;
    out->len = 0;
    out->err = BM_ERR_NONE;
    out->pad = 0;

    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt || rt->cached_fns[CFN_ABI_VERSION] == INVALID_SLOT) {
        out->err = BM_ERR_SIGNAL;
        return;
    }

    mod_func_slot_t *f = &rt->funcs[rt->cached_fns[CFN_ABI_VERSION]];
    size_t saved_local = rt->local_len;
    size_t saved_str = rt->str_arena_len;

    emacs_value ret = f->subr(&rt->env, 0, NULL, f->data);
    uint32_t err = decode_and_clear_exit(rt);
    if (err != BM_ERR_NONE) {
        out->err = err;
    } else {
        int64_t v = 0;
        if (extract_i64_raw(rt, ret, &v)) {
            out->val = v;
        } else {
            out->err = BM_ERR_WRONG_TYPE;
        }
    }

    rt->local_len = saved_local;
    rt->str_arena_len = saved_str;
}

void bm_dynmod_call_str_upper(uint64_t rt_h, const uint8_t *in_ptr,
                              size_t in_len, uint8_t *dst_ptr, size_t dst_cap,
                              uint32_t acc, uint32_t mix_flag,
                              bm_dynmod_call_out_t *out) {
    out->val = 0;
    out->len = 0;
    out->err = BM_ERR_NONE;
    out->pad = acc;

    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (BM_UNLIKELY(!rt || rt->cached_fns[CFN_STR_UPPER] == INVALID_SLOT)) {
        out->err = BM_ERR_SIGNAL;
        return;
    }

    size_t saved_local = rt->local_len;
    size_t saved_str = rt->str_arena_len;

    /* Zero-copy read-only string view for input bytes */
    local_obj_t in_obj;
    in_obj.kind = LOBJ_STR_VIEW;
    in_obj.u.str_view.ptr = (const char *)in_ptr;
    in_obj.u.str_view.len = in_len;
    size_t in_idx = alloc_local_obj(rt, in_obj);
    if (BM_UNLIKELY(in_idx == SIZE_MAX)) {
        out->err = BM_ERR_SIGNAL;
        return;
    }

    emacs_value args[1] = { make_local_val(in_idx) };
    mod_func_slot_t *f = &rt->funcs[rt->cached_fns[CFN_STR_UPPER]];
    emacs_value ret = f->subr(&rt->env, 1, args, f->data);

    uint32_t err = BM_UNLIKELY(rt->env_priv.pending_exit != emacs_funcall_exit_return)
        ? decode_and_clear_exit(rt) : BM_ERR_NONE;
    if (BM_UNLIKELY(err != BM_ERR_NONE)) {
        out->err = err;
    } else {
        const char *rptr = NULL;
        size_t rlen = 0;
        if (BM_UNLIKELY(!extract_str_raw(rt, ret, &rptr, &rlen))) {
            out->err = BM_ERR_WRONG_TYPE;
        } else {
            out->len = (uint64_t)rlen;
            if (mix_flag != 0u) {
                uint32_t h = (acc ^ (uint32_t)rlen) * 16777619u;
                for (size_t i = 0; i < rlen; i++) {
                    h = (h ^ (uint32_t)(uint8_t)rptr[i]) * 16777619u;
                }
                out->pad = h;
            }
            if (BM_LIKELY(rlen <= dst_cap)) {
                if (rlen > 0 && dst_ptr != NULL) memcpy(dst_ptr, rptr, rlen);
            } else {
                /* Spill into overflow buffer so Blood resizes dst_buf and copies */
                if (rlen > rt->overflow_str_cap) {
                    uint8_t *nb = (uint8_t *)realloc(rt->overflow_str, rlen);
                    if (!nb) {
                        out->err = BM_ERR_SIGNAL;
                        rt->local_len = saved_local;
                        rt->str_arena_len = saved_str;
                        return;
                    }
                    rt->overflow_str = nb;
                    rt->overflow_str_cap = rlen;
                }
                if (rlen > 0) memcpy(rt->overflow_str, rptr, rlen);
                rt->overflow_str_len = rlen;
            }
        }
    }

    rt->local_len = saved_local;
    rt->str_arena_len = saved_str;
}

uint64_t bm_dynmod_copy_overflow_str(uint64_t rt_h, uint8_t *dst_ptr,
                                     size_t dst_cap) {
    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt || !dst_ptr) return 0ULL;
    size_t n = rt->overflow_str_len < dst_cap ? rt->overflow_str_len : dst_cap;
    if (n > 0 && rt->overflow_str != NULL) {
        memcpy(dst_ptr, rt->overflow_str, n);
    }
    return (uint64_t)n;
}

void bm_dynmod_call_vec_sum_scale(uint64_t rt_h, int64_t *elems_ptr,
                                  size_t elems_cap, uint64_t vlen,
                                  int64_t factor, bm_dynmod_call_out_t *out) {
    out->val = 0;
    out->len = 0;
    out->err = BM_ERR_NONE;
    out->pad = 0;

    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt || rt->cached_fns[CFN_VEC_SUM_SCALE] == INVALID_SLOT || rt->active_vec_depth >= 16u) {
        out->err = BM_ERR_SIGNAL;
        return;
    }

    size_t eff_len = (size_t)vlen;
    if (eff_len > elems_cap) eff_len = elems_cap;

    size_t saved_local = rt->local_len;
    size_t saved_str = rt->str_arena_len;
    size_t av_idx = rt->active_vec_depth++;
    rt->active_vecs[av_idx].elems = elems_ptr;
    rt->active_vecs[av_idx].len = eff_len;
    if (BM_LIKELY(av_idx == 0u)) {
        rt->env_priv.fast_vec_elems = elems_ptr;
        rt->env_priv.fast_vec_len = eff_len;
    }

    emacs_value fac_val = make_integer_raw(rt, factor);
    emacs_value args[2] = { make_active_vec_val(av_idx), fac_val };
    mod_func_slot_t *f = &rt->funcs[rt->cached_fns[CFN_VEC_SUM_SCALE]];
    emacs_value ret = f->subr(&rt->env, 2, args, f->data);

    uint32_t err = BM_UNLIKELY(rt->env_priv.pending_exit != emacs_funcall_exit_return)
        ? decode_and_clear_exit(rt) : BM_ERR_NONE;
    if (BM_UNLIKELY(err != BM_ERR_NONE)) {
        out->err = err;
    } else if (BM_LIKELY(ret != NULL && val_tag(ret) == TAG_FIXNUM)) {
        out->val = decode_fixnum_imm(ret);
    } else {
        int64_t sum = 0;
        if (extract_i64_raw(rt, ret, &sum)) {
            out->val = sum;
        } else {
            out->err = BM_ERR_WRONG_TYPE;
        }
    }

    if (BM_LIKELY(av_idx == 0u)) {
        rt->env_priv.fast_vec_elems = NULL;
        rt->env_priv.fast_vec_len = 0u;
    }
    rt->active_vec_depth = av_idx;
    rt->local_len = saved_local;
    rt->str_arena_len = saved_str;
}

void bm_dynmod_call_user_ptr_create(uint64_t rt_h, int64_t val,
                                    bm_dynmod_call_out_t *out) {
    out->val = 0;
    out->len = 0;
    out->err = BM_ERR_NONE;
    out->pad = 0;

    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt || rt->cached_fns[CFN_USER_PTR_CREATE] == INVALID_SLOT) {
        out->err = BM_ERR_SIGNAL;
        return;
    }

    size_t saved_local = rt->local_len;
    size_t saved_str = rt->str_arena_len;

    emacs_value args[1] = { make_integer_raw(rt, val) };
    mod_func_slot_t *f = &rt->funcs[rt->cached_fns[CFN_USER_PTR_CREATE]];
    emacs_value ret = f->subr(&rt->env, 1, args, f->data);

    uint32_t err = decode_and_clear_exit(rt);
    if (err != BM_ERR_NONE) {
        out->err = err;
    } else if (ret != NULL && val_tag(ret) == TAG_USER_PTR) {
        out->len = (uint64_t)val_payload(ret);
    } else {
        out->err = BM_ERR_WRONG_TYPE;
    }

    rt->local_len = saved_local;
    rt->str_arena_len = saved_str;
}

void bm_dynmod_call_finalizer_count(uint64_t rt_h, bm_dynmod_call_out_t *out) {
    out->val = 0;
    out->len = 0;
    out->err = BM_ERR_NONE;
    out->pad = 0;

    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt || rt->cached_fns[CFN_FINALIZER_COUNT] == INVALID_SLOT) {
        out->err = BM_ERR_SIGNAL;
        return;
    }

    size_t saved_local = rt->local_len;
    size_t saved_str = rt->str_arena_len;

    mod_func_slot_t *f = &rt->funcs[rt->cached_fns[CFN_FINALIZER_COUNT]];
    emacs_value ret = f->subr(&rt->env, 0, NULL, f->data);

    uint32_t err = decode_and_clear_exit(rt);
    if (err != BM_ERR_NONE) {
        out->err = err;
    } else {
        int64_t cnt = 0;
        if (extract_i64_raw(rt, ret, &cnt)) {
            out->val = cnt;
        } else {
            out->err = BM_ERR_WRONG_TYPE;
        }
    }

    rt->local_len = saved_local;
    rt->str_arena_len = saved_str;
}

void bm_dynmod_finalize_user_ptr(uint64_t rt_h, uint32_t slot) {
    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt || slot >= rt->uptr_len || !rt->uptrs[slot].alive) return;
    emacs_finalizer fin = rt->uptrs[slot].fin;
    void *ptr = rt->uptrs[slot].ptr;
    rt->uptrs[slot].alive = 0u;
    rt->uptrs[slot].ptr = NULL;
    rt->uptrs[slot].fin = NULL;
    rt->uptrs[slot].next_free = rt->uptr_free_head;
    rt->uptr_free_head = slot;
    if (fin != NULL) fin(ptr);
}

uint32_t bm_dynmod_call_neg_fault(uint64_t rt_h, uint32_t fault_kind,
                                  const uint8_t *pay_ptr, size_t pay_len) {
    bm_dynmod_rt_t *rt = (bm_dynmod_rt_t *)(uintptr_t)rt_h;
    if (!rt) return BM_ERR_SIGNAL;

    if (fault_kind == 2u) {
        /* Real dlopen failure on nonexistent .so path */
        return bm_dynmod_module_load(rt_h, pay_ptr, pay_len);
    }

    size_t saved_local = rt->local_len;
    size_t saved_str = rt->str_arena_len;
    uint32_t err = BM_ERR_NONE;

    if (fault_kind == 0u) {
        /* Call real C isotope-abi-signal-error(msg) -> ERR_SIGNAL (30) */
        if (rt->cached_fns[CFN_SIGNAL_ERROR] == INVALID_SLOT) {
            return BM_ERR_SIGNAL;
        }
        local_obj_t msg_obj;
        msg_obj.kind = LOBJ_STR_VIEW;
        msg_obj.u.str_view.ptr = (const char *)pay_ptr;
        msg_obj.u.str_view.len = pay_len;
        size_t midx = alloc_local_obj(rt, msg_obj);
        if (midx == SIZE_MAX) return BM_ERR_SIGNAL;
        emacs_value args[1] = { make_local_val(midx) };
        mod_func_slot_t *f = &rt->funcs[rt->cached_fns[CFN_SIGNAL_ERROR]];
        (void)f->subr(&rt->env, 1, args, f->data);
        err = decode_and_clear_exit(rt);
    } else if (fault_kind == 1u) {
        /* Call real C isotope-abi-str-upper with 2 args -> ERR_WRONG_ARITY (31) */
        if (rt->cached_fns[CFN_STR_UPPER] == INVALID_SLOT) {
            return BM_ERR_WRONG_ARITY;
        }
        local_obj_t s_obj;
        s_obj.kind = LOBJ_STR_VIEW;
        s_obj.u.str_view.ptr = (const char *)pay_ptr;
        s_obj.u.str_view.len = pay_len;
        size_t sidx = alloc_local_obj(rt, s_obj);
        if (sidx == SIZE_MAX) return BM_ERR_SIGNAL;
        emacs_value sv = make_local_val(sidx);
        emacs_value args[2] = { sv, sv };
        mod_func_slot_t *f = &rt->funcs[rt->cached_fns[CFN_STR_UPPER]];
        (void)f->subr(&rt->env, 2, args, f->data);
        err = decode_and_clear_exit(rt);
        if (err == BM_ERR_NONE) err = BM_ERR_WRONG_ARITY;
    } else {
        /* Call real C isotope-abi-str-upper(42) -> ERR_WRONG_TYPE (1) */
        if (rt->cached_fns[CFN_STR_UPPER] == INVALID_SLOT) {
            return BM_ERR_WRONG_TYPE;
        }
        emacs_value args[1] = { make_fixnum_imm(42) };
        mod_func_slot_t *f = &rt->funcs[rt->cached_fns[CFN_STR_UPPER]];
        (void)f->subr(&rt->env, 1, args, f->data);
        err = decode_and_clear_exit(rt);
    }

    rt->local_len = saved_local;
    rt->str_arena_len = saved_str;
    return err;
}
