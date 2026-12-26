---
id: "25"
title: "Динамические модули C ABI (`emacs-module.h`) через Blood FFI"
priority: "P1"
status: unreviewed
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



- `abi/c_bridge/abi_trampoline.c`, `abi/bridge.blood`, `abi/env.blood`, `abi/module.blood`, `abi/package.blood`: real `dlopen`/`dlsym`/`dlclose`, populated 41-slot `struct emacs_env_32` (328B) & `struct emacs_runtime` (24B) C ABI vtables, Red-Zone-safe RSB-free re-entrant fiber RPC (up to 64 nested depths), generational handle table with uninterned GC roots, unforgeable `user-ptr`/`module-function` records, real C finalizer execution, `extract_time`/`open_channel`/`canvas_data`, and ELF64 `SHT_DYNSYM` + `STV_DEFAULT`/`STV_PROTECTED` GPL pre-flight validation.
- Independent adversarial RDD audit (`cb751aa6`): `VERDICT: ACCEPT` (all 4 Critical, 5 Major, 5 Minor + 3 final Minor polish items verified fixed).
- 2 consecutive clean passes: `blood check` ok, `0 lint findings`, `265/265` tests passed (`10/10` in `tests/abi-modules/` including real `cc`-compiled `.so` `dlopen`+`emacs_module_init`+re-entrant C->C+C finalizer), `61/61 bench_gate PASS` (`abi_ffi_100k`: `2,024–2,251 us` vs GNU Emacs 32 `3,633–3,645 us` = `55–61%`, exact checksum `5_000_650_000`, RSS `46.9 MiB` vs `115.3 MiB`, `--planted-slow` exit `2`, `leaked_tmp=0`).
- blood check && blood lint && blood test && bench_gate | 265/265 tests, 0 lint, 61/61 bench PASS (abi_ffi_100k=57% vs C on real t25_bench_mod.so), VERDICT ACCEPT | none
- blood check && blood lint && blood test && bench_gate | 265/265 tests, 0 lint, 61/61 bench PASS (abi_ffi_100k=57% vs C on real t25_bench_mod.so), VERDICT ACCEPT | none

