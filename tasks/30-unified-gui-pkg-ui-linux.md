---
id: "30"
title: "Единый кросс-платформенный GUI-слой (`pkg/ui`) + Linux (X11/Wayland)"
priority: "P2"
status: pending
depends_on: ["G29"]
gate_out: "G30"
tz: ["FR-06", "FR-12", "NFR-01", "NFR-03", "NFR-04", "NFR-09", "NFR-10"]
scenarios: ["scenarios/30-unified-gui-pkg-ui-linux.feature"]
contracts: ["docs/contracts/display.md", "docs/contracts/perf.md"]
files: ["gui/surface.blood", "gui/font.blood", "gui/image.blood", "gui/linux.blood", "tests/gui-linux"]
---

## Outcome

**Без клонирования 7 legacy C-бэкендов**: один общий дисплейный GUI-слой на Blood (`pkg/ui` + GPU-поверхность поверх glyph-diff из `18`, шрифты/лигатуры, child-frames для Doom posframe/corfu, изображения `pkg/image`, HiDPI, пиксельный скролл) + тонкий Linux-адаптер (X11/Wayland clipboard/input).

## Architecture & Budgets

- **Stage:** P2
- **C/Elisp источники оракула:** `emacs/src/xterm.c; xfns.c; pgtkterm.c; ftfont.c; image.c`
- **Эталонные ERT-тесты:** `emacs/test/src/image-tests.el; GUI/Xvfb интеграционные тесты фреймов, child-frame и Doom GUI`
- **Архитектура, data flow и перф-бюджет:** Дисплейная раскладка и дифф общие с TTY (`18`) с **O(viewport) на сверхдлинных строках 500k+ без `so-long-mode`** и ленивым `bidi`; отрисовка только грязных прямоугольников на GPU-поверхности; адаптеры macOS (`36`) и Windows (`37`) подключаются к тому же интерфейсу `gui/surface.blood` без дублирования! Бюджет (`bench-gate`): cold GUI start, 1000 кадров скролла (Xvfb/Wayland) и RSS строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: запуск без DISPLAY, битый PNG/SVG и разрыв соединения -> создаётся GUI-фрейм или грузится изображение; then segfault, потеря буферов или неверный fallback в TTY; invariant: ошибки и fallback/autosave 1:1 с оракулом.
- Bad path: разный DPI, child-frame, copy/paste и быстрый ресайз -> выполняются клики, clipboard и перерисовка; then координаты смещены или clipboard зависает; invariant: ввод, clipboard и child-frame 1:1 с GNU Emacs.
- Bad path: bench-gate cold GUI start и 1000 кадров скролла -> сравниваются время и RSS против GNU Emacs C; then любой замер >= 1,0x vs C; invariant: GUI start, frame time и RSS строго < 1,0x vs C.
- Retro: RETRO-14 на границе P1->P2 (29–30): аудит выхода P1 и архитектуры единого GUI, профиль GUI-кадров vs C.
- Happy path: Единый GUI-слой на Blood + Linux (X11/Wayland) работает с фреймами/child-frames/Doom быстрее GNU Emacs C.

## Exit gate

G30: GUI/Xvfb тесты, `image-tests.el`, Doom GUI и `bench-gate` < 1,0x vs C, RETRO-14 (29–30).

## Verification evidence

- pending
