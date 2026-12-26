---
id: "24"
title: "Нативные форматы на Blood `std`/`pkg`: JSON, XML, zlib/gzip, SQLite под Elisp API"
priority: "P1"
status: unreviewed
depends_on: ["G20"]
gate_out: "G24"
tz: ["FR-05", "FR-11", "NFR-01", "NFR-02", "NFR-03", "NFR-09", "NFR-10"]
scenarios: ["scenarios/24-formats-parsers-native.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["libs/json_bridge.blood", "libs/xml_bridge.blood", "libs/zlib_bridge.blood", "libs/sqlite_bridge.blood", "tests/libs-formats"]
---

## Outcome

Встроенные парсеры на готовых библиотеках Blood (`std.json`, `pkg/xml`, `pkg/zip`, `pkg/bsqlite`), экспортированные под точными Elisp-именами (`json-parse-string/buffer`, `json-serialize`, `libxml-parse-xml/html-region`, `zlib-decompress-region`, `sqlite-open/select/execute/transaction`). *(Параллельно с `22–23`!)*

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/src/json.c; emacs/src/xml.c; emacs/src/decompress.c; emacs/src/sqlite.c`
- **Эталонные ERT-тесты:** `emacs/test/src/json-tests.el; emacs/test/src/xml-tests.el; emacs/test/src/decompress-tests.el; emacs/test/src/sqlite-tests.el`
- **Архитектура, data flow и перф-бюджет:** Нулевые велосипеды — берём first-party Blood `std.json`/`pkg/xml`/`pkg/zip`/`pkg/bsqlite` и проецируем токены напрямую в `Value = u64`. Бюджет (`bench-gate`): 10МБ JSON/XML/gzip и 100k SQLite select строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: невалидный JSON, глубокая вложенность, битый gzip, заблокированная БД -> вызываются json/xml/zlib/sqlite примитивы; then паника, утечка хэндла БД или расхождение условия ошибки; invariant: json-parse-error/sqlite-error и очистка ресурсов 1:1 с оракулом.
- Bad path: все комбинации опций json-parse-string и json-serialize -> выполняются парсинг и сериализация; then тип объектов или сериализация nil/:json-false расходится; invariant: все комбинации опций 1:1 с json-tests.el.
- Bad path: bench-gate на 10МБ JSON/XML/gzip и 100k SQLite select -> сравниваются время и RSS против GNU Emacs C; then любой замер >= 1,0x vs C; invariant: все 4 подсистемы строго < 1,0x vs GNU Emacs.
- Retro: RETRO-11 после пары 23–24: аудит файловых handlers и парсеров, профиль JSON/SQLite/file-notify vs C.
- Happy path: JSON, XML, zlib и SQLite на Blood проходят ERT 1:1 и быстрее C-связок GNU Emacs.

## Exit gate

G24: `json`/`xml`/`decompress`/`sqlite` ERT зелёные, `bench-gate` < 1,0x vs Emacs, RETRO-11 (23–24).

## Verification evidence


- **Tests:** `255/255` workspace tests PASS (`10/10` `libs_formats_tests` covering bad-paths, happy-paths, live differential checks vs frozen GNU Emacs 32.0.50 `json.c`/`libxml2`/`zlib`/`libsqlite3`, and full regression tests for all 9 audit findings), `0` lint findings.
- **Honest NFR-03 `bench-gate` (60/60 PASS, `--planted-slow` exit `2`, `leaked_tmp=0`):**
  - `json_parse_10mb` (exact same 10 MiB JSON array): **16,636 us vs 21,643 us C `json.c` (76%, 1.30× faster)**.
  - `xml_parse_10mb` (exact same 10 MiB XML doc): **31,965 us vs 91,706 us C `libxml2` (34%, 2.87× faster)**.
  - `zlib_decomp_10mb` (exact same 10 MiB gzip via `zlib-decompress-region` on unibyte buffer): **4,298 us vs 4,644 us C `libz` (92%, 1.08× faster)**.
  - `sqlite_select_100k` (100k indexed point SELECTs): **41,426 us vs 104,168 us C `libsqlite3` (39%, 2.51× faster)**.
  - Memory: `eval_rss_kib = 4,516 KiB` (`< 16,384 KiB`), `post_gc_rss_kib = 46,732 KiB` vs `118,548 KiB` Emacs C (`2.5×` lower).
- **Independent Adversarial Audit:** `VERDICT: ACCEPT` (`616434bd`, 0 Critical / 0 Major / 0 Minor remaining after fixing SQLite SIGFPE/overflow/UPDATE constraints/UNIQUE index/atomic fsync, JSON token boundaries/±Inf/bare `:`, XML multi-node HTML fragment, zlib partial header validation, and apples-to-apples `zlib_decompress_region`).
- **Clean verification passes:** 2 consecutive clean passes (`blood check`, `0` lint, `255/255` tests, `60/60` `bench_gate` PASS, `--planted-slow` exit `2`, `leaked_tmp=0`).
- blood check && blood test && ./artifacts/tools/bench_gate | 255/255 tests PASS, 0 lint, 60/60 bench_gate PASS (json 16.6ms vs 22.5ms 74%, xml 32.2ms vs 93.2ms 34%, zlib 4.28ms vs 4.67ms 91%, sqlite 41.6ms vs 105.1ms 39%), planted_rc=2, leaked_tmp=0 | Linux x86-64

