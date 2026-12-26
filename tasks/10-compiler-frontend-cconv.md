---
id: "10"
title: "Нативный Blood-фронтенд компилятора Elisp: macroexp, `cconv` и IR"
priority: "P0"
status: done
depends_on: ["G09"]
gate_out: "G10"
tz: ["FR-02", "NFR-01", "NFR-03", "NFR-05", "NFR-10"]
scenarios: ["scenarios/10-compiler-frontend-cconv.feature"]
contracts: ["docs/contracts/elisp-compiler.md", "docs/contracts/perf.md"]
files: ["compiler/frontend.blood", "compiler/cconv.blood", "compiler/ir.blood", "tests/compiler-frontend"]
---

## Outcome

Нативный фронтенд компилятора Elisp на Blood (**не зависит от буферов**, читает `.el` напрямую через `[u8]` reader!): compile-time `macroexpand-all`, `lexical-binding`, `defvar`/`special`, `declare-function`, `eval-when-compile`, полный `cconv`-анализ (свободные переменные, cell-boxing мутируемых захватов, `closure`-преобразование, λ-лифтинг), плоский аренный IR и `byte-compile-warnings`.

## Architecture & Budgets

- **Stage:** P0.B
- **C/Elisp источники оракула:** `emacs/lisp/emacs-lisp/cconv.el; emacs/lisp/emacs-lisp/macroexp.el; emacs/lisp/emacs-lisp/bytecomp.el`
- **Эталонные ERT-тесты:** `прямые дифф-тесты cconv/macroexp/warnings против GNU Emacs (без буферной зависимости)`
- **Архитектура, data flow и перф-бюджет:** Плоский аренный IR (`Vec<IrNode>` с `u32` индексами, 0 `Box`-деревьев); O(1) резолвинг лексических слотов по глубине стека; диагностика предупреждений 1:1 с `cconv.el`/`bytecomp.el`. Бюджет (`bench-gate`): фронтенд на файле 5000 строк строго `< 1,0x` vs GNU Emacs (цель в 5–10× быстрее `bytecomp.el`!).

## Subtasks

- Bad path: замыкания с setq по внешней переменной, смешанный lexical/dynamic и defvar -> выполняется cconv-анализ; then мутируемая переменная не обёрнута в cell или special попала в лексический слот; invariant: таблица захватов и предупреждения 1:1 с cconv.el GNU Emacs 32.0.50.
- Bad path: макрос, определённый в eval-when-compile, используется в том же файле -> фронтенд раскрывает файл; then макрос не виден при компиляции или утекает в рантайм вопреки контракту; invariant: compile-time область видимости и эффекты 1:1 с оракулом.
- Bad path: битый defun, бесконечное раскрытие, некорректный arglist -> запускается фронтенд; then зависание или пропуск диагностики; invariant: диагностика и код ошибки 1:1 с оракулом, утечек состояния нет.
- Bad path: bench-gate прохода macroexp+cconv на файлах emacs/lisp/emacs-lisp/ -> сравнивается время с GNU Emacs; then фронтенд >= 1,0x vs Emacs; invariant: время фронтенда строго < 1,0x vs Emacs.
- Happy path: Нативный Blood-фронтенд и `cconv` строят точный IR и предупреждения 1:1 значительно быстрее `bytecomp.el`.

## Exit gate

G10: дифф-тесты `cconv`/warnings зелёные, `bench-gate` exit 0 (< 1,0x vs Emacs), ревью и 2 чистых прохода.

## Verification evidence


- `blood check && blood lint compiler && blood lint tests/compiler` -> `0 lint findings`
- `blood test` -> `210/210 passed` (incl. 13 `compiler_tests`: C1–C4, M5–M9, m11–m16, live GNU Emacs 32.0.50 `cconv` warnings parity & bidirectional `.elc` sanity)
- `./artifacts/tools/bench_gate` -> `GATE: PASS` (50/50 workloads strictly `< 1.0x`: `cconv_frontend_5k = 9% (1,118 vs 11,814 us, 10.6× faster)` on 5,000-line lexical file with 500 user macro expansions & 1,001 functions); `--planted-slow` exits `2`
- Independent adversarial audit + re-review (`4d44b724`) -> `VERDICT: ACCEPT`; 2 consecutive clean passes (`task-3454`, Clean Pass 2)
- blood check && blood lint compiler tests/compiler && blood test && ./artifacts/tools/bench_gate | 210/210 tests, 0 lint, 50/50 bench_gate PASS (cconv_frontend_5k=9% 1108 vs 11637 us = 10.5x faster than Emacs cconv.el), VERDICT: ACCEPT | byte-opt/codegen/elc_emit audited in Task 11, diag & batch-byte-compile in Task 12

