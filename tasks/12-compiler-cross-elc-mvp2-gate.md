---
id: "12"
title: "Двусторонний `.elc` Gate (`Blood <-> Emacs 32`) и выход MVP-2"
priority: "P0"
status: pending
depends_on: ["G11"]
gate_out: "G12"
tz: ["FR-02", "NFR-01", "NFR-03", "NFR-06", "NFR-10"]
scenarios: ["scenarios/12-compiler-cross-elc-mvp2-gate.feature"]
contracts: ["docs/contracts/elisp-compiler.md", "docs/contracts/oracle.md", "docs/contracts/perf.md"]
files: ["compiler/diag.blood", "tests/mvp2-compiler"]
---

## Outcome

Выход полноценного компилятора Elisp (MVP-2): перекрёстная проверка `.elc` в обе стороны (`Blood компилирует -> GNU Emacs 32 исполняет` и `GNU Emacs 32 компилирует -> Blood исполняет`) на чистых модулях `emacs/lisp/emacs-lisp/*.el`, 1:1 диагностика предупреждений (`byte-compile-error-on-warn`) и `bench-gate` всего контура. *(Буферная часть `bytecomp-tests.el` с `with-temp-buffer` подключается в G19 после готовности буферов G13.)*

## Architecture & Budgets

- **Stage:** P0.B
- **C/Elisp источники оракула:** `emacs/lisp/emacs-lisp/bytecomp.el; emacs/lisp/emacs-lisp/comp-common.el`
- **Эталонные ERT-тесты:** `перекрёстный тест .elc Blood<->Emacs 32 + non-buffer bytecomp/byte-opt/bytecode ERT`
- **Архитектура, data flow и перф-бюджет:** Пакетная компиляция модулей `emacs/lisp/emacs-lisp/*.el` в изолированный temp-каталог и перекрёстный прогон тестов на обоих рантаймах. Бюджет MVP-2 (`bench-gate`): время `batch-byte-compile` и время прогона `.elc` строго `< 1,0x` vs GNU Emacs 32 (цель `<= 0,5x`).

## Subtasks

- Bad path: набор модулей emacs/lisp/emacs-lisp/*.el, скомпилированных bloodmacs -> загружаются и исполняются в эталонном GNU Emacs 32.0.50; then ошибка формата .elc или расхождение результата; invariant: 100% двусторонняя бинарная совместимость .elc между Blood и GNU Emacs 32.
- Bad path: файлы с предупреждениями при byte-compile-error-on-warn nil/t -> выполняется batch-byte-compile; then exit code или диагностика отличается от оракула; invariant: exit code и предупреждения 1:1 с GNU Emacs.
- Bad path: bench-gate компиляции и исполнения набора .elc -> сравниваются bloodmacs и oracle emacs; then любой замер >= 1,0x vs Emacs; invariant: компиляция и исполнение строго < 1,0x vs Emacs по времени и RSS.
- Happy path: **MVP-2 готов**: полноценный нативный компилятор Elisp и байткод-VM работают в обе стороны с GNU Emacs 32 и быстрее него.

## Exit gate

G12: перекрёстный `.elc` Gate `Blood <-> Emacs` 100% зелёный, `bench-gate` exit 0 (< 1,0x vs Emacs), ревью и 2 чистых прохода.

## Verification evidence

- pending
