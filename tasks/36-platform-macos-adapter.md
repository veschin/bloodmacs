---
id: "36"
title: "Адаптер macOS (тонкие хуки к `pkg/ui` + `pkg/objc`, Retina/Metal, `kqueue`, `.app`)"
priority: "P3"
status: pending
depends_on: ["G35"]
gate_out: "G36"
tz: ["FR-12", "NFR-01", "NFR-03", "NFR-04", "NFR-09", "NFR-10"]
scenarios: ["scenarios/36-platform-macos-adapter.feature"]
contracts: ["docs/contracts/display.md", "docs/contracts/perf.md"]
files: ["platform/macos", "tests/platform-macos"]
---

## Outcome

Тонкий платформенный адаптер macOS поверх единого `gui/surface.blood` (`30`): `pkg/objc` + `abi.Metal` для Retina, модификаторы Command/Option, IME/dead-keys, `kqueue`, macOS clipboard/drag-and-drop и `.app` bundle. *(Параллельно с `37` и `38`!)*

## Architecture & Budgets

- **Stage:** P3
- **C/Elisp источники оракула:** `emacs/src/nsterm.m; nsfns.m; macfont.m; kqueue.c`
- **Эталонные ERT-тесты:** `платформенные тесты macOS (Retina, keymaps, IME, kqueue, Doom macOS)`
- **Архитектура, data flow и перф-бюджет:** Никакого дублирования дисплейного ядра: только OS-интеграция и рендер-поверхность Metal. Бюджет (`bench-gate`): старт, скролл Retina и `kqueue` строго `< 1,0x` vs GNU Emacs NS.

## Subtasks

- Bad path: ввод с IME/dead-keys, перенос окна между Retina и обычным экраном -> выполняются ввод и перерисовка; then потеря символов, мыльный шрифт или crash AppKit; invariant: ввод, IME и рендеринг 1:1 с GNU Emacs macOS.
- Bad path: bench-gate на macOS -> сравниваются время и RSS против GNU Emacs NS; then замер >= 1,0x vs C; invariant: все замеры < 1,0x vs GNU Emacs macOS.
- Retro: RETRO-17 после пары 35–36: аудит P2 упаковки и macOS-адаптера, проверка отсутствия платформенного мусора в ядре.
- Happy path: macOS-сборка `bloodmacs` проходит платформенные тесты и быстрее GNU Emacs NS.

## Exit gate

G36: macOS-тесты зелёные, `bench-gate` < 1,0x vs Emacs macOS, RETRO-17 (35–36), ревью и 2 чистых прохода.

## Verification evidence

- pending
