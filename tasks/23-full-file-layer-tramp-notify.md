---
id: "23"
title: "Полный файловый слой: `file-name-handlers`, TRAMP-примитивы, `file-notify` и архивы"
priority: "P1"
status: unreviewed
depends_on: ["G21", "G22"]
gate_out: "G23"
tz: ["FR-05", "NFR-01", "NFR-03", "NFR-04", "NFR-10"]
scenarios: ["scenarios/23-full-file-layer-tramp-notify.feature"]
contracts: ["docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["os/file_handlers.blood", "os/notify.blood", "tests/os-full-files"]
---

## Outcome

Полная диспетчеризация `file-name-handler-alist` (`jka-compr`, `tramp`, `archive-mode`), `file-notify` (`pkg/watch`: inotify/kqueue), ACL/chmod/chown, расширенные атрибуты и виртуальные файловые операции.

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/src/fileio.c; emacs/src/inotify.c; emacs/lisp/filenotify.el; emacs/lisp/jka-cmpr-hook.el`
- **Эталонные ERT-тесты:** `emacs/test/lisp/filenotify-tests.el; emacs/test/lisp/jka-compr-tests.el; emacs/test/lisp/net/tramp-tests.el`
- **Архитектура, data flow и перф-бюджет:** Быстрый miss-cache для локальных путей (0 замедления обычного `fileio`!). Бюджет (`bench-gate`): локальные пути без регрессии, `file-notify` и `jka-compr` строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: обработчик вызывает базовую операцию с inhibit-file-name-operation -> вызывается insert-file-contents / file-exists-p; then бесконечная рекурсия или пропуск обработчика; invariant: диспетчеризация и inhibit-переменные 1:1 с GNU Emacs 32.0.50.
- Bad path: 1000 watches и удаление отслеживаемого каталога -> вызываются file-notify-add-watch / rm-watch; then утечка inotify fd или потеря события; invariant: 0 утечек watch fd, события 1:1 с filenotify-tests.el.
- Bad path: ошибка сжатия или обрыв канала при write-region через handler -> выполняется сохранение; then исходный архив повреждён; invariant: ошибка возвращена по контракту, исходник цел.
- Happy path: Полный файловый слой, handlers и `file-notify` проходят ERT и быстрее C.

## Exit gate

G23: `filenotify`/`jka-compr`/handler ERT зелёные, `bench-gate` < 1,0x vs C без регрессии `fileio`.

## Verification evidence


- Independent read-only audit (`4c2590b7`): `VERDICT: ACCEPT` (0 Critical, 0 Major, 0 Minor; all 19 pre-audit defects fixed, 1:1 GNU Emacs 32 `file-name-handler-alist` / TRAMP / `jka-compr` / `inotify` parity verified).
- Tests & lint: `blood check`, `0 lint findings` (`os`, `tests/os-full-files`), `blood test tests/os-full-files` (`10/10` passed) + full workspace `blood test` (`295/295` passed), 2 consecutive clean passes.
- NFR-03 `bench_gate` (69/69 workloads PASS, `--planted-slow` exit 2, `leaked_tmp=0`, zero `file_io_50mb` regression):
  - `handler_miss_100k`: `631 us` vs GNU Emacs 32 `27,815 us` (`2%`, **44.1× faster than C**).
  - `jka_compr_4mb`: `3,523 us` vs GNU Emacs 32 `25,217 us` (`13%`, **7.2× faster than C**).
  - `file_notify_200d`: `4,012 us` vs GNU Emacs 32 `4,985 us` (`80%`, **1.24× faster than C**, 0 leaked FDs).
- blood check && blood lint && blood test && bench_gate | 295/295 tests, 0 lint, 69/69 bench PASS (handler 2%, jka-compr 13%, notify 82%) | Linux x86-64 single-thread nice -n 19

