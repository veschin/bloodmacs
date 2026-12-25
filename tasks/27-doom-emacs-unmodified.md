---
id: "27"
title: "Doom Emacs без правок Doom: `install`/`sync`/`doctor` и модули (ДО порта Lisp!)"
priority: "P1"
status: pending
depends_on: ["G26"]
gate_out: "G27"
tz: ["FR-09", "FR-08", "NFR-01", "NFR-03", "NFR-04", "NFR-10"]
scenarios: ["scenarios/27-doom-emacs-unmodified.feature"]
contracts: ["docs/contracts/package-doom.md", "docs/contracts/perf.md"]
files: ["compat/doom", "tests/p1-doom"]
---

## Outcome

**Архитектурно правильный порядок**: запускаем немодифицированный Doom Emacs **сразу** поверх нашего быстрого VM (`09`) и `.elc` GNU Emacs — `doom install`, `doom sync`, `doom doctor`, чистый `DOOMDIR`, модули `:emacs/:editor/:completion/:ui/:tools/:lang`, `straight.el`, байткод-fallback без `native-comp` и интерактивная TTY-сессия Doom. Это сразу даёт живой регрессионный и перфоманс-стенд для дальнейшего порта Lisp-библиотек в задаче `28`!

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `внешний Doom Emacs (unmodified); emacs/lisp/startup.el; emacs/lisp/files.el; straight.el`
- **Эталонные ERT-тесты:** `doom doctor; doom sync; интеграционные тесты Doom TTY и модулей`
- **Архитектура, data flow и перф-бюджет:** Ни одной правки в исходниках Doom Emacs. Замер на одном `DOOMDIR` против GNU Emacs 32.0.50. Бюджет (`bench-gate`): `doom sync`, `doom doctor` и cold/warm старт Doom TTY строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: прерывание sync посередине и конкурентный запуск второго sync -> выполняется повторный doom sync; then битые пакеты не лечатся повторным sync или повреждён DOOMDIR; invariant: повторный doom sync восстанавливает рабочее состояние, DOOMDIR цел.
- Bad path: запуск Doom без включённого comp/native-comp -> выполняются doom sync и bloodmacs -nw; then Doom падает с void-function вместо байткод-режима; invariant: Doom стартует на байткоде с тем же поведением команд.
- Bad path: отсутствующий/битый DOOMDIR или ошибка init-хука -> запускается Doom на bloodmacs; then файлы пользователя перезаписаны или TTY неуправляем; invariant: диагностика 1:1 с оракулом, файлы целы, TTY управляем.
- Bad path: bench-gate doom sync и cold/warm старта Doom TTY на одном DOOMDIR -> сравниваются время и RSS против GNU Emacs C; then замер >= 1,0x vs Emacs; invariant: старт Doom и doom sync строго < 1,0x vs GNU Emacs.
- Happy path: Немодифицированный Doom Emacs устанавливается, синхронизируется и стартует на `bloodmacs` быстрее GNU Emacs.

## Exit gate

G27: `doom install/sync/doctor` + TTY-сессия зелёные, `bench-gate` старта Doom < 1,0x vs Emacs, ревью и 2 чистых прохода.

## Verification evidence

- pending
