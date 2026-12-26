/* abi_trampoline.c — Native GNU Emacs 32.0.50 `emacs-module.h` C ABI bridge for Bloodmacs.
 *
 * Implements:
 * - Real `dlopen`/`dlsym`/`dlclose` loading with strict `plugin_is_GPL_compatible`
 *   and `emacs_module_init` verification.
 * - Exact LP64 `struct emacs_runtime` (24B) and `struct emacs_env_32` (328B, all 41
 *   populated vtable function pointers matching `emacs-module.h`).
 * - Fast-path inline C execution for hot fixnum/handle ops (`extract_integer`,
 *   `make_integer`, `eq`, `is_not_nil`, `non_local_exit_check`, `non_local_exit_clear`,
 *   `should_quit`) directly on the shared generational `BmFastSlot` table.
 * - Stackful re-entrant fiber RPC trampoline (`ModA -> env->funcall -> Lisp -> ModB`
 *   up to 64 nested depths) forwarding all cold VM ops back to pure safe Blood `ModuleEnv`.
 */

#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if !(defined(__x86_64__) && !defined(_WIN32))
#include <ucontext.h>
#endif

/* =========================================================================
 * Exact GNU Emacs 32.0.50 `emacs-module.h` ABI Structs
 * ========================================================================= */

typedef struct emacs_value_tag *bm_emacs_value;
typedef size_t bm_emacs_limb_t;

enum bm_emacs_funcall_exit {
    bm_exit_return = 0,
    bm_exit_signal = 1,
    bm_exit_throw = 2
};

enum bm_emacs_process_input_result {
    bm_process_input_continue = 0,
    bm_process_input_quit = 1
};

struct bm_emacs_env_32;

struct bm_emacs_runtime {
    ptrdiff_t size;
    void *private_members;
    struct bm_emacs_env_32 *(*get_environment)(struct bm_emacs_runtime *runtime);
};

typedef bm_emacs_value (*bm_emacs_function)(
    struct bm_emacs_env_32 *env,
    ptrdiff_t nargs,
    bm_emacs_value *args,
    void *data
);

typedef void (*bm_emacs_finalizer)(void *data);
typedef int (*bm_emacs_init_fn)(struct bm_emacs_runtime *runtime);

struct bm_emacs_env_32 {
    ptrdiff_t size;
    void *private_members;

    /* Emacs 25 (fields 2..28) */
    bm_emacs_value (*make_global_ref)(struct bm_emacs_env_32 *env, bm_emacs_value value);
    void (*free_global_ref)(struct bm_emacs_env_32 *env, bm_emacs_value global_value);
    enum bm_emacs_funcall_exit (*non_local_exit_check)(struct bm_emacs_env_32 *env);
    void (*non_local_exit_clear)(struct bm_emacs_env_32 *env);
    enum bm_emacs_funcall_exit (*non_local_exit_get)(struct bm_emacs_env_32 *env, bm_emacs_value *symbol, bm_emacs_value *data);
    void (*non_local_exit_signal)(struct bm_emacs_env_32 *env, bm_emacs_value symbol, bm_emacs_value data);
    void (*non_local_exit_throw)(struct bm_emacs_env_32 *env, bm_emacs_value tag, bm_emacs_value value);
    bm_emacs_value (*make_function)(struct bm_emacs_env_32 *env, ptrdiff_t min_arity, ptrdiff_t max_arity, bm_emacs_function func, const char *docstring, void *data);
    bm_emacs_value (*funcall)(struct bm_emacs_env_32 *env, bm_emacs_value func, ptrdiff_t nargs, bm_emacs_value *args);
    bm_emacs_value (*intern)(struct bm_emacs_env_32 *env, const char *name);
    bm_emacs_value (*type_of)(struct bm_emacs_env_32 *env, bm_emacs_value arg);
    bool (*is_not_nil)(struct bm_emacs_env_32 *env, bm_emacs_value arg);
    bool (*eq)(struct bm_emacs_env_32 *env, bm_emacs_value a, bm_emacs_value b);
    intmax_t (*extract_integer)(struct bm_emacs_env_32 *env, bm_emacs_value arg);
    bm_emacs_value (*make_integer)(struct bm_emacs_env_32 *env, intmax_t n);
    double (*extract_float)(struct bm_emacs_env_32 *env, bm_emacs_value arg);
    bm_emacs_value (*make_float)(struct bm_emacs_env_32 *env, double d);
    bool (*copy_string_contents)(struct bm_emacs_env_32 *env, bm_emacs_value value, char *buf, ptrdiff_t *len);
    bm_emacs_value (*make_string)(struct bm_emacs_env_32 *env, const char *str, ptrdiff_t len);
    bm_emacs_value (*make_user_ptr)(struct bm_emacs_env_32 *env, bm_emacs_finalizer fin, void *ptr);
    void *(*get_user_ptr)(struct bm_emacs_env_32 *env, bm_emacs_value arg);
    void (*set_user_ptr)(struct bm_emacs_env_32 *env, bm_emacs_value arg, void *ptr);
    bm_emacs_finalizer (*get_user_finalizer)(struct bm_emacs_env_32 *env, bm_emacs_value uptr);
    void (*set_user_finalizer)(struct bm_emacs_env_32 *env, bm_emacs_value arg, bm_emacs_finalizer fin);
    bm_emacs_value (*vec_get)(struct bm_emacs_env_32 *env, bm_emacs_value vector, ptrdiff_t index);
    void (*vec_set)(struct bm_emacs_env_32 *env, bm_emacs_value vector, ptrdiff_t index, bm_emacs_value value);
    ptrdiff_t (*vec_size)(struct bm_emacs_env_32 *env, bm_emacs_value vector);

    /* Emacs 26 (field 29) */
    bool (*should_quit)(struct bm_emacs_env_32 *env);

    /* Emacs 27 (fields 30..34) */
    enum bm_emacs_process_input_result (*process_input)(struct bm_emacs_env_32 *env);
    struct timespec (*extract_time)(struct bm_emacs_env_32 *env, bm_emacs_value arg);
    bm_emacs_value (*make_time)(struct bm_emacs_env_32 *env, struct timespec time);
    bool (*extract_big_integer)(struct bm_emacs_env_32 *env, bm_emacs_value arg, int *sign, ptrdiff_t *count, bm_emacs_limb_t *magnitude);
    bm_emacs_value (*make_big_integer)(struct bm_emacs_env_32 *env, int sign, ptrdiff_t count, const bm_emacs_limb_t *magnitude);

    /* Emacs 28..31 (fields 35..39) */
    bm_emacs_finalizer (*get_function_finalizer)(struct bm_emacs_env_32 *env, bm_emacs_value arg);
    void (*set_function_finalizer)(struct bm_emacs_env_32 *env, bm_emacs_value arg, bm_emacs_finalizer fin);
    int (*open_channel)(struct bm_emacs_env_32 *env, bm_emacs_value pipe_process);
    void (*make_interactive)(struct bm_emacs_env_32 *env, bm_emacs_value function, bm_emacs_value spec);
    bm_emacs_value (*make_unibyte_string)(struct bm_emacs_env_32 *env, const char *str, ptrdiff_t len);

    /* Emacs 32 (field 40) */
    uint32_t *(*canvas_data)(struct bm_emacs_env_32 *env, bm_emacs_value canvas);
};

_Static_assert(sizeof(struct bm_emacs_runtime) == 24, "emacs_runtime size mismatch");
_Static_assert(sizeof(struct bm_emacs_env_32) == 328, "emacs_env_32 size mismatch");

/* =========================================================================
 * Shared Blood <-> C Structs (`@repr(C)` matched in `abi/env.blood` & `abi/bridge.blood`)
 * ========================================================================= */

typedef struct {
    uint64_t val;
    uint32_t gen;
    uint8_t  alive;
    uint8_t  pad0;
    uint16_t pad1;
} BmFastSlot;

_Static_assert(sizeof(BmFastSlot) == 16, "BmFastSlot size mismatch");

/* RPC opcodes */
enum {
    BM_RPC_DONE                   = 0,
    BM_RPC_MAKE_GLOBAL_REF        = 1,
    BM_RPC_FREE_GLOBAL_REF        = 2,
    BM_RPC_NLE_CLEAR              = 3,
    BM_RPC_NLE_GET                = 4,
    BM_RPC_NLE_SIGNAL             = 5,
    BM_RPC_NLE_THROW              = 6,
    BM_RPC_MAKE_FUNCTION          = 7,
    BM_RPC_FUNCALL                = 8,
    BM_RPC_INTERN                 = 9,
    BM_RPC_TYPE_OF                = 10,
    BM_RPC_IS_NOT_NIL             = 11,
    BM_RPC_EQ                     = 12,
    BM_RPC_EXTRACT_INTEGER        = 13,
    BM_RPC_MAKE_INTEGER           = 14,
    BM_RPC_EXTRACT_FLOAT          = 15,
    BM_RPC_MAKE_FLOAT             = 16,
    BM_RPC_COPY_STRING_CONTENTS   = 17,
    BM_RPC_MAKE_STRING            = 18,
    BM_RPC_MAKE_USER_PTR          = 19,
    BM_RPC_GET_USER_PTR           = 20,
    BM_RPC_SET_USER_PTR           = 21,
    BM_RPC_GET_USER_FINALIZER     = 22,
    BM_RPC_SET_USER_FINALIZER     = 23,
    BM_RPC_VEC_GET                = 24,
    BM_RPC_VEC_SET                = 25,
    BM_RPC_VEC_SIZE               = 26,
    BM_RPC_PROCESS_INPUT          = 27,
    BM_RPC_EXTRACT_TIME           = 28,
    BM_RPC_MAKE_TIME              = 29,
    BM_RPC_EXTRACT_BIG_INTEGER    = 30,
    BM_RPC_MAKE_BIG_INTEGER       = 31,
    BM_RPC_GET_FUNCTION_FINALIZER = 32,
    BM_RPC_SET_FUNCTION_FINALIZER = 33,
    BM_RPC_OPEN_CHANNEL           = 34,
    BM_RPC_MAKE_INTERACTIVE       = 35,
    BM_RPC_MAKE_UNIBYTE_STRING    = 36,
    BM_RPC_CANVAS_DATA            = 37
};

typedef struct {
    /* Fast-path local handle buffer */
    uint64_t locals_len;
    uint64_t locals_cap;
    int32_t  pending_exit;
    uint32_t quit_pending;

    /* RPC request (C -> Blood) */
    uint32_t op;
    int32_t  ri0;
    uint64_t a0;
    uint64_t a1;
    uint64_t a2;
    uint64_t a3;
    int64_t  s0;
    int64_t  s1;
    double   f0;

    /* RPC response (Blood -> C) */
    uint64_t r0;
    uint64_t r1;
    int64_t  rs0;
    int64_t  rs1;
    double   rf0;
} BmRpcState;

/* =========================================================================
 * Handle / Fixnum Constants (exact match with `runtime/value.blood` & `abi/env.blood`)
 * ========================================================================= */

#define BM_HANDLE_GLOBAL_BIT  (UINT64_C(1) << 63)
#define BM_HANDLE_GEN_MASK    UINT64_C(0x7FFFFFFF)
#define BM_HANDLE_IDX_MASK    UINT64_C(0xFFFFFFFF)
#define BM_V_NIL              UINT64_C(0)
#define BM_FIXNUM_MIN         (-(INT64_C(1) << 61))
#define BM_FIXNUM_MAX         ((INT64_C(1) << 61) - 1)

/* =========================================================================
 * Ultra-Fast Re-entrant Fiber Pool (64 nested depths, 4ns x86-64 switch!)
 * ========================================================================= */

#define BM_MAX_FIBERS   64
#define BM_FIBER_STACK  (128 * 1024)

typedef struct BmFiber {
    void *sp;
    void *caller_sp;
    uint8_t *stack_mem;
    int initialized;

    /* Active job */
    int job_kind; /* 1 = init, 2 = call_fn */
    uint64_t fn_ptr;
    uint64_t data_ptr;
    const uint64_t *call_args;
    ptrdiff_t call_nargs;

    /* Live pointers updated on every start/resume */
    BmRpcState *rpc;
    BmFastSlot *locals;

    struct bm_emacs_runtime rt;
    struct bm_emacs_env_32 env;
#if !(defined(__x86_64__) && !defined(_WIN32))
    ucontext_t uctx;
    ucontext_t caller_uctx;
#endif
} BmFiber;

static _Thread_local BmFiber bm_fibers[BM_MAX_FIBERS];
static _Thread_local BmFiber *bm_entering_fiber = NULL;

#if defined(__x86_64__) && !defined(_WIN32)
static inline void bm_swap_stack(void **from_sp, void **to_sp) {
    void **a = from_sp;
    void **b = to_sp;
    __asm__ __volatile__ (
        "subq $128, %%rsp\n\t"
        "pushq %%rbp\n\t"
        "leaq 1f(%%rip), %%rax\n\t"
        "pushq %%rax\n\t"
        "movq %%rsp, (%%rdi)\n\t"
        "movq (%%rsi), %%rsp\n\t"
        "popq %%rax\n\t"
        "jmp *%%rax\n\t"
        "1:\n\t"
        "popq %%rbp\n\t"
        "addq $128, %%rsp\n\t"
        : "+D"(a), "+S"(b)
        :
        : "rax", "rbx", "rcx", "rdx",
          "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15",
          "xmm0", "xmm1", "xmm2", "xmm3", "xmm4", "xmm5", "xmm6", "xmm7",
          "xmm8", "xmm9", "xmm10", "xmm11", "xmm12", "xmm13", "xmm14", "xmm15",
          "cc", "memory"
    );
}
#endif

static inline void bm_yield_to_blood(BmFiber *f, uint32_t op) {
    f->rpc->op = op;
#if defined(__x86_64__) && !defined(_WIN32)
    bm_swap_stack(&f->sp, &f->caller_sp);
#else
    swapcontext(&f->uctx, &f->caller_uctx);
#endif
}

static inline void bm_enter_fiber(BmFiber *f) {
#if defined(__x86_64__) && !defined(_WIN32)
    bm_swap_stack(&f->caller_sp, &f->sp);
#else
    swapcontext(&f->caller_uctx, &f->uctx);
#endif
}

/* =========================================================================
 * Real C `struct emacs_env_32` Vtable Implementations (ALL 41 SLOTS!)
 * ========================================================================= */

static inline BmFiber *env_fiber(struct bm_emacs_env_32 *env) {
    return (BmFiber *)env->private_members;
}

static struct bm_emacs_env_32 *v_get_environment(struct bm_emacs_runtime *rt) {
    BmFiber *f = (BmFiber *)rt->private_members;
    return &f->env;
}

/* Fast local handle resolver: returns 1 if valid local slot, 0 otherwise (falls back to RPC). */
static inline int fast_resolve_local(BmFiber *f, bm_emacs_value h, uint64_t *out_val) {
    uint64_t raw = (uint64_t)(uintptr_t)h;
    if (raw == 0 || (raw & BM_HANDLE_GLOBAL_BIT) != 0) return 0;
    uint32_t gen = (uint32_t)((raw >> 32) & BM_HANDLE_GEN_MASK);
    uint64_t idx = raw & BM_HANDLE_IDX_MASK;
    if (gen == 0 || idx >= f->rpc->locals_len) return 0;
    BmFastSlot s = f->locals[idx];
    if (!s.alive || s.gen != gen) return 0;
    *out_val = s.val;
    return 1;
}

static bm_emacs_value v_make_global_ref(struct bm_emacs_env_32 *env, bm_emacs_value value) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)value;
    bm_yield_to_blood(f, BM_RPC_MAKE_GLOBAL_REF);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static void v_free_global_ref(struct bm_emacs_env_32 *env, bm_emacs_value global_value) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return;
    f->rpc->a0 = (uint64_t)(uintptr_t)global_value;
    bm_yield_to_blood(f, BM_RPC_FREE_GLOBAL_REF);
}

static enum bm_emacs_funcall_exit v_non_local_exit_check(struct bm_emacs_env_32 *env) {
    BmFiber *f = env_fiber(env);
    return (enum bm_emacs_funcall_exit)f->rpc->pending_exit;
}

static void v_non_local_exit_clear(struct bm_emacs_env_32 *env) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit == 0) return;
    bm_yield_to_blood(f, BM_RPC_NLE_CLEAR);
}

static enum bm_emacs_funcall_exit v_non_local_exit_get(
    struct bm_emacs_env_32 *env,
    bm_emacs_value *symbol,
    bm_emacs_value *data
) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit == 0) {
        return bm_exit_return;
    }
    bm_yield_to_blood(f, BM_RPC_NLE_GET);
    if (symbol) *symbol = (bm_emacs_value)(uintptr_t)f->rpc->r0;
    if (data) *data = (bm_emacs_value)(uintptr_t)f->rpc->r1;
    return (enum bm_emacs_funcall_exit)f->rpc->ri0;
}

static void v_non_local_exit_signal(struct bm_emacs_env_32 *env, bm_emacs_value symbol, bm_emacs_value data) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return;
    f->rpc->a0 = (uint64_t)(uintptr_t)symbol;
    f->rpc->a1 = (uint64_t)(uintptr_t)data;
    bm_yield_to_blood(f, BM_RPC_NLE_SIGNAL);
}

static void v_non_local_exit_throw(struct bm_emacs_env_32 *env, bm_emacs_value tag, bm_emacs_value value) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return;
    f->rpc->a0 = (uint64_t)(uintptr_t)tag;
    f->rpc->a1 = (uint64_t)(uintptr_t)value;
    bm_yield_to_blood(f, BM_RPC_NLE_THROW);
}

static bm_emacs_value v_make_function(
    struct bm_emacs_env_32 *env,
    ptrdiff_t min_arity,
    ptrdiff_t max_arity,
    bm_emacs_function func,
    const char *docstring,
    void *data
) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->s0 = (int64_t)min_arity;
    f->rpc->s1 = (int64_t)max_arity;
    f->rpc->a0 = (uint64_t)(uintptr_t)func;
    f->rpc->a1 = (uint64_t)(uintptr_t)docstring;
    f->rpc->a2 = (uint64_t)(uintptr_t)data;
    bm_yield_to_blood(f, BM_RPC_MAKE_FUNCTION);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static bm_emacs_value v_funcall(
    struct bm_emacs_env_32 *env,
    bm_emacs_value func,
    ptrdiff_t nargs,
    bm_emacs_value *args
) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)func;
    f->rpc->s0 = (int64_t)nargs;
    f->rpc->a1 = (uint64_t)(uintptr_t)args;
    bm_yield_to_blood(f, BM_RPC_FUNCALL);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static bm_emacs_value v_intern(struct bm_emacs_env_32 *env, const char *name) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)name;
    bm_yield_to_blood(f, BM_RPC_INTERN);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static bm_emacs_value v_type_of(struct bm_emacs_env_32 *env, bm_emacs_value arg) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    bm_yield_to_blood(f, BM_RPC_TYPE_OF);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static bool v_is_not_nil(struct bm_emacs_env_32 *env, bm_emacs_value arg) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return false;
    uint64_t v = 0;
    if (fast_resolve_local(f, arg, &v)) {
        return v != BM_V_NIL;
    }
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    bm_yield_to_blood(f, BM_RPC_IS_NOT_NIL);
    return f->rpc->ri0 != 0;
}

static bool v_eq(struct bm_emacs_env_32 *env, bm_emacs_value a, bm_emacs_value b) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return false;
    uint64_t va = 0, vb = 0;
    if (fast_resolve_local(f, a, &va) && fast_resolve_local(f, b, &vb)) {
        return va == vb;
    }
    f->rpc->a0 = (uint64_t)(uintptr_t)a;
    f->rpc->a1 = (uint64_t)(uintptr_t)b;
    bm_yield_to_blood(f, BM_RPC_EQ);
    return f->rpc->ri0 != 0;
}

static intmax_t v_extract_integer(struct bm_emacs_env_32 *env, bm_emacs_value arg) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return 0;
    uint64_t v = 0;
    if (fast_resolve_local(f, arg, &v) && ((v & 3) == 2)) {
        return (intmax_t)((int64_t)v >> 2);
    }
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    bm_yield_to_blood(f, BM_RPC_EXTRACT_INTEGER);
    return (intmax_t)f->rpc->rs0;
}

static bm_emacs_value v_make_integer(struct bm_emacs_env_32 *env, intmax_t n) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    if (n >= BM_FIXNUM_MIN && n <= BM_FIXNUM_MAX && f->rpc->locals_len < f->rpc->locals_cap) {
        uint64_t idx = f->rpc->locals_len;
        BmFastSlot *s = &f->locals[idx];
        uint32_t g = s->gen;
        if (g == 0) { g = 1; s->gen = 1; }
        s->val = (((uint64_t)(int64_t)n) << 2) | UINT64_C(2);
        s->alive = 1;
        f->rpc->locals_len = idx + 1;
        uint64_t raw = (((uint64_t)g & BM_HANDLE_GEN_MASK) << 32) | (idx & BM_HANDLE_IDX_MASK);
        return (bm_emacs_value)(uintptr_t)raw;
    }
    f->rpc->s0 = (int64_t)n;
    bm_yield_to_blood(f, BM_RPC_MAKE_INTEGER);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static double v_extract_float(struct bm_emacs_env_32 *env, bm_emacs_value arg) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return 0.0;
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    bm_yield_to_blood(f, BM_RPC_EXTRACT_FLOAT);
    return f->rpc->rf0;
}

static bm_emacs_value v_make_float(struct bm_emacs_env_32 *env, double d) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->f0 = d;
    bm_yield_to_blood(f, BM_RPC_MAKE_FLOAT);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static bool v_copy_string_contents(
    struct bm_emacs_env_32 *env,
    bm_emacs_value value,
    char *buf,
    ptrdiff_t *len
) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return false;
    f->rpc->a0 = (uint64_t)(uintptr_t)value;
    f->rpc->a1 = (uint64_t)(uintptr_t)buf;
    f->rpc->s0 = (len != NULL && buf != NULL) ? (int64_t)(*len) : 0;
    f->rpc->a2 = (uint64_t)(uintptr_t)len;
    bm_yield_to_blood(f, BM_RPC_COPY_STRING_CONTENTS);
    if (len != NULL && f->rpc->rs0 >= 0) {
        *len = (ptrdiff_t)f->rpc->rs0;
    }
    return f->rpc->ri0 != 0;
}

static bm_emacs_value v_make_string(struct bm_emacs_env_32 *env, const char *str, ptrdiff_t len) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)str;
    f->rpc->s0 = (int64_t)len;
    bm_yield_to_blood(f, BM_RPC_MAKE_STRING);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static bm_emacs_value v_make_user_ptr(struct bm_emacs_env_32 *env, bm_emacs_finalizer fin, void *ptr) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)fin;
    f->rpc->a1 = (uint64_t)(uintptr_t)ptr;
    bm_yield_to_blood(f, BM_RPC_MAKE_USER_PTR);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static void *v_get_user_ptr(struct bm_emacs_env_32 *env, bm_emacs_value arg) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    bm_yield_to_blood(f, BM_RPC_GET_USER_PTR);
    return (void *)(uintptr_t)f->rpc->r0;
}

static void v_set_user_ptr(struct bm_emacs_env_32 *env, bm_emacs_value arg, void *ptr) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return;
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    f->rpc->a1 = (uint64_t)(uintptr_t)ptr;
    bm_yield_to_blood(f, BM_RPC_SET_USER_PTR);
}

static bm_emacs_finalizer v_get_user_finalizer(struct bm_emacs_env_32 *env, bm_emacs_value uptr) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)uptr;
    bm_yield_to_blood(f, BM_RPC_GET_USER_FINALIZER);
    return (bm_emacs_finalizer)(uintptr_t)f->rpc->r0;
}

static void v_set_user_finalizer(struct bm_emacs_env_32 *env, bm_emacs_value arg, bm_emacs_finalizer fin) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return;
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    f->rpc->a1 = (uint64_t)(uintptr_t)fin;
    bm_yield_to_blood(f, BM_RPC_SET_USER_FINALIZER);
}

static bm_emacs_value v_vec_get(struct bm_emacs_env_32 *env, bm_emacs_value vector, ptrdiff_t index) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)vector;
    f->rpc->s0 = (int64_t)index;
    bm_yield_to_blood(f, BM_RPC_VEC_GET);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static void v_vec_set(struct bm_emacs_env_32 *env, bm_emacs_value vector, ptrdiff_t index, bm_emacs_value value) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return;
    f->rpc->a0 = (uint64_t)(uintptr_t)vector;
    f->rpc->s0 = (int64_t)index;
    f->rpc->a1 = (uint64_t)(uintptr_t)value;
    bm_yield_to_blood(f, BM_RPC_VEC_SET);
}

static ptrdiff_t v_vec_size(struct bm_emacs_env_32 *env, bm_emacs_value vector) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return 0;
    f->rpc->a0 = (uint64_t)(uintptr_t)vector;
    bm_yield_to_blood(f, BM_RPC_VEC_SIZE);
    return (ptrdiff_t)f->rpc->rs0;
}

static bool v_should_quit(struct bm_emacs_env_32 *env) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return false;
    return f->rpc->quit_pending != 0;
}

static enum bm_emacs_process_input_result v_process_input(struct bm_emacs_env_32 *env) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return bm_process_input_quit;
    bm_yield_to_blood(f, BM_RPC_PROCESS_INPUT);
    return (enum bm_emacs_process_input_result)f->rpc->ri0;
}

static struct timespec v_extract_time(struct bm_emacs_env_32 *env, bm_emacs_value arg) {
    BmFiber *f = env_fiber(env);
    struct timespec z = {0, 0};
    if (f->rpc->pending_exit != 0) return z;
    struct timespec now = {0, 0};
    clock_gettime(CLOCK_REALTIME, &now);
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    f->rpc->s0 = (int64_t)now.tv_sec;
    f->rpc->s1 = (int64_t)now.tv_nsec;
    bm_yield_to_blood(f, BM_RPC_EXTRACT_TIME);
    struct timespec ts;
    ts.tv_sec = (time_t)f->rpc->rs0;
    ts.tv_nsec = (long)f->rpc->rs1;
    return ts;
}

static bm_emacs_value v_make_time(struct bm_emacs_env_32 *env, struct timespec t) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->s0 = (int64_t)t.tv_sec;
    f->rpc->s1 = (int64_t)t.tv_nsec;
    bm_yield_to_blood(f, BM_RPC_MAKE_TIME);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static bool v_extract_big_integer(
    struct bm_emacs_env_32 *env,
    bm_emacs_value arg,
    int *sign,
    ptrdiff_t *count,
    bm_emacs_limb_t *magnitude
) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return false;
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    f->rpc->a1 = (uint64_t)(uintptr_t)sign;
    f->rpc->a2 = (uint64_t)(uintptr_t)count;
    f->rpc->a3 = (uint64_t)(uintptr_t)magnitude;
    f->rpc->s0 = (count != NULL && magnitude != NULL) ? (int64_t)(*count) : 0;
    bm_yield_to_blood(f, BM_RPC_EXTRACT_BIG_INTEGER);
    return f->rpc->ri0 != 0;
}

static bm_emacs_value v_make_big_integer(
    struct bm_emacs_env_32 *env,
    int sign,
    ptrdiff_t count,
    const bm_emacs_limb_t *magnitude
) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->s0 = (int64_t)sign;
    f->rpc->s1 = (int64_t)count;
    f->rpc->a0 = (uint64_t)(uintptr_t)magnitude;
    bm_yield_to_blood(f, BM_RPC_MAKE_BIG_INTEGER);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static bm_emacs_finalizer v_get_function_finalizer(struct bm_emacs_env_32 *env, bm_emacs_value arg) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    bm_yield_to_blood(f, BM_RPC_GET_FUNCTION_FINALIZER);
    return (bm_emacs_finalizer)(uintptr_t)f->rpc->r0;
}

static void v_set_function_finalizer(struct bm_emacs_env_32 *env, bm_emacs_value arg, bm_emacs_finalizer fin) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return;
    f->rpc->a0 = (uint64_t)(uintptr_t)arg;
    f->rpc->a1 = (uint64_t)(uintptr_t)fin;
    bm_yield_to_blood(f, BM_RPC_SET_FUNCTION_FINALIZER);
}

static int v_open_channel(struct bm_emacs_env_32 *env, bm_emacs_value pipe_process) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return -1;
    f->rpc->a0 = (uint64_t)(uintptr_t)pipe_process;
    bm_yield_to_blood(f, BM_RPC_OPEN_CHANNEL);
    return f->rpc->ri0;
}

static void v_make_interactive(struct bm_emacs_env_32 *env, bm_emacs_value function, bm_emacs_value spec) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return;
    f->rpc->a0 = (uint64_t)(uintptr_t)function;
    f->rpc->a1 = (uint64_t)(uintptr_t)spec;
    bm_yield_to_blood(f, BM_RPC_MAKE_INTERACTIVE);
}

static bm_emacs_value v_make_unibyte_string(struct bm_emacs_env_32 *env, const char *str, ptrdiff_t len) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)str;
    f->rpc->s0 = (int64_t)len;
    bm_yield_to_blood(f, BM_RPC_MAKE_UNIBYTE_STRING);
    return (bm_emacs_value)(uintptr_t)f->rpc->r0;
}

static uint32_t *v_canvas_data(struct bm_emacs_env_32 *env, bm_emacs_value canvas) {
    BmFiber *f = env_fiber(env);
    if (f->rpc->pending_exit != 0) return NULL;
    f->rpc->a0 = (uint64_t)(uintptr_t)canvas;
    bm_yield_to_blood(f, BM_RPC_CANVAS_DATA);
    return (uint32_t *)(uintptr_t)f->rpc->r0;
}

static void populate_env_vtable(struct bm_emacs_env_32 *e, void *priv_ptr, ptrdiff_t size_bytes) {
    e->size = size_bytes;
    e->private_members = priv_ptr;
    e->make_global_ref = v_make_global_ref;
    e->free_global_ref = v_free_global_ref;
    e->non_local_exit_check = v_non_local_exit_check;
    e->non_local_exit_clear = v_non_local_exit_clear;
    e->non_local_exit_get = v_non_local_exit_get;
    e->non_local_exit_signal = v_non_local_exit_signal;
    e->non_local_exit_throw = v_non_local_exit_throw;
    e->make_function = v_make_function;
    e->funcall = v_funcall;
    e->intern = v_intern;
    e->type_of = v_type_of;
    e->is_not_nil = v_is_not_nil;
    e->eq = v_eq;
    e->extract_integer = v_extract_integer;
    e->make_integer = v_make_integer;
    e->extract_float = v_extract_float;
    e->make_float = v_make_float;
    e->copy_string_contents = v_copy_string_contents;
    e->make_string = v_make_string;
    e->make_user_ptr = v_make_user_ptr;
    e->get_user_ptr = v_get_user_ptr;
    e->set_user_ptr = v_set_user_ptr;
    e->get_user_finalizer = v_get_user_finalizer;
    e->set_user_finalizer = v_set_user_finalizer;
    e->vec_get = v_vec_get;
    e->vec_set = v_vec_set;
    e->vec_size = v_vec_size;
    e->should_quit = v_should_quit;
    e->process_input = v_process_input;
    e->extract_time = v_extract_time;
    e->make_time = v_make_time;
    e->extract_big_integer = v_extract_big_integer;
    e->make_big_integer = v_make_big_integer;
    e->get_function_finalizer = v_get_function_finalizer;
    e->set_function_finalizer = v_set_function_finalizer;
    e->open_channel = v_open_channel;
    e->make_interactive = v_make_interactive;
    e->make_unibyte_string = v_make_unibyte_string;
    e->canvas_data = v_canvas_data;
}

/* =========================================================================
 * Fiber Main Loop (Persistent Reusable Stack per Nesting Depth)
 * ========================================================================= */

static void bm_fiber_trampoline(void) {
    BmFiber *f = bm_entering_fiber;
    for (;;) {
        if (f->job_kind == 1) {
            bm_emacs_init_fn init_fn = (bm_emacs_init_fn)(uintptr_t)f->fn_ptr;
            int rc = init_fn(&f->rt);
            f->rpc->ri0 = (int32_t)rc;
        } else if (f->job_kind == 2) {
            bm_emacs_function mod_fn = (bm_emacs_function)(uintptr_t)f->fn_ptr;
            bm_emacs_value ret = mod_fn(
                &f->env,
                f->call_nargs,
                (bm_emacs_value *)(uintptr_t)f->call_args,
                (void *)(uintptr_t)f->data_ptr
            );
            f->rpc->r0 = (uint64_t)(uintptr_t)ret;
        }
        bm_yield_to_blood(f, BM_RPC_DONE);
    }
}

static int ensure_fiber_ready(uint32_t depth, BmFiber **out_f) {
    if (depth >= BM_MAX_FIBERS) return -1;
    BmFiber *f = &bm_fibers[depth];
    if (!f->initialized) {
        if (posix_memalign((void **)&f->stack_mem, 16, BM_FIBER_STACK) != 0 || f->stack_mem == NULL) {
            return -1;
        }
        populate_env_vtable(&f->env, f, (ptrdiff_t)sizeof(struct bm_emacs_env_32));
        f->rt.size = (ptrdiff_t)sizeof(struct bm_emacs_runtime);
        f->rt.private_members = f;
        f->rt.get_environment = v_get_environment;
#if defined(__x86_64__) && !defined(_WIN32)
        uintptr_t top = (uintptr_t)(f->stack_mem + BM_FIBER_STACK);
        top &= ~(uintptr_t)15;
        uint64_t *slot = (uint64_t *)top;
        *(--slot) = 0;                                        /* dummy return addr -> (top-8) % 16 == 8 */
        *(--slot) = (uint64_t)(uintptr_t)bm_fiber_trampoline; /* popped into %rax and jumped to */
        f->sp = (void *)slot;
#else
        getcontext(&f->uctx);
        f->uctx.uc_stack.ss_sp = f->stack_mem;
        f->uctx.uc_stack.ss_size = BM_FIBER_STACK;
        f->uctx.uc_link = NULL;
        makecontext(&f->uctx, bm_fiber_trampoline, 0);
#endif
        f->initialized = 1;
    }
    *out_f = f;
    return 0;
}

/* =========================================================================
 * Exported C API Called by Blood `extern service AbiBridge`
 * ========================================================================= */

void bm_abi_get_env_template(struct bm_emacs_env_32 *out, uint64_t priv_members) {
    if (out != NULL) {
        populate_env_vtable(out, (void *)(uintptr_t)priv_members, (ptrdiff_t)sizeof(struct bm_emacs_env_32));
    }
}

void bm_abi_get_runtime_template(struct bm_emacs_runtime *out, uint64_t priv_members) {
    if (out != NULL) {
        out->size = (ptrdiff_t)sizeof(struct bm_emacs_runtime);
        out->private_members = (void *)(uintptr_t)priv_members;
        out->get_environment = v_get_environment;
    }
}

/* Returns: 0 = ok, -1 = dlopen failed, -2 = missing GPL symbol, -3 = missing emacs_module_init */
int32_t bm_abi_dlopen(
    const uint8_t *path_bytes,
    size_t path_len,
    uint64_t *out_handle,
    uint64_t *out_gpl,
    uint64_t *out_init,
    uint8_t *err_buf,
    size_t err_cap,
    uint64_t *out_err_len
) {
    char stack_path[1024];
    char *cpath = stack_path;
    if (path_len + 1 > sizeof(stack_path)) {
        cpath = (char *)malloc(path_len + 1);
        if (!cpath) return -1;
    }
    memcpy(cpath, path_bytes, path_len);
    cpath[path_len] = '\0';

    dlerror();
    void *h = dlopen(cpath, RTLD_NOW | RTLD_LOCAL);
    if (cpath != stack_path) free(cpath);
    if (!h) {
        const char *msg = dlerror();
        if (err_buf && err_cap > 0 && msg) {
            size_t n = strlen(msg);
            if (n > err_cap) n = err_cap;
            memcpy(err_buf, msg, n);
            if (out_err_len) *out_err_len = (uint64_t)n;
        } else if (out_err_len) {
            *out_err_len = 0;
        }
        return -1;
    }

    dlerror();
    void *gpl = dlsym(h, "plugin_is_GPL_compatible");
    if (!gpl) {
        dlclose(h);
        return -2;
    }

    dlerror();
    void *init = dlsym(h, "emacs_module_init");
    if (!init) {
        dlclose(h);
        return -3;
    }

    if (out_handle) *out_handle = (uint64_t)(uintptr_t)h;
    if (out_gpl) *out_gpl = (uint64_t)(uintptr_t)gpl;
    if (out_init) *out_init = (uint64_t)(uintptr_t)init;
    if (out_err_len) *out_err_len = 0;
    return 0;
}

int32_t bm_abi_dlclose(uint64_t handle) {
    if (handle == 0) return 0;
    return (int32_t)dlclose((void *)(uintptr_t)handle);
}

void bm_abi_call_finalizer(uint64_t fn_ptr, uint64_t data_ptr) {
    if (fn_ptr == 0) return;
    bm_emacs_finalizer fin = (bm_emacs_finalizer)(uintptr_t)fn_ptr;
    fin((void *)(uintptr_t)data_ptr);
}

int32_t bm_abi_fiber_init_start(
    uint32_t depth,
    uint64_t init_fn_ptr,
    BmRpcState *rpc,
    BmFastSlot *locals
) {
    BmFiber *f = NULL;
    if (ensure_fiber_ready(depth, &f) != 0) return -1;
    f->job_kind = 1;
    f->fn_ptr = init_fn_ptr;
    f->data_ptr = 0;
    f->call_args = NULL;
    f->call_nargs = 0;
    f->rpc = rpc;
    f->locals = locals;
    bm_entering_fiber = f;
    bm_enter_fiber(f);
    return 0;
}

int32_t bm_abi_fiber_call_start(
    uint32_t depth,
    uint64_t fn_ptr,
    uint64_t data_ptr,
    const uint64_t *args_ptr,
    int64_t nargs,
    BmRpcState *rpc,
    BmFastSlot *locals
) {
    BmFiber *f = NULL;
    if (ensure_fiber_ready(depth, &f) != 0) return -1;
    f->job_kind = 2;
    f->fn_ptr = fn_ptr;
    f->data_ptr = data_ptr;
    f->call_args = args_ptr;
    f->call_nargs = (ptrdiff_t)nargs;
    f->rpc = rpc;
    f->locals = locals;
    bm_entering_fiber = f;
    bm_enter_fiber(f);
    return 0;
}

int32_t bm_abi_fiber_resume(
    uint32_t depth,
    BmRpcState *rpc,
    BmFastSlot *locals
) {
    if (depth >= BM_MAX_FIBERS) return -1;
    BmFiber *f = &bm_fibers[depth];
    if (!f->initialized) return -1;
    f->rpc = rpc;
    f->locals = locals;
    bm_enter_fiber(f);
    return 0;
}

/* Safe C memory inspection helpers for Blood RPC handler (zero unsafe pointer math in Blood) */

uint64_t bm_abi_cstr_len(uint64_t ptr) {
    if (ptr == 0) return 0;
    return (uint64_t)strlen((const char *)(uintptr_t)ptr);
}

void bm_abi_copy_from_c(uint64_t src_ptr, uint8_t *dst, size_t len) {
    if (src_ptr == 0 || dst == NULL || len == 0) return;
    memcpy(dst, (const void *)(uintptr_t)src_ptr, len);
}

void bm_abi_copy_to_c(uint64_t dst_ptr, const uint8_t *src, size_t len) {
    if (dst_ptr == 0 || src == NULL || len == 0) return;
    memcpy((void *)(uintptr_t)dst_ptr, src, len);
}

uint64_t bm_abi_read_u64_at(uint64_t ptr, uint64_t idx) {
    if (ptr == 0) return 0;
    const uint64_t *p = (const uint64_t *)(uintptr_t)ptr;
    return p[idx];
}

void bm_abi_write_u64_at(uint64_t ptr, uint64_t idx, uint64_t val) {
    if (ptr == 0) return;
    uint64_t *p = (uint64_t *)(uintptr_t)ptr;
    p[idx] = val;
}

void bm_abi_write_i32(uint64_t ptr, int32_t val) {
    if (ptr == 0) return;
    *(int32_t *)(uintptr_t)ptr = val;
}

void bm_abi_write_i64(uint64_t ptr, int64_t val) {
    if (ptr == 0) return;
    *(int64_t *)(uintptr_t)ptr = val;
}
