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
#include <arpa/inet.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <spawn.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
#ifdef __GLIBC__
#include <malloc.h>
#endif
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#ifdef __linux__
#include <sys/inotify.h>
#endif
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/types.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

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
static _Thread_local int bm_in_gc_finalizer = 0;
static _Atomic int bm_module_assertions = 0;
static pthread_mutex_t g_dlopen_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t g_umask_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_once_t g_sigpipe_once = PTHREAD_ONCE_INIT;

static void bm_ignore_sigpipe_once(void) {
    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_handler = SIG_IGN;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = 0;
    (void)sigaction(SIGPIPE, &sa, NULL);
}

static inline void bm_ensure_sigpipe_ignored(void) {
    (void)pthread_once(&g_sigpipe_once, bm_ignore_sigpipe_once);
}

static void bm_abort_assertion(const char *msg) {
    fprintf(stderr, "Emacs module assertion: %s\n", msg);
    fflush(stderr);
    abort();
}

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
    if (atomic_load_explicit(&bm_module_assertions, memory_order_relaxed) && bm_in_gc_finalizer > 0) {
        bm_abort_assertion("Module function called during garbage collection");
    }
    return (BmFiber *)env->private_members;
}

static struct bm_emacs_env_32 *v_get_environment(struct bm_emacs_runtime *rt) {
    if (atomic_load_explicit(&bm_module_assertions, memory_order_relaxed) && bm_in_gc_finalizer > 0) {
        bm_abort_assertion("Module function called during garbage collection");
    }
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

    pthread_mutex_lock(&g_dlopen_mu);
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
        pthread_mutex_unlock(&g_dlopen_mu);
        return -1;
    }

    dlerror();
    void *gpl = dlsym(h, "plugin_is_GPL_compatible");
    if (!gpl) {
        dlclose(h);
        pthread_mutex_unlock(&g_dlopen_mu);
        return -2;
    }

    dlerror();
    void *init = dlsym(h, "emacs_module_init");
    if (!init) {
        dlclose(h);
        pthread_mutex_unlock(&g_dlopen_mu);
        return -3;
    }
    pthread_mutex_unlock(&g_dlopen_mu);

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
    bm_in_gc_finalizer++;
    fin((void *)(uintptr_t)data_ptr);
    bm_in_gc_finalizer--;
}

void bm_abi_set_assertions(int32_t enabled) {
    atomic_store_explicit(&bm_module_assertions, (enabled != 0) ? 1 : 0, memory_order_relaxed);
}

void bm_abi_assert_non_live_value(uint64_t total_vals, uint64_t num_envs) {
    fprintf(
        stderr,
        "Emacs module assertion: Emacs value not found in %llu values of %llu environments\n",
        (unsigned long long)total_vals,
        (unsigned long long)num_envs
    );
    fflush(stderr);
    abort();
}

void bm_abi_assert_invalid_global_free(uint64_t num_globals) {
    fprintf(
        stderr,
        "Emacs module assertion: Global value was not found in list of %llu globals\n",
        (unsigned long long)num_globals
    );
    fflush(stderr);
    abort();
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

int32_t bm_abi_fiber_call_imm(
    uint32_t depth,
    uint64_t fn_ptr,
    uint64_t data_ptr,
    const uint64_t *raw_vals,
    int64_t nargs,
    BmRpcState *rpc,
    BmFastSlot *locals
) {
    BmFiber *f = NULL;
    if (ensure_fiber_ready(depth, &f) != 0) return -1;
    uint64_t base = rpc->locals_len;
    uint64_t stack_args[8];
    for (int64_t i = 0; i < nargs; i++) {
        uint64_t idx = base + (uint64_t)i;
        BmFastSlot *s = &locals[idx];
        uint32_t g = s->gen;
        if (g == 0) { g = 1; s->gen = 1; }
        s->val = raw_vals[i];
        s->alive = 1;
        stack_args[i] = (((uint64_t)g & BM_HANDLE_GEN_MASK) << 32) | (idx & BM_HANDLE_IDX_MASK);
    }
    rpc->locals_len = base + (uint64_t)nargs;
    rpc->op = 0;
    rpc->pending_exit = 0;
    rpc->quit_pending = 0;
    f->job_kind = 2;
    f->fn_ptr = fn_ptr;
    f->data_ptr = data_ptr;
    f->call_args = stack_args;
    f->call_nargs = (ptrdiff_t)nargs;
    f->rpc = rpc;
    f->locals = locals;
    bm_entering_fiber = f;
    bm_enter_fiber(f);
    if (rpc->op == BM_RPC_DONE && rpc->pending_exit == 0) {
        uint64_t raw = rpc->r0;
        if (raw != 0 && (raw & BM_HANDLE_GLOBAL_BIT) == 0) {
            uint64_t idx = raw & BM_HANDLE_IDX_MASK;
            uint32_t gen = (uint32_t)((raw >> 32) & BM_HANDLE_GEN_MASK);
            if (idx < rpc->locals_len && locals[idx].alive != 0 && locals[idx].gen == gen) {
                rpc->r1 = locals[idx].val;
                for (uint64_t k = base; k < rpc->locals_len; k++) {
                    locals[k].alive = 0;
                    uint32_t ng = locals[k].gen + 1;
                    if (ng == 0 || ng > BM_HANDLE_GEN_MASK) ng = 1;
                    locals[k].gen = ng;
                }
                rpc->locals_len = base;
                return 1;
            }
        }
    }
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

/* =========================================================================
 * POSIX Pipe, PTY, Serial, Batch-Stdio & Async Subprocess Helpers
 * ========================================================================= */

int32_t bm_abi_open_pipe_pair(int32_t *out_rfd, int32_t *out_wfd) {
    int fds[2] = {-1, -1};
    if (pipe2(fds, O_CLOEXEC) != 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }
    int fl = fcntl(fds[0], F_GETFL, 0);
    if (fl >= 0) {
        (void)fcntl(fds[0], F_SETFL, fl | O_NONBLOCK);
    }
    if (out_rfd) *out_rfd = (int32_t)fds[0];
    if (out_wfd) *out_wfd = (int32_t)fds[1];
    return 0;
}

int32_t bm_abi_prepare_channel_fd(int32_t wfd) {
    if (wfd < 0) return -1;
    int fl = fcntl(wfd, F_GETFL, 0);
    if (fl >= 0 && (fl & O_NONBLOCK) != 0) {
        (void)fcntl(wfd, F_SETFL, fl & ~O_NONBLOCK);
    }
    return wfd;
}

int32_t bm_abi_close_fd(int32_t fd) {
    if (fd >= 0) {
        (void)close(fd);
    }
    return 0;
}

int32_t bm_abi_poll_read_fd(
    int32_t fd,
    int32_t timeout_ms,
    uint8_t *buf,
    size_t cap,
    int32_t *out_eof
) {
    if (out_eof) *out_eof = 0;
    if (fd < 0 || buf == NULL || cap == 0) {
        if (out_eof) *out_eof = 1;
        return 0;
    }
    struct pollfd pfd;
    pfd.fd = fd;
    pfd.events = POLLIN;
    pfd.revents = 0;
    int pr = poll(&pfd, 1, timeout_ms);
    if (pr < 0) {
        if (errno == EINTR) return 0;
        if (out_eof) *out_eof = 1;
        return 0;
    }
    if (pr == 0) return 0;
    if ((pfd.revents & (POLLIN | POLLHUP | POLLERR | POLLNVAL)) != 0) {
        ssize_t n = read(fd, buf, cap);
        if (n > 0) return (int32_t)n;
        if (n == 0) {
            if (out_eof) *out_eof = 1;
            return 0;
        }
        if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) {
            return 0;
        }
        /* Note: on Linux PTY master when slave closes, read() returns -1 with EIO. */
        if (out_eof) *out_eof = 1;
        return 0;
    }
    return 0;
}

int32_t bm_abi_write_fd(int32_t fd, const uint8_t *buf, size_t len) {
    if (fd < 0) return -EBADF;
    if (len == 0) return 0;
    bm_ensure_sigpipe_ignored();
    size_t off = 0;
    int32_t rc = 0;
    while (off < len) {
        ssize_t w = write(fd, buf + off, len - off);
        if (w > 0) {
            off += (size_t)w;
            continue;
        }
        if (w < 0 && errno == EINTR) continue;
        if (w < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
            struct pollfd pfd = { .fd = fd, .events = POLLOUT, .revents = 0 };
            int pr = poll(&pfd, 1, 100);
            if (pr >= 0) continue;
        }
        int e = errno;
        rc = e > 0 ? -e : -1;
        break;
    }
    return rc;
}

int32_t bm_abi_open_serial(
    const uint8_t *port_bytes,
    size_t port_len,
    int32_t *out_rfd,
    int32_t *out_wfd
) {
    char cport[512];
    if (port_len + 1 > sizeof(cport)) return -ENAMETOOLONG;
    memcpy(cport, port_bytes, port_len);
    cport[port_len] = '\0';
    int fd = open(cport, O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }
    int wfd = fcntl(fd, F_DUPFD_CLOEXEC, 0);
    if (wfd < 0) {
        int e = errno;
        close(fd);
        return e > 0 ? -e : -1;
    }
    if (out_rfd) *out_rfd = (int32_t)fd;
    if (out_wfd) *out_wfd = (int32_t)wfd;
    return 0;
}

/* Spawns an asynchronous POSIX child process with configurable pipe/PTY stdin/stdout and stderr.
 * `argv_blob` contains `argc` NUL-terminated C strings back-to-back (`argv[0]` = program).
 * `stderr_mode`: 0 = mix with stdout, 1 = separate pipe ( ignored if existing_err_wfd >= 0 ), 2 = use existing_err_wfd.
 * Returns: 0 on success, -errno on parent resource error (e.g. -EMFILE), -(10000 + child_errno) on child execvp failure.
 */
static _Thread_local char *g_child_env_blob = NULL;
static _Thread_local size_t g_child_env_len = 0;
static _Thread_local char **g_child_envp = NULL;

void bm_abi_set_child_env(const uint8_t *blob, size_t len) {
    if (g_child_envp) {
        free(g_child_envp);
        g_child_envp = NULL;
    }
    if (g_child_env_blob) {
        free(g_child_env_blob);
        g_child_env_blob = NULL;
        g_child_env_len = 0;
    }
    if (blob && len > 0) {
        g_child_env_blob = (char *)malloc(len + 1);
        if (g_child_env_blob) {
            memcpy(g_child_env_blob, blob, len);
            g_child_env_blob[len] = '\0';
            g_child_env_len = len;
            size_t cnt = 0;
            size_t off = 0;
            while (off < len) {
                char *entry = g_child_env_blob + off;
                size_t sl = strlen(entry);
                if (sl > 0 && strchr(entry, '=') != NULL) cnt++;
                off += sl + 1;
            }
            g_child_envp = (char **)malloc((cnt + 1) * sizeof(char *));
            if (g_child_envp) {
                size_t idx = 0;
                off = 0;
                while (off < len) {
                    char *entry = g_child_env_blob + off;
                    size_t sl = strlen(entry);
                    if (sl > 0 && strchr(entry, '=') != NULL) {
                        g_child_envp[idx++] = entry;
                    }
                    off += sl + 1;
                }
                g_child_envp[idx] = NULL;
            }
        }
    }
}

static void bm_apply_child_env(void) {
    if (!g_child_env_blob || g_child_env_len == 0) return;
    clearenv();
    size_t off = 0;
    while (off < g_child_env_len) {
        char *entry = g_child_env_blob + off;
        size_t sl = strlen(entry);
        if (sl > 0 && strchr(entry, '=') != NULL) {
            putenv(entry);
        }
        off += sl + 1;
    }
}

int32_t bm_abi_spawn_process(
    const uint8_t *argv_blob,
    size_t argv_blob_len,
    int32_t argc,
    const uint8_t *cwd_bytes,
    size_t cwd_len,
    int32_t in_pty,
    int32_t out_pty,
    int32_t stderr_mode,
    int32_t existing_err_wfd,
    int32_t *out_pid,
    int32_t *out_stdin_fd,
    int32_t *out_stdout_fd,
    int32_t *out_actual_in_pty,
    int32_t *out_actual_out_pty,
    uint8_t *tty_buf,
    size_t tty_cap,
    uint64_t *out_tty_len
) {
    if (argc <= 0 || argv_blob == NULL) return -EINVAL;
    char **argv = (char **)calloc((size_t)argc + 1, sizeof(char *));
    if (!argv) return -ENOMEM;
    size_t off = 0;
    for (int32_t i = 0; i < argc; i++) {
        if (off >= argv_blob_len) { free(argv); return -EINVAL; }
        argv[i] = (char *)(uintptr_t)(argv_blob + off);
        size_t sl = strlen(argv[i]);
        off += sl + 1;
    }
    argv[argc] = NULL;

    char cwd_stack[1024];
    char *ccwd = NULL;
    if (cwd_len > 0 && cwd_bytes != NULL) {
        ccwd = (cwd_len + 1 <= sizeof(cwd_stack)) ? cwd_stack : (char *)malloc(cwd_len + 1);
        if (!ccwd) { free(argv); return -ENOMEM; }
        memcpy(ccwd, cwd_bytes, cwd_len);
        ccwd[cwd_len] = '\0';
    }

    int master_fd = -1, slave_fd = -1;
    int in_pipe[2] = {-1, -1};
    int out_pipe[2] = {-1, -1};
    int exec_pipe[2] = {-1, -1};
    int use_in_pty = (in_pty != 0) ? 1 : 0;
    int use_out_pty = (out_pty != 0) ? 1 : 0;
    char tty_name_local[256];
    tty_name_local[0] = '\0';
    int err_rc = 0;

    if (use_in_pty || use_out_pty) {
        master_fd = posix_openpt(O_RDWR | O_NOCTTY | O_CLOEXEC);
        if (master_fd >= 0) {
            if (grantpt(master_fd) == 0 && unlockpt(master_fd) == 0 &&
                ptsname_r(master_fd, tty_name_local, sizeof(tty_name_local)) == 0) {
                slave_fd = open(tty_name_local, O_RDWR | O_NOCTTY | O_CLOEXEC);
            }
        }
        if (slave_fd < 0) {
            int e = errno;
            if (master_fd >= 0) { close(master_fd); master_fd = -1; }
            if (e == EMFILE || e == ENFILE) {
                err_rc = -e;
                goto cleanup;
            }
            /* Fallback to pipes if /dev/ptmx is unavailable in container/sandbox */
            use_in_pty = 0;
            use_out_pty = 0;
            tty_name_local[0] = '\0';
        } else {
            struct termios tio;
            if (tcgetattr(slave_fd, &tio) == 0) {
                tio.c_lflag &= ~(tcflag_t)(ECHO | ECHOE | ECHOK | ECHONL);
                tio.c_oflag &= ~(tcflag_t)ONLCR;
                (void)tcsetattr(slave_fd, TCSANOW, &tio);
            }
            int fl = fcntl(master_fd, F_GETFL, 0);
            if (fl >= 0) (void)fcntl(master_fd, F_SETFL, fl | O_NONBLOCK);
        }
    }

    if (!use_in_pty) {
        if (pipe2(in_pipe, O_CLOEXEC) != 0) { err_rc = -errno; goto cleanup; }
        int fl_in = fcntl(in_pipe[1], F_GETFL, 0);
        if (fl_in >= 0) (void)fcntl(in_pipe[1], F_SETFL, fl_in | O_NONBLOCK);
    }
    if (!use_out_pty) {
        if (pipe2(out_pipe, O_CLOEXEC) != 0) { err_rc = -errno; goto cleanup; }
        int fl = fcntl(out_pipe[0], F_GETFL, 0);
        if (fl >= 0) (void)fcntl(out_pipe[0], F_SETFL, fl | O_NONBLOCK);
    }
    if (pipe2(exec_pipe, O_CLOEXEC) != 0) { err_rc = -errno; goto cleanup; }

    int parent_stdin_fd = -1;
    int parent_stdout_fd = -1;
    if (use_in_pty && use_out_pty) {
        parent_stdin_fd = master_fd;
        parent_stdout_fd = fcntl(master_fd, F_DUPFD_CLOEXEC, 0);
        if (parent_stdout_fd < 0) { err_rc = -errno; goto cleanup; }
        master_fd = -1; /* owned by parent_stdin_fd now */
    } else if (use_in_pty) {
        parent_stdin_fd = master_fd;
        master_fd = -1;
        parent_stdout_fd = out_pipe[0];
        out_pipe[0] = -1;
    } else if (use_out_pty) {
        parent_stdin_fd = in_pipe[1];
        in_pipe[1] = -1;
        parent_stdout_fd = master_fd;
        master_fd = -1;
    } else {
        parent_stdin_fd = in_pipe[1];
        in_pipe[1] = -1;
        parent_stdout_fd = out_pipe[0];
        out_pipe[0] = -1;
    }

    pid_t pid = fork();
    if (pid < 0) {
        err_rc = -errno;
        if (parent_stdin_fd >= 0) close(parent_stdin_fd);
        if (parent_stdout_fd >= 0) close(parent_stdout_fd);
        goto cleanup;
    }

    if (pid == 0) {
        /* Child process */
        signal(SIGPIPE, SIG_DFL);
        signal(SIGINT, SIG_DFL);
        signal(SIGQUIT, SIG_DFL);
        signal(SIGTERM, SIG_DFL);
        (void)setsid();
        if (slave_fd >= 0) {
            (void)ioctl(slave_fd, TIOCSCTTY, 0);
        }
        int child_in = use_in_pty ? slave_fd : in_pipe[0];
        int child_out = use_out_pty ? slave_fd : out_pipe[1];
        int child_err = (stderr_mode == 2 && existing_err_wfd >= 0) ? existing_err_wfd : child_out;

        if (dup2(child_in, STDIN_FILENO) < 0 ||
            dup2(child_out, STDOUT_FILENO) < 0 ||
            dup2(child_err, STDERR_FILENO) < 0) {
            int ce = errno;
            (void)write(exec_pipe[1], &ce, sizeof(ce));
            _exit(126);
        }
        if (ccwd && ccwd[0] != '\0') {
            (void)chdir(ccwd);
        }
        bm_apply_child_env();
        execvp(argv[0], argv);
        int ce = errno;
        (void)write(exec_pipe[1], &ce, sizeof(ce));
        _exit(ce == ENOENT ? 127 : 126);
    }

    /* Parent: close child-side descriptors immediately */
    if (slave_fd >= 0) { close(slave_fd); slave_fd = -1; }
    if (in_pipe[0] >= 0) { close(in_pipe[0]); in_pipe[0] = -1; }
    if (out_pipe[1] >= 0) { close(out_pipe[1]); out_pipe[1] = -1; }
    close(exec_pipe[1]);
    exec_pipe[1] = -1;

    int child_err = 0;
    ssize_t er = read(exec_pipe[0], &child_err, sizeof(child_err));
    close(exec_pipe[0]);
    exec_pipe[0] = -1;

    if (er > 0 && child_err != 0) {
        int st = 0;
        (void)waitpid(pid, &st, 0);
        if (parent_stdin_fd >= 0) close(parent_stdin_fd);
        if (parent_stdout_fd >= 0) close(parent_stdout_fd);
        err_rc = -(10000 + child_err);
        goto cleanup;
    }

    if (out_pid) *out_pid = (int32_t)pid;
    if (out_stdin_fd) *out_stdin_fd = (int32_t)parent_stdin_fd;
    if (out_stdout_fd) *out_stdout_fd = (int32_t)parent_stdout_fd;
    if (out_actual_in_pty) *out_actual_in_pty = (int32_t)use_in_pty;
    if (out_actual_out_pty) *out_actual_out_pty = (int32_t)use_out_pty;
    if (out_tty_len) {
        size_t tl = strlen(tty_name_local);
        if (tty_buf && tty_cap > 0 && tl > 0) {
            if (tl > tty_cap) tl = tty_cap;
            memcpy(tty_buf, tty_name_local, tl);
            *out_tty_len = (uint64_t)tl;
        } else {
            *out_tty_len = 0;
        }
    }
    err_rc = 0;

cleanup:
    if (master_fd >= 0) close(master_fd);
    if (slave_fd >= 0) close(slave_fd);
    if (in_pipe[0] >= 0) close(in_pipe[0]);
    if (in_pipe[1] >= 0) close(in_pipe[1]);
    if (out_pipe[0] >= 0) close(out_pipe[0]);
    if (out_pipe[1] >= 0) close(out_pipe[1]);
    if (exec_pipe[0] >= 0) close(exec_pipe[0]);
    if (exec_pipe[1] >= 0) close(exec_pipe[1]);
    if (ccwd && ccwd != cwd_stack) free(ccwd);
    free(argv);
    return err_rc;
}

int32_t bm_abi_waitpid(int32_t pid, int32_t block_flag, int32_t *out_kind, int32_t *out_code) {
    if (pid <= 0) return -1;
    int st = 0;
    pid_t rc;
    do {
        rc = waitpid((pid_t)pid, &st, block_flag ? 0 : WNOHANG);
    } while (rc < 0 && errno == EINTR);
    if (rc == 0) return 0;
    if (rc < 0) return -1;
    if (WIFEXITED(st)) {
        if (out_kind) *out_kind = 0;
        if (out_code) *out_code = (int32_t)WEXITSTATUS(st);
        return 1;
    }
    if (WIFSIGNALED(st)) {
        if (out_kind) *out_kind = 1;
        if (out_code) *out_code = (int32_t)WTERMSIG(st);
        return 1;
    }
    if (out_kind) *out_kind = 0;
    if (out_code) *out_code = 1;
    return 1;
}

int32_t bm_abi_kill_pid(int32_t pid, int32_t sig) {
    if (pid <= 0) return -ESRCH;
    if (kill((pid_t)pid, sig) == 0) return 0;
    int e = errno;
    return e > 0 ? -e : -1;
}

void bm_abi_strerror(int32_t err_num, uint8_t *buf, size_t cap, uint64_t *out_len) {
    if (!buf || cap == 0) {
        if (out_len) *out_len = 0;
        return;
    }
    char tmp[256];
    tmp[0] = '\0';
#if defined(_GNU_SOURCE) && defined(__GLIBC__)
    const char *msg = strerror_r(err_num, tmp, sizeof(tmp));
#else
    int rc = strerror_r(err_num, tmp, sizeof(tmp));
    const char *msg = (rc == 0) ? tmp : "Unknown error";
#endif
    if (!msg) {
        if (out_len) *out_len = 0;
        return;
    }
    size_t n = strlen(msg);
    if (n > cap) n = cap;
    memcpy(buf, msg, n);
    if (out_len) *out_len = (uint64_t)n;
}

void bm_abi_sleep_ms(int32_t ms) {
    if (ms <= 0) return;
    struct timespec req;
    req.tv_sec = (time_t)(ms / 1000);
    req.tv_nsec = (long)(ms % 1000) * 1000000L;
    while (nanosleep(&req, &req) != 0 && errno == EINTR) {}
}

int32_t bm_abi_write_stdout_raw(const uint8_t *buf, size_t len) {
    return bm_abi_write_fd(STDOUT_FILENO, buf, len);
}

int32_t bm_abi_read_stdin_line(uint8_t *buf, size_t cap, uint64_t *out_len) {
    size_t n = 0;
    int saw_any = 0;
    for (;;) {
        uint8_t ch = 0;
        ssize_t r = read(STDIN_FILENO, &ch, 1);
        if (r < 0) {
            if (errno == EINTR) continue;
            break;
        }
        if (r == 0) break;
        saw_any = 1;
        if (ch == '\n') break;
        if (buf != NULL && n < cap) {
            buf[n] = ch;
        }
        n++;
    }
    if (out_len) *out_len = (uint64_t)(n <= cap ? n : cap);
    return saw_any ? 1 : 0;
}

/* =========================================================================
 * POSIX PTY / TTY / Serial & Network Socket Helpers (`os_layer.{pty,net,process}`)
 * ========================================================================= */

int32_t bm_abi_pty_set_winsize(
    int32_t fd,
    int32_t rows,
    int32_t cols,
    int32_t xpix,
    int32_t ypix
) {
    if (fd < 0) return -EBADF;
    struct winsize ws;
    ws.ws_row = (unsigned short)rows;
    ws.ws_col = (unsigned short)cols;
    ws.ws_xpixel = (unsigned short)xpix;
    ws.ws_ypixel = (unsigned short)ypix;
    if (ioctl(fd, TIOCSWINSZ, &ws) == 0) return 0;
    int e = errno;
    return e > 0 ? -e : -1;
}

int32_t bm_abi_tty_get_pgrp(int32_t fd, const uint8_t *tty_path, size_t tty_len) {
    if (fd >= 0) {
        pid_t pg = tcgetpgrp(fd);
        if (pg > 0) return (int32_t)pg;
    }
    if (tty_path != NULL && tty_len > 0 && tty_len < 256) {
        char ctty[256];
        memcpy(ctty, tty_path, tty_len);
        ctty[tty_len] = '\0';
        int tfd = open(ctty, O_RDONLY | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
        if (tfd >= 0) {
            pid_t pg = tcgetpgrp(tfd);
            close(tfd);
            if (pg > 0) return (int32_t)pg;
        }
    }
    return -1;
}

static int bm_map_serial_baud(int32_t speed, speed_t *out_b) {
    switch (speed) {
        case 50: *out_b = B50; return 0;
        case 75: *out_b = B75; return 0;
        case 110: *out_b = B110; return 0;
        case 134: *out_b = B134; return 0;
        case 150: *out_b = B150; return 0;
        case 200: *out_b = B200; return 0;
        case 300: *out_b = B300; return 0;
        case 600: *out_b = B600; return 0;
        case 1200: *out_b = B1200; return 0;
        case 1800: *out_b = B1800; return 0;
        case 2400: *out_b = B2400; return 0;
        case 4800: *out_b = B4800; return 0;
        case 9600: *out_b = B9600; return 0;
        case 19200: *out_b = B19200; return 0;
        case 38400: *out_b = B38400; return 0;
        case 57600: *out_b = B57600; return 0;
        case 115200: *out_b = B115200; return 0;
        case 230400: *out_b = B230400; return 0;
#ifdef B460800
        case 460800: *out_b = B460800; return 0;
#endif
#ifdef B500000
        case 500000: *out_b = B500000; return 0;
#endif
#ifdef B576000
        case 576000: *out_b = B576000; return 0;
#endif
#ifdef B921600
        case 921600: *out_b = B921600; return 0;
#endif
#ifdef B1000000
        case 1000000: *out_b = B1000000; return 0;
#endif
#ifdef B1152000
        case 1152000: *out_b = B1152000; return 0;
#endif
#ifdef B1500000
        case 1500000: *out_b = B1500000; return 0;
#endif
#ifdef B2000000
        case 2000000: *out_b = B2000000; return 0;
#endif
#ifdef B2500000
        case 2500000: *out_b = B2500000; return 0;
#endif
#ifdef B3000000
        case 3000000: *out_b = B3000000; return 0;
#endif
#ifdef B3500000
        case 3500000: *out_b = B3500000; return 0;
#endif
#ifdef B4000000
        case 4000000: *out_b = B4000000; return 0;
#endif
        default: return -EINVAL;
    }
}

int32_t bm_abi_serial_configure(
    int32_t fd,
    int32_t speed,
    int32_t bytesize,
    int32_t parity,
    int32_t stopbits,
    int32_t flowcontrol
) {
    if (fd < 0) return -EBADF;
    struct termios tio;
    if (tcgetattr(fd, &tio) != 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }
    tio.c_cflag |= (CLOCAL | CREAD);
    tio.c_lflag &= ~(tcflag_t)(ICANON | ECHO | ECHOE | ISIG);
    tio.c_oflag &= ~(tcflag_t)OPOST;
    tio.c_iflag &= ~(tcflag_t)(IGNBRK | BRKINT | PARMRK | ISTRIP | INLCR | IGNCR | ICRNL);

    if (speed >= 0) {
        speed_t b = B9600;
        if (bm_map_serial_baud(speed, &b) != 0) return -EINVAL;
        (void)cfsetispeed(&tio, b);
        (void)cfsetospeed(&tio, b);
    }
    if (bytesize >= 0) {
        tio.c_cflag &= ~(tcflag_t)CSIZE;
        if (bytesize == 7) tio.c_cflag |= CS7;
        else if (bytesize == 8) tio.c_cflag |= CS8;
        else return -EINVAL;
    }
    if (parity >= 0) {
        if (parity == 0) {
            tio.c_cflag &= ~(tcflag_t)(PARENB | PARODD);
        } else if (parity == 1) {
            tio.c_cflag |= PARENB;
            tio.c_cflag &= ~(tcflag_t)PARODD;
        } else if (parity == 2) {
            tio.c_cflag |= (PARENB | PARODD);
        } else {
            return -EINVAL;
        }
    }
    if (stopbits >= 0) {
        if (stopbits == 1) tio.c_cflag &= ~(tcflag_t)CSTOPB;
        else if (stopbits == 2) tio.c_cflag |= CSTOPB;
        else return -EINVAL;
    }
    if (flowcontrol >= 0) {
        if (flowcontrol == 0) {
#ifdef CRTSCTS
            tio.c_cflag &= ~(tcflag_t)CRTSCTS;
#endif
            tio.c_iflag &= ~(tcflag_t)(IXON | IXOFF | IXANY);
        } else if (flowcontrol == 1) {
#ifdef CRTSCTS
            tio.c_cflag |= CRTSCTS;
#endif
            tio.c_iflag &= ~(tcflag_t)(IXON | IXOFF | IXANY);
        } else if (flowcontrol == 2) {
#ifdef CRTSCTS
            tio.c_cflag &= ~(tcflag_t)CRTSCTS;
#endif
            tio.c_iflag |= (IXON | IXOFF);
        } else {
            return -EINVAL;
        }
    }
    if (tcsetattr(fd, TCSANOW, &tio) != 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }
    return 0;
}

/* Packs a `struct sockaddr` into 20 bytes:
 * `[0]` = 4 (IPv4) or 6 (IPv6) or 0 (none)
 * `[1]` = 0
 * `[2..3]` = big-endian port
 * `[4..7]` (IPv4) or `[4..19]` (IPv6) = network-order address bytes.
 */
static void bm_pack_sockaddr(const struct sockaddr *sa, uint8_t *out, size_t cap) {
    if (out == NULL || cap < 20) return;
    memset(out, 0, 20);
    if (sa == NULL) return;
    if (sa->sa_family == AF_INET) {
        const struct sockaddr_in *s4 = (const struct sockaddr_in *)sa;
        uint16_t p = ntohs(s4->sin_port);
        out[0] = 4;
        out[2] = (uint8_t)((p >> 8) & 0xFF);
        out[3] = (uint8_t)(p & 0xFF);
        memcpy(out + 4, &s4->sin_addr, 4);
    } else if (sa->sa_family == AF_INET6) {
        const struct sockaddr_in6 *s6 = (const struct sockaddr_in6 *)sa;
        uint16_t p = ntohs(s6->sin6_port);
        out[0] = 6;
        out[2] = (uint8_t)((p >> 8) & 0xFF);
        out[3] = (uint8_t)(p & 0xFF);
        memcpy(out + 4, &s6->sin6_addr, 16);
    }
}

static void bm_fill_local_addr(int fd, uint8_t *out_local, size_t cap) {
    if (out_local == NULL || cap < 20) return;
    memset(out_local, 0, 20);
    struct sockaddr_storage ss;
    socklen_t slen = (socklen_t)sizeof(ss);
    if (fd >= 0 && getsockname(fd, (struct sockaddr *)&ss, &slen) == 0) {
        bm_pack_sockaddr((const struct sockaddr *)&ss, out_local, cap);
    }
}

static void bm_fill_peer_addr(int fd, const struct sockaddr *fallback, uint8_t *out_remote, size_t cap) {
    if (out_remote == NULL || cap < 20) return;
    memset(out_remote, 0, 20);
    struct sockaddr_storage ss;
    socklen_t slen = (socklen_t)sizeof(ss);
    if (fd >= 0 && getpeername(fd, (struct sockaddr *)&ss, &slen) == 0) {
        bm_pack_sockaddr((const struct sockaddr *)&ss, out_remote, cap);
    } else if (fallback != NULL) {
        bm_pack_sockaddr(fallback, out_remote, cap);
    }
}

int32_t bm_abi_net_resolve_service(const uint8_t *serv, size_t serv_len, int32_t is_udp) {
    if (serv == NULL || serv_len == 0 || serv_len >= 128) return -EINVAL;
    char cserv[128];
    memcpy(cserv, serv, serv_len);
    cserv[serv_len] = '\0';

    int all_digits = 1;
    uint32_t acc = 0;
    for (size_t i = 0; i < serv_len; i++) {
        if (serv[i] < '0' || serv[i] > '9') { all_digits = 0; break; }
        acc = acc * 10u + (uint32_t)(serv[i] - '0');
        if (acc > 65535u) return -EINVAL;
    }
    if (all_digits) return (int32_t)acc;

    struct addrinfo hints;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = is_udp ? SOCK_DGRAM : SOCK_STREAM;
    struct addrinfo *res = NULL;
    if (getaddrinfo(NULL, cserv, &hints, &res) == 0 && res != NULL) {
        int32_t port = -EINVAL;
        if (res->ai_family == AF_INET) {
            port = (int32_t)ntohs(((const struct sockaddr_in *)res->ai_addr)->sin_port);
        } else if (res->ai_family == AF_INET6) {
            port = (int32_t)ntohs(((const struct sockaddr_in6 *)res->ai_addr)->sin6_port);
        }
        freeaddrinfo(res);
        return port;
    }
    if (res != NULL) freeaddrinfo(res);
    return -EINVAL;
}

int32_t bm_abi_net_lookup_host(
    const uint8_t *host,
    size_t host_len,
    int32_t family_hint,
    int32_t numeric_only,
    uint8_t *out_buf,
    size_t out_cap,
    int32_t *out_count
) {
    if (out_count) *out_count = 0;
    if (host == NULL || host_len == 0 || host_len >= 512 || out_buf == NULL || out_cap < 20) {
        return -EINVAL;
    }
    char chost[512];
    memcpy(chost, host, host_len);
    chost[host_len] = '\0';

    struct addrinfo hints;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = (family_hint == 4) ? AF_INET : (family_hint == 6 ? AF_INET6 : AF_UNSPEC);
    hints.ai_socktype = SOCK_STREAM;
    if (numeric_only) hints.ai_flags |= AI_NUMERICHOST;

    struct addrinfo *res = NULL;
    int grc = getaddrinfo(chost, NULL, &hints, &res);
    if (grc != 0 || res == NULL) {
        if (res) freeaddrinfo(res);
        return -ENOENT;
    }
    size_t max_recs = out_cap / 20;
    size_t count = 0;
    for (struct addrinfo *ai = res; ai != NULL && count < max_recs; ai = ai->ai_next) {
        if (ai->ai_family != AF_INET && ai->ai_family != AF_INET6) continue;
        uint8_t tmp[20];
        bm_pack_sockaddr(ai->ai_addr, tmp, sizeof(tmp));
        if (count > 0 && memcmp(out_buf + (count - 1) * 20, tmp, 20) == 0) continue;
        memcpy(out_buf + count * 20, tmp, 20);
        count++;
    }
    freeaddrinfo(res);
    if (out_count) *out_count = (int32_t)count;
    return count > 0 ? 0 : -ENOENT;
}

int32_t bm_abi_net_tcp_listen(
    const uint8_t *host,
    size_t host_len,
    int32_t port,
    int32_t family_hint,
    int32_t is_udp,
    int32_t backlog,
    int32_t reuse_addr,
    int32_t *out_fd,
    uint8_t *out_local,
    size_t out_local_cap
) {
    if (out_fd) *out_fd = -1;
    if (port < 0 || port > 65535 || host_len >= 512) return -EINVAL;

    char chost[512];
    const char *node = NULL;
    if (host != NULL && host_len > 0) {
        memcpy(chost, host, host_len);
        chost[host_len] = '\0';
        node = chost;
    }
    char cport[16];
    snprintf(cport, sizeof(cport), "%d", (int)port);

    struct addrinfo hints;
    memset(&hints, 0, sizeof(hints));
    if (family_hint == 6) hints.ai_family = AF_INET6;
    else if (family_hint == 4 || node == NULL) hints.ai_family = AF_INET;
    else hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = is_udp ? SOCK_DGRAM : SOCK_STREAM;
    if (node == NULL) hints.ai_flags |= AI_PASSIVE;

    struct addrinfo *res = NULL;
    int grc = getaddrinfo(node, cport, &hints, &res);
    if (grc != 0 || res == NULL) {
        if (res) freeaddrinfo(res);
        return -EADDRNOTAVAIL;
    }

    int last_err = EADDRNOTAVAIL;
    int fd = -1;
    for (struct addrinfo *ai = res; ai != NULL; ai = ai->ai_next) {
        fd = socket(ai->ai_family, ai->ai_socktype | SOCK_NONBLOCK | SOCK_CLOEXEC, ai->ai_protocol);
        if (fd < 0) {
            last_err = errno;
            continue;
        }
        if (reuse_addr) {
            int one = 1;
            (void)setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, (socklen_t)sizeof(one));
        }
        if (bind(fd, ai->ai_addr, ai->ai_addrlen) != 0) {
            last_err = errno;
            close(fd);
            fd = -1;
            continue;
        }
        if (!is_udp) {
            int bl = (backlog > 0) ? (int)backlog : 128;
            if (listen(fd, bl) != 0) {
                last_err = errno;
                close(fd);
                fd = -1;
                continue;
            }
        }
        break;
    }
    freeaddrinfo(res);
    if (fd < 0) {
        return last_err > 0 ? -last_err : -1;
    }
    if (out_fd) *out_fd = (int32_t)fd;
    bm_fill_local_addr(fd, out_local, out_local_cap);
    return 0;
}

int32_t bm_abi_net_tcp_connect(
    const uint8_t *host,
    size_t host_len,
    int32_t port,
    int32_t family_hint,
    int32_t is_udp,
    int32_t nowait,
    const uint8_t *local_host,
    size_t local_host_len,
    int32_t local_port,
    int32_t *out_fd,
    int32_t *out_in_progress,
    uint8_t *out_local,
    size_t out_local_cap,
    uint8_t *out_remote,
    size_t out_remote_cap
) {
    if (out_fd) *out_fd = -1;
    if (out_in_progress) *out_in_progress = 0;
    if (host == NULL || host_len == 0 || host_len >= 512 || port < 0 || port > 65535) {
        return -EINVAL;
    }
    char chost[512];
    memcpy(chost, host, host_len);
    chost[host_len] = '\0';
    char cport[16];
    snprintf(cport, sizeof(cport), "%d", (int)port);

    struct addrinfo hints;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = (family_hint == 4) ? AF_INET : (family_hint == 6 ? AF_INET6 : AF_UNSPEC);
    hints.ai_socktype = is_udp ? SOCK_DGRAM : SOCK_STREAM;

    struct addrinfo *res = NULL;
    int grc = getaddrinfo(chost, cport, &hints, &res);
    if (grc != 0 || res == NULL) {
        if (res) freeaddrinfo(res);
        return -EHOSTUNREACH;
    }

    int last_err = ECONNREFUSED;
    int fd = -1;
    int in_prog = 0;
    struct sockaddr_storage peer_copy;
    memset(&peer_copy, 0, sizeof(peer_copy));
    int has_peer_copy = 0;

    for (struct addrinfo *ai = res; ai != NULL; ai = ai->ai_next) {
        int stype = ai->ai_socktype | SOCK_CLOEXEC | (nowait ? SOCK_NONBLOCK : 0);
        fd = socket(ai->ai_family, stype, ai->ai_protocol);
        if (fd < 0) {
            last_err = errno;
            continue;
        }
        if ((local_host != NULL && local_host_len > 0 && local_host_len < 512) || local_port > 0) {
            char lhost[512];
            const char *lnode = NULL;
            if (local_host != NULL && local_host_len > 0 && local_host_len < 512) {
                memcpy(lhost, local_host, local_host_len);
                lhost[local_host_len] = '\0';
                lnode = lhost;
            }
            char lport[16];
            snprintf(lport, sizeof(lport), "%d", local_port > 0 ? (int)local_port : 0);
            struct addrinfo lhints;
            memset(&lhints, 0, sizeof(lhints));
            lhints.ai_family = ai->ai_family;
            lhints.ai_socktype = ai->ai_socktype;
            if (lnode == NULL) lhints.ai_flags |= AI_PASSIVE;
            struct addrinfo *lres = NULL;
            if (getaddrinfo(lnode, lport, &lhints, &lres) == 0 && lres != NULL) {
                int one = 1;
                (void)setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, (socklen_t)sizeof(one));
                (void)bind(fd, lres->ai_addr, lres->ai_addrlen);
            }
            if (lres) freeaddrinfo(lres);
        }
        if (ai->ai_addrlen <= sizeof(peer_copy)) {
            memcpy(&peer_copy, ai->ai_addr, ai->ai_addrlen);
            has_peer_copy = 1;
        }
        if (connect(fd, ai->ai_addr, ai->ai_addrlen) == 0) {
            if (!nowait) {
                int fl = fcntl(fd, F_GETFL, 0);
                if (fl >= 0) (void)fcntl(fd, F_SETFL, fl | O_NONBLOCK);
            }
            in_prog = 0;
            break;
        }
        if (nowait && (errno == EINPROGRESS || errno == EALREADY)) {
            in_prog = 1;
            break;
        }
        last_err = errno;
        close(fd);
        fd = -1;
    }
    freeaddrinfo(res);
    if (fd < 0) {
        return last_err > 0 ? -last_err : -1;
    }
    if (out_fd) *out_fd = (int32_t)fd;
    if (out_in_progress) *out_in_progress = (int32_t)in_prog;
    bm_fill_local_addr(fd, out_local, out_local_cap);
    bm_fill_peer_addr(fd, has_peer_copy ? (const struct sockaddr *)&peer_copy : NULL, out_remote, out_remote_cap);
    return 0;
}

int32_t bm_abi_net_connect_finish(
    int32_t fd,
    int32_t timeout_ms,
    uint8_t *out_local,
    size_t out_local_cap,
    uint8_t *out_remote,
    size_t out_remote_cap
) {
    if (fd < 0) return -EBADF;
    struct pollfd pfd;
    pfd.fd = fd;
    pfd.events = POLLOUT;
    pfd.revents = 0;
    int pr = poll(&pfd, 1, timeout_ms);
    if (pr < 0) {
        if (errno == EINTR) return 0;
        int e = errno;
        return e > 0 ? -e : -1;
    }
    if (pr == 0) return 0;
    if ((pfd.revents & (POLLOUT | POLLERR | POLLHUP | POLLNVAL)) != 0) {
        int so_err = 0;
        socklen_t slen = (socklen_t)sizeof(so_err);
        if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &so_err, &slen) != 0) {
            int e = errno;
            return e > 0 ? -e : -1;
        }
        if (so_err != 0) {
            if (so_err == EINPROGRESS || so_err == EALREADY) return 0;
            return -so_err;
        }
        bm_fill_local_addr(fd, out_local, out_local_cap);
        bm_fill_peer_addr(fd, NULL, out_remote, out_remote_cap);
        return 1;
    }
    return 0;
}

int32_t bm_abi_net_tcp_accept(
    int32_t server_fd,
    int32_t timeout_ms,
    int32_t *out_cfd,
    uint8_t *out_local,
    size_t out_local_cap,
    uint8_t *out_remote,
    size_t out_remote_cap
) {
    if (out_cfd) *out_cfd = -1;
    if (server_fd < 0) return -EBADF;
    if (timeout_ms > 0) {
        struct pollfd pfd = { .fd = server_fd, .events = POLLIN, .revents = 0 };
        int pr = poll(&pfd, 1, timeout_ms);
        if (pr <= 0) return 0;
    }
    struct sockaddr_storage peer;
    socklen_t plen = (socklen_t)sizeof(peer);
    int cfd = accept4(server_fd, (struct sockaddr *)&peer, &plen, SOCK_NONBLOCK | SOCK_CLOEXEC);
    if (cfd < 0) {
        if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) return 0;
        int e = errno;
        return e > 0 ? -e : -1;
    }
    if (out_cfd) *out_cfd = (int32_t)cfd;
    bm_fill_local_addr(cfd, out_local, out_local_cap);
    bm_pack_sockaddr((const struct sockaddr *)&peer, out_remote, out_remote_cap);
    return 1;
}

int32_t bm_abi_net_udp_recvfrom(
    int32_t fd,
    int32_t timeout_ms,
    uint8_t *out_buf,
    size_t out_cap,
    uint8_t *out_remote,
    size_t out_remote_cap
) {
    if (fd < 0 || out_buf == NULL || out_cap == 0) return -EINVAL;
    if (timeout_ms > 0) {
        struct pollfd pfd = { .fd = fd, .events = POLLIN, .revents = 0 };
        int pr = poll(&pfd, 1, timeout_ms);
        if (pr <= 0) return 0;
    }
    struct sockaddr_storage peer;
    socklen_t plen = (socklen_t)sizeof(peer);
    memset(&peer, 0, sizeof(peer));
    ssize_t n = recvfrom(fd, out_buf, out_cap, 0, (struct sockaddr *)&peer, &plen);
    if (n < 0) {
        if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) return 0;
        int e = errno;
        return e > 0 ? -e : -1;
    }
    if (out_remote != NULL && out_remote_cap >= 20) {
        memset(out_remote, 0, 20);
        if (plen > 0) {
            bm_pack_sockaddr((const struct sockaddr *)&peer, out_remote, out_remote_cap);
        }
    }
    return (int32_t)n;
}

int32_t bm_abi_net_udp_sendto(
    int32_t fd,
    const uint8_t *data,
    size_t data_len,
    const uint8_t *remote,
    size_t remote_len
) {
    if (fd < 0 || remote == NULL || remote_len < 20) return -EINVAL;
    uint16_t port = (uint16_t)(((uint16_t)remote[2] << 8) | (uint16_t)remote[3]);
    ssize_t n = -1;
    if (remote[0] == 4) {
        struct sockaddr_in s4;
        memset(&s4, 0, sizeof(s4));
        s4.sin_family = AF_INET;
        s4.sin_port = htons(port);
        memcpy(&s4.sin_addr, remote + 4, 4);
        n = sendto(fd, data, data_len, 0, (const struct sockaddr *)&s4, (socklen_t)sizeof(s4));
    } else if (remote[0] == 6) {
        struct sockaddr_in6 s6;
        memset(&s6, 0, sizeof(s6));
        s6.sin6_family = AF_INET6;
        s6.sin6_port = htons(port);
        memcpy(&s6.sin6_addr, remote + 4, 16);
        n = sendto(fd, data, data_len, 0, (const struct sockaddr *)&s6, (socklen_t)sizeof(s6));
    } else {
        return -EAFNOSUPPORT;
    }
    if (n < 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }
    return (int32_t)n;
}

int32_t bm_abi_net_unix_listen(
    const uint8_t *path,
    size_t path_len,
    int32_t is_dgram,
    int32_t backlog,
    int32_t *out_fd
) {
    if (out_fd) *out_fd = -1;
    struct sockaddr_un sun;
    memset(&sun, 0, sizeof(sun));
    if (path == NULL || path_len == 0 || path_len >= sizeof(sun.sun_path)) {
        return -ENAMETOOLONG;
    }
    sun.sun_family = AF_UNIX;
    memcpy(sun.sun_path, path, path_len);
    sun.sun_path[path_len] = '\0';

    int stype = (is_dgram ? SOCK_DGRAM : SOCK_STREAM) | SOCK_NONBLOCK | SOCK_CLOEXEC;
    int fd = socket(AF_UNIX, stype, 0);
    if (fd < 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }
    if (bind(fd, (const struct sockaddr *)&sun, (socklen_t)sizeof(sun)) != 0) {
        int e = errno;
        close(fd);
        return e > 0 ? -e : -1;
    }
    if (!is_dgram) {
        int bl = (backlog > 0) ? (int)backlog : 128;
        if (listen(fd, bl) != 0) {
            int e = errno;
            close(fd);
            return e > 0 ? -e : -1;
        }
    }
    if (out_fd) *out_fd = (int32_t)fd;
    return 0;
}

int32_t bm_abi_net_unix_connect(
    const uint8_t *path,
    size_t path_len,
    int32_t is_dgram,
    int32_t *out_fd
) {
    if (out_fd) *out_fd = -1;
    struct sockaddr_un sun;
    memset(&sun, 0, sizeof(sun));
    if (path == NULL || path_len == 0 || path_len >= sizeof(sun.sun_path)) {
        return -ENAMETOOLONG;
    }
    sun.sun_family = AF_UNIX;
    memcpy(sun.sun_path, path, path_len);
    sun.sun_path[path_len] = '\0';

    int stype = (is_dgram ? SOCK_DGRAM : SOCK_STREAM) | SOCK_NONBLOCK | SOCK_CLOEXEC;
    int fd = socket(AF_UNIX, stype, 0);
    if (fd < 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }
    if (connect(fd, (const struct sockaddr *)&sun, (socklen_t)sizeof(sun)) != 0) {
        int e = errno;
        close(fd);
        return e > 0 ? -e : -1;
    }
    if (out_fd) *out_fd = (int32_t)fd;
    return 0;
}

int32_t bm_abi_net_unix_accept(
    int32_t server_fd,
    int32_t timeout_ms,
    int32_t *out_cfd
) {
    if (out_cfd) *out_cfd = -1;
    if (server_fd < 0) return -EBADF;
    if (timeout_ms > 0) {
        struct pollfd pfd = { .fd = server_fd, .events = POLLIN, .revents = 0 };
        int pr = poll(&pfd, 1, timeout_ms);
        if (pr <= 0) return 0;
    }
    struct sockaddr_un peer;
    socklen_t plen = (socklen_t)sizeof(peer);
    int cfd = accept4(server_fd, (struct sockaddr *)&peer, &plen, SOCK_NONBLOCK | SOCK_CLOEXEC);
    if (cfd < 0) {
        if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) return 0;
        int e = errno;
        return e > 0 ? -e : -1;
    }
    if (out_cfd) *out_cfd = (int32_t)cfd;
    return 1;
}

int32_t bm_abi_net_shutdown_wr(int32_t fd) {
    if (fd < 0) return -EBADF;
    if (shutdown(fd, SHUT_WR) == 0) return 0;
    int e = errno;
    return e > 0 ? -e : -1;
}

int32_t bm_abi_net_set_opt(int32_t fd, int32_t opt_code, int32_t val) {
    if (fd < 0) return -EBADF;
    int level = SOL_SOCKET;
    int optname = 0;
    switch (opt_code) {
        case 1: level = SOL_SOCKET; optname = SO_KEEPALIVE; break;
        case 2: level = SOL_SOCKET; optname = SO_REUSEADDR; break;
        case 3: level = SOL_SOCKET; optname = SO_BROADCAST; break;
        case 4: level = IPPROTO_TCP; optname = TCP_NODELAY; break;
        case 5: level = SOL_SOCKET; optname = SO_OOBINLINE; break;
        case 6: level = SOL_SOCKET; optname = SO_DONTROUTE; break;
        default: return -ENOPROTOOPT;
    }
    int v = val ? 1 : 0;
    if (setsockopt(fd, level, optname, &v, (socklen_t)sizeof(v)) == 0) return 0;
    int e = errno;
    return e > 0 ? -e : -1;
}

int32_t bm_abi_net_bind_to_device(int32_t fd, const uint8_t *ifname, size_t ifname_len) {
    if (fd < 0) return -EBADF;
#ifdef SO_BINDTODEVICE
    char cif[IFNAMSIZ];
    if (ifname_len >= sizeof(cif)) return -EINVAL;
    memset(cif, 0, sizeof(cif));
    if (ifname != NULL && ifname_len > 0) memcpy(cif, ifname, ifname_len);
    if (setsockopt(fd, SOL_SOCKET, SO_BINDTODEVICE, cif, (socklen_t)(ifname_len > 0 ? ifname_len + 1 : 0)) == 0) {
        return 0;
    }
    int e = errno;
    return e > 0 ? -e : -1;
#else
    (void)ifname;
    (void)ifname_len;
    return -ENOPROTOOPT;
#endif
}

/* Packs interface entries into 68-byte records:
 * `0..15`: name (16 bytes), `16`: name_len, `17`: family (4 or 6), `18..19`: pad,
 * `20..35`: addr (4 or 16 bytes), `36..51`: bcast (4 or 16 bytes), `52..67`: mask (4 or 16 bytes).
 */
int32_t bm_abi_net_get_ifaces(
    int32_t family_hint,
    uint8_t *out_buf,
    size_t out_cap,
    int32_t *out_count
) {
    if (out_count) *out_count = 0;
    if (out_buf == NULL || out_cap < 68) return -EINVAL;
    size_t max_recs = out_cap / 68;
    size_t count = 0;
    struct ifaddrs *ifap = NULL;
    if (getifaddrs(&ifap) == 0 && ifap != NULL) {
        for (struct ifaddrs *ifa = ifap; ifa != NULL && count < max_recs; ifa = ifa->ifa_next) {
            if (ifa->ifa_addr == NULL || ifa->ifa_name == NULL) continue;
            int fam = ifa->ifa_addr->sa_family;
            if (fam != AF_INET && fam != AF_INET6) continue;
            if (family_hint == 4 && fam != AF_INET) continue;
            if (family_hint == 6 && fam != AF_INET6) continue;

            uint8_t *rec = out_buf + count * 68;
            memset(rec, 0, 68);
            size_t nlen = strlen(ifa->ifa_name);
            if (nlen > 16) nlen = 16;
            memcpy(rec, ifa->ifa_name, nlen);
            rec[16] = (uint8_t)nlen;
            rec[17] = (uint8_t)(fam == AF_INET ? 4 : 6);

            if (fam == AF_INET) {
                const struct sockaddr_in *a4 = (const struct sockaddr_in *)ifa->ifa_addr;
                memcpy(rec + 20, &a4->sin_addr, 4);
                if (ifa->ifa_netmask != NULL && ifa->ifa_netmask->sa_family == AF_INET) {
                    const struct sockaddr_in *m4 = (const struct sockaddr_in *)ifa->ifa_netmask;
                    memcpy(rec + 52, &m4->sin_addr, 4);
                } else {
                    rec[52] = 255;
                }
                if ((ifa->ifa_flags & IFF_BROADCAST) != 0 && ifa->ifa_broadaddr != NULL &&
                    ifa->ifa_broadaddr->sa_family == AF_INET) {
                    const struct sockaddr_in *b4 = (const struct sockaddr_in *)ifa->ifa_broadaddr;
                    memcpy(rec + 36, &b4->sin_addr, 4);
                } else if ((ifa->ifa_flags & IFF_POINTOPOINT) != 0 && ifa->ifa_dstaddr != NULL &&
                           ifa->ifa_dstaddr->sa_family == AF_INET) {
                    const struct sockaddr_in *d4 = (const struct sockaddr_in *)ifa->ifa_dstaddr;
                    memcpy(rec + 36, &d4->sin_addr, 4);
                } else {
                    for (int k = 0; k < 4; k++) {
                        rec[36 + k] = (uint8_t)((rec[20 + k] & rec[52 + k]) | (~rec[52 + k]));
                    }
                }
            } else {
                const struct sockaddr_in6 *a6 = (const struct sockaddr_in6 *)ifa->ifa_addr;
                memcpy(rec + 20, &a6->sin6_addr, 16);
                if (ifa->ifa_netmask != NULL && ifa->ifa_netmask->sa_family == AF_INET6) {
                    const struct sockaddr_in6 *m6 = (const struct sockaddr_in6 *)ifa->ifa_netmask;
                    memcpy(rec + 52, &m6->sin6_addr, 16);
                } else {
                    memset(rec + 52, 0xFF, 16);
                }
                for (int k = 0; k < 16; k++) {
                    rec[36 + k] = (uint8_t)((rec[20 + k] & rec[52 + k]) | (~rec[52 + k]));
                }
            }
            count++;
        }
        freeifaddrs(ifap);
    }
    if (count == 0 && (family_hint == 0 || family_hint == 4) && max_recs >= 1) {
        uint8_t *rec = out_buf;
        memset(rec, 0, 68);
        rec[0] = 'l'; rec[1] = 'o';
        rec[16] = 2;
        rec[17] = 4;
        rec[20] = 127; rec[21] = 0; rec[22] = 0; rec[23] = 1;
        rec[36] = 127; rec[37] = 255; rec[38] = 255; rec[39] = 255;
        rec[52] = 255; rec[53] = 0; rec[54] = 0; rec[55] = 0;
        count = 1;
    }
    if (out_count) *out_count = (int32_t)count;
    return 0;
}

/* Packs `network-interface-info` into 24 bytes:
 * `0..3`: IPv4 addr, `4..7`: IPv4 bcast/dst, `8..11`: IPv4 netmask,
 * `12..13`: big-endian `hw_family` (`uint16_t`), `14..19`: 6-byte MAC/hwaddr,
 * `20..23`: big-endian `iff_flags` (`uint32_t`).
 * Returns `1` if interface exists, `0` if not found, `-EINVAL` if name >= IFNAMSIZ.
 */
int32_t bm_abi_net_iface_info(
    const uint8_t *ifname,
    size_t ifname_len,
    uint8_t *out_info,
    size_t out_cap
) {
    if (out_info == NULL || out_cap < 24) return -EINVAL;
    memset(out_info, 0, 24);
    if (ifname == NULL || ifname_len >= IFNAMSIZ) return -EINVAL;
    if (ifname_len == 0) return 0;

    int s = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (s < 0) return 0;

    struct ifreq ifr;
    memset(&ifr, 0, sizeof(ifr));
    memcpy(ifr.ifr_name, ifname, ifname_len);
    ifr.ifr_name[ifname_len] = '\0';

    if (ioctl(s, SIOCGIFFLAGS, &ifr) != 0) {
        close(s);
        return 0;
    }
    uint32_t flags = (uint32_t)(uint16_t)ifr.ifr_flags;
    out_info[20] = (uint8_t)((flags >> 24) & 0xFF);
    out_info[21] = (uint8_t)((flags >> 16) & 0xFF);
    out_info[22] = (uint8_t)((flags >> 8) & 0xFF);
    out_info[23] = (uint8_t)(flags & 0xFF);

    memset(&ifr, 0, sizeof(ifr));
    memcpy(ifr.ifr_name, ifname, ifname_len);
    if (ioctl(s, SIOCGIFADDR, &ifr) == 0 && ifr.ifr_addr.sa_family == AF_INET) {
        const struct sockaddr_in *a4 = (const struct sockaddr_in *)&ifr.ifr_addr;
        memcpy(out_info + 0, &a4->sin_addr, 4);
    }

    memset(&ifr, 0, sizeof(ifr));
    memcpy(ifr.ifr_name, ifname, ifname_len);
    int bcast_cmd = (flags & IFF_POINTOPOINT) ? SIOCGIFDSTADDR : SIOCGIFBRDADDR;
    if (ioctl(s, bcast_cmd, &ifr) == 0 && ifr.ifr_broadaddr.sa_family == AF_INET) {
        const struct sockaddr_in *b4 = (const struct sockaddr_in *)&ifr.ifr_broadaddr;
        memcpy(out_info + 4, &b4->sin_addr, 4);
    }

    memset(&ifr, 0, sizeof(ifr));
    memcpy(ifr.ifr_name, ifname, ifname_len);
    if (ioctl(s, SIOCGIFNETMASK, &ifr) == 0 && ifr.ifr_netmask.sa_family == AF_INET) {
        const struct sockaddr_in *m4 = (const struct sockaddr_in *)&ifr.ifr_netmask;
        memcpy(out_info + 8, &m4->sin_addr, 4);
    }

#ifdef SIOCGIFHWADDR
    memset(&ifr, 0, sizeof(ifr));
    memcpy(ifr.ifr_name, ifname, ifname_len);
    if (ioctl(s, SIOCGIFHWADDR, &ifr) == 0) {
        uint16_t hwf = (uint16_t)ifr.ifr_hwaddr.sa_family;
        out_info[12] = (uint8_t)((hwf >> 8) & 0xFF);
        out_info[13] = (uint8_t)(hwf & 0xFF);
        memcpy(out_info + 14, ifr.ifr_hwaddr.sa_data, 6);
    }
#endif

    close(s);
    return 1;
}

/* =========================================================================
 * Stackful Cooperative Lisp Thread Coroutines (`thread.c` continuations)
 * ========================================================================= */

#define BM_MAX_COOP_SLOTS  16
#define BM_COOP_STACK_SIZE (2 * 1024 * 1024)

typedef struct {
    void *fiber_sp;
    void *caller_sp;
    uintptr_t outer_sp;
    uint8_t *stack_mem;
    int active;
} BmCoopSlot;

static _Thread_local BmCoopSlot bm_coop_slots[BM_MAX_COOP_SLOTS];

__attribute__((noinline))
void bm_abi_coop_mark_outer_sp(uint32_t slot) {
    if (slot >= BM_MAX_COOP_SLOTS) return;
    bm_coop_slots[slot].outer_sp = (uintptr_t)__builtin_dwarf_cfa();
}

__attribute__((noinline))
void bm_abi_coop_fence(int32_t v) {
    __asm__ __volatile__ ("" : : "r"(v) : "memory");
}

#if defined(__x86_64__) && !defined(_WIN32)

__attribute__((noinline, used))
void *bm_abi_coop_setup_child(uint32_t slot, void *parent_saved_sp) {
    BmCoopSlot *c = &bm_coop_slots[slot];
    if (!c->stack_mem) {
        c->stack_mem = (uint8_t *)malloc(BM_COOP_STACK_SIZE);
        if (!c->stack_mem) abort();
    }
    c->caller_sp = parent_saved_sp;
    c->active = 1;

    uintptr_t p_saved = (uintptr_t)parent_saved_sp;
    uintptr_t outer = c->outer_sp;
    uintptr_t copy_len = (outer > p_saved) ? (outer - p_saved) : 128;
    if (copy_len > 4096) copy_len = 4096;

    uintptr_t raw_top = ((uintptr_t)c->stack_mem + BM_COOP_STACK_SIZE - 128) & ~(uintptr_t)15;
    uintptr_t dst_end = raw_top - ((raw_top - outer) & (uintptr_t)15);
    uintptr_t dst_saved = dst_end - copy_len;

    memcpy((void *)dst_saved, (const void *)p_saved, copy_len);

    /* Relocate saved %rbp (regs[5]) if it pointed inside spawn_on_coop_stack's frame */
    uintptr_t *regs = (uintptr_t *)dst_saved;
    if (regs[5] >= p_saved + 48 && regs[5] <= outer) {
        regs[5] = regs[5] - p_saved + dst_saved;
    }
    return (void *)dst_saved;
}

extern int32_t bm_abi_coop_swap_asm(void **from_sp, void **to_sp);
extern int32_t bm_abi_coop_fork_stack(uint32_t slot);

__asm__(
    ".text\n"
    ".globl bm_abi_coop_swap_asm\n"
    ".type bm_abi_coop_swap_asm, @function\n"
    "bm_abi_coop_swap_asm:\n"
    "    pushq %rbp\n"
    "    pushq %rbx\n"
    "    pushq %r12\n"
    "    pushq %r13\n"
    "    pushq %r14\n"
    "    pushq %r15\n"
    "    movq %rsp, (%rdi)\n"
    "    movq (%rsi), %rsp\n"
    "    popq %r15\n"
    "    popq %r14\n"
    "    popq %r13\n"
    "    popq %r12\n"
    "    popq %rbx\n"
    "    popq %rbp\n"
    "    xorl %eax, %eax\n"
    "    ret\n"
    ".size bm_abi_coop_swap_asm, .-bm_abi_coop_swap_asm\n"
    "\n"
    ".globl bm_abi_coop_fork_stack\n"
    ".type bm_abi_coop_fork_stack, @function\n"
    "bm_abi_coop_fork_stack:\n"
    "    pushq %rbp\n"
    "    pushq %rbx\n"
    "    pushq %r12\n"
    "    pushq %r13\n"
    "    pushq %r14\n"
    "    pushq %r15\n"
    "    movq %rsp, %rsi\n"
    "    subq $8, %rsp\n"
    "    call bm_abi_coop_setup_child\n"
    "    addq $8, %rsp\n"
    "    movq %rax, %rsp\n"
    "    popq %r15\n"
    "    popq %r14\n"
    "    popq %r13\n"
    "    popq %r12\n"
    "    popq %rbx\n"
    "    popq %rbp\n"
    "    movl $1, %eax\n"
    "    ret\n"
    ".size bm_abi_coop_fork_stack, .-bm_abi_coop_fork_stack\n"
);

__attribute__((noinline))
void bm_abi_coop_yield(uint32_t slot) {
    if (slot >= BM_MAX_COOP_SLOTS) return;
    BmCoopSlot *c = &bm_coop_slots[slot];
    (void)bm_abi_coop_swap_asm(&c->fiber_sp, &c->caller_sp);
}

__attribute__((noinline))
int32_t bm_abi_coop_resume(uint32_t slot) {
    if (slot >= BM_MAX_COOP_SLOTS) return 0;
    BmCoopSlot *c = &bm_coop_slots[slot];
    if (!c->active) return 0;
    (void)bm_abi_coop_swap_asm(&c->caller_sp, &c->fiber_sp);
    return c->active;
}

__attribute__((noinline))
void bm_abi_coop_exit(uint32_t slot) {
    if (slot >= BM_MAX_COOP_SLOTS) abort();
    BmCoopSlot *c = &bm_coop_slots[slot];
    c->active = 0;
    (void)bm_abi_coop_swap_asm(&c->fiber_sp, &c->caller_sp);
}

#else

int32_t bm_abi_coop_fork_stack(uint32_t slot) { (void)slot; return 1; }
void bm_abi_coop_yield(uint32_t slot) { (void)slot; }
int32_t bm_abi_coop_resume(uint32_t slot) { (void)slot; return 0; }
void bm_abi_coop_exit(uint32_t slot) { (void)slot; }

#endif

int32_t bm_abi_malloc_trim(uint64_t pad) {
#ifdef __GLIBC__
    return (int32_t)malloc_trim((size_t)pad);
#else
    (void)pad;
    return 0;
#endif
}

int32_t bm_abi_write_file_slices(
    const uint8_t *path_bytes,
    size_t path_len,
    const uint8_t *head,
    size_t head_len,
    const uint8_t *tail,
    size_t tail_len
) {
    char stack_path[1024];
    char *cpath = stack_path;
    if (path_len + 1 > sizeof(stack_path)) {
        cpath = (char *)malloc(path_len + 1);
        if (!cpath) return -ENOMEM;
    }
    memcpy(cpath, path_bytes, path_len);
    cpath[path_len] = '\0';

    int fd = open(cpath, O_WRONLY | O_CREAT | O_CLOEXEC, 0666);
    if (cpath != stack_path) free(cpath);
    if (fd < 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }

    size_t off = 0;
    while (off < head_len) {
        ssize_t w = write(fd, head + off, head_len - off);
        if (w > 0) { off += (size_t)w; continue; }
        if (w < 0 && errno == EINTR) continue;
        int e = errno;
        close(fd);
        return e > 0 ? -e : -1;
    }
    off = 0;
    while (off < tail_len) {
        ssize_t w = write(fd, tail + off, tail_len - off);
        if (w > 0) { off += (size_t)w; continue; }
        if (w < 0 && errno == EINTR) continue;
        int e = errno;
        close(fd);
        return e > 0 ? -e : -1;
    }
    if (ftruncate(fd, (off_t)(head_len + tail_len)) != 0) {
        int e = errno;
        if (e != EINVAL && e != EROFS) {
            close(fd);
            return e > 0 ? -e : -1;
        }
    }
    if (close(fd) != 0) {
        int e = errno;
        return e > 0 ? -e : -1;
    }
    return 0;
}

/* Zero-copy regular-file reader directly into caller-owned buffer `dst[0..dst_cap]`.
 * Returns:
 *   >= 0 : exact bytes read (`*out_size` = st_size, `*out_mtime_ns` = mtime ns)
 *   -2   : regular file larger than `dst_cap` (`*out_size` set to required size)
 *   -1   : non-regular, empty, or error (caller falls back to full `std.sys.Fs` path) */
int64_t bm_abi_read_file_into(
    const uint8_t *path_bytes,
    size_t path_len,
    uint8_t *dst,
    size_t dst_cap,
    int64_t *out_size,
    int64_t *out_mtime_ns
) {
    char stack_path[1024];
    char *cpath = stack_path;
    if (path_len + 1 > sizeof(stack_path)) {
        cpath = (char *)malloc(path_len + 1);
        if (!cpath) return -1;
    }
    memcpy(cpath, path_bytes, path_len);
    cpath[path_len] = '\0';

    int fd = open(cpath, O_RDONLY | O_CLOEXEC);
    if (cpath != stack_path) free(cpath);
    if (fd < 0) return -1;

    struct stat st;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode) || st.st_size <= 0) {
        close(fd);
        return -1;
    }
    int64_t fsz = (int64_t)st.st_size;
    if (out_size) *out_size = fsz;
    if (out_mtime_ns) {
        *out_mtime_ns = (int64_t)st.st_mtim.tv_sec * 1000000000LL + (int64_t)st.st_mtim.tv_nsec;
    }
    if ((size_t)fsz > dst_cap) {
        close(fd);
        return -2;
    }
    size_t off = 0;
    size_t want = (size_t)fsz;
    while (off < want) {
        size_t rem = want - off;
        size_t chunk = rem > 524288 ? 524288 : rem;
        ssize_t n = read(fd, dst + off, chunk);
        if (n > 0) { off += (size_t)n; continue; }
        if (n == 0) break;
        if (errno == EINTR) continue;
        close(fd);
        return -1;
    }
    close(fd);
    return (int64_t)off;
}

int32_t bm_abi_set_nonblock(int32_t fd) {
    if (fd < 0) return -EBADF;
    int fl = fcntl(fd, F_GETFL, 0);
    if (fl < 0) return -errno;
    if ((fl & O_NONBLOCK) == 0) {
        if (fcntl(fd, F_SETFL, fl | O_NONBLOCK) < 0) return -errno;
    }
    return 0;
}

int32_t bm_abi_write_fd_nb(int32_t fd, const uint8_t *buf, size_t len) {
    if (fd < 0) return -EBADF;
    if (len == 0) return 0;
    bm_ensure_sigpipe_ignored();
    ssize_t w = write(fd, buf, len);
    int e = errno;
    if (w > 0) return (int32_t)w;
    if (w == 0) return 0;
    if (e == EINTR || e == EAGAIN || e == EWOULDBLOCK) return 0;
    return e > 0 ? -e : -1;
}

/* Synchronous/discard subprocess launcher for `call-process` and `call-process-region`.
 * `stdin_mode`: 0 = /dev/null, 1 = open(infile), 2 = non-blocking stdin pipe.
 * `out_mode`:   0 = /dev/null (async discard if err_mode == 0 && stdin_mode != 2), 1 = pipe.
 * `err_mode`:   0 = /dev/null, 1 = mix with stdout, 2 = separate pipe.
 * Returns: 0 on success, -(20000 + errno) on infile open error, -(10000 + errno) on execvp error, -errno on parent error.
 */
int32_t bm_abi_spawn_callproc(
    const uint8_t *argv_blob,
    size_t argv_blob_len,
    int32_t argc,
    const uint8_t *cwd_bytes,
    size_t cwd_len,
    const uint8_t *infile_bytes,
    size_t infile_len,
    int32_t stdin_mode,
    int32_t out_mode,
    int32_t err_mode,
    int32_t *out_pid,
    int32_t *out_stdin_fd,
    int32_t *out_stdout_fd,
    int32_t *out_stderr_fd
) {
    if (argc <= 0 || argv_blob == NULL) return -EINVAL;
    char **argv = (char **)calloc((size_t)argc + 1, sizeof(char *));
    if (!argv) return -ENOMEM;
    size_t off = 0;
    for (int32_t i = 0; i < argc; i++) {
        if (off >= argv_blob_len) { free(argv); return -EINVAL; }
        argv[i] = (char *)(uintptr_t)(argv_blob + off);
        off += strlen(argv[i]) + 1;
    }
    argv[argc] = NULL;

    char cwd_stack[1024];
    char *ccwd = NULL;
    if (cwd_len > 0 && cwd_bytes != NULL) {
        ccwd = (cwd_len + 1 <= sizeof(cwd_stack)) ? cwd_stack : (char *)malloc(cwd_len + 1);
        if (!ccwd) { free(argv); return -ENOMEM; }
        memcpy(ccwd, cwd_bytes, cwd_len);
        ccwd[cwd_len] = '\0';
    }

    int infd = -1;
    int null_fd = -1;
    int in_pipe[2] = {-1, -1};
    int out_pipe[2] = {-1, -1};
    int err_pipe[2] = {-1, -1};
    int exec_pipe[2] = {-1, -1};
    int rc = 0;

    int async_detach = (out_mode < 0) ? 1 : 0;
    if (async_detach) {
        out_mode = 0;
        err_mode = 0;
    }

    if (stdin_mode == 1) {
        char in_stack[1024];
        char *cin = (infile_len + 1 <= sizeof(in_stack)) ? in_stack : (char *)malloc(infile_len + 1);
        if (!cin) { rc = -ENOMEM; goto cp_cleanup; }
        memcpy(cin, infile_bytes, infile_len);
        cin[infile_len] = '\0';
        infd = open(cin, O_RDONLY | O_CLOEXEC);
        if (cin != in_stack) free(cin);
        if (infd < 0) {
            int e = errno;
            rc = -(20000 + (e > 0 ? e : ENOENT));
            goto cp_cleanup;
        }
    } else if (stdin_mode == 2) {
        if (pipe2(in_pipe, O_CLOEXEC) != 0) { rc = -errno; goto cp_cleanup; }
        (void)bm_abi_set_nonblock(in_pipe[1]);
    }

    if (out_mode == 1) {
        if (pipe2(out_pipe, O_CLOEXEC) != 0) { rc = -errno; goto cp_cleanup; }
        (void)bm_abi_set_nonblock(out_pipe[0]);
    }
    if (err_mode == 2) {
        if (pipe2(err_pipe, O_CLOEXEC) != 0) { rc = -errno; goto cp_cleanup; }
        (void)bm_abi_set_nonblock(err_pipe[0]);
    }

    /* Fast path: ALL synchronous call-process modes (including stdout/stderr/stdin pipe
     * capture!) run via posix_spawnp (vfork on Linux glibc -> zero page-table copy of
     * ~100 MiB parent, 4-5x faster than fork() for bdoom sync's 196 git invocations). */
    if (!async_detach && (g_child_env_len == 0 || g_child_envp != NULL)) {
        extern char **environ;
        posix_spawn_file_actions_t fa;
        posix_spawnattr_t attr;
        if (posix_spawn_file_actions_init(&fa) == 0) {
            int attr_ok = (posix_spawnattr_init(&attr) == 0);
            int fa_rc = 0;
            if (attr_ok) {
                sigset_t sigdef;
                sigemptyset(&sigdef);
                sigaddset(&sigdef, SIGPIPE);
                sigaddset(&sigdef, SIGINT);
                sigaddset(&sigdef, SIGQUIT);
                sigaddset(&sigdef, SIGTERM);
                fa_rc |= posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETSIGDEF);
                fa_rc |= posix_spawnattr_setsigdefault(&attr, &sigdef);
            }
            if (stdin_mode == 1) {
                fa_rc |= posix_spawn_file_actions_adddup2(&fa, infd, STDIN_FILENO);
            } else if (stdin_mode == 2) {
                fa_rc |= posix_spawn_file_actions_adddup2(&fa, in_pipe[0], STDIN_FILENO);
            } else {
                fa_rc |= posix_spawn_file_actions_addopen(&fa, STDIN_FILENO, "/dev/null", O_RDONLY, 0);
            }
            if (out_mode == 1) {
                fa_rc |= posix_spawn_file_actions_adddup2(&fa, out_pipe[1], STDOUT_FILENO);
            } else {
                fa_rc |= posix_spawn_file_actions_addopen(&fa, STDOUT_FILENO, "/dev/null", O_WRONLY, 0);
            }
            if (err_mode == 2) {
                fa_rc |= posix_spawn_file_actions_adddup2(&fa, err_pipe[1], STDERR_FILENO);
            } else if (err_mode == 1) {
                if (out_mode == 1) {
                    fa_rc |= posix_spawn_file_actions_adddup2(&fa, out_pipe[1], STDERR_FILENO);
                } else {
                    fa_rc |= posix_spawn_file_actions_addopen(&fa, STDERR_FILENO, "/dev/null", O_WRONLY, 0);
                }
            } else {
                fa_rc |= posix_spawn_file_actions_addopen(&fa, STDERR_FILENO, "/dev/null", O_WRONLY, 0);
            }
            if (ccwd && ccwd[0] != '\0') {
                fa_rc |= posix_spawn_file_actions_addchdir_np(&fa, ccwd);
            }
            if (fa_rc == 0) {
                pid_t spid = 0;
                char **envp = (g_child_env_len > 0 && g_child_envp != NULL) ? g_child_envp : environ;
                int prc = posix_spawnp(&spid, argv[0], &fa, attr_ok ? &attr : NULL, argv, envp);
                posix_spawn_file_actions_destroy(&fa);
                if (attr_ok) posix_spawnattr_destroy(&attr);
                if (prc == 0) {
                    if (infd >= 0) { close(infd); infd = -1; }
                    if (in_pipe[0] >= 0) { close(in_pipe[0]); in_pipe[0] = -1; }
                    if (out_pipe[1] >= 0) { close(out_pipe[1]); out_pipe[1] = -1; }
                    if (err_pipe[1] >= 0) { close(err_pipe[1]); err_pipe[1] = -1; }
                    if (out_pid) *out_pid = (int32_t)spid;
                    if (out_stdin_fd) { *out_stdin_fd = in_pipe[1]; in_pipe[1] = -1; }
                    if (out_stdout_fd) { *out_stdout_fd = out_pipe[0]; out_pipe[0] = -1; }
                    if (out_stderr_fd) { *out_stderr_fd = err_pipe[0]; err_pipe[0] = -1; }
                    rc = 0;
                    goto cp_cleanup;
                }
                rc = -(10000 + prc);
                goto cp_cleanup;
            }
            posix_spawn_file_actions_destroy(&fa);
            if (attr_ok) posix_spawnattr_destroy(&attr);
        }
    }

    if (stdin_mode == 0 || out_mode == 0 || err_mode == 0) {
        null_fd = open("/dev/null", O_RDWR | O_CLOEXEC);
        if (null_fd < 0) { rc = -errno; goto cp_cleanup; }
    }
    if (pipe2(exec_pipe, O_CLOEXEC) != 0) { rc = -errno; goto cp_cleanup; }

    pid_t pid = fork();
    if (pid < 0) { rc = -errno; goto cp_cleanup; }

    if (pid == 0) {
        signal(SIGPIPE, SIG_DFL);
        signal(SIGINT, SIG_DFL);
        signal(SIGQUIT, SIG_DFL);
        signal(SIGTERM, SIG_DFL);
        if (async_detach) {
            pid_t gpid = fork();
            if (gpid < 0) {
                int ce = errno;
                (void)write(exec_pipe[1], &ce, sizeof(ce));
                _exit(126);
            }
            if (gpid > 0) _exit(0);
        }
        int child_in = (stdin_mode == 1) ? infd : ((stdin_mode == 2) ? in_pipe[0] : null_fd);
        int child_out = (out_mode == 1) ? out_pipe[1] : null_fd;
        int child_err = (err_mode == 2) ? err_pipe[1] : ((err_mode == 1) ? child_out : null_fd);
        if (dup2(child_in, STDIN_FILENO) < 0 ||
            dup2(child_out, STDOUT_FILENO) < 0 ||
            dup2(child_err, STDERR_FILENO) < 0) {
            int ce = errno;
            (void)write(exec_pipe[1], &ce, sizeof(ce));
            _exit(126);
        }
        if (ccwd && ccwd[0] != '\0') {
            if (chdir(ccwd) != 0) {
                int ce = errno;
                (void)write(exec_pipe[1], &ce, sizeof(ce));
                _exit(126);
            }
        }
        bm_apply_child_env();
        execvp(argv[0], argv);
        int ce = errno;
        (void)write(exec_pipe[1], &ce, sizeof(ce));
        _exit(ce == ENOENT ? 127 : 126);
    }

    if (infd >= 0) { close(infd); infd = -1; }
    if (null_fd >= 0) { close(null_fd); null_fd = -1; }
    if (in_pipe[0] >= 0) { close(in_pipe[0]); in_pipe[0] = -1; }
    if (out_pipe[1] >= 0) { close(out_pipe[1]); out_pipe[1] = -1; }
    if (err_pipe[1] >= 0) { close(err_pipe[1]); err_pipe[1] = -1; }
    close(exec_pipe[1]);
    exec_pipe[1] = -1;

    int child_err = 0;
    ssize_t er = read(exec_pipe[0], &child_err, sizeof(child_err));
    close(exec_pipe[0]);
    exec_pipe[0] = -1;

    if (async_detach) {
        int st = 0;
        while (waitpid(pid, &st, 0) < 0 && errno == EINTR) {}
        if (er > 0 && child_err != 0) {
            rc = -(10000 + child_err);
            goto cp_cleanup;
        }
        if (out_pid) *out_pid = 0;
        if (out_stdin_fd) *out_stdin_fd = -1;
        if (out_stdout_fd) *out_stdout_fd = -1;
        if (out_stderr_fd) *out_stderr_fd = -1;
        rc = 0;
        goto cp_cleanup;
    }

    if (er > 0 && child_err != 0) {
        int st = 0;
        while (waitpid(pid, &st, 0) < 0 && errno == EINTR) {}
        rc = -(10000 + child_err);
        goto cp_cleanup;
    }

    if (out_pid) *out_pid = (int32_t)pid;
    if (out_stdin_fd) *out_stdin_fd = in_pipe[1];
    in_pipe[1] = -1;
    if (out_stdout_fd) *out_stdout_fd = out_pipe[0];
    out_pipe[0] = -1;
    if (out_stderr_fd) *out_stderr_fd = err_pipe[0];
    err_pipe[0] = -1;
    rc = 0;

cp_cleanup:
    if (infd >= 0) close(infd);
    if (null_fd >= 0) close(null_fd);
    if (in_pipe[0] >= 0) close(in_pipe[0]);
    if (in_pipe[1] >= 0) close(in_pipe[1]);
    if (out_pipe[0] >= 0) close(out_pipe[0]);
    if (out_pipe[1] >= 0) close(out_pipe[1]);
    if (err_pipe[0] >= 0) close(err_pipe[0]);
    if (err_pipe[1] >= 0) close(err_pipe[1]);
    if (exec_pipe[0] >= 0) close(exec_pipe[0]);
    if (exec_pipe[1] >= 0) close(exec_pipe[1]);
    if (ccwd && ccwd != cwd_stack) free(ccwd);
    free(argv);
    return rc;
}

/* Direct vDSO CLOCK_REALTIME wall-clock timestamp in whole nanoseconds since Unix epoch.
 * Shared by `(float-time)`, `(current-time)`, and `emacs-module` `extract_time(nil)` for 1:1
 * nanosecond consistency with zero filesystem/proc I/O. */
int64_t bm_abi_wall_time_ns(void) {
    struct timespec ts = {0, 0};
    if (clock_gettime(CLOCK_REALTIME, &ts) != 0) {
        return 0;
    }
    return (int64_t)ts.tv_sec * 1000000000LL + (int64_t)ts.tv_nsec;
}

/* Natural process-wide OS resource guards (RLIMIT_AS & RLIMIT_CPU).
 * Only tightens soft/hard limits (never attempts to raise above existing rlim_max).
 * Passing <= 0 leaves that limit unchanged. */
int32_t bm_abi_apply_resource_limits(int64_t max_mem_mib, int64_t max_cpu_sec) {
    int32_t rc = 0;
    if (max_mem_mib > 0) {
        struct rlimit rl;
        if (getrlimit(RLIMIT_AS, &rl) == 0) {
            uint64_t want = (uint64_t)max_mem_mib * 1024ULL * 1024ULL;
            if (rl.rlim_max != RLIM_INFINITY && want > (uint64_t)rl.rlim_max) {
                want = (uint64_t)rl.rlim_max;
            }
            if (rl.rlim_cur == RLIM_INFINITY || want < (uint64_t)rl.rlim_cur) {
                rl.rlim_cur = (rlim_t)want;
                if (setrlimit(RLIMIT_AS, &rl) != 0) rc = -1;
            }
        }
    }
    if (max_cpu_sec > 0) {
        struct rlimit rl;
        if (getrlimit(RLIMIT_CPU, &rl) == 0) {
            uint64_t want = (uint64_t)max_cpu_sec;
            if (rl.rlim_max != RLIM_INFINITY && want > (uint64_t)rl.rlim_max) {
                want = (uint64_t)rl.rlim_max;
            }
            if (rl.rlim_cur == RLIM_INFINITY || want < (uint64_t)rl.rlim_cur) {
                rl.rlim_cur = (rlim_t)want;
                if (setrlimit(RLIMIT_CPU, &rl) != 0) rc = -1;
            }
        }
    }
#ifdef __GLIBC__
    /* Grow brk heap in 4 MiB chunks so Linux Transparent Huge Pages back
     * large VM slabs with 2 MiB pages instead of 4 KiB minor page faults. */
    (void)mallopt(M_TOP_PAD, 4 * 1024 * 1024);
#endif
    return rc;
}

/* Direct POSIX termios raw mode & TIOCGWINSZ window size on FD 0 (or /dev/tty fallback).
 * Works cleanly on both controlling terminals and pty.openpty() without spawning `stty`. */
static struct termios bm_saved_termios;
static int bm_saved_termios_fd = -1;

int32_t bm_abi_tty_enter_raw(int32_t fd) {
    if (bm_saved_termios_fd >= 0) {
        return 0;
    }
    struct termios orig;
    if (tcgetattr(fd, &orig) != 0) {
        return -1;
    }
    bm_saved_termios = orig;
    bm_saved_termios_fd = fd;
    struct termios raw = orig;
    cfmakeraw(&raw);
    raw.c_cc[VMIN] = 1;
    raw.c_cc[VTIME] = 0;
    if (tcsetattr(fd, TCSANOW, &raw) != 0) {
        bm_saved_termios_fd = -1;
        return -1;
    }
    return 0;
}

void bm_abi_tty_restore(void) {
    if (bm_saved_termios_fd >= 0) {
        tcsetattr(bm_saved_termios_fd, TCSANOW, &bm_saved_termios);
        bm_saved_termios_fd = -1;
    }
}

int32_t bm_abi_tty_get_size(int32_t fd, uint16_t *out_cols, uint16_t *out_rows) {
    struct winsize ws;
    memset(&ws, 0, sizeof(ws));
    if (ioctl(fd, TIOCGWINSZ, &ws) == 0 && ws.ws_col > 0 && ws.ws_row > 0) {
        if (out_cols) *out_cols = (uint16_t)ws.ws_col;
        if (out_rows) *out_rows = (uint16_t)ws.ws_row;
        return 0;
    }
    return -1;
}

static int bm_sigwinch_pipe[2] = { -1, -1 };

static void bm_sigwinch_handler(int sig) {
    int saved_errno = errno;
    (void)sig;
    if (bm_sigwinch_pipe[1] >= 0) {
        char b = 'w';
        ssize_t n = write(bm_sigwinch_pipe[1], &b, 1);
        (void)n;
    }
    errno = saved_errno;
}

int32_t bm_abi_sigwinch_fd(void) {
    if (bm_sigwinch_pipe[0] >= 0) {
        return bm_sigwinch_pipe[0];
    }
    if (pipe2(bm_sigwinch_pipe, O_NONBLOCK | O_CLOEXEC) != 0) {
        bm_sigwinch_pipe[0] = -1;
        bm_sigwinch_pipe[1] = -1;
        return -1;
    }
    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_handler = bm_sigwinch_handler;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = SA_RESTART;
    if (sigaction(SIGWINCH, &sa, NULL) != 0) {
        close(bm_sigwinch_pipe[0]);
        close(bm_sigwinch_pipe[1]);
        bm_sigwinch_pipe[0] = -1;
        bm_sigwinch_pipe[1] = -1;
        return -1;
    }
    return bm_sigwinch_pipe[0];
}

int32_t bm_abi_sigwinch_drain(void) {
    if (bm_sigwinch_pipe[0] < 0) return 0;
    char buf[64];
    int32_t total = 0;
    for (;;) {
        ssize_t n = read(bm_sigwinch_pipe[0], buf, sizeof(buf));
        if (n > 0) {
            total += (int32_t)n;
        } else {
            break;
        }
    }
    return total;
}

/* =========================================================================
 * System `libz.so.1` inflate fast path (1:1 with GNU Emacs `decompress.c`)
 * ========================================================================= */
typedef struct {
    const uint8_t *next_in;
    unsigned int avail_in;
    unsigned long total_in;
    uint8_t *next_out;
    unsigned int avail_out;
    unsigned long total_out;
    const char *msg;
    void *state;
    void *(*zalloc)(void *, unsigned int, unsigned int);
    void (*zfree)(void *, void *);
    void *opaque;
    int data_type;
    unsigned long adler;
    unsigned long reserved;
} BmZStream;

typedef int (*bm_inflateInit2_fn)(BmZStream *, int, const char *, int);
typedef int (*bm_inflate_fn)(BmZStream *, int);
typedef int (*bm_inflateEnd_fn)(BmZStream *);
typedef const char *(*bm_zlibVersion_fn)(void);

static pthread_once_t bm_libz_once = PTHREAD_ONCE_INIT;
static int bm_libz_state = 0; /* 0=uninit, 1=ok, -1=unavailable */
static bm_inflateInit2_fn bm_z_init2 = NULL;
static bm_inflate_fn bm_z_inflate = NULL;
static bm_inflateEnd_fn bm_z_end = NULL;
static const char *bm_z_ver = NULL;

static void bm_libz_init_once(void) {
    void *h = dlopen("libz.so.1", RTLD_LAZY | RTLD_LOCAL);
    if (!h) { bm_libz_state = -1; return; }
    bm_z_init2 = (bm_inflateInit2_fn)dlsym(h, "inflateInit2_");
    bm_z_inflate = (bm_inflate_fn)dlsym(h, "inflate");
    bm_z_end = (bm_inflateEnd_fn)dlsym(h, "inflateEnd");
    bm_zlibVersion_fn vfn = (bm_zlibVersion_fn)dlsym(h, "zlibVersion");
    if (!bm_z_init2 || !bm_z_inflate || !bm_z_end || !vfn) {
        bm_libz_state = -1;
        return;
    }
    bm_z_ver = vfn();
    bm_libz_state = 1;
}

static int bm_libz_ensure(void) {
    (void)pthread_once(&bm_libz_once, bm_libz_init_once);
    return bm_libz_state == 1;
}

/* Streaming single-pass libz inflate into a C malloc buffer (zero memset, zero restart!).
 * Returns 0 on exact Z_STREAM_END with avail_in==0 (`*out_ptr`, `*out_len` set; caller frees
 * via `bm_abi_free_raw`), or -1 to fall back cleanly to pure-Blood RFC 1950/1951/1952. */
int32_t bm_abi_zlib_inflate_alloc(
    const uint8_t *src,
    uint64_t src_len,
    uint64_t max_output,
    uint64_t *out_ptr,
    uint64_t *out_len
) {
    if (out_ptr) *out_ptr = 0;
    if (out_len) *out_len = 0;
    if (!src || src_len == 0 || src_len > 0x7FFFFFFFULL || max_output == 0) return -1;
    if (!bm_libz_ensure()) return -1;

    uint64_t cap = src_len * 8ULL;
    if (src_len >= 18 && src[0] == 0x1F && src[1] == 0x8B) {
        uint64_t isize = (uint64_t)src[src_len - 4]
            | ((uint64_t)src[src_len - 3] << 8)
            | ((uint64_t)src[src_len - 2] << 16)
            | ((uint64_t)src[src_len - 1] << 24);
        if (isize >= src_len && isize <= max_output) cap = isize;
    }
    if (cap < 65536ULL) cap = 65536ULL;
    if (cap > max_output) cap = max_output;

    uint8_t *buf = (uint8_t *)malloc((size_t)cap);
    if (!buf) return -1;

    BmZStream zs;
    memset(&zs, 0, sizeof(zs));
    zs.next_in = src;
    zs.avail_in = (unsigned int)src_len;
    if (bm_z_init2(&zs, 47, bm_z_ver, (int)sizeof(BmZStream)) != 0) {
        free(buf);
        return -1;
    }

    uint64_t total = 0;
    for (;;) {
        uint64_t space = cap - total;
        if (space == 0) {
            if (cap >= max_output) {
                bm_z_end(&zs);
                free(buf);
                return -1;
            }
            uint64_t ncap = cap * 2ULL;
            if (ncap > max_output) ncap = max_output;
            uint8_t *nbuf = (uint8_t *)realloc(buf, (size_t)ncap);
            if (!nbuf) {
                bm_z_end(&zs);
                free(buf);
                return -1;
            }
            buf = nbuf;
            cap = ncap;
            space = cap - total;
        }
        if (space > 0x40000000ULL) space = 0x40000000ULL;
        zs.next_out = buf + total;
        zs.avail_out = (unsigned int)space;
        int rc = bm_z_inflate(&zs, 0 /* Z_NO_FLUSH */);
        total = (uint64_t)zs.total_out;
        if (rc == 1 /* Z_STREAM_END */) {
            unsigned int rem_in = zs.avail_in;
            bm_z_end(&zs);
            if (rem_in == 0 && total <= max_output) {
                if (out_ptr) *out_ptr = (uint64_t)(uintptr_t)buf;
                if (out_len) *out_len = total;
                return 0;
            }
            free(buf);
            return -1;
        }
        if (rc != 0 /* Z_OK */ && rc != -5 /* Z_BUF_ERROR */) {
            bm_z_end(&zs);
            free(buf);
            return -1;
        }
        if (rc == -5 && zs.avail_out > 0) {
            bm_z_end(&zs);
            free(buf);
            return -1;
        }
    }
}

/* Single-pass direct inflate into caller-owned pre-warmed buffer (zero malloc, zero memcpy!).
 * Returns 0 on Z_STREAM_END with avail_in==0 (`*out_written` set), -2 if dst_cap too small, -1 otherwise. */
int32_t bm_abi_zlib_inflate_into(
    const uint8_t *src,
    uint64_t src_len,
    uint8_t *dst,
    uint64_t dst_cap,
    uint64_t *out_written
) {
    if (out_written) *out_written = 0;
    if (!src || !dst || src_len == 0 || src_len > 0x7FFFFFFFULL || dst_cap == 0 || dst_cap > 0x7FFFFFFFULL) return -1;
    if (!bm_libz_ensure()) return -1;
    BmZStream zs;
    memset(&zs, 0, sizeof(zs));
    zs.next_in = src;
    zs.avail_in = (unsigned int)src_len;
    zs.next_out = dst;
    zs.avail_out = (unsigned int)dst_cap;
    if (bm_z_init2(&zs, 47, bm_z_ver, (int)sizeof(BmZStream)) != 0) return -1;
    int rc = bm_z_inflate(&zs, 4 /* Z_FINISH */);
    uint64_t written = (uint64_t)zs.total_out;
    unsigned int rem_in = zs.avail_in;
    unsigned int rem_out = zs.avail_out;
    bm_z_end(&zs);
    if (rc == 1 /* Z_STREAM_END */ && rem_in == 0) {
        if (out_written) *out_written = written;
        return 0;
    }
    if (rc == 0 || (rc == -5 && rem_out == 0)) return -2;
    return -1;
}

void bm_abi_free_raw(uint64_t ptr) {
    if (ptr != 0) free((void *)(uintptr_t)ptr);
}

/* =========================================================================
 * W^X x86-64 Baseline JIT Memory, Dual-Mapped Bump-Slab, Layout-Probe
 * & Re-entrant Fiber Host-Call Trampoline Bridge (Task 113)
 * ========================================================================= */
typedef struct {
    uint64_t *stack;                  /*   0 */
    uint64_t sp;                      /*   8 */
    uint64_t *consts;                 /*  16 */
    uint8_t *cons;                    /*  24 */
    uint64_t cons_len;                /*  32 */
    uint8_t *syms;                    /*  40 */
    uint64_t syms_len;                /*  48 */
    uint64_t exit_pc;                 /*  56 */
    uint64_t ret_val;                 /*  64 */
    uint64_t override_plist_id;       /*  72 */
    uint64_t flags;                   /*  80 */
    /* Task 95: Inline x86-64 cons allocator state (offsets 88..144) */
    uint64_t cons_bump_idx;           /*  88 */
    uint64_t cons_bump_rem;           /*  96 */
    uint64_t cons_free_word;          /* 104 */
    uint64_t cons_free_base;          /* 112 */
    uint64_t cons_free_rem;           /* 120 */
    const uint64_t *cons_free_bits;   /* 128 */
    uint64_t cons_free_bits_len;      /* 136 */
    uint64_t cons_free_scan;          /* 144 */
    /* Task 113: Host trampoline, native specpdl & re-entrant fiber state (152..248) */
    uint64_t host_trampoline;         /* 152 */
    uint8_t *specpdl_ptr;             /* 160 */
    uint64_t specpdl_len;             /* 168 */
    uint64_t specpdl_cap;             /* 176 */
    uint64_t specpdl_barrier;         /* 184 */
    uint32_t host_op;                 /* 192 */
    uint32_t host_arg0;               /* 196 */
    uint64_t host_arg1;               /* 200 */
    uint64_t host_rel_pc;             /* 208 */
    uint64_t consts_base_ptr;         /* 216 */
    void *jit_sp;                     /* 224 */
    void *blood_sp;                   /* 232 */
    uint64_t host_nonlocal;           /* 240 */
    uint64_t fiber_slot;              /* 248 */
    const uint64_t *sympos_ptr;       /* 256 */
    uint64_t sympos_len;              /* 264 */
    uint64_t ope_val;                 /* 272 */
    const uint8_t *vl_ptr;            /* 280 */
    uint64_t vl_len;                  /* 288 */
    const uint64_t *disp_ptr;         /* 296 */
    uint64_t disp_len;                /* 304 */
    uint64_t *ht_ptr;                 /* 312 */
    uint64_t ht_len;                  /* 320 */
    uint64_t ht_dirty_hi;             /* 328 */
    uint64_t preempt_rem;             /* 336 */
} BmJitCtx;

_Static_assert(sizeof(BmJitCtx) == 344, "BmJitCtx size mismatch");
_Static_assert(offsetof(BmJitCtx, preempt_rem) == 336, "BmJitCtx.preempt_rem offset mismatch");
_Static_assert(offsetof(BmJitCtx, sympos_ptr) == 256, "BmJitCtx.sympos_ptr offset mismatch");
_Static_assert(offsetof(BmJitCtx, sympos_len) == 264, "BmJitCtx.sympos_len offset mismatch");
_Static_assert(offsetof(BmJitCtx, ope_val) == 272, "BmJitCtx.ope_val offset mismatch");
_Static_assert(offsetof(BmJitCtx, vl_ptr) == 280, "BmJitCtx.vl_ptr offset mismatch");
_Static_assert(offsetof(BmJitCtx, vl_len) == 288, "BmJitCtx.vl_len offset mismatch");
_Static_assert(offsetof(BmJitCtx, disp_ptr) == 296, "BmJitCtx.disp_ptr offset mismatch");
_Static_assert(offsetof(BmJitCtx, disp_len) == 304, "BmJitCtx.disp_len offset mismatch");
_Static_assert(offsetof(BmJitCtx, ht_ptr) == 312, "BmJitCtx.ht_ptr offset mismatch");
_Static_assert(offsetof(BmJitCtx, ht_len) == 320, "BmJitCtx.ht_len offset mismatch");
_Static_assert(offsetof(BmJitCtx, ht_dirty_hi) == 328, "BmJitCtx.ht_dirty_hi offset mismatch");
_Static_assert(offsetof(BmJitCtx, host_trampoline) == 152, "BmJitCtx.host_trampoline offset mismatch");
_Static_assert(offsetof(BmJitCtx, specpdl_ptr) == 160, "BmJitCtx.specpdl_ptr offset mismatch");
_Static_assert(offsetof(BmJitCtx, specpdl_len) == 168, "BmJitCtx.specpdl_len offset mismatch");
_Static_assert(offsetof(BmJitCtx, specpdl_cap) == 176, "BmJitCtx.specpdl_cap offset mismatch");
_Static_assert(offsetof(BmJitCtx, specpdl_barrier) == 184, "BmJitCtx.specpdl_barrier offset mismatch");
_Static_assert(offsetof(BmJitCtx, host_op) == 192, "BmJitCtx.host_op offset mismatch");
_Static_assert(offsetof(BmJitCtx, host_arg0) == 196, "BmJitCtx.host_arg0 offset mismatch");
_Static_assert(offsetof(BmJitCtx, host_arg1) == 200, "BmJitCtx.host_arg1 offset mismatch");
_Static_assert(offsetof(BmJitCtx, host_rel_pc) == 208, "BmJitCtx.host_rel_pc offset mismatch");
_Static_assert(offsetof(BmJitCtx, consts_base_ptr) == 216, "BmJitCtx.consts_base_ptr offset mismatch");
_Static_assert(offsetof(BmJitCtx, jit_sp) == 224, "BmJitCtx.jit_sp offset mismatch");
_Static_assert(offsetof(BmJitCtx, blood_sp) == 232, "BmJitCtx.blood_sp offset mismatch");
_Static_assert(offsetof(BmJitCtx, host_nonlocal) == 240, "BmJitCtx.host_nonlocal offset mismatch");
_Static_assert(offsetof(BmJitCtx, fiber_slot) == 248, "BmJitCtx.fiber_slot offset mismatch");

int32_t bm_abi_jit_probe_layouts(
    const uint8_t *cons_pair,
    uint64_t cons_len,
    uint64_t *out_info,
    uint64_t out_len
) {
#if !defined(__x86_64__)
    (void)cons_pair; (void)cons_len; (void)out_info; (void)out_len;
    return 0;
#else
    if (!cons_pair || cons_len < 2 || !out_info || out_len < 3) return 0;
    const char *no_jit = getenv("BLOODMACS_NO_JIT");
    if (no_jit && no_jit[0] == '1') return 0;
    const uint64_t M_CAR = 0xCAFEBABE12345678ULL;
    const uint64_t M_CDR = 0xFEEDFACE87654321ULL;
    uint64_t c0_car = 0, c0_cdr = 0, c1_car = 0, c1_cdr = 0;
    memcpy(&c0_car, cons_pair + 0, 8);
    memcpy(&c0_cdr, cons_pair + 8, 8);
    memcpy(&c1_car, cons_pair + 16, 8);
    memcpy(&c1_cdr, cons_pair + 24, 8);
    if (c0_car != M_CAR || c0_cdr != M_CDR || c1_car != M_CAR || c1_cdr != M_CDR) return 0;
    out_info[0] = 16;
    out_info[1] = 0;
    out_info[2] = 8;
    return 1;
#endif
}

int32_t bm_abi_jit_probe_syms(
    const uint8_t *syms_pair,
    uint64_t syms_len,
    uint64_t *out_info,
    uint64_t out_len
) {
#if !defined(__x86_64__)
    (void)syms_pair; (void)syms_len; (void)out_info; (void)out_len;
    return 0;
#else
    if (!syms_pair || syms_len < 2 || !out_info || out_len < 5) return 0;
    const uint64_t M_VAL   = 0x1122334455667788ULL;
    const uint64_t M_FUNC  = 0x2233445566778899ULL;
    const uint64_t M_PLIST = 0x33445566778899AAULL;
    const uint32_t M_FLAGS = 0x13579BDFu;
    int pos1 = -1, pos2 = -1;
    for (int off = 0; off <= 248; off += 4) {
        uint64_t v = 0;
        memcpy(&v, syms_pair + off, 8);
        if (v == M_VAL) {
            if (pos1 < 0) pos1 = off;
            else { pos2 = off; break; }
        }
    }
    if (pos1 < 0 || pos2 <= pos1) return 0;
    int stride = pos2 - pos1;
    if (stride < 32 || stride > 128) return 0;
    int off_val = pos1, off_func = -1, off_plist = -1, off_flags = -1;
    for (int off = 0; off + 8 <= stride; off += 4) {
        uint64_t v0 = 0, v1 = 0;
        memcpy(&v0, syms_pair + off, 8);
        memcpy(&v1, syms_pair + stride + off, 8);
        if (v0 == M_FUNC && v1 == M_FUNC) off_func = off;
        if (v0 == M_PLIST && v1 == M_PLIST) off_plist = off;
    }
    for (int off = 0; off + 4 <= stride; off += 4) {
        uint32_t f0 = 0, f1 = 0;
        memcpy(&f0, syms_pair + off, 4);
        memcpy(&f1, syms_pair + stride + off, 4);
        if (f0 == M_FLAGS && f1 == M_FLAGS) { off_flags = off; break; }
    }
    if (off_func < 0 || off_plist < 0 || off_flags < 0) return 0;
    out_info[0] = (uint64_t)stride;
    out_info[1] = (uint64_t)off_val;
    out_info[2] = (uint64_t)off_func;
    out_info[3] = (uint64_t)off_plist;
    out_info[4] = (uint64_t)off_flags;
    return 1;
#endif
}

int32_t bm_abi_jit_probe_spec_entry(
    const uint8_t *spec_arr,
    uint64_t spec_len,
    uint64_t *out_info,
    uint64_t out_len
) {
#if !defined(__x86_64__)
    (void)spec_arr; (void)spec_len; (void)out_info; (void)out_len;
    return 0;
#else
    if (!spec_arr || spec_len < 3 || !out_info || out_len < 6) return 0;
    const uint64_t M_OLD_VAL   = 0x1122334455667788ULL;
    const uint32_t M_SYM_ID    = 0x2468ACE0u;
    const uint32_t M_OLD_FLAGS = 0x13579BDFu;
    const uint32_t M_BOUND_BUF = 0xDEADBEEFu;
    const uint8_t  M_KIND_A    = 0xA5u;
    const uint8_t  M_KIND_B    = 0x5Au;

    int pos1 = -1, pos2 = -1;
    for (int off = 0; off <= 120; off += 4) {
        uint64_t v = 0;
        memcpy(&v, spec_arr + off, 8);
        if (v == M_OLD_VAL) {
            if (pos1 < 0) pos1 = off;
            else { pos2 = off; break; }
        }
    }
    if (pos1 < 0 || pos2 <= pos1) return 0;
    int stride = pos2 - pos1;
    if (stride < 24 || stride > 64) return 0;

    uint64_t v2 = 0;
    memcpy(&v2, spec_arr + 2 * stride + pos1, 8);
    if (v2 != M_OLD_VAL) return 0;

    int off_old_val = pos1;
    int off_sym_id = -1, off_old_flags = -1, off_bound_buf = -1, off_kind = -1;
    for (int off = 0; off + 4 <= stride; off += 4) {
        uint32_t w0 = 0, w1 = 0, w2 = 0;
        memcpy(&w0, spec_arr + off, 4);
        memcpy(&w1, spec_arr + stride + off, 4);
        memcpy(&w2, spec_arr + 2 * stride + off, 4);
        if (w0 == M_SYM_ID && w1 == M_SYM_ID && w2 == M_SYM_ID) off_sym_id = off;
        if (w0 == M_OLD_FLAGS && w1 == M_OLD_FLAGS && w2 == M_OLD_FLAGS) off_old_flags = off;
        if (w0 == M_BOUND_BUF && w1 == M_BOUND_BUF && w2 == M_BOUND_BUF) off_bound_buf = off;
    }
    for (int off = 0; off < stride; off++) {
        if (spec_arr[off] == M_KIND_A
            && spec_arr[stride + off] == M_KIND_A
            && spec_arr[2 * stride + off] == M_KIND_B)
        {
            off_kind = off;
            break;
        }
    }
    if (off_sym_id < 0 || off_old_flags < 0 || off_bound_buf < 0 || off_kind < 0) return 0;

    out_info[0] = (uint64_t)stride;
    out_info[1] = (uint64_t)off_old_val;
    out_info[2] = (uint64_t)off_sym_id;
    out_info[3] = (uint64_t)off_old_flags;
    out_info[4] = (uint64_t)off_bound_buf;
    out_info[5] = (uint64_t)off_kind;
    return 1;
#endif
}

/* =========================================================================
 * Strict W^X Dual-Mapped 256 KiB Bump-Slab Code Allocator
 * ========================================================================= */
#define BM_JIT_SLAB_SIZE (256ULL * 1024ULL)

typedef struct BmJitSlab {
    uint8_t *rw_base;
    uint8_t *rx_base;
    size_t   size;
    size_t   used;
    struct BmJitSlab *next;
} BmJitSlab;

static pthread_mutex_t bm_jit_slab_mu = PTHREAD_MUTEX_INITIALIZER;
static BmJitSlab *bm_jit_cur_slab = NULL;
static BmJitSlab *bm_jit_all_slabs = NULL;
static int bm_jit_memfd_disabled = 0;

/* Caller must hold bm_jit_slab_mu. */
static BmJitSlab *bm_jit_new_dual_slab(size_t slab_sz) {
#if defined(__linux__) && defined(MFD_CLOEXEC)
    if (bm_jit_memfd_disabled) return NULL;
    int fd = memfd_create("bloodmacs_jit", MFD_CLOEXEC);
    if (fd < 0) {
        if (errno == EPERM || errno == ENOSYS || errno == EACCES) {
            bm_jit_memfd_disabled = 1;
        }
        return NULL;
    }
    if (ftruncate(fd, (off_t)slab_sz) != 0) {
        close(fd);
        return NULL;
    }
    void *rw = mmap(NULL, slab_sz, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (rw == MAP_FAILED) {
        close(fd);
        return NULL;
    }
    void *rx = mmap(NULL, slab_sz, PROT_READ | PROT_EXEC, MAP_SHARED, fd, 0);
    close(fd);
    if (rx == MAP_FAILED) {
        munmap(rw, slab_sz);
        return NULL;
    }
    BmJitSlab *s = (BmJitSlab *)malloc(sizeof(BmJitSlab));
    if (!s) {
        munmap(rw, slab_sz);
        munmap(rx, slab_sz);
        return NULL;
    }
    s->rw_base = (uint8_t *)rw;
    s->rx_base = (uint8_t *)rx;
    s->size = slab_sz;
    s->used = 0;
    s->next = bm_jit_all_slabs;
    bm_jit_all_slabs = s;
    return s;
#else
    (void)slab_sz;
    return NULL;
#endif
}

uint64_t bm_abi_jit_alloc(const uint8_t *code, uint64_t len) {
    if (!code || len == 0 || len > (16ULL << 20)) return 0;
    size_t aligned = (size_t)((len + 15ULL) & ~15ULL);

    if (aligned <= BM_JIT_SLAB_SIZE) {
        pthread_mutex_lock(&bm_jit_slab_mu);
        if (!bm_jit_cur_slab || bm_jit_cur_slab->used + aligned > bm_jit_cur_slab->size) {
            BmJitSlab *fresh = bm_jit_new_dual_slab((size_t)BM_JIT_SLAB_SIZE);
            if (fresh) {
                bm_jit_cur_slab = fresh;
            }
        }
        if (bm_jit_cur_slab && bm_jit_cur_slab->used + aligned <= bm_jit_cur_slab->size) {
            size_t off = bm_jit_cur_slab->used;
            memcpy(bm_jit_cur_slab->rw_base + off, code, (size_t)len);
            bm_jit_cur_slab->used = off + aligned;
            uint64_t rx_ptr = (uint64_t)(uintptr_t)(bm_jit_cur_slab->rx_base + off);
            pthread_mutex_unlock(&bm_jit_slab_mu);
            return rx_ptr;
        }
        pthread_mutex_unlock(&bm_jit_slab_mu);
    } else {
        size_t big_sz = (size_t)((aligned + 4095ULL) & ~4095ULL);
        pthread_mutex_lock(&bm_jit_slab_mu);
        BmJitSlab *big = bm_jit_new_dual_slab(big_sz);
        if (big) {
            big->used = aligned;
            pthread_mutex_unlock(&bm_jit_slab_mu);
            memcpy(big->rw_base, code, (size_t)len);
            return (uint64_t)(uintptr_t)big->rx_base;
        }
        pthread_mutex_unlock(&bm_jit_slab_mu);
    }

    /* Seccomp / non-Linux fallback: strict W^X anonymous mmap + mprotect */
    size_t sz = (size_t)((len + 4095ULL) & ~4095ULL);
    void *p = mmap(NULL, sz, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) return 0;
    memcpy(p, code, (size_t)len);
    if (mprotect(p, sz, PROT_READ | PROT_EXEC) != 0) {
        munmap(p, sz);
        return 0;
    }
    return (uint64_t)(uintptr_t)p;
}

void bm_abi_jit_free(uint64_t ptr, uint64_t len) {
    if (ptr == 0 || len == 0) return;
    uintptr_t p = (uintptr_t)ptr;
    int in_slab = 0;
    pthread_mutex_lock(&bm_jit_slab_mu);
    for (BmJitSlab *s = bm_jit_all_slabs; s != NULL; s = s->next) {
        uintptr_t base = (uintptr_t)s->rx_base;
        if (p >= base && p < base + s->size) {
            in_slab = 1;
            break;
        }
    }
    pthread_mutex_unlock(&bm_jit_slab_mu);
    if (in_slab) {
        /* Safe no-op for slab-owned pointers: prevents UAF during active JIT fibers */
        return;
    }
    size_t sz = (size_t)((len + 4095ULL) & ~4095ULL);
    munmap((void *)p, sz);
}

/* =========================================================================
 * 64-Slot Re-entrant 512 KiB BmJitFiber + Host Call Trampoline (Task 113 / W3 T26)
 * ========================================================================= */
#define BM_JIT_MAX_FIBERS   64
#define BM_JIT_FIBER_STACK  (512 * 1024)

typedef struct {
    BmJitCtx *active_ctx;  /* offset 0: read by bm_jit_enter_fiber_asm on normal JIT return */
    uint8_t  *stack_mem;
    int       in_use;
} BmJitFiberSlot;

static _Thread_local BmJitFiberSlot bm_jit_fibers[BM_JIT_MAX_FIBERS];

#if defined(__x86_64__) && !defined(_WIN32)
extern uint64_t bm_jit_enter_fiber_asm(uint64_t entry_ptr, BmJitCtx *ctx, void *fiber_top, BmJitFiberSlot *slot);
extern uint64_t bm_jit_resume_fiber_asm(BmJitCtx *ctx);
extern void bm_jit_host_trampoline(void);

__asm__(
    ".pushsection .text\n"
    ".p2align 4\n"
    ".type bm_jit_enter_fiber_asm, @function\n"
    "bm_jit_enter_fiber_asm:\n"
    "  pushq %rbx\n"
    "  pushq %rbp\n"
    "  pushq %r12\n"
    "  pushq %r13\n"
    "  pushq %r14\n"
    "  pushq %r15\n"
    "  movq %rsp, 232(%rsi)\n"
    "  movq %rdx, %rsp\n"
    "  movq %rcx, %r12\n"
    "  movq %rdi, %rax\n"
    "  movq %rsi, %rdi\n"
    "  call *%rax\n"
    "  movq (%r12), %rdx\n"
    "  movq 232(%rdx), %rsp\n"
    "  popq %r15\n"
    "  popq %r14\n"
    "  popq %r13\n"
    "  popq %r12\n"
    "  popq %rbp\n"
    "  popq %rbx\n"
    "  ret\n"
    ".size bm_jit_enter_fiber_asm, .-bm_jit_enter_fiber_asm\n"

    ".p2align 4\n"
    ".type bm_jit_host_trampoline, @function\n"
    "bm_jit_host_trampoline:\n"
    "  movq %r14, %rax\n"
    "  subq 216(%r12), %rax\n"
    "  pushq %rax\n"
    "  movq %rax, 16(%r12)\n"
    "  movq %rsp, 224(%r12)\n"
    "  movq 232(%r12), %rsp\n"
    "  movl $4, %eax\n"
    "  popq %r15\n"
    "  popq %r14\n"
    "  popq %r13\n"
    "  popq %r12\n"
    "  popq %rbp\n"
    "  popq %rbx\n"
    "  ret\n"
    ".size bm_jit_host_trampoline, .-bm_jit_host_trampoline\n"

    ".p2align 4\n"
    ".type bm_jit_resume_fiber_asm, @function\n"
    "bm_jit_resume_fiber_asm:\n"
    "  pushq %rbx\n"
    "  pushq %rbp\n"
    "  pushq %r12\n"
    "  pushq %r13\n"
    "  pushq %r14\n"
    "  pushq %r15\n"
    "  movq %rsp, 232(%rdi)\n"
    "  movq %rdi, %r12\n"
    "  cmpq $2, 240(%r12)\n"
    "  je .Lbm_jit_resume_handler\n"
    "  movq 224(%r12), %rsp\n"
    "  popq %r14\n"
    "  addq 216(%r12), %r14\n"
    "  movq 0(%r12), %rbp\n"
    "  movq 8(%r12), %rbx\n"
    "  shlq $3, %rbx\n"
    "  addq %rbp, %rbx\n"
    "  movq 24(%r12), %r13\n"
    "  movq 40(%r12), %r15\n"
    "  movq 64(%r12), %rax\n"
    "  cmpq $0, 240(%r12)\n"
    "  jne .Lbm_jit_resume_nl\n"
    "  clc\n"
    "  ret\n"
    ".Lbm_jit_resume_nl:\n"
    "  stc\n"
    "  ret\n"
    ".Lbm_jit_resume_handler:\n"
    "  movq 224(%r12), %rsp\n"
    "  movq 216(%r12), %r14\n"
    "  addq 208(%r12), %r14\n"
    "  movq 0(%r12), %rbp\n"
    "  movq 8(%r12), %rbx\n"
    "  shlq $3, %rbx\n"
    "  addq %rbp, %rbx\n"
    "  movq 24(%r12), %r13\n"
    "  movq 40(%r12), %r15\n"
    "  movq 200(%r12), %rax\n"
    "  jmp *%rax\n"
    ".size bm_jit_resume_fiber_asm, .-bm_jit_resume_fiber_asm\n"
    ".popsection\n"
);
#endif

uint64_t bm_abi_jit_enter_fiber(
    uint64_t entry_ptr,
    BmJitCtx *ctx,
    uint64_t *stack,
    uint64_t *consts,
    uint64_t const_base,
    uint8_t *cons,
    uint64_t cons_len,
    uint8_t *syms,
    uint64_t syms_len,
    const uint64_t *cons_free_bits,
    uint64_t cons_free_bits_len,
    uint8_t *specpdl,
    uint64_t specpdl_cap
) {
#if defined(__x86_64__) && !defined(_WIN32)
    int slot = -1;
    for (int i = 0; i < BM_JIT_MAX_FIBERS; i++) {
        if (!bm_jit_fibers[i].in_use) {
            slot = i;
            break;
        }
    }
    if (slot < 0) {
        ctx->fiber_slot = UINT64_MAX;
        return 5ULL; /* JIT_RC_NO_FIBER */
    }
    if (!bm_jit_fibers[slot].stack_mem) {
        size_t guard_sz = 4096ULL;
        void *sm = mmap(NULL, guard_sz + BM_JIT_FIBER_STACK, PROT_READ | PROT_WRITE,
                        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (sm == MAP_FAILED) {
            ctx->fiber_slot = UINT64_MAX;
            return 5ULL;
        }
        (void)mprotect(sm, guard_sz, PROT_NONE);
        bm_jit_fibers[slot].stack_mem = (uint8_t *)sm + guard_sz;
    }
    bm_jit_fibers[slot].in_use = 1;
    bm_jit_fibers[slot].active_ctx = ctx;

    ctx->stack = stack;
    ctx->consts = consts + const_base;
    ctx->consts_base_ptr = (uint64_t)(uintptr_t)consts;
    ctx->cons = cons;
    ctx->cons_len = cons_len;
    ctx->syms = syms;
    ctx->syms_len = syms_len;
    ctx->cons_free_bits = (cons_free_bits_len > 0) ? cons_free_bits : NULL;
    ctx->cons_free_bits_len = cons_free_bits_len;
    ctx->host_trampoline = (uint64_t)(uintptr_t)&bm_jit_host_trampoline;
    ctx->specpdl_ptr = specpdl;
    ctx->specpdl_cap = specpdl_cap;
    ctx->host_nonlocal = 0;
    ctx->fiber_slot = (uint64_t)slot;

    void *fiber_top = (void *)(bm_jit_fibers[slot].stack_mem + BM_JIT_FIBER_STACK);
    uint64_t rc = bm_jit_enter_fiber_asm(entry_ptr, ctx, fiber_top, &bm_jit_fibers[slot]);
    if (rc != 4ULL) {
        bm_jit_fibers[slot].in_use = 0;
        bm_jit_fibers[slot].active_ctx = NULL;
    }
    return rc;
#else
    (void)entry_ptr; (void)ctx; (void)stack; (void)consts; (void)const_base;
    (void)cons; (void)cons_len; (void)syms; (void)syms_len;
    (void)cons_free_bits; (void)cons_free_bits_len; (void)specpdl; (void)specpdl_cap;
    return 5ULL;
#endif
}

uint64_t bm_abi_jit_resume_fiber(
    BmJitCtx *ctx,
    uint64_t *stack,
    uint64_t *consts,
    uint8_t *cons,
    uint64_t cons_len,
    uint8_t *syms,
    uint64_t syms_len,
    const uint64_t *cons_free_bits,
    uint64_t cons_free_bits_len,
    uint8_t *specpdl,
    uint64_t specpdl_cap
) {
#if defined(__x86_64__) && !defined(_WIN32)
    uint64_t slot = ctx->fiber_slot;
    if (slot >= (uint64_t)BM_JIT_MAX_FIBERS || !bm_jit_fibers[slot].in_use) return 0ULL;
    bm_jit_fibers[slot].active_ctx = ctx;

    ctx->stack = stack;
    ctx->consts_base_ptr = (uint64_t)(uintptr_t)consts;
    ctx->cons = cons;
    ctx->cons_len = cons_len;
    ctx->syms = syms;
    ctx->syms_len = syms_len;
    ctx->cons_free_bits = (cons_free_bits_len > 0) ? cons_free_bits : NULL;
    ctx->cons_free_bits_len = cons_free_bits_len;
    ctx->host_trampoline = (uint64_t)(uintptr_t)&bm_jit_host_trampoline;
    ctx->specpdl_ptr = specpdl;
    ctx->specpdl_cap = specpdl_cap;

    uint64_t rc = bm_jit_resume_fiber_asm(ctx);
    if (rc != 4ULL) {
        bm_jit_fibers[slot].in_use = 0;
        bm_jit_fibers[slot].active_ctx = NULL;
    }
    return rc;
#else
    (void)ctx; (void)stack; (void)consts; (void)cons; (void)cons_len;
    (void)syms; (void)syms_len; (void)cons_free_bits; (void)cons_free_bits_len;
    (void)specpdl; (void)specpdl_cap;
    return 0ULL;
#endif
}

void bm_abi_jit_abort_fiber(uint64_t slot) {
    if (slot < (uint64_t)BM_JIT_MAX_FIBERS) {
        bm_jit_fibers[slot].in_use = 0;
        bm_jit_fibers[slot].active_ctx = NULL;
    }
}

uint64_t bm_abi_u64_slice_ptr(const uint64_t *p) {
    return (uint64_t)(uintptr_t)p;
}

uint64_t bm_abi_u32_slice_ptr(const uint32_t *p) {
    return (uint64_t)(uintptr_t)p;
}

uint64_t bm_abi_u8_slice_ptr(const uint8_t *p) {
    return (uint64_t)(uintptr_t)p;
}

void bm_abi_ht_sync_slot(
    const uint8_t *ctrl,
    const uint64_t *keys,
    const uint64_t *vals,
    const uint32_t *seq,
    uint64_t seq_nonempty,
    uint64_t *ht_jit,
    uint64_t base
) {
    ht_jit[base]     = (uint64_t)(uintptr_t)ctrl;
    ht_jit[base + 1] = (uint64_t)(uintptr_t)keys;
    ht_jit[base + 2] = (uint64_t)(uintptr_t)vals;
    ht_jit[base + 3] = seq_nonempty ? (uint64_t)(uintptr_t)seq : 0ULL;
}

uint64_t bm_abi_jit_exec(
    uint64_t entry_ptr,
    BmJitCtx *ctx,
    uint64_t *stack,
    uint64_t *consts,
    uint64_t const_base,
    uint8_t *cons,
    uint64_t cons_len,
    uint8_t *syms,
    uint64_t syms_len
) {
    ctx->stack = stack;
    ctx->consts = consts + const_base;
    ctx->consts_base_ptr = (uint64_t)(uintptr_t)consts;
    ctx->cons = cons;
    ctx->cons_len = cons_len;
    ctx->syms = syms;
    ctx->syms_len = syms_len;
    typedef uint64_t (*jit_fn_t)(BmJitCtx *);
    jit_fn_t fn = (jit_fn_t)(uintptr_t)entry_ptr;
    return fn(ctx);
}

uint64_t bm_abi_jit_exec_fast(
    uint64_t entry_ptr,
    BmJitCtx *ctx,
    uint64_t *stack,
    uint64_t *consts,
    uint8_t *cons,
    uint8_t *syms
) {
    /* Safe data-pointer query mode (`entry_ptr == 0`): returns raw `stack` slice address without jumping. */
    if (entry_ptr == 0ULL) {
        return (uint64_t)(uintptr_t)stack;
    }
    ctx->stack = stack;
    ctx->consts = consts + ctx->cons_len;
    ctx->consts_base_ptr = (uint64_t)(uintptr_t)consts;
    ctx->cons = cons;
    ctx->syms = syms;
    typedef uint64_t (*jit_fn_t)(BmJitCtx *);
    return ((jit_fn_t)(uintptr_t)entry_ptr)(ctx);
}

uint64_t bm_abi_jit_exec_cons(
    uint64_t entry_ptr,
    BmJitCtx *ctx,
    uint64_t *stack,
    uint64_t *consts,
    uint64_t const_base,
    uint8_t *cons,
    uint64_t cons_len,
    uint8_t *syms,
    uint64_t syms_len,
    const uint64_t *cons_free_bits,
    uint64_t cons_free_bits_len
) {
    ctx->stack = stack;
    ctx->consts = consts + const_base;
    ctx->consts_base_ptr = (uint64_t)(uintptr_t)consts;
    ctx->cons = cons;
    ctx->cons_len = cons_len;
    ctx->syms = syms;
    ctx->syms_len = syms_len;
    ctx->cons_free_bits = (cons_free_bits_len > 0) ? cons_free_bits : NULL;
    ctx->cons_free_bits_len = cons_free_bits_len;
    typedef uint64_t (*jit_fn_t)(BmJitCtx *);
    return ((jit_fn_t)(uintptr_t)entry_ptr)(ctx);
}

uint64_t bm_abi_jit_exec_specpdl(
    uint64_t entry_ptr,
    BmJitCtx *ctx,
    uint64_t *stack,
    uint64_t *consts,
    uint64_t const_base,
    uint8_t *cons,
    uint64_t cons_len,
    uint8_t *syms,
    uint64_t syms_len,
    const uint64_t *cons_free_bits,
    uint64_t cons_free_bits_len,
    uint8_t *specpdl,
    uint64_t specpdl_cap
) {
    ctx->stack = stack;
    ctx->consts = consts + const_base;
    ctx->consts_base_ptr = (uint64_t)(uintptr_t)consts;
    ctx->cons = cons;
    ctx->cons_len = cons_len;
    ctx->syms = syms;
    ctx->syms_len = syms_len;
    ctx->cons_free_bits = (cons_free_bits_len > 0) ? cons_free_bits : NULL;
    ctx->cons_free_bits_len = cons_free_bits_len;
    ctx->specpdl_ptr = specpdl;
    ctx->specpdl_cap = specpdl_cap;
    typedef uint64_t (*jit_fn_t)(BmJitCtx *);
    return ((jit_fn_t)(uintptr_t)entry_ptr)(ctx);
}

uint64_t bm_abi_jit_exec_specpdl_fast(
    uint64_t entry_ptr,
    BmJitCtx *ctx,
    uint64_t *stack,
    uint64_t *consts,
    uint64_t const_base,
    uint8_t *cons,
    uint64_t cons_len,
    uint8_t *syms,
    uint64_t syms_len,
    const uint64_t *cons_free_bits,
    uint64_t cons_free_bits_len,
    uint8_t *specpdl,
    uint64_t specpdl_live_len,
    uint64_t specpdl_avail_cap,
    uint8_t *overflow_buf,
    uint64_t entry_stride
) {
    ctx->stack = stack;
    ctx->consts = consts + const_base;
    ctx->consts_base_ptr = (uint64_t)(uintptr_t)consts;
    ctx->cons = cons;
    ctx->cons_len = cons_len;
    ctx->syms = syms;
    ctx->syms_len = syms_len;
    ctx->cons_free_bits = (cons_free_bits_len > 0) ? cons_free_bits : NULL;
    ctx->cons_free_bits_len = cons_free_bits_len;
    ctx->specpdl_ptr = specpdl;
    ctx->specpdl_cap = specpdl_avail_cap;
    typedef uint64_t (*jit_fn_t)(BmJitCtx *);
    uint64_t rc = ((jit_fn_t)(uintptr_t)entry_ptr)(ctx);
    if (ctx->specpdl_len > specpdl_live_len) {
        uint64_t extra = ctx->specpdl_len - specpdl_live_len;
        if (extra > 32ULL) extra = 32ULL;
        memcpy(overflow_buf, specpdl + specpdl_live_len * entry_stride, extra * entry_stride);
    }
    return rc;
}

uint64_t bm_abi_jit_exec_fast_cons(
    uint64_t entry_ptr,
    BmJitCtx *ctx,
    uint64_t *stack,
    uint64_t *consts,
    uint8_t *cons,
    uint8_t *syms,
    const uint64_t *cons_free_bits,
    uint64_t cons_free_bits_len
) {
    ctx->stack = stack;
    ctx->consts = consts + ctx->cons_len;
    ctx->consts_base_ptr = (uint64_t)(uintptr_t)consts;
    ctx->cons = cons;
    ctx->syms = syms;
    ctx->cons_free_bits = (cons_free_bits_len > 0) ? cons_free_bits : NULL;
    ctx->cons_free_bits_len = cons_free_bits_len;
    typedef uint64_t (*jit_fn_t)(BmJitCtx *);
    return ((jit_fn_t)(uintptr_t)entry_ptr)(ctx);
}

int32_t bm_abi_inotify_init(void) {
#ifdef __linux__
    return inotify_init1(IN_NONBLOCK | IN_CLOEXEC);
#else
    return -1;
#endif
}

void bm_abi_inotify_close(int32_t ifd) {
#ifdef __linux__
    if (ifd >= 0) close(ifd);
#else
    (void)ifd;
#endif
}

int32_t bm_abi_inotify_poll(int32_t ifd, int32_t wait_ms) {
#ifdef __linux__
    if (ifd < 0) return -1;
    struct pollfd pfd;
    pfd.fd = ifd;
    pfd.events = POLLIN;
    pfd.revents = 0;
    return poll(&pfd, 1, wait_ms);
#else
    (void)ifd; (void)wait_ms;
    return -1;
#endif
}

int32_t bm_abi_inotify_rm_watch(int32_t ifd, int32_t wd) {
#ifdef __linux__
    if (ifd < 0 || wd < 0) return -1;
    return inotify_rm_watch(ifd, wd);
#else
    (void)ifd; (void)wd;
    return -1;
#endif
}

int32_t bm_abi_inotify_add_watch(int32_t ifd, const uint8_t *path, uint64_t path_len, uint32_t mask) {
#ifdef __linux__
    if (ifd < 0 || !path || path_len == 0) return -1;
    if (path_len < 4096) {
        char buf[4096];
        memcpy(buf, path, (size_t)path_len);
        buf[path_len] = '\0';
        return inotify_add_watch(ifd, buf, mask);
    }
    char *heap = (char *)malloc((size_t)path_len + 1);
    if (!heap) return -1;
    memcpy(heap, path, (size_t)path_len);
    heap[path_len] = '\0';
    int32_t wd = inotify_add_watch(ifd, heap, mask);
    free(heap);
    return wd;
#else
    (void)ifd; (void)path; (void)path_len; (void)mask;
    return -1;
#endif
}

/* =========================================================================
 * System & Daemon Helpers (`cli/daemon.blood`)
 * ========================================================================= */

uint32_t bm_abi_getuid(void) {
    return (uint32_t)getuid();
}

int32_t bm_abi_getpid(void) {
    return (int32_t)getpid();
}

int32_t bm_abi_chmod_path(const uint8_t *path, uint64_t path_len, uint32_t mode) {
    if (!path || path_len == 0 || path_len >= 4096) return -1;
    char buf[4096];
    memcpy(buf, path, (size_t)path_len);
    buf[path_len] = '\0';
    return chmod(buf, (mode_t)mode) == 0 ? 0 : -1;
}

int32_t bm_abi_statvfs(const uint8_t *path, uint64_t path_len,
                       uint64_t *out_total, uint64_t *out_free, uint64_t *out_avail) {
    if (!path || path_len == 0 || path_len >= 4096) return -1;
    char buf[4096];
    memcpy(buf, path, (size_t)path_len);
    buf[path_len] = '\0';
    struct statvfs st;
    if (statvfs(buf, &st) != 0) return -1;
    uint64_t unit = st.f_frsize ? (uint64_t)st.f_frsize : (uint64_t)st.f_bsize;
    if (out_total) *out_total = (uint64_t)st.f_blocks * unit;
    if (out_free)  *out_free  = (uint64_t)st.f_bfree * unit;
    if (out_avail) *out_avail = (uint64_t)st.f_bavail * unit;
    return 0;
}

uint32_t bm_abi_set_umask(uint32_t mask) {
    pthread_mutex_lock(&g_umask_mu);
    uint32_t prev = (uint32_t)umask((mode_t)(mask & 0777u));
    pthread_mutex_unlock(&g_umask_mu);
    return prev;
}

int32_t bm_abi_daemon_fork(void) {
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (pid > 0) return (int32_t)pid;
    (void)setsid();
    int devnull = open("/dev/null", O_RDWR);
    if (devnull >= 0) {
        (void)dup2(devnull, STDIN_FILENO);
        (void)dup2(devnull, STDOUT_FILENO);
        (void)dup2(devnull, STDERR_FILENO);
        if (devnull > 2) close(devnull);
    }
    return 0;
}

/* =========================================================================
 * Dynamic `libtree-sitter` C Bridge (`treesit.c`, zero hard link dep)
 * ========================================================================= */

typedef struct { uint32_t row; uint32_t column; } BmTsPoint;
typedef struct {
    BmTsPoint start_point;
    BmTsPoint end_point;
    uint32_t start_byte;
    uint32_t end_byte;
} BmTsRange;
typedef uint32_t (*BmTsDecodeFn)(const uint8_t *string, uint32_t length, int32_t *code_point);
typedef struct {
    void *payload;
    const char *(*read)(void *payload, uint32_t byte_index, BmTsPoint position, uint32_t *bytes_read);
    uint32_t encoding;
    BmTsDecodeFn decode;
} BmTsInput;
typedef struct {
    uint32_t start_byte;
    uint32_t old_end_byte;
    uint32_t new_end_byte;
    BmTsPoint start_point;
    BmTsPoint old_end_point;
    BmTsPoint new_end_point;
} BmTsInputEdit;
typedef struct {
    uint32_t context[4];
    const void *id;
    const void *tree;
} BmTsNode;
typedef struct {
    const void *tree;
    const void *id;
    uint32_t context[3];
} BmTsTreeCursor;
typedef struct {
    BmTsNode node;
    uint32_t index;
} BmTsQueryCapture;
typedef struct {
    uint32_t id;
    uint16_t pattern_index;
    uint16_t capture_count;
    const BmTsQueryCapture *captures;
} BmTsQueryMatch;
typedef struct {
    uint32_t type;
    uint32_t value_id;
} BmTsQueryPredicateStep;

static pthread_once_t bm_ts_once = PTHREAD_ONCE_INIT;
static int bm_ts_loaded = 0;
static void *bm_ts_handle = NULL;
static void *(*p_ts_parser_new)(void) = NULL;
static void (*p_ts_parser_delete)(void *) = NULL;
static bool (*p_ts_parser_set_language)(void *, const void *) = NULL;
static const void *(*p_ts_parser_language)(const void *) = NULL;
static bool (*p_ts_parser_set_included_ranges)(void *, const BmTsRange *, uint32_t) = NULL;
static void *(*p_ts_parser_parse)(void *, const void *, BmTsInput) = NULL;
static void *(*p_ts_parser_parse_string)(void *, const void *, const char *, uint32_t) = NULL;
static void (*p_ts_tree_delete)(void *) = NULL;
static void (*p_ts_tree_edit)(void *, const BmTsInputEdit *) = NULL;
static BmTsNode (*p_ts_tree_root_node)(const void *) = NULL;
static BmTsRange *(*p_ts_tree_get_changed_ranges)(const void *, const void *, uint32_t *) = NULL;
static uint32_t (*p_ts_language_abi_version)(const void *) = NULL;
static uint32_t (*p_ts_language_version)(const void *) = NULL;
static uint32_t (*p_ts_node_start_byte)(BmTsNode) = NULL;
static uint32_t (*p_ts_node_end_byte)(BmTsNode) = NULL;
static bool (*p_ts_node_is_null)(BmTsNode) = NULL;
static bool (*p_ts_node_is_named)(BmTsNode) = NULL;
static bool (*p_ts_node_is_missing)(BmTsNode) = NULL;
static bool (*p_ts_node_is_extra)(BmTsNode) = NULL;
static bool (*p_ts_node_has_error)(BmTsNode) = NULL;
static uint32_t (*p_ts_node_child_count)(BmTsNode) = NULL;
static uint32_t (*p_ts_node_named_child_count)(BmTsNode) = NULL;
static const char *(*p_ts_node_type)(BmTsNode) = NULL;
static char *(*p_ts_node_string)(BmTsNode) = NULL;
static bool (*p_ts_node_eq)(BmTsNode, BmTsNode) = NULL;
static BmTsNode (*p_ts_node_parent)(BmTsNode) = NULL;
static BmTsNode (*p_ts_node_child)(BmTsNode, uint32_t) = NULL;
static BmTsNode (*p_ts_node_named_child)(BmTsNode, uint32_t) = NULL;
static BmTsNode (*p_ts_node_next_sibling)(BmTsNode) = NULL;
static BmTsNode (*p_ts_node_next_named_sibling)(BmTsNode) = NULL;
static BmTsNode (*p_ts_node_prev_sibling)(BmTsNode) = NULL;
static BmTsNode (*p_ts_node_prev_named_sibling)(BmTsNode) = NULL;
static BmTsNode (*p_ts_node_child_by_field_name)(BmTsNode, const char *, uint32_t) = NULL;
static BmTsNode (*p_ts_node_descendant_for_byte_range)(BmTsNode, uint32_t, uint32_t) = NULL;
static BmTsNode (*p_ts_node_named_descendant_for_byte_range)(BmTsNode, uint32_t, uint32_t) = NULL;
static BmTsNode (*p_ts_node_first_child_for_byte)(BmTsNode, uint32_t) = NULL;
static const char *(*p_ts_node_field_name_for_child)(BmTsNode, uint32_t) = NULL;
static BmTsTreeCursor (*p_ts_tree_cursor_new)(BmTsNode) = NULL;
static void (*p_ts_tree_cursor_delete)(BmTsTreeCursor *) = NULL;
static BmTsNode (*p_ts_tree_cursor_current_node)(const BmTsTreeCursor *) = NULL;
static bool (*p_ts_tree_cursor_goto_parent)(BmTsTreeCursor *) = NULL;
static bool (*p_ts_tree_cursor_goto_first_child)(BmTsTreeCursor *) = NULL;
static bool (*p_ts_tree_cursor_goto_next_sibling)(BmTsTreeCursor *) = NULL;
static bool (*p_ts_tree_cursor_goto_prev_sibling)(BmTsTreeCursor *) = NULL;
static int64_t (*p_ts_tree_cursor_goto_first_child_for_byte)(BmTsTreeCursor *, uint32_t) = NULL;
static bool (*p_ts_tree_cursor_goto_last_child)(BmTsTreeCursor *) = NULL;
static void *(*p_ts_query_new)(const void *, const char *, uint32_t, uint32_t *, uint32_t *) = NULL;
static void (*p_ts_query_delete)(void *) = NULL;
static uint32_t (*p_ts_query_pattern_count)(const void *) = NULL;
static const BmTsQueryPredicateStep *(*p_ts_query_predicates_for_pattern)(const void *, uint32_t, uint32_t *) = NULL;
static const char *(*p_ts_query_capture_name_for_id)(const void *, uint32_t, uint32_t *) = NULL;
static const char *(*p_ts_query_string_value_for_id)(const void *, uint32_t, uint32_t *) = NULL;
static void *(*p_ts_query_cursor_new)(void) = NULL;
static void (*p_ts_query_cursor_delete)(void *) = NULL;
static void (*p_ts_query_cursor_exec)(void *, const void *, BmTsNode) = NULL;
static void (*p_ts_query_cursor_set_byte_range)(void *, uint32_t, uint32_t) = NULL;
static bool (*p_ts_query_cursor_next_match)(void *, BmTsQueryMatch *) = NULL;

static void bm_ts_init_once(void) {
    const char *cands[] = {
        "libtree-sitter.so.0.26",
        "libtree-sitter.so.0.25",
        "libtree-sitter.so.0",
        "libtree-sitter.so",
        NULL
    };
    for (int i = 0; cands[i]; i++) {
        bm_ts_handle = dlopen(cands[i], RTLD_LAZY | RTLD_LOCAL);
        if (bm_ts_handle) break;
    }
    if (!bm_ts_handle) {
        bm_ts_loaded = -1;
        return;
    }
#define TS_SYM(var, name) do { *(void **)(&(var)) = dlsym(bm_ts_handle, name); } while (0)
    TS_SYM(p_ts_parser_new, "ts_parser_new");
    TS_SYM(p_ts_parser_delete, "ts_parser_delete");
    TS_SYM(p_ts_parser_set_language, "ts_parser_set_language");
    TS_SYM(p_ts_parser_language, "ts_parser_language");
    TS_SYM(p_ts_parser_set_included_ranges, "ts_parser_set_included_ranges");
    TS_SYM(p_ts_parser_parse, "ts_parser_parse");
    TS_SYM(p_ts_parser_parse_string, "ts_parser_parse_string");
    TS_SYM(p_ts_tree_delete, "ts_tree_delete");
    TS_SYM(p_ts_tree_edit, "ts_tree_edit");
    TS_SYM(p_ts_tree_root_node, "ts_tree_root_node");
    TS_SYM(p_ts_tree_get_changed_ranges, "ts_tree_get_changed_ranges");
    TS_SYM(p_ts_language_abi_version, "ts_language_abi_version");
    TS_SYM(p_ts_language_version, "ts_language_version");
    TS_SYM(p_ts_node_start_byte, "ts_node_start_byte");
    TS_SYM(p_ts_node_end_byte, "ts_node_end_byte");
    TS_SYM(p_ts_node_is_null, "ts_node_is_null");
    TS_SYM(p_ts_node_is_named, "ts_node_is_named");
    TS_SYM(p_ts_node_is_missing, "ts_node_is_missing");
    TS_SYM(p_ts_node_is_extra, "ts_node_is_extra");
    TS_SYM(p_ts_node_has_error, "ts_node_has_error");
    TS_SYM(p_ts_node_child_count, "ts_node_child_count");
    TS_SYM(p_ts_node_named_child_count, "ts_node_named_child_count");
    TS_SYM(p_ts_node_type, "ts_node_type");
    TS_SYM(p_ts_node_string, "ts_node_string");
    TS_SYM(p_ts_node_eq, "ts_node_eq");
    TS_SYM(p_ts_node_parent, "ts_node_parent");
    TS_SYM(p_ts_node_child, "ts_node_child");
    TS_SYM(p_ts_node_named_child, "ts_node_named_child");
    TS_SYM(p_ts_node_next_sibling, "ts_node_next_sibling");
    TS_SYM(p_ts_node_next_named_sibling, "ts_node_next_named_sibling");
    TS_SYM(p_ts_node_prev_sibling, "ts_node_prev_sibling");
    TS_SYM(p_ts_node_prev_named_sibling, "ts_node_prev_named_sibling");
    TS_SYM(p_ts_node_child_by_field_name, "ts_node_child_by_field_name");
    TS_SYM(p_ts_node_descendant_for_byte_range, "ts_node_descendant_for_byte_range");
    TS_SYM(p_ts_node_named_descendant_for_byte_range, "ts_node_named_descendant_for_byte_range");
    TS_SYM(p_ts_node_first_child_for_byte, "ts_node_first_child_for_byte");
    TS_SYM(p_ts_node_field_name_for_child, "ts_node_field_name_for_child");
    TS_SYM(p_ts_tree_cursor_new, "ts_tree_cursor_new");
    TS_SYM(p_ts_tree_cursor_delete, "ts_tree_cursor_delete");
    TS_SYM(p_ts_tree_cursor_current_node, "ts_tree_cursor_current_node");
    TS_SYM(p_ts_tree_cursor_goto_parent, "ts_tree_cursor_goto_parent");
    TS_SYM(p_ts_tree_cursor_goto_first_child, "ts_tree_cursor_goto_first_child");
    TS_SYM(p_ts_tree_cursor_goto_next_sibling, "ts_tree_cursor_goto_next_sibling");
    TS_SYM(p_ts_tree_cursor_goto_prev_sibling, "ts_tree_cursor_goto_previous_sibling");
    TS_SYM(p_ts_tree_cursor_goto_first_child_for_byte, "ts_tree_cursor_goto_first_child_for_byte");
    TS_SYM(p_ts_tree_cursor_goto_last_child, "ts_tree_cursor_goto_last_child");
    TS_SYM(p_ts_query_new, "ts_query_new");
    TS_SYM(p_ts_query_delete, "ts_query_delete");
    TS_SYM(p_ts_query_pattern_count, "ts_query_pattern_count");
    TS_SYM(p_ts_query_predicates_for_pattern, "ts_query_predicates_for_pattern");
    TS_SYM(p_ts_query_capture_name_for_id, "ts_query_capture_name_for_id");
    TS_SYM(p_ts_query_string_value_for_id, "ts_query_string_value_for_id");
    TS_SYM(p_ts_query_cursor_new, "ts_query_cursor_new");
    TS_SYM(p_ts_query_cursor_delete, "ts_query_cursor_delete");
    TS_SYM(p_ts_query_cursor_exec, "ts_query_cursor_exec");
    TS_SYM(p_ts_query_cursor_set_byte_range, "ts_query_cursor_set_byte_range");
    TS_SYM(p_ts_query_cursor_next_match, "ts_query_cursor_next_match");
#undef TS_SYM
    if (!p_ts_parser_new || !p_ts_tree_root_node || !p_ts_query_new) {
        bm_ts_loaded = -1;
        return;
    }
    bm_ts_loaded = 1;
}

static int bm_ts_ensure(void) {
    (void)pthread_once(&bm_ts_once, bm_ts_init_once);
    return bm_ts_loaded > 0 ? 1 : 0;
}

static void bm_copy_cstr(const char *s, uint8_t *dst, uint64_t cap, uint64_t *out_len) {
    if (!s) { if (out_len) *out_len = 0; return; }
    uint64_t n = (uint64_t)strlen(s);
    if (out_len) *out_len = n;
    if (dst && cap > 0) {
        uint64_t cp = n < cap ? n : cap;
        memcpy(dst, s, (size_t)cp);
    }
}

static BmTsNode bm_unpack_tsnode(const uint8_t *buf, uint64_t len) {
    BmTsNode n;
    memset(&n, 0, sizeof(n));
    if (buf && len >= 32) {
        memcpy(&n.context[0], buf + 0, 4);
        memcpy(&n.context[1], buf + 4, 4);
        memcpy(&n.context[2], buf + 8, 4);
        memcpy(&n.context[3], buf + 12, 4);
        uint64_t id_u = 0, tr_u = 0;
        memcpy(&id_u, buf + 16, 8);
        memcpy(&tr_u, buf + 24, 8);
        n.id = (const void *)(uintptr_t)id_u;
        n.tree = (const void *)(uintptr_t)tr_u;
    }
    return n;
}

static void bm_pack_tsnode(BmTsNode n, uint8_t *buf, uint64_t len) {
    if (!buf || len < 32) return;
    memcpy(buf + 0, &n.context[0], 4);
    memcpy(buf + 4, &n.context[1], 4);
    memcpy(buf + 8, &n.context[2], 4);
    memcpy(buf + 12, &n.context[3], 4);
    uint64_t id_u = (uint64_t)(uintptr_t)n.id;
    uint64_t tr_u = (uint64_t)(uintptr_t)n.tree;
    memcpy(buf + 16, &id_u, 8);
    memcpy(buf + 24, &tr_u, 8);
}

int32_t bm_abi_ts_available(void) {
    return bm_ts_ensure();
}

uint32_t bm_abi_ts_abi_version(int32_t min_compat) {
    if (!bm_ts_ensure()) return 0;
    if (min_compat) return 13u;
    return p_ts_language_abi_version ? 15u : 14u;
}

int32_t bm_abi_ts_load_language(
    const uint8_t *lib_path, uint64_t lib_len,
    const uint8_t *sym_name, uint64_t sym_len,
    uint64_t *out_lang, uint32_t *out_abi,
    uint8_t *real_buf, uint64_t real_cap, uint64_t *real_len,
    uint8_t *err_buf, uint64_t err_cap, uint64_t *err_len
) {
    if (out_lang) *out_lang = 0;
    if (out_abi) *out_abi = 0;
    if (real_len) *real_len = 0;
    if (err_len) *err_len = 0;
    if (!bm_ts_ensure()) return -4;
    if (!lib_path || lib_len == 0 || lib_len >= 4096 || !sym_name || sym_len == 0 || sym_len >= 512) {
        bm_copy_cstr("Invalid library or symbol name", err_buf, err_cap, err_len);
        return -1;
    }
    char pbuf[4096], sbuf[512];
    memcpy(pbuf, lib_path, (size_t)lib_len); pbuf[lib_len] = '\0';
    memcpy(sbuf, sym_name, (size_t)sym_len); sbuf[sym_len] = '\0';
    pthread_mutex_lock(&g_dlopen_mu);
    dlerror();
    void *h = dlopen(pbuf, RTLD_LAZY | RTLD_LOCAL);
    if (!h) {
        const char *e = dlerror();
        bm_copy_cstr(e ? e : "Cannot open shared object", err_buf, err_cap, err_len);
        pthread_mutex_unlock(&g_dlopen_mu);
        return -1;
    }
    typedef const void *(*lang_fn_t)(void);
    lang_fn_t fn = NULL;
    dlerror();
    *(void **)(&fn) = dlsym(h, sbuf);
    if (!fn) {
        const char *e = dlerror();
        bm_copy_cstr(e ? e : "Cannot find language symbol", err_buf, err_cap, err_len);
        dlclose(h);
        pthread_mutex_unlock(&g_dlopen_mu);
        return -2;
    }
    pthread_mutex_unlock(&g_dlopen_mu);
    const void *lang = fn();
    if (!lang) {
        bm_copy_cstr("Language function returned NULL", err_buf, err_cap, err_len);
        return -2;
    }
    uint32_t abi = p_ts_language_abi_version ? p_ts_language_abi_version(lang)
                 : (p_ts_language_version ? p_ts_language_version(lang) : 14u);
    if (out_abi) *out_abi = abi;
    Dl_info dli;
    if (dladdr((void *)fn, &dli) && dli.dli_fname) {
        bm_copy_cstr(dli.dli_fname, real_buf, real_cap, real_len);
    } else {
        bm_copy_cstr(pbuf, real_buf, real_cap, real_len);
    }
    uint32_t min_v = 13u;
    uint32_t max_v = p_ts_language_abi_version ? 15u : 14u;
    if (abi < min_v || abi > max_v) {
        return -3;
    }
    if (out_lang) *out_lang = (uint64_t)(uintptr_t)lang;
    return 0;
}

uint64_t bm_abi_ts_parser_new(uint64_t lang_ptr) {
    if (!bm_ts_ensure() || lang_ptr == 0) return 0;
    void *p = p_ts_parser_new();
    if (!p) return 0;
    if (!p_ts_parser_set_language(p, (const void *)(uintptr_t)lang_ptr)) {
        p_ts_parser_delete(p);
        return 0;
    }
    return (uint64_t)(uintptr_t)p;
}

void bm_abi_ts_parser_delete(uint64_t parser_ptr) {
    if (bm_ts_ensure() && parser_ptr != 0) {
        p_ts_parser_delete((void *)(uintptr_t)parser_ptr);
    }
}

uint64_t bm_abi_ts_parser_language(uint64_t parser_ptr) {
    if (!bm_ts_ensure() || parser_ptr == 0) return 0;
    return (uint64_t)(uintptr_t)p_ts_parser_language((const void *)(uintptr_t)parser_ptr);
}

int32_t bm_abi_ts_parser_set_ranges(uint64_t parser_ptr, const uint8_t *buf, uint64_t buf_len, uint32_t count) {
    if (!bm_ts_ensure() || parser_ptr == 0) return 0;
    if (count == 0) {
        return p_ts_parser_set_included_ranges((void *)(uintptr_t)parser_ptr, NULL, 0) ? 1 : 0;
    }
    if (!buf || (uint64_t)count * 8 > buf_len) return 0;
    BmTsRange *rs = (BmTsRange *)calloc(count, sizeof(BmTsRange));
    if (!rs) return 0;
    for (uint32_t i = 0; i < count; i++) {
        uint32_t s = 0, e = 0;
        memcpy(&s, buf + (uint64_t)i * 8, 4);
        memcpy(&e, buf + (uint64_t)i * 8 + 4, 4);
        rs[i].start_byte = s;
        rs[i].end_byte = e;
        rs[i].start_point.row = 0;
        rs[i].start_point.column = s;
        rs[i].end_point.row = 0;
        rs[i].end_point.column = e;
    }
    bool ok = p_ts_parser_set_included_ranges((void *)(uintptr_t)parser_ptr, rs, count);
    free(rs);
    return ok ? 1 : 0;
}

uint64_t bm_abi_ts_parser_parse_string(uint64_t parser_ptr, uint64_t old_tree, const uint8_t *text, uint64_t text_len) {
    if (!bm_ts_ensure() || parser_ptr == 0) return 0;
    const char *s = text ? (const char *)text : "";
    void *t = p_ts_parser_parse_string(
        (void *)(uintptr_t)parser_ptr,
        (const void *)(uintptr_t)old_tree,
        s,
        (uint32_t)text_len
    );
    return (uint64_t)(uintptr_t)t;
}

typedef struct {
    const uint8_t *s1;
    uint32_t l1;
    const uint8_t *s2;
    uint32_t l2;
} BmGapInputPayload;

static const char *bm_ts_gap_read(void *payload, uint32_t byte_index, BmTsPoint position, uint32_t *bytes_read) {
    (void)position;
    const BmGapInputPayload *p = (const BmGapInputPayload *)payload;
    if (byte_index < p->l1) {
        *bytes_read = p->l1 - byte_index;
        return (const char *)(p->s1 + byte_index);
    }
    uint32_t off2 = byte_index - p->l1;
    if (off2 < p->l2) {
        *bytes_read = p->l2 - off2;
        return (const char *)(p->s2 + off2);
    }
    *bytes_read = 0;
    return "";
}

uint64_t bm_abi_ts_parser_parse_gap(
    uint64_t parser_ptr,
    uint64_t old_tree,
    const uint8_t *seg1, uint64_t seg1_len,
    const uint8_t *seg2, uint64_t seg2_len
) {
    if (!bm_ts_ensure() || parser_ptr == 0) return 0;
    if (seg1_len > (uint64_t)UINT32_MAX || seg2_len > (uint64_t)UINT32_MAX ||
        seg1_len + seg2_len > (uint64_t)UINT32_MAX) {
        return 0;
    }
    if (!p_ts_parser_parse) {
        if (seg2_len == 0) {
            return bm_abi_ts_parser_parse_string(parser_ptr, old_tree, seg1, seg1_len);
        }
        return 0;
    }
    BmGapInputPayload pl;
    pl.s1 = seg1 ? seg1 : (const uint8_t *)"";
    pl.l1 = (uint32_t)seg1_len;
    pl.s2 = seg2 ? seg2 : (const uint8_t *)"";
    pl.l2 = (uint32_t)seg2_len;
    BmTsInput inp;
    inp.payload = &pl;
    inp.read = bm_ts_gap_read;
    inp.encoding = 0u; /* TSInputEncodingUTF8 */
    inp.decode = NULL;
    void *t = p_ts_parser_parse(
        (void *)(uintptr_t)parser_ptr,
        (const void *)(uintptr_t)old_tree,
        inp
    );
    return (uint64_t)(uintptr_t)t;
}

void bm_abi_ts_tree_delete(uint64_t tree_ptr) {
    if (bm_ts_ensure() && tree_ptr != 0) {
        p_ts_tree_delete((void *)(uintptr_t)tree_ptr);
    }
}

void bm_abi_ts_tree_edit(
    uint64_t tree_ptr,
    uint32_t start_byte, uint32_t old_end_byte, uint32_t new_end_byte,
    uint32_t start_row, uint32_t start_col,
    uint32_t old_end_row, uint32_t old_end_col,
    uint32_t new_end_row, uint32_t new_end_col
) {
    if (!bm_ts_ensure() || tree_ptr == 0) return;
    BmTsInputEdit ed;
    ed.start_byte = start_byte;
    ed.old_end_byte = old_end_byte;
    ed.new_end_byte = new_end_byte;
    ed.start_point.row = start_row; ed.start_point.column = start_col;
    ed.old_end_point.row = old_end_row; ed.old_end_point.column = old_end_col;
    ed.new_end_point.row = new_end_row; ed.new_end_point.column = new_end_col;
    p_ts_tree_edit((void *)(uintptr_t)tree_ptr, &ed);
}

int32_t bm_abi_ts_tree_root_node(uint64_t tree_ptr, uint8_t *out_buf, uint64_t out_cap) {
    if (!bm_ts_ensure() || tree_ptr == 0 || !out_buf || out_cap < 32) return 0;
    BmTsNode r = p_ts_tree_root_node((const void *)(uintptr_t)tree_ptr);
    if (p_ts_node_is_null(r)) return 0;
    bm_pack_tsnode(r, out_buf, out_cap);
    return 1;
}

int32_t bm_abi_ts_tree_changed_ranges(
    uint64_t old_tree, uint64_t new_tree,
    uint8_t *out_buf, uint64_t out_cap, uint32_t *out_cnt
) {
    if (out_cnt) *out_cnt = 0;
    if (!bm_ts_ensure() || old_tree == 0 || new_tree == 0) return 0;
    uint32_t len = 0;
    BmTsRange *rs = p_ts_tree_get_changed_ranges((const void *)(uintptr_t)old_tree, (const void *)(uintptr_t)new_tree, &len);
    if (out_cnt) *out_cnt = len;
    if (!rs || len == 0) {
        if (rs) free(rs);
        return 0;
    }
    if ((uint64_t)len * 8 > out_cap) {
        free(rs);
        return -1;
    }
    for (uint32_t i = 0; i < len; i++) {
        memcpy(out_buf + (uint64_t)i * 8, &rs[i].start_byte, 4);
        memcpy(out_buf + (uint64_t)i * 8 + 4, &rs[i].end_byte, 4);
    }
    free(rs);
    return 0;
}

int32_t bm_abi_ts_node_info(
    const uint8_t *node_buf, uint64_t node_len,
    uint32_t *out_sb, uint32_t *out_eb, uint32_t *out_flags,
    uint32_t *out_cc, uint32_t *out_ncc
) {
    if (!bm_ts_ensure()) return -1;
    BmTsNode n = bm_unpack_tsnode(node_buf, node_len);
    if (p_ts_node_is_null(n)) {
        if (out_sb) *out_sb = 0;
        if (out_eb) *out_eb = 0;
        if (out_flags) *out_flags = 1u;
        if (out_cc) *out_cc = 0;
        if (out_ncc) *out_ncc = 0;
        return 0;
    }
    uint32_t fl = 0;
    if (p_ts_node_is_named(n)) fl |= 2u;
    if (p_ts_node_is_missing(n)) fl |= 4u;
    if (p_ts_node_is_extra(n)) fl |= 8u;
    if (p_ts_node_has_error(n)) fl |= 16u;
    if (out_sb) *out_sb = p_ts_node_start_byte(n);
    if (out_eb) *out_eb = p_ts_node_end_byte(n);
    if (out_flags) *out_flags = fl;
    if (out_cc) *out_cc = p_ts_node_child_count(n);
    if (out_ncc) *out_ncc = p_ts_node_named_child_count(n);
    return 0;
}

int32_t bm_abi_ts_node_type(const uint8_t *node_buf, uint64_t node_len, uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (out_len) *out_len = 0;
    if (!bm_ts_ensure()) return -1;
    BmTsNode n = bm_unpack_tsnode(node_buf, node_len);
    if (p_ts_node_is_null(n)) return -1;
    const char *s = p_ts_node_type(n);
    if (!s) return -1;
    bm_copy_cstr(s, out_buf, out_cap, out_len);
    return 0;
}

int32_t bm_abi_ts_node_string(const uint8_t *node_buf, uint64_t node_len, uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (out_len) *out_len = 0;
    if (!bm_ts_ensure()) return -1;
    BmTsNode n = bm_unpack_tsnode(node_buf, node_len);
    if (p_ts_node_is_null(n)) return -1;
    char *s = p_ts_node_string(n);
    if (!s) return -1;
    bm_copy_cstr(s, out_buf, out_cap, out_len);
    free(s);
    return 0;
}

int32_t bm_abi_ts_node_eq(const uint8_t *a_buf, uint64_t a_len, const uint8_t *b_buf, uint64_t b_len) {
    if (!bm_ts_ensure()) return 0;
    BmTsNode a = bm_unpack_tsnode(a_buf, a_len);
    BmTsNode b = bm_unpack_tsnode(b_buf, b_len);
    return p_ts_node_eq(a, b) ? 1 : 0;
}

int32_t bm_abi_ts_node_nav(
    const uint8_t *node_buf, uint64_t node_len,
    int32_t op, uint32_t arg0, uint32_t arg1,
    const uint8_t *field_buf, uint64_t field_len,
    uint8_t *out_buf, uint64_t out_cap
) {
    if (!bm_ts_ensure() || !out_buf || out_cap < 32) return 0;
    BmTsNode n = bm_unpack_tsnode(node_buf, node_len);
    if (p_ts_node_is_null(n)) return 0;
    BmTsNode r;
    memset(&r, 0, sizeof(r));
    switch (op) {
        case 0: if (!p_ts_node_parent) return 0; r = p_ts_node_parent(n); break;
        case 1: if (!p_ts_node_child) return 0; r = p_ts_node_child(n, arg0); break;
        case 2: if (!p_ts_node_named_child) return 0; r = p_ts_node_named_child(n, arg0); break;
        case 3: if (!p_ts_node_next_sibling) return 0; r = p_ts_node_next_sibling(n); break;
        case 4: if (!p_ts_node_next_named_sibling) return 0; r = p_ts_node_next_named_sibling(n); break;
        case 5: if (!p_ts_node_prev_sibling) return 0; r = p_ts_node_prev_sibling(n); break;
        case 6: if (!p_ts_node_prev_named_sibling) return 0; r = p_ts_node_prev_named_sibling(n); break;
        case 7: if (!p_ts_node_child_by_field_name) return 0; r = p_ts_node_child_by_field_name(n, (const char *)field_buf, (uint32_t)field_len); break;
        case 8: if (!p_ts_node_descendant_for_byte_range) return 0; r = p_ts_node_descendant_for_byte_range(n, arg0, arg1); break;
        case 9: if (!p_ts_node_named_descendant_for_byte_range) return 0; r = p_ts_node_named_descendant_for_byte_range(n, arg0, arg1); break;
        case 10: if (!p_ts_node_first_child_for_byte) return 0; r = p_ts_node_first_child_for_byte(n, arg0); break;
        default: return 0;
    }
    if (p_ts_node_is_null(r)) return 0;
    bm_pack_tsnode(r, out_buf, out_cap);
    return 1;
}

int32_t bm_abi_ts_node_field_name_for_child(
    const uint8_t *node_buf, uint64_t node_len, uint32_t idx,
    uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len
) {
    if (out_len) *out_len = 0;
    if (!bm_ts_ensure()) return -1;
    BmTsNode n = bm_unpack_tsnode(node_buf, node_len);
    if (p_ts_node_is_null(n)) return 0;
    const char *s = p_ts_node_field_name_for_child(n, idx);
    if (!s) return 0;
    bm_copy_cstr(s, out_buf, out_cap, out_len);
    return 1;
}

uint64_t bm_abi_ts_cursor_new(const uint8_t *node_buf, uint64_t node_len) {
    if (!bm_ts_ensure()) return 0;
    BmTsNode n = bm_unpack_tsnode(node_buf, node_len);
    if (p_ts_node_is_null(n)) return 0;
    BmTsTreeCursor *c = (BmTsTreeCursor *)malloc(sizeof(BmTsTreeCursor));
    if (!c) return 0;
    *c = p_ts_tree_cursor_new(n);
    return (uint64_t)(uintptr_t)c;
}

void bm_abi_ts_cursor_delete(uint64_t cur_ptr) {
    if (bm_ts_ensure() && cur_ptr != 0) {
        BmTsTreeCursor *c = (BmTsTreeCursor *)(uintptr_t)cur_ptr;
        p_ts_tree_cursor_delete(c);
        free(c);
    }
}

int32_t bm_abi_ts_cursor_op(uint64_t cur_ptr, int32_t op, uint32_t arg, uint8_t *out_buf, uint64_t out_cap) {
    if (!bm_ts_ensure() || cur_ptr == 0) return 0;
    BmTsTreeCursor *c = (BmTsTreeCursor *)(uintptr_t)cur_ptr;
    switch (op) {
        case 0: {
            if (!p_ts_tree_cursor_current_node) return 0;
            BmTsNode n = p_ts_tree_cursor_current_node(c);
            bm_pack_tsnode(n, out_buf, out_cap);
            return p_ts_node_is_null(n) ? 0 : 1;
        }
        case 1: return p_ts_tree_cursor_goto_parent ? (p_ts_tree_cursor_goto_parent(c) ? 1 : 0) : 0;
        case 2: return p_ts_tree_cursor_goto_first_child ? (p_ts_tree_cursor_goto_first_child(c) ? 1 : 0) : 0;
        case 3: return p_ts_tree_cursor_goto_next_sibling ? (p_ts_tree_cursor_goto_next_sibling(c) ? 1 : 0) : 0;
        case 4: return p_ts_tree_cursor_goto_prev_sibling ? (p_ts_tree_cursor_goto_prev_sibling(c) ? 1 : 0) : 0;
        case 5: return p_ts_tree_cursor_goto_first_child_for_byte ? (int32_t)p_ts_tree_cursor_goto_first_child_for_byte(c, arg) : -1;
        case 6: return p_ts_tree_cursor_goto_last_child ? (p_ts_tree_cursor_goto_last_child(c) ? 1 : 0) : 0;
        default: return 0;
    }
}

uint64_t bm_abi_ts_query_new(uint64_t lang_ptr, const uint8_t *src, uint64_t src_len, uint32_t *out_err_off, uint32_t *out_err_typ) {
    if (out_err_off) *out_err_off = 0;
    if (out_err_typ) *out_err_typ = 0;
    if (!bm_ts_ensure() || lang_ptr == 0) return 0;
    uint32_t eo = 0, et = 0;
    void *q = p_ts_query_new((const void *)(uintptr_t)lang_ptr, src ? (const char *)src : "", (uint32_t)src_len, &eo, &et);
    if (out_err_off) *out_err_off = eo;
    if (out_err_typ) *out_err_typ = et;
    return (uint64_t)(uintptr_t)q;
}

void bm_abi_ts_query_delete(uint64_t query_ptr) {
    if (bm_ts_ensure() && query_ptr != 0) {
        p_ts_query_delete((void *)(uintptr_t)query_ptr);
    }
}

uint32_t bm_abi_ts_query_pattern_count(uint64_t query_ptr) {
    if (!bm_ts_ensure() || query_ptr == 0) return 0;
    return p_ts_query_pattern_count((const void *)(uintptr_t)query_ptr);
}

int32_t bm_abi_ts_query_predicates(
    uint64_t query_ptr, uint32_t pattern_idx,
    uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len
) {
    if (out_len) *out_len = 0;
    if (!bm_ts_ensure() || query_ptr == 0) return -1;
    uint32_t step_cnt = 0;
    const BmTsQueryPredicateStep *steps = p_ts_query_predicates_for_pattern((const void *)(uintptr_t)query_ptr, pattern_idx, &step_cnt);
    if (!steps || step_cnt == 0) return 0;
    uint64_t need = 0;
    for (uint32_t i = 0; i < step_cnt; i++) {
        uint32_t sl = 0;
        if (steps[i].type == 1) (void)p_ts_query_capture_name_for_id((const void *)(uintptr_t)query_ptr, steps[i].value_id, &sl);
        else if (steps[i].type == 2) (void)p_ts_query_string_value_for_id((const void *)(uintptr_t)query_ptr, steps[i].value_id, &sl);
        need += 5u + (uint64_t)sl;
    }
    if (out_len) *out_len = need;
    if (need > out_cap) return 0;
    uint64_t pos = 0;
    for (uint32_t i = 0; i < step_cnt; i++) {
        uint8_t kind = (uint8_t)steps[i].type;
        const char *s = NULL;
        uint32_t sl = 0;
        if (kind == 1) s = p_ts_query_capture_name_for_id((const void *)(uintptr_t)query_ptr, steps[i].value_id, &sl);
        else if (kind == 2) s = p_ts_query_string_value_for_id((const void *)(uintptr_t)query_ptr, steps[i].value_id, &sl);
        out_buf[pos++] = kind;
        memcpy(out_buf + pos, &sl, 4); pos += 4;
        if (s && sl > 0) { memcpy(out_buf + pos, s, sl); pos += sl; }
    }
    return 0;
}

uint64_t bm_abi_ts_qcursor_new(void) {
    if (!bm_ts_ensure()) return 0;
    return (uint64_t)(uintptr_t)p_ts_query_cursor_new();
}

static uint64_t bm_ts_pending_qc = 0;
static BmTsQueryMatch bm_ts_pending_match;

void bm_abi_ts_qcursor_delete(uint64_t qc_ptr) {
    if (bm_ts_pending_qc == qc_ptr) bm_ts_pending_qc = 0;
    if (bm_ts_ensure() && qc_ptr != 0) {
        p_ts_query_cursor_delete((void *)(uintptr_t)qc_ptr);
    }
}

void bm_abi_ts_qcursor_exec(
    uint64_t qc_ptr, uint64_t query_ptr,
    const uint8_t *node_buf, uint64_t node_len,
    int32_t has_range, uint32_t start_byte, uint32_t end_byte
) {
    if (bm_ts_pending_qc == qc_ptr) bm_ts_pending_qc = 0;
    if (!bm_ts_ensure() || qc_ptr == 0 || query_ptr == 0) return;
    BmTsNode n = bm_unpack_tsnode(node_buf, node_len);
    if (has_range) {
        p_ts_query_cursor_set_byte_range((void *)(uintptr_t)qc_ptr, start_byte, end_byte);
    } else {
        p_ts_query_cursor_set_byte_range((void *)(uintptr_t)qc_ptr, 0, UINT32_MAX);
    }
    p_ts_query_cursor_exec((void *)(uintptr_t)qc_ptr, (const void *)(uintptr_t)query_ptr, n);
}

int32_t bm_abi_ts_qcursor_next_match(
    uint64_t qc_ptr, uint64_t query_ptr,
    uint32_t *out_pat_idx, uint32_t *out_cap_cnt,
    uint8_t *nodes_buf, uint64_t nodes_cap,
    uint8_t *names_buf, uint64_t names_cap, uint64_t *out_names_len
) {
    if (out_pat_idx) *out_pat_idx = 0;
    if (out_cap_cnt) *out_cap_cnt = 0;
    if (out_names_len) *out_names_len = 0;
    if (!bm_ts_ensure() || qc_ptr == 0 || query_ptr == 0) return 0;
    BmTsQueryMatch m;
    memset(&m, 0, sizeof(m));
    if (bm_ts_pending_qc == qc_ptr) {
        m = bm_ts_pending_match;
        bm_ts_pending_qc = 0;
    } else {
        if (!p_ts_query_cursor_next_match((void *)(uintptr_t)qc_ptr, &m)) return 0;
    }
    uint32_t cnt = (uint32_t)m.capture_count;
    uint64_t need_names = 0;
    for (uint32_t i = 0; i < cnt; i++) {
        uint32_t nl = 0;
        (void)p_ts_query_capture_name_for_id((const void *)(uintptr_t)query_ptr, m.captures[i].index, &nl);
        need_names += 4u + (uint64_t)nl;
    }
    if (out_pat_idx) *out_pat_idx = (uint32_t)m.pattern_index;
    if (out_cap_cnt) *out_cap_cnt = cnt;
    if (out_names_len) *out_names_len = need_names;
    if ((uint64_t)cnt * 32 > nodes_cap || need_names > names_cap) {
        bm_ts_pending_qc = qc_ptr;
        bm_ts_pending_match = m;
        return -2;
    }
    uint64_t npos = 0;
    for (uint32_t i = 0; i < cnt; i++) {
        bm_pack_tsnode(m.captures[i].node, nodes_buf + (uint64_t)i * 32, 32);
        uint32_t nl = 0;
        const char *nm = p_ts_query_capture_name_for_id((const void *)(uintptr_t)query_ptr, m.captures[i].index, &nl);
        memcpy(names_buf + npos, &nl, 4); npos += 4;
        if (nm && nl > 0) { memcpy(names_buf + npos, nm, nl); npos += nl; }
    }
    return 1;
}

/* =========================================================================
 * Dynamic `libdbus-1` C Bridge (`dbusbind.c`, zero hard link dep)
 * ========================================================================= */

typedef struct {
    const char *name;
    const char *message;
    unsigned int dummy1 : 1;
    unsigned int dummy2 : 1;
    unsigned int dummy3 : 1;
    unsigned int dummy4 : 1;
    unsigned int dummy5 : 1;
    void *padding1;
} BmDBusError;

typedef struct {
    void *dummy1;
    void *dummy2;
    uint32_t dummy3;
    int dummy4;
    int dummy5;
    int dummy6;
    int dummy7;
    int dummy8;
    int dummy9;
    int dummy10;
    int dummy11;
    int pad1;
    void *pad2;
    void *pad3;
} BmDBusMessageIter;

static pthread_once_t bm_dbus_once = PTHREAD_ONCE_INIT;
static int bm_dbus_loaded = 0;
static void *bm_dbus_handle = NULL;
static void (*p_dbus_get_version)(int *, int *, int *) = NULL;
static void (*p_dbus_error_init)(BmDBusError *) = NULL;
static void (*p_dbus_error_free)(BmDBusError *) = NULL;
static uint32_t (*p_dbus_parse_address)(const char *, void ***, int *, BmDBusError *) = NULL;
static void (*p_dbus_address_entries_free)(void **) = NULL;
static uint32_t (*p_dbus_validate_bus_name)(const char *, BmDBusError *) = NULL;
static uint32_t (*p_dbus_validate_path)(const char *, BmDBusError *) = NULL;
static uint32_t (*p_dbus_validate_interface)(const char *, BmDBusError *) = NULL;
static uint32_t (*p_dbus_validate_member)(const char *, BmDBusError *) = NULL;
static uint32_t (*p_dbus_signature_validate)(const char *, BmDBusError *) = NULL;
static void *(*p_dbus_bus_get)(int, BmDBusError *) = NULL;
static void *(*p_dbus_bus_get_private)(int, BmDBusError *) = NULL;
static void *(*p_dbus_connection_open)(const char *, BmDBusError *) = NULL;
static void *(*p_dbus_connection_open_private)(const char *, BmDBusError *) = NULL;
static void (*p_dbus_connection_set_exit_on_disconnect)(void *, uint32_t) = NULL;
static void (*p_dbus_connection_close)(void *) = NULL;
static void (*p_dbus_connection_unref)(void *) = NULL;
static const char *(*p_dbus_bus_get_unique_name)(void *) = NULL;
static uint32_t (*p_dbus_connection_get_is_connected)(void *) = NULL;
static void *(*p_dbus_message_new)(int) = NULL;
static void *(*p_dbus_message_new_method_call)(const char *, const char *, const char *, const char *) = NULL;
static void *(*p_dbus_message_new_signal)(const char *, const char *, const char *) = NULL;
static uint32_t (*p_dbus_message_set_destination)(void *, const char *) = NULL;
static uint32_t (*p_dbus_message_set_reply_serial)(void *, uint32_t) = NULL;
static uint32_t (*p_dbus_message_set_error_name)(void *, const char *) = NULL;
static void (*p_dbus_message_set_allow_interactive_authorization)(void *, uint32_t) = NULL;
static void (*p_dbus_message_unref)(void *) = NULL;
static void (*p_dbus_message_iter_init_append)(void *, BmDBusMessageIter *) = NULL;
static uint32_t (*p_dbus_message_iter_append_basic)(BmDBusMessageIter *, int, const void *) = NULL;
static uint32_t (*p_dbus_message_iter_open_container)(BmDBusMessageIter *, int, const char *, BmDBusMessageIter *) = NULL;
static uint32_t (*p_dbus_message_iter_close_container)(BmDBusMessageIter *, BmDBusMessageIter *) = NULL;
static uint32_t (*p_dbus_connection_send)(void *, void *, uint32_t *) = NULL;
static void (*p_dbus_connection_flush)(void *) = NULL;
static uint32_t (*p_dbus_connection_read_write)(void *, int) = NULL;
static void *(*p_dbus_connection_pop_message)(void *) = NULL;
static int (*p_dbus_message_get_type)(void *) = NULL;
static uint32_t (*p_dbus_message_get_serial)(void *) = NULL;
static uint32_t (*p_dbus_message_get_reply_serial)(void *) = NULL;
static const char *(*p_dbus_message_get_sender)(void *) = NULL;
static const char *(*p_dbus_message_get_destination)(void *) = NULL;
static const char *(*p_dbus_message_get_path)(void *) = NULL;
static const char *(*p_dbus_message_get_interface)(void *) = NULL;
static const char *(*p_dbus_message_get_member)(void *) = NULL;
static const char *(*p_dbus_message_get_error_name)(void *) = NULL;
static uint32_t (*p_dbus_message_iter_init)(void *, BmDBusMessageIter *) = NULL;
static int (*p_dbus_message_iter_get_arg_type)(BmDBusMessageIter *) = NULL;
static void (*p_dbus_message_iter_get_basic)(BmDBusMessageIter *, void *) = NULL;
static void (*p_dbus_message_iter_recurse)(BmDBusMessageIter *, BmDBusMessageIter *) = NULL;
static uint32_t (*p_dbus_message_iter_next)(BmDBusMessageIter *) = NULL;

static void bm_dbus_init_once(void) {
    const char *cands[] = { "libdbus-1.so.3", "libdbus-1.so", NULL };
    for (int i = 0; cands[i]; i++) {
        bm_dbus_handle = dlopen(cands[i], RTLD_LAZY | RTLD_LOCAL);
        if (bm_dbus_handle) break;
    }
    if (!bm_dbus_handle) {
        bm_dbus_loaded = -1;
        return;
    }
#define DB_SYM(var, name) do { *(void **)(&(var)) = dlsym(bm_dbus_handle, name); } while (0)
    DB_SYM(p_dbus_get_version, "dbus_get_version");
    DB_SYM(p_dbus_error_init, "dbus_error_init");
    DB_SYM(p_dbus_error_free, "dbus_error_free");
    DB_SYM(p_dbus_parse_address, "dbus_parse_address");
    DB_SYM(p_dbus_address_entries_free, "dbus_address_entries_free");
    DB_SYM(p_dbus_validate_bus_name, "dbus_validate_bus_name");
    DB_SYM(p_dbus_validate_path, "dbus_validate_path");
    DB_SYM(p_dbus_validate_interface, "dbus_validate_interface");
    DB_SYM(p_dbus_validate_member, "dbus_validate_member");
    DB_SYM(p_dbus_signature_validate, "dbus_signature_validate");
    DB_SYM(p_dbus_bus_get, "dbus_bus_get");
    DB_SYM(p_dbus_bus_get_private, "dbus_bus_get_private");
    DB_SYM(p_dbus_connection_open, "dbus_connection_open");
    DB_SYM(p_dbus_connection_open_private, "dbus_connection_open_private");
    DB_SYM(p_dbus_connection_set_exit_on_disconnect, "dbus_connection_set_exit_on_disconnect");
    DB_SYM(p_dbus_connection_close, "dbus_connection_close");
    DB_SYM(p_dbus_connection_unref, "dbus_connection_unref");
    DB_SYM(p_dbus_bus_get_unique_name, "dbus_bus_get_unique_name");
    DB_SYM(p_dbus_connection_get_is_connected, "dbus_connection_get_is_connected");
    DB_SYM(p_dbus_message_new, "dbus_message_new");
    DB_SYM(p_dbus_message_new_method_call, "dbus_message_new_method_call");
    DB_SYM(p_dbus_message_new_signal, "dbus_message_new_signal");
    DB_SYM(p_dbus_message_set_destination, "dbus_message_set_destination");
    DB_SYM(p_dbus_message_set_reply_serial, "dbus_message_set_reply_serial");
    DB_SYM(p_dbus_message_set_error_name, "dbus_message_set_error_name");
    DB_SYM(p_dbus_message_set_allow_interactive_authorization, "dbus_message_set_allow_interactive_authorization");
    DB_SYM(p_dbus_message_unref, "dbus_message_unref");
    DB_SYM(p_dbus_message_iter_init_append, "dbus_message_iter_init_append");
    DB_SYM(p_dbus_message_iter_append_basic, "dbus_message_iter_append_basic");
    DB_SYM(p_dbus_message_iter_open_container, "dbus_message_iter_open_container");
    DB_SYM(p_dbus_message_iter_close_container, "dbus_message_iter_close_container");
    DB_SYM(p_dbus_connection_send, "dbus_connection_send");
    DB_SYM(p_dbus_connection_flush, "dbus_connection_flush");
    DB_SYM(p_dbus_connection_read_write, "dbus_connection_read_write");
    DB_SYM(p_dbus_connection_pop_message, "dbus_connection_pop_message");
    DB_SYM(p_dbus_message_get_type, "dbus_message_get_type");
    DB_SYM(p_dbus_message_get_serial, "dbus_message_get_serial");
    DB_SYM(p_dbus_message_get_reply_serial, "dbus_message_get_reply_serial");
    DB_SYM(p_dbus_message_get_sender, "dbus_message_get_sender");
    DB_SYM(p_dbus_message_get_destination, "dbus_message_get_destination");
    DB_SYM(p_dbus_message_get_path, "dbus_message_get_path");
    DB_SYM(p_dbus_message_get_interface, "dbus_message_get_interface");
    DB_SYM(p_dbus_message_get_member, "dbus_message_get_member");
    DB_SYM(p_dbus_message_get_error_name, "dbus_message_get_error_name");
    DB_SYM(p_dbus_message_iter_init, "dbus_message_iter_init");
    DB_SYM(p_dbus_message_iter_get_arg_type, "dbus_message_iter_get_arg_type");
    DB_SYM(p_dbus_message_iter_get_basic, "dbus_message_iter_get_basic");
    DB_SYM(p_dbus_message_iter_recurse, "dbus_message_iter_recurse");
    DB_SYM(p_dbus_message_iter_next, "dbus_message_iter_next");
#undef DB_SYM
    if (!p_dbus_get_version || !p_dbus_error_init || !p_dbus_bus_get) {
        bm_dbus_loaded = -1;
        return;
    }
    bm_dbus_loaded = 1;
}

static int bm_dbus_ensure(void) {
    (void)pthread_once(&bm_dbus_once, bm_dbus_init_once);
    return bm_dbus_loaded > 0 ? 1 : 0;
}

int32_t bm_abi_dbus_available(uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (out_len) *out_len = 0;
    if (!bm_dbus_ensure()) return 0;
    int maj = 0, min = 0, mic = 0;
    p_dbus_get_version(&maj, &min, &mic);
    char vbuf[64];
    snprintf(vbuf, sizeof(vbuf), "%d.%d.%d", maj, min, mic);
    bm_copy_cstr(vbuf, out_buf, out_cap, out_len);
    return 1;
}

int32_t bm_abi_dbus_parse_address(const uint8_t *addr, uint64_t addr_len, uint8_t *err_buf, uint64_t err_cap, uint64_t *err_len) {
    if (err_len) *err_len = 0;
    if (!bm_dbus_ensure() || !p_dbus_parse_address) return 0;
    char *s = (char *)malloc((size_t)addr_len + 1);
    if (!s) return 0;
    if (addr && addr_len > 0) memcpy(s, addr, (size_t)addr_len);
    s[addr_len] = '\0';
    BmDBusError err; p_dbus_error_init(&err);
    void **entries = NULL; int cnt = 0;
    uint32_t ok = p_dbus_parse_address(s, &entries, &cnt, &err);
    free(s);
    if (ok) {
        if (entries && p_dbus_address_entries_free) p_dbus_address_entries_free(entries);
        p_dbus_error_free(&err);
        return 1;
    }
    bm_copy_cstr(err.message ? err.message : "Invalid D-Bus address", err_buf, err_cap, err_len);
    p_dbus_error_free(&err);
    return 0;
}

int32_t bm_abi_dbus_validate(int32_t kind, const uint8_t *str_buf, uint64_t str_len, uint8_t *err_buf, uint64_t err_cap, uint64_t *err_len) {
    if (err_len) *err_len = 0;
    if (!bm_dbus_ensure()) return 0;
    char *s = (char *)malloc((size_t)str_len + 1);
    if (!s) return 0;
    if (str_buf && str_len > 0) memcpy(s, str_buf, (size_t)str_len);
    s[str_len] = '\0';
    BmDBusError err; p_dbus_error_init(&err);
    uint32_t ok = 0;
    if (kind == 1 && p_dbus_validate_bus_name) ok = p_dbus_validate_bus_name(s, &err);
    else if (kind == 2 && p_dbus_validate_path) ok = p_dbus_validate_path(s, &err);
    else if (kind == 3 && p_dbus_validate_interface) ok = p_dbus_validate_interface(s, &err);
    else if (kind == 4 && p_dbus_validate_member) ok = p_dbus_validate_member(s, &err);
    else if (kind == 5 && p_dbus_signature_validate) ok = p_dbus_signature_validate(s, &err);
    free(s);
    if (!ok) {
        bm_copy_cstr(err.message ? err.message : "Invalid D-Bus argument", err_buf, err_cap, err_len);
    }
    p_dbus_error_free(&err);
    return ok ? 1 : 0;
}

int32_t bm_abi_dbus_open_bus(
    int32_t bus_kind, const uint8_t *addr, uint64_t addr_len, int32_t is_priv,
    uint64_t *out_conn, int64_t *out_refc,
    uint8_t *err_buf, uint64_t err_cap, uint64_t *err_len
) {
    if (out_conn) *out_conn = 0;
    if (out_refc) *out_refc = 1;
    if (err_len) *err_len = 0;
    if (!bm_dbus_ensure()) {
        bm_copy_cstr("D-Bus library unavailable", err_buf, err_cap, err_len);
        return -1;
    }
    BmDBusError err; p_dbus_error_init(&err);
    void *conn = NULL;
    if (bus_kind == 0) {
        char *s = (char *)malloc((size_t)addr_len + 1);
        if (!s) return -1;
        if (addr && addr_len > 0) memcpy(s, addr, (size_t)addr_len);
        s[addr_len] = '\0';
        conn = is_priv ? p_dbus_connection_open_private(s, &err) : p_dbus_connection_open(s, &err);
        free(s);
    } else {
        int c_type = (bus_kind == 1) ? 1 /* DBUS_BUS_SYSTEM */ : 0 /* DBUS_BUS_SESSION */;
        conn = is_priv ? p_dbus_bus_get_private(c_type, &err) : p_dbus_bus_get(c_type, &err);
    }
    if (!conn) {
        bm_copy_cstr(err.message ? err.message : "No connection to bus", err_buf, err_cap, err_len);
        p_dbus_error_free(&err);
        return -1;
    }
    p_dbus_error_free(&err);
    if (p_dbus_connection_set_exit_on_disconnect) {
        p_dbus_connection_set_exit_on_disconnect(conn, 0);
    }
    if (out_conn) *out_conn = (uint64_t)(uintptr_t)conn;
    if (out_refc) *out_refc = 1;
    return 0;
}

void bm_abi_dbus_close_bus(uint64_t conn, int32_t is_priv) {
    if (!bm_dbus_ensure() || conn == 0) return;
    void *c = (void *)(uintptr_t)conn;
    if (is_priv && p_dbus_connection_close) p_dbus_connection_close(c);
    if (p_dbus_connection_unref) p_dbus_connection_unref(c);
}

int32_t bm_abi_dbus_get_unique_name(uint64_t conn, uint8_t *out_buf, uint64_t out_cap, uint64_t *out_len) {
    if (out_len) *out_len = 0;
    if (!bm_dbus_ensure() || conn == 0 || !p_dbus_bus_get_unique_name) return 0;
    const char *s = p_dbus_bus_get_unique_name((void *)(uintptr_t)conn);
    if (!s) return 0;
    bm_copy_cstr(s, out_buf, out_cap, out_len);
    return 1;
}

int32_t bm_abi_dbus_is_connected(uint64_t conn) {
    if (!bm_dbus_ensure() || conn == 0 || !p_dbus_connection_get_is_connected) return 0;
    return p_dbus_connection_get_is_connected((void *)(uintptr_t)conn) ? 1 : 0;
}

int32_t bm_abi_dbus_fd_open(const uint8_t *path, uint64_t path_len) {
    if (!path || path_len == 0 || path_len >= 4096) return -1;
    char pbuf[4096];
    memcpy(pbuf, path, (size_t)path_len); pbuf[path_len] = '\0';
    return open(pbuf, O_RDONLY | O_CLOEXEC);
}

int32_t bm_abi_dbus_fd_close(int32_t fd) {
    if (fd < 0) return -1;
    return close(fd);
}

static int bm_dbus_append_blob_one(BmDBusMessageIter *iter, const uint8_t *blob, uint64_t blen, uint64_t *pos) {
    if (*pos >= blen) return -1;
    uint8_t dt = blob[(*pos)++];
    switch (dt) {
        case 'y': {
            if (*pos + 1 > blen) return -1;
            uint8_t v = blob[(*pos)++];
            return p_dbus_message_iter_append_basic(iter, 'y', &v) ? 0 : -1;
        }
        case 'b': {
            if (*pos + 1 > blen) return -1;
            uint32_t v = blob[(*pos)++] ? 1u : 0u;
            return p_dbus_message_iter_append_basic(iter, 'b', &v) ? 0 : -1;
        }
        case 'n': {
            if (*pos + 4 > blen) return -1;
            uint32_t raw = 0; memcpy(&raw, blob + *pos, 4); *pos += 4;
            int16_t v = (int16_t)(int32_t)raw;
            return p_dbus_message_iter_append_basic(iter, 'n', &v) ? 0 : -1;
        }
        case 'q': {
            if (*pos + 4 > blen) return -1;
            uint32_t raw = 0; memcpy(&raw, blob + *pos, 4); *pos += 4;
            uint16_t v = (uint16_t)raw;
            return p_dbus_message_iter_append_basic(iter, 'q', &v) ? 0 : -1;
        }
        case 'i': {
            if (*pos + 4 > blen) return -1;
            int32_t v = 0; memcpy(&v, blob + *pos, 4); *pos += 4;
            return p_dbus_message_iter_append_basic(iter, 'i', &v) ? 0 : -1;
        }
        case 'u':
        case 'h': {
            if (*pos + 4 > blen) return -1;
            uint32_t v = 0; memcpy(&v, blob + *pos, 4); *pos += 4;
            return p_dbus_message_iter_append_basic(iter, (int)dt, &v) ? 0 : -1;
        }
        case 'x': {
            if (*pos + 8 > blen) return -1;
            int64_t v = 0; memcpy(&v, blob + *pos, 8); *pos += 8;
            return p_dbus_message_iter_append_basic(iter, 'x', &v) ? 0 : -1;
        }
        case 't': {
            if (*pos + 8 > blen) return -1;
            uint64_t v = 0; memcpy(&v, blob + *pos, 8); *pos += 8;
            return p_dbus_message_iter_append_basic(iter, 't', &v) ? 0 : -1;
        }
        case 'd': {
            if (*pos + 8 > blen) return -1;
            double v = 0.0; memcpy(&v, blob + *pos, 8); *pos += 8;
            return p_dbus_message_iter_append_basic(iter, 'd', &v) ? 0 : -1;
        }
        case 's':
        case 'o':
        case 'g': {
            if (*pos + 4 > blen) return -1;
            uint32_t sl = 0; memcpy(&sl, blob + *pos, 4); *pos += 4;
            if (*pos + sl > blen) return -1;
            char *s = (char *)malloc((size_t)sl + 1);
            if (!s) return -1;
            if (sl > 0) memcpy(s, blob + *pos, sl);
            s[sl] = '\0';
            *pos += sl;
            const char *cs = s;
            uint32_t ok = p_dbus_message_iter_append_basic(iter, (int)dt, &cs);
            free(s);
            return ok ? 0 : -1;
        }
        case 'a':
        case 'v':
        case 'r':
        case 'e': {
            if (*pos + 4 > blen) return -1;
            uint32_t sl = 0; memcpy(&sl, blob + *pos, 4); *pos += 4;
            if (*pos + sl + 4 > blen) return -1;
            char *sig = NULL;
            if (sl > 0) {
                sig = (char *)malloc((size_t)sl + 1);
                if (!sig) return -1;
                memcpy(sig, blob + *pos, sl);
                sig[sl] = '\0';
            }
            *pos += sl;
            uint32_t ecnt = 0; memcpy(&ecnt, blob + *pos, 4); *pos += 4;
            BmDBusMessageIter sub;
            const char *csig = (dt == 'r' || dt == 'e') ? NULL : (sig ? sig : "s");
            uint32_t ok = p_dbus_message_iter_open_container(iter, (int)dt, csig, &sub);
            if (sig) free(sig);
            if (!ok) return -1;
            for (uint32_t i = 0; i < ecnt; i++) {
                if (bm_dbus_append_blob_one(&sub, blob, blen, pos) != 0) {
                    p_dbus_message_iter_close_container(iter, &sub);
                    return -1;
                }
            }
            return p_dbus_message_iter_close_container(iter, &sub) ? 0 : -1;
        }
        default:
            return -1;
    }
}

int32_t bm_abi_dbus_send_message(
    uint64_t conn, int32_t mtype,
    const uint8_t *dest, uint64_t dest_len,
    const uint8_t *path, uint64_t path_len,
    const uint8_t *iface, uint64_t iface_len,
    const uint8_t *member, uint64_t member_len,
    uint32_t reply_serial,
    const uint8_t *err_name, uint64_t err_name_len,
    int32_t timeout_ms, int32_t auth_flag, int32_t has_handler,
    const uint8_t *arg_blob, uint64_t arg_blob_len,
    uint32_t *out_serial,
    uint8_t *err_buf, uint64_t err_cap, uint64_t *err_len
) {
    (void)timeout_ms; (void)has_handler;
    if (out_serial) *out_serial = 0;
    if (err_len) *err_len = 0;
    if (!bm_dbus_ensure() || conn == 0) {
        bm_copy_cstr("No connection to bus", err_buf, err_cap, err_len);
        return -1;
    }
    char *ds = dest_len > 0 ? strndup((const char *)dest, (size_t)dest_len) : NULL;
    char *ps = path_len > 0 ? strndup((const char *)path, (size_t)path_len) : NULL;
    char *is = iface_len > 0 ? strndup((const char *)iface, (size_t)iface_len) : NULL;
    char *ms = member_len > 0 ? strndup((const char *)member, (size_t)member_len) : NULL;
    char *es = err_name_len > 0 ? strndup((const char *)err_name, (size_t)err_name_len) : NULL;
    void *msg = NULL;
    if (mtype == 1) {
        msg = p_dbus_message_new_method_call(ds, ps, is, ms);
    } else if (mtype == 4) {
        msg = p_dbus_message_new_signal(ps, is, ms);
    } else {
        msg = p_dbus_message_new(mtype);
        if (msg && ds) p_dbus_message_set_destination(msg, ds);
        if (msg && reply_serial != 0) p_dbus_message_set_reply_serial(msg, reply_serial);
        if (msg && es) p_dbus_message_set_error_name(msg, es);
    }
    free(ds); free(ps); free(is); free(ms); free(es);
    if (!msg) {
        bm_copy_cstr("Cannot allocate D-Bus message", err_buf, err_cap, err_len);
        return -1;
    }
    if (auth_flag && p_dbus_message_set_allow_interactive_authorization) {
        p_dbus_message_set_allow_interactive_authorization(msg, 1);
    }
    if (arg_blob && arg_blob_len >= 4) {
        uint32_t acnt = 0; memcpy(&acnt, arg_blob, 4);
        uint64_t pos = 4;
        BmDBusMessageIter iter;
        p_dbus_message_iter_init_append(msg, &iter);
        for (uint32_t i = 0; i < acnt; i++) {
            if (bm_dbus_append_blob_one(&iter, arg_blob, arg_blob_len, &pos) != 0) {
                p_dbus_message_unref(msg);
                bm_copy_cstr("Failed to encode D-Bus argument", err_buf, err_cap, err_len);
                return -1;
            }
        }
    }
    uint32_t serial = 0;
    uint32_t ok = p_dbus_connection_send((void *)(uintptr_t)conn, msg, &serial);
    if (ok && p_dbus_connection_flush) p_dbus_connection_flush((void *)(uintptr_t)conn);
    p_dbus_message_unref(msg);
    if (!ok) {
        bm_copy_cstr("Cannot send D-Bus message", err_buf, err_cap, err_len);
        return -1;
    }
    if (out_serial) *out_serial = serial;
    return 0;
}

typedef struct {
    uint8_t *buf;
    uint64_t cap;
    uint64_t pos;
    int overflow;
} BmDbusOut;

static void bm_dout_u8(BmDbusOut *o, uint8_t v) {
    if (o->pos + 1 <= o->cap && !o->overflow) o->buf[o->pos] = v;
    else o->overflow = 1;
    o->pos += 1;
}
static void bm_dout_u32(BmDbusOut *o, uint32_t v) {
    if (o->pos + 4 <= o->cap && !o->overflow) memcpy(o->buf + o->pos, &v, 4);
    else o->overflow = 1;
    o->pos += 4;
}
static void bm_dout_u64(BmDbusOut *o, uint64_t v) {
    if (o->pos + 8 <= o->cap && !o->overflow) memcpy(o->buf + o->pos, &v, 8);
    else o->overflow = 1;
    o->pos += 8;
}
static void bm_dout_cstr(BmDbusOut *o, const char *s) {
    if (!s) { bm_dout_u32(o, 0xFFFFFFFFu); return; }
    uint32_t n = (uint32_t)strlen(s);
    bm_dout_u32(o, n);
    if (o->pos + n <= o->cap && !o->overflow) {
        if (n > 0) memcpy(o->buf + o->pos, s, n);
    } else {
        o->overflow = 1;
    }
    o->pos += n;
}

static void bm_dbus_encode_iter(BmDBusMessageIter *it, BmDbusOut *o, int depth) {
    if (depth > 32) return;
    int t = p_dbus_message_iter_get_arg_type(it);
    if (t == 0) return;
    bm_dout_u8(o, (uint8_t)t);
    switch (t) {
        case 'y': { uint8_t v = 0; p_dbus_message_iter_get_basic(it, &v); bm_dout_u8(o, v); break; }
        case 'b': { uint32_t v = 0; p_dbus_message_iter_get_basic(it, &v); bm_dout_u8(o, v ? 1u : 0u); break; }
        case 'n': { int16_t v = 0; p_dbus_message_iter_get_basic(it, &v); bm_dout_u32(o, (uint32_t)(int32_t)v); break; }
        case 'q': { uint16_t v = 0; p_dbus_message_iter_get_basic(it, &v); bm_dout_u32(o, (uint32_t)v); break; }
        case 'i': { int32_t v = 0; p_dbus_message_iter_get_basic(it, &v); bm_dout_u32(o, (uint32_t)v); break; }
        case 'u':
        case 'h': { uint32_t v = 0; p_dbus_message_iter_get_basic(it, &v); bm_dout_u32(o, v); break; }
        case 'x': { int64_t v = 0; p_dbus_message_iter_get_basic(it, &v); bm_dout_u64(o, (uint64_t)v); break; }
        case 't': { uint64_t v = 0; p_dbus_message_iter_get_basic(it, &v); bm_dout_u64(o, v); break; }
        case 'd': { double v = 0.0; uint64_t b = 0; p_dbus_message_iter_get_basic(it, &v); memcpy(&b, &v, 8); bm_dout_u64(o, b); break; }
        case 's':
        case 'o':
        case 'g': { const char *s = NULL; p_dbus_message_iter_get_basic(it, &s); bm_dout_cstr(o, s ? s : ""); break; }
        case 'a':
        case 'v':
        case 'r':
        case 'e': {
            BmDBusMessageIter sub;
            p_dbus_message_iter_recurse(it, &sub);
            uint64_t cnt_pos = o->pos;
            bm_dout_u32(o, 0);
            uint32_t cnt = 0;
            while (p_dbus_message_iter_get_arg_type(&sub) != 0) {
                bm_dbus_encode_iter(&sub, o, depth + 1);
                cnt++;
                if (!p_dbus_message_iter_next(&sub)) break;
            }
            if (!o->overflow && cnt_pos + 4 <= o->cap) {
                memcpy(o->buf + cnt_pos, &cnt, 4);
            }
            break;
        }
        default:
            break;
    }
}

static _Thread_local uint64_t bm_dbus_pending_conn = 0;
static _Thread_local void *bm_dbus_pending_msg = NULL;

int32_t bm_abi_dbus_pop_message(
    uint64_t conn, int32_t timeout_ms,
    int32_t *out_mtype, uint32_t *out_serial, uint32_t *out_reply_serial,
    uint8_t *out_blob, uint64_t out_cap, uint64_t *out_len
) {
    if (out_mtype) *out_mtype = 0;
    if (out_serial) *out_serial = 0;
    if (out_reply_serial) *out_reply_serial = 0;
    if (out_len) *out_len = 0;
    if (!bm_dbus_ensure() || conn == 0 || !p_dbus_connection_pop_message || !p_dbus_connection_read_write) return 0;
    void *c = (void *)(uintptr_t)conn;
    void *msg = NULL;
    if (bm_dbus_pending_msg && bm_dbus_pending_conn == conn) {
        msg = bm_dbus_pending_msg;
        bm_dbus_pending_msg = NULL;
        bm_dbus_pending_conn = 0;
    } else {
        msg = p_dbus_connection_pop_message(c);
        if (!msg) {
            (void)p_dbus_connection_read_write(c, timeout_ms);
            msg = p_dbus_connection_pop_message(c);
        }
    }
    if (!msg) return 0;
    int mtype = p_dbus_message_get_type(msg);
    uint32_t serial = p_dbus_message_get_serial(msg);
    uint32_t rserial = p_dbus_message_get_reply_serial(msg);
    if (out_mtype) *out_mtype = mtype;
    if (out_serial) *out_serial = serial;
    if (out_reply_serial) *out_reply_serial = rserial;

    BmDbusOut o = { out_blob, out_cap, 0, 0 };
    bm_dout_cstr(&o, p_dbus_message_get_sender ? p_dbus_message_get_sender(msg) : NULL);
    bm_dout_cstr(&o, p_dbus_message_get_destination ? p_dbus_message_get_destination(msg) : NULL);
    bm_dout_cstr(&o, p_dbus_message_get_path ? p_dbus_message_get_path(msg) : NULL);
    bm_dout_cstr(&o, p_dbus_message_get_interface ? p_dbus_message_get_interface(msg) : NULL);
    const char *mem = (mtype == 3 && p_dbus_message_get_error_name)
        ? p_dbus_message_get_error_name(msg)
        : (p_dbus_message_get_member ? p_dbus_message_get_member(msg) : NULL);
    bm_dout_cstr(&o, mem);

    uint64_t acnt_pos = o.pos;
    bm_dout_u32(&o, 0);
    uint32_t acnt = 0;
    BmDBusMessageIter it;
    if (p_dbus_message_iter_init && p_dbus_message_iter_init(msg, &it)) {
        while (p_dbus_message_iter_get_arg_type(&it) != 0) {
            bm_dbus_encode_iter(&it, &o, 0);
            acnt++;
            if (!p_dbus_message_iter_next(&it)) break;
        }
    }
    if (!o.overflow && acnt_pos + 4 <= o.cap) {
        memcpy(o.buf + acnt_pos, &acnt, 4);
    }
    if (out_len) *out_len = o.pos;
    if (o.overflow) {
        bm_dbus_pending_conn = conn;
        bm_dbus_pending_msg = msg;
        return -2;
    }
    p_dbus_message_unref(msg);
    return 1;
}

/* =========================================================================
 * Fast `.bdmp v2` Integrity Hash & Native-Endian Bulk Copy Helpers
 * ========================================================================= */

void bm_abi_fast_hash256(const uint8_t *data, uint64_t len, uint64_t *h_io) {
    if (!h_io || !data || len == 0) return;
    uint64_t h0 = h_io[0];
    uint64_t h1 = h_io[1];
    uint64_t h2 = h_io[2];
    uint64_t h3 = h_io[3];
    uint64_t p = 0;
    while (p + 32 <= len) {
        uint64_t v0, v1, v2, v3;
        memcpy(&v0, data + p, 8);
        memcpy(&v1, data + p + 8, 8);
        memcpy(&v2, data + p + 16, 8);
        memcpy(&v3, data + p + 24, 8);
        h0 = (h0 ^ (v0 * UINT64_C(0x9E3779B185EBCA87))) * UINT64_C(0xC2B2AE3D27D4EB4F);
        h0 = (h0 << 31) | (h0 >> 33);
        h1 = (h1 ^ (v1 * UINT64_C(0xC2B2AE3D27D4EB4F))) * UINT64_C(0x165667B19E3779F9);
        h1 = (h1 << 27) | (h1 >> 37);
        h2 = (h2 ^ (v2 * UINT64_C(0x165667B19E3779F9))) * UINT64_C(0x85EBCA77C2B2AE63);
        h2 = (h2 << 31) | (h2 >> 33);
        h3 = (h3 ^ (v3 * UINT64_C(0x85EBCA77C2B2AE63))) * UINT64_C(0x9E3779B185EBCA87);
        h3 = (h3 << 27) | (h3 >> 37);
        p += 32;
    }
    while (p < len) {
        uint64_t b = (uint64_t)data[p];
        h0 = (h0 ^ b) * UINT64_C(0x9E3779B185EBCA87);
        h1 = (h1 ^ (b << 8)) * UINT64_C(0xC2B2AE3D27D4EB4F);
        p += 1;
    }
    h_io[0] = h0;
    h_io[1] = h1;
    h_io[2] = h2;
    h_io[3] = h3;
}

void bm_abi_copy_bytes_to_u64(uint64_t *dst, const uint8_t *src, uint64_t count) {
    if (!dst || !src || count == 0) return;
    memcpy(dst, src, (size_t)(count * 8));
}

void bm_abi_copy_bytes_to_u32(uint32_t *dst, const uint8_t *src, uint64_t count) {
    if (!dst || !src || count == 0) return;
    memcpy(dst, src, (size_t)(count * 4));
}

void bm_abi_copy_bytes_to_cons(uint8_t *dst_cons, const uint8_t *src, uint64_t count) {
    if (!dst_cons || !src || count == 0) return;
    memcpy(dst_cons, src, (size_t)(count * 16));
}
