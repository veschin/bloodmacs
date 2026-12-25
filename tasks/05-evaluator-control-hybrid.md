---
id: "05"
title: "Гибридный zero-alloc вычислитель, `lex_stack`/`specpdl` и единый `HandlerStack`"
priority: "P0"
status: done
depends_on: ["G04"]
gate_out: "G05"
tz: ["FR-01", "NFR-01", "NFR-03", "NFR-04", "NFR-05", "NFR-09", "NFR-10"]
scenarios: ["scenarios/05-evaluator-control-hybrid.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["runtime/eval.blood", "runtime/specpdl.blood", "runtime/control.blood", "tests/runtime-eval"]
---

## Outcome

Сверхбыстрый вычислитель с **общей для `eval` и будущей Bytecode VM (`09`)** моделью `Vm`/`lex_stack`/`specpdl`/`HandlerStack`: быстрая нативная рекурсия до глубины `256` (0 аллокаций на куче, 0 `env.clone()`, 0 `Vec<Value>` на аргументы!), автоматический spill на heap frame-stack при глубине `> 256` (выдерживает 100k при стеке 8 МБ), диспетчеризация спецформ по константному `SymId`, битовая проверка `SYM_SPECIAL`, `@derive(Copy)` ошибки `Control` на `SymId(u32)` + `Value(u64)`.

## Architecture & Budgets

- **Stage:** P0.A
- **C/Elisp источники оракула:** `emacs/src/eval.c; emacs/src/lisp.h; emacs/src/data.c; emacs/src/keyboard.c (QUIT)`
- **Эталонные ERT-тесты:** `emacs/test/src/eval-tests.el; emacs/test/src/data-tests.el; emacs/test/src/emacs-tests.el`
- **Архитектура, data flow и перф-бюджет:** Почему это бьёт C (`eval.c`): до глубины 256 работает плоский рекурсивный fast-path с `arg_stack: Vec<u64>`, `lex_stack: Vec<LexSlot>` (save/restore одним `u32` индексом!) и `HandlerStack` (`struct Handler`, 16 Б) — **0 heap-аллокаций** на `let+*`, `catch/throw` и `condition-case`! Глубже 256 — итеративный spill-стек. Общий `HandlerStack`/`specpdl` переиспользуется в `09` без дублирования движков. Пороги `bench-gate`: `let+*` `< 259 нс` (цель ~50–100 нс, `@budget(max_heap_allocs: 0)`), `defun+call` `< 4714 нс`, `condition-case` `< 417 нс`, `catch+unwind` `< 366 нс`, RSS `< 16 МиБ`.

## Subtasks

- Bad path: ошибки void-function/void-variable/wrong-type-argument, throw и quit внутри let + unwind-protect -> управление разворачивается через condition-case и catch; then глубина стеков не восстановлена или unwind-protect выполнен != 1 раз; invariant: specpdl, lex_stack и HandlerStack восстановлены 1:1 с оракулом, cleanup ровно 1 раз.
- Bad path: замыкание внутри let над обычной и special-переменной с setq -> замыкание вызывается после выхода из let и при динамическом пересвязывании; then захвачена special или потеряна разделяемая лексическая мутация; invariant: special динамическая, лексическая разделяется мутабельно 1:1 с Emacs 32.
- Bad path: рекурсия глубины 255, 256, 257, 10000 и превышение max-lisp-eval-depth при ulimit -s 8192 -> выполняется eval с сигналами и catch через границу spill; then stack overflow, расхождение поведения на границе 256 или неверный лимит глубины; invariant: поведение на 255/256/257/10k идентично, стек 8 МБ не переполняется.
- Bad path: вызов числа, improper tail, неверная арность, quit-flag при inhibit-quit nil/t -> выполняются apply/funcall и цикл с quit-flag; then условие ошибки или обработка QUIT расходится с оракулом; invariant: invalid-function/wrong-number-of-arguments/quit 1:1 с оракулом.
- Bad path: bench-gate на let+*, defun+call, condition-case, catch+unwind + blood profile --alloc -> сравниваются нс/оп, аллокации и RSS с GNU Emacs C; then любой замер >= 1,0x vs C или let+*/catch аллоцирует на куче; invariant: все 4 замера < 1,0x vs C (<259, <4714, <417, <366 нс), 0 allocs на let+*/catch, RSS < 16 МиБ.
- Retro: RETRO-2 после пары 04–05: полный профиль reader/printer/format/eval (`blood profile --alloc --asm`), закрытие всех находок.
- Happy path: Гибридный вычислитель и единый `HandlerStack` проходят 1:1 тесты, глубину 100k и в разы быстрее C.

## Exit gate

G05: 8 МБ стек, граница spill 256, `bench-gate` exit 0 (< 1,0x по всем 4 замерам), RETRO-2 (04–05), ревью и 2 чистых прохода.

## Verification evidence


- pending
- ulimit -s 8192 && blood check && blood lint && blood test && ./artifacts/tools/bench_gate (+ --planted-slow) && blood profile --prove --alloc --asm on main | 70/70 tests pass (incl 100k spill recursion, 0-alloc let+* & catch/unwind), 0 lint, 238 proved (100.0% loop-proved), IPC 4.07, all 20 workloads < 1.0x vs byte-compiled Emacs 32 (let+* 28ns 38%, defun+call 48ns 0%, cond-case 41ns 29%, catch+unwind 31ns 27%, eval RSS 3.1MiB < 16MiB, total RSS 23.4MiB vs 98.4MiB), planted-slow exit 2, RETRO-2 (04-05) clean, independent review ACCEPT + 2 clean passes | single-host Zen 5 x86_64 Linux, Tasks 02-05 batch runtime

