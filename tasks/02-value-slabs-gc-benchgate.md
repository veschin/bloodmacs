---
id: "02"
title: "8Б tagged Value (62-bit Fixnum), типизированные пулы, точный GC и `bench-gate`"
priority: "P0"
status: done
depends_on: ["G01"]
gate_out: "G02"
tz: ["FR-01", "NFR-01", "NFR-02", "NFR-03", "NFR-05", "NFR-10"]
scenarios: ["scenarios/02-value-slabs-gc-benchgate.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["runtime/value.blood", "runtime/pool.blood", "runtime/gc.blood", "scripts/bench_gate", "tests/runtime-alloc"]
---

## Outcome

Фундамент памяти без 350-байтного Slot и O(N)-аллокатора + автоматический гейт скорости: 8-байтный `Value = u64` (2-битный tag для **62-bit signed Fixnum `[-2^61, 2^61-1]`** + 6 трёхбитных тегов), раздельные плотные пулы (`Cons = 16 Б` с интрузивным O(1) freelist, `Float = 8 Б`, `RawBytes`, `VecLike`, `Bignum`), точный mark-sweep/compact GC с явными корнями/weak/finalizers и CLI-утилита `bench-gate` (гоняет Blood `--opt 3 --lto thin` vs `artifacts/oracle/install/bin/emacs` и возвращает exit 2 при любом замере `>= 1,0x`).

## Architecture & Budgets

- **Stage:** P0.A
- **C/Elisp источники оракула:** `emacs/src/lisp.h; emacs/src/alloc.c; emacs/src/data.c; emacs/src/bignum.c; emacs/src/floatfns.c`
- **Эталонные ERT-тесты:** `emacs/test/src/alloc-tests.el; emacs/test/src/data-tests.el; emacs/test/src/floatfns-tests.el`
- **Архитектура, data flow и перф-бюджет:** Битовая схема `Value = u64` (`@derive(Copy)`, `@overflow(wrap)`): `v & 3 == 2` -> 62-bit signed fixnum `(v.to_i64() >> 2)` (ровно `[-2^61, 2^61-1]` 1:1 с Emacs 32!); `000` Imm (`Nil=0`, `T=8`, `Unbound=16`), `001` `SymId(u32)`, `011` `ConsId(u32)`, `100` `StrId(u32)`, `101` `VecLikeId(u32)`, `111` `FloatId(u32)`. `Cons { car: u64, cdr: u64 }` = 16 Б (4 cons/cache line), free-chain интрузивно в `cdr` (`free_head: u32`), 0 `gen`-проверок в горячем `car`/`cdr` (внешние FFI-хэндлы валидируются отдельно). Бюджет (`bench-gate --opt 3 --lto thin`): `cons` alloc < 15 нс, `car`/`cdr` < 2 нс (`@budget(max_heap_allocs: 0)`), GC pause p99 < 1,0x C, RSS <= C.

## Subtasks

- Bad path: граничные fixnum MOST_POSITIVE_FIXNUM (2^61-1) и MOST_NEGATIVE_FIXNUM (-2^61) -> выполняются упаковка/распаковка, сложение, вычитание, умножение и унарный минус; then потеря бита знака, неверный диапазон или отсутствие промоута в bignum; invariant: диапазон 62-bit fixnum и промоут/демоут fixnum<->bignum 1:1 с GNU Emacs 32.0.50.
- Bad path: большие bignum, -0.0, +0.0, Inf и разные NaN -> выполняются big_to_f64 и сравнения eq/eql/equal; then округление ties-to-even или семантика eq/eql расходится с оракулом; invariant: big_to_f64 и eq/eql/equal 1:1 с GNU Emacs 32.0.50.
- Bad path: 1M циклов alloc/gc/free и жёсткий лимит alloc_budget -> пул переиспользует слоты и упирается в OOM; then линейный рост времени аллокации, UAF или паника вместо memory-full; invariant: аллокация O(1), живые корни не повреждены, OOM даёт memory-full.
- Bad path: циклический граф с weak-table и финализатором, оживляющим объект -> запускается полный цикл GC; then живой объект собран, финализатор вызван дважды или weak-запись не очищена; invariant: финализаторы выполняются ровно раз до очистки weak-таблиц.
- Bad path: запуск bench-gate на alloc 1M cons, car/cdr и GC + planted slow test -> сравниваются Blood (--opt 3 --lto thin) и GNU Emacs C; then bench-gate возвращает 0 на замедленном коде или реальный замер >= 1,0x vs C; invariant: bench-gate валит с exit 2 при >= 1,0x; все реальные замеры < 1,0x vs C, @budget(max_heap_allocs: 0) на car/cdr.
- Happy path: 8Б `Value` (62-bit Fixnum), типизированные пулы, точный GC и `bench-gate` проходят 1:1 тесты и строго `< 1,0x` против C.

## Exit gate

G02: `blood test`, `bench-gate` exit 0 (все замеры < 1,0x vs C + planted slow check exit 2), `@budget(max_heap_allocs: 0)` на accessors, независимое ревью и 2 чистых прохода.

## Verification evidence


- pending
- blood check && blood lint && blood test && ./artifacts/tools/bench_gate (+ --planted-slow) on main | 53/53 tests pass, 0 lint, 1M cons vs byte-compiled Emacs 32: alloc 0.6ns (8%), walk 1.3ns (20%), gc_dead 0us (0%), gc_50pct 1007us (16%), freelist_500k 0.8ns (12%), realloc 0.6ns (7%), RSS 21MiB vs 69MiB, planted-slow exit 2, independent review ACCEPT + 2 clean passes | single-host Zen 5 x86_64 Linux, batch runtime foundation only (Task 03+ pending)

