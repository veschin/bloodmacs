---
id: "31"
title: "Нативная компиляция Elisp и `comp` API (`native-compile-async` на `PoolTasks`)"
priority: "P2"
status: pending
depends_on: ["G29"]
gate_out: "G31"
tz: ["FR-10", "FR-02", "NFR-01", "NFR-03", "NFR-04", "NFR-10"]
scenarios: ["scenarios/31-native-compilation-comp-api.feature"]
contracts: ["docs/contracts/elisp-compiler.md", "docs/contracts/abi-modules.md", "docs/contracts/perf.md"]
files: ["compiler/native", "tests/compiler-native"]
---

## Outcome

Нативная компиляция Elisp поверх IR задач `10–11` и полный `comp` API (`native-comp-available-p`, `native-compile`, `native-compile-async`, `comp-subr-trampoline`, `eln-cache`) с фоновой сборкой на Blood `PoolTasks` и атомарным кэшированием. *(Параллельно с `30` и `32`!)*

## Architecture & Budgets

- **Stage:** P2
- **C/Elisp источники оракула:** `emacs/src/comp.c; emacs/lisp/emacs-lisp/comp.el; comp-cstr.el`
- **Эталонные ERT-тесты:** `emacs/test/src/comp-tests.el; emacs/test/lisp/emacs-lisp/comp-tests.el`
- **Архитектура, data flow и перф-бюджет:** Переиспользуем IR компилятора (`10`) и 8-байтный `Value = u64` без маршалинга; структурированная конкурентность `scope`/`Channel` для фоновой сборки; атомарный кэш `tmp + rename` с дедупликацией по хэшу. Бюджет (`bench-gate`): время компиляции и скорость нативного Elisp строго `< 1,0x` vs GNU Emacs `libgccjit`.

## Subtasks

- Bad path: два параллельных native-compile-async на один .el и обрыв одного kill -9 -> выполняется сборка и загрузка из кэша; then битый артефакт в кэше, crash или зависший воркер; invariant: запись атомарна, битый артефакт отвергнут, fallback на байткод.
- Bad path: fset, advice-add, signal/throw и переполнение fixnum->bignum в native-коде -> вызывается скомпилированная функция; then неверный результат или обход advice; invariant: семантика 1:1 с байткодом и GNU Emacs 32.0.50.
- Bad path: bench-gate comp-tests и вычислительных циклов против GNU Emacs native-comp -> сравниваются время компиляции, исполнения и RSS; then замер >= 1,0x vs Emacs native-comp; invariant: компиляция и исполнение строго < 1,0x vs GNU Emacs.
- Happy path: Нативная компиляция Elisp и `comp` API безопасны, конкурентны и быстрее `libgccjit`.

## Exit gate

G31: `comp-tests.el` зелёные, гонки кэша безопасны, `bench-gate` < 1,0x vs Emacs native-comp, ревью и 2 чистых прохода.

## Verification evidence

- pending
