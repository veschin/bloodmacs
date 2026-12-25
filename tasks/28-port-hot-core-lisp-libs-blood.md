---
id: "28"
title: "Порт горячих Lisp-библиотек ядра (`subr`/`simple`/`files`/`font-lock`/`url`) на Blood"
priority: "P1"
status: pending
depends_on: ["G27"]
gate_out: "G28"
tz: ["FR-11", "NFR-01", "NFR-02", "NFR-03", "NFR-09", "NFR-10"]
scenarios: ["scenarios/28-port-hot-core-lisp-libs-blood.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["stdlib_el/subr.blood", "stdlib_el/simple_seq.blood", "stdlib_el/files_ui.blood", "stdlib_el/net_url.blood", "tests/stdlib-core"]
---

## Outcome

Пошаговое переписывание самых горячих встроенных Lisp-библиотек (`subr.el`, `simple.el`, `seq.el`, `cl-seq.el`, `files.el`, `window.el`, `faces.el`, `font-lock.el`, `url/` через `pkg/http`) на Blood под исходными Elisp-именами — **под защитой живого Doom (`G27`) и ERT**, с замером ускорения до/после по каждому модулю.

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/lisp/subr.el; simple.el; seq.el; files.el; window.el; faces.el; font-lock.el; url/`
- **Эталонные ERT-тесты:** `emacs/test/lisp/subr-tests.el; simple-tests.el; files-tests.el; faces-tests.el; font-lock-tests.el; url/; Doom smoke`
- **Архитектура, data flow и перф-бюджет:** Каждый портированный примитив уважает `advice-add`/`fset` и пользовательские хуки (`find-file-hook`, `before-save-hook`). Приоритет порта определяется реальным профилем Doom и ERT! Бюджет (`bench-gate`): `font-lock` 50k строк, `find-file`, `subr`/`seq` ускоряются минимум в 2× относительно байткода GNU Emacs (строго `< 0,5x` vs Emacs).

## Subtasks

- Bad path: сторонний :around advice или fset поверх функции из subr/files/font-lock -> вызывается функция напрямую и из других встроенных функций; then нативный вызов обходит advice/fset и ломает Doom/пакет; invariant: вызовы уважают symbol-function/advice и хуки 1:1 с GNU Emacs.
- Bad path: прогон ERT + Doom sync/doctor/start после каждого портированного модуля -> сравниваются результаты с G27 и оракулом; then хотя бы один ERT или сценарий Doom сломался; invariant: 0 регрессий в ERT и Doom Emacs.
- Bad path: bench-gate до/после порта на font-lock 50k, find-file, subr/seq и старте Doom -> сравниваются время и RSS; then порт не быстрее байткода GNU Emacs (>= 1,0x); invariant: каждый портированный модуль строго < 1,0x vs GNU Emacs (цель < 0,5x).
- Retro: RETRO-13 после пары 27–28: аудит Doom и портированных модулей Blood, профили старта Doom и `font-lock` vs C.
- Happy path: Горячие Lisp-библиотеки ядра портированы на Blood, уважают `advice`/Doom и радикально быстрее GNU Emacs.

## Exit gate

G28: ERT + Doom без регрессий, `bench-gate` ускорения до/после, RETRO-13 (27–28), ревью и 2 чистых прохода.

## Verification evidence

- pending
