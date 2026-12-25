---
id: "29"
title: "Отладка (`edebug`/`ert`/`profiler`) и выход P1 (MVP-4)"
priority: "P1"
status: pending
depends_on: ["G28"]
gate_out: "G29"
tz: ["FR-01", "FR-08", "FR-09", "FR-10", "FR-11", "NFR-01", "NFR-03", "NFR-06", "NFR-07", "NFR-10"]
scenarios: ["scenarios/29-debug-ert-profiler-p1-exit.feature"]
contracts: ["docs/contracts/oracle.md", "docs/contracts/package-doom.md", "docs/contracts/perf.md", "docs/contracts/acceptance.md"]
files: ["runtime/debug.blood", "runtime/profiler.blood", "tests/mvp4-p1-exit"]
---

## Outcome

Поддержка `debug-on-error`, `backtrace`/`mapbacktrace`, `edebug`, `profiler-start`/`profiler-report` (CPU + memory sampling с нулевым оверхедом в выключенном состоянии) и **выход P1 (MVP-4)**: полный паритет non-GUI `emacs/test/`, пакетов и немодифицированного Doom Emacs строго `< 1,0x` vs GNU Emacs C.

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/src/profiler.c; emacs/src/eval.c (backtrace); emacs/lisp/emacs-lisp/edebug.el`
- **Эталонные ERT-тесты:** `emacs/test/src/profiler-tests.el; emacs/test/lisp/emacs-lisp/edebug-tests.el; весь non-GUI emacs/test/`
- **Архитектура, data flow и перф-бюджет:** Sampling-профайлер на Blood-счётчиках (`profiler_enabled: bool` fast-branch). Бюджет выхода P1 (`bench-gate`): 100% паритет non-GUI `emacs/test/` + Doom + пакеты, каждый измеряемый замер P0+P1 строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: рекурсия с profiler-start и debug-on-error=t -> выполняются функции и ошибки; then профайлер падает, портит specpdl или даёт пустой отчёт; invariant: backtrace и profiler-report 1:1 с оракулом, 0 искажений семантики.
- Bad path: полный сквозной прогон non-GUI emacs/test + Doom + пакеты + bench-gate -> сравниваются bloodmacs и oracle emacs; then есть красный тест или любой замер >= 1,0x vs C; invariant: P1 не закрывается до 100% зелёных тестов и bench-gate exit 0.
- Happy path: **MVP-4 / Выход P1**: полный паритет non-GUI Elisp, пакетов, ABI-модулей и немодифицированного Doom быстрее C.

## Exit gate

G29: полный аудит P1, `profiler`/`edebug` + non-GUI `emacs/test/` + Doom зелёные, `bench-gate` exit 0.

## Verification evidence

- pending
