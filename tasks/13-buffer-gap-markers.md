---
id: "13"
title: "Буферный движок: gap-buffer, raw multibyte/unibyte байты и маркеры"
priority: "P0"
status: unreviewed
depends_on: ["G08"]
gate_out: "G13"
tz: ["FR-03", "NFR-01", "NFR-03", "NFR-05", "NFR-10"]
scenarios: ["scenarios/13-buffer-gap-markers.feature"]
contracts: ["docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["editor/buffer.blood", "editor/gap.blood", "editor/marker.blood", "tests/editor-buffer"]
---

## Outcome

Высокоскоростной буфер текста на Blood: gap-buffer с кэшем `charpos <-> bytepos`, raw multibyte/unibyte байты, `point`/`point-min`/`point-max`, `insert`/`delete-region`/`buffer-substring`, управление буферами (`get-buffer-create`, `kill-buffer`, `set-buffer`, `with-temp-buffer`, `save-excursion`) и маркеры с `insertion-type` `nil`/`t`. *(Зависит только от `G08` — может разрабатываться параллельно с `09–12`!)*

## Architecture & Budgets

- **Stage:** P0.C
- **C/Elisp источники оракула:** `emacs/src/buffer.c; emacs/src/insdel.c; emacs/src/marker.c; emacs/src/editfns.c`
- **Эталонные ERT-тесты:** `emacs/test/src/buffer-tests.el; emacs/test/src/editfns-tests.el`
- **Архитектура, data flow и перф-бюджет:** Gap-buffer в одном `Vec<u8>` с выровненными сдвигами и кэшем line/char-offset; маркеры в плотном пуле `Vec<Marker>` (обновление только затронутых). Бюджет (`bench-gate`): 1M вставок/удалений, `goto-char`, `forward-line` 1M строк и `save-excursion` строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: смешанные ASCII, UTF-8, combining и raw-байты -> выполняются insert, delete-region, goto-char и string-as-unibyte/multibyte; then charpos не соответствует bytepos или рвётся символ; invariant: инвариант charpos<->bytepos и целостность байтов сохраняются после каждой правки.
- Bad path: маркеры с insertion-type nil/t в точке правки и при удалении буфера -> выполняются insert, delete-region, kill-buffer; then маркер сместился неверно или указывает на убитый буфер; invariant: позиции маркеров и очистка при kill-buffer 1:1 с GNU Emacs 32.0.50.
- Bad path: вложенные save-excursion с ошибкой внутри тела -> выбрасывается signal/throw; then текущий буфер или point испорчены; invariant: текущий буфер и point восстановлены 1:1 с оракулом.
- Bad path: bench-gate на 1M вставок, удалений, перемещений gap и forward-line -> сравниваются время и RSS против GNU Emacs C; then любой замер >= 1,0x vs C; invariant: все операции буфера строго < 1,0x vs C, RSS <= C.
- Happy path: Буферный движок и маркеры проходят `buffer`/`editfns` ERT и быстрее GNU Emacs C.

## Exit gate

G13: `buffer-tests.el` + `editfns-tests.el` (буферы) зелёные, `bench-gate` 1M строк < 1,0x vs C, ревью и 2 чистых прохода.

## Verification evidence


- pending
- ulimit -s 8192 && blood check && blood lint && blood test && ./artifacts/tools/bench_gate (+ --planted-slow) | G13 PASS: 97/97 tests, 0 lint, gap-buffer + raw multibyte/unibyte + markers + save-excursion + narrowing 1:1 with Emacs 32, 32/32 bench_gate PASS (buf_ins_del_1M 8%/11.8x, buf_fwd_line_1M 10%/9.5x, buf_save_exc_100k 40%/2.5x, RSS 29.9MiB vs 113.2MiB), planted-slow exit 2, review 46c55ebe ACCEPT + 2 clean passes | single-host Zen 5 x86_64 Linux, Phase P0.B core buffer engine

