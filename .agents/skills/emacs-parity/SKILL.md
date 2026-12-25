---
name: emacs-parity
description: "Verified GNU Emacs 32.0.50 behavioral edge cases and 1:1 parity traps discovered against artifacts/oracle/install/bin/emacs. Read before writing any Elisp runtime, subr, reader, printer, compiler, or editor primitive in Bloodmacs."
---

# GNU Emacs 32.0.50 Parity Traps (Oracle-Verified)

Every rule below was live-verified against `artifacts/oracle/install/bin/emacs` and previously caught a real bug. Follow these 1:1.

## 1. Symbols, Constants, Functions & Calls
- `(set nil nil)` and `(set t t)` -> signal `setting-constant`.
- `(set :foo :foo)` and `(let ((:foo :foo)) :foo)` -> return `:foo` (allowed!); `(set :foo 1)` or `(makunbound :foo)` -> signal `setting-constant`.
- `(symbol-function 'unbound-sym)` -> returns `nil` (NOT `void-function`!).
- `(funcall 'if t 1 2)` and `(funcall 'some-macro 1)` -> signal `invalid-function` (NOT `void-function`, NEVER execute macro as function!).
- Call evaluation order: `(1 (signal 'arith-error nil))` -> `invalid-function`; `(no-such-fn (signal 'arith-error nil))` -> `void-function` (**validate/resolve function head BEFORE evaluating arguments**).
- `unintern` removes from obarray while keeping any live references to the uninterned `SymbolCell` valid.

## 2. Evaluator, Lexical/Dynamic Binding & Control Flow
- `defvar` / `defconst` mark `SYM_SPECIAL`; `defvar` does NOT overwrite an already-bound variable, `defconst` DOES overwrite.
- **Late `defvar` over captured lexical var:** `(let ((f (let ((x 10)) (lambda () x)))) (defvar x 99) (list (funcall f) x))` -> `(10 99)` (check `lex_stack` BEFORE `SYM_SPECIAL` in lexical lookup/assign; `bind_var` still routes `SYM_SPECIAL` strictly to `specpdl`).
- **Mixed lexical/dynamic calls:** closures record their own lexical vs dynamic mode (`env != V_UNBOUND` vs `V_UNBOUND`); calling a lexical closure inside `(let ((lexical-binding nil)) ...)` still uses lexical lookup, and calling a dynamic `defun` under `lexical-binding = t` still binds dynamically.
- **Inline `((lambda (x) (+ x y)) 5)`** inside `(let ((y 10)) ...)` captures the enclosing lexical frame (`15`).
- **Captured lexical boxes** store `(sym . val)` directly (1 cons/var, safe even when `val` is a cons cell like `(1 2)`!).
- **`quit`:** NOT caught by `(condition-case ... (error ...))`; ONLY caught by `(quit ...)` or `(t ...)`. Honored when `inhibit-quit` is `nil`, deferred when `inhibit-quit` is non-nil.
- **`throw`:** Check `vm.handlers` immediately — if no matching `eq` `Catch` handler exists, signal `(no-catch tag val)` right away (catchable by `condition-case`!).
- **`unwind-protect`:** Cleanup runs EXACTLY once; if cleanup signals or throws, that replaces the body result; improper cleanup tail `(unwind-protect 1 . 2)` signals `wrong-type-argument`.
- **Depth accounting:** Increment `depth` on EVERY recursive form entry (`let`, `let*`, `cond`, `if` multi-else, `condition-case`, macro re-eval) in both fast and spill paths so `max-lisp-eval-depth` and spill `256` match identically.

## 3. Numbers, Hash Tables, Char Tables & Lists
- **62-bit signed fixnum:** `[-2^61, 2^61 - 1]`; `(abs most-negative-fixnum)` promotes to bignum `2305843009213693952`.
- **`round` / `fround` / `big_to_f64`:** IEEE-754 **ties-to-even** (`(round 2.5) => 2`, `(round 3.5) => 4`, `(round -2.5) => -2`).
- **`%` vs `mod`:** `%` has dividend sign (`(% -7 3) => -1`); `mod` has divisor sign (`(mod -7 3) => 2`, `(mod 7 -3) => -2`); integer div/mod by `0` -> `arith-error`, while float/mixed `(mod 10.0 0.0)` / `(mod 10.0 0)` / `(mod 10 0.0)` -> `-0.0e+NaN`; `Inf`/`NaN` -> integer -> `range-error`; `min`/`max` propagate `NaN`; `(logb 0)` -> `-1.0e+INF`, `(logb ±Inf)` -> `1.0e+INF`.
- **Hash tables:** Emacs load factor is **0.80** (`count * 5 >= cap * 4`). `equal` hash depth-3 / breadth-16 cycle-safe.
- **Char tables:** Lookup & `map-char-table` precedence is `raw -> defalt -> parent`; `char-table-range` accepts `(from . to)` cons; `MAX_CHAR = 4194303` (`0x3fffff`).
- **Lists:** Every traversal uses Floyd cycle detection -> `circular-list` (never hang!); improper list where proper required -> `wrong-type-argument`; `sort` MUST be **stable**.

## 4. Reader, Printer, Format & Unicode
- **`print-level`** emits `"..."` (NOT Common Lisp `"#"`).
- **Raw bytes:** `prin1` octal-escapes raw bytes `>= 128` (`\200..\377`); reader supports `\x3fff80..\x3fffff` and `\C-1`; strings NEVER replace invalid UTF-8 with U+FFFD.
- **`format`:** `%x`/`%o` are signed (`-1`, `-0x1`, `+5`); `%c` enforces `0..=4194303` integer and emits raw byte for `0x3fff80..0x3fffff`; `%N$` updates `next_arg = pos_idx + 1`; `%+#.3o` / `% #.3o` suppress redundant `0` prefix when precision adds leading zeros.
- **Hangul Jamo:** `L[14]` is `"C"` (`HANGUL SYLLABLE CA` -> `0xCC28`, NOT `"CH"`).
