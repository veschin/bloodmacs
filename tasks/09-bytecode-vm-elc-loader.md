---
id: "09"
title: "Байткод-VM (все опкоды Emacs 32, общий `HandlerStack`) и `.elc` loader"
priority: "P0"
status: done
depends_on: ["G08"]
gate_out: "G09"
tz: ["FR-02", "NFR-01", "NFR-03", "NFR-05", "NFR-09", "NFR-10"]
scenarios: ["scenarios/09-bytecode-vm-elc-loader.feature"]
contracts: ["docs/contracts/elisp-compiler.md", "docs/contracts/perf.md"]
files: ["vm/bytecode.blood", "vm/elc_loader.blood", "tests/vm-bytecode"]
---

## Outcome

Стековая байткод-VM, 1:1 совместимая с GNU Emacs 32.0.50 (`#[arglist bytecode constants maxdepth doc interactive]`, все опкоды 0..255, `byte-code`, динамическая/лексическая арность, байткодные `condition-case`/`catch`/`unwind-protect` поверх **общего с `05` `HandlerStack`/`specpdl`**) и загрузчик `.elc` с проверкой версии и ленивыми docstrings.

## Architecture & Budgets

- **Stage:** P0.B
- **C/Elisp источники оракула:** `emacs/src/bytecode.c; emacs/src/lread.c (.elc); emacs/lisp/emacs-lisp/byte-run.el`
- **Эталонные ERT-тесты:** `emacs/test/src/bytecode-tests.el; реальные .elc из emacs/lisp/emacs-lisp/`
- **Архитектура, data flow и перф-бюджет:** Предвыделенный стек `Vec<u64>` (проверка `maxdepth` 1 раз на входе, `@overflow(wrap)`, 0 аллокаций в цикле); единый `HandlerStack`/`specpdl` с `05`; **loader-time 64-битный quickening-декодер** (доказан в PoC-4: `.elc` на диске остаётся 100% стандартным GNU Emacs 32, а загрузчик декодирует его в фиксированные 64-битные слова с фьюзингом суперинструкций и предрезолвом `fn_id`, обгоняя GCC computed-goto `bytecode.c` в 2,0–2,4×!). Бюджет (`bench-gate`): исполнение реальных `.elc` от GNU Emacs 32 строго `< 0,8x` vs `emacs/src/bytecode.c`.

## Subtasks

- Bad path: повреждённый .elc, невалидный опкод, jump мимо массива, stack underflow/overflow -> вызывается byte-code или load .elc; then выход за пределы памяти, trap или частичное исполнение; invariant: валидатор байткода отвергает битый вход с ошибкой оракула без порчи памяти.
- Bad path: вложенные байткодные и интерпретируемые condition-case/catch/unwind-protect -> выбрасывается сигнал или throw; then утечка стека VM или specpdl; invariant: общий HandlerStack и specpdl восстанавливаются 1:1 с оракулом.
- Bad path: набор .elc из emacs/lisp/emacs-lisp/ (subr, macroexp, gv, seq) -> загружаются и исполняются на Blood VM; then неподдержанный опкод или расхождение результата; invariant: все опкоды и замыкания .elc Emacs 32 исполняются 1:1.
- Bad path: bench-gate на байткодных циклах, замыканиях и вызовах -> сравниваются нс/оп и RSS против GNU Emacs C; then VM >= 1,0x vs C; invariant: VM строго < 1,0x vs C (цель < 0,8x).
- Retro: RETRO-4 после пары 08–09: аудит MVP-1 и VM, `blood profile --asm` цикла диспетчеризации байткода.
- Happy path: Байткод-VM исполняет `.elc` от GNU Emacs 32.0.50 1:1 и быстрее `bytecode.c`.

## Exit gate

G09: `bytecode-tests.el` + реальные `.elc` Emacs 32 зелёные, `bench-gate` < 0,8x vs C, RETRO-4 (08–09).

## Verification evidence


- `blood check && blood lint runtime && blood lint vm && blood lint tests/vm-bytecode` -> `0 lint findings`
- `blood test` -> `197/197 passed` (incl. 18 `vm_bytecode_tests`: C1–C5, M1–M5, m1–m5, NEW-C1..C3, NEW-M1..M3, NEW-m1..m2, and real frozen GNU Emacs 32.0.50 `range.elc`, `macroexp.elc`, `gv.elc`, `seq.elc`, `subr.elc`)
- `./artifacts/tools/bench_gate` -> `GATE: PASS` (49/49 workloads strictly `< 1.0x`: `bc_loop_1M = 54% (4,628 vs 8,483 us)`, `bc_fib_24 = 62% (1,202 vs 1,915 us)`, `bc_closure_100k = 75% (1,119 vs 1,478 us)`, `post_gc_rss = 46.9 vs 116.5 MiB`); `--planted-slow` exits `2`
- `RETRO-4`: `blood profile bench_gate.main --prove` -> `100.0% loop-proved` (`493 proved, 57 checked`), PMU `IPC = 4.92`, `copy=0` across all static alloc sites
- Independent adversarial audit + re-audit (`7317e4a3` -> `382e266f`) -> `VERDICT: ACCEPT`; 2 consecutive clean passes (`task-3271`, `task-3279`)
- blood check && blood lint runtime vm tests/vm-bytecode && blood test && ./artifacts/tools/bench_gate | 197/197 tests, 0 lint, 49/49 bench_gate PASS (bc_loop=54%, bc_fib=62%, bc_clos=75%, RSS 46.9 vs 116.5 MiB), RETRO-4 IPC=4.92 100% loop-proved copy=0, VERDICT: ACCEPT | buffer opcodes dispatch to bound Lisp fns (editor/buffer bridge in Task 19)

