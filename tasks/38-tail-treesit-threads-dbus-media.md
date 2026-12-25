---
id: "38"
title: "Хвост возможностей: инкрементальный `treesit` (`pkg/tree_sitter`), потоки, D-Bus и медиа"
priority: "P3"
status: pending
depends_on: ["G35"]
gate_out: "G38"
tz: ["FR-12", "FR-05", "NFR-01", "NFR-02", "NFR-03", "NFR-09", "NFR-10"]
scenarios: ["scenarios/38-tail-treesit-threads-dbus-media.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/display.md", "docs/contracts/perf.md"]
files: ["ext/treesit.blood", "ext/threads.blood", "ext/dbus.blood", "ext/media.blood", "tests/p3-tail"]
---

## Outcome

Закрытие актуального хвоста возможностей Emacs 32: инкрементальный `treesit` на Blood `pkg/tree_sitter` (прямая связка с gap-buffer без копий текста!), Elisp-потоки (`make-thread`/`mutex`/`condition-variable` на Blood `Mutex`/`Shared`), D-Bus (`dbus-call-method`/сигналы) и аудио/медиа (`pkg/audio`). *(Параллельно с `36–37`!)*

## Architecture & Budgets

- **Stage:** P3
- **C/Elisp источники оракула:** `emacs/src/treesit.c; emacs/src/thread.c; emacs/src/dbusbind.c; emacs/src/sound.c`
- **Эталонные ERT-тесты:** `emacs/test/src/treesit-tests.el; emacs/test/src/thread-tests.el; emacs/test/lisp/net/dbus-tests.el`
- **Архитектура, data flow и перф-бюджет:** Прямой callback `pkg/tree_sitter` в две половины gap-buffer — 0 копирования буфера при инкрементальной переразборке! Бюджет (`bench-gate`): инкрементальный `treesit` на 50k строк, переключение потоков и D-Bus строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: серия правок, narrowing и undo с активным treesit-парсером -> вызываются treesit-node-at и treesit-query-capture; then устаревшие диапазоны узлов или crash парсера; invariant: инкрементальные диапазоны и запросы 1:1 с treesit-tests.el.
- Bad path: два потока с mutex/condvar и thread-signal -> выполняются thread-join и переключение потоков; then deadlock без диагностики или порча кучи VM; invariant: поведение потоков и ошибок 1:1 с thread-tests.el, память безопасна.
- Bad path: отсутствующая шина D-Bus и bench-gate treesit на 50k строк -> выполняются dbus и treesit-прогоны; then падение без D-Bus или treesit >= 1,0x vs C; invariant: ошибки D-Bus 1:1 с оракулом, treesit строго < 1,0x vs GNU Emacs C.
- Retro: RETRO-18 после пары 37–38: аудит Windows-адаптера и хвоста (`treesit`/потоки), профили до/после vs C.
- Happy path: `treesit`, потоки, D-Bus и медиа проходят ERT 1:1 и быстрее GNU Emacs C.

## Exit gate

G38: `treesit`/`thread`/`dbus` ERT зелёные, `bench-gate` < 1,0x vs C, RETRO-18 (37–38), ревью и 2 чистых прохода.

## Verification evidence

- pending
