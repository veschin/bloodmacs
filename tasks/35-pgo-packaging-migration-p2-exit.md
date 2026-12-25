---
id: "35"
title: "PGO/LTO оптимизация, упаковка, миграция конфигов и выход P2 (MVP-5)"
priority: "P2"
status: pending
depends_on: ["G34"]
gate_out: "G35"
tz: ["FR-07", "NFR-03", "NFR-04", "NFR-07", "NFR-08", "NFR-10"]
scenarios: ["scenarios/35-pgo-packaging-migration-p2-exit.feature"]
contracts: ["docs/contracts/perf.md", "docs/contracts/acceptance.md"]
files: ["packaging", "tests/mvp5-p2-exit"]
---

## Outcome

Финальная PGO/LTO сборка (`--opt 3 --lto thin --pgo`), сводная матрица `bench-gate` по всем контурам P0..P2 (старт TTY/GUI/batch/Doom, 1M правка, 10M regex, GC p99, bytecomp, native-comp, `emacsclient`, RSS), воспроизводимая упаковка и проверенная миграция/откат `~/.emacs.d` и `DOOMDIR` — **выход P2 (MVP-5)**.

## Architecture & Budgets

- **Stage:** P2
- **C/Elisp источники оракула:** `Makefile; packaging/; docs/contracts/perf.md`
- **Эталонные ERT-тесты:** `полная матрица bench-gate P0..P2 + тесты миграции и отката`
- **Архитектура, data flow и перф-бюджет:** Поколенческий/инкрементальный GC (`young-gen` пауза `< 0,2 мс` без `gcmh-mode` костылей); генерация PGO-профиля на репрезентативной нагрузке (startup + Doom + bytecomp + 1M edit + regex); битовая воспроизводимость пакета. Бюджет (`bench-gate`): 100% измеряемых случаев строго `< 1,0x` vs GNU Emacs C по времени и `<= 1,0x` по RSS.

## Subtasks

- Bad path: полная матрица bench-gate (прогрев, медиана 5 запусков) -> сравниваются bloodmacs (PGO+LTO) и GNU Emacs 32.0.50; then любой замер >= 1,0x vs C; invariant: bench-gate exit 0: 100% замеров < 1,0x vs C, RSS <= C.
- Bad path: существующий профиль с custom.el, bookmarks, history и DOOMDIR -> выполняется переключение на bloodmacs и откат обратно на GNU Emacs; then файлы повреждены или нечитаемы при откате; invariant: миграция не разрушает файлы, откат проходит чисто.
- Happy path: **MVP-5 / Выход P2**: упакованный, воспроизводимый, 100% совместимый Linux `bloodmacs` (TTY+GUI+native-comp+Doom) строго быстрее C везде.

## Exit gate

G35: аудит P2, `bench-gate` exit 0 (100% < 1,0x vs C), воспроизводимый пакет, миграция/откат проверены.

## Verification evidence

- pending
