---
id: "19"
title: "Bootstrap (`loadup.el`), быстрый дамп `.bdmp`, буферные `bytecomp-tests` и выход P0 (MVP-3)"
priority: "P0"
status: unreviewed
depends_on: ["G12", "G18"]
gate_out: "G19"
tz: ["FR-01", "FR-02", "FR-03", "FR-04", "FR-05", "FR-06", "FR-07", "NFR-01", "NFR-03", "NFR-06", "NFR-07", "NFR-08", "NFR-10"]
scenarios: ["scenarios/19-bootstrap-dump-p0-exit.feature"]
contracts: ["docs/contracts/oracle.md", "docs/contracts/elisp-compiler.md", "docs/contracts/display.md", "docs/contracts/perf.md", "docs/contracts/acceptance.md"]
files: ["bootstrap/loadup.blood", "bootstrap/dump.blood", "tests/mvp3-p0-exit"]
---

## Outcome

Сквозной bootstrap (`loadup.el`), плоский бинарный дамп пулов (`bloodmacs.bdmp`, `mmap_ro_fd` + SHA-256 + проверка версии), полный прогон буферной части `bytecomp-tests.el`/`byte-opt-tests.el`, запуск `bloodmacs -nw` и **выход P0 (MVP-3)**: интерактивный TTY-редактор + полноценный компилятор Elisp строго `< 1,0x` vs GNU Emacs 32.0.50 по всем метрикам.

## Architecture & Budgets

- **Stage:** P0.C
- **C/Elisp источники оракула:** `emacs/lisp/loadup.el; emacs/lisp/startup.el; emacs/src/pdumper.c; emacs/src/emacs.c`
- **Эталонные ERT-тесты:** `emacs/test/src/pdumper-tests.el; emacs/test/lisp/startup-tests.el; emacs/test/lisp/emacs-lisp/bytecomp-tests.el; весь P0 ERT`
- **Архитектура, data flow и перф-бюджет:** Дамп сохраняет типизированные пулы (`Cons`/`Symbol`/`VecLike`/`RawBytes`/`Bytecode`) плоскими выровненными сегментами с контрольной суммой. Бюджет выхода P0 (`bench-gate`): cold TTY start `< 1,0x` vs C (цель `< 15 мс`), batch start `< 5 мс`, все 15+ замеров P0 строго `< 1,0x` vs C, RSS `<= C`.

## Subtasks

- Bad path: повреждённый или от другой сборки файл .bdmp -> запускается bloodmacs; then crash, UB или тихое чтение битой памяти; invariant: контрольная сумма и версия отклоняют битый дамп с чистой диагностикой/fallback.
- Bad path: init.el с ошибкой при -nw и --debug-init -> запускается bloodmacs; then редактор падает вместо управляемого TTY или портит файлы; invariant: ошибка репортится 1:1 с оракулом, TTY управляем.
- Bad path: полный приёмочный прогон P0 (batch + compiler + TTY editor) -> сравниваются bloodmacs и oracle emacs; then есть красный ERT или любой замер >= 1,0x vs C; invariant: P0 не закрывается до 100% зелёных ERT P0 и bench-gate exit 0.
- Happy path: **MVP-3 / Выход P0**: полноценный TTY-редактор и компилятор Elisp на Blood, строго быстрее GNU Emacs C по всем метрикам.

## Exit gate

G19: сквозной аудит P0 (MVP-1+2+3), все ERT P0 (включая `bytecomp-tests.el`) зелёные, `bench-gate` exit 0, ревью и 2 чистых прохода.

## Verification evidence


- `blood check && blood lint runtime compiler bootstrap cli tests/mvp3-p0-exit && blood test` -> `0` lint, `231/231` tests (`11/11` `mvp3_p0_exit_tests`: FIPS 180-4 SHA-256 KATs, `.bdmp` binary format + `BuildMismatch` + overlapping segments + zero-empty-slot `obarray`/`hash_table` + aliased slab + `pure_str_table` + acyclic `CharTable.parent` + atomic `CreateNew` temp cleanup, `loadup.blood` ordered bootstrap + `MAX_LOAD_DEPTH` + cycle detection, CLI `--dump-out`/`--dump-file` valid & corrupt exit 1, `--init-file`/`--debug-init`/`-q` env+stdio+TTY echo area, buffer-dependent `bytecomp` `.elc` parity `with-temp-buffer` hygiene + `with-current-buffer` + `save-excursion` + `save-restriction` + `narrow-to-region`/`widen` live-verified in GNU Emacs 32).
- `artifacts/tools/bench_gate` (55/55 PASS vs byte-compiled GNU Emacs 32.0.50, `--planted-slow` exit `2`, `leaked_tmp=0`): `bdmp_mmap_load = 218 us vs 13,678 us = 1%` (**62.7× faster**, budget `< 5 ms`), `cli_bdmp_start = 534 us vs 13,678 us = 3%` (**25.6× faster**, budget `< 5 ms`), post-GC RSS `48.4 vs 117.3 MiB`.
- Independent adversarial audit (`ae964939`, initial REJECT with 1 Critical + 4 Major + 3 Minor -> all fixed -> Re-Audit **`VERDICT: ACCEPT`**) + 2 consecutive clean passes.
- **P0 Exit / MVP-3 complete** (`01–19` all closed & merged in `main`); next phase is P1 (`20–29`).
- blood test && ./artifacts/tools/bench_gate | 231/231 tests (11/11 mvp3_p0_exit_tests), 0 lint, 55/55 bench_gate PASS (bdmp_mmap_load=209us 1%, cli_bdmp_start=542us 3%, RSS 48.7 vs 116.8 MiB, planted_rc=2, leaked_tmp=0), audit ae964939 ACCEPT | 100% P0 (01..19, MVP-1+2+3) closed; P1 ecosystem follows in Tasks 20..29

