---
id: "33"
title: "Демон (`--daemon`), `emacsclient` и утилиты `lib-src` на Blood"
priority: "P2"
status: pending
depends_on: ["G30", "G31"]
gate_out: "G33"
tz: ["FR-07", "NFR-01", "NFR-02", "NFR-03", "NFR-04", "NFR-10"]
scenarios: ["scenarios/33-daemon-client-libsrc-blood.feature"]
contracts: ["docs/contracts/display.md", "docs/contracts/oracle.md", "docs/contracts/perf.md"]
files: ["daemon/server.blood", "tools/emacsclient.blood", "tools/etags.blood", "tools/hexl.blood", "tests/daemon-libsrc"]
---

## Outcome

Режимы `--daemon`/`--fg-daemon`/`--bg-daemon`, протокол сокета `server.el`, нативный `emacsclient` на Blood (двусторонняя совместимость с GNU Emacs демоном, одновременные TTY+GUI клиенты) и рабочие утилиты `lib-src` (`etags`, `ctags`, `hexl`, `make-docfile`) на `@derive(cli.Command)`.

## Architecture & Budgets

- **Stage:** P2
- **C/Elisp источники оракула:** `emacs/lisp/server.el; emacs/lib-src/emacsclient.c; etags.c; hexl.c`
- **Эталонные ERT-тесты:** `emacs/test/lisp/server-tests.el; emacs/test/lib-src/etags-tests.el; перекрёстные тесты emacsclient TTY+GUI`
- **Архитектура, data flow и перф-бюджет:** Права сокета `0700`/`0600`; линейные `Fd`; перехват мёртвого сокета после `kill -9`. Бюджет (`bench-gate`): `emacsclient -e '(+ 1 2)'` `< 1,0x` vs C (цель `< 3 мс`), `etags` на `emacs/src/` и `hexl` 50МБ строго `< 1,0x` vs C.

## Subtasks

- Bad path: мёртвый сокет-файл и каталог с правами 0777 -> запускается --daemon или emacsclient; then демон не стартует или открывает небезопасный сокет; invariant: проверка прав 0700 и очистка мёртвого сокета 1:1 с оракулом.
- Bad path: принудительное убийство одного клиента при живых других фреймах -> демон обрабатывает EOF; then демон падает или теряет буферы; invariant: закрывается только фрейм упавшего клиента, буферы и другие фреймы целы.
- Bad path: bench-gate emacsclient -e/-t, etags на emacs/src/ и hexl 50МБ -> сравниваются вывод и время с GNU Emacs C; then расхождение формата или замер >= 1,0x vs C; invariant: формат 1:1 с lib-src, все замеры строго < 1,0x vs C.
- Happy path: Демон, `emacsclient` и утилиты `lib-src` на Blood совместимы 1:1 и быстрее C.

## Exit gate

G33: `server`/`etags`/перекрёстные тесты `emacsclient` зелёные, `bench-gate` < 1,0x vs C, ревью и 2 чистых прохода.

## Verification evidence

- pending
