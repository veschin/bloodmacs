---
id: "01"
title: "Оракул, TDD-корпус, стенд 1:1 и каркас сборки"
priority: "P0"
status: done
depends_on: []
gate_out: "G01"
tz: ["NFR-01", "NFR-06", "NFR-07", "NFR-08", "NFR-10"]
scenarios: ["scenarios/01-oracle-tdd.feature"]
contracts: ["docs/contracts/oracle.md", "docs/contracts/acceptance.md"]
files: ["scripts/oracle", "artifacts/baseline", "workspace.blood", "package.blood", "package.lock", "Makefile"]
---

## Outcome

Работающий стенд 1:1: собранный GNU Emacs 32.0.50 из commit 6e3df2a4b3e, замороженный emacs/test, воспроизводимый каркас Blood 0.0.22 и baseline всех метрик. Без G01 ни одна задача не начинается.

## Analysis

Источник истины: emacs/configure.ac (32.0.50), git HEAD 6e3df2a4b3e, emacs/test (709 .el, 6914 ERT, test/src), emacs/lisp/loadup.el.
Риск: несовпадение бинарника или корпуса тестов делает все дальнейшие сравнения ложными; сеть и плавающие версии запрещены.

## Subtasks

- Bad path: оракул собран не из commit 6e3df2a4b3e или версия не 32.0.50; then гейт отклоняет оракул; invariant: хэш бинарника и дерева тестов совпадает с закреплённой записью.
- Bad path: существующий файл emacs/test изменён, удалён или переформатирован; then гейт TDD-корпуса падает; invariant: правки корпуса только новыми файлами вне замороженного дерева.
- Bad path: сборка или тест требует скачивания из сети; then сборка падает до создания артефактов; invariant: используются только локальные зависимости и Blood 0.0.22.
- Bad path: две сборки из одного входа дают разные хэши; then гейт воспроизводимости падает; invariant: битовая воспроизводимость артефактов.
- Bad path: baseline оракула пуст или потерян golden-вывод; then задачи P0 не открываются; invariant: все задачи P0..P3 ссылаются на один зафиксированный стенд.
- Bad path: runner возвращает 0 при падении/пропуске теста; then гейт валидации тестов падает; invariant: код возврата и число ERT/assert совпадают с сырым прогоном.
- Happy path: оракул и корпус заморожены, baseline записан, каркас blood build/test работает офлайн.
- Implementation: workspace/package Blood 0.0.22, lock-файл, скрипты oracle/baseline, хэши и golden-выборки; никаких модификаций emacs/.

## Exit gate

G01: стенд воспроизводим, все хэши и baseline записаны, проверка `validate` и пробный ERT-прогон зелёные, артефакты подписаны в ledger.

## Verification evidence


- make check && make test && make g01 | 47/47 Blood tests passed; g01 rc 0: verify ok 32.0.50 commit 6e3df2a4b3e9156cd738b64e08fc28116071f42c oracle sha256 69ebac7f651ad6a531c0cdb5b4fd8245b9849fd18aef2f0cb4205c0994e1d171 corpus 382c75548b6250c3d738e8de253ec046c7fde8afc71daf4174b49ce89c0dfba3 1562 files; ERT smoke ran 27 expected 27 unexpected 0; tool and repro-a repro-b offline all sha256 3da3a791b75db25d97486e784d62254c5c2b9212bfa3049e46e7695f115802c9; baseline byte-stable | 8GB host single thread, g01 about 27s, offline unshare -rn no network, emacs git status clean and emacs/test frozen

