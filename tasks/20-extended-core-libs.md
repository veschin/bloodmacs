---
id: "20"
title: "Расширенные библиотеки Elisp (`cl-lib`, `seq`, `gv`, `pcase`, `eieio`, `nadvice`, `rx`)"
priority: "P1"
status: unreviewed
depends_on: ["G19"]
gate_out: "G20"
tz: ["FR-01", "NFR-01", "NFR-03", "NFR-09", "NFR-10"]
scenarios: ["scenarios/20-extended-core-libs.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["compat/core_ext", "tests/p1-ext-libs"]
---

## Outcome

100% совместимость и скорость исполнения стандартных `.el`/`.elc` библиотек экосистемы (`subr-x`, `cl-lib`, `seq`, `map`, `gv`, `pcase`, `rx`, `eieio`, `nadvice`, `records`, `byte-run`) на нашем VM/компиляторе — фундамент для пакетов и Doom Emacs.

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/lisp/emacs-lisp/cl-lib.el; seq.el; gv.el; pcase.el; eieio.el; nadvice.el; rx.el`
- **Эталонные ERT-тесты:** `emacs/test/lisp/emacs-lisp/cl-lib-tests.el; seq-tests.el; gv-tests.el; pcase-tests.el; eieio-tests.el; nadvice-tests.el; rx-tests.el`
- **Архитектура, data flow и перф-бюджет:** Никаких преждевременных ручных переписываний: запускаем и профилируем реальные `.el`/`.elc` GNU Emacs 32 на нашем быстром VM (`09`), устраняя любые несовместимости и узкие места рантайма. Бюджет (`bench-gate`): ERT `cl-lib`/`seq`/`gv`/`pcase`/`eieio`/`nadvice`/`rx` 100% зелёные и `< 1,0x` vs GNU Emacs.

## Subtasks

- Bad path: цепочка из нескольких advice на байткодной и встроенной функции -> добавляются, вызываются и снимаются advice; then неверный порядок или утечка обёртки после advice-remove; invariant: порядок, результат и снятие advice 1:1 с оракулом.
- Bad path: множественное наследование eieio, cl-defgeneric и сложные места setf -> выполняются методы и setf; then неверный метод или ошибка макроса; invariant: диспатч, наследование и setf 1:1 с GNU Emacs 32.0.50.
- Bad path: bench-gate прогона ERT cl-lib/seq/pcase/eieio/rx -> сравниваются время и RSS с оракулом; then время или память >= 1,0x vs Emacs; invariant: все ERT зелёные и строго < 1,0x vs GNU Emacs.
- Retro: RETRO-9 после пары 19–20: аудит выхода P0 и расширенных библиотек, профиль старта и ERT vs C.
- Happy path: Расширенные библиотеки Elisp проходят ERT 1:1 и быстрее GNU Emacs.

## Exit gate

G20: ERT `cl-lib/seq/gv/pcase/eieio/nadvice/rx` 100% зелёные, `bench-gate` < 1,0x vs Emacs, RETRO-9 (19–20).

## Verification evidence


- **Tests:** `245/245` workspace tests PASS (`14/14` `p1_ext_libs_tests` live differential oracle checks against frozen `artifacts/oracle/install/bin/emacs` 32.0.50 covering `cl-lib`, `seq`, `map`, `gv`, `pcase`, `eieio`, `nadvice`, `rx`, `subr-x`, unmodified `emacs/lisp/emacs-lisp/range.el` `.elc` load, and full C1/C2/M2/M3 audit regressions), `0` lint findings.
- **Honest NFR-03 `bench-gate` (56/56 PASS, `--planted-slow` exit `2`, `leaked_tmp=0`):**
  - `p1_ext_libs_suite` (identical byte-compiled `.elc` exercising `cl-defstruct`, `defclass`/`cl-defgeneric`/`cl-defmethod`, `cl-loop`, `cl-incf`/`setf`/`alist-get`, `pcase`, `seq-filter`/`seq-reduce`, `rx`, `advice-add`/`advice-remove`, exact checksum verified against Emacs 32): **284 us vs 318 us (89%, 1.12× faster than byte-compiled GNU Emacs 32.0.50)**.
  - Memory: `eval_rss_kib = 4,404 KiB` (`< 16,384 KiB`), `post_gc_rss_kib = 46,488 KiB` vs `116,208 KiB` Emacs C (`2.5×` lower).
- **RETRO-9 (pair 19–20) profiling & skills update:**
  - `blood profile bench_gate.main --prove`: `578 proved, 71 checked (95.1% loop-proved)`.
  - `blood profile bench_gate.main --alloc --runs 1 --warmup 0`: `ipc 4.77` (`COMPUTE_BOUND`), `copy=0` across all 15 static alloc sites (zero hidden non-`Copy` struct clones).
  - Updated `.agents/skills/emacs-parity/SKILL.md` (§14) and `AGENTS.md` (fine-grained `bc_watched_vl`/`bc_watched_str` watch bitsets, `non_local` hoist, `@inline(never) exec_pure_op`).
- **Independent Adversarial Audit:** `VERDICT: ACCEPT` (`c137c188`, 0 Critical / 0 Major / 0 Minor remaining after fixing C1, C2, M1–M3, Minors 1–5 and re-audit items).
- **Clean verification passes:** 2 consecutive clean passes (`blood check`, `0` lint, `cli.main` build, `245/245` tests, `56/56` `bench_gate` PASS, `--planted-slow` exit `2`, `leaked_tmp=0`).
- blood check && blood test && ./artifacts/tools/bench_gate | 245/245 tests PASS, 0 lint, 56/56 bench_gate PASS (p1_ext_libs_suite 281us vs 312us, 90%), planted_rc=2, leaked_tmp=0, RETRO-9 ipc=4.77 | Linux x86-64

