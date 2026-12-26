---
id: "17"
title: "Командный цикл, keymaps, `interactive`, минибуфер и completion"
priority: "P0"
status: unreviewed
depends_on: ["G15", "G16"]
gate_out: "G17"
tz: ["FR-06", "NFR-01", "NFR-03", "NFR-04", "NFR-10"]
scenarios: ["scenarios/17-command-loop-keymaps-minibuffer.feature"]
contracts: ["docs/contracts/display.md", "docs/contracts/elisp-runtime.md", "docs/contracts/perf.md"]
files: ["ui/keymap.blood", "ui/keyboard.blood", "ui/minibuf.blood", "tests/ui-command-loop"]
---

## Outcome

Интерактивный командный цикл (`command-loop`, `read-key-sequence`, `call-interactively`, `interactive`, `prefix-arg`, `pre/post-command-hook`, `command-remapping`), иерархия keymaps (sparse/full/parent/minor/overriding/text-property), рекурсивный минибуфер (`read-from-minibuffer`, `completing-read`, `try-completion`, `all-completions`, history) и kbd-макросы.

## Architecture & Budgets

- **Stage:** P0.C
- **C/Elisp источники оракула:** `emacs/src/keyboard.c; emacs/src/keymap.c; emacs/src/callint.c; emacs/src/minibuf.c`
- **Эталонные ERT-тесты:** `emacs/test/src/keymap-tests.el; emacs/test/src/minibuf-tests.el; emacs/test/src/keyboard-tests.el`
- **Архитектура, data flow и перф-бюджет:** Плоская ASCII-таблица клавиш + компактный map для модификаторов; детерминированные скриптованные потоки событий для тестов. Бюджет (`bench-gate`): `lookup-key` 100k, `all-completions` 20k и latency команды строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: keymap с циклом в set-keymap-parent и перекрывающиеся local/minor/overriding карты -> вызывается lookup-key / key-binding; then зависание или неверный приоритет; invariant: цикл детектируется с ошибкой оракула, приоритет 1:1 с GNU Emacs 32.
- Bad path: исключение в хуке, отмена C-g внутри рекурсивного completing-read -> командный цикл обрабатывает событие; then минибуфер зависает, recursion-depth не сброшен или редактор падает; invariant: командный цикл восстанавливается, minibuffer-depth и хуки 1:1 с оракулом.
- Bad path: команды с interactive "p"/"P"/"r"/"s"/"f"/"b" и выражениями -> вызывается call-interactively; then неверные аргументы или порча current-prefix-arg; invariant: аргументы и prefix-arg 1:1 с оракулом.
- Bad path: bench-gate на lookup-key 100k и all-completions 20k -> сравнивается время с GNU Emacs C; then любой замер >= 1,0x vs C; invariant: lookup-key и completion строго < 1,0x vs C.
- Happy path: Командный цикл, keymaps и минибуфер проходят ERT 1:1 и быстрее C.

## Exit gate

G17: `keymap`/`minibuf`/`keyboard` ERT + скриптованные интерактивные тесты зелёные, `bench-gate` < 1,0x vs C.

## Verification evidence


- `blood check && blood lint tests/ui-input && blood test` -> `ok: check`, `0 lint findings` across `ui/{keymap,keyboard,minibuf}` and `tests/ui-input`, `164/164 PASS` (27 Task 17 tests incl. live GNU Emacs 32.0.50 differential oracle parity for keymap cycles/inheritance/`BINDING_NIL` vs `remove_key`/prefix merging/`overriding-local-map` vs `overriding-terminal-local-map`, `safe_run_hooks` error removal, `command_loop_step`, `call_interactively` `"p"/"P"/"r"/"R"/"s"/"f"/"b"` + expression specs, `ESC -> Meta` at arbitrary depth, Unicode `try-completion`/`all-completions`/`test-completion`, empty `RET`, and recursive minibuffer `C-g` recovery).
- `./artifacts/tools/bench_gate` -> `GATE: PASS` (`43/43` workloads strictly `< 1.0x` vs byte-compiled GNU Emacs 32.0.50): `lookup_key_100k = 540 us vs 6,843 us (7%, 12.7x)`, `all_completions_20k = 401 us vs 2,484 us (16%, 6.2x, 20k >30B heap command names)`, `post_gc_rss = 46.9 vs 118.0 MiB`; `--planted-slow` exits `2`.
- Independent adversarial RDD review (`29bc2619`): 4 Critical + 6 Major + 5 Minor defects fixed and re-audited -> `VERDICT: ACCEPT`; 2 consecutive clean passes verified; `.agents/skills/emacs-parity/SKILL.md` Section 8 updated.
- blood check && blood lint tests/ui-input && blood test && ./artifacts/tools/bench_gate | 164/164 PASS, 0 lint, 43/43 bench_gate PASS (lookup_key_100k 7%, all_completions_20k 16%, RSS 46.9 vs 115.5 MiB) | P0.C command loop, keymaps, interactive & minibuffer complete

