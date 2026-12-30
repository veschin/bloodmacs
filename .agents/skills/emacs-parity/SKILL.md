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

## 5. Text Properties, Overlays (`itree`), Buffers & Undo (Tasks 13–14)
- **Multibyte raw-byte merges (`buffer.c:2929-2970`):** Deleting `[0xC3, 0x20, 0xA9]` or inserting `[0xC3]` before `[0xA9]` can merge raw bytes into a valid UTF-8 sequence; snap mid-char `bytepos` forward via `advance_to_char_boundary` updating BOTH `bytepos` and `charpos` on `begv`, `pt`, `zv`, and every marker.
- **Read-only checks:** `(insert "")` and `(delete-region a a)` succeed in a read-only buffer; out-of-bounds `delete-region` signals `args-out-of-range` BEFORE `buffer-read-only`.
- **Property-change `limit` (`textprop.c:927-1114`):** Whenever `limit != nil`, forward scans (`next-single-property-change`, `next-property-change`) return **`limit`** (NEVER `nil`) on `limit <= pos`, empty buffer, `pos >= Z`, `limit > Z`, or no change; backward scans (`previous-*`) return **`limit`** on `limit >= pos`, empty buffer, `pos <= 1`, or no change. Always compare plists structurally (`plists_eq` / `intervals_equal`).
- **Sticky text properties (`intervals.c:1022-1145`):** `merge_properties_sticky` merges BOTH left (`!rear-nonsticky`) and right (`front-sticky`) properties (supporting both `t` and property-list forms like `(rear-nonsticky (a))`), with left winning on conflicts and inheriting each property's own stickiness as a list.
- **Overlays (`itree.c:1134`, `buffer.c:3123-3170`):**
  - Empty overlay `(p . p)` with `front-advance = t, rear-advance = nil` stays `(p . p)` on insert at `p` (`start_adv` requires `end_adv`!).
  - `(overlays-in beg end)` with `beg > end` returns `nil` (NEVER swap!).
  - `(overlays-in beg end)` with `beg < end` excludes empty `[end, end)` EXCEPT when `end >= Z` (empty overlay at EOF `Z` IS included!).
  - `evaporate` auto-deletes an overlay when `delete-region` or `move-overlay` collapses it to empty.
  - `overlay-properties` returns a fresh copy (`copy-sequence`).
- **Undo limits (`undo.c:311-360`):** `undo-strong-limit` NEVER discards the most recent undo group; ONLY `undo-outer-limit` (default `24_000_000`) can drop the newest group.
- **Batch CLI & `kill-emacs`:** `kill-emacs` bypasses both `condition-case` and `unwind-protect` (`Control.Exit(u8)`); `t`/float -> exit `0`, fixnum -> `n & 255`, string -> stderr + exit `1`; 2-arg `floor/ceiling/round/truncate` checks divisor `== 0` (`arith-error`) BEFORE `!is_finite` (`range-error`).

## 6. Files, Codings & Filelock (Task 16)
- **`detect_eol` (`coding.c:6370-6465`, `MAX_EOL_CHECK_COUNT = 3`):** Scan up to 3 EOL events. ANY bare `\n` (alone or mixed with `\r\n` / `\r`) yields Unix `.Lf` (preserving `\r` losslessly); `\r\n` mixed with lone `\r` (and no bare `\n`) yields DOS `.Crlf`; only lone `\r` yields Mac `.Cr`.
- **`substitute-in-file-name` (`fileio.c:2040-2048`):** `/~` resets prefix ONLY when followed by `'/'` or end-of-string (so `"/tmp/~lock.foo"` stays `"/tmp/~lock.foo"`).
- **`file-exists-p` vs `file-truename` on dangling symlinks:** `(file-exists-p dangling)` is `nil` (follows symlinks via `stat`); `(file-truename dangling)` succeeds and returns the resolved target path (matches `std.sys.Fs.resolve`).
- **Atomic write + backup ordering:** Write & `fsync` the new sibling temp file (`OpenHow.CreateNew`) FIRST, ONLY THEN update backup `path~`, and finally `rename(tmp, path)` — so `ENOSPC`/`EIO` mid-write leaves BOTH original `path` AND prior backup `path~` 100% untouched.
- **`.#lock` (`filelock.c:368-674`):** `unlock` verifies ownership (`I_OWN_IT`) before unlinking (never deletes a foreign live lock!); spoiled non-symlink `.#file` (e.g. a directory) or corrupt non-empty target fails `file-error` without deleting the spoiled entry; boot-time skew `> 1s` marks local locks stale even on recycled live PIDs.

## 7. Search, Regex, Syntax & Casefiddle (Task 15)
- **2-char comment style flags (`syntax.c:112-120`):** `'b'` applies ONLY to the **2nd char** of a 2-char comment starter (`COMSTART_SECOND`) and ONLY to the **1st char** of a 2-char comment ender (`COMEND_FIRST`); `'c'` is ORed across both chars (`bit 1`, style `2`, distinct from style `1` and `b+c = 3`, and distinct from generic `!`). Never OR `'b'` across both chars (breaks C/JS/Rust `/* \n */` vs `// \n`!).
- **`emacs-lisp-mode-syntax-table` (`0..127`):** `.`, `@`, `{`, `}`, and control chars `0..8, 11, 13..31, 127` are `SYNTAX_SYMBOL` (3); `\f` (12) is `SYNTAX_WHITESPACE` (0); `#`, `'`, `,`, `` ` `` are plain `SYNTAX_QUOTE` (6) with NO `FLAG_PREFIX`.
- **`scan-sexps` / `scan-lists`:** Does NOT reject mismatched paren pairs like `"(a]"` (`(scan-sexps 1 1) => 4`); going up `N` levels uses `count = -1, depth = N`. `SYNTAX_MATH` (`$`) does NOT open `in_string` in `parse-partial-sexp`.
- **Emacs regex traps (`regex-emacs.c`):**
  - `\{m,n\}?` is a greedy optional wrapper `(a\{m,n\})?` — NOT PCRE lazy interval (`(string-match "a\\{1,3\\}?" "baaaac") => (0 0)`, on `"aaa"` => `(0 3)`).
  - `[[:word:]]` and `[[:space:]]` consult the runtime `SyntaxTable` even for ASCII (`_` is NOT word, `$` IS word in `standard-syntax-table`; `\n` is NOT space in `emacs-lisp-mode-syntax-table`).
  - Fastmap for `[...]` MUST check Latin-1 `bits[2..4]` (`[é]`, `[ß]`) and disable fastmap for syntax-dependent `[:word:]`/`[:space:]`.
  - `\ca` matches `32..=127` (graphic + space + DEL, NOT C0 controls like `\n`/`\0`). `\(?N:...\)` sets explicit group number `N` and advances counter to `max(cur, N)`. Support `> 9` capture groups dynamically.
  - `replace-match` with `literal == nil` signals error on any unknown `\X` outside `\&`, `\\`, `\1..\9`.
- **Unicode casefiddle & raw bytes:**
  - `decode_utf8` maps raw invalid bytes `0x80..0xFF` to Emacs raw codepoints `0x3FFF80..0x3FFFFF` (never `128..255`, preventing Latin-1 collision).
  - `(upcase ?\u0131) => 305` (`ı` unchanged by `upcase`), while `(capitalize "\u0131") => "I"`.
  - Ligatures `ﬅ`/`ﬆ` (`U+FB05`/`U+FB06`) expand to `"ST"` / `"St"`; titlecase digraphs `ǅ`/`ǈ`/`ǋ`/`ǲ` preserve titlecase.
  - Greek contextual final sigma (`Σ -> ς`) skips `Case_Ignorable` combining marks (`(downcase "Α\u0301Σ") => "α\u0301ς"`).

## 8. Keymaps, Command Loop, `interactive` & Minibuffer (Task 17)
- **`define-key` `nil` vs `remove` (`keymap.c:778-788, 1076-1081`):** `(define-key child key nil)` stores explicit `BINDING_NIL` that **shadows** parent bindings (`(lookup-key child "a") => nil`, `(lookup-key child (kbd "C-x a")) => 1` when `C-x` is `nil`); ONLY `remove = t` deletes the entry so parent shines through. Across distinct active maps (minor vs global), `nil` in minor DOES fall through to global.
- **`lookup-key` (`keymap.c:420-480, 1278-1304`):**
  - Mid-sequence unbound/nil returns `.TooLong(offset + 1)` (`(lookup-key m (kbd "C-x 4 f")) => 2` when only `C-x a` is bound; `(lookup-key m (kbd "C-x 4")) => nil`).
  - `[t]` `default_binding` is ignored unless `accept-default` is non-nil; even WITH `accept-default = t`, specific bindings across the entire `parent` chain beat child's `[t]`.
  - Child prefix `C-x` + parent non-prefix `C-x` does NOT return `.TooLong(1)` from parent (`C-x b => nil`, `C-x b c => 2`).
- **Active keymap precedence (`keymap.c:1710-1830`):** `overriding-local-map` suppresses minor & local maps (`overriding -> global`), whereas `overriding-terminal-local-map` prepends above `minor -> local -> global`. `key-binding` merges prefixes step-by-step across active maps and returns `nil` (not `TooLong`) when a higher-precedence non-prefix shadows a longer sequence.
- **`interactive` & `safe_run_hooks` (`callint.c`, `keyboard.c`):** `'R'` (active region, arity 2 -> `nil nil` if inactive) and leading `'-'` (ignored) are valid; `call-interactively` saves `current-prefix-arg` before minibuffer I/O; `safe_run_hooks` catches errors and **removes** the failing hook from `pre-command-hook`/`post-command-hook`.
- **`try-completion` with `completion-ignore-case = t` (`minibuf.c:1779-1820`):** Count byte-distinct matches (so `("Foo" "foo")` has 2 matches -> returns `"foo"` / `"Foo"`, NEVER `t`!), prefer a candidate preserving `prefix`'s exact case (`("FOObar" "foobar")` + `"foo"` -> `"foobar"`), and fold Unicode (`"é"` -> `"Éclair"`).
- **`completing-read` empty `RET` (`minibuf.c:2014-2016`):** Pressing `RET` on empty input `""` ALWAYS exits immediately returning `def`/`""`, even when `require-match = t`.

## 9. Windows, Frames, TTY & Diff Redisplay (Task 18)
- **`select_window` & `--batch` frame sizing:** `select_window` MUST reject `minibuf_id`, internal split nodes, and dead windows. In GNU Emacs 32 `--batch`, `(set-frame-size (selected-frame) ...)` signals `"Cannot set size of tty root frame"`; use `(let ((window-min-height 1) (window-min-width 1)) ...)` for batch window-tree oracle tests.
- **Lazy-clear `GlyphMatrix` stale continuation cells:** When skipping full-matrix `clear_rect` for speed, `put_trunc_marker` MUST check `cur_col >= w && m.get_cell(last_x - 1, y).width == 2` before blanking `last_x - 1` — never trust a stale `width == 0` cell at `last_x` from the previous frame.
- **Control-char sanitization BEFORE `char_display_width`:** Because `char_display_width` returns `2` for C0 controls (`0x00..0x1F`, incl. `ESC = 0x1B`) and `DEL (0x7F)`, mode-line and echo-area renderers MUST sanitize `< 32`, `127`, C1 `128..159` (incl. 8-bit CSI `0x9B`), and raw Emacs bytes `>= 0x3FFF80` BEFORE calling `char_display_width`, preventing terminal escape injection and 2-col cursor desync.
- **Special TTY events (`KEY_MOUSE`) & self-insert bounds:** Map ALL non-Unicode TTY keys (`KEY_MOUSE`, `KEY_F1..F12`, nav keys) under `MOD_SPECIAL`, and gate self-insert strictly on valid Unicode scalars (`32 <= raw <= 0x10FFFF && raw != 127`) so special keys never fall through into `encode_utf8` as control bytes.

---

## 10. Bytecode VM & `.elc` Loader (Task 09 — `bytecode.c`, `lread.c`, `alloc.c`)

- **CFG verification on `Breturn` & `Bswitch`:** Even when merging edges into an already-visited `Breturn` (`135`), EVERY incoming edge MUST satisfy `depth >= 1` (else an 8-byte `[const, goto-if-not-nil-else-pop 7, goto 7, return]` bypasses verification and panics OOB). For `Bswitch` (`183`), validate jump-table targets at load time AND verify `entry_depths[abs_tgt] == (sp - base_sp)` at runtime to survive post-load `puthash` mutations.
- **Bytecode object validation & unibyte strings:** `make-byte-code` (`alloc.c:3470`) rejects multibyte bytecode strings (`error`); `.elc` `#[\dots]` reader forces bytecode strings unibyte (`lread.c:3284`). Lexical integer `arglist` templates must satisfy `tmpl >= 0`, `nonrest <= 65535`, `mandatory <= nonrest`, and `init_slots <= maxdepth`.
- **Macro rejection & `defalias`:** `(defalias 'm '(macro . #[...]))` keeps the `(macro . #[...])` cons cell intact in `sym.func` with `SYM_MACRO`; calling a macro via `Bcall` or `funcall` signals `invalid-function`.
- **`BcCache` epoch invalidation & GC rooting:** Maintain `vm.gc_epoch` (incremented in `gc_collect`), `vm.mut_epoch` (incremented on ALL in-place vector/string mutations: `aset`, `fillarray`, `nreverse`, `sort`), and `vm.fset_epoch` (incremented on ALL `sym.func` writes: `fset`, `defun`, `fmakunbound`, `autoload`, `register_subr`). Always root `closure_val` around `exec_closure_depth` and root ALL `parsed.forms` across `.elc` loading; preserve `.Throw`, `.Quit`, and `.Exit` (`kill-emacs`) verbatim through `(load "*.elc")`.
- **`.elc` reader edge cases:** `#@00` skips to EOF ONLY when NOT followed by another digit (`#@005...` is a 5-byte lazy doc); lazy docstrings unescape `^A^A -> \x01`, `^A0 -> \x00`, `^A_ -> \x1f`; `#n=#s(hash-table ...)` must patch in place + Floyd-check `data` cycles; `#n=#(...)`, `#n=#^[...]`, and `#n=#^^[...]` must consume `pending_labels` before reading inner elements.
- **Buffer opcode table (`bytecode.c:186-225`):** `116=interactive-p`, `117=forward-char`, `118=forward-word`, `119=skip-chars-forward`, `120=skip-chars-backward`, `121=forward-line`, `122=char-syntax`, `123=buffer-substring`, `124=delete-region`, `125=narrow-to-region`, `126=widen`, `127=end-of-line`, `147=set-marker`, `148=match-beginning`, `149=match-end`. Never hardcode offsets without testing every opcode against its exact symbol.

---

## 11. Compiler Frontend & `cconv` (Task 10 — `cconv.el`, `bytecomp.el`)

- **Compile-time environment isolation:** Take ONE immutable lazy snapshot of `vm.syms` before the first compile-time `eval`/`defmacro`, and restore `0..snap_len` + clear `SYM_FBOUND | SYM_MACRO | SYM_BOUND | SYM_SPECIAL` on `>= snap_len` + bump `vm.fset_epoch` on BOTH `Ok` and `Err` exit (prevents multi-`eval-when-compile` snapshot poisoning, `SYM_SPECIAL` leaks, File A -> File B `defmacro` pollution, and `eval-and-compile` error leaks).
- **Macro expansion in compiler:** Resolve symbol-alias chains (up to 64 hops) AND unwrap `(macro . expander)` cons cells before invoking the expander; delegate backquote `` ` `` directly to `runtime/macro.blood` subr `503` (handles `` `[1 ,x] `` vectors and nested backquotes).
- **`condition-case` under `lexical-binding: t` (`cconv.el:809-819`):** ALWAYS bind the error variable lexically even if declared `defvar`/special (emitting `"Lexical variable shadows the dynamic variable X"`), using ONE shared binding across all handler clauses (including 0 handlers).
- **Unused warning wording & point-in-time `defvar`:** Emit `"Unused lexical argument \`x'"` for function parameters vs `"Unused lexical variable \`x'"` for `let`/`condition-case`. Activate top-level `defvar`/`defconst` specials strictly at their point of declaration (never retroactively), and scope function-local `(defvar x)` strictly to the enclosing function.
- **`cond` lowering & header stripping:** Lower `cond` clauses strictly left-to-right and stop at the first `(t ...)` clause (no orphaned lambdas / bogus `FreeVarRef`). In function bodies, once `(declare ...)` or `(interactive ...)` is seen, stop accepting a docstring.
- **File-local `Local Variables:` cookie:** Scan only after the last `\f` (`0x0C`), require word boundary before `lexical-binding`, and strip trailing `; comment` before comparing value to `nil`.

## 12. Bytecode Codegen, `byte-opt`, & `.elc` Emitter (Task 11)
- **`.elc` format version:** GNU Emacs 32.0.50 uses format version `31` (`0x1f`, header `;ELC\x1f\x00\x00\x00\n`), NOT `23`.
- **Lazy docstring offset (`(#$ . OFFSET)`):** 0-based byte offset pointing directly to the first byte of the escaped docstring payload immediately after `#@LEN ` (NOT 1-based). `LEN = escaped.len() + 2` (1 leading space + escaped bytes + 1 trailing `\x1f`). Escape `\x01 -> \x01\x01`, `\x00 -> \x010`, `\x1f -> \x01_` (1:1 `doc.c` `get_doc_string`).
- **Lexical `defun` / `defmacro` inside `let`:** When a `defun` or `defmacro` captures enclosing lexical slots (`captures.len() > 0`), emit `(make-closure proto cap0 ...)` (and `(cons 'macro (make-closure ...))` for lexical `defmacro`) rather than a bare constant closure.
- **Hot-loop bytecode parity:** Emit `(funcall f a1..aN)` directly as `Bcall N` (zero `funcall` subr hop), emit `StackRef(0)` as `Bdup` (opcode `137`), keep `while` top-tested (`L_loop: cond; GotoIfNil L_done; body; Discard; Goto L_loop`), and fold `Dup + StackSet(off) + Discard -> StackSet(off - 1)` (`off >= 2`) / `Dup + VarSet(s) + Discard -> VarSet(s)`.
- **Constants vector & unreadable types:** Share ONE `#n=`/`#n#` circle-tracking state across ALL slots of `[c0 c1 ...]` so cross-slot `eq` identity survives reload, and serialize `HashTable` (`#s(hash-table ...)`) and `CharTable` (`#^[...]`) in readable Emacs syntax.
- **Atomic `.elc` writes:** Never use a predictable `.BASENAME.tmp` name with `Create`; use a unique nonce sibling path `.BASENAME.<nonce>.tmp` opened with `std.sys.OpenHow.CreateNew` (`O_CREAT | O_EXCL`, retrying on `.Exists`), `fsync`, and `rename`, with `errdefer` cleanup.
- **Constant variables vs self-evaluating symbols (Task 12):** ONLY `nil`, `t`, and `:keywords` (`SYM_KEYWORD`) are self-evaluating (`.Const(sym)`). Non-keyword `SYM_CONSTANT` variables like `most-positive-fixnum` MUST compile to `.DynRef(sid)` so they read their runtime value!
- **`length=`, `length<`, `length>` (`fns.c`):** Must accept positive and negative bignums (`CHECK_INTEGER`), treat dotted lists `(1 . 2)` as finite length = cons count (no `wrong-type-argument` on dotted tail!), and use Brent cycle detection so cyclic lists have infinite length (`length=`/`<` -> `nil`, `length>` -> `t`) without hanging on `most-positive-fixnum` or `(expt 2 80)`.
- **`batch-byte-compile` (`bytecomp.el:5753`):** Requires `--batch` (`noninteractive` non-nil, else error `` `batch-byte-compile' is to be used only with -batch ``), accepts directory arguments (compiling `*.el` inside), and formats top-level warnings under `In toplevel form:\n` consistently even when first in file.

## 13. Bootstrap, `.bdmp` Dump Validation & Startup (Task 19)
- **`with-temp-buffer` hygiene (`subr.el:5471`):** MUST bind an **uninterned** symbol `(make-symbol "temp-buffer")`, NEVER an interned `'temp-buffer`, or user `(let ((temp-buffer ...)) (with-temp-buffer ...))` gets captured and `(setq temp-buffer nil)` leaks the temp buffer.
- **`save-excursion` / `save-current-buffer` / `save-restriction`:** Special forms emitting `OP_SAVE_EXCURSION (138)` / `OP_SAVE_CURRENT_BUFFER (114)` / `OP_SAVE_RESTRICTION (140)` + body + `Unbind(1)` — match by pre-interned SymId on `FrontendCtx` (zero hot-path `str` clone, never matches uninterned `#:save-excursion`).
- **`.bdmp` binary image security invariants:** Beyond SHA-256 and build fingerprint, ALWAYS verify: (1) monotonic non-overlapping 8B-aligned segment ranges (`offset >= prev_end`), (2) `count + tombstones < cap` AND `empty_cnt > 0 && live_cnt == count && tomb_cnt == tombstones` in `obarray`/`hash_tables` (prevents infinite linear-probe hangs!), (3) unique non-aliased `HashTable`/`CharTable` slab references (prevents GC double-free), (4) valid `pure_str_table` handle & acyclic live `CharTable.parent` chains.
- **Startup order & flags (`emacs.c` / `startup.el`):** Initialize `capture_stdio`, `noninteractive`, and `default-directory` BEFORE running `init.el`; `-q`/`--no-init-file` AND `-Q` both suppress `init.el`; `--dump-file` exits `1` on corrupt/mismatched dump; `-nw` surfaces `init.el`/`--debug-init` errors in the interactive TTY echo area.

## 14. Extended Core Libraries & Bytecode Runtime Parity (Task 20)
- **Minimal lexical closure capture (`eval.c` `Ffunction` / `Fmake_interpreted_closure`):** Only capture free lexical variables actually referenced in the lambda body and not shadowed by its parameter list. Two identical lambdas constructed at different `let` depths MUST be `equal` (`nadvice` `remove-function` relies on this!).
- **Compiled `defvar` / `defconst` (`eval.c`):** Byte-compiled `.elc` forms emit C subrs `defvar-1`, `defconst-1`, and `internal--define-uninitialized-variable` so `SYM_SPECIAL` (`declared_special`) is marked at load time even when the variable is already bound, while keeping `defvar` `initvalue` lazy (only evaluated when unbound).
- **`macroexpand-1` on byte-compiled macros:** Unwrap `(macro . expander)` BEFORE testing `SYM_MACRO`; `defalias` stores a `(macro . #<bytecode>)` cons in `sym.func` without necessarily setting `SYM_MACRO` on the symbol flags.
- **`compiler-macro` expansion (`bytecomp.el`):** Check `(get head 'compiler-macro)` during macro expansion in the compiler frontend; if the expander returns a form `eq` to the input form, stop expanding.
- **EIEIO `cl-defgeneric` dispatch MRO (`eieio-core.el:1044`, `cl-preloaded.el:286`):** `eieio--class-precedence-list` obeys `:method-invocation-order` (`:depth-first` / `:breadth-first` / `:c3`), whereas `cl-generic` method dispatch walks `cl--class-allparents`, which ALWAYS uses C3 linearization! Keep `:mro` and `:dispatch-mro` separate.
- **`seq-group-by` (`seq.el:596`):** Iterates `(seq-reverse sequence)` pushing new keys to the head of `acc`, so the last-seen group key appears first while elements within each group keep original forward order.
- **`rx` (`rx.el:1533`):** Both `rx-define` and `rx-let` reject redefining built-in names in `rx--builtin-names` (including `num`); `(or "bar" "foo")` of multi-char strings emits `\(?:bar\|foo\)` (`prec = 'atom`), whereas single-char strings collapse to `[ab]`.
- **`cl-type-of` (`data.c:205`):** Returns `'null` (for `nil`), `'boolean` (for `t`), `'symbol`, `'fixnum`, `'bignum`, `'float`, `'string`, `'cons`, `'vector`, `'hash-table`, `'char-table`, record slot 0 (for records), `'subr`, `'compiled-function`, or `'interpreted-function`.
- **`range-compress-list` (`range.el`):** Compresses adjacent integers into `(START . END)` conses and leaves isolated integers as bare fixnums (e.g. `(1 2 3 5 6 8)` -> `((1 . 3) (5 . 6) 8)`).

## 15. Native Formats (`json`/`xml`/`zlib`/`sqlite`) & Dynamic Modules (`emacs-module.h`) (Tasks 24–25)
- **JSON (`json.c`):** Reject `±Infinity`/`NaN`, bare `:` plist keys, and non-whitespace trailing tokens (`is_json_token_char`); deduplicate plist keys by symbol identity.
- **SQLite (`sqlite.c`):** Guard `i64::MIN / -1` (`SIGFPE`) and integer overflow promotion to float; check `?NNN` parameter index overflow; enforce statement-atomic `INSERT`/`UPDATE` constraints and `CREATE UNIQUE INDEX`; use `OpenHow.CreateNew` + `Fs.sync(.Stable)` for atomic DB durability.
- **zlib (`decompress.c`):** Verify partial RFC 1950 zlib header checks; zero-copy `BufferTable.insert_owned_raw(move vec)` gives `<= 0.91x` vs C `libz` on 10 MiB gzip.
- **Dynamic Modules (`emacs-module.c`):**
  - `copy_string_contents` rejects unibyte strings containing any raw byte `>= 0x80` with `(wrong-type-argument unicode-string-p str)` even if those bytes look like valid UTF-8.
  - Returning `NULL` (`EMACS_VALUE_NULL`) from a module function without setting `non_local_exit` is an error (signals `error`), NEVER `.Ok(nil)`.
  - `make_global_ref` is a no-op returning `NULL` when `pending_exit != Return`; invalid handle when `pending_exit == Return` sets `Signal`.
  - ELF64 pre-flight MUST inspect ONLY `SHT_DYNSYM` (11, never `SHT_SYMTAB`) and verify `STV_DEFAULT` (0) or `STV_PROTECTED` (3) visibility (`(st_other & 3)`).
  - Never root module tables or NLE slots on public interned obarray symbols — use private uninterned symbols (`runtime.obarray.make_symbol`) and private uninterned slot-2 sentinels on `user-ptr`/`module-function` records so Elisp cannot forge or clobber them.
  - Blood `c_sources` in `package.blood` MUST pass `c_flags: ["-O3"]` for hot C bridges; inline x86-64 fiber switches MUST protect the 128-byte System V red zone (`subq $128, %rsp` / `addq $128, %rsp`) and avoid `call`/`ret` RSB desync (`leaq 1f(%rip), %rax; ... jmp *%rax`).
  - `std.text.from_utf8(vec)` takes `Vec<u8>` by `view` (NOT `[u8]`, NOT `move`).

## 16. Async Processes (`process.c`), Codings (`coding.c`), CCL (`ccl.c`) & UAX #9 Bidi (`bidi.c`) (Tasks 21–22)
- **PTY cleanup (`process.c`):** Send `SIGKILL` to the child process BEFORE closing `master_fd`, otherwise the kernel delivers `SIGHUP` first and masks the expected `SIGKILL` status.
- **CCL (`ccl.c:892`, `ccl.c:1185-1198`):**
  - `buf_magnification == 0` sets `dst = NULL` inside `ccl_driver`, so write opcodes fail with `CCL_STAT_INVALID_CMD` even inside `ccl-execute-on-string`, while read + register-only programs still succeed.
  - In `ccl_expr_self`, `CCL_RSH8` and `CCL_DIVMOD` write `reg[7]` FIRST and then operate in-place on `reg[rrr]` — when `rrr == 7`, `17 divmod 5` computes `r7 = 17 % 5 = 2`, then `r7 = 2 / 5 = 0`! In `ccl_set_expr`, `lhs` is snapshotted first so `reg[7]` ends as the remainder `2`.
- **Coding systems & Normalization (`coding.c`, `ucs-normalize.el`):**
  - Under `emacs -Q --batch`, `ucs-normalize-*-string` requires `(require 'ucs-normalize)` first.
  - `iso-2022-7bit` prioritizes `chinese-gb2312` (`ESC $ A`) over `japanese-jisx0208`; use `iso-2022-jp-unix` for JIS X 0208 (`ESC $ B`).
  - GNU Emacs 32 has no built-in `utf-32le-unix` / `utf-32be-unix` coding systems in `(coding-system-list)`.
  - In Elisp multibyte string literals, octal escapes like `"\351\u041f"` produce a raw byte (`0xE9`, encoded as 1 byte in UTF-8), whereas `"\u00e9\u041f"` produces `U+00E9` (2-byte UTF-8 `0xC3 0xA9`).
- **Bidi (`bidi.c`):** Hoist all per-paragraph `Vec`s (`types`, `para_levels`, `stack`, `non_x9`, `runs`, `seq_buf`, `open_stack`, `pairs`) into a single reusable `BidiScratch` struct and decode UTF-8 in a single pass with direct `u8` table lookup (`UnicodeTables.bidi_class_u8`) to avoid per-paragraph heap allocation overhead.

## 17. File Handlers (`fileio.c`/`inotify.c`) & Packages (`package.el`/`use-package`/`loaddefs-gen.el`) (Tasks 23, 26)
- **`file-name-handler-alist` `/:`-quoting + `.gz` (`fileio.c`):** `(find-file-name-handler "/:/tmp/foo.gz" 'insert-file-contents)` returns **`jka-compr-handler`** (NOT `file-name-non-special`) because `\.gz\'` matches at a strictly higher byte offset than `\`:`; `jka-compr-handler` then inhibits itself and delegates the raw read to `file-name-non-special`, which strips `/:`.
- **`inotify` watch lifecycle (`inotify.c`):** Never destroy/recreate the kernel `inotify`+`epoll` FD in tight `0 -> 1 -> 0` loops when measuring batch watches; keep one shared `ifd` across all active watches and close it cleanly once active watch count drops to `0` (`0` leaked FDs).
- **`loaddefs-gen.el` `*-pkg.el` files:** Do NOT skip files blindly by `.ends_with("-pkg.el")` — a package literally named `foo-pkg` has its main source file `foo-pkg.el` (whereas its descriptor file starts with `(define-package ...)`). Always check the first non-comment S-exp for `(define-package` before skipping.
- **Package directory `<name>-<ver>` splitting (`package.el`):** Package names can end in `-<digits>` (`syn-pkg-0-1.0.0`) AND versions can contain hyphens (`foo-1.2-3`). Disambiguate by checking whether `<dir>/<cand_name>.el` exists!
- **`use-package` `:preface` (`use-package-core.el`):** `:preface` runs BEFORE `:if` and wraps its forms in `(eval-and-compile ...)`; under `lexical-binding: t`, `eval-and-compile` evaluates at top-level/dynamic scope (`defvar` variables are mutated, NOT enclosing `let` lexicals).

## 18. Verified Live-Oracle Traps from Core Runtime & Editor Parity (Tasks 13–16)
- **Pure-ASCII strings & `symbol-name` are UNIBYTE (`multibyte = false`):** In GNU Emacs 32, `"abc"`, `""`, and pure-ASCII `(symbol-name 'foo)` have `multibyte = false`. Preserve raw unibyte symbol names losslessly across `make-symbol`, `intern`, `intern-soft`, `unintern`, `prin1-to-string`, and `.bdmp` reload using `SYM_UNIBYTE` + `vm.sym_raw_names` + `hash_unibyte_sym`.
- **`specpdl_unwind_one` flag mask:** When unwinding a dynamic binding, restore ONLY `SYM_BOUND` — NEVER clobber `SYM_FBOUND | SYM_MACRO | SYM_SPECIAL | SYM_UNIBYTE | SYM_INTERNED`!
- **Canonical `.bdmp` `load-suffixes`:** Dumping `loadup.el` with `dump-mode "pbootstrap"` uses `load-suffixes = (".el")` so source `.el` files load cleanly; after loading `bootstrap-emacs.pdmp`, ALWAYS restore `(setq load-suffixes (list ".elc" ".el"))` before writing final `bloodmacs.bdmp`, or runtime autoloads (`bytecomp.elc`, `warnings.elc`, `ert.elc`) break!
- **`insert-file-contents` `VISIT` sets `buffer-file-name` BEFORE `file-missing` (`fileio.c` + `files.el:2843-2860`):** When `VISIT` is non-nil, `insert-file-contents` MUST set buffer-local `buffer-file-name` to `filename` even when the file does not exist yet (and before signaling `file-missing`), because `find-file-noselect-1` immediately executes `(file-truename buffer-file-name)` after catching `file-error`. Leaving `buffer-file-name = nil` breaks `find-file` globally (`substring(nil)`).
- **Bytecode numeric/comparison opcodes MUST accept `Marker` (`bytecode.c`):** Slow paths of `eqlsign`, `lss`, `gtr`, `leq`, `geq`, `plus`, `diff`, `mult`, `quo`, `rem`, `add1`, `sub1`, `negate`, `max`, `min` in `core/runtime/bytecode.blood` MUST extract marker positions (just like interpreted Elisp) — byte-compiled `pp.elc` runs `(< (point) end)` where `end` is a marker!
- **`upcase`/`downcase` with event modifier flags (`casefiddle.c`):** `(upcase ?\A-\C-\H-\S-\s-\M-\xff)` (`0x0FC000FF`) must preserve modifier bits (`>= 0x400000`) and case-convert the base character (`0xFF -> 0x178`), NOT fail `wrong-type-argument` or `args-out-of-range`.
- **`float-time` precision (`timefns.c`):** Must return sub-microsecond precision (not 0.1s ticks) — `regex-emacs-tests.el` (`regexp-memoization-works`) compares timing ratios of microsecond regex matches.
- **`Vm.equal` on `.Overlay` (`fns.c` `internal_equal`):** Two overlays are `equal` iff they belong to the same buffer, have identical start and end positions, and have `equal` plists (independent of `front-advance`/`rear-advance` flags).
- **`call-interactively` autoload resolution (`callint.c`):** Must call `autoload-do-load` on autoloaded commands (e.g., `dabbrev-expand`) before checking `commandp` and reading the interactive spec.
- **`propertize` arity error (`editfns.c`):** Odd total arg count (even number of property args) is valid; even total arg count (odd number of property args) signals `wrong-number-of-arguments` (NOT generic `error`).
- **`format` text properties & `%b`/`%B` (`editfns.c`):** `format` preserves text properties from both the format string and `%s` arguments, deep-copies `composition` property values so repeated occurrences are not `eq`, supports `%b`/`%B` binary conversions for ints/floats/bignums, prints negative `#` hex as `-0x...`, and signals exact `(error "Not enough arguments for format string")` on out-of-range `%N$`.

## 19. Interactive Minibuffer, Startup Lifecycle, Childframes, Fonts & Real-Workload Parity (2026-12-30 Audit)
- **`.bdmp` `custom-delayed-init-variables` guard (`startup.el`):** NEVER evaluate `custom-delayed-init-variables` when `opts.dump_out` is `.Some(...)`! Evaluating under `--batch` (`noninteractive = t`) permanently bakes `global-font-lock-mode = nil` and `custom-delayed-init-variables = t` into `bloodmacs.bdmp`, killing syntax highlighting in ALL interactive sessions. Always run `(run-hooks 'after-init-hook 'delayed-warnings-hook)` in ALL non-batch sessions including `-Q` (`startup.el:1718`).
- **GUI & `-nw` Startup Order (`startup.el:frame-initialize`, `command-line-1`, `frame-notice-user-settings`):** Load `early-init.el` -> initialize PGTK frame (`window-system = 'pgtk`, `(display-graphic-p) = t`, `(display-multi-font-p) = t`) OR enter idempotent raw TTY termios (preventing boot-time canonical echo into terminal emulators!) -> `before-init-hook` -> `init.el` -> `after-init-hook` -> `(command-line-1 nil)` (required so `:after command-line-1` advices such as `doom-finalize` run in BOTH GUI and `-nw`) -> `emacs-startup-hook` -> `(frame-notice-user-settings)` -> `window-setup-hook`. Never clobber `frame-parameter` `'font` with `"Monospace 11"` or `"tty"` after `init.el`.
- **Real Minibuffer Entry/Exit & Prompt Stickiness (`minibuf.c:861-891, 1016-1035, 1231`):**
  - ALWAYS route interactive `read-from-minibuffer`/`read-string` (both `-nw` and GUI) through the real `*Minibuf-N*` buffer + `minibuffer-setup-hook` + `pre-command-hook` + `post-command-hook` + `recursive-edit` + `minibuffer-exit-hook` + unified `core.host_redisplay` (NEVER a fake readline loop, which breaks Vertico, Marginalia, Evil-Ex `evil-ex-remove-default`, and leaks TTY ANSI to `FD 1` in GUI!).
  - ALWAYS apply `front-sticky t`, `rear-nonsticky t`, and `field t` IN ADDITION TO `minibuffer-prompt-properties` — omitting `rear-nonsticky t` causes typed input to inherit `read-only`/`cursor-intangible`/`field` and makes `cursor-sensor--move-to-tangible` jump point to `1` (typing BEFORE the prompt: `ont/f`, `emacs-verM-x`!).
  - Call `(minibuffer-mode)` on minibuffer entry (`depth > 0`) and `(minibuffer-inactive-mode)` on unwind (`minibuf.c:1231`).
- **`kill-all-local-variables` `permanent-local-hook` (`buffer.c:1209-1236`):** When a buffer-local variable's `permanent-local` property equals `'permanent-local-hook` (NOT `t`), NEVER keep the entire list — filter it to keep ONLY `t` and symbols whose own plist carries non-nil `permanent-local-hook` (updating BOTH `LocalBinding.val` and `vm.syms[si].val`). Failing this leaks `post-command-hook` functions (`vertico--exhibit`, `sp--post-command-hook-handler`, `corfu-auto--post-command`) across every major-mode change and minibuffer prompt!
- **Active Minibuffer in Window Traversal & Secondary-Frame Root Windows (`window.c`):**
  - `window-list`, `window-list-1`, `previous-window`, and `get-buffer-window` MUST include the minibuffer window when `MINIBUF` is `t`, OR when `MINIBUF` is `nil` and `minibuf.depth > 0` (otherwise `(get-buffer-window-list)` returns `nil` for `*Minibuf-1*` and crashes `marginalia--affixate`!).
  - `frame-root-window` (`&optional FRAME-OR-WINDOW`) accepts EITHER a frame OR a live window (resolving its owning frame!), and every secondary/child frame MUST have its own dedicated `.Leaf` root window (never return the primary frame's `.VCombine` root window, which crashes Corfu's `(set-window-buffer (frame-root-window child) *corfu*)`).
  - On Wayland, `gtk_window_move` is ignored on `GTK_WINDOW_POPUP`; composite visible `parent-frame` childframes (Corfu/Flymake/Posframe) directly onto the parent Cairo surface in `core/host_redisplay.blood`.
- **Fonts, Faces, Line Numbers & Zero GUI `FD 1` Writes (`font.c`, `xfaces.c`, `xdisp.c`, `term.c`):**
  - Enumerate real installed Linux font families via Fontconfig (`libfontconfig.so.1`), never a hardcoded fake list.
  - Propagate `'default` face `:font`/`:family`/`:height` (and `font-spec`/`font-object` values in `modify-frame-parameters`) to `AbiBridge.pgtk_set_font` and frame parameter `'font`, ignoring placeholder family names `"default"`/`"unspecified"`.
  - Render `display-line-numbers` (`t`, `'relative`, `'visual`, honoring `display-line-numbers-width`, `display-line-numbers-disable`, `line-number` / `line-number-current-line` faces) directly in `ui.redisplay.layout_window_xdisp` for BOTH TUI and GUI.
  - Guard ALL `write_stdout_raw` / `send-string-to-terminal` / `tty_render_*` paths so GUI mode (`internal--pgtk-active`) writes strictly `0` bytes to `FD 1`.
- **Real-Workload Performance Traps (`regex-emacs.c`, `comp.c`):**
  - In `re-search-forward`/`re-search-backward`/`looking-at`, NEVER call `collect_syntax_prop_runs` when `RegexProg.uses_syntax == false` (doing so scans the entire buffer's intervals and disables `fastmap` in every `emacs-lisp-mode` buffer where `parse-sexp-lookup-properties = t`, causing a 21x slowdown!), and always restrict range scans + use `charpos_to_bytepos_cached` / `bytepos_to_charpos_cached`.
  - In `native_comp.blood:exec_native_func`, cache per-unit `consts_cache` keyed by `(cu_val, gc_epoch)` (borrowed via `std.mem.take` + `defer`, re-entry safe) and NEVER re-copy `data_vec` on ordinary `vm.mut_epoch` mutations; persist `.eln` cache under `$XDG_CACHE_HOME/bloodmacs/eln/` (`~/.cache/bloodmacs/eln/`), never ephemeral `/tmp`.

## 20. Baseline B0 Forensic Traps (Vanilla Emacs 498-File ERT & `-Q -nw` Audit)
- **Lexical closure parameter vs `SYM_SPECIAL` (`eval.c:3453`, bug#47552):** `bind_closure_call` MUST bind a lexical closure's formal parameter lexically even if that symbol is marked `SYM_SPECIAL` by a later/global `defvar` (fixes `cl-macs-tests.el` and `rx-tests.el`).
- **Special-form symbols are NOT `SYM_SPECIAL` (`obarray`):** The 21 special-form symbols (`function`, `lambda`, `quote`, `if`, `let`, `let*`, `progn`, `while`, `cond`, `and`, `or`, `setq`, `defvar`, `defconst`, `catch`, `condition-case`, `unwind-protect`, `save-excursion`, `save-current-buffer`, `save-restriction`, `interactive`) MUST NOT carry `SYM_SPECIAL` (fixes `align-tests.el`).
- **Atomic replace excursion & overlay adjustment (`insdel.c:342`):** `replace-buffer-contents` / `do_replace_range_atomic` MUST adjust `save-excursion` markers and overlays atomically for the common prefix/suffix delta — NEVER as a naive delete-then-insert sequence (fixes `electric-tests.el`).
- **Compile-time folded sorted regex `CharRange` binary search (`regex-emacs.c`):** Never linearly scan 200–450 unsorted `CharRange`s calling `case_fold_char` 2x per range per character; fold & sort ranges at compile time and binary-search at match time (48.5x faster, fixes `ucs-normalize-tests.el` timeout).
- **Zero-move 2-segment gap search & incremental `syntax-table` runs (`search.c`, `syntax.c`):** Never call `ensure_accessible_contiguous` (moving the gap across 500 KiB on every mid-edit search -> 3.86x slowdown); scan the two gap segments via `std.bytes.find_byte` (`GapSliceView`), and in `parse-partial-sexp` scan `syntax-table` text properties incrementally inside `[from..to]` rather than across the entire buffer (fixes `js-tests.el` 26.3x timeout).
