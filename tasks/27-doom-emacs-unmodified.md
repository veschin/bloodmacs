---
id: "27"
title: "Doom Emacs без правок Doom: `install`/`sync`/`doctor` и модули (ДО порта Lisp!)"
priority: "P1"
status: unreviewed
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


- `blood check runtime compat/core_ext compat/packages compat/doom cli tests/p1-doom scripts/bench_gate` | `ok: check` | Linux x86-64 Zen 5 single-threaded
- `blood lint runtime compat/core_ext compat/packages compat/doom tests/p1-doom cli` | `ok: 0 lint findings` | Task 27 scope packages
- `blood test tests/p1-doom` | `ok passed=6 failed=0` (bad paths: missing/corrupt DOOMDIR, atomic hardlink sync lock, mid-sync crash recovery & rollback, bytecode fallback, live GNU Emacs 32.0.50 differential oracle tests incl. regexp-quote/file-writable-p/make-directory/rename-file/copy-file/2000-char regex, chmod a-w EMACSDIR purity) | Live frozen GNU Emacs 32.0.50 oracle
- `blood test cli && blood test tests/p1-packages && blood test tests/mvp1-batch` | `5/5 cli, 16/16 p1-packages, 5/5 mvp1-batch PASS` | Regression verification
- `./artifacts/tools/bench_gate` | `GATE: PASS (74/74 workloads + RSS strictly < 1.0x vs byte-compiled Emacs C; doom_sync 641us vs 7938us [8%], doom_boot_cold 9131us vs 21222us [43%], doom_boot_warm 9002us vs 21512us [41%], eval_rss 7988 KiB, post_gc_rss 50716 vs 118388 KiB, --planted-slow exit 2, leaked_tmp=0)` | 1 warmup + 5 timed median, --opt 3 --lto thin
- `adversarial audit ff079900 Round 2` | `VERDICT: ACCEPT (0 Critical, 0 Major, 0 Minor)` | Read-only research subagent audit
- `2 consecutive clean passes` | `PASS 1 + PASS 2 clean` | Zero code edits between passes
- blood check && blood lint && blood test && bench_gate | 0 lint, 6/6 p1-doom, 5/5 cli, 16/16 p1-packages, 74/74 bench_gate PASS (doom_sync 8%, cold 43%, warm 41%, --planted-slow exit 2, leaked_tmp=0), ff079900 ACCEPT | Linux x86-64 Zen 5 single-thread nice -n 19

