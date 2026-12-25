---
id: "20"
title: "Расширенные библиотеки Elisp (`cl-lib`, `seq`, `gv`, `pcase`, `eieio`, `nadvice`, `rx`)"
priority: "P1"
status: pending
depends_on: ["G19"]
gate_out: "G20"
tz: ["FR-01", "NFR-01", "NFR-03", "NFR-09", "NFR-10"]
scenarios: ["scenarios/20-extended-core-libs.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["compat/core_ext", "tests/p1-ext-libs"]
---

## Outcome

100% совместимость и скорость исполнения стандартных `.el`/`.elc` библиотек экосистемы (`subr-x`, `cl-lib`, `seq`, `map`, `gv`, `pcase`, `rx`, `eieio`, `nadvice`, `records`, `byte-run`) на нашем VM/компиляторе — фундамент для пакетов и Doom Emacs.

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/lisp/emacs-lisp/cl-lib.el; seq.el; gv.el; pcase.el; eieio.el; nadvice.el; rx.el`
- **Эталонные ERT-тесты:** `emacs/test/lisp/emacs-lisp/cl-lib-tests.el; seq-tests.el; gv-tests.el; pcase-tests.el; eieio-tests.el; nadvice-tests.el; rx-tests.el`
- **Архитектура, data flow и перф-бюджет:** Никаких преждевременных ручных переписываний: запускаем и профилируем реальные `.el`/`.elc` GNU Emacs 32 на нашем быстром VM (`09`), устраняя любые несовместимости и узкие места рантайма. Бюджет (`bench-gate`): ERT `cl-lib`/`seq`/`gv`/`pcase`/`eieio`/`nadvice`/`rx` 100% зелёные и `< 1,0x` vs GNU Emacs.

## Subtasks

- Bad path: цепочка из нескольких advice на байткодной и встроенной функции -> добавляются, вызываются и снимаются advice; then неверный порядок или утечка обёртки после advice-remove; invariant: порядок, результат и снятие advice 1:1 с оракулом.
- Bad path: множественное наследование eieio, cl-defgeneric и сложные места setf -> выполняются методы и setf; then неверный метод или ошибка макроса; invariant: диспатч, наследование и setf 1:1 с GNU Emacs 32.0.50.
- Bad path: bench-gate прогона ERT cl-lib/seq/pcase/eieio/rx -> сравниваются время и RSS с оракулом; then время или память >= 1,0x vs Emacs; invariant: все ERT зелёные и строго < 1,0x vs GNU Emacs.
- Retro: RETRO-9 после пары 19–20: аудит выхода P0 и расширенных библиотек, профиль старта и ERT vs C.
- Happy path: Расширенные библиотеки Elisp проходят ERT 1:1 и быстрее GNU Emacs.

## Exit gate

G20: ERT `cl-lib/seq/gv/pcase/eieio/nadvice/rx` 100% зелёные, `bench-gate` < 1,0x vs Emacs, RETRO-9 (19–20).

## Verification evidence

- pending
