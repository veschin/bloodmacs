---
id: "18"
title: "Терминальный бэкенд (`pkg/terminal`), окна/фреймы и 1-`write` дифф-redisplay"
priority: "P0"
status: unreviewed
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


- `blood check && blood lint ui && blood lint cli && blood lint tests/ui-tty && blood test` -> `ok: check`, `0 lint findings`, `179/179 PASS` (15 Task 18 tests incl. `@budget(max_heap_allocs: 0)` steady frames, `1x1..300x100` resize stress, wide CJK/emoji/combining/octal raw-byte `\200..\377`/C1/ESC sanitization, stale continuation cell regression, F1–F12/SGR mouse/bracketed paste, `defer` teardown on error & `BrokenPipe`, and live GNU Emacs 32.0.50 differential oracle checks).
- Live PTY E2E test of `./artifacts/tools/bloodmacs -nw <file>`: enters POSIX raw mode + alt-screen, types UTF-8 text, safely ignores SGR mouse `\x1b[<0;5;5M`, splits windows (`C-x 2`), switches windows (`C-x o`) preserving `window_point`, atomically saves (`C-x C-s`), and exits cleanly (`C-x C-c`) restoring termios & alt-screen (`rc=0`).
- `./artifacts/tools/bench_gate` -> `GATE: PASS` (`46/46` workloads strictly `< 1.0x` vs byte-compiled GNU Emacs 32.0.50 C `xdisp.c`): `tty_frame_200x60 = 14,049 us vs 24,716 us (56%, 1.8x)`, `tty_longline_500k = 459 us vs 794 us (57%, 1.7x, O(viewport))`, `tty_scroll_10k = 998 us vs 1,516 us (65%, 1.5x, 10k-line AVX2 advance inside timer)`, `post_gc_rss = 47.4 vs 117.9 MiB`; `--planted-slow` exits `2`.
- `RETRO-8`: `blood profile bench_gate.main --prove` -> `480 proved, 54 checked (100.0% loop-proved)`, `IPC = 4.94`, `fe = 12.5%`, `--alloc` `copy = 0` on all 15 static alloc relocs; added `@overflow(wrap)` on `layout_text_into_desired` eliminating 58 overflow traps.
- Independent adversarial RDD review (`78e85302`): 5 Major + 4 Minor defects fixed and re-audited -> `VERDICT: ACCEPT`; 2 consecutive clean passes verified; `.agents/skills/emacs-parity/SKILL.md` Section 9 updated.
- blood check && blood lint ui && blood lint cli && blood lint tests/ui-tty && blood test && ./artifacts/tools/bench_gate | 179/179 PASS, 0 lint, live PTY E2E PASS, 46/46 bench_gate PASS (200x60 57%, 500k 58%, scroll 66%, RSS 46.7 vs 114.6 MiB), RETRO-8 100% loop-proved IPC 4.94 | Live interactive ./artifacts/tools/bloodmacs -nw TTY MVP ready

