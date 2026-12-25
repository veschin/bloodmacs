---
id: "06"
title: "Базовые встроенные функции C-ядра (`data`, `fns`, `arith`, списки, векторы, строки)"
priority: "P0"
status: pending
depends_on: ["G05"]
gate_out: "G06"
tz: ["FR-01", "FR-11", "NFR-01", "NFR-03", "NFR-10"]
scenarios: ["scenarios/06-core-subrs-builtins.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["runtime/subr_data.blood", "runtime/subr_fns.blood", "runtime/subr_arith.blood", "runtime/subr_seq.blood", "tests/runtime-subrs"]
---

## Outcome

Полный набор чистых C-примитивов, требуемых стандартными ERT и библиотеками: `data.c` (предикаты, `aref`/`aset`, `car`/`cdr`/`setcar`/`setcdr`, арифметика, битовые операции, `floatfns`), `fns.c` (`length`, `nth`, `nthcdr`, `memq`/`member`/`assq`/`assoc`, `append`, `nconc`, `reverse`/`nreverse`, `sort`, `copy-sequence`, `concat`, `vconcat`, `substring`, `mapcar`/`mapc`/`mapconcat`, `equal`, `plist-get`/`plist-put`) и единая `u16` таблица `Subr`.

## Architecture & Budgets

- **Stage:** P0.A
- **C/Elisp источники оракула:** `emacs/src/data.c; emacs/src/fns.c; emacs/src/floatfns.c; emacs/src/bignum.c`
- **Эталонные ERT-тесты:** `emacs/test/src/data-tests.el; emacs/test/src/fns-tests.el; emacs/test/src/floatfns-tests.el`
- **Архитектура, data flow и перф-бюджет:** Диспетчеризация встроенных функций по `subr_id: u16` в плоском `match` (0 строковых сравнений); прямой доступ к срезам `Vector`/`RawStr`; стабильный TimSort/merge-sort в `sort`. Бюджет (`bench-gate`): арифметика, `assq`/`memq`, `sort` 10k, `concat`/`substring` строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: циклический список, improper list, индекс вне диапазона или неверный тип -> вызываются nconc, nreverse, sort, nth, aref, aset, substring; then зависание, паника по индексу или неверный тип ошибки; invariant: circular-list/args-out-of-range/wrong-type-argument 1:1 с оракулом.
- Bad path: 0, отрицательные сдвиги, bignum+float, Inf/NaN, mod/%/floor/ceiling/truncate/round -> вызываются арифметические и математические примитивы; then trap компилятора Blood или расхождение округления/знака с оракулом; invariant: arith-error/range-error и округление 1:1 с GNU Emacs 32.0.50.
- Bad path: два циклических графа cons/vector/string/hash-table -> вызывается equal; then stack overflow или зависание; invariant: equal завершается за конечное время и 1:1 с оракулом.
- Bad path: bench-gate на sort 10k, assq/memq, concat, mapcar и arith loop -> сравниваются время и аллокации с GNU Emacs C; then любой примитив >= 1,0x vs C; invariant: все измеряемые примитивы строго < 1,0x vs C.
- Happy path: Базовые C-примитивы готовы, проходят дифф-тесты 1:1 и быстрее GNU Emacs C.

## Exit gate

G06: дифф-тесты `data`/`fns`/`floatfns` зелёные, `bench-gate` exit 0 (< 1,0x vs C), ревью и 2 чистых прохода.

## Verification evidence

- pending
