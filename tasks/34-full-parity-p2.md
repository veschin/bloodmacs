---
id: "34"
title: "Полный паритет P2: весь корпус `emacs/test/` (6914 ERT) + Doom TTY/GUI"
priority: "P2"
status: pending
depends_on: ["G32", "G33"]
gate_out: "G34"
tz: ["FR-01", "FR-02", "FR-03", "FR-04", "FR-05", "FR-06", "FR-07", "FR-08", "FR-09", "FR-10", "FR-11", "NFR-01", "NFR-06", "NFR-09", "NFR-10"]
scenarios: ["scenarios/34-full-parity-p2.feature"]
contracts: ["docs/contracts/oracle.md", "docs/contracts/acceptance.md"]
files: ["tests/p2-full-parity"]
---

## Outcome

Полный дифференциальный прогон всего замороженного корпуса `emacs/test/` (709 `.el`, 6914 ERT) в 3 запусках подряд (байткод + native-comp, TTY + Linux GUI) и полный сквозной прогон Doom Emacs + популярных пакетов против GNU Emacs 32.0.50.

## Architecture & Budgets

- **Stage:** P2
- **C/Elisp источники оракула:** `emacs/test/ (709 .el, 6914 ERT)`
- **Эталонные ERT-тесты:** `весь замороженный корпус emacs/test/ + Doom TTY/GUI + пакеты`
- **Архитектура, data flow и перф-бюджет:** Нулевая терпимость к флакам и расхождениям; `oracle verify` подтверждает неизменность `corpus.sha256`.

## Subtasks

- Bad path: 3 последовательных прогона всех 6914 ERT -> сравниваются bloodmacs и oracle emacs; then есть хотя бы 1 unexpected failure или флак; invariant: 0 unexpected failures во всех 3 прогонах, 100% паритет с оракулом.
- Bad path: проверка corpus.sha256 против manifest.json -> выполняется oracle verify; then хэш корпуса изменился; invariant: corpus.sha256 неизменен 1:1.
- Retro: RETRO-16 после пары 33–34: аудит демона и полного паритета 6914 ERT, устранение всех хвостов перед упаковкой.
- Happy path: Полный паритет P2 на всех 6914 ERT и Doom TTY/GUI доказан.

## Exit gate

G34: 6914 ERT (3 прогона) + Doom + `oracle verify` 100% зелёные, RETRO-16 (33–34), ревью и 2 чистых прохода.

## Verification evidence

- pending
