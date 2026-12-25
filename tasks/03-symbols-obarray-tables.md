---
id: "03"
title: "Символы с битовыми флагами, Obarray, `hash-table`, `char-table` и `purecopy`"
priority: "P0"
status: done
depends_on: ["G02"]
gate_out: "G03"
tz: ["FR-01", "NFR-01", "NFR-03", "NFR-05", "NFR-09", "NFR-10"]
scenarios: ["scenarios/03-symbols-obarray-tables.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["runtime/symbol.blood", "runtime/obarray.blood", "runtime/tables.blood", "tests/runtime-tables"]
---

## Outcome

Плотная таблица символов (`SymbolCell` с `flags: u32`: `SPECIAL`/`CONSTANT`/`MACRO`/`INTERNED`/`KEYWORD`/`BOUND`/`FBOUND`, 0 `Set<str>`!), быстрый `obarray`, открыто-адресный `hash-table` (`eq`/`eql`/`equal` + слабые режимы), компактный `char-table` (без `Map` в слоте) и `purecopy`.

## Architecture & Budgets

- **Stage:** P0.A
- **C/Elisp источники оракула:** `emacs/src/lread.c; emacs/src/fns.c; emacs/src/chartab.c; emacs/src/data.c`
- **Эталонные ERT-тесты:** `emacs/test/src/fns-tests.el; emacs/test/src/chartab-tests.el; emacs/test/src/data-tests.el`
- **Архитектура, data flow и перф-бюджет:** `SymId = u32` (прямой индекс в `Vec<SymbolCell>`), предзабитые константные ID спецформ (`let`, `let*`, `if`, `while`, `setq`, `progn`, `quote`, `function`, `lambda`, `condition-case`, `catch`, `unwind-protect`) и стандартных условий ошибок -> 0 строковых хэшей в `eval`! `hash-table` — Robin-Hood / open addressing с `u32` индексами; `char-table` — 2/3-уровневый плоский индекс. Бюджет (`bench-gate`): `intern`/flag check/`gethash`/`puthash`/`char-table-range` < 1,0x vs C.

## Subtasks

- Bad path: set на nil/t/:kw и unintern символа с живыми ссылками -> выполняются set, makunbound, intern-soft и unintern; then константа изменена или живая ссылка на uninterned сломана; invariant: setting-constant 1:1 с оракулом, uninterned-ячейка жива пока достижима.
- Bad path: hash-table с eq/eql/equal, циклами и weakness key/value/key-or-value/key-and-value -> выполняются puthash/gethash/remhash/maphash и GC; then бесконечный цикл, неверный хэш или сбой при rehash; invariant: семантика равенства, rehash и слабость 1:1 с GNU Emacs 32.0.50.
- Bad path: char-table с parent, перекрывающимися диапазонами и границами 0..MAX_CHAR -> выполняются set-char-table-range, char-table-range и map-char-table; then неверный приоритет диапазонов или пропуск выхода за MAX_CHAR; invariant: диапазоны, наследование и ошибки 1:1 с оракулом.
- Bad path: bench-gate на intern, gethash/puthash 100k и char-table range -> сравниваются Blood и GNU Emacs C; then любой замер >= 1,0x vs C или используются Set<str>; invariant: все замеры < 1,0x vs C, все флаги символов — битовые маски.
- Retro: RETRO-1 после пары 02–03: аудит пулов/GC/таблиц, `blood profile --alloc` и `bench-gate` против C.
- Happy path: Символы, obarray, hash-table и char-table проходят 1:1 тесты и строго `< 1,0x` против C.

## Exit gate

G03: тесты и `bench-gate` < 1,0x vs C, RETRO-1 (02–03) без открытых находок, ревью и 2 чистых прохода.

## Verification evidence


- pending
- blood check && blood lint && blood test && ./artifacts/tools/bench_gate (+ --planted-slow) && blood profile --prove on main | 57/57 tests pass, 0 lint, 124 proved (100.0% loop-proved), all 10 workloads <= 0.36x vs byte-compiled Emacs 32 (intern 35%, puthash 35%, gethash 21%, chartab 29%, RSS 30MiB vs 74MiB), independent review ACCEPT, 2 clean passes, RETRO-1 (02-03) clean with 0 open findings | single-host Zen 5 x86_64 Linux, batch foundation Tasks 02-03 only

