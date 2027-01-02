# Wave W2 Phase 0 — Stage 5 Atomic Task Decomposition Plan (Strictly Derived From Stage 4 Winner `O2_typed_bop1_eln_dual_driver`)

## 1. Stage 4 Empirical Selection Summary (`W2_p0_stage4_poc_selection.yaml`)
Sequential Blood 0.0.22 (`nice -n 19`, `BLOOD_JOBS=1`) + real GNU Emacs 32.0.50 (`.elc`/`.eln`) evaluation across immutable repo corpora (`emacs/src/xdisp.c`, `emacs/lisp/subr.el`, `emacs/lisp/emacs-lisp/seq.el`, all 128 raw bytes `0x80..0xFF`) and `9` compiled Blood 0.0.22 workspaces (`ref_good_module` + `8` planted-bad PoCs):

| Oracle Architecture | Qualified | `ref_good` | Planted-Bad Caught | Ingest (`25k` ops) | Run-to-Run CV | OFF Overhead | `ref_good` vs Emacs 32 | Key Finding |
|---|---|---|---:|---:|---:|---:|---:|---|
| **`O2_typed_bop1_eln_dual_driver`** | **PASS (#1 Winner)** | **PASS** | **8 / 8** | **`0.134 ms` (`0.107%`)** | **`0.597%`** | **`-1.98%`** | **`0.760x`** | **16.5x lower ingestion than `O1`, lowest jitter, zero JSON raw-byte escaping** |
| `O1_json_cursor_frozen_elc` | PASS (#2) | PASS | 8 / 8 | `2.219 ms` (`1.767%`) | `0.887%` | `-0.07%` | `0.758x` | 16.5x heavier ingestion; requires hex-encoding raw `0x80..0xFF` bytes |
| `O3_live_diff_daemon_external_clock` | FAIL (DQ) | **FAIL** | 8 / 8 | `0.170 ms` (`0.133%`) | `0.750%` | **`+1.80%`** | `0.765x` | Pure external `os.wait4` spawn jitter caused false-FAIL on honest `ref_good` (`+1.80% > 1.0%`) |

Key engineering refinements proved during Stage 4 execution and folded directly into Stage 6:
1. **Boundary Operation Coverage:** Calibration Run #1 caught that pure random positions missed `m.pos == point` marker insertion-type bugs; adding explicit boundary ops (`OP_INSERT_AT_MARKER`) closed the blind spot (`6/8 -> 8/8`).
2. **Interleaved `(raw, off, on)` Rounds:** Stage 4's non-interleaved 3-run blocks showed `~1-2%` CPU TurboBoost drift between sequential blocks (`bad_mod_04`/`bad_mod_08`); production `module_gates.py` runs `5` interleaved `(raw, off, on)` cycles per fixture (`META-W2-06`).
3. **Whole-Class `caps: []` Fix:** Back-port Stage 4's positive deny-by-default `caps: []` / `ffi: .Some` / `std.perf` validator into `scripts/bakeoff/glue_gates.py` as well as `scripts/bakeoff/module_gates.py`.

## 2. Sliced Atomic Tasks for W2-P0 Stages 6–8 (`Tasks 40..45`)
1. **`40` (Stage 6a — Impl, `G39 -> G40`):** Production `scripts/bakeoff/module_gates.py` + `judge.py` `--domain <module>` / `--planted-bad-module` (`8/8` calibrated Blood 0.0.22 PoCs) + whole-class deny-by-default `caps: []` hardening in `glue_gates.py`.
2. **`41` (Stage 6b — Impl, `G39 -> G41`):** Isolated out-of-tree read-only GNU Emacs 32.0.50 PGTK oracle (`artifacts/oracle/install-pgtk/`, NO AOT) + fail-closed sanitized Xvfb offscreen Cairo probe (`run_pgtk_xvfb_suite.py`) + `textconv.c` X11/Android reclassification (`84/84` true default PGTK DEFUNs).
3. **`42` (Stage 6c — Impl, `G41 -> G42`):** Append-only `global_split_lock.json`, 6 paired Open + 6 paired Holdout gap/negative scenarios (`P1..P6` closing all `5` zero-negative / `8` Open-neg / `8` Holdout-neg modules), and winning `O2` executable real-Emacs-32 module pack extractor (`extract_module_packs.py` + `e2e_fixtures/module_manifest.json` covering all `14/14` modules).
4. **`43` (Stage 6d — RETRO Gate, `G40, G42 -> G43`):** Blocking `RETRO-W2-P0-S6` verifying full live wiring + `NEON_PACK_BRIEF_CONTRACT.v1` (`docs/contracts/neon-pack-brief.md`) + calibrated anti-bias brief linter (`lint_neon_brief.py --planted-bad`) + topological `L0->L6` `W2_HANDOFF_CONTEXT.md` sync.
5. **`44` (Stage 7 — Independent Fresh-Neon Adversarial Review, `G43 -> G44`):** Independent 6-point Zero-Trust review, whole-class sweep, zero production edits, English-only check, and `AGENTS.md §0.2` postmortem update.
6. **`45` (Stage 8 — `WAVE-EXIT W2-P0`, `G44 -> G45`):** Final acceptance sign-off (`W2_p0_oracle_signoff.yaml`), `00_index.md` + `card.json` sync, and unlocking `Task 10` (`W2-SLICE`) for Wave 1 (`L0 Core_Values_GC`) competing Neon battles.
