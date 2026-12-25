---
id: "24"
title: "Нативные форматы на Blood `std`/`pkg`: JSON, XML, zlib/gzip, SQLite под Elisp API"
priority: "P1"
status: pending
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

- pending
