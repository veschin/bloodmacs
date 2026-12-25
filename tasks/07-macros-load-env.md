---
id: "07"
title: "Макросы, backquote, `macroexp`, `load`/`require`/`autoload` и `load-history`"
priority: "P0"
status: done
depends_on: ["G06"]
gate_out: "G07"
tz: ["FR-01", "FR-08", "NFR-01", "NFR-03", "NFR-04", "NFR-09", "NFR-10"]
scenarios: ["scenarios/07-macros-load-env.feature"]
contracts: ["docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["runtime/macro.blood", "runtime/load.blood", "tests/runtime-load"]
---

## Outcome

Подсистема макросов (`defmacro`, `macroexpand`, `macroexpand-1`, `macroexpand-all`, backquote, `eval-when-compile`, `declare`) и загрузчик (`load`, `load-file`, `require`, `provide`, `autoload`, `load-path`, `load-suffixes`, `load-prefer-newer`, `load-history`, `eval-after-load`) через `std.sys.Fs`.

## Architecture & Budgets

- **Stage:** P0.A
- **C/Elisp источники оракула:** `emacs/src/lread.c; emacs/src/eval.c; emacs/lisp/emacs-lisp/macroexp.el; emacs/lisp/emacs-lisp/backquote.el`
- **Эталонные ERT-тесты:** `emacs/test/src/lread-tests.el; emacs/test/lisp/emacs-lisp/macroexp-tests.el; emacs/test/lisp/emacs-lisp/backquote-tests.el`
- **Архитектура, data flow и перф-бюджет:** Проверка макроса — 1 битовая операция `SymbolCell.flags & SYM_MACRO`; `load` читает файл единым `Fs.read` и отдаёт срез `[u8]` в zero-copy reader; защита от циклического `require` и атомарный откат `features`/`load-history` при ошибке. Бюджет (`bench-gate`): `load` + `macroexpand` крупного `.el` строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: отсутствующий файл, цикл A->B->A или ошибка посередине файла -> выполняются load и require; then feature помечена загруженной или load-history повреждён; invariant: ошибка 1:1 с оракулом, полузагруженного состояния нет.
- Bad path: пара .el/.elc с разными mtime при load-prefer-newer nil/t -> вызывается load; then загружается не тот файл или нарушен порядок load-path; invariant: выбор файла и mtime-логика 1:1 с GNU Emacs 32.0.50.
- Bad path: рекурсивный defmacro и autoload на отсутствующий/битый файл -> выполняется macroexpand или вызов autoload; then зависание, stack overflow или порча autoload-определения; invariant: лимит/ошибка и сохранность autoload 1:1 с оракулом.
- Bad path: bench-gate загрузки и раскрытия макросов на реальных файлах emacs/lisp/emacs-lisp/ -> сравнивается время с GNU Emacs C; then Blood >= 1,0x vs C; invariant: load и macroexpand строго < 1,0x vs C.
- Retro: RETRO-3 после пары 06–07: профиль примитивов, `load` и `macroexpand` против C, устранение всех аллокаций.
- Happy path: Макросы, backquote, `load`/`require`/`autoload` и `load-history` совпадают с оракулом и быстрее C.

## Exit gate

G07: тесты `lread`/`macroexp`/`backquote` зелёные, `bench-gate` exit 0, RETRO-3 (06–07), ревью и 2 чистых прохода.

## Verification evidence


- `blood check && blood lint runtime/ tests/ scripts/bench_gate/` | `ok: check`, `ok: 0 lint findings` (2 consecutive clean passes) | workspace P0.A runtime + bench_gate
- `blood test` | `81/81 passed, 0 failed` (`tests/runtime-load` bad paths, parallel `cl-letf`, unique macro `SubrId`s `500..=525` & load `526..=541`, `file-missing`/`file-error`, atomic rollback + deferred `eval-after-load`, `autoload` 1:1 parity, `-*- lexical-binding -*-`, `stat` symlinks, unmodified `emacs/lisp/emacs-lisp/range.el`) | pure Elisp + Fs tests (bytecode `.elc` loader is Task 09)
- `blood build bench_gate.main --opt 3 --lto thin -o artifacts/tools/bench_gate && ./artifacts/tools/bench_gate` | `GATE: PASS` all 27/27 workloads vs byte-compiled Emacs 32.0.50: `macroexpand_all_1k = 513–517 ns/op` (`21%`, `4.6x`), `load_range_el_50 = 36 us/load` (`11%`, `8.8x`), `puthash_100k = 83–84%`, `eval_rss = 3.7 MiB`, `post_gc_rss = 28.1 MiB vs 108.0 MiB` (`3.8x`); `--planted-slow` exits `2` | Zen 5 Linux single-threaded median of 5
- `blood profile bench_gate.main --prove && blood profile bench_gate.main --alloc --runs 1 --warmup 0` | RETRO-3 (06–07): `305 proved, 35 checked (100.0% loop-proved)`, `IPC = 4.02`, static alloc relocs `copy=0` on all 15 sites | native x86-64 profile
- Independent RDD Review (`d15ed3bb`) | `VERDICT: ACCEPT` after fixing all 7 findings (5 blockers + 2 moderates) | read-only oracle-verified audit
- ulimit -s 8192 && blood check && blood lint && blood test && ./artifacts/tools/bench_gate (+ --planted-slow) + blood profile --prove/--alloc | 81/81 tests pass, 0 lint, macros/backquote/load/require/autoload 1:1 parity, 27/27 bench-gate PASS vs byte-compiled Emacs 32 (macroexpand_all 21%/4.6x, load range.el 11%/8.8x, puthash 83%, eval RSS 3.7MiB, total RSS 28.1MiB vs 108MiB), planted-slow exit 2, RETRO-3 100% loop-proved IPC 4.02 copy=0, review d15ed3bb ACCEPT + 2 clean passes | single-host Zen 5 x86_64 Linux, pure Elisp + Fs (bytecode .elc in Task 09)

