---
id: "25"
title: "Динамические модули C ABI (`emacs-module.h`) через Blood FFI"
priority: "P1"
status: pending
depends_on: ["G20"]
gate_out: "G25"
tz: ["FR-10", "NFR-01", "NFR-03", "NFR-04", "NFR-05", "NFR-10"]
scenarios: ["scenarios/25-dynamic-modules-abi.feature"]
contracts: ["docs/contracts/abi-modules.md", "docs/contracts/perf.md"]
files: ["abi/module.blood", "abi/env.blood", "tests/abi-modules"]
---

## Outcome

Полная бинарная совместимость `emacs-module.h` (`emacs_module_init`, `emacs_runtime`, `emacs_env` до Emacs 32, local/global refs, `make_function`, `make_user_ptr` с финализаторами, `non_local_exit_*`, `open_channel`) для загрузки существующих `.so` (`vterm`, `libegit2`, `emacsql`) без перекомпиляции. *(Параллельно с `22–24`!)*

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/src/emacs-module.c; emacs/src/emacs-module.h.in; emacs/src/dynlib.c`
- **Эталонные ERT-тесты:** `emacs/test/data/emacs-module/mod-test.c; emacs/test/src/emacs-module-tests.el`
- **Архитектура, data flow и перф-бюджет:** Blood `@export`/`abi.C`; все `emacs_value` регистрируются в точной корневой таблице `module_refs` (валидация только на границе FFI, 0 консервативного скана C-стека и 0 оверхеда для внутреннего VM!). Бюджет (`bench-gate`): 100k FFI-вызовов `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: модуль вызывает non_local_exit_signal/throw или передаёт освобождённый ref -> выполняется вызов функции модуля и GC; then утечка global_ref, UAF или потерянный сигнал; invariant: local refs освобождены, global refs отслеживаются GC, non-local exit 1:1 с оракулом.
- Bad path: библиотека без символа GPL или с битым emacs_runtime -> вызывается module-load; then crash dlopen или загрузка несовместимого модуля; invariant: module-load-failed / module-open-failed 1:1 с оракулом.
- Bad path: bench-gate на 100k вызовов mod-test -> сравнивается время с GNU Emacs C; then замер >= 1,0x vs C; invariant: время вызова модуля < 1,0x vs GNU Emacs C.
- Happy path: Существующие динамические C-модули (`mod-test.so` и внешние `.so`) работают 1:1 без перекомпиляции.

## Exit gate

G25: `emacs-module-tests.el` с эталонным `mod-test.so` зелёные, 0 утечек refs, `bench-gate` < 1,0x vs C.

## Verification evidence

- pending
