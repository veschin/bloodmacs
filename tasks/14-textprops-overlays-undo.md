---
id: "14"
title: "Text properties (interval tree), overlays (`itree`), narrowing, locals и undo"
priority: "P0"
status: unreviewed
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


- `Evidence: ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood check && blood lint editor/{buffer,intervals,overlay,undo}.blood tests/editor-textprops/ scripts/bench_gate/ && blood test | ok: check, 0 lint findings, 110/110 PASS (13 Task 14 tests incl. live GNU Emacs 32.0.50 differential parity on textprops, merge_properties_sticky, overlays-in/evaporate, save-restriction, buffer-locals, undo limits) | Zen 5 Linux`
- `Evidence: BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bench_gate && ./artifacts/tools/bench_gate --planted-slow | 35/35 PASS (tprop_put_100k=25.5ms vs 44.9ms [56% / 1.8x], overlay_in_50k=1.03ms vs 1.20ms [85% / 1.2x], undo_50k_cycles=2.12ms vs 12.80ms [16% / 6.0x] on real BufferTable, post_gc_rss=46.6 MiB vs 117.2 MiB); --planted-slow exit 2 | 2 consecutive clean passes`
- `Evidence: RETRO-6 blood profile bench_gate.main --prove && --alloc --runs 1 --warmup 0 | 369 proved, 43 checked (100.0% loop-proved), IPC 4.37, copy=0 on all 15 static alloc relocs | Zen 5 Linux`
- `Evidence: Independent RDD Review (280103e0 REJECT -> 13 defects fixed -> 625d4485 REJECT -> 4 defects fixed -> 625d4485 VERDICT: ACCEPT) | 0 Critical, 0 Major, 0 Minor remaining | merged --no-ff`
- blood check && blood lint && blood test && ./artifacts/tools/bench_gate && blood profile --prove --alloc | 110/110 PASS, 0 lint, 35/35 bench_gate PASS (tprop 56%, overlay 85%, undo 16%, RSS 46.6 vs 117.2 MiB), RETRO-6 369 proved 100.0% loop-proved IPC 4.37 copy=0, Review 625d4485 ACCEPT | Zen 5 Linux, 2 clean passes

