---
id: "15"
title: "Поиск (SIMD `u8x32`), Emacs-регулярки, синтаксис и регистр"
priority: "P0"
status: pending
depends_on: ["G14"]
gate_out: "G15"
tz: ["FR-04", "NFR-01", "NFR-03", "NFR-05", "NFR-10"]
scenarios: ["scenarios/15-search-regex-syntax.feature"]
contracts: ["docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["editor/search.blood", "editor/regex.blood", "editor/syntax.blood", "editor/casefiddle.blood", "tests/editor-search"]
---

## Outcome

Литеральный поиск (`search-forward`/`backward`, `skip-chars-*`), полноценный движок Emacs-регулярок (`re-search-*`, `string-match`, `looking-at`, `replace-match`, `match-data`/`save-match-data`, `[:class:]`, `\s`/`\S`, `\c`, backreferences, `case-fold-search`), синтаксические таблицы (`parse-partial-sexp`, `scan-lists`) и case-tables (`upcase`/`downcase`/`capitalize`).

## Architecture & Budgets

- **Stage:** P0.C
- **C/Elisp источники оракула:** `emacs/src/search.c; emacs/src/regex-emacs.c; emacs/src/syntax.c; emacs/src/casefiddle.c; emacs/src/casetab.c`
- **Эталонные ERT-тесты:** `emacs/test/src/search-tests.el; emacs/test/src/regex-emacs-tests.el; emacs/test/src/syntax-tests.el; emacs/test/src/casefiddle-tests.el`
- **Архитектура, data flow и перф-бюджет:** Литеральный поиск на `std.simd.u8x32` + Boyer-Moore-Horspool прямо по двум половинам gap-buffer без склейки; байткодный regex-движок с LRU-кэшем и проверкой `QUIT` в цикле backtracking; `parse-partial-sexp` без heap-аллокаций. Бюджет (`bench-gate`): 10МБ файл literal search, regex и `parse-partial-sexp` строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: некорректный регэксп, глубокий backtracking и взведённый quit-flag -> вызывается re-search-forward / string-match; then invalid-regexp расходится, переполнен стек или QUIT не срабатывает; invariant: ошибки, лимит памяти и реакция на QUIT 1:1 с GNU Emacs 32.0.50.
- Bad path: группы захвата, Unicode case-folding (ß/İ/кириллица) и save-match-data -> выполняются string-match, re-search и replace-match; then группы, регистр или match-data расходятся с оракулом; invariant: match-data, регистр и замена 1:1 с GNU Emacs 32.0.50.
- Bad path: вложенные комментарии, escape-символы, syntax-propertize -> вызываются scan-sexps, scan-lists и parse-partial-sexp; then состояние парсера или scan-error отличается от оракула; invariant: все 10 полей состояния parse-partial-sexp и scan-error 1:1 с оракулом.
- Bad path: bench-gate на 10МБ файле: search-forward, re-search-forward, parse-partial-sexp -> сравниваются время и RSS против GNU Emacs C; then любой замер >= 1,0x vs C; invariant: все операции поиска и синтаксиса строго < 1,0x vs C.
- Happy path: Поиск (SIMD), Emacs-регулярки, синтаксис и регистр проходят ERT 1:1 и быстрее C.

## Exit gate

G15: `search`/`regex-emacs`/`syntax`/`casefiddle` ERT зелёные, `bench-gate` < 1,0x vs C, ревью и 2 чистых прохода.

## Verification evidence

- pending
