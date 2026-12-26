# AGENTS.md — Bloodmacs Project Contract

**Project:** Full native rewrite of **GNU Emacs 32.0.50** in **Blood 0.0.22** (`/home/veschin/work/bloodmacs`).
**Oracle (READ-ONLY, NEVER MODIFY):** `artifacts/oracle/install/bin/emacs`, `emacs/`, `emacs/test/`, external packages, Doom Emacs. No `.bel` dialect.

---

## 1. Core Architecture (Frozen Contracts)

- **8-Byte Tagged `Value = u64`** (`runtime/value.blood`):
  - `v & 3 == 2`: **62-bit signed fixnum** `(v.to_i64() >> 2)` in `[-2^61, 2^61 - 1]` (exact Emacs 32 range).
  - `000` (`0`): Immediate (`V_NIL = 0`, `V_T = 8`, `V_UNBOUND = 16`, **Immediate `Subr(u16)` `>= 256`**: `mk_subr(id) = (id + 32) << 3`, zero heap allocs, zero GC tracing!).
  - `001` (`1`): `SymId(u32)` -> dense `vm.syms[id]` (`SymbolCell` with `flags: u32` bitmasks `SYM_SPECIAL..SYM_FBOUND`, ZERO `Set<str>`!).
  - `011` (`3`): `ConsId(u32)` shifted `<< 4 | 3` -> 16B `Cons` slab (`vm.cons`) with 64-bit hardware bitmap freelist (`tzcnt`/`blsr`).
  - `100` (`4`): `StrId(u32)` -> `vm.strings[id]` (`RawStr { bytes: Vec<u8>, multibyte: bool, alive: bool }`, raw Emacs bytes preserved — NEVER substitute U+FFFD!).
  - `101` (`5`): `VecLikeId(u32)` -> `vm.veclikes[id]` (`Bignum`, `Vector`, `Record`, `Closure`, `Finalizer`, `WeakTable`, `HashTable(u32)`, `CharTable(u32)`, `Subr(u16)`).
  - `111` (`7`): `FloatId(u32)` -> `vm.floats[id]`.
- **Dedicated Zero-Clone Slabs on `Vm` (`runtime/gc.blood`):** `vm.hash_tables[hid]`, `vm.char_tables[cid]`, `vm.syms[sid]`.
- **Shared Execution Stacks (`eval` + Bytecode VM):** `vm.specpdl`, `vm.lex_stack`, `vm.arg_stack`, `vm.bc_stack`, `vm.handlers` (`HandlerStack`), all rooted in Phase-1 GC; cache invalidation epochs `vm.gc_epoch`, `vm.mut_epoch`, `vm.fset_epoch`.
- **Disjoint `u16` `SubrId` Registry (`runtime/eval.blood`):**
  - `0..=99`: Task 05 pre-interned builtins (`+ - * / = < <= > >= 1+ 1- car cdr cons list eq eql equal not null consp setcar setcdr set symbol-value fset signal throw funcall apply`).
  - `100..=199`: `runtime/subr_data.blood` (predicates, symbols, reader/printer/format bridge).
  - `200..=299`: `runtime/subr_arith.blood` (arith, bitwise, `floatfns`, bignum).
  - `300..=399`: `runtime/subr_fns.blood` (lists, cycle-safe ops, stable `sort`, HOFs, plists, hash-tables).
  - `400..=499`: `runtime/subr_seq.blood` (arrays, vectors, records, strings, char-tables).
  - `500..=549`: `runtime/macro.blood` & `runtime/load.blood` (Task 07).
  - `550..=599`: `cli/` batch & ERT hooks (Task 08).

---

## 2. Blood 0.0.22 Performance & Syntax Taboos (MANDATORY)

1. **NEVER `let x = slice[i]` / `b.view_of()[0]` on non-`Copy` structs** (`VecLikeData`, `RawStr`, `HashTableData`, `Buffer`) — Blood silently deep-clones the struct and its inner `Vec`s (measured 3,600x slowdown!). Always index `vm.slabs[i].field` directly or match in place.
2. **NEVER put fixed-size `[T; N]` arrays inside structs stored in a `Vec`** for hot indexing (`vec[i].arr[j]` copies the whole `[T; N]` by value — measured 14x slowdown!). Use `Vec<T>` instead.
3. **Avoid returning large non-`Copy` `Result<u64, HeapError>` in tight loops** (64B `sret`): return `@derive(Copy)` `Control` or sentinel `V_UNBOUND` on hot paths; construct `HeapError` only in `@inline(never)` cold paths.
4. **Tight VM dispatch loops (RETRO-4, RETRO-9):** Keep hot loop locals minimal (bundle cold state in a struct, hoist `mut non_local` out of `while pc < end_pc`, use `std.mem.take` for hot `Vec`s like `stack`/`insns`/`consts`/`frames` and restore before cold/alloc/GC calls, end every hot `match` arm with `continue` so `non_local` checks sink out of the hot path, offload cold pure non-unwind ops to `@inline(never) exec_pure_op` to prevent register spills, and guard `vm.mut_epoch` with 1-bit `bc_watched_vl`/`bc_watched_str` bitsets so user `aset`/`nreverse`/`sort` never nuke `BcCache`).
5. **Bitwise NOT on integers:** Blood rejects `!u64` / `!u32` — always use `x ^ std.u64.MAX` / `x ^ 0xFFFFFFFFu32`.
6. **Other v0.0.22 syntax/lint rules:**
   - Do NOT write `let _ = (mut_param, ...)` (moves `mut` param -> `mut_place_empty`).
   - Char literals `'A'` require a typed slot (`let c: u8 = 'A'` or `65`, never `'A'.to_u32()`).
   - `$` interpolates inside `"..."`; use `$$` or raw `r"..."`.
   - Keep `@derive(Copy)` structs `<= 64` bytes (`lint[large_copy_struct]`).
   - Pre-`reserve` before every `while ... { v.push(...) }` loop (`lint[while_push_grow]`).
   - Guard division/modulo by 0 and shift counts `>= 64` BEFORE executing (`@overflow(wrap)` does NOT skip div-by-0 traps!).
   - **`view str` -> `str`:** call `.to_owned()` (NOT `.clone()`).
   - **`std.sys.Fs.stat` returns `lstat` metadata** (does NOT follow symlinks!). To follow symlinks like POSIX `stat`, check `if st.kind is .Symlink { let r = std.sys.Fs.resolve(path)?; return std.sys.Fs.stat(r)? }`. `std.sys.Fs.resolve` matches Emacs `file-truename` (keeps missing trailing components, fails `ELOOP` on cycles).

---

## 3. Execution, Host Resource & Git Rules

- **Host CPU/RAM Discipline (STRICT):** ALL `blood`, `emacs`, and `bench_gate` invocations MUST run sequentially, single-threaded, lowest priority:
  ```sh
  ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood ...
  ```
- **Subagent Authors:** NEVER run `blood build/check/test` from parallel authoring subagents. Only the coordinator builds/tests sequentially.
- **Stop-Tuning Rule on P0:** Once a task achieves **`<= 0.80x`** vs byte-compiled GNU Emacs 32.0.50 (and RSS `<=` C) and passes tests + independent review, STOP tuning and move immediately to the next task.
- **Git Identity & Hygiene:** Author/committer is `Oleg Veschin <veschindev@gmail.com>`. Track new files immediately (`git add -N` / `git add`), merge `--no-ff` into `main` after Gate + 2 clean passes, and push `origin`.
- **Project Skills:** Read `.agents/skills/emacs-parity/SKILL.md` for verified GNU Emacs 32.0.50 edge cases and `.agents/skills/bloodmacs-bench/SKILL.md` before adding benchmarks to `scripts/bench_gate/main.blood`.
