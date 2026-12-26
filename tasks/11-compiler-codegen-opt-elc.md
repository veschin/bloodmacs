---
id: "11"
title: "Кодогенерация байткода, оптимизатор (`byte-opt`) и атомарный `.elc` эмиттер"
priority: "P0"
status: done
depends_on: ["G10"]
gate_out: "G11"
tz: ["FR-02", "NFR-01", "NFR-03", "NFR-04", "NFR-09", "NFR-10"]
scenarios: ["scenarios/11-compiler-codegen-opt-elc.feature"]
contracts: ["docs/contracts/elisp-compiler.md", "docs/contracts/perf.md"]
files: ["compiler/codegen.blood", "compiler/opt.blood", "compiler/elc_emit.blood", "tests/compiler-codegen"]
---

## Outcome

Генерация байткода Emacs 32 из IR, оптимизатор (`byte-opt`: constant folding, dead code elimination, branch/jump threading, стековый peephole, inline чистых примитивов) и атомарная запись `.elc` (`tmp + rename`, точный заголовок Emacs 32, lazy docstrings, `byte-compile`, `byte-compile-file`).

## Architecture & Budgets

- **Stage:** P0.B
- **C/Elisp источники оракула:** `emacs/lisp/emacs-lisp/bytecomp.el; emacs/lisp/emacs-lisp/byte-opt.el`
- **Эталонные ERT-тесты:** `дифф-тесты byte-opt/codegen и перекрёстная валидация сгенерированного байткода в Emacs 32`
- **Архитектура, data flow и перф-бюджет:** Линейная кодогенерация в `Bytes` + CFG/peephole по плоскому `Vec<Inst>`; точный расчёт `maxdepth` и длинных переходов (>255/>65535); атомарная запись `.elc` (при ошибке старый `.elc` не трогается, tmp удаляется). Бюджет (`bench-gate`): скорость `byte-compile-file` и исполнение сгенерированного байткода строго `< 1,0x` vs GNU Emacs 32.0.50.

## Subtasks

- Bad path: выражения с побочными эффектами, condition-case и динамическими переменными -> работает byte-opt; then изменён побочный эффект или порядок вычисления; invariant: дифф-прогон до и после оптимизации 100% идентичен оракулу.
- Bad path: крупные функции с длинными переходами и большой таблицей констант -> генерируется байткод и .elc; then jump промахивается или maxdepth занижен; invariant: .elc проходит валидатор и исполняется 1:1 в Blood и в GNU Emacs 32.
- Bad path: ошибка компиляции или read-only каталог назначения -> вызывается byte-compile-file; then остаётся обрезанный .elc или повреждён предыдущий .elc; invariant: запись атомарна: старый .elc цел, временный файл удалён.
- Bad path: bench-gate на byte-compile-file и прогоне сгенерированного байткода -> сравниваются время и размер байткода с GNU Emacs; then любой замер >= 1,0x vs Emacs; invariant: компиляция и исполнение строго < 1,0x vs GNU Emacs.
- Retro: RETRO-5 после пары 10–11: аудит компилятора (frontend+opt+codegen), профиль компиляции 50 `.el` vs Emacs.
- Happy path: Кодогенератор, `byte-opt` и `.elc` эмиттер производят совместимый и быстрый байткод Emacs 32.

## Exit gate

G11: дифф-тесты `byte-opt`/codegen + атомарность `.elc` зелёные, `bench-gate` exit 0, RETRO-5 (10–11).

## Verification evidence


- `blood check && blood lint compiler && blood lint tests/compiler && blood test` -> `0` lint, `211/211` tests (`14/14` `compiler_tests`, incl. live GNU Emacs 32.0.50 cross-execution of lexical capturing `defun`/`defmacro`, lazy docstrings `#@N`/`(#$ . OFF)` with `\x01`/`\x00`/`\x1f`, `(interactive "P")`, shared `#1=`/`#1#` constants, `#s(hash-table ...)`, `#^[...]`, long jumps >255 + 270 constants, octal escapes `\007`+'0', `byte-opt` peepholes, `MissingReturn`/`OperandOverflow`/`ArglistOverflow`).
- `artifacts/tools/bench_gate` (52/52 PASS vs byte-compiled GNU Emacs 32.0.50, `--planted-slow` exit `2`): `bytecomp_file_5k = 2,614 us vs 53,987 us = 4%` (**20.7× faster**), `bc_self_compiled = 7,248 us vs 11,308 us = 64%` (**1.56× faster**), post-GC RSS `48.8 vs 118.7 MiB`.
- `RETRO-5` (`blood profile bench_gate.main --prove --alloc`): `502 proved, 59 checked (100.0% loop-proved)`, `copy=0` across all 15 static alloc sites.
- Independent adversarial audit (`2eb6fc02`, initial REJECT with 9 findings `C1–C2`, `M3–M5`, `m6–m9` -> all fixed -> Re-Audit **`VERDICT: ACCEPT`**) + 2 consecutive clean passes.
- Limits: full batch CLI (`-f batch-byte-compile`) & multi-module bidirectional `.elc` gate over `emacs/lisp/emacs-lisp/*.el` follow in Task 12 (`G12`); buffer-dependent `bytecomp-tests.el` follows in Task 19 (`G19`).
- blood test && ./artifacts/tools/bench_gate | 211/211 tests, 0 lint, 52/52 bench_gate PASS (bytecomp_file_5k=2614us vs 53987us 4%, bc_self_compiled=7248us vs 11308us 64%, planted_rc=2), RETRO-5 100% loop-proved copy=0, audit 2eb6fc02 ACCEPT | CLI batch-byte-compile & multi-module gate in Task 12; buffer bytecomp-tests in Task 19

