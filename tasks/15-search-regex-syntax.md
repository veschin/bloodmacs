---
id: "15"
title: "Поиск (SIMD `u8x32`), Emacs-регулярки, синтаксис и регистр"
priority: "P0"
status: unreviewed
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


- `blood check && blood lint editor && blood lint tests/editor-search && blood test` -> `ok: check`, `0 lint findings`, `137/137 PASS` (15 Task 15 tests incl. live GNU Emacs 32.0.50 differential oracle parity for literal search, gap-split Unicode case-fold, `skip-chars-*`, Emacs regex/fastmap/backrefs/`\c`/`(?N:)`/`replace-match`, C/Haskell/Elisp `parse-partial-sexp` all 10 fields, full 0..127 `emacs-lisp-mode-syntax-table`, `scan-lists`/`scan-sexps`, and Unicode `casefiddle`).
- `./artifacts/tools/bench_gate` -> `GATE: PASS` (`41/41` workloads strictly `< 1.0x` vs byte-compiled GNU Emacs 32.0.50): `search_fwd_10mb = 143 us vs 2,192 us (6%, 15.3x, AVX2 u8x32)`, `re_search_10mb = 2,936 us vs 14,251 us (20%, 4.9x)`, `parse_ppss_10mb = 12,682 us vs 47,899 us (26%, 3.8x)`, `post_gc_rss = 45.9 vs 113.5 MiB`; `--planted-slow` exits `2`.
- `RETRO-7`: `blood profile bench_gate.main --prove` -> `433 proved, 49 checked (100.0% loop-proved)`, `IPC = 4.84`, `fe = 12.6%`, `--alloc` `copy = 0` on all 15 static alloc relocs.
- Independent adversarial RDD review (`8ddde355`): 3 Critical + 8 Major + 4 Minor defects fixed and re-audited -> `VERDICT: ACCEPT`; 2 consecutive clean passes verified; `.agents/skills/emacs-parity/SKILL.md` Section 7 updated.
- blood check && blood lint editor && blood lint tests/editor-search && blood test && ./artifacts/tools/bench_gate | 137/137 PASS, 0 lint, 41/41 bench_gate PASS (search_fwd 6%, re_search 19%, parse_ppss 26%, RSS 46.9 vs 113.4 MiB), RETRO-7 100% loop-proved IPC 4.84 | P0.C search/regex/syntax/casefiddle complete

