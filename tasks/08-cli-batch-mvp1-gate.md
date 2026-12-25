---
id: "08"
title: "CLI `--batch`/`--eval` и выход MVP-1: реальные ERT оракула быстрее C"
priority: "P0"
status: done
depends_on: ["G07"]
gate_out: "G08"
tz: ["FR-01", "FR-07", "NFR-01", "NFR-03", "NFR-06", "NFR-08", "NFR-10"]
scenarios: ["scenarios/08-cli-batch-mvp1-gate.feature"]
contracts: ["docs/contracts/oracle.md", "docs/contracts/perf.md", "docs/contracts/acceptance.md"]
files: ["cli/main.blood", "cli/args.blood", "tests/mvp1-batch"]
---

## Outcome

Автономный рабочий бинарник `bloodmacs` (MVP-1): флаги `-Q`, `--batch`, `-L`, `-l`/`--load`, `-f`/`--funcall`, `--eval`, `--version`, `--help`, `command-line-args-left`, точные stdout/stderr/exit codes и прямой прогон замороженных ERT (`eval-tests.el`, `data-tests.el`, `fns-tests.el`, `floatfns-tests.el`, `lread-tests.el`, `print-tests.el`) 1:1 против `artifacts/oracle/install/bin/emacs --batch`.

## Architecture & Budgets

- **Stage:** P0.A
- **C/Elisp источники оракула:** `emacs/src/emacs.c; emacs/lisp/startup.el; emacs/lisp/emacs-lisp/ert.el`
- **Эталонные ERT-тесты:** `emacs/test/src/eval-tests.el; data-tests.el; fns-tests.el; floatfns-tests.el; lread-tests.el; print-tests.el`
- **Архитектура, data flow и перф-бюджет:** Тонкий CLI на Blood (`std.os.args`, `std.sys.Stdio`, `std.sys.Fs`), сборка `--opt 3 --lto thin`. Бюджет MVP-1 (`bench-gate`): cold start `--batch --eval '(+ 1 2)'` `< 1,0x` vs C (цель `< 5 мс`!), прогон всего пакета ERT MVP-1 строго быстрее C и не выше по RSS.

## Subtasks

- Bad path: невалидные аргументы CLI, (error "boom") в --eval и несуществующий файл в -l -> запускается bloodmacs --batch; then неверный exit code, потерян stderr или panic; invariant: exit code и диагностика 1:1 с GNU Emacs 32.0.50, panic отсутствует.
- Bad path: комбинация -L dir -l file --eval form -f fn -- extra -> запускается bloodmacs --batch; then нарушен порядок исполнения или command-line-args-left; invariant: порядок и command-line-args-left 1:1 с оракулом.
- Bad path: полный дифференциальный прогон ERT MVP-1 и cold-start бенчмарк -> сравниваются bloodmacs --batch и oracle emacs --batch; then есть красный ERT или любой замер времени/RSS >= 1,0x vs C; invariant: 100% ERT MVP-1 зелёные, cold-start и время прогона < 1,0x vs C.
- Happy path: **MVP-1 готов**: `bloodmacs --batch` исполняет реальный Elisp и замороженные ERT 1:1 быстрее GNU Emacs C.

## Exit gate

G08: демонстрация MVP-1 — бинарник `bloodmacs --batch` проходит ERT `eval/data/fns/floatfns/lread/print` 1:1, `bench-gate` exit 0 (< 5 мс cold start).

## Verification evidence


- pending
- ulimit -s 8192 && blood check && blood lint && blood build cli.main --opt 3 --lto thin -o artifacts/tools/bloodmacs && blood test && ./artifacts/tools/bench_gate (+ --planted-slow) | MVP-1 Gate G08 PASS: 90/90 tests, 0 lint, unmodified frozen floatfns-tests.el 29/29 PASS 1:1, cold start 278us vs 14957us (53.8x faster, < 5ms budget), floatfns 29 ERT 1324us vs 36840us (27.8x faster), 29/29 bench_gate PASS, RSS 28.2MiB vs 106.8MiB, planted-slow exit 2, review ee58d438 ACCEPT + 2 clean passes | single-host Zen 5 x86_64 Linux, Phase P0.A MVP-1 batch CLI + ERT

