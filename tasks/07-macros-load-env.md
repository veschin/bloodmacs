---
id: "07"
title: "Макросы, backquote, `macroexp`, `load`/`require`/`autoload` и `load-history`"
priority: "P0"
status: pending
depends_on: ["G06"]
gate_out: "G07"
tz: ["FR-01", "FR-08", "NFR-01", "NFR-03", "NFR-04", "NFR-09", "NFR-10"]
scenarios: ["scenarios/07-macros-load-env.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["runtime/macro.blood", "runtime/load.blood", "tests/runtime-load"]
---

## Outcome

Подсистема макросов (`defmacro`, `macroexpand`, `macroexpand-1`, `macroexpand-all`, backquote, `eval-when-compile`, `declare`) и загрузчик (`load`, `load-file`, `require`, `provide`, `autoload`, `load-path`, `load-suffixes`, `load-prefer-newer`, `load-history`, `eval-after-load`) через `std.sys.Fs`.

## Architecture & Budgets

- **Stage:** P0.A
- **C/Elisp источники оракула:** `emacs/src/lread.c; emacs/src/eval.c; emacs/lisp/emacs-lisp/macroexp.el; emacs/lisp/emacs-lisp/backquote.el`
- **Эталонные ERT-тесты:** `emacs/test/src/lread-tests.el; emacs/test/lisp/emacs-lisp/macroexp-tests.el; emacs/test/lisp/emacs-lisp/backquote-tests.el`
- **Архитектура, data flow и перф-бюджет:** Проверка макроса — 1 битовая операция `SymbolCell.flags & SYM_MACRO`; `load` читает файл единым `Fs.read` и отдаёт срез `[u8]` в zero-copy reader; защита от циклического `require` и атомарный откат `features`/`load-history` при ошибке. Бюджет (`bench-gate`): `load` + `macroexpand` крупного `.el` строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: отсутствующий файл, цикл A->B->A или ошибка посередине файла -> выполняются load и require; then feature помечена загруженной или load-history повреждён; invariant: ошибка 1:1 с оракулом, полузагруженного состояния нет.
- Bad path: пара .el/.elc с разными mtime при load-prefer-newer nil/t -> вызывается load; then загружается не тот файл или нарушен порядок load-path; invariant: выбор файла и mtime-логика 1:1 с GNU Emacs 32.0.50.
- Bad path: рекурсивный defmacro и autoload на отсутствующий/битый файл -> выполняется macroexpand или вызов autoload; then зависание, stack overflow или порча autoload-определения; invariant: лимит/ошибка и сохранность autoload 1:1 с оракулом.
- Bad path: bench-gate загрузки и раскрытия макросов на реальных файлах emacs/lisp/emacs-lisp/ -> сравнивается время с GNU Emacs C; then Blood >= 1,0x vs C; invariant: load и macroexpand строго < 1,0x vs C.
- Retro: RETRO-3 после пары 06–07: профиль примитивов, `load` и `macroexpand` против C, устранение всех аллокаций.
- Happy path: Макросы, backquote, `load`/`require`/`autoload` и `load-history` совпадают с оракулом и быстрее C.

## Exit gate

G07: тесты `lread`/`macroexp`/`backquote` зелёные, `bench-gate` exit 0, RETRO-3 (06–07), ревью и 2 чистых прохода.

## Verification evidence

- pending
