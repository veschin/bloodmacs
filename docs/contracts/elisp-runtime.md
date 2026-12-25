# Contract: Elisp runtime (ревизия 2026-12-25 v2)

- **Представление значений (`Value = u64`, 8 байт, `@derive(Copy)`, `@overflow(wrap)`):**
  - **2-битный low-tag для Fixnum (`v & 3 == 2`):** 62-битное знаковое целое `(v.to_i64() >> 2)`, диапазон ровно `[-2^61, 2^61 - 1]` — 1:1 с `MOST_NEGATIVE_FIXNUM..MOST_POSITIVE_FIXNUM` GNU Emacs 32!
  - **6 тегов по 3 бита для остальных значений:** `000` Immediate (`Nil=0`, `T=8`, `Unbound=16`, `Marker/Char`), `001` `SymId(u32)`, `011` `ConsId(u32)`, `100` `StrId(u32)`, `101` `VecLikeId(u32)` (`Vector`/`Closure`/`Record`/`HashTable`/`CharTable`/`Subr`/`Bignum`/`Buffer`/`Window`), `111` `FloatId(u32)`.
- **Типизированные пулы памяти (без универсального `Slot`):**
  - `Cons { car: u64, cdr: u64 }` = **16 байт** (4 ячейки на cache line), O(1) bump-pointer + 64-битный L2-резидентный bitmap freelist (`tzcnt`/`blsr`, 0 pointer-chasing и 0 записей в `Cons` при sweep, tail-truncation при сборке хвоста); никаких `gen`-проверок в горячем пути `car`/`cdr` (внешние FFI-ссылки валидируются в отдельной таблице `module_refs`).
  - Раздельные пулы `Vec<f64>`, `Vec<RawStr>`, `Vec<VecLike>`, `Vec<SymbolCell>`; `O(N)` линейный поиск свободных слотов **запрещён**.
- **Строки и кодировки:** внутреннее представление — Emacs raw multibyte/unibyte `Vec<u8>` (NUL, raw-байты `0x3fff80..0x3fffff` и суррогаты сохраняются без подмены на U+FFFD и без UTF-8 паник).
- **Символы и спецформы:** `SymbolCell` несёт `flags: u32` (`SPECIAL`, `CONSTANT`, `MACRO`, `INTERNED`, `KEYWORD`, `BOUND`, `FBOUND`) и предзабитые константные `SymId` спецформ/условий ошибок. `Set<str>` и `vm.intern(str)` на горячем пути `eval`/`signal` **запрещены**.
- **Единая модель исполнения (`eval` + `bytecode VM`):**
  - Общие `Vm`, `lex_stack`, `specpdl` и плоский `HandlerStack` (`struct Handler`, 16 Б, zero-alloc push/pop); ошибки `Control` — `@derive(Copy)` на `SymId(u32)` + `Value(u64)`.
  - Гибридный `eval`: быстрая нативная рекурсия до глубины 256 (нулевые аллокации, `< 100 нс` на `let+*`), автоматический spill на heap frame-stack при глубине `> 256` (выдерживает 100k при стеке 8 МБ).
- **Reader / Printer:** zero-copy сканер по `[u8]` (без `Vec<u32>`), итеративный разбор/печать (глубина 10000+ без рекурсии), единый выходной буфер `std.bytes.Bytes`, O(N) детекция циклов.
- **Корни GC и эффекты:** точные явные корни (глобалы, стек eval/VM, specpdl, буферы, окна, таблицы, module refs); внешние эффекты строго через `needs`/`provide`; никакого консервативного C-GC и UAF.
