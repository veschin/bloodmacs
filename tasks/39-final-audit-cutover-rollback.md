---
id: "39"
title: "Финальный аудит карточки, акт приёмки, вывод GNU Emacs и откат (MVP-6)"
priority: "P3"
status: pending
depends_on: ["G36", "G37", "G38"]
gate_out: "G39"
tz: ["FR-01", "FR-02", "FR-03", "FR-04", "FR-05", "FR-06", "FR-07", "FR-08", "FR-09", "FR-10", "FR-11", "FR-12", "NFR-01", "NFR-02", "NFR-03", "NFR-04", "NFR-05", "NFR-06", "NFR-07", "NFR-08", "NFR-09", "NFR-10"]
scenarios: ["scenarios/39-final-audit-cutover-rollback.feature"]
contracts: ["docs/contracts/oracle.md", "docs/contracts/perf.md", "docs/contracts/acceptance.md"]
files: ["docs/acceptance-sheet.md", "tests/final-audit"]
---

## Outcome

Полный сквозной аудит по правилам RDD: сверка каждого пункта `card.json`, всех `FR-01..FR-12` (с учётом ревизии 2026-12-25) и `NFR-01..NFR-10`, 100% паритет 6914 ERT + Doom на Linux/macOS/Windows, 100% `bench-gate < 1,0x` vs GNU Emacs C, проверенный cutover (`emacs -> bloodmacs`) и проверенный быстрый откат на GNU Emacs.

## Architecture & Budgets

- **Stage:** P3
- **C/Elisp источники оракула:** `весь проект bloodmacs; card.json; TZ.md; docs/contracts/acceptance.md`
- **Эталонные ERT-тесты:** `полный аудит всех 39 задач, 6914 ERT, Doom (Linux/macOS/Win), полная матрица bench-gate и учение отката`
- **Архитектура, data flow и перф-бюджет:** Никакого «done» без акта приёмки: одна таблица/картинка на каждый пункт карточки, воспроизводимый хэш релиза, реальное учение cutover -> rollback с сохранением профилей и записью в ledger.

## Subtasks

- Bad path: финальная сверка всех сценариев, ограничений и бенчмарков -> выполняется полный аудит; then найден незакрытый дефект, недоказанное требование или замер >= 1,0x vs C; invariant: каждое расхождение открывает P0-задачу и повторяет аудит; выпуск блокируется.
- Bad path: учебный cutover рабочего профиля на bloodmacs и откат обратно на GNU Emacs -> выполняется процедура cutover -> rollback; then повреждён DOOMDIR, ~/.emacs.d или нечитаемы файлы; invariant: откат < 1 мин без потерь данных, артефакты оракула и evidence сохранены.
- Happy path: **MVP-6 / Финальная приёмка**: `bloodmacs` полностью заменяет GNU Emacs 32.0.50 (Linux/macOS/Windows) со 100% совместимостью и `< 1,0x` скоростью на каждом замере.

## Exit gate

G39: чистый финальный аудит карточки, акт приёмки, проверенный cutover+rollback, `todo.py validate` = 0, подпись в ledger.

## Verification evidence

- pending
