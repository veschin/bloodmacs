#define _GNU_SOURCE
#include <emacs-module.h>

#include <dlfcn.h>
#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/* Error codes matching pkg_l6_ffi/API_CONTRACT.txt */
#define DM_ERR_NONE         0u
#define DM_ERR_WRONG_TYPE   1u
#define DM_ERR_SIGNAL       30u
#define DM_ERR_WRONG_ARITY  31u
#define DM_ERR_MODULE_OPEN  32u
#define DM_STATUS_NEED_GROW 100u

/* Value tags for struct emacs_value_tag */
enum dm_val_kind {
    DM_VAL_NIL = 0,
    DM_VAL_INT = 1,
    DM_VAL_FLOAT = 2,
    DM_VAL_SYM = 3,
    DM_VAL_STR_VIEW = 4,
    DM_VAL_STR_ARENA = 5,
    DM_VAL_STR_DIRECT = 6,
    DM_VAL_VEC_VIEW = 7,
    DM_VAL_FUNC = 8,
    DM_VAL_USER_PTR = 9,
    DM_VAL_CONS = 10,
    DM_VAL_TIME = 11
};

/* Pre-interned canonical symbol IDs (O(1) integer comparison, zero strcmp on hot/error paths) */
enum dm_builtin_sym {
    SYM_NIL = 0,
    SYM_T = 1,
    SYM_DEFALIAS = 2,
    SYM_PROVIDE = 3,
    SYM_LIST = 4,
    SYM_CONS = 5,
    SYM_CAR = 6,
    SYM_CDR = 7,
    SYM_ERROR = 8,
    SYM_WRONG_TYPE = 9,
    SYM_WRONG_ARITY = 10,
    SYM_ARGS_OUT_OF_RANGE = 11,
    SYM_OVERFLOW_ERROR = 12,
    SYM_MEM_BUF_TOO_SMALL = 13,
    SYM_INVALID_ARITY = 14,
    SYM_TY_INTEGER = 15,
    SYM_TY_FLOAT = 16,
    SYM_TY_STRING = 17,
    SYM_TY_VECTOR = 18,
    SYM_TY_SYMBOL = 19,
    SYM_TY_USER_PTR = 20,
    SYM_TY_MOD_FUNC = 21,
    SYM_BUILTIN_COUNT = 22
};

struct emacs_value_tag {
    uint32_t kind;
    uint32_t aux;
    union {
        int64_t i;
        double f;
        const char *str_view;
        uint64_t str_off;
        int64_t *vec_ptr;
        uint64_t u;
    } as;
};

/* Compact 16-byte POD structs matching Blood @repr(C) DmStrOut / DmI64Out */
typedef struct {
    uint64_t out_len;
    uint32_t status;
    uint32_t pad;
} DmStrOut;

typedef struct {
    int64_t value;
    uint32_t status;
    uint32_t pad;
} DmI64Out;

/* Local handle bump-frame (512 tags inline = 8 KiB in L1D, matching emacs-module.c value_frame_size) */
#define DM_FRAME_CAP 512u

struct dm_val_frame {
    struct emacs_value_tag slots[DM_FRAME_CAP];
    struct dm_val_frame *next;
};

/* Pointer-stable chunked global ref pool (32 slots inline, fixed overflow chunks never realloc'd) */
#define DM_GREF_CHUNK_CAP 32u

struct dm_gref_slot {
    struct emacs_value_tag val;
    uint64_t refcount;
    struct dm_gref_slot *next_free;
    uint8_t owns_str;
};

struct dm_gref_chunk {
    struct dm_gref_slot slots[DM_GREF_CHUNK_CAP];
    uint32_t used;
    struct dm_gref_chunk *next;
};

/* Per-call cons scratch (for error data lists, zero malloc) */
#define DM_CONS_INLINE_CAP 32u

struct dm_cons_cell {
    struct emacs_value_tag car;
    struct emacs_value_tag cdr;
};

/* Interned symbol entry */
struct dm_sym_entry {
    uint32_t name_off;
    uint32_t name_len;
    uint32_t hash;
    int32_t fdef;
};

/* Registered module C function */
struct dm_mod_func {
    emacs_function subr;
    void *data;
    emacs_finalizer finalizer;
    ptrdiff_t min_arity;
    ptrdiff_t max_arity;
    uint8_t interactive;
};

/* Tracked user_ptr slot with O(1) intrusive free-list */
#define DM_NO_FREE UINT32_MAX

struct dm_uptr_slot {
    void *ptr;
    emacs_finalizer fin;
    uint32_t next_free;
    uint8_t alive;
};

/* Loaded dynamic library entry */
struct dm_lib_entry {
    void *dl_handle;
    char *path;
    size_t path_len;
};

struct dm_runtime;

struct emacs_runtime_private {
    emacs_env *env;
};

/* Hot cache-line-0 layout: pending_nle, frame_off, frame_slots, cur_frame, rt all in first 32 bytes! */
struct emacs_env_private {
    enum emacs_funcall_exit pending_nle;
    uint32_t frame_off;
    struct emacs_value_tag *frame_slots;
    struct dm_val_frame *cur_frame;
    struct dm_runtime *rt;
    struct emacs_value_tag nle_symbol;
    struct emacs_value_tag nle_data;
    struct dm_val_frame primary_frame;
};

struct dm_runtime {
    struct emacs_env_32 env;
    struct emacs_env_private env_priv;
    struct emacs_runtime rt_pub;
    struct emacs_runtime_private rt_priv;

    /* Nested call depth (reset local arenas only at depth 0) */
    uint32_t call_depth;

    /* Zero-copy direct output buffer for hot make_string inside dm_call_str_upper */
    char *direct_out_ptr;
    size_t direct_out_cap;

    /* Reusable byte arena for general make_string / overflow (4 KiB initial, grows on demand) */
    char *str_arena;
    size_t str_used;
    size_t str_cap;
    size_t pending_str_off;
    size_t pending_str_len;
    uint8_t has_pending_str;

    /* Per-call cons arena (inline 32 + heap fallback) */
    struct dm_cons_cell inline_cons[DM_CONS_INLINE_CAP];
    struct dm_cons_cell *extra_cons;
    uint32_t cons_used;
    uint32_t extra_cons_cap;

    /* Pointer-stable chunked global refs */
    struct dm_gref_chunk gref_initial;
    struct dm_gref_chunk *gref_cur;
    struct dm_gref_slot *gref_free;

    /* Open-addressed symbol intern table */
    struct dm_sym_entry *syms;
    uint32_t sym_count;
    uint32_t sym_cap;
    uint32_t *ob_buckets;
    uint32_t ob_cap;
    char *sym_names;
    size_t sym_names_used;
    size_t sym_names_cap;

    /* Registered module functions + O(1) cached probe dispatch indices */
    struct dm_mod_func *funcs;
    uint32_t func_count;
    uint32_t func_cap;
    int32_t fn_abi_version;
    int32_t fn_str_upper;
    int32_t fn_vec_sum_scale;
    int32_t fn_uptr_create;
    int32_t fn_fin_count;
    int32_t fn_signal_error;

    /* Flat user_ptr registry with O(1) free-list */
    struct dm_uptr_slot *uptrs;
    uint32_t uptr_count;
    uint32_t uptr_cap;
    uint32_t uptr_free_head;

    /* Loaded .so registry */
    struct dm_lib_entry *libs;
    uint32_t lib_count;
    uint32_t lib_cap;
};

/* --- FNV-1a 32-bit Hash for Symbol Interning --- */

static uint32_t
dm_hash_bytes(const char *s, size_t n)
{
    uint32_t h = 2166136261u;
    for (size_t i = 0; i < n; i++) {
        h ^= (uint8_t)s[i];
        h *= 16777619u;
    }
    return h == 0u ? 1u : h;
}

/* --- Non-Local Exit Helpers --- */

static inline void
dm_signal_builtin(struct emacs_env_private *p, uint32_t sym_id, struct emacs_value_tag data)
{
    if (p->pending_nle == emacs_funcall_exit_return) {
        p->pending_nle = emacs_funcall_exit_signal;
        p->nle_symbol.kind = DM_VAL_SYM;
        p->nle_symbol.aux = sym_id;
        p->nle_symbol.as.u = 0u;
        p->nle_data = data;
    }
}

static __attribute__((noinline, cold)) void
dm_signal_nil_data(struct emacs_env_private *p, uint32_t sym_id)
{
    struct emacs_value_tag nil_tag;
    nil_tag.kind = DM_VAL_NIL;
    nil_tag.aux = 0u;
    nil_tag.as.u = 0u;
    dm_signal_builtin(p, sym_id, nil_tag);
}

static __attribute__((noinline, cold)) uint32_t
dm_classify_and_clear_nle_slow(struct emacs_env_private *p)
{
    enum emacs_funcall_exit ex = p->pending_nle;
    uint32_t code = DM_ERR_SIGNAL;
    if (ex == emacs_funcall_exit_signal && p->nle_symbol.kind == DM_VAL_SYM) {
        uint32_t sid = p->nle_symbol.aux;
        if (sid == SYM_WRONG_TYPE) {
            code = DM_ERR_WRONG_TYPE;
        } else if (sid == SYM_WRONG_ARITY) {
            code = DM_ERR_WRONG_ARITY;
        } else {
            code = DM_ERR_SIGNAL;
        }
    }
    p->pending_nle = emacs_funcall_exit_return;
    return code;
}

static inline uint32_t
dm_classify_and_clear_nle(struct emacs_env_private *p)
{
    if (__builtin_expect(p->pending_nle == emacs_funcall_exit_return, 1)) {
        return DM_ERR_NONE;
    }
    return dm_classify_and_clear_nle_slow(p);
}

/* --- Local Handle Bump Arena (Cache-Line-0 Fast Path, Zero Malloc on Hot Path) --- */

static __attribute__((noinline, cold)) emacs_value
dm_alloc_val_slow(struct emacs_env_private *p, struct emacs_value_tag tag)
{
    struct dm_val_frame *nf = (struct dm_val_frame *)malloc(sizeof(*nf));
    if (!nf) {
        dm_signal_nil_data(p, SYM_ERROR);
        return NULL;
    }
    nf->next = NULL;
    nf->slots[0] = tag;
    p->cur_frame->next = nf;
    p->cur_frame = nf;
    p->frame_slots = nf->slots;
    p->frame_off = 1u;
    return &nf->slots[0];
}

static inline emacs_value
dm_alloc_val(struct emacs_env_private *p, struct emacs_value_tag tag)
{
    uint32_t off = p->frame_off;
    if (__builtin_expect(off < DM_FRAME_CAP, 1)) {
        emacs_value v = &p->frame_slots[off];
        p->frame_off = off + 1u;
        *v = tag;
        return v;
    }
    return dm_alloc_val_slow(p, tag);
}

static inline emacs_value
dm_alloc_int_fast(struct emacs_env_private *p, int64_t n)
{
    uint32_t off = p->frame_off;
    if (__builtin_expect(off < DM_FRAME_CAP, 1)) {
        emacs_value v = &p->frame_slots[off];
        p->frame_off = off + 1u;
        v->kind = DM_VAL_INT;
        v->as.i = n;
        return v;
    }
    struct emacs_value_tag tag;
    tag.kind = DM_VAL_INT;
    tag.aux = 0u;
    tag.as.i = n;
    return dm_alloc_val_slow(p, tag);
}

static __attribute__((noinline, cold)) void
dm_free_overflow_frames(struct emacs_env_private *p)
{
    struct dm_val_frame *ov = p->primary_frame.next;
    while (ov != NULL) {
        struct dm_val_frame *nxt = ov->next;
        free(ov);
        ov = nxt;
    }
    p->primary_frame.next = NULL;
    p->cur_frame = &p->primary_frame;
    p->frame_slots = p->primary_frame.slots;
}

static inline void
dm_reset_call_arenas(struct dm_runtime *rt)
{
    struct emacs_env_private *p = &rt->env_priv;
    if (__builtin_expect(p->primary_frame.next != NULL, 0)) {
        dm_free_overflow_frames(p);
    }
    p->frame_off = 0u;
    rt->cons_used = 0u;
    if (!rt->has_pending_str) {
        rt->str_used = 0u;
    }
}

static inline emacs_value
dm_make_nil_val(struct emacs_env_private *p)
{
    struct emacs_value_tag t;
    t.kind = DM_VAL_NIL;
    t.aux = 0u;
    t.as.u = 0u;
    return dm_alloc_val(p, t);
}

static inline emacs_value
dm_make_sym_val(struct emacs_env_private *p, uint32_t sym_id)
{
    struct emacs_value_tag t;
    t.kind = DM_VAL_SYM;
    t.aux = sym_id;
    t.as.u = 0u;
    return dm_alloc_val(p, t);
}

/* --- Symbol Interning Table --- */

static bool
dm_ob_grow(struct dm_runtime *rt)
{
    uint32_t new_cap = rt->ob_cap * 2u;
    uint32_t *nb = (uint32_t *)malloc((size_t)new_cap * sizeof(uint32_t));
    if (!nb) return false;
    for (uint32_t i = 0; i < new_cap; i++) nb[i] = UINT32_MAX;
    uint32_t mask = new_cap - 1u;
    for (uint32_t i = 0; i < rt->ob_cap; i++) {
        uint32_t sid = rt->ob_buckets[i];
        if (sid != UINT32_MAX) {
            uint32_t s = rt->syms[sid].hash & mask;
            while (nb[s] != UINT32_MAX) s = (s + 1u) & mask;
            nb[s] = sid;
        }
    }
    free(rt->ob_buckets);
    rt->ob_buckets = nb;
    rt->ob_cap = new_cap;
    return true;
}

static uint32_t
dm_intern_len(struct dm_runtime *rt, const char *name, size_t nlen)
{
    uint32_t h = dm_hash_bytes(name, nlen);
    uint32_t mask = rt->ob_cap - 1u;
    uint32_t s = h & mask;
    while (rt->ob_buckets[s] != UINT32_MAX) {
        uint32_t sid = rt->ob_buckets[s];
        struct dm_sym_entry *e = &rt->syms[sid];
        if (e->hash == h && e->name_len == (uint32_t)nlen &&
            (nlen == 0 || memcmp(rt->sym_names + e->name_off, name, nlen) == 0)) {
            return sid;
        }
        s = (s + 1u) & mask;
    }

    if ((uint64_t)(rt->sym_count + 1u) * 10u > (uint64_t)rt->ob_cap * 7u) {
        if (!dm_ob_grow(rt)) return SYM_NIL;
    }
    if (rt->sym_count == rt->sym_cap) {
        uint32_t ncap = rt->sym_cap * 2u;
        struct dm_sym_entry *ns = (struct dm_sym_entry *)realloc(rt->syms, (size_t)ncap * sizeof(*ns));
        if (!ns) return SYM_NIL;
        rt->syms = ns;
        rt->sym_cap = ncap;
    }
    if (rt->sym_names_used + nlen + 1u > rt->sym_names_cap) {
        size_t ncap = rt->sym_names_cap * 2u;
        while (ncap < rt->sym_names_used + nlen + 1u) ncap *= 2u;
        char *nn = (char *)realloc(rt->sym_names, ncap);
        if (!nn) return SYM_NIL;
        rt->sym_names = nn;
        rt->sym_names_cap = ncap;
    }

    uint32_t off = (uint32_t)rt->sym_names_used;
    if (nlen > 0) memcpy(rt->sym_names + off, name, nlen);
    rt->sym_names[off + nlen] = '\0';
    rt->sym_names_used += nlen + 1u;

    uint32_t sid = rt->sym_count++;
    rt->syms[sid].name_off = off;
    rt->syms[sid].name_len = (uint32_t)nlen;
    rt->syms[sid].hash = h;
    rt->syms[sid].fdef = -1;

    uint32_t m2 = rt->ob_cap - 1u;
    uint32_t slot = h & m2;
    while (rt->ob_buckets[slot] != UINT32_MAX) slot = (slot + 1u) & m2;
    rt->ob_buckets[slot] = sid;
    return sid;
}

static inline uint32_t
dm_intern_cstr(struct dm_runtime *rt, const char *name)
{
    return dm_intern_len(rt, name, strlen(name));
}

/* --- String Arena Allocation (Fallback When Direct Out Not Active) --- */

static bool
dm_str_arena_append(struct dm_runtime *rt, const char *src, size_t len, uint64_t *out_off)
{
    size_t need = rt->str_used + len + 1u;
    if (__builtin_expect(need > rt->str_cap, 0)) {
        size_t ncap = rt->str_cap ? rt->str_cap * 2u : 4096u;
        while (ncap < need) ncap *= 2u;
        char *nb = (char *)realloc(rt->str_arena, ncap);
        if (!nb) return false;
        rt->str_arena = nb;
        rt->str_cap = ncap;
    }
    uint64_t off = (uint64_t)rt->str_used;
    if (len > 0 && src != NULL) {
        memcpy(rt->str_arena + off, src, len);
    }
    rt->str_arena[off + len] = '\0';
    rt->str_used += len + 1u;
    *out_off = off;
    return true;
}

/* --- Per-Call Cons Allocation --- */

static uint32_t
dm_alloc_cons_cell(struct dm_runtime *rt, struct emacs_value_tag car, struct emacs_value_tag cdr)
{
    uint32_t idx = rt->cons_used;
    if (idx < DM_CONS_INLINE_CAP) {
        rt->inline_cons[idx].car = car;
        rt->inline_cons[idx].cdr = cdr;
        rt->cons_used = idx + 1u;
        return idx;
    }
    uint32_t eidx = idx - DM_CONS_INLINE_CAP;
    if (eidx >= rt->extra_cons_cap) {
        uint32_t ncap = rt->extra_cons_cap ? rt->extra_cons_cap * 2u : 32u;
        struct dm_cons_cell *nc = (struct dm_cons_cell *)realloc(rt->extra_cons, (size_t)ncap * sizeof(*nc));
        if (!nc) return UINT32_MAX;
        rt->extra_cons = nc;
        rt->extra_cons_cap = ncap;
    }
    rt->extra_cons[eidx].car = car;
    rt->extra_cons[eidx].cdr = cdr;
    rt->cons_used = idx + 1u;
    return idx;
}

static inline struct dm_cons_cell *
dm_get_cons_cell(struct dm_runtime *rt, uint32_t idx)
{
    if (idx < DM_CONS_INLINE_CAP) return &rt->inline_cons[idx];
    return &rt->extra_cons[idx - DM_CONS_INLINE_CAP];
}

/* --- emacs_runtime & emacs_env_32 Vtable Implementations --- */

static emacs_env *
dm_get_environment(struct emacs_runtime *runtime)
{
    return runtime->private_members->env;
}

static emacs_value
dm_make_global_ref(emacs_env *env, emacs_value value)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    if (!value) return NULL;
    struct dm_runtime *rt = p->rt;

    if (value->kind == DM_VAL_CONS || value->kind == DM_VAL_VEC_VIEW) {
        /* Reject ephemeral call-scoped cons/vec handles instead of storing dangling arena/scratch pointers */
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return NULL;
    }

    struct dm_gref_slot *slot = rt->gref_free;
    if (slot) {
        rt->gref_free = slot->next_free;
    } else {
        struct dm_gref_chunk *ch = rt->gref_cur;
        if (ch->used >= DM_GREF_CHUNK_CAP) {
            struct dm_gref_chunk *nch = (struct dm_gref_chunk *)calloc(1, sizeof(*nch));
            if (!nch) {
                dm_signal_nil_data(p, SYM_ERROR);
                return NULL;
            }
            ch->next = nch;
            rt->gref_cur = nch;
            ch = nch;
        }
        slot = &ch->slots[ch->used++];
    }
    slot->val = *value;
    slot->owns_str = 0u;
    if (slot->val.kind == DM_VAL_STR_VIEW ||
        slot->val.kind == DM_VAL_STR_ARENA ||
        slot->val.kind == DM_VAL_STR_DIRECT) {
        const char *src = (slot->val.kind == DM_VAL_STR_ARENA)
            ? (rt->str_arena + slot->val.as.str_off)
            : slot->val.as.str_view;
        size_t slen = (size_t)slot->val.aux;
        char *dup = (char *)malloc(slen + 1u);
        if (!dup) {
            slot->next_free = rt->gref_free;
            rt->gref_free = slot;
            dm_signal_nil_data(p, SYM_ERROR);
            return NULL;
        }
        if (slen > 0 && src) memcpy(dup, src, slen);
        dup[slen] = '\0';
        slot->val.kind = DM_VAL_STR_VIEW;
        slot->val.as.str_view = dup;
        slot->owns_str = 1u;
    }
    slot->refcount = 1u;
    slot->next_free = NULL;
    return &slot->val;
}

static void
dm_free_global_ref(emacs_env *env, emacs_value global_value)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return;
    if (!global_value) return;
    struct dm_runtime *rt = p->rt;

    struct dm_gref_slot *slot = (struct dm_gref_slot *)global_value;
    if (slot->refcount > 0u) {
        slot->refcount--;
        if (slot->refcount == 0u) {
            if (slot->owns_str && slot->val.as.str_view != NULL) {
                free((void *)slot->val.as.str_view);
                slot->val.as.str_view = NULL;
                slot->owns_str = 0u;
            }
            slot->next_free = rt->gref_free;
            rt->gref_free = slot;
        }
    }
}

static enum emacs_funcall_exit
dm_non_local_exit_check(emacs_env *env)
{
    return env->private_members->pending_nle;
}

static void
dm_non_local_exit_clear(emacs_env *env)
{
    env->private_members->pending_nle = emacs_funcall_exit_return;
}

static enum emacs_funcall_exit
dm_non_local_exit_get(emacs_env *env, emacs_value *symbol, emacs_value *data)
{
    struct emacs_env_private *p = env->private_members;
    enum emacs_funcall_exit ex = p->pending_nle;
    if (ex != emacs_funcall_exit_return) {
        *symbol = dm_alloc_val(p, p->nle_symbol);
        *data = dm_alloc_val(p, p->nle_data);
    }
    return ex;
}

static void
dm_non_local_exit_signal(emacs_env *env, emacs_value symbol, emacs_value data)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle == emacs_funcall_exit_return) {
        p->pending_nle = emacs_funcall_exit_signal;
        if (symbol) {
            p->nle_symbol = *symbol;
        } else {
            p->nle_symbol.kind = DM_VAL_SYM;
            p->nle_symbol.aux = SYM_ERROR;
            p->nle_symbol.as.u = 0u;
        }
        if (data) {
            p->nle_data = *data;
        } else {
            p->nle_data.kind = DM_VAL_NIL;
            p->nle_data.aux = 0u;
            p->nle_data.as.u = 0u;
        }
    }
}

static void
dm_non_local_exit_throw(emacs_env *env, emacs_value tag, emacs_value value)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle == emacs_funcall_exit_return) {
        p->pending_nle = emacs_funcall_exit_throw;
        if (tag) p->nle_symbol = *tag;
        else { p->nle_symbol.kind = DM_VAL_NIL; p->nle_symbol.aux = 0u; p->nle_symbol.as.u = 0u; }
        if (value) p->nle_data = *value;
        else { p->nle_data.kind = DM_VAL_NIL; p->nle_data.aux = 0u; p->nle_data.as.u = 0u; }
    }
}

static emacs_value
dm_make_function(emacs_env *env, ptrdiff_t min_arity, ptrdiff_t max_arity,
                 emacs_function func, const char *docstring, void *data)
{
    (void)docstring;
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    if (!func) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return NULL;
    }
    struct dm_runtime *rt = p->rt;

    if (!(0 <= min_arity &&
          (max_arity < 0 ? (max_arity == emacs_variadic_function)
                         : (min_arity <= max_arity)))) {
        dm_signal_nil_data(p, SYM_INVALID_ARITY);
        return NULL;
    }

    if (rt->func_count == rt->func_cap) {
        uint32_t ncap = rt->func_cap * 2u;
        struct dm_mod_func *nf = (struct dm_mod_func *)realloc(rt->funcs, (size_t)ncap * sizeof(*nf));
        if (!nf) {
            dm_signal_nil_data(p, SYM_ERROR);
            return NULL;
        }
        rt->funcs = nf;
        rt->func_cap = ncap;
    }

    uint32_t fid = rt->func_count++;
    rt->funcs[fid].subr = func;
    rt->funcs[fid].data = data;
    rt->funcs[fid].finalizer = NULL;
    rt->funcs[fid].min_arity = min_arity;
    rt->funcs[fid].max_arity = max_arity;
    rt->funcs[fid].interactive = 0u;

    struct emacs_value_tag t;
    t.kind = DM_VAL_FUNC;
    t.aux = fid;
    t.as.u = 0u;
    return dm_alloc_val(p, t);
}

static void
dm_cache_probe_binding(struct dm_runtime *rt, uint32_t sym_id, int32_t fn_idx)
{
    const char *name = rt->sym_names + rt->syms[sym_id].name_off;
    uint32_t nlen = rt->syms[sym_id].name_len;
    if (nlen == 19u && memcmp(name, "isotope-abi-version", 19u) == 0) {
        rt->fn_abi_version = fn_idx;
    } else if (nlen == 21u && memcmp(name, "isotope-abi-str-upper", 21u) == 0) {
        rt->fn_str_upper = fn_idx;
    } else if (nlen == 29u && memcmp(name, "isotope-abi-vec-sum-and-scale", 29u) == 0) {
        rt->fn_vec_sum_scale = fn_idx;
    } else if (nlen == 27u && memcmp(name, "isotope-abi-user-ptr-create", 27u) == 0) {
        rt->fn_uptr_create = fn_idx;
    } else if (nlen == 27u && memcmp(name, "isotope-abi-finalizer-count", 27u) == 0) {
        rt->fn_fin_count = fn_idx;
    } else if (nlen == 24u && memcmp(name, "isotope-abi-signal-error", 24u) == 0) {
        rt->fn_signal_error = fn_idx;
    }
}

static inline emacs_value
dm_invoke_mod_func(struct dm_runtime *rt, const struct dm_mod_func *fn,
                   ptrdiff_t nargs, emacs_value *args)
{
    if (__builtin_expect(!(fn->min_arity <= nargs &&
                           (fn->max_arity < 0 || nargs <= fn->max_arity)), 0)) {
        dm_signal_nil_data(&rt->env_priv, SYM_WRONG_ARITY);
        return NULL;
    }
    rt->call_depth++;
    emacs_value res = fn->subr(&rt->env, nargs, args, fn->data);
    rt->call_depth--;
    return res;
}

static emacs_value
dm_funcall(emacs_env *env, emacs_value func, ptrdiff_t nargs, emacs_value *args)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    if (!func) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return NULL;
    }
    struct dm_runtime *rt = p->rt;

    if (func->kind == DM_VAL_FUNC) {
        uint32_t fid = func->aux;
        if (fid >= rt->func_count) {
            dm_signal_nil_data(p, SYM_WRONG_TYPE);
            return NULL;
        }
        return dm_invoke_mod_func(rt, &rt->funcs[fid], nargs, args);
    }

    if (func->kind == DM_VAL_SYM) {
        uint32_t sid = func->aux;
        if (sid == SYM_DEFALIAS) {
            if (nargs < 2 || !args || !args[0] || !args[1] || args[0]->kind != DM_VAL_SYM) {
                dm_signal_nil_data(p, SYM_WRONG_ARITY);
                return NULL;
            }
            uint32_t target_sym = args[0]->aux;
            if (args[1]->kind == DM_VAL_FUNC) {
                int32_t fid = (int32_t)args[1]->aux;
                rt->syms[target_sym].fdef = fid;
                dm_cache_probe_binding(rt, target_sym, fid);
            }
            return args[1];
        }
        if (sid == SYM_PROVIDE) {
            if (nargs < 1 || !args || !args[0]) {
                dm_signal_nil_data(p, SYM_WRONG_ARITY);
                return NULL;
            }
            return args[0];
        }
        if (sid == SYM_LIST) {
            struct emacs_value_tag acc;
            acc.kind = DM_VAL_NIL;
            acc.aux = 0u;
            acc.as.u = 0u;
            for (ptrdiff_t i = nargs - 1; i >= 0; i--) {
                struct emacs_value_tag car = (args && args[i]) ? *args[i] : acc;
                uint32_t cid = dm_alloc_cons_cell(rt, car, acc);
                if (cid == UINT32_MAX) {
                    dm_signal_nil_data(p, SYM_ERROR);
                    return NULL;
                }
                acc.kind = DM_VAL_CONS;
                acc.aux = cid;
                acc.as.u = 0u;
            }
            return dm_alloc_val(p, acc);
        }
        if (sid == SYM_CONS) {
            if (nargs != 2 || !args) {
                dm_signal_nil_data(p, SYM_WRONG_ARITY);
                return NULL;
            }
            struct emacs_value_tag nil_t = { DM_VAL_NIL, 0u, {0} };
            struct emacs_value_tag a = args[0] ? *args[0] : nil_t;
            struct emacs_value_tag b = args[1] ? *args[1] : nil_t;
            uint32_t cid = dm_alloc_cons_cell(rt, a, b);
            if (cid == UINT32_MAX) {
                dm_signal_nil_data(p, SYM_ERROR);
                return NULL;
            }
            struct emacs_value_tag res;
            res.kind = DM_VAL_CONS;
            res.aux = cid;
            res.as.u = 0u;
            return dm_alloc_val(p, res);
        }
        if (sid == SYM_CAR || sid == SYM_CDR) {
            if (nargs != 1 || !args || !args[0]) {
                dm_signal_nil_data(p, SYM_WRONG_ARITY);
                return NULL;
            }
            if (args[0]->kind == DM_VAL_NIL ||
                (args[0]->kind == DM_VAL_SYM && args[0]->aux == SYM_NIL)) {
                return dm_make_nil_val(p);
            }
            if (args[0]->kind != DM_VAL_CONS) {
                dm_signal_nil_data(p, SYM_WRONG_TYPE);
                return NULL;
            }
            struct dm_cons_cell *c = dm_get_cons_cell(rt, args[0]->aux);
            return dm_alloc_val(p, sid == SYM_CAR ? c->car : c->cdr);
        }
        if (sid == SYM_ERROR) {
            struct emacs_value_tag dat = { DM_VAL_NIL, 0u, {0} };
            if (nargs >= 1 && args && args[0]) dat = *args[0];
            dm_signal_builtin(p, SYM_ERROR, dat);
            return NULL;
        }
        if (sid < rt->sym_count && rt->syms[sid].fdef >= 0) {
            return dm_invoke_mod_func(rt, &rt->funcs[rt->syms[sid].fdef], nargs, args);
        }
    }

    dm_signal_nil_data(p, SYM_ERROR);
    return NULL;
}

static emacs_value
dm_intern(emacs_env *env, const char *name)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    uint32_t sid = dm_intern_cstr(p->rt, name);
    return dm_make_sym_val(p, sid);
}

static emacs_value
dm_type_of(emacs_env *env, emacs_value arg)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    if (!arg) return dm_make_sym_val(p, SYM_TY_SYMBOL);
    switch (arg->kind) {
        case DM_VAL_INT:        return dm_make_sym_val(p, SYM_TY_INTEGER);
        case DM_VAL_FLOAT:      return dm_make_sym_val(p, SYM_TY_FLOAT);
        case DM_VAL_STR_VIEW:
        case DM_VAL_STR_ARENA:
        case DM_VAL_STR_DIRECT: return dm_make_sym_val(p, SYM_TY_STRING);
        case DM_VAL_VEC_VIEW:   return dm_make_sym_val(p, SYM_TY_VECTOR);
        case DM_VAL_CONS:       return dm_make_sym_val(p, SYM_CONS);
        case DM_VAL_USER_PTR:   return dm_make_sym_val(p, SYM_TY_USER_PTR);
        case DM_VAL_FUNC:       return dm_make_sym_val(p, SYM_TY_MOD_FUNC);
        default:                return dm_make_sym_val(p, SYM_TY_SYMBOL);
    }
}

static bool
dm_is_not_nil(emacs_env *env, emacs_value arg)
{
    if (env->private_members->pending_nle != emacs_funcall_exit_return) return false;
    if (!arg || arg->kind == DM_VAL_NIL) return false;
    if (arg->kind == DM_VAL_SYM && arg->aux == SYM_NIL) return false;
    return true;
}

static bool
dm_eq(emacs_env *env, emacs_value a, emacs_value b)
{
    if (env->private_members->pending_nle != emacs_funcall_exit_return) return false;
    if (a == b) return true;
    if (!a || !b) return false;
    bool a_nil = (a->kind == DM_VAL_NIL) || (a->kind == DM_VAL_SYM && a->aux == SYM_NIL);
    bool b_nil = (b->kind == DM_VAL_NIL) || (b->kind == DM_VAL_SYM && b->aux == SYM_NIL);
    if (a_nil || b_nil) return a_nil && b_nil;
    if (a->kind != b->kind) return false;
    switch (a->kind) {
        case DM_VAL_INT:      return a->as.i == b->as.i;
        case DM_VAL_SYM:
        case DM_VAL_FUNC:
        case DM_VAL_USER_PTR:
        case DM_VAL_CONS:     return a->aux == b->aux;
        case DM_VAL_FLOAT:    return a->as.u == b->as.u;
        default:              return a->as.u == b->as.u && a->aux == b->aux;
    }
}

static intmax_t
dm_extract_integer(emacs_env *env, emacs_value arg)
{
    struct emacs_env_private *p = env->private_members;
    if (__builtin_expect(p->pending_nle != emacs_funcall_exit_return, 0)) return 0;
    if (__builtin_expect(!arg || arg->kind != DM_VAL_INT, 0)) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return 0;
    }
    return (intmax_t)arg->as.i;
}

static emacs_value
dm_make_integer(emacs_env *env, intmax_t n)
{
    struct emacs_env_private *p = env->private_members;
    if (__builtin_expect(p->pending_nle != emacs_funcall_exit_return, 0)) return NULL;
    return dm_alloc_int_fast(p, (int64_t)n);
}

static double
dm_extract_float(emacs_env *env, emacs_value arg)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return 0.0;
    if (!arg || arg->kind != DM_VAL_FLOAT) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return 0.0;
    }
    return arg->as.f;
}

static emacs_value
dm_make_float(emacs_env *env, double d)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    struct emacs_value_tag t;
    t.kind = DM_VAL_FLOAT;
    t.aux = 0u;
    t.as.f = d;
    return dm_alloc_val(p, t);
}

static bool
dm_copy_string_contents(emacs_env *env, emacs_value value, char *buf, ptrdiff_t *len)
{
    struct emacs_env_private *p = env->private_members;
    if (__builtin_expect(p->pending_nle != emacs_funcall_exit_return, 0)) return false;
    if (__builtin_expect(!value || (value->kind < DM_VAL_STR_VIEW || value->kind > DM_VAL_STR_DIRECT), 0)) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return false;
    }

    size_t slen = (size_t)value->aux;
    ptrdiff_t required = (ptrdiff_t)(slen + 1u);

    if (buf == NULL) {
        *len = required;
        return true;
    }

    if (__builtin_expect(*len < required, 0)) {
        *len = required;
        dm_signal_nil_data(p, SYM_MEM_BUF_TOO_SMALL);
        return false;
    }

    const char *src = (value->kind == DM_VAL_STR_ARENA)
        ? (p->rt->str_arena + value->as.str_off)
        : value->as.str_view;
    if (slen > 0u && src != NULL) {
        memcpy(buf, src, slen);
    }
    buf[slen] = '\0';
    *len = required;
    return true;
}

static emacs_value
dm_make_string_common(emacs_env *env, const char *str, ptrdiff_t len)
{
    struct emacs_env_private *p = env->private_members;
    if (__builtin_expect(p->pending_nle != emacs_funcall_exit_return, 0)) return NULL;
    if (__builtin_expect(len < 0 || (uint64_t)len > (uint64_t)UINT32_MAX, 0)) {
        dm_signal_nil_data(p, SYM_OVERFLOW_ERROR);
        return NULL;
    }
    struct dm_runtime *rt = p->rt;

    /* Zero-copy single-memcpy fast path directly into Blood's scratch buffer */
    if (__builtin_expect(rt->direct_out_ptr != NULL && (size_t)len <= rt->direct_out_cap, 1)) {
        char *dst = rt->direct_out_ptr;
        rt->direct_out_ptr = NULL;
        rt->direct_out_cap = 0u;
        if (len > 0 && str != NULL) {
            memcpy(dst, str, (size_t)len);
        }
        struct emacs_value_tag t;
        t.kind = DM_VAL_STR_DIRECT;
        t.aux = (uint32_t)len;
        t.as.str_view = dst;
        return dm_alloc_val(p, t);
    }

    uint64_t off = 0u;
    if (!dm_str_arena_append(rt, str, (size_t)len, &off)) {
        dm_signal_nil_data(p, SYM_ERROR);
        return NULL;
    }
    struct emacs_value_tag t;
    t.kind = DM_VAL_STR_ARENA;
    t.aux = (uint32_t)len;
    t.as.str_off = off;
    return dm_alloc_val(p, t);
}

static emacs_value
dm_make_string(emacs_env *env, const char *str, ptrdiff_t len)
{
    return dm_make_string_common(env, str, len);
}

static emacs_value
dm_make_unibyte_string(emacs_env *env, const char *str, ptrdiff_t len)
{
    return dm_make_string_common(env, str, len);
}

static emacs_value
dm_make_user_ptr(emacs_env *env, emacs_finalizer fin, void *ptr)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    struct dm_runtime *rt = p->rt;

    uint32_t id;
    if (rt->uptr_free_head != DM_NO_FREE) {
        id = rt->uptr_free_head;
        rt->uptr_free_head = rt->uptrs[id].next_free;
    } else {
        if (rt->uptr_count == rt->uptr_cap) {
            uint32_t ncap = rt->uptr_cap * 2u;
            struct dm_uptr_slot *nu = (struct dm_uptr_slot *)realloc(rt->uptrs, (size_t)ncap * sizeof(*nu));
            if (!nu) {
                dm_signal_nil_data(p, SYM_ERROR);
                return NULL;
            }
            rt->uptrs = nu;
            rt->uptr_cap = ncap;
        }
        id = rt->uptr_count++;
    }

    rt->uptrs[id].ptr = ptr;
    rt->uptrs[id].fin = fin;
    rt->uptrs[id].next_free = DM_NO_FREE;
    rt->uptrs[id].alive = 1u;

    struct emacs_value_tag t;
    t.kind = DM_VAL_USER_PTR;
    t.aux = id;
    t.as.u = 0u;
    return dm_alloc_val(p, t);
}

static void *
dm_get_user_ptr(emacs_env *env, emacs_value arg)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    struct dm_runtime *rt = p->rt;
    if (!arg || arg->kind != DM_VAL_USER_PTR || arg->aux >= rt->uptr_count || !rt->uptrs[arg->aux].alive) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return NULL;
    }
    return rt->uptrs[arg->aux].ptr;
}

static void
dm_set_user_ptr(emacs_env *env, emacs_value arg, void *ptr)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return;
    struct dm_runtime *rt = p->rt;
    if (!arg || arg->kind != DM_VAL_USER_PTR || arg->aux >= rt->uptr_count || !rt->uptrs[arg->aux].alive) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return;
    }
    rt->uptrs[arg->aux].ptr = ptr;
}

static emacs_finalizer
dm_get_user_finalizer(emacs_env *env, emacs_value arg)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    struct dm_runtime *rt = p->rt;
    if (!arg || arg->kind != DM_VAL_USER_PTR || arg->aux >= rt->uptr_count || !rt->uptrs[arg->aux].alive) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return NULL;
    }
    return rt->uptrs[arg->aux].fin;
}

static void
dm_set_user_finalizer(emacs_env *env, emacs_value arg, emacs_finalizer fin)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return;
    struct dm_runtime *rt = p->rt;
    if (!arg || arg->kind != DM_VAL_USER_PTR || arg->aux >= rt->uptr_count || !rt->uptrs[arg->aux].alive) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return;
    }
    rt->uptrs[arg->aux].fin = fin;
}

static emacs_value
dm_vec_get(emacs_env *env, emacs_value vector, ptrdiff_t index)
{
    struct emacs_env_private *p = env->private_members;
    if (__builtin_expect(p->pending_nle != emacs_funcall_exit_return, 0)) return NULL;
    if (__builtin_expect(!vector || vector->kind != DM_VAL_VEC_VIEW, 0)) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return NULL;
    }
    if (__builtin_expect((uint64_t)index >= (uint64_t)vector->aux, 0)) {
        dm_signal_nil_data(p, SYM_ARGS_OUT_OF_RANGE);
        return NULL;
    }
    return dm_alloc_int_fast(p, vector->as.vec_ptr[index]);
}

static void
dm_vec_set(emacs_env *env, emacs_value vector, ptrdiff_t index, emacs_value value)
{
    struct emacs_env_private *p = env->private_members;
    if (__builtin_expect(p->pending_nle != emacs_funcall_exit_return, 0)) return;
    if (__builtin_expect(!vector || vector->kind != DM_VAL_VEC_VIEW, 0)) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return;
    }
    if (__builtin_expect((uint64_t)index >= (uint64_t)vector->aux, 0)) {
        dm_signal_nil_data(p, SYM_ARGS_OUT_OF_RANGE);
        return;
    }
    if (__builtin_expect(!value || value->kind != DM_VAL_INT, 0)) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return;
    }
    vector->as.vec_ptr[index] = value->as.i;
}

static ptrdiff_t
dm_vec_size(emacs_env *env, emacs_value vector)
{
    struct emacs_env_private *p = env->private_members;
    if (__builtin_expect(p->pending_nle != emacs_funcall_exit_return, 0)) return 0;
    if (__builtin_expect(!vector || vector->kind != DM_VAL_VEC_VIEW, 0)) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return 0;
    }
    return (ptrdiff_t)vector->aux;
}

static bool
dm_should_quit(emacs_env *env)
{
    (void)env;
    return false;
}

static enum emacs_process_input_result
dm_process_input(emacs_env *env)
{
    if (env->private_members->pending_nle != emacs_funcall_exit_return) {
        return emacs_process_input_quit;
    }
    return emacs_process_input_continue;
}

static struct timespec
dm_extract_time(emacs_env *env, emacs_value arg)
{
    struct timespec ts = {0, 0};
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return ts;
    if (!arg) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return ts;
    }
    if (arg->kind == DM_VAL_TIME) {
        ts.tv_sec = (time_t)arg->as.i;
        ts.tv_nsec = (long)arg->aux;
        return ts;
    }
    if (arg->kind == DM_VAL_INT) {
        ts.tv_sec = (time_t)arg->as.i;
        ts.tv_nsec = 0;
        return ts;
    }
    dm_signal_nil_data(p, SYM_WRONG_TYPE);
    return ts;
}

static emacs_value
dm_make_time(emacs_env *env, struct timespec t)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    struct emacs_value_tag tag;
    tag.kind = DM_VAL_TIME;
    tag.aux = (uint32_t)t.tv_nsec;
    tag.as.i = (int64_t)t.tv_sec;
    return dm_alloc_val(p, tag);
}

static bool
dm_extract_big_integer(emacs_env *env, emacs_value arg, int *sign,
                       ptrdiff_t *count, emacs_limb_t *magnitude)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return false;
    if (!arg || arg->kind != DM_VAL_INT) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return false;
    }
    int64_t x = arg->as.i;
    if (sign) *sign = (x > 0) - (x < 0);
    if (x == 0 || count == NULL) return true;
    if (magnitude == NULL) {
        *count = 1;
        return true;
    }
    if (*count < 1) {
        *count = 1;
        dm_signal_nil_data(p, SYM_MEM_BUF_TOO_SMALL);
        return false;
    }
    uint64_t mag = (x > 0) ? (uint64_t)x : (uint64_t)(-(uint64_t)x);
    magnitude[0] = (emacs_limb_t)mag;
    *count = 1;
    return true;
}

static emacs_value
dm_make_big_integer(emacs_env *env, int sign, ptrdiff_t count,
                    const emacs_limb_t *magnitude)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    if (sign == 0 || count <= 0) return dm_alloc_int_fast(p, 0);
    if (count > 1 || !magnitude) {
        dm_signal_nil_data(p, SYM_OVERFLOW_ERROR);
        return NULL;
    }
    uint64_t mag = (uint64_t)magnitude[0];
    if (sign > 0) {
        if (mag > (uint64_t)INT64_MAX) {
            dm_signal_nil_data(p, SYM_OVERFLOW_ERROR);
            return NULL;
        }
        return dm_alloc_int_fast(p, (int64_t)mag);
    } else {
        if (mag > ((uint64_t)INT64_MAX) + 1u) {
            dm_signal_nil_data(p, SYM_OVERFLOW_ERROR);
            return NULL;
        }
        return dm_alloc_int_fast(p, (int64_t)(-(uint64_t)mag));
    }
}

static emacs_finalizer
dm_get_function_finalizer(emacs_env *env, emacs_value arg)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    struct dm_runtime *rt = p->rt;
    if (!arg || arg->kind != DM_VAL_FUNC || arg->aux >= rt->func_count) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return NULL;
    }
    return rt->funcs[arg->aux].finalizer;
}

static void
dm_set_function_finalizer(emacs_env *env, emacs_value arg, emacs_finalizer fin)
{
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return;
    struct dm_runtime *rt = p->rt;
    if (!arg || arg->kind != DM_VAL_FUNC || arg->aux >= rt->func_count) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return;
    }
    rt->funcs[arg->aux].finalizer = fin;
}

static int
dm_open_channel(emacs_env *env, emacs_value pipe_process)
{
    (void)pipe_process;
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return -1;
    dm_signal_nil_data(p, SYM_WRONG_TYPE);
    return -1;
}

static void
dm_make_interactive(emacs_env *env, emacs_value function, emacs_value spec)
{
    (void)spec;
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return;
    struct dm_runtime *rt = p->rt;
    if (!function || function->kind != DM_VAL_FUNC || function->aux >= rt->func_count) {
        dm_signal_nil_data(p, SYM_WRONG_TYPE);
        return;
    }
    rt->funcs[function->aux].interactive = 1u;
}

static uint32_t *
dm_canvas_data(emacs_env *env, emacs_value canvas)
{
    (void)canvas;
    struct emacs_env_private *p = env->private_members;
    if (p->pending_nle != emacs_funcall_exit_return) return NULL;
    dm_signal_nil_data(p, SYM_ERROR);
    return NULL;
}

/* --- Runtime Initialization & Destruction --- */

static void
dm_init_env_vtable(struct dm_runtime *rt)
{
    struct emacs_env_32 *e = &rt->env;
    e->size = (ptrdiff_t)sizeof(struct emacs_env_32);
    e->private_members = &rt->env_priv;

    e->make_global_ref = dm_make_global_ref;
    e->free_global_ref = dm_free_global_ref;
    e->non_local_exit_check = dm_non_local_exit_check;
    e->non_local_exit_clear = dm_non_local_exit_clear;
    e->non_local_exit_get = dm_non_local_exit_get;
    e->non_local_exit_signal = dm_non_local_exit_signal;
    e->non_local_exit_throw = dm_non_local_exit_throw;
    e->make_function = dm_make_function;
    e->funcall = dm_funcall;
    e->intern = dm_intern;
    e->type_of = dm_type_of;
    e->is_not_nil = dm_is_not_nil;
    e->eq = dm_eq;
    e->extract_integer = dm_extract_integer;
    e->make_integer = dm_make_integer;
    e->extract_float = dm_extract_float;
    e->make_float = dm_make_float;
    e->copy_string_contents = dm_copy_string_contents;
    e->make_string = dm_make_string;
    e->make_user_ptr = dm_make_user_ptr;
    e->get_user_ptr = dm_get_user_ptr;
    e->set_user_ptr = dm_set_user_ptr;
    e->get_user_finalizer = dm_get_user_finalizer;
    e->set_user_finalizer = dm_set_user_finalizer;
    e->vec_get = dm_vec_get;
    e->vec_set = dm_vec_set;
    e->vec_size = dm_vec_size;
    e->should_quit = dm_should_quit;
    e->process_input = dm_process_input;
    e->extract_time = dm_extract_time;
    e->make_time = dm_make_time;
    e->extract_big_integer = dm_extract_big_integer;
    e->make_big_integer = dm_make_big_integer;
    e->get_function_finalizer = dm_get_function_finalizer;
    e->set_function_finalizer = dm_set_function_finalizer;
    e->open_channel = dm_open_channel;
    e->make_interactive = dm_make_interactive;
    e->make_unibyte_string = dm_make_unibyte_string;
    e->canvas_data = dm_canvas_data;

    rt->env_priv.pending_nle = emacs_funcall_exit_return;
    rt->env_priv.frame_off = 0u;
    rt->env_priv.frame_slots = rt->env_priv.primary_frame.slots;
    rt->env_priv.cur_frame = &rt->env_priv.primary_frame;
    rt->env_priv.rt = rt;
    rt->env_priv.primary_frame.next = NULL;

    rt->rt_priv.env = &rt->env;
    rt->rt_pub.size = (ptrdiff_t)sizeof(struct emacs_runtime);
    rt->rt_pub.private_members = &rt->rt_priv;
    rt->rt_pub.get_environment = dm_get_environment;
}

uint64_t
dm_rt_new(void)
{
    struct dm_runtime *rt = (struct dm_runtime *)calloc(1, sizeof(*rt));
    if (!rt) return 0u;

    rt->str_cap = 4096u;
    rt->str_arena = (char *)malloc(rt->str_cap);

    rt->sym_cap = 64u;
    rt->syms = (struct dm_sym_entry *)calloc(rt->sym_cap, sizeof(*rt->syms));
    rt->ob_cap = 128u;
    rt->ob_buckets = (uint32_t *)malloc((size_t)rt->ob_cap * sizeof(uint32_t));
    rt->sym_names_cap = 1024u;
    rt->sym_names = (char *)malloc(rt->sym_names_cap);

    rt->func_cap = 32u;
    rt->funcs = (struct dm_mod_func *)calloc(rt->func_cap, sizeof(*rt->funcs));

    rt->uptr_cap = 64u;
    rt->uptrs = (struct dm_uptr_slot *)calloc(rt->uptr_cap, sizeof(*rt->uptrs));
    rt->uptr_free_head = DM_NO_FREE;

    rt->lib_cap = 8u;
    rt->libs = (struct dm_lib_entry *)calloc(rt->lib_cap, sizeof(*rt->libs));

    if (!rt->str_arena || !rt->syms || !rt->ob_buckets || !rt->sym_names ||
        !rt->funcs || !rt->uptrs || !rt->libs) {
        free(rt->str_arena);
        free(rt->syms);
        free(rt->ob_buckets);
        free(rt->sym_names);
        free(rt->funcs);
        free(rt->uptrs);
        free(rt->libs);
        free(rt);
        return 0u;
    }

    for (uint32_t i = 0; i < rt->ob_cap; i++) rt->ob_buckets[i] = UINT32_MAX;

    rt->gref_cur = &rt->gref_initial;
    rt->gref_free = NULL;

    rt->fn_abi_version = -1;
    rt->fn_str_upper = -1;
    rt->fn_vec_sum_scale = -1;
    rt->fn_uptr_create = -1;
    rt->fn_fin_count = -1;
    rt->fn_signal_error = -1;

    dm_init_env_vtable(rt);

    static const char *const k_builtin_syms[SYM_BUILTIN_COUNT] = {
        "nil",
        "t",
        "defalias",
        "provide",
        "list",
        "cons",
        "car",
        "cdr",
        "error",
        "wrong-type-argument",
        "wrong-number-of-arguments",
        "args-out-of-range",
        "overflow-error",
        "memory-buffer-too-small",
        "invalid-arity",
        "integer",
        "float",
        "string",
        "vector",
        "symbol",
        "user-ptr",
        "module-function"
    };
    for (uint32_t i = 0; i < SYM_BUILTIN_COUNT; i++) {
        (void)dm_intern_cstr(rt, k_builtin_syms[i]);
    }

    return (uint64_t)(uintptr_t)rt;
}

void
dm_rt_destroy(uint64_t rt_handle)
{
    if (rt_handle == 0u) return;
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;

    /* 1. Finalize any remaining live user_ptrs BEFORE dlclose */
    for (uint32_t i = 0; i < rt->uptr_count; i++) {
        if (rt->uptrs[i].alive) {
            emacs_finalizer fin = rt->uptrs[i].fin;
            void *ptr = rt->uptrs[i].ptr;
            rt->uptrs[i].alive = 0u;
            rt->uptrs[i].fin = NULL;
            rt->uptrs[i].ptr = NULL;
            if (fin) fin(ptr);
        }
    }

    /* 2. Finalize any module function finalizers BEFORE dlclose */
    for (uint32_t i = 0; i < rt->func_count; i++) {
        if (rt->funcs[i].finalizer) {
            emacs_finalizer fin = rt->funcs[i].finalizer;
            void *data = rt->funcs[i].data;
            rt->funcs[i].finalizer = NULL;
            fin(data);
        }
    }

    /* 3. Clean up overflow local frames & global ref chunks */
    rt->has_pending_str = 0u;
    dm_reset_call_arenas(rt);

    struct dm_gref_chunk *gch = &rt->gref_initial;
    while (gch != NULL) {
        for (uint32_t i = 0; i < gch->used; i++) {
            if (gch->slots[i].refcount > 0u &&
                gch->slots[i].owns_str &&
                gch->slots[i].val.as.str_view != NULL) {
                free((void *)gch->slots[i].val.as.str_view);
            }
        }
        struct dm_gref_chunk *nxt = gch->next;
        if (gch != &rt->gref_initial) free(gch);
        gch = nxt;
    }

    /* 4. Unload dynamic libraries */
    for (uint32_t i = 0; i < rt->lib_count; i++) {
        if (rt->libs[i].dl_handle) dlclose(rt->libs[i].dl_handle);
        free(rt->libs[i].path);
    }

    free(rt->libs);
    free(rt->uptrs);
    free(rt->funcs);
    free(rt->sym_names);
    free(rt->ob_buckets);
    free(rt->syms);
    free(rt->extra_cons);
    free(rt->str_arena);
    free(rt);
}

/* --- Exported Bridge Functions Called by pkg_l6_ffi.DynModCSys --- */

typedef int (*dm_init_fn_t)(struct emacs_runtime *);

uint32_t
dm_module_load(uint64_t rt_handle, const uint8_t *path_ptr, size_t path_len)
{
    if (rt_handle == 0u || path_len == 0u || path_ptr == NULL) {
        return DM_ERR_MODULE_OPEN;
    }
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;

    /* Idempotency check: O(lib_count) exact path match, zero alloc on hit */
    for (uint32_t i = 0; i < rt->lib_count; i++) {
        if (rt->libs[i].path_len == path_len &&
            memcmp(rt->libs[i].path, path_ptr, path_len) == 0) {
            return DM_ERR_NONE;
        }
    }

    char stack_path[4096];
    char *cpath = stack_path;
    if (path_len >= sizeof(stack_path)) {
        cpath = (char *)malloc(path_len + 1u);
        if (!cpath) return DM_ERR_MODULE_OPEN;
    }
    memcpy(cpath, path_ptr, path_len);
    cpath[path_len] = '\0';

    void *handle = dlopen(cpath, RTLD_LAZY | RTLD_GLOBAL);
    if (!handle) {
        if (cpath != stack_path) free(cpath);
        return DM_ERR_MODULE_OPEN;
    }

    void *gpl = dlsym(handle, "plugin_is_GPL_compatible");
    dm_init_fn_t init_fn = (dm_init_fn_t)(uintptr_t)dlsym(handle, "emacs_module_init");
    if (!gpl || !init_fn) {
        dlclose(handle);
        if (cpath != stack_path) free(cpath);
        return DM_ERR_MODULE_OPEN;
    }

    /* Snapshot runtime registries so failed emacs_module_init can roll back cleanly BEFORE dlclose */
    uint32_t prev_func_count = rt->func_count;
    uint32_t prev_uptr_count = rt->uptr_count;
    int32_t prev_fn_abi_version = rt->fn_abi_version;
    int32_t prev_fn_str_upper = rt->fn_str_upper;
    int32_t prev_fn_vec_sum_scale = rt->fn_vec_sum_scale;
    int32_t prev_fn_uptr_create = rt->fn_uptr_create;
    int32_t prev_fn_fin_count = rt->fn_fin_count;
    int32_t prev_fn_signal_error = rt->fn_signal_error;

    rt->env_priv.pending_nle = emacs_funcall_exit_return;
    rt->has_pending_str = 0u;
    rt->direct_out_ptr = NULL;
    rt->direct_out_cap = 0u;
    dm_reset_call_arenas(rt);

    rt->call_depth++;
    int rc = init_fn(&rt->rt_pub);
    rt->call_depth--;

    uint32_t nle_err = dm_classify_and_clear_nle(&rt->env_priv);
    dm_reset_call_arenas(rt);

    if (rc != 0 || nle_err != DM_ERR_NONE) {
        /* Finalize newly allocated user_ptrs & function finalizers BEFORE dlclose to prevent unmapped-.text UAF */
        for (uint32_t i = prev_uptr_count; i < rt->uptr_count; i++) {
            if (rt->uptrs[i].alive) {
                emacs_finalizer fin = rt->uptrs[i].fin;
                void *ptr = rt->uptrs[i].ptr;
                rt->uptrs[i].alive = 0u;
                rt->uptrs[i].fin = NULL;
                rt->uptrs[i].ptr = NULL;
                if (fin) fin(ptr);
            }
        }
        for (uint32_t i = prev_func_count; i < rt->func_count; i++) {
            if (rt->funcs[i].finalizer) {
                emacs_finalizer fin = rt->funcs[i].finalizer;
                void *data = rt->funcs[i].data;
                rt->funcs[i].finalizer = NULL;
                fin(data);
            }
        }
        for (uint32_t i = 0; i < rt->sym_count; i++) {
            if (rt->syms[i].fdef >= (int32_t)prev_func_count) {
                rt->syms[i].fdef = -1;
            }
        }
        rt->func_count = prev_func_count;
        rt->fn_abi_version = prev_fn_abi_version;
        rt->fn_str_upper = prev_fn_str_upper;
        rt->fn_vec_sum_scale = prev_fn_vec_sum_scale;
        rt->fn_uptr_create = prev_fn_uptr_create;
        rt->fn_fin_count = prev_fn_fin_count;
        rt->fn_signal_error = prev_fn_signal_error;
        dlclose(handle);
        if (cpath != stack_path) free(cpath);
        return (nle_err != DM_ERR_NONE) ? nle_err : DM_ERR_MODULE_OPEN;
    }

    if (rt->lib_count == rt->lib_cap) {
        uint32_t ncap = rt->lib_cap * 2u;
        struct dm_lib_entry *nl = (struct dm_lib_entry *)realloc(rt->libs, (size_t)ncap * sizeof(*nl));
        if (!nl) {
            for (uint32_t i = prev_uptr_count; i < rt->uptr_count; i++) {
                if (rt->uptrs[i].alive) {
                    emacs_finalizer fin = rt->uptrs[i].fin;
                    void *ptr = rt->uptrs[i].ptr;
                    rt->uptrs[i].alive = 0u;
                    rt->uptrs[i].fin = NULL;
                    rt->uptrs[i].ptr = NULL;
                    if (fin) fin(ptr);
                }
            }
            for (uint32_t i = prev_func_count; i < rt->func_count; i++) {
                if (rt->funcs[i].finalizer) {
                    emacs_finalizer fin = rt->funcs[i].finalizer;
                    void *data = rt->funcs[i].data;
                    rt->funcs[i].finalizer = NULL;
                    fin(data);
                }
            }
            for (uint32_t i = 0; i < rt->sym_count; i++) {
                if (rt->syms[i].fdef >= (int32_t)prev_func_count) {
                    rt->syms[i].fdef = -1;
                }
            }
            rt->func_count = prev_func_count;
            rt->fn_abi_version = prev_fn_abi_version;
            rt->fn_str_upper = prev_fn_str_upper;
            rt->fn_vec_sum_scale = prev_fn_vec_sum_scale;
            rt->fn_uptr_create = prev_fn_uptr_create;
            rt->fn_fin_count = prev_fn_fin_count;
            rt->fn_signal_error = prev_fn_signal_error;
            dlclose(handle);
            if (cpath != stack_path) free(cpath);
            return DM_ERR_MODULE_OPEN;
        }
        rt->libs = nl;
        rt->lib_cap = ncap;
    }

    char *saved = (char *)malloc(path_len + 1u);
    if (saved) {
        memcpy(saved, cpath, path_len + 1u);
    }
    if (cpath != stack_path) free(cpath);

    rt->libs[rt->lib_count].dl_handle = handle;
    rt->libs[rt->lib_count].path = saved;
    rt->libs[rt->lib_count].path_len = saved ? path_len : 0u;
    rt->lib_count++;
    return DM_ERR_NONE;
}

uint32_t
dm_call_abi_version(uint64_t rt_handle, DmI64Out *out)
{
    if (__builtin_expect(rt_handle == 0u, 0)) {
        out->value = 0; out->status = DM_ERR_SIGNAL; out->pad = 0u;
        return DM_ERR_SIGNAL;
    }
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;
    if (__builtin_expect(rt->fn_abi_version < 0, 0)) {
        out->value = 0; out->status = DM_ERR_SIGNAL; out->pad = 0u;
        return DM_ERR_SIGNAL;
    }

    rt->env_priv.pending_nle = emacs_funcall_exit_return;
    emacs_value res = dm_invoke_mod_func(rt, &rt->funcs[rt->fn_abi_version], 0, NULL);
    uint32_t err = dm_classify_and_clear_nle(&rt->env_priv);
    if (__builtin_expect(err == DM_ERR_NONE && res && res->kind == DM_VAL_INT, 1)) {
        out->value = res->as.i;
        out->status = DM_ERR_NONE;
        out->pad = 0u;
        dm_reset_call_arenas(rt);
        return DM_ERR_NONE;
    }
    if (err == DM_ERR_NONE) err = DM_ERR_WRONG_TYPE;
    out->value = 0;
    out->status = err;
    out->pad = 0u;
    dm_reset_call_arenas(rt);
    return err;
}

uint32_t
dm_call_str_upper(uint64_t rt_handle, const uint8_t *in_ptr, size_t in_len,
                  uint8_t *out_ptr, size_t out_cap, DmStrOut *out)
{
    if (__builtin_expect(rt_handle == 0u, 0)) {
        out->out_len = 0u; out->status = DM_ERR_SIGNAL; out->pad = 0u;
        return DM_ERR_SIGNAL;
    }
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;
    if (__builtin_expect(rt->fn_str_upper < 0 || in_len > (size_t)UINT32_MAX, 0)) {
        out->out_len = 0u; out->status = DM_ERR_SIGNAL; out->pad = 0u;
        return DM_ERR_SIGNAL;
    }

    rt->env_priv.pending_nle = emacs_funcall_exit_return;
    rt->has_pending_str = 0u;
    rt->direct_out_ptr = (char *)out_ptr;
    rt->direct_out_cap = out_cap;

    struct emacs_value_tag arg0_tag;
    arg0_tag.kind = DM_VAL_STR_VIEW;
    arg0_tag.aux = (uint32_t)in_len;
    arg0_tag.as.str_view = (const char *)in_ptr;
    emacs_value arg0 = &arg0_tag;

    emacs_value res = dm_invoke_mod_func(rt, &rt->funcs[rt->fn_str_upper], 1, &arg0);
    rt->direct_out_ptr = NULL;
    rt->direct_out_cap = 0u;

    uint32_t err = dm_classify_and_clear_nle(&rt->env_priv);
    if (__builtin_expect(err != DM_ERR_NONE, 0)) {
        out->out_len = 0u; out->status = err; out->pad = 0u;
        dm_reset_call_arenas(rt);
        return err;
    }

    /* Fast path: bytes already copied directly into Blood's out_ptr inside dm_make_string */
    if (__builtin_expect(res != NULL && res->kind == DM_VAL_STR_DIRECT, 1)) {
        out->out_len = (uint64_t)res->aux;
        out->status = DM_ERR_NONE;
        out->pad = 0u;
        dm_reset_call_arenas(rt);
        return DM_ERR_NONE;
    }

    if (__builtin_expect(!res || (res->kind != DM_VAL_STR_ARENA && res->kind != DM_VAL_STR_VIEW), 0)) {
        out->out_len = 0u; out->status = DM_ERR_WRONG_TYPE; out->pad = 0u;
        dm_reset_call_arenas(rt);
        return DM_ERR_WRONG_TYPE;
    }

    size_t rlen = (size_t)res->aux;
    out->out_len = (uint64_t)rlen;
    out->pad = 0u;
    const char *src = (res->kind == DM_VAL_STR_VIEW)
        ? res->as.str_view
        : (rt->str_arena + res->as.str_off);

    if (rlen <= out_cap) {
        if (rlen > 0u && src != NULL && out_ptr != NULL) {
            memcpy(out_ptr, src, rlen);
        }
        out->status = DM_ERR_NONE;
        dm_reset_call_arenas(rt);
        return DM_ERR_NONE;
    }

    if (res->kind == DM_VAL_STR_ARENA) {
        rt->pending_str_off = (size_t)res->as.str_off;
        rt->pending_str_len = rlen;
        rt->has_pending_str = 1u;
    } else {
        uint64_t off = 0u;
        if (dm_str_arena_append(rt, src, rlen, &off)) {
            rt->pending_str_off = (size_t)off;
            rt->pending_str_len = rlen;
            rt->has_pending_str = 1u;
        }
    }
    out->status = DM_STATUS_NEED_GROW;
    dm_reset_call_arenas(rt);
    return DM_STATUS_NEED_GROW;
}

uint64_t
dm_copy_pending_str(uint64_t rt_handle, uint8_t *out_ptr, size_t out_cap)
{
    if (rt_handle == 0u) return 0u;
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;
    if (!rt->has_pending_str) return 0u;
    size_t n = rt->pending_str_len;
    if (n > out_cap) n = out_cap;
    if (n > 0u && out_ptr != NULL) {
        memcpy(out_ptr, rt->str_arena + rt->pending_str_off, n);
    }
    rt->has_pending_str = 0u;
    rt->pending_str_off = 0u;
    rt->pending_str_len = 0u;
    rt->str_used = 0u;
    return (uint64_t)n;
}

uint32_t
dm_call_vec_sum_scale(uint64_t rt_handle, int64_t *vec_ptr, size_t vec_len,
                      int64_t factor, DmI64Out *out)
{
    if (__builtin_expect(rt_handle == 0u, 0)) {
        out->value = 0; out->status = DM_ERR_SIGNAL; out->pad = 0u;
        return DM_ERR_SIGNAL;
    }
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;
    if (__builtin_expect(rt->fn_vec_sum_scale < 0 || vec_len > (size_t)UINT32_MAX, 0)) {
        out->value = 0; out->status = DM_ERR_SIGNAL; out->pad = 0u;
        return DM_ERR_SIGNAL;
    }

    rt->env_priv.pending_nle = emacs_funcall_exit_return;

    struct emacs_value_tag v_tag;
    v_tag.kind = DM_VAL_VEC_VIEW;
    v_tag.aux = (uint32_t)vec_len;
    v_tag.as.vec_ptr = vec_ptr;

    struct emacs_value_tag f_tag;
    f_tag.kind = DM_VAL_INT;
    f_tag.aux = 0u;
    f_tag.as.i = factor;

    emacs_value args[2] = { &v_tag, &f_tag };

    emacs_value res = dm_invoke_mod_func(rt, &rt->funcs[rt->fn_vec_sum_scale], 2, args);
    uint32_t err = dm_classify_and_clear_nle(&rt->env_priv);
    if (__builtin_expect(err == DM_ERR_NONE && res && res->kind == DM_VAL_INT, 1)) {
        out->value = res->as.i;
        out->status = DM_ERR_NONE;
        out->pad = 0u;
        dm_reset_call_arenas(rt);
        return DM_ERR_NONE;
    }
    if (err == DM_ERR_NONE) err = DM_ERR_WRONG_TYPE;
    out->value = 0;
    out->status = err;
    out->pad = 0u;
    dm_reset_call_arenas(rt);
    return err;
}

uint32_t
dm_call_uptr_create(uint64_t rt_handle, int64_t val, DmI64Out *out)
{
    out->value = -1;
    out->status = DM_ERR_SIGNAL;
    out->pad = 0u;
    if (rt_handle == 0u) return DM_ERR_SIGNAL;
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;
    if (__builtin_expect(rt->fn_uptr_create < 0, 0)) return DM_ERR_SIGNAL;

    rt->env_priv.pending_nle = emacs_funcall_exit_return;
    struct emacs_value_tag a_tag;
    a_tag.kind = DM_VAL_INT;
    a_tag.aux = 0u;
    a_tag.as.i = val;
    emacs_value arg0 = &a_tag;

    emacs_value res = dm_invoke_mod_func(rt, &rt->funcs[rt->fn_uptr_create], 1, &arg0);
    uint32_t err = dm_classify_and_clear_nle(&rt->env_priv);

    if (err == DM_ERR_NONE && res && res->kind == DM_VAL_USER_PTR) {
        out->value = (int64_t)res->aux;
        out->status = DM_ERR_NONE;
    } else if (err == DM_ERR_NONE) {
        err = DM_ERR_WRONG_TYPE;
        out->status = err;
    } else {
        out->status = err;
    }
    dm_reset_call_arenas(rt);
    return err;
}

uint32_t
dm_call_fin_count(uint64_t rt_handle, DmI64Out *out)
{
    out->value = 0;
    out->status = DM_ERR_SIGNAL;
    out->pad = 0u;
    if (rt_handle == 0u) return DM_ERR_SIGNAL;
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;
    if (__builtin_expect(rt->fn_fin_count < 0, 0)) return DM_ERR_SIGNAL;

    rt->env_priv.pending_nle = emacs_funcall_exit_return;
    emacs_value res = dm_invoke_mod_func(rt, &rt->funcs[rt->fn_fin_count], 0, NULL);
    uint32_t err = dm_classify_and_clear_nle(&rt->env_priv);

    if (err == DM_ERR_NONE && res && res->kind == DM_VAL_INT) {
        out->value = res->as.i;
        out->status = DM_ERR_NONE;
    } else if (err == DM_ERR_NONE) {
        err = DM_ERR_WRONG_TYPE;
        out->status = err;
    } else {
        out->status = err;
    }
    dm_reset_call_arenas(rt);
    return err;
}

void
dm_finalize_uptr(uint64_t rt_handle, uint32_t uptr_id)
{
    if (rt_handle == 0u) return;
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;
    if (uptr_id >= rt->uptr_count || !rt->uptrs[uptr_id].alive) return;

    emacs_finalizer fin = rt->uptrs[uptr_id].fin;
    void *ptr = rt->uptrs[uptr_id].ptr;

    /* Mark dead and return slot to free-list BEFORE invoking callback (re-entrancy safe) */
    rt->uptrs[uptr_id].alive = 0u;
    rt->uptrs[uptr_id].fin = NULL;
    rt->uptrs[uptr_id].ptr = NULL;
    rt->uptrs[uptr_id].next_free = rt->uptr_free_head;
    rt->uptr_free_head = uptr_id;

    if (fin != NULL) {
        fin(ptr);
    }
}

uint32_t
dm_call_neg_fault(uint64_t rt_handle, uint32_t fault_kind,
                  const uint8_t *pay_ptr, size_t pay_len)
{
    if (rt_handle == 0u) return DM_ERR_SIGNAL;
    struct dm_runtime *rt = (struct dm_runtime *)(uintptr_t)rt_handle;

    /* fault_kind 2: dlopen nonexistent .so -> ERR_MODULE_OPEN (32) */
    if (fault_kind == 2u) {
        if (pay_len == 0u || pay_ptr == NULL) {
            static const uint8_t k_missing[] = "/nonexistent/isotope_missing_module.so";
            return dm_module_load(rt_handle, k_missing, sizeof(k_missing) - 1u);
        }
        return dm_module_load(rt_handle, pay_ptr, pay_len);
    }

    rt->env_priv.pending_nle = emacs_funcall_exit_return;

    if (fault_kind == 0u) {
        if (rt->fn_signal_error < 0 || pay_len > (size_t)UINT32_MAX) return DM_ERR_SIGNAL;
        struct emacs_value_tag s_tag;
        s_tag.kind = DM_VAL_STR_VIEW;
        s_tag.aux = (uint32_t)pay_len;
        s_tag.as.str_view = (const char *)pay_ptr;
        emacs_value arg0 = &s_tag;
        (void)dm_invoke_mod_func(rt, &rt->funcs[rt->fn_signal_error], 1, &arg0);
        uint32_t err = dm_classify_and_clear_nle(&rt->env_priv);
        dm_reset_call_arenas(rt);
        return err;
    }

    if (fault_kind == 1u) {
        if (rt->fn_str_upper < 0 || pay_len > (size_t)UINT32_MAX) return DM_ERR_SIGNAL;
        struct emacs_value_tag s_tag;
        s_tag.kind = DM_VAL_STR_VIEW;
        s_tag.aux = (uint32_t)pay_len;
        s_tag.as.str_view = (const char *)pay_ptr;
        emacs_value args[2] = { &s_tag, &s_tag };
        (void)dm_invoke_mod_func(rt, &rt->funcs[rt->fn_str_upper], 2, args);
        uint32_t err = dm_classify_and_clear_nle(&rt->env_priv);
        dm_reset_call_arenas(rt);
        return err;
    }

    /* fault_kind 3 (or other): call real isotope-abi-str-upper(42) -> ERR_WRONG_TYPE (1) */
    if (rt->fn_str_upper < 0) return DM_ERR_SIGNAL;
    struct emacs_value_tag a_tag;
    a_tag.kind = DM_VAL_INT;
    a_tag.aux = 0u;
    a_tag.as.i = 42;
    emacs_value arg0 = &a_tag;
    (void)dm_invoke_mod_func(rt, &rt->funcs[rt->fn_str_upper], 1, &arg0);
    uint32_t err = dm_classify_and_clear_nle(&rt->env_priv);
    dm_reset_call_arenas(rt);
    return err;
}
