---
id: "32"
title: "Порт `progmodes`, `textmodes` и прикладных подсистем (Org, Dired, VC, Calc) на Blood"
priority: "P2"
status: pending
depends_on: ["G29"]
gate_out: "G32"
tz: ["FR-11", "NFR-01", "NFR-02", "NFR-03", "NFR-09", "NFR-10"]
scenarios: ["scenarios/32-port-modes-and-apps-blood.feature"]
contracts: ["docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["stdlib_el/modes", "stdlib_el/apps", "tests/stdlib-modes-apps"]
---

## Outcome

Порт критичных по скорости режимов и приложений (`progmodes`: CC/Python/JS/Elisp/Compile/Grep/Xref/Eglot; `textmodes`: Outline/Fill/Diff; прикладные: `org-element` парсер, `dired`, `vc`, `calc`, `eshell`) на Blood с сохранением Elisp API, хуков и кеймапов. *(Параллельно с `30–31`!)*

## Architecture & Budgets

- **Stage:** P2
- **C/Elisp источники оракула:** `emacs/lisp/progmodes/; textmodes/; org/; dired.el; vc/; calc/; eshell/`
- **Эталонные ERT-тесты:** `emacs/test/lisp/progmodes/; textmodes/; org/; dired-tests.el; vc/; calc/; eshell/`
- **Архитектура, data flow и перф-бюджет:** Приоритет по профилю: сначала тяжёлые парсеры и индентеры (`org-element`, `indent-region`, `grep`/`compile`, `dired`), напрямую работающие с gap-buffer без лишних строковых копий. Бюджет (`bench-gate`): `indent-region` 20k строк, 5МБ `.org`, `dired` 20k файлов и `grep` 100k строк строго `< 1,0x` vs GNU Emacs.

## Subtasks

- Bad path: сложные файлы C/Python/Elisp/.org и dired с пробелами/симлинками -> выполняются indent-region, org-element-parse-buffer, dired и vc-diff; then отступы, AST или файловые операции отличаются от оракула; invariant: 100% ERT progmodes/textmodes/org/dired/vc/calc/eshell 1:1 с Emacs 32.
- Bad path: bench-gate на indent-region 20k, 5МБ .org, dired 20k и grep 100k -> сравниваются время и RSS против GNU Emacs; then любой замер >= 1,0x vs Emacs; invariant: все замеры строго < 1,0x vs GNU Emacs.
- Retro: RETRO-15 после пары 31–32: аудит native-comp и портированных режимов/Org, профили до/после vs Emacs.
- Happy path: `progmodes`, `textmodes` и ключевые прикладные подсистемы портированы на Blood, 1:1 по ERT и быстрее GNU Emacs.

## Exit gate

G32: ERT режимов/приложений зелёные, `bench-gate` < 1,0x vs Emacs, RETRO-15 (31–32), ревью и 2 чистых прохода.

## Verification evidence

- pending
