---
id: "26"
title: "Пакеты: `package.el`, `use-package`, `straight.el`, `autoloads` и `load-path`"
priority: "P1"
status: pending
depends_on: ["G23", "G24", "G25"]
gate_out: "G26"
tz: ["FR-08", "NFR-01", "NFR-03", "NFR-04", "NFR-09", "NFR-10"]
scenarios: ["scenarios/26-packages-ecosystem.feature"]
contracts: ["docs/contracts/package-doom.md", "docs/contracts/perf.md"]
files: ["compat/packages", "tests/p1-packages"]
---

## Outcome

100% совместимость `package.el`, `use-package`, `straight.el`, `loaddefs-gen`, `package-quickstart` и `load-path` без правок внешних пакетов.

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/lisp/emacs-lisp/package.el; emacs/lisp/use-package/; emacs/lisp/emacs-lisp/loaddefs-gen.el`
- **Эталонные ERT-тесты:** `emacs/test/lisp/emacs-lisp/package-tests.el; emacs/test/lisp/use-package/use-package-tests.el`
- **Архитектура, data flow и перф-бюджет:** Локальное оффлайн-зеркало тестовых пакетов + `package-tests.el`/`use-package-tests.el`; атомарная установка/активация. Бюджет (`bench-gate`): активация 100 пакетов и генерация autoloads строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: сбой диска/сети или битый .el в устанавливаемом пакете -> вызываются package-install / straight-use-package; then битый каталог, сломанный autoloads или грязный load-path; invariant: неудачная установка откатывается атомарно, остальные пакеты целы.
- Bad path: встроенный и более новый внешний пакет -> выполняется package-initialize; then подхватывается устаревший встроенный пакет; invariant: приоритет load-path и package-activated-list 1:1 с оракулом.
- Bad path: bench-gate package-initialize и loaddefs-generate на 100 пакетах -> сравниваются время и RSS против GNU Emacs C; then замер >= 1,0x vs Emacs; invariant: активация и loaddefs строго < 1,0x vs GNU Emacs.
- Retro: RETRO-12 после пары 25–26: аудит ABI-модулей и пакетной экосистемы, профиль активации 100 пакетов vs C.
- Happy path: `package.el`, `use-package` и `straight.el` работают с внешними пакетами без правок быстрее GNU Emacs.

## Exit gate

G26: `package`/`use-package`/`straight` тесты зелёные, `bench-gate` < 1,0x vs Emacs, RETRO-12 (25–26).

## Verification evidence

- pending
