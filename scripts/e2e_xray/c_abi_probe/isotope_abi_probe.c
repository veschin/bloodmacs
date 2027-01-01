/* GNU Emacs 32.0.50 dynamic module ABI v32 probe for Isotope W0 Stage 6.
 *
 * Exports:
 *   (isotope-abi-version)                 -> 32 when env->size >= sizeof(emacs_env_32), else 0
 *   (isotope-abi-str-upper s)             -> ASCII uppercase copy of S (copy_string_contents + make_string)
 *   (isotope-abi-vec-sum-and-scale v f)   -> sum of original integer elements of V; scales V in place by F
 *   (isotope-abi-user-ptr-create val)     -> user_ptr wrapping a heap box with GC finalizer
 *   (isotope-abi-finalizer-count)         -> atomic count of executed C user_ptr finalizers
 *   (isotope-abi-signal-error msg)        -> signals catchable Elisp (error MSG) via non_local_exit_signal
 *   (isotope-abi-open-channel proc)       -> writes "ISOTOPE_PIPE_OK\n" via open_channel and closes fd
 *
 * Build with:
 *   gcc -O2 -shared -fPIC -Wall -Wextra -I<oracle_include> isotope_abi_probe.c -o isotope_abi_probe.so
 */

#include <emacs-module.h>
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int plugin_is_GPL_compatible;

struct isotope_abi_box
{
  int64_t value;
};

static int64_t g_finalizer_count = 0;

static void
isotope_box_finalizer (void *ptr) EMACS_NOEXCEPT
{
  __atomic_fetch_add (&g_finalizer_count, 1, __ATOMIC_SEQ_CST);
  if (ptr != NULL)
    free (ptr);
}

static bool
env_has_exit (emacs_env *env) EMACS_NOEXCEPT
{
  return env->non_local_exit_check (env) != emacs_funcall_exit_return;
}

static void
signal_error_msg (emacs_env *env, const char *msg) EMACS_NOEXCEPT
{
  emacs_value sym = env->intern (env, "error");
  emacs_value str = env->make_string (env, msg, (ptrdiff_t) strlen (msg));
  emacs_value list_fn = env->intern (env, "list");
  emacs_value data = env->funcall (env, list_fn, 1, &str);
  if (!env_has_exit (env))
    env->non_local_exit_signal (env, sym, data);
}

static void
signal_wrong_arity (emacs_env *env, const char *fn_name, ptrdiff_t got)
  EMACS_NOEXCEPT
{
  emacs_value sym = env->intern (env, "wrong-number-of-arguments");
  emacs_value fn_sym = env->intern (env, fn_name);
  emacs_value count = env->make_integer (env, (intmax_t) got);
  emacs_value list_fn = env->intern (env, "list");
  emacs_value items[2] = { fn_sym, count };
  emacs_value data = env->funcall (env, list_fn, 2, items);
  if (!env_has_exit (env))
    env->non_local_exit_signal (env, sym, data);
}

static emacs_value
Fisotope_abi_version (emacs_env *env, ptrdiff_t nargs, emacs_value *args,
                      void *data) EMACS_NOEXCEPT
{
  (void) args;
  (void) data;
  if (nargs != 0)
    {
      signal_wrong_arity (env, "isotope-abi-version", nargs);
      return NULL;
    }

  intmax_t ver = (env->size >= (ptrdiff_t) sizeof (struct emacs_env_32)) ? 32 : 0;
  return env->make_integer (env, ver);
}

static emacs_value
Fisotope_abi_str_upper (emacs_env *env, ptrdiff_t nargs, emacs_value *args,
                        void *data) EMACS_NOEXCEPT
{
  (void) data;
  if (nargs != 1)
    {
      signal_wrong_arity (env, "isotope-abi-str-upper", nargs);
      return NULL;
    }

  ptrdiff_t len = 0;
  if (!env->copy_string_contents (env, args[0], NULL, &len) || env_has_exit (env))
    return NULL;

  if (len <= 0)
    {
      signal_error_msg (env, "isotope-abi-str-upper: invalid string length");
      return NULL;
    }

  char *buf = (char *) malloc ((size_t) len);
  if (buf == NULL)
    {
      signal_error_msg (env, "isotope-abi-str-upper: out of memory");
      return NULL;
    }

  ptrdiff_t copy_len = len;
  if (!env->copy_string_contents (env, args[0], buf, &copy_len)
      || env_has_exit (env))
    {
      free (buf);
      return NULL;
    }

  ptrdiff_t payload_len = (copy_len > 0) ? (copy_len - 1) : 0;
  for (ptrdiff_t i = 0; i < payload_len; i++)
    {
      unsigned char ch = (unsigned char) buf[i];
      if (ch >= 'a' && ch <= 'z')
        buf[i] = (char) (ch - ('a' - 'A'));
    }

  emacs_value res = env->make_string (env, buf, payload_len);
  free (buf);
  return res;
}

static emacs_value
Fisotope_abi_vec_sum_and_scale (emacs_env *env, ptrdiff_t nargs,
                                emacs_value *args, void *data) EMACS_NOEXCEPT
{
  (void) data;
  if (nargs != 2)
    {
      signal_wrong_arity (env, "isotope-abi-vec-sum-and-scale", nargs);
      return NULL;
    }

  ptrdiff_t n = env->vec_size (env, args[0]);
  if (env_has_exit (env))
    return NULL;

  intmax_t factor = env->extract_integer (env, args[1]);
  if (env_has_exit (env))
    return NULL;

  intmax_t sum = 0;
  for (ptrdiff_t i = 0; i < n; i++)
    {
      emacs_value elem = env->vec_get (env, args[0], i);
      if (env_has_exit (env))
        return NULL;

      intmax_t val = env->extract_integer (env, elem);
      if (env_has_exit (env))
        return NULL;

      sum += val;
      emacs_value scaled = env->make_integer (env, val * factor);
      if (env_has_exit (env))
        return NULL;

      env->vec_set (env, args[0], i, scaled);
      if (env_has_exit (env))
        return NULL;
    }

  return env->make_integer (env, sum);
}

static emacs_value
Fisotope_abi_user_ptr_create (emacs_env *env, ptrdiff_t nargs,
                              emacs_value *args, void *data) EMACS_NOEXCEPT
{
  (void) data;
  if (nargs != 1)
    {
      signal_wrong_arity (env, "isotope-abi-user-ptr-create", nargs);
      return NULL;
    }

  intmax_t val = env->extract_integer (env, args[0]);
  if (env_has_exit (env))
    return NULL;

  struct isotope_abi_box *box
    = (struct isotope_abi_box *) malloc (sizeof (*box));
  if (box == NULL)
    {
      signal_error_msg (env, "isotope-abi-user-ptr-create: out of memory");
      return NULL;
    }
  box->value = (int64_t) val;

  emacs_value uptr = env->make_user_ptr (env, isotope_box_finalizer, box);
  if (env_has_exit (env))
    {
      free (box);
      return NULL;
    }

  env->set_user_ptr (env, uptr, box);
  if (env_has_exit (env))
    return NULL;

  struct isotope_abi_box *check
    = (struct isotope_abi_box *) env->get_user_ptr (env, uptr);
  if (env_has_exit (env))
    return NULL;

  if (check == NULL || check->value != (int64_t) val)
    {
      signal_error_msg (env, "isotope-abi-user-ptr-create: user_ptr mismatch");
      return NULL;
    }

  return uptr;
}

static emacs_value
Fisotope_abi_finalizer_count (emacs_env *env, ptrdiff_t nargs,
                              emacs_value *args, void *data) EMACS_NOEXCEPT
{
  (void) args;
  (void) data;
  if (nargs != 0)
    {
      signal_wrong_arity (env, "isotope-abi-finalizer-count", nargs);
      return NULL;
    }

  int64_t count = __atomic_load_n (&g_finalizer_count, __ATOMIC_SEQ_CST);
  return env->make_integer (env, (intmax_t) count);
}

static emacs_value
Fisotope_abi_signal_error (emacs_env *env, ptrdiff_t nargs, emacs_value *args,
                           void *data) EMACS_NOEXCEPT
{
  (void) data;
  if (nargs != 1)
    {
      signal_wrong_arity (env, "isotope-abi-signal-error", nargs);
      return NULL;
    }

  /* Validate that args[0] is a Lisp string before signaling (error MSG). */
  ptrdiff_t len = 0;
  if (!env->copy_string_contents (env, args[0], NULL, &len) || env_has_exit (env))
    return NULL;

  emacs_value sym = env->intern (env, "error");
  emacs_value list_fn = env->intern (env, "list");
  emacs_value data_list = env->funcall (env, list_fn, 1, &args[0]);
  if (!env_has_exit (env))
    env->non_local_exit_signal (env, sym, data_list);
  return NULL;
}

static emacs_value
Fisotope_abi_open_channel (emacs_env *env, ptrdiff_t nargs, emacs_value *args,
                           void *data) EMACS_NOEXCEPT
{
  (void) data;
  if (nargs != 1)
    {
      signal_wrong_arity (env, "isotope-abi-open-channel", nargs);
      return NULL;
    }

  int fd = env->open_channel (env, args[0]);
  if (env_has_exit (env))
    return NULL;
  if (fd < 0)
    {
      signal_error_msg (env, "isotope-abi-open-channel: open_channel failed");
      return NULL;
    }

  const char payload[] = "ISOTOPE_PIPE_OK\n";
  const size_t payload_len = sizeof (payload) - 1;
  size_t written = 0;
  while (written < payload_len)
    {
      ssize_t rc = write (fd, payload + written, payload_len - written);
      if (rc < 0)
        {
          if (errno == EINTR)
            continue;
          close (fd);
          signal_error_msg (env, "isotope-abi-open-channel: write failed");
          return NULL;
        }
      written += (size_t) rc;
    }

  if (close (fd) != 0)
    {
      signal_error_msg (env, "isotope-abi-open-channel: close failed");
      return NULL;
    }

  return env->make_integer (env, (intmax_t) written);
}

static void
bind_function (emacs_env *env, const char *name, emacs_value fn) EMACS_NOEXCEPT
{
  emacs_value fset = env->intern (env, "defalias");
  emacs_value sym = env->intern (env, name);
  emacs_value args[2] = { sym, fn };
  env->funcall (env, fset, 2, args);
}

int
emacs_module_init (struct emacs_runtime *runtime) EMACS_NOEXCEPT
{
  if (runtime->size < (ptrdiff_t) sizeof (*runtime))
    return 1;

  emacs_env *env = runtime->get_environment (runtime);
  if (env == NULL || env->size < (ptrdiff_t) sizeof (struct emacs_env_32))
    return 2;

  bind_function (
    env, "isotope-abi-version",
    env->make_function (
      env, 0, 0, Fisotope_abi_version,
      "Return 32 when emacs_env satisfies struct emacs_env_32 size.", NULL));

  bind_function (
    env, "isotope-abi-str-upper",
    env->make_function (
      env, 1, 1, Fisotope_abi_str_upper,
      "Return an ASCII-uppercased copy of string S via copy_string_contents.",
      NULL));

  bind_function (
    env, "isotope-abi-vec-sum-and-scale",
    env->make_function (
      env, 2, 2, Fisotope_abi_vec_sum_and_scale,
      "Scale integer vector V in place by FACTOR and return the original sum.",
      NULL));

  bind_function (
    env, "isotope-abi-user-ptr-create",
    env->make_function (
      env, 1, 1, Fisotope_abi_user_ptr_create,
      "Allocate a user_ptr holding VAL with an atomic GC finalizer.", NULL));

  bind_function (
    env, "isotope-abi-finalizer-count",
    env->make_function (
      env, 0, 0, Fisotope_abi_finalizer_count,
      "Return the number of executed isotope_abi_probe user_ptr finalizers.",
      NULL));

  bind_function (
    env, "isotope-abi-signal-error",
    env->make_function (
      env, 1, 1, Fisotope_abi_signal_error,
      "Signal a catchable Elisp error with MSG via non_local_exit_signal.",
      NULL));

  bind_function (
    env, "isotope-abi-open-channel",
    env->make_function (
      env, 1, 1, Fisotope_abi_open_channel,
      "Write ISOTOPE_PIPE_OK\\n to pipe process PROC via open_channel.", NULL));

  emacs_value provide = env->intern (env, "provide");
  emacs_value feat = env->intern (env, "isotope-abi-probe");
  env->funcall (env, provide, 1, &feat);

  if (env_has_exit (env))
    return 3;

  return 0;
}
