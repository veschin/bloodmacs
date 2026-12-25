---
id: "18"
title: "Терминальный бэкенд (`pkg/terminal`), окна/фреймы и 1-`write` дифф-redisplay"
priority: "P0"
status: pending
depends_on: ["G17"]
gate_out: "G18"
tz: ["FR-06", "NFR-01", "NFR-03", "NFR-04", "NFR-09", "NFR-10"]
scenarios: ["scenarios/18-tty-terminal-redisplay.feature"]
contracts: ["docs/contracts/display.md", "docs/contracts/perf.md"]
files: ["ui/frame.blood", "ui/window.blood", "ui/redisplay.blood", "ui/tty.blood", "tests/ui-tty"]
---

## Outcome

Управление фреймами и деревом окон (`split-window`, `delete-window`, `window-start`, `window-point`, `recenter`, `mode-line`, `echo-area`), раскладка строк с faces/overlays/truncate/wrap/CJK и двойная буферизация дифф-redisplay в TTY (`pkg/terminal`, ANSI/truecolor/256, `SIGWINCH`, raw mode + `defer` восстановление termios).

## Architecture & Budgets

- **Stage:** P0.C
- **C/Elisp источники оракула:** `emacs/src/frame.c; emacs/src/window.c; emacs/src/dispnew.c; emacs/src/xdisp.c; emacs/src/term.c`
- **Эталонные ERT-тесты:** `emacs/test/src/window-tests.el; emacs/test/src/xdisp-tests.el`
- **Архитектура, data flow и перф-бюджет:** Две плоские матрицы `Vec<GlyphCell>` (current vs desired) + сборка минимального ANSI-диффа в один переиспользуемый `Bytes` буфер (**ровно 1 `write` syscall на кадр!**, `@budget(max_heap_allocs: 0)` на стабильный кадр). **O(viewport) на сверхдлинных строках (500k+ символов без `so-long-mode`)** и ленивый `bidi` (0 затрат на LTR). Бюджет (`bench-gate`): кадр 200×60, длинная строка 500k и скролл 10k строк строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: ошибка в mode-line-format, ресайз 1x1..300x100 и SIGTERM/error -> выполняется redisplay и выход процесса; then termios не восстановлен, падение на 1x1 или бесконечный redraw; invariant: defer всегда восстанавливает termios, окно 1x1 не падает.
- Bad path: буфер с CJK, combining, табами, invisible и display-строками -> выполняется redisplay и позиционирование курсора; then курсор съезжает или расходится с desired matrix; invariant: ширина колонок, курсор и видимый текст 1:1 с оракулом.
- Bad path: серия split-window/delete-window на малом фрейме -> пересчитываются размеры и window-point; then отрицательный размер окна или потеря selected-window; invariant: сумма размеров окон равна фрейму, selected-window всегда живое.
- Bad path: bench-gate на 1000 кадров 200x60 и скролл + strace/alloc audit -> сравниваются время кадра, syscalls и аллокации с GNU Emacs C; then кадр >= 1,0x vs C, >1 write на кадр или heap allocs в стабильном кадре; invariant: кадр < 1,0x vs C, 1 write на кадр, @budget(max_heap_allocs: 0).
- Retro: RETRO-8 после пары 17–18: аудит командного цикла и TTY redisplay, профиль кадра и latency ввода vs C.
- Happy path: Окна, фреймы и 1-`write` дифф-redisplay в TTY стабильны, чисты и быстрее C.

## Exit gate

G18: `window`/`xdisp` ERT + PTY-сессии зелёные, `bench-gate` < 1,0x vs C, RETRO-8 (17–18), ревью и 2 чистых прохода.

## Verification evidence

- pending
