---
id: "22"
title: "Полные кодировки, Unicode (`bidi`/normalization/categories), CCL и локали"
priority: "P1"
status: unreviewed
depends_on: ["G20"]
gate_out: "G22"
tz: ["FR-03", "FR-05", "NFR-01", "NFR-03", "NFR-04", "NFR-09", "NFR-10"]
scenarios: ["scenarios/22-codings-unicode-ccl-locales.feature"]
contracts: ["docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["text/coding_full.blood", "text/unicode_props.blood", "text/ccl.blood", "text/bidi.blood", "tests/text-coding"]
---

## Outcome

Полная система кодировок GNU Emacs (UTF-8/16/32, ISO-2022, KOI8/CP1251/Shift-JIS/GBK/EUC, автодетект, `encode/decode-coding-string`), CCL-интерпретатор, свойства Unicode (категории, canonical/case/bidi, `ucs-normalize-*`, `bidi.c`) и локали.

## Architecture & Budgets

- **Stage:** P1
- **C/Elisp источники оракула:** `emacs/src/coding.c; emacs/src/ccl.c; emacs/src/charset.c; emacs/src/bidi.c; emacs/src/character.c`
- **Эталонные ERT-тесты:** `emacs/test/src/coding-tests.el; emacs/test/src/charset-tests.el; emacs/test/src/bidi-tests.el`
- **Архитектура, data flow и перф-бюджет:** Двухступенчатые плоские таблицы свойств Unicode (O(1) lookup, компактный бинарь); потоковые кодеки `[u8] -> Bytes`. Бюджет (`bench-gate`): encode/decode 50МБ и bidi-проход строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: невалидный UTF-8 и смешанные кодировки -> выполняется decode-coding-string -> encode-coding-string; then байты заменены на ?/U+FFFD; invariant: раундтрип raw-байтов и приоритет кодировок 1:1 с GNU Emacs 32.
- Bad path: некорректный или зацикленный CCL-байткод -> выполняется ccl-execute; then порча памяти или зависание; invariant: валидация и ошибки CCL 1:1 с оракулом.
- Bad path: строки RTL/LTR с вложенными изолятами и combining -> выполняются bidi и ucs-normalize; then порядок отображения или нормализация отличается; invariant: результат 1:1 с bidi-tests.el и оракулом.
- Bad path: bench-gate на 50МБ encode/decode и bidi -> сравнивается время с GNU Emacs C; then любой замер >= 1,0x vs C; invariant: кодеки и bidi строго < 1,0x vs C.
- Retro: RETRO-10 после пары 21–22: аудит процессов/сети/кодировок, профиль pipe/PTY и кодеков против C.
- Happy path: Полные кодировки, Unicode, CCL и bidi проходят ERT 1:1 и быстрее C.

## Exit gate

G22: `coding`/`charset`/`bidi` ERT зелёные, `bench-gate` < 1,0x vs C, RETRO-10 (21–22).

## Verification evidence


- Independent read-only audit (`3d833c92`): `VERDICT: ACCEPT` (0 Critical, 0 Major, 0 Minor; all 22 pre-audit defects fixed, full `.rodata` JISX0208/GBK/UnicodeData tables, live differential parity verified against GNU Emacs 32.0.50 oracle).
- Tests & lint: `blood check`, `0 lint findings` (`text`, `tests/text-coding`), `blood test tests/text-coding` (`6/6` passed) + full workspace `blood test` (`285/285` passed), 2 consecutive clean passes.
- NFR-03 `bench_gate` (66/66 workloads PASS, `--planted-slow` exit 2, `leaked_tmp=0`):
  - `coding_50mb_utf8`: `20,277 us` vs GNU Emacs 32 `258,817 us` (`7%`, **12.8× faster than C**).
  - `coding_bidi_pass`: `1,763 us` vs GNU Emacs 32 `1,837 us` (`95%`, **1.04× faster than C**, doing full UAX #9 + L2 + L4 visual reorder & mirroring).
- RETRO-10 (pair 21–22): `blood profile bench_gate.main --prove` (`721 proved`, `86.5%`) + `--alloc --runs 1 --warmup 0` (`IPC 4.40`, `COMPUTE_BOUND`, `copy=0` on all 15 static alloc sites); `.agents/skills/emacs-parity/SKILL.md` §16 updated.
- blood check && blood lint && blood test && bench_gate | 285/285 tests, 0 lint, 66/66 bench PASS (coding 7%, bidi 95%), RETRO-10 IPC 4.40 | Linux x86-64 single-thread nice -n 19

