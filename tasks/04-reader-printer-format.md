---
id: "04"
title: "Zero-copy `[u8]` Reader, `Bytes` Printer, `format` и компактный Unicode"
priority: "P0"
status: done
depends_on: ["G03"]
gate_out: "G04"
tz: ["FR-01", "NFR-01", "NFR-03", "NFR-04", "NFR-05", "NFR-10"]
scenarios: ["scenarios/04-reader-printer-format.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["runtime/reader.blood", "runtime/printer.blood", "runtime/format.blood", "runtime/unicode.blood", "tests/runtime-reader"]
---

## Outcome

Zero-copy сканер по `[u8]` (без копии в `Vec<u32>`), полностью итеративные reader и printer (глубина 10000+ при стеке 8 МБ), единый буфер `std.bytes.Bytes`, быстрый `format` (raw multibyte/unibyte `Vec<u8>` без подмены суррогатов на U+FFFD!) и компактная упакованная таблица Unicode-имён (~200 КБ вместо 2,25 МБ кода).

## Architecture & Budgets

- **Stage:** P0.A
- **C/Elisp источники оракула:** `emacs/src/lread.c; emacs/src/print.c; emacs/src/editfns.c (Fformat); emacs/src/character.c`
- **Эталонные ERT-тесты:** `emacs/test/src/lread-tests.el; emacs/test/src/print-tests.el; emacs/test/src/editfns-tests.el`
- **Архитектура, data flow и перф-бюджет:** Reader сканирует `b: [u8]` с ASCII fast-path, создаёт `labels` лениво только при `#n=`; строки — Emacs raw `Vec<u8>` (1:1 поддержка raw-байтов и суррогатов). Printer пишет срезами в один переиспользуемый `Bytes` (`push_bytes`/`push_i64`), детекция циклов O(N) через плотный stamp-массив (без линейного `active_pos`). Пороги `bench-gate`: read `< 3475 нс`, print-20vec `< 2537 нс`, `format` `< 357 нс`, `print-circle` `< 2000 нс`, Unicode `< 8000 нс`, deep-10k `< 3,625 мс`, RSS `< 30 МиБ`.

## Subtasks

- Bad path: незакрытые скобки/строки, битые escape, невалидные #n#, raw-байты и суррогаты -> выполняются read-from-string, prin1-to-string и format; then неверный тип ошибки, паника UTF-8 или подмена байтов на U+FFFD; invariant: ошибки и сырые байты строк 1:1 с GNU Emacs 32.0.50.
- Bad path: список глубины 10000 и 100000 при ulimit -s 8192 -> выполняются чтение и печать; then stack overflow или рекурсивный обход; invariant: reader и printer итеративны, 10000 читается < 3,625 мс и печатает 20001 символ.
- Bad path: графы с разделяемыми поддеревьями и циклами через cons/vector/record -> печатаются с print-circle=t/nil, print-level и print-length; then зацикливание, неверная нумерация #1=/#1# или O(N^2); invariant: вывод 1:1 с оракулом, детектор циклов O(N).
- Bad path: сложные формат-строки, флаги ширины/точности, нехватка/неверный тип аргументов -> вызывается format; then форматирование или условие ошибки отличается от оракула; invariant: вывод и ошибки format 1:1 с GNU Emacs 32.0.50.
- Bad path: bench-gate по всем 6 кейсам чтения/печати/format/Unicode/deep10k -> сравниваются нс/оп и RSS против GNU Emacs C; then любой замер >= 1,0x vs C или RSS >= 30 МиБ; invariant: все 6 замеров строго < 1,0x vs C, нет 2МБ-монолита unicode_names.
- Happy path: Reader, printer, format и компактный Unicode проходят 1:1 тесты, deep10k и строго `< 1,0x` против C.

## Exit gate

G04: дифф-тесты и deep10k при стеке 8 МБ зелёные, `bench-gate` exit 0 (< 1,0x по всем 6 замерам), ревью и 2 чистых прохода.

## Verification evidence


- pending
- ulimit -s 8192 && blood check && blood lint && blood test && ./artifacts/tools/bench_gate (+ --planted-slow) on main | 62/62 tests pass (incl deep 10k & 100k), 0 lint, 188 proved (100.0% loop-proved), all 16 workloads < 1.0x vs byte-compiled Emacs 32 (read+print 433ns 31%, print-20vec 576ns 33%, print-circle 144ns 13%, format 107ns 48%, unicode 25ns 13%, deep10k 42us 74%, RSS 23.2MiB < 30MiB vs 92.9MiB), independent review ACCEPT + 2 clean passes | single-host Zen 5 x86_64 Linux, Tasks 02-04 only

