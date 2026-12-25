---
id: "37"
title: "Адаптер Windows (тонкие хуки к `pkg/ui`, ConPTY, пути Win32/UNC/UTF-16, `WSAPoll`)"
priority: "P3"
status: pending
depends_on: ["G35"]
gate_out: "G37"
tz: ["FR-12", "NFR-01", "NFR-03", "NFR-04", "NFR-10"]
scenarios: ["scenarios/37-platform-windows-adapter.feature"]
contracts: ["docs/contracts/display.md", "docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["platform/windows", "tests/platform-windows"]
---

## Outcome

Тонкий платформенный адаптер Windows поверх единого `gui/surface.blood` (`30`): Win32/DirectWrite поверхность, ConPTY процессы, пути с дисками/UNC/длинные пути UTF-16 (`std.path` + Win32 wide API), `WSAPoll`, clipboard и CRLF. *(Параллельно с `36` и `38`!)*

## Architecture & Budgets

- **Stage:** P3
- **C/Elisp источники оракула:** `emacs/src/w32.c; w32term.c; w32fns.c; w32proc.c`
- **Эталонные ERT-тесты:** `платформенные тесты Windows (пути, ConPTY, GUI, кодировки)`
- **Архитектура, data flow и перф-бюджет:** Полная изоляция Win32-кода в `platform/windows`, 0 `ifdef`-мусора в ядре. Бюджет (`bench-gate`): старт, file I/O и кадр Win32 строго `< 1,0x` vs GNU Emacs Windows.

## Subtasks

- Bad path: UNC-пути, длинные пути, не-ASCII и дочерние процессы в ConPTY -> выполняются fileio и start-process на Windows; then обрезка пути, битая кодировка или зависание пайпа; invariant: пути и процессы 1:1 с GNU Emacs Windows.
- Bad path: bench-gate старта, file I/O и Win32 redisplay -> сравниваются время и RSS против GNU Emacs Windows; then замер >= 1,0x vs C; invariant: все замеры < 1,0x vs GNU Emacs Windows.
- Happy path: Windows-сборка `bloodmacs` проходит платформенные тесты и быстрее GNU Emacs Windows.

## Exit gate

G37: Windows-тесты зелёные, `bench-gate` < 1,0x vs Emacs Windows, ревью и 2 чистых прохода.

## Verification evidence

- pending
