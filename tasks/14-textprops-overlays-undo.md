---
id: "14"
title: "Text properties (interval tree), overlays (`itree`), narrowing, locals и undo"
priority: "P0"
status: pending
depends_on: ["G13"]
gate_out: "G14"
tz: ["FR-03", "NFR-01", "NFR-03", "NFR-04", "NFR-05", "NFR-09", "NFR-10"]
scenarios: ["scenarios/14-textprops-overlays-undo.feature"]
contracts: ["docs/contracts/text-buffer.md", "docs/contracts/perf.md"]
files: ["editor/intervals.blood", "editor/overlay.blood", "editor/undo.blood", "tests/editor-textprops"]
---

## Outcome

Сбалансированное interval tree для text properties (`put-text-property`, `get-text-property`, `next-single-property-change`, `propertize`, `front-sticky`/`rear-nonsticky`), overlays на интервальном дереве O(log N + k), `narrow-to-region`/`widen`/`save-restriction`, `make-local-variable`/`setq-local` и `buffer-undo-list` с `undo-boundary` и лимитами.

## Architecture & Budgets

- **Stage:** P0.C
- **C/Elisp источники оракула:** `emacs/src/intervals.c; emacs/src/textprop.c; emacs/src/itree.c; emacs/src/undo.c; emacs/src/buffer.c`
- **Эталонные ERT-тесты:** `emacs/test/src/textprop-tests.el; emacs/test/src/undo-tests.el; emacs/test/src/itree-tests.el`
- **Архитектура, data flow и перф-бюджет:** Interval tree и `itree` на плотных индексных пулах `Vec<Node>` (без pointer-chasing); усечка undo по `undo-limit`/`undo-strong-limit`. Бюджет (`bench-gate`): 100k `put-text-property`, `overlays-in` на 50k overlays и 100k `undo` строго `< 1,0x` vs GNU Emacs C.

## Subtasks

- Bad path: свойства с front-sticky/rear-nonsticky при частых правках -> выполняются insert, delete-region, buffer-substring; then интервалы перекрываются, имеют дыры или теряют свойства; invariant: дерево интервалов сбалансировано, покрывает [1..Z] без дыр 1:1 с оракулом.
- Bad path: 50000 overlays + narrow-to-region/save-restriction + правки и signal -> вызываются overlays-in, overlays-at, widen, правка вне narrowing; then O(N) просадка, args-out-of-range нарушен или narrowing не откатился; invariant: поиск overlays O(log N + k), narrowing и save-restriction 1:1 с оракулом.
- Bad path: серия правок с undo-boundary, маркерами, text-properties и усечением -> выполняются primitive-undo и повторные правки; then текст после undo не равен исходному или undo зацикливается; invariant: буфер и маркеры 1:1 с оракулом, память в пределах undo-strong-limit.
- Bad path: bench-gate на 100k textprop, 50k overlays-in, 100k undo -> сравниваются время и RSS против GNU Emacs C; then любой замер >= 1,0x vs C; invariant: все операции строго < 1,0x vs C.
- Retro: RETRO-6 после пары 12–14: аудит компилятора (MVP-2) и текстового ядра (buffer+intervals+overlays+undo), профили 1M строк vs C.
- Happy path: Text properties, overlays, narrowing, locals и undo проходят ERT и быстрее C.

## Exit gate

G14: `textprop`/`undo`/`itree` ERT зелёные, `bench-gate` < 1,0x vs C, RETRO-6 (12–14), ревью и 2 чистых прохода.

## Verification evidence

- pending
