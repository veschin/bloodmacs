# Bloodmacs `fLP` Empirical PoC Evidence — Registered Report Distillate

- **Artifact type:** Facts-only Registered Report distillate
- **Target path:** `docs/design/research/flp/07_flp_poc_empirical_distillate.md`
- **Source corpus:** 17 JSON evidence files under `docs/design/research/flp/evidence/` (`blood_native_scale.json` and `h01.json` through `h16.json`)
- **Language:** English only
- **Provenance tags:** `[MEASURED]`, `[OBSERVED]`, `[DERIVED]`

---

## 1. REGISTRATION

- **Question:** What exact measurements, verdicts, gate failures, negative-control outcomes, cross-engine differences, and documented limitations are recorded across the 17 empirical PoC evidence files for Bloodmacs `fLP` (Future Language Pack)?
- **Method:** Read-only extraction of values directly from all 17 JSON files listed below (`594,401` bytes total). Every numbered entry in `3. FINDINGS` carries one provenance label (`[MEASURED]`, `[OBSERVED]`, or `[DERIVED]`) and cites its exact source file path under `docs/design/research/flp/evidence/`. Derived arithmetic shows the operands inline. Recorded failures, `REFUTED` / `CONSTRAINED` / `FAIL` statuses, unexecuted negative controls, and internal script errors are retained without omission.
- **Sources (relative repository paths):**
  - `docs/design/research/flp/evidence/blood_native_scale.json` (`615` bytes)
  - `docs/design/research/flp/evidence/h01.json` (`13,622` bytes)
  - `docs/design/research/flp/evidence/h02.json` (`21,603` bytes)
  - `docs/design/research/flp/evidence/h03.json` (`46,896` bytes)
  - `docs/design/research/flp/evidence/h04.json` (`56,833` bytes)
  - `docs/design/research/flp/evidence/h05.json` (`160,506` bytes)
  - `docs/design/research/flp/evidence/h06.json` (`20,271` bytes)
  - `docs/design/research/flp/evidence/h07.json` (`94,589` bytes)
  - `docs/design/research/flp/evidence/h08.json` (`7,723` bytes)
  - `docs/design/research/flp/evidence/h09.json` (`9,759` bytes)
  - `docs/design/research/flp/evidence/h10.json` (`21,892` bytes)
  - `docs/design/research/flp/evidence/h11.json` (`34,575` bytes)
  - `docs/design/research/flp/evidence/h12.json` (`12,690` bytes)
  - `docs/design/research/flp/evidence/h13.json` (`20,210` bytes)
  - `docs/design/research/flp/evidence/h14.json` (`46,626` bytes)
  - `docs/design/research/flp/evidence/h15.json` (`6,839` bytes)
  - `docs/design/research/flp/evidence/h16.json` (`19,152` bytes)
- **Inclusion criteria:**
  - All JSON evidence files present in `docs/design/research/flp/evidence/` (`17` files).
  - Exact numeric counts, timings, memory figures, precision/recall/F1 metrics, checksum/hash checks, boolean gate flags, error messages, and recorded limitations.
  - Explicit negative-control execution flags (`enabled`, `executed`, `planted_bad`, `planted_bad_mode`).
- **Exclusion criteria:**
  - Design recommendations and architectural proposals inside source JSON prose (except verbatim status labels such as `REQUIRE_TIER2_BYTE_COMPILE_GATE` when recorded as the experiment's decision field).
  - Workstation-specific absolute directory prefixes in prose; repository-relative paths are used throughout.
  - Unmeasured claims not present in the 17 JSON files.

---

## 2. FLOW

- **Considered:** `17` JSON evidence files in `docs/design/research/flp/evidence/` (`blood_native_scale.json` plus `h01.json`–`h16.json`).
- **Screened out:** `0` files.
- **Included:** `17` files (`100%` of files in `docs/design/research/flp/evidence/`).
- **Status overview across included files** (exact fields as recorded in each JSON; `NOT SPECIFIED` means no top-level verdict/status field exists):

| File | ID | Recorded Status / Verdict | Planted Negative-Control Flag |
|---|---|---|---|
| `blood_native_scale.json` | `BLOOD_NATIVE_SCALE` | `bsqlite_ok: true`, `elc_files_fail: 0` | none recorded |
| `h01.json` | `H01` | `verdict: "REFUTED"` | `planted_bad.enabled: false` |
| `h02.json` | `H02` | `verdict: "CONSTRAINED"` | `planted_bad_mode: false`; inline traps `4/4` |
| `h03.json` | `H03` | `verdict: "PASS"` (with `ground_truth_15_macros.status: "emacs_error"`) | `planted_bad: false`; adversarial safety `passed: true` |
| `h04.json` | `H04` | `decision_recommendation.verdict: "REQUIRE_TIER2_BYTE_COMPILE_GATE"` | `planted_negative_control.pass: true` (`4/4`) |
| `h05.json` | `H05` | census / unwinding / blocking report (no top-level verdict) | `planted_bad_injected: false` |
| `h06.json` | `H06` | `corpus_all_parsed: true`, `three_way_drift_all_caught: true`, `planted_bad_all_caught: true` | `planted_bad.all_passed: true` (`10/10`) |
| `h07.json` | `H07` | synthetic `positive_passed: true` + 3 subsystem runs (no top-level verdict) | none recorded |
| `h08.json` | `H08` | `verdict.overall: "FAIL"` | `planted_bad.executed: false`, `pass_planted_bad: null` |
| `h09.json` | `H09` | `overall_status: "PASS"` (Bloodmacs `full_rollback_under_5ms_p95: false`) | `negative_control: {planted_bad: false, drift_verifier_caught: false}` |
| `h10.json` | `H10` | `passed: false`, `exit_code: 1` | `planted_bad: false` |
| `h11.json` | `H11` | `overall_status: "FAIL"` (Oracle `19/20`, Bloodmacs `17/20`) | `planted_bad_mode: false` |
| `h12.json` | `H12` | `overall_pass: true` (`mode: "normal"`) | none recorded (`mode: "normal"`) |
| `h13.json` | `H13` | `verdict: "FAIL"` (`6/9` bugs caught) | `planted_bad_mode: false`; self-compare `0` divergences |
| `h14.json` | `H14` | `status: "FAIL"`, `all_gates_passed: false` | `planted_bad: false` |
| `h15.json` | `H15` | `overall_status: "PASS"` | `planted_bad: false` (PIN violation run `FAIL` as designed) |
| `h16.json` | `H16` | `overall_passed: true` | `planted_bad_mode: false`, `planted_bad_caught: null` |

---

## 3. FINDINGS

### 3.1 Native Blood Scale Baseline (`BLOOD_NATIVE_SCALE`)

1. **[MEASURED]** Full native `.el` corpus scan in `docs/design/research/flp/evidence/blood_native_scale.json` processed `el_files: 1679`, `el_bytes: 77028565`, `el_lines: 2031398`, `el_tokens: 7539672` in `el_scan_ms: 114`, storing `el_symbols_stored: 71447` with `el_paren_errors: 234`.
2. **[MEASURED]** Native `.el` symbol extraction counts in `docs/design/research/flp/evidence/blood_native_scale.json` recorded `el_defuns: 46077`, `el_defmacros: 1475`, `el_defvars: 14670`, `el_defcustoms: 9270`, `el_hooks: 1507`, and `el_advices: 71`.
3. **[MEASURED]** Native `.elc` scan in `docs/design/research/flp/evidence/blood_native_scale.json` recorded `elc_files_ok: 1646`, `elc_files_fail: 0`, `elc_bytes: 69574103`, `elc_defs_scanned: 76885`, and `elc_scan_ms: 29`.
4. **[MEASURED]** Native SQLite (`bsqlite`) indexing in `docs/design/research/flp/evidence/blood_native_scale.json` recorded `bsqlite_ok: true`, `bsqlite_insert_ms: 192`, `bsqlite_defun_count: 46048`, `bsqlite_query_us: 3875` (`3.875` ms), and `bsqlite_inc_1file_us: 138` (`0.138` ms).
5. **[DERIVED]** `el_defuns - bsqlite_defun_count` = `46077 - 46048` = `29` defuns scanned in `.el` files but absent from `bsqlite_defun_count` (`docs/design/research/flp/evidence/blood_native_scale.json`).
6. **[MEASURED]** Memory progression in `docs/design/research/flp/evidence/blood_native_scale.json`: `rss_base_kib: 3756` (`3.67` MiB), `rss_after_el_kib: 15468` (`15.11` MiB), `hwm_after_el_kib: 15468`, `rss_final_kib: 30068` (`29.36` MiB), and `hwm_final_kib: 30068`. `[DERIVED]` MiB values computed as `KiB / 1024`.

### 3.2 `H01` — Lossless CST (`fFormat`)

7. **[OBSERVED]** `H01` recorded `verdict: "REFUTED"` (`docs/design/research/flp/evidence/h01.json`).
8. **[MEASURED]** Full corpus roundtrip in `docs/design/research/flp/evidence/h01.json` covered `total_files: 1679`, `total_bytes: 77028565`, `total_loc: 2031030` (largest file: `lisp/leim/ja-dic/ja-dic.el`, `4798739` bytes), passing `1679 / 1679` (`pass_rate: 1.0`, `failure_count: 0`, `error_files_in_corpus: 0`).
9. **[MEASURED]** Parse performance (CPython 3.14, per `limitations`) in `docs/design/research/flp/evidence/h01.json`: `total_ms: 8997.69`, `loc_per_sec: 225728.0`, `mb_per_sec: 8.16`, `peak_rss_mib: 226.08` (`rss_source: "VmHWM"`), `total_tokens: 13004064`, `unique_interned_tokens: 813566`, `intern_hits: 12081057`, `intern_misses: 813566`, `intern_skipped_large: 109441`, `sharing_ratio: 0.929`, and `total_green_nodes: 1958128`.
10. **[MEASURED]** Error recovery across `10` files and `30` injected mutations in `docs/design/research/flp/evidence/h01.json` failed the gate (`all_passed: false`, `passed_cases: 26`, `roundtrip_100pct: true`, `min_defun_survival_rate: 0.6552`). Breakdown by mutation: `stray_close_paren` `10/10` passed, `unclosed_paren` `10/10` passed, `unclosed_string` `6/10` passed (`4` failed):
    - `lisp/allout.el` (`6440` lines): `118/156` intact (`0.7564`), `error_count: 15`, `has_error_node: true`, `passed: false`.
    - `lisp/arc-mode.el` (`2551` lines): `90/97` intact (`0.9278`), `error_count: 0`, `has_error_node: false`, `passed: false`.
    - `lisp/calc/calc-ext.el` (`3434` lines): `80/114` intact (`0.7018`), `error_count: 2`, `has_error_node: true`, `passed: false`.
    - `lisp/calc/calc-lang.el` (`2517` lines): `38/58` intact (`0.6552`), `error_count: 27`, `has_error_node: true`, `passed: false`.
11. **[MEASURED]** Persistent forest edit benchmark in `docs/design/research/flp/evidence/h01.json` (`5` files, `1000` edits: `slurp: 5`, `barf: 200`, `raise: 200`, `wrap: 395`, `rename_node: 200`; `1001` retained revisions): `total_edit_ms: 1471.69` (`us_per_edit: 1471.69`), `rollback_ms: 52.98`, `rollback_byte_exact: true`, `heap_delta_kib: 69678.69`, `heap_peak_delta_kib: 70002.5`.
12. **[MEASURED]** Range formatting on `lisp/leim/ja-dic/ja-dic.el` (`148655` lines, edited range `[74327, 74329]`, `3` tokens modified) in `docs/design/research/flp/evidence/h01.json`: `changed_lines: 3`, `collateral_lines: 0`, `outside_bytes_identical: true`, `format_ms: 87.05`.
13. **[MEASURED]** Single-line `1` MiB stress test (`1048587` bytes, `53540` forms) in `docs/design/research/flp/evidence/h01.json`: `parse_errors: 0`, `parse_ms: 247.87`, `full_render_ms: 21.49`, `viewport_edit_ms: 2.503`, `viewport_render_ms: 4.942`, `viewport_bytes_rendered: 1024`, `roundtrip_ok: true`.
14. **[OBSERVED]** Negative control in `docs/design/research/flp/evidence/h01.json` was not executed: `planted_bad: {enabled: false, checked_files: 0, mismatches_caught: 0, caught: false}`.

### 3.3 `H02` — Effect Lattice & Scope Localization vs. Naive Binary Purity

15. **[OBSERVED]** `H02` recorded `verdict: "CONSTRAINED"` with `verdict_reasons: ["Precision 1.0000, recall 0.5714, obs-pure 8.03% (non-mutating 11.49%) vs naive 5.73%; unknown_dynamic ceiling 79.50%."]` (`docs/design/research/flp/evidence/h02.json`).
16. **[MEASURED]** Corpus stats in `docs/design/research/flp/evidence/h02.json`: `el_files: 1679`, `lexical_files: 1679`, `legacy_files: 0`, `total_lines: 2033182`, `defun_defsubst_count: 47293`, `declared_special_vars: 24717`, `defmacro_count: 1436`, `parse_errors: 33`. Timings: `parse: 5007.98` ms, `baseline_a: 702.47` ms, `model_b: 774.35` ms, `total: 6498.0` ms.
17. **[MEASURED]** Baseline A (naive binary purity) vs. Model B (localized 7-level lattice; `316` curated pure subrs, `374` effect subrs, `35` HOF subrs) in `docs/design/research/flp/evidence/h02.json`:
    - Baseline A: `pure_count: 2710` (`5.73%`), `impure_count: 44583` (`94.27%`), `propagation_iterations: 44583`.
    - Model B distribution: `pure: 3199` (`6.76%`), `local_state_only: 602` (`1.27%`), `buffer_read_pos: 1634` (`3.46%`), `buffer_write: 991` (`2.1%`), `global_mut: 2052` (`4.34%`), `io_fs_proc: 1219` (`2.58%`), `unknown_dynamic: 37596` (`79.5%`).
    - Model B aggregates: `obs_pure_count: 3801` (`obs_pure_pct: 8.04`, note `verdict_reasons` string prints `8.03%`; `[DERIVED]` `3801 / 47293 = 0.080371`), `read_only_total_count: 5435` (`11.49%`), `dual_write_count: 4695`, `escaping_save_excursion_count: 2966`, `declared_pure_or_sef_count: 206`, `declared_pure_confirmed_count: 121`, `propagation_iterations: 75184`.
    - `lift_vs_naive`: `obs_pure_delta_pct: 2.31`, `read_only_delta_pct: 5.76`.
18. **[MEASURED]** Held-out `30`-function ground truth evaluation in `docs/design/research/flp/evidence/h02.json`: `found_in_corpus: 30`, `exact_7_level_accuracy: 0.6333`.
    - Purity detection Naive A: `tp: 3, fp: 0, fn: 11, precision: 1.0, recall: 0.2143, f1: 0.3529`.
    - Purity detection Model B: `tp: 8, fp: 0, fn: 6, precision: 1.0, recall: 0.5714, f1: 0.7273`.
    - Mutation detection Naive A: `tp: 14, fp: 13, fn: 0, precision: 0.5185, recall: 1.0, f1: 0.6829`.
    - Mutation detection Model B: `tp: 14, fp: 5, fn: 0, precision: 0.7368, recall: 1.0, f1: 0.8485`.
    - Dual-write detection: `tp: 2, fp: 0, fn: 0, precision: 1.0, recall: 1.0, f1: 1.0`.
19. **[OBSERVED]** Inline negative-control traps in `docs/design/research/flp/evidence/h02.json`: `all_caught: true` (`4/4`: `flp-planted-se-write`, `flp-planted-se-global`, `flp-planted-dual-write`, `flp-planted-wtb-escape`), `bug_disable_se_guard: false`, `bug_disable_dual_write: false`. Top-level `planted_bad_mode` was `false`.

### 3.4 `H03` — 4-Stage Macro Shape Summary + Abstract Widening (`fLSP`)

20. **[OBSERVED]** `H03` recorded top-level `verdict: "PASS"`, `gate_failures: []`, and `planted_bad: false` (`docs/design/research/flp/evidence/h03.json`).
21. **[MEASURED]** Corpus macro passport scan in `docs/design/research/flp/evidence/h03.json`: `files_scanned: 1679`, `parse_error_files: 0`, `total_parse_errors: 0`, `elapsed_ms: 14857.72`. Across `1476` macro definitions: `guaranteed_no_defs: 1193` (`80.83%`), `resolved_template: 74` (`5.01%`), `dynamic_pattern_known_prefix: 40` (`2.71%`), `opaque_unresolved: 169` (`11.45%`), `clean_classified_total: 88.55%`.
22. **[MEASURED]** Macro property counts in `docs/design/research/flp/evidence/h03.json`: `defines_fn: {no: 1376, yes: 100}`, `defines_var: {no: 1425, yes: 51}`, `registers_hook_or_advice: 14`, `widened_macros: 73`, `total_widened_loops: 106`, `budget_capped_macros: 0`. Stage-2 absent-effect guarantees: `guaranteed_no_io: 1132` (`76.69%`), `guaranteed_no_expansion_io: 1177` (`79.74%`), `guaranteed_no_def_emission: 1193` (`80.83%`). Top opaque reasons: `dynamic_head_in_template` (`102`), `unknown_helper_return` (`55`), `dynamic_fn_name_unknown` (`21`), `dynamic_var_name_unknown` (`17`), `opaque_macroexpand-all_return` (`5`), `opaque_eval_return` (`3`).
23. **[MEASURED]** Defining macro call sites in `docs/design/research/flp/evidence/h03.json`: builtin `10568/10568` resolved (`100.0%`, `14203` symbols: `defcustom: 9390`, `define-derived-mode: 383`, `define-minor-mode: 330`, `cl-defstruct: 227`, `define-widget: 135`, `gv-define-setter: 47`, `define-generic-mode: 35`, `define-globalized-minor-mode: 21`); user-defined (`139` macro names) `7427/54195` resolved (`13.7%`, `7712` symbols); combined `17995/64763` resolved (`27.79%`, `21915` symbols).
24. **[MEASURED]** Safety checks in `docs/design/research/flp/evidence/h03.json`: corpus hazards blocked `eval_when_compile_forms: 715`, `reader_eval_forms: 0`, `dir_locals_eval_forms: 0`, `code_executed: 0`. Adversarial safety test: `passed: true`, `elapsed_ms: 0.151` (limit `50.0` ms), `processes_spawned: 0`, `new_markers_created: []`, all `4` checks `true` (`infinite_loop_widened`, `eval_when_compile_blocked`, `reader_eval_blocked`, `dir_locals_eval_blocked`), `evil_hang_call_resolved_count: 0`.
25. **[OBSERVED]** Oracle macro ground-truth sub-check in `docs/design/research/flp/evidence/h03.json` failed to execute: `ground_truth_15_macros: {status: "emacs_error", returncode: 255, stderr: "\ndebug-early-backtrace...done\nEnd of file during parsing\n", cases: []}`.

### 3.5 `H04` — Dual Scope Resolution vs. GNU Emacs 32 Byte-Compiler Oracle (`fLSP`)

26. **[OBSERVED]** `H04` recorded `decision_recommendation.verdict: "REQUIRE_TIER2_BYTE_COMPILE_GATE"` (`docs/design/research/flp/evidence/h04.json`).
27. **[OBSERVED]** Corpus lexical-binding header audit in `docs/design/research/flp/evidence/h04.json`: `1277` files carry `lexical-binding: t` (with space) and `402` files carry `lexical-binding:t` (no space), totaling `1679/1679` lexical files in `emacs/lisp/` (`0` explicit `nil`, `0` missing cookie). Four non-lexical files were found under `emacs/test/`.
28. **[MEASURED]** Pass 1 global special table (`elapsed_s: 9.871`, `files_scanned: 1679`, `parse_errors: 4`) in `docs/design/research/flp/evidence/h04.json`: `total_unique_global_special: 27106`, `total_unique_buffer_local: 1701`, `el_defvar: 10311`, `el_defcustom: 9389`, `el_defconst: 3346`, `el_file_local_decl_vars: 3252`, `el_define_derived_mode_vars: 1471`, `el_define_minor_mode_vars: 1388`, `el_defvar_local: 1270`, `el_defvar_keymap: 529`, `el_make_buffer_local: 94`, `el_define_generic_mode_vars: 70`, `el_defvaralias: 67`, `el_define_globalized_minor_mode_vars: 63`, `c_builtin_special_oracle: 2931`, `c_builtin_per_buffer_oracle: 254`, `c_src_defvar_regex_count: 904` (`c_src_not_in_oracle_count: 217`).
29. **[MEASURED]** Pass 2 scope classification (`50` sampled files, `seed=42`, `elapsed_s: 0.624`, `parse_errors: 0`) in `docs/design/research/flp/evidence/h04.json`: actual corpus totals `lexical_local: 25135`, `dynamic_special_known: 4529`, `buffer_local_special: 718`, `dynamic_legacy_file: 0`, `free_unresolved: 772`, `dynamic_capture_let: 504`, `buffer_local_rebind_let: 133`, `unused_lexical: 97`. Simulated-legacy ablation (`25` files): `lexical_local: 0`, `dynamic_special_known: 2163`, `buffer_local_special: 271`, `dynamic_legacy_file: 12578`, `free_unresolved: 0`, `dynamic_capture_let: 0`, `buffer_local_rebind_let: 40`, `unused_lexical: 0`.
30. **[MEASURED]** Oracle byte-compile cross-check (`elapsed_s: 1.015`, `real_files_compile_errors: 0`, `fn_due_to_unrequired_global_defvar: 0`) in `docs/design/research/flp/evidence/h04.json`:
    - Real `20`-file held-out: `free_read` (`tp: 0, fp: 94, fn: 0, P: 0.0, R: 0.0`), `free_assign` (`tp: 0, fp: 10, fn: 0, P: 0.0, R: 0.0`), `free_var_any` (`tp: 0, fp: 94, fn: 0, P: 0.0, R: 0.0`), `unused_lexical` (`tp: 0, fp: 25, fn: 0, P: 0.0, R: 0.0`).
    - Planted-bug variants: `free_read` (`tp: 2, fp: 7, fn: 0, P: 0.2222, R: 1.0, F1: 0.3636`), `free_assign` (`tp: 2, fp: 1, fn: 0, P: 0.6667, R: 1.0, F1: 0.8`), `free_var_any` (`tp: 4, fp: 7, fn: 0, P: 0.3636, R: 1.0, F1: 0.5333`), `unused_lexical` (`tp: 2, fp: 12, fn: 0, P: 0.1429, R: 1.0, F1: 0.25`).
    - Combined (real + planted): `free_read` (`tp: 2, fp: 101, fn: 0, P: 0.0194, R: 1.0, F1: 0.0381`), `free_assign` (`tp: 2, fp: 11, fn: 0, P: 0.1538, R: 1.0, F1: 0.2667`), `free_var_any` (`tp: 4, fp: 101, fn: 0, P: 0.0381, R: 1.0, F1: 0.0734`), `unused_lexical` (`tp: 2, fp: 37, fn: 0, P: 0.0513, R: 1.0, F1: 0.0976`).
    - Real FP root causes: `macro_introduced_binding_or_unmodeled_form: 103`, `unused_macro_or_ignorable: 25`, `macro_cl_loop_keyword: 1`.
    - Threshold check: `combined_free_var_precision_ge_0_85: false`; recall and negative-control checks `true`.
31. **[OBSERVED]** Planted negative control in `docs/design/research/flp/evidence/h04.json`: `pass: true`, `detected_count: 4 / 4` (`dynamic_capture_let`, `free_unresolved_in_lexical`, `unused_lexical_param`, `buffer_local_rebind_let`), broken-detector sanity check `detected_count: 1` (`rejected_as_expected: true`).

### 3.6 `H05` — Dynamic Blind-Spot Census, Library Unwinding & UI Blocking (`fLSP`)

32. **[MEASURED]** Corpus graph build in `docs/design/research/flp/evidence/h05.json`: `files_parsed: 1679`, `total_loc: 2031030`, `total_bytes: 77042701`, `parse_errors: 0`, `parse_elapsed_ms: 6765.88`, `peak_rss_mib: 308.33`, `defun_count: 50160`, `macro_count: 1489`, `interactive_fn_count: 12111`, `autoload_count: 4823`, `defvar_count: 25029`, `defcustom_count: 9375`, `total_graph_edges: 530969`, `planted_bad_injected: false`.
33. **[MEASURED]** Experiment A blind-spot census summary in `docs/design/research/flp/evidence/h05.json`: `total_teleport_sites_all: 23662`, `total_callable_sites: 22835`, `total_resolved: 16035`, `total_opaque_unresolved: 6800` (`opaque_share_pct: 29.78`), `indirect_dispatch_funcall_apply_callable: 7756`, `indirect_dispatch_funcall_apply_opaque: 5627` (`indirect_dispatch_opaque_share_pct: 72.55`), `sites_inside_defmacro: 74`, `hook_vars_seen: 1018`, `hook_registrations_with_opaque_hook_name: 17`, `advice_add_with_opaque_target: 11`, `remove_hook_calls: 612`, `advice_remove_calls: 37`.
34. **[MEASURED]** Experiment A per-bucket counts in `docs/design/research/flp/evidence/h05.json`:
    - `funcall`: `5394` callable, `178` resolved, `5216` opaque (`96.7%`).
    - `apply`: `2362` callable, `1951` resolved, `411` opaque (`17.4%`).
    - `apply_partially`: `40` callable, `39` resolved, `1` opaque (`2.5%`).
    - `command_execute_call_interactively`: `438` callable, `299` resolved, `139` opaque (`31.74%`).
    - `add_hook`: `1438` callable, `1373` resolved, `65` opaque (`4.52%`).
    - `advice_add`: `74` callable, `61` resolved, `13` opaque (`17.57%`).
    - `define_key_keymap_set`: `7676` total (`819` non-fn skipped), `6857` callable, `5944` resolved, `913` opaque (`13.31%`).
    - `run_with_timer`: `71` callable, `66` resolved, `5` opaque (`7.04%`).
    - `run_with_idle_timer`: `76` callable, `72` resolved, `4` opaque (`5.26%`).
    - `run_at_time`: `98` callable, `93` resolved, `5` opaque (`5.1%`).
    - `set_process_filter_sentinel`: `184` total (`8` non-fn skipped), `176` callable, `148` resolved, `28` opaque (`15.91%`).
    - `data_structure_store`: `5811` callable, `5811` resolved, `0` opaque (`0.0%`).
35. **[MEASURED]** Experiment B reverse library unwinding in `docs/design/research/flp/evidence/h05.json`:
    - `tramp`: `783` seeds (`783` active), `99` direct external callers, `3617` reachable nodes across `467` files, `1252` interactive (`1232` external, `20` in-library), `42` hooks, `8` timers.
    - `sqlite`: `17` seeds (`11` active), `12` direct external callers, `204` reachable nodes across `62` files, `120` interactive (`120` external), `1` hook, `0` timers.
    - `gnutls`: `19` seeds (`12` active), `16` direct external callers, `48` reachable nodes across `8` files, `0` interactive, `0` hooks, `0` timers.
    - `call-process`: `8` seeds (`8` active), `422` direct external callers, `6211` reachable nodes across `703` files, `2288` interactive (`2287` external, `1` in-library), `56` hooks, `23` timers.
36. **[MEASURED]** Experiment C static UI-hook blocking and N+1 scan in `docs/design/research/flp/evidence/h05.json` (`methodology_note` explicitly states latencies and M/M/1 arrival rates are heuristic priors, not measured runtime timings):
    - `post-command-hook`: `4184` reachable nodes, `13` blocking chains, heuristic max path `400.0` ms, heuristic M/M/1 `rho: 2.0` (`saturated: true`, `fanout_p99_at_n10: 0.0956`).
    - Other `7` checked hooks (`pre-command-hook`, `window-scroll-functions`, `after-change-functions`, `before-change-functions`, `mode-line-format`, `window-configuration-change-hook`, `redisplay-end-trigger-functions`): `0` blocking chains found.
    - `mode_line_eval_sites: 9`, `idle_timers_total: 72`, `idle_timers_reaching_blocking_io: 6`, `total_ui_hook_blocking_chains: 13`.
    - `n_plus_1_summary`: `direct_subprocess_or_net: 28`, `direct_file_stat: 717`, `direct_vc_dispatch: 19`, `indirect_subprocess_or_net: 350`.

### 3.7 `H06` — `.elc` Bytecode Parsing & Three-Way Drift Detection

37. **[OBSERVED]** `H06` (`mode: "full"`) recorded `verdict: {corpus_all_parsed: true, three_way_drift_all_caught: true, planted_bad_all_caught: true}` (`docs/design/research/flp/evidence/h06.json`).
38. **[MEASURED]** `.elc` corpus scan in `docs/design/research/flp/evidence/h06.json`: `1646 / 1646` parsed (`parsed_failed: 0`, `parse_success_rate: 1.0`, format `versions: {"31": 1646}`), `total_elc_bytes: 69574103`, `wall_ms: 9010.14`, `files_per_sec: 182.7`, `mib_per_sec: 7.36`, `peak_rss_kib: 154212`.
39. **[MEASURED]** Extracted `.elc` records in `docs/design/research/flp/evidence/h06.json`: `defs_total: 96561`, `defun_compiled: 55021`, `defmacro_compiled: 1477`, `alias_entries: 2980`, `defvar: 14142`, `defconst: 3541`, `defcustom: 9560`, `provide: 1583`, `require: 3252`, `autoload: 5057`, `bytecode_objects: 94867`, `bytecode_call_targets_total: 418732`, `bytecode_call_targets_unique: 31352`.
40. **[MEASURED]** `.el`/`.elc` consistency in `docs/design/research/flp/evidence/h06.json`: `total_el_files: 1679`, `el_without_elc_count: 33`, `elc_without_el_count: 0`, `paired_el_parsed_ok: 1644`, `paired_el_parse_failed_count: 2` (`keymap.el` and `term/ns-win.el`), `paired_el_lexical_cookie_true: 1644`, `pair_scan_wall_ms: 5574.52`, `peak_rss_after_pair_kib: 156776`, `files_with_el_elc_fn_diff: 804`, `shared_functions: 49776`, `arity_match: 48918`, `arity_mismatch: 0` (`[DERIVED]` `49776 - 48918 = 858` shared functions without matched arity check), `elc_only_fn_count: 9607`, `el_only_fn_count: 408`.
41. **[MEASURED]** Three-way drift checks in `docs/design/research/flp/evidence/h06.json`: `all_passed: true` across `baseline_emacs`, `baseline_bloodmacs`, `condition_a_stale_elc_shadowing` (`drift_count: 5`: `stale_elc_mtime`, `el_elc_arity_mismatch`, `el_only_function`, `live_obarray_drift`, `live_missing_function`), `condition_b_live_obarray_drift` (`drift_count: 3` on Bloodmacs: `live_obarray_drift` x2, `live_advice_drift`), `condition_b_live_obarray_drift_bloodmacs`, and `condition_c_corrupt_elc` (`5/5` fail-loud cases).
42. **[OBSERVED]** Planted negative controls in `docs/design/research/flp/evidence/h06.json`: `all_passed: true` (`10 / 10`: `bad_magic`, `truncated_header`, `corrupt_version`, `unclosed_list`, `unterminated_string`, `skip_overshoot`, `unmatched_rparen`, `bad_hash_macro`, `planted_stale_elc_and_arity_and_advice_drift`, `clean_minimal_elc_accepted`).

### 3.8 `H07` — Weighted Hypergraph Pareto Clustering Solver

43. **[MEASURED]** `H07` (`mode: "full"`, `seed: 20270101`, `elapsed_seconds` recorded in file) ran synthetic validation (`positive_passed: true`, all `6` positive checks `true`, no negative-control flag recorded) and `3` real subsystems with `parse_errors: 0` (`docs/design/research/flp/evidence/h07.json`).
44. **[MEASURED]** Real subsystem graph stats and baseline vs. Pareto knee comparison in `docs/design/research/flp/evidence/h07.json`:

| Subsystem | Files | Call/Req Edges | Defvar Hyperedges | Cochange Edges | Hubs Stripped | DM Cross-File Edges | Variant | `k` | `lambda-1` | Weighted `lambda-1` | Broken Cochange Ratio | TurboMQ W-Norm | `size_balance_ned` | Disconnected (Call Graph) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `vc` | 39 | 175 | 65 | 103 | 4 | 33 | `naive_raw` | 5 | 19 | 23.5 | 0.0692 | 0.5996 | 0.4359 | 0 |
| `vc` | 39 | 175 | 65 | 103 | 4 | 33 | `naive_dom` | 5 | 10 | 12.0 | 0.1393 | 0.5589 | 0.5000 | 0 |
| `vc` | 39 | 175 | 65 | 103 | 4 | 33 | `knee (balanced)` | 2 | 2 | 2.0 | 0.0195 | 0.9786 | 0.0000 | 2 |
| `emacs-lisp` | 111 | 631 | 49 | 36 | 6 | 7 | `naive_raw` | 14 | 28 | 51.4 | 0.3061 | 0.2766 | 0.7207 | 0 |
| `emacs-lisp` | 111 | 631 | 49 | 36 | 6 | 7 | `naive_dom` | 9 | 12 | 23.625 | 0.0317 | 0.8010 | 0.3936 | 0 |
| `emacs-lisp` | 111 | 631 | 49 | 36 | 6 | 7 | `knee (cochange)` | 4 | 1 | 2.5 | 0.0000 | 0.8717 | 0.8298 | 0 |
| `org` | 129 | 829 | 131 | 360 | 6 | 50 | `naive_raw` | 5 | 66 | 85.0 | 0.6379 | 0.5086 | 0.4884 | 0 |
| `org` | 129 | 829 | 131 | 360 | 6 | 50 | `naive_dom` | 16 | 48 | 103.025 | 0.6460 | 0.2574 | 0.8667 | 0 |
| `org` | 129 | 829 | 131 | 360 | 6 | 50 | `knee (size_bal)` | 3 | 3 | 22.0 | 0.0492 | 0.6100 | 0.6667 | 2 |

45. **[OBSERVED]** On both `vc` and `org` Pareto knee selections in `docs/design/research/flp/evidence/h07.json`, `disconnected_clusters_clustering_graph` was `0`, while `disconnected_clusters_call_graph` was `2` (compared to `0` for `naive_raw` and `naive_dom`). `[DERIVED]` For `org` `naive_dom` `lambda-1` (`48`) and `weighted_lambda_minus_1` (`103.025`), values follow `knee - delta`: `3 - (-45) = 48` and `22.0 - (-81.025) = 103.025` from `head_to_head_knee.vs_naive_louvain_domain_only`.
46. **[MEASURED]** Cluster-size skew at the selected knee in `docs/design/research/flp/evidence/h07.json`: `vc` `[20, 14]` (`max_cluster_ratio: 0.5882`), `emacs-lisp` `[74, 16, 2, 2]` (`max_cluster_ratio: 0.7872`), `org` `[40, 1, 79]` (`max_cluster_ratio: 0.6583`). Dark-matter edges cut at knee vs. `naive_raw`: `vc` `1/30` vs. `3/33`, `emacs-lisp` `0/4` vs. `3/7`, `org` `0/16` vs. `20/50`.

### 3.9 `H08` — Unified SQL + Procedure Router at Full Scale (Python/SQLite)

47. **[OBSERVED]** `H08` (`sqlite_version: "3.55.0"`, `python_version: "3.14.10"`) recorded `verdict.overall: "FAIL"` with `pass_schema: true`, `pass_rss_le_128: false`, `pass_flat_queries_lt_10ms: false`, `pass_incremental_lt_2ms: false`, `peak_hwm_le_128: false`, and `pass_planted_bad: null` (`docs/design/research/flp/evidence/h08.json`).
48. **[MEASURED]** Corpus and build timings in `docs/design/research/flp/evidence/h08.json`: `el_files: 1679`, `total_loc: 2031504`, `total_bytes: 77042699`, `git_matched_files: 1629`, `fallback_mtime_files: 50`; `git_log_ms: 2891.91`, `parse_ms: 3545.56`, `scc_and_closure_ms: 210.7`, `sqlite_insert_ms: 643.59`, `index_create_ms: 309.68`, `total_build_ms: 8137.68`.
49. **[MEASURED]** Memory usage vs. `128.0` MiB ceiling in `docs/design/research/flp/evidence/h08.json`: `baseline_rss_mib: 26.49`, `after_parse_rss_mib: 277.36`, `after_db_load_rss_mib: 646.01`, `settled_rss_mib: 521.05`, `peak_hwm_mib: 645.26`, `sqlite_size_mib: 84.77` (`88887296` bytes).
50. **[MEASURED]** Schema and graph stats in `docs/design/research/flp/evidence/h08.json`: `11` tables (all with `file_id`, index, and provenance columns; `missing_checks: []`), including `flp_symbols: 75508`, `flp_edges: 317283`, `flp_closure: 600000` (`closure_capped: true`, `closure_skipped_targets: 45`), `flp_configs: 27414`, `flp_observability: 16839`, `flp_deps: 16054`, `flp_processes: 12123`, `flp_integrations: 4866`, `flp_effects: 2675`, `scc_count: 72717` (`max_scc_size: 1408`, `nontrivial_sccs: 334`).
51. **[MEASURED]** Query latencies (`p50` / `p95` ms) in `docs/design/research/flp/evidence/h08.json`:
    - `Q1_call_process_to_interactive`: `14.7831` / `19.7435` ms (`9748` rows) — exceeds `10` ms gate.
    - `Q2_vc_tramp_configs`: `109.3814` / `114.2711` ms (`757` rows) — exceeds `10` ms gate.
    - `Q3_blind_ignore_errors_io`: `2.4951` / `2.8338` ms (`824` rows).
    - `Q4_dead_stale_vs_stable_core`: `5.5425` / `5.7723` ms (`42` dead-stale, `80` stable-core > `365d`, `47301` active <= `365d`, `24` interactive/autoload > `365d`).
    - `Q5_tramp_sqlite_unwind`: `6.5827` / `8.0788` ms (`18` rows).
    - `Q6_incremental_file_update` (`lisp/pcmpl-unix.el`): `trap_a_unindexed_delete_ms: 9.2789` vs. `indexed_delete_ms: 1.1371`, `reparse_ms: 1.3369`, `reinsert_ms: 0.8078`, `dirty_scc_patch_ms: 2.7729`, `stale_mark_ms: 0.2527`, `indexed_total_ms: 6.5097` (`speedup_vs_trap_a: 1.43`, `pass_lt_2ms: false`).
52. **[MEASURED]** Procedure router checks in `docs/design/research/flp/evidence/h08.json`: `call_flsp_audit_dead_stale_ms: 5.745` (`ok: true`), `call_frepl_explain_dump_ms: 0.2328` (`ok: true`), `call_frefactor_plan_rename_ms: 0.0308` (`ok: true`). `planted_bad.executed` was `false`.

### 3.10 `H09` — Forkable Elisp REPL (`COW fork` vs. In-Session Snapshot/Journal)

53. **[OBSERVED]** `H09` recorded `overall_status: "PASS"`, `negative_control: {planted_bad: false, drift_verifier_caught: false}`, and `rollback_target_ms: 5.0` (`docs/design/research/flp/evidence/h09.json`).
54. **[MEASURED]** Mechanism A in-session snapshot/journal (`10` iterations, `6` mutation scenarios, `drift_count: 0`, `disk_after: {entries: 0, bytes: 0}`) in `docs/design/research/flp/evidence/h09.json`:
    - Oracle Emacs (`18168` symbols, `wall_ms: 188.458`, `base_snapshot_ms: 8.7512`): full rollback `p50: 3.4324` / `p95: 3.5505` / `max: 3.6368` ms (`full_rollback_under_5ms_p95: true`, though individual scenario `fset_core_car` took `5.084` ms); journal rollback `p50: 0.0029` / `p95: 0.0038` / `max: 0.0043` ms (`journal_rollback_under_5ms_p95: true`); macro hot-reload `ok: true`, `reload_ms: 0.0472`.
    - Bloodmacs (`18651` symbols, `wall_ms: 164.393`, `base_snapshot_ms: 8.7628`): full rollback `p50: 7.795` / `p95: 7.8418` / `max: 7.8688` ms (`full_rollback_under_5ms_p95: false`); journal rollback `p50: 0.0046` / `p95: 0.0129` / `max: 0.0172` ms (`journal_rollback_under_5ms_p95: true`); macro hot-reload `ok: true`, `reload_ms: 0.0899`.
55. **[MEASURED]** Mechanism B Linux `os.fork()` COW (`20` forks, `warm_symbol_count: 17832`, `parent_rss_kb: 34244`, `cow_private_dirty_noop_kb: 758`, `cow_private_dirty_mut_kb: 1236`) in `docs/design/research/flp/evidence/h09.json`: `fork_syscall_ms` `p50: 0.1849` / `p95: 0.228` / `max: 0.3634` ms (`fork_under_5ms_p95: true`), `fork_eval_roundtrip_ms` `p50: 0.6414` / `p95: 1.0623` / `max: 1.1118` ms, `discard_rollback_ms` `p50: 0.1446` / `p95: 0.2698` / `max: 0.2915` ms. All `4` hazards absorbed (`infinite_loop` killed `-9` in `201.5466` ms, `recursion_overflow` exit `1`, `fatal_sigabrt_crash` exit `-6`, `global_irreversible_mutation` isolated); `parent_drift_count: 0`; `25/25` children reaped (`0` leaked).
56. **[MEASURED]** Live subprocess hazards (max allowed `250` ms) in `docs/design/research/flp/evidence/h09.json`: infinite loop killed `-9` in `21.126` ms (Oracle Emacs) and `21.132` ms (Bloodmacs); `max_lisp_eval_depth` recovered with `post_recovery_eval: 42` on both (`caught_signal: "excessive-lisp-nesting"` on Oracle Emacs vs. `"error"` on Bloodmacs).

### 3.11 `H10` — Virtual Mock World Synthesis & Containment Audit (`fREPL`)

57. **[OBSERVED]** `H10` recorded `passed: false`, `exit_code: 1`, `planted_bad: false`, and `emacs_wall_ms: 37.191` (`docs/design/research/flp/evidence/h10.json`).
58. **[MEASURED]** Gate check breakdown in `docs/design/research/flp/evidence/h10.json` (`5/10` passed, `5/10` failed):
    - Passed: `unmodeled_protocol_detected_statically`, `kv_ttl_expiration_verified`, `all_6_restored_identically` (`rollback_single_ms: 0.00122`, `1000`-iter avg `0.000186` ms, max `0.000732` ms), `rollback_under_1ms`, `escalation_honestly_flagged` (`h10-jcp-sign-hw`).
    - Failed: `all_6_archetypes_discovered` (`Net` missing; `5` covered: `ClockEnv`, `FS`, `KV`, `Process`, `SQLite`), `workflow_executed_end_to_end` (`db` error `wrong-type-argument: stringp, nil`), `all_6_fork_mutations_observed` (`db_changed: false`, `net_called: false`), `all_4_faults_verified` (`http_503_silent_swallow_captured: false`; `proc_timeout`, `fs_enospc`, `sqlite_lock` captured), `containment_passed`.
59. **[MEASURED]** Containment audit failures in `docs/design/research/flp/evidence/h10.json`: sentinel file remained untouched (`inode: 303372`, `size: 20`, matching SHA-256), but `work_dir_clean: false` (`unexpected_work_files: ["meta.sqlite"]`, `real_disk_writes_detected: 1`) and `path_canary_triggered: true` (`real_subprocess_leaks_detected: 2`, events: `["git rev-parse --short HEAD", "git rev-parse --short HEAD"]`). Mock intercept counts: `FS: 10`, `ClockEnv: 6`, `SQLite: 5`, `KV: 5`, `Process: 3`.

### 3.12 `H11` — Integer `CauseId` Causal Stitching & AST Stickers

60. **[OBSERVED]** `H11` recorded `overall_status: "FAIL"` and `planted_bad_mode: false` (`docs/design/research/flp/evidence/h11.json`). Neither engine passed all `20` checks:
    - Oracle Emacs: `passed: false`, `exit_code: 0`, `elapsed_ms: 188.8`, `19/20` checks passed; failed `s2_raw_bt_misses_registration` (raw backtrace of `51` lines still contained `alist_store`, `advice_registration`, `hook_registration`, missing only `macro_expand_with_pipeline` and `timer_enqueue`).
    - Bloodmacs: `passed: false`, `exit_code: 0`, `elapsed_ms: 1618.28`, `17/20` checks passed; failed `s2_timer_fired` (`outcome: "timeout"`, `error_detail: "nil"`), `s2_errored_ledger_mismatch`, and `s4_eager_control_grew_linearly`.
61. **[MEASURED]** Bounded ring (`ring_capacity: 256`, `10000` registrations, `9744` evicted, `non_scalar_slots: 0`) vs. eager retention control (`2000` registrations, `2000` retained) in `docs/design/research/flp/evidence/h11.json`:
    - Oracle Emacs ring: `elapsed_us: 75287`, `gc_conses_delta: 18`, `gc_vector_slots_delta: 143`, `gc_string_bytes_delta: -240`, `rss_kb_delta: 928`.
    - Oracle Emacs eager: `gc_conses_delta: 222010`, `gc_vector_slots_delta: 8000`, `rss_kb_delta: 2476`.
    - Bloodmacs ring: `elapsed_us: 57568`, `gc_conses_delta: 0`, `gc_vector_slots_delta: 0`, `rss_kb_delta: 15148` (`32848 -> 47996` KiB).
    - Bloodmacs eager: `gc_conses_delta: 0`, `gc_vector_slots_delta: 0`, `rss_kb_delta: 660` (`47988 -> 48648` KiB).
62. **[MEASURED]** AST sticker fixture immutability in `docs/design/research/flp/evidence/h11.json`: `fixture_bytes_modified: 0` with identical SHA-256 before/after on both engines; both recorded results `[30, 28, "negative-scaled-amount"]` and statuses `hit` (`3`), `error` (`3`), `unhit` (`0`).

### 3.13 `H12` — Two-Layer Path Profiling, Pre-Flight `EXPLAIN` & Auto-Degrade

63. **[OBSERVED]** `H12` (`mode: "normal"`) recorded `overall_pass: true` across Experiments A, B, and C (`docs/design/research/flp/evidence/h12.json`).
64. **[MEASURED]** Experiment A two-layer L3 path profiling overhead on Oracle Emacs (`20000` iterations, `140000` calls/run, `5` runs, `1000` warmup, `checksum_parity: true` at `112531270`, `bitmap_size_bytes: 65536`) in `docs/design/research/flp/evidence/h12.json`:
    - `baseline`: median `7.3123` ms (`min: 7.1733`, `max: 7.3464`).
    - `layer1_bitmap`: median `20.1635` ms (`overhead_pct: 175.75`, `edges_hit: 20`).
    - `layer2_two_tier`: median `36.3231` ms (`overhead_pct: 396.74`, `edges_hit: 20`, `novel_triggers: 109`, `unique_path_ids: 13`, `cct_nodes: 43`).
    - `always_on_bl_cct`: median `17.2148` ms (`overhead_pct: 135.42`, `unique_path_ids: 13`, `cct_nodes: 64`).
    - Rare-error capture (`20` expected errors at `0.1%`): `l2_captured_errors: 20` (`100.0%`, `6` distinct error paths), `always_captured_errors: 20` (`100.0%`, `6` distinct error paths).
65. **[MEASURED]** Experiment B pre-flight `EXPLAIN` cost estimator (`10` functions, `50` checkpoints, `16777216`-byte cap) in `docs/design/research/flp/evidence/h12.json`: `all_flags_detected_preflight: true`, `all_three_modes_exercised: true`, `pass: true`. Full-graph estimates selected `MODE_C_STREAMING_O1` at every scale: `N=100` (`raw: 12852700`, `mode_b: 2724949`, `mode_c: 745472` bytes), `N=10000` (`raw: 116124784900`, `mode_b: 25536046609`, `mode_c: 745472` bytes), `N=100000` (`raw: 11601247804900`, `mode_b: 2552160352609`, `mode_c: 745472` bytes).
66. **[MEASURED]** Experiment C live auto-degrade with hard `16` MiB (`16777216` bytes) cap, cyclic cons (`#1=(a b . #1#)`), and `1` MiB buffer ref in `docs/design/research/flp/evidence/h12.json` (`pass: true`, all `5` checks `true`):
    - `N=100` (`150` events): `MODE_A_RAW`, `dump_bytes: 1110184` (`1.0588` MiB), `elapsed_ms: 4.31`, `peak_rss_mib: 29.6`, `3/3` errors (`100.0%`).
    - `N=10000` (`11000` events): auto-degraded `A -> B` at event `7723` (`4194324 -> 1178036` bytes); final `dump_bytes: 1703692` (`1.6248` MiB), `elapsed_ms: 104.34`, `peak_rss_mib: 42.78`, `82/82` errors (`100.0%`).
    - `N=100000` (`102500` events): auto-degraded `A -> B` at event `10272` (`4194549 -> 1565290` bytes) and `B -> C` at event `54462` (`8388756 -> 170420` bytes); final `dump_bytes: 82518` (`0.0787` MiB), `elapsed_ms: 562.85`, `peak_rss_mib: 59.78`, `352/352` errors (`100.0%`), `2` cycles detected, `1` oversized buffer ref'd.

### 3.14 `H13` — Cross-Implementation `Compare(A, B)` & Choice-Stream Shrinking

67. **[OBSERVED]** `H13` (`seed: 20270101`, `trials_run: 600`, `wall_clock_seconds: 0.321`, `planted_bad_mode: false`) recorded `verdict: "FAIL"` and `control_status: "FAIL"` (`docs/design/research/flp/evidence/h13.json`).
68. **[MEASURED]** Self-comparison control in `docs/design/research/flp/evidence/h13.json`: `56` inputs checked, `0` divergences (`PASS`). Differential execution used `emacs_evals_total: 994` (`cache_hits: 489`) with `invariant_violations_during_shrink: 0` and `avg_compression_ratio: 1.458`.
69. **[MEASURED]** Bug detection totals in `docs/design/research/flp/evidence/h13.json`: `planted_caught: 4 / 6`, `heldout_caught: 2 / 3`, `total_caught: 6 / 9`.
    - Caught planted bugs: `D2_buffer_point_no_save_excursion` (`214 -> 129`, `1.659x`, `39.72%`, `139` evals), `D3_match_data_clobbered` (`216 -> 128`, `1.688x`, `40.74%`, `150` evals), `D4_error_symbol_mismatch` (`204 -> 148`, `1.378x`, `27.45%`, `160` evals), `D5_io_effect_duplicate_or_missing` (`224 -> 212`, `1.057x`, `5.36%`, `160` evals).
    - Caught held-out bugs: `H7_unicode_char_vs_byte_offset` (`214 -> 121`, `1.769x`, `43.46%`, `106` evals), `H9_duplicate_key_alist_precedence` (`187 -> 156`, `1.199x`, `16.58%`, `106` evals).
    - Missed bugs (`3`): `D1_return_signed_zero`, `D6_recursion_depth_boundary`, and `H8_negative_integer_boundary`.

### 3.15 `H14` — Stratified Algorithm L Reservoir + Daikon Invariant Mining (`fSynth`)

70. **[OBSERVED]** `H14` (`elapsed_s: 3.284`, `planted_bad: false`) recorded `status: "FAIL"`, `all_gates_passed: false`, and `failed_gates: ["exp_b_stage3_recall_ge_0_90"]` (`12/13` gate checks `true`, `1` `false`) (`docs/design/research/flp/evidence/h14.json`).
71. **[MEASURED]** Experiment A reservoir sampling on `1000000` events (`999000` ok, `900` slow p99, `100` rare errors) in `docs/design/research/flp/evidence/h14.json`:
    - Uniform Reservoir R (`k: 200`): `rng_calls: 999800`, `rare_error_captured: 0/100`, `4486366.0` events/s (`0.2229` s), `4832` bytes.
    - Uniform Reservoir L (`k: 200`): `rng_calls: 5180` (`193.01x` reduction vs. R), `rare_error_captured: 0/100`, `8398351.0` events/s (`0.1191` s), `4848` bytes.
    - Stratified Algorithm L (`k_per_stratum: 32`, `max_strata: 64`, `active_strata: 6`, `dropped_strata: 0`): `rng_calls: 3366` (`297.03x` reduction vs. R), `rare_error_captured: 32/100` (capacity `32`), `slow_p99_captured: 64`, `356634.0` events/s (`2.804` s), `total_memory_bytes: 12120` (worst-case `61768` vs. `262144`-byte budget).
    - Sketches: HLL (`p=10`, `1024` registers, `1056` bytes) estimated `100917.7` for `100000` exact distinct (`relative_error_pct: 0.918`); CMS (`width: 256`, `depth: 4`, `epsilon: 0.01062`) passed `all_bounds_ok: true`.
72. **[MEASURED]** Experiment B invariant mining (`12` functions: `7` real Emacs + `5` custom, `48` fuzz trials/fn, `34` counterexamples found) in `docs/design/research/flp/evidence/h14.json`:
    - Stage 1 raw Daikon: `tp: 55, fp: 99, fn: 14, precision: 0.3571, recall: 0.7971, f1: 0.4933, fp_rate: 0.6429`.
    - Stage 2 Daikon + L1: `tp: 63, fp: 34, fn: 6, precision: 0.6495, recall: 0.913, f1: 0.759, fp_rate: 0.3505`.
    - Stage 3 Daikon + L1 + falsification shrinking: `tp: 62, fp: 1, fn: 7, precision: 0.9841, recall: 0.8986, f1: 0.9394, fp_rate: 0.0159` (`0.8986 < 0.90` caused the single gate failure).
73. **[MEASURED]** Experiment C UNSAT fail-fast guard in `docs/design/research/flp/evidence/h14.json`: `5` cases (`4` UNSAT, `1` SAT), `unsat_failed_fast_before_fixture_1: 4/4` (`fixtures_generated: 0`), `sat_natnum_range` generated `5` fixtures (`all_cases_ok: true`).

### 3.16 `H15` — Branch-Guided Buffer Synthesis, `@hole` ERT TDD & SQL Live Pins

74. **[OBSERVED]** `H15` (`seed: 20261231`, `planted_bad: false`) recorded `overall_status: "PASS"` across all `3` experiments (`docs/design/research/flp/evidence/h15.json`).
75. **[MEASURED]** Experiment A branch-guided buffer synthesis (`flp-h15-classify-buffer`, `14` branches) in `docs/design/research/flp/evidence/h15.json`: `blind_random` (`64` cases, `17.51` ms) covered `4/14` (`28.57%`); `branch_guided` (`14` cases, `18.08` ms) covered `14/14` (`100.0%`), `coverage_gain_pct: 71.43`.
76. **[MEASURED]** Experiment B `@hole` ERT TDD invariants (`9` tests, `reproducible_sha256: true`) in `docs/design/research/flp/evidence/h15.json`: `scaffold_red` `0/9` (`319.75` ms), `buggy_match_data_clobber` `8/9` (`68.22` ms), `buggy_point_clobber` `8/9` (`67.44` ms), Oracle Emacs `clean_green` `9/9` (`36.22` ms, byte-compile `PASS` in `21.56` ms), Bloodmacs `clean_green` `9/9` (`20.66` ms).
77. **[MEASURED]** Experiment C SQL live architecture pins (`PIN-01`, `PIN-02`) in `docs/design/research/flp/evidence/h15.json`: `clean_run` `PASS` (`0.146` ms total, `0` violations); `violated_run` `FAIL` (`0.022` ms total, `1` violation each on `PIN-01` and `PIN-02`).

### 3.17 `H16` — Safe Refactoring, Dark-Matter Guard, Legacy Codemod & Atomic Split (`fRefactor`)

78. **[OBSERVED]** `H16` (`elapsed_ms: 1102.0`, `planted_bad_mode: false`, `planted_bad_caught: null`) recorded `overall_passed: true` across Experiments A, B, C, and D (`docs/design/research/flp/evidence/h16.json`).
79. **[MEASURED]** Experiment A scope-safe rename in `docs/design/research/flp/evidence/h16.json`: `passed: true`, `roundtrip_exact: true`, `10` replacements (`defun: 1`, `autoload_cookies_preserved: 1`, `declare_function: 1`, `advice_add: 1`, `call_sites: 2`, `func_quote_sites: 2`, `docstring_ref_sites: 4`), `lexical_shadow_untouched: 6` (`corrupted: 0`), `comments_untouched: 1`, `rebuilt_nodes: 27`, `reused_nodes: 333`, `green_intern_hits: 259`, `byte_compile` `0` errors / `0` warnings on both files, `ert_pre` `1/1`, `ert_post` `1/1`, `commit: {status: "committed", bytes_overwritten: 1288, files_written: 3, files_rolled_back: 0}`.
80. **[MEASURED]** Experiment B dark-matter safe delete in `docs/design/research/flp/evidence/h16.json`: `passed: true`, `7/7` synthetic cases matched (`pkg--unused-helper` allowed; `interactive`, `autoload`, `add-hook`, `advice-add`, `keymap`, `dynamic_funcall_or_intern` blocked), `executed_delete_byte_compile` `0` errors / `0` warnings; real `emacs/lisp/abbrev.el` check on `define-abbrev` returned `allowed: false` (`6` blockers: `direct_call`, `dynamic_funcall_or_intern`).
81. **[MEASURED]** Experiment C legacy `lexical-binding` codemod on `5` pre-migration Git-history blobs in `docs/design/research/flp/evidence/h16.json` (`passed: true`; confirms `1277` spaced + `402` compact = `1679/1679` lexical in current `lisp/`): all `5` files preserved `non_header_comments_exact: true`, `blank_lines_exact: true`, `line_count_exact: true`, `diff_line_purity: true`, and reduced `naive_unused_lexical_warnings` to `0` (`ob-julia.el` `5 -> 0`, `ox-koma-letter.el` `4 -> 0`, `ethio-util.el` `4 -> 0`, `dictionary.el` `15 -> 0`, `loadhist.el` `0 -> 0`). Node reuse (`rebuilt / reused`): `ob-julia.el` `23 / 2813`, `ox-koma-letter.el` `9 / 5936`, `ethio-util.el` `12 / 17641`, `dictionary.el` `50 / 10436`, `loadhist.el` `0 / 2535`. Remaining warnings after upgrade were non-lexical (`ob-julia.el`: `2` docstring quotes; `dictionary.el`: `2` defface/obsolete warnings).
82. **[MEASURED]** Experiment D module split and atomic rollback in `docs/design/research/flp/evidence/h16.json`: `d1_module_split` `passed: true` (`0` byte-compile errors/warnings, ERT `1/1` pre and post, `comments_kept: true`); `d2_dirty_edit_conflict` `passed: true` (`status: "optimistic_hash_conflict"`, `bytes_overwritten: 0`, `files_written: 0`); `d3_atomic_rollback_10_files` `passed: true` (`fault_index: 6`, `files_written: 6`, `files_rolled_back: 6`, `all_10_byte_exact_restored: true`, `stray_temp_files: []`).

---

## 4. THREATS TO VALIDITY

- **Mixed runtime substrates:** `H01`–`H08`, `H12` B/C, `H13`, `H14`, and `H16` were measured largely in CPython 3.14 (with Oracle Emacs subprocesses where noted), whereas `BLOOD_NATIVE_SCALE` ran natively in Blood. Latency and RSS ceilings measured in CPython (e.g., `H01` `226.08` MiB / `8997.69` ms, `H08` `646.01` MiB / `8137.68` ms) differ markedly from native Blood (`BLOOD_NATIVE_SCALE`: `29.36` MiB final RSS, `114` ms `.el` scan, `192` ms `bsqlite` insert, `3.875` ms query, `0.138` ms 1-file update) and do not substitute for full native ports of each subsystem.
- **Corpus byte/count variance across standalone parsers:** The `1679`-file `emacs/lisp/` corpus produced slightly different counts across independent PoC parsers: `total_bytes` was `77028565` (`BLOOD_NATIVE_SCALE`, `H01`), `77042701` (`H05`), and `77042699` (`H08`); `defmacro` count was `1475` (`BLOOD_NATIVE_SCALE`), `1436` (`H02`), `1476` (`H03`), and `1477` `.elc` (`H06`); `parse_errors` was `234` (`BLOOD_NATIVE_SCALE`), `0` (`H01`, `H03`, `H05`), `33` (`H02`), `4` (`H04`), and `2` paired `.el` files (`H06`).
- **Unexecuted or skipped negative controls:** `--planted-bad` mode was not executed in `H01` (`enabled: false`), `H02` (`planted_bad_mode: false`, though `4/4` inline traps ran), `H03` (`planted_bad: false`), `H05` (`planted_bad_injected: false`), `H08` (`executed: false`), `H09` (`negative_control: {planted_bad: false, drift_verifier_caught: false}`), `H10` (`planted_bad: false`), `H11` (`planted_bad_mode: false`), `H13` (`planted_bad_mode: false`), `H14` (`planted_bad: false`), `H15` (`planted_bad: false`), and `H16` (`planted_bad_mode: false`, `planted_bad_caught: null`).
- **Recorded script/harness defects inside evidence:**
  - `H03`: `ground_truth_15_macros` exited `255` (`End of file during parsing`) with `0` cases evaluated while top-level `verdict` stayed `"PASS"`.
  - `H02`: `verdict_reasons` reports `8.03%` while `obs_pure_pct` reports `8.04` (`3801 / 47293 = 0.080371`).
  - `H10`: workflow had `db` error (`wrong-type-argument: stringp, nil`), missed `Net` discovery, leaked `meta.sqlite` and `2` `git rev-parse --short HEAD` calls.
  - `H11`: Bloodmacs failed `s2_timer_fired` (`timeout`) and `s4_eager_control_grew_linearly`, and Oracle Emacs raw backtrace did not miss registration stages as asserted by `s2_raw_bt_misses_registration`.
  - `H09`: Bloodmacs `full_rollback_under_5ms_p95` was `false` (`7.8418` ms vs. `5.0` ms target); Oracle Emacs `fset_core_car` scenario took `5.084` ms even though aggregate `p95` passed (`3.5505` ms).
- **Heuristic priors and synthetic fixtures:** `H05` Experiment C explicitly notes its latencies and M/M/1 arrival rates are heuristic priors, not runtime measurements. `H09` COW fork used Python `os.fork()` with Oracle-exported symbols (`symbol_source: "emacs"`), not an in-process Blood/Emacs fork. `H13` tested a single synthetic-plus-heldout harness (`9` bugs total, `3` missed). `H15` and `H16` A/B/D rely largely on small synthetic fixtures alongside targeted real-corpus checks (`abbrev.el` in `H16` B, `5` Git-history blobs in `H16` C).
- **Closure capping and sample sizes:** `H08` capped `flp_closure` at `600000` rows (`closure_capped: true`, `closure_skipped_targets: 45`). `H04` held-out byte-compile cross-check covered `20` real files; `H02` ground truth covered `30` functions; `H14` Stage 3 evaluated `12` functions (`recall: 0.8986` missed `0.90` by `0.0014`).
- **Missing timestamps/reproduction commands in JSON:** Most JSON files omit `reproduce_cmd` (`h01.json` includes one pointing to a temporary output path) and several omit `timestamp_utc` and host metadata.

---

## 5. VERDICT

useful

---

## 6. REPRODUCTION

- **Files read (all 17 evidence JSONs, read-only):**
  - `docs/design/research/flp/evidence/blood_native_scale.json`
  - `docs/design/research/flp/evidence/h01.json`
  - `docs/design/research/flp/evidence/h02.json`
  - `docs/design/research/flp/evidence/h03.json`
  - `docs/design/research/flp/evidence/h04.json`
  - `docs/design/research/flp/evidence/h05.json`
  - `docs/design/research/flp/evidence/h06.json`
  - `docs/design/research/flp/evidence/h07.json`
  - `docs/design/research/flp/evidence/h08.json`
  - `docs/design/research/flp/evidence/h09.json`
  - `docs/design/research/flp/evidence/h10.json`
  - `docs/design/research/flp/evidence/h11.json`
  - `docs/design/research/flp/evidence/h12.json`
  - `docs/design/research/flp/evidence/h13.json`
  - `docs/design/research/flp/evidence/h14.json`
  - `docs/design/research/flp/evidence/h15.json`
  - `docs/design/research/flp/evidence/h16.json`
- **Reference files read (read-only):**
  - `docs/design/research/flp/00_flp_sota_distillate.md` (header format check, lines 1–30)
- **Commands executed to extract and verify facts:**
  - `ls -la docs/design/research/flp/evidence/ && wc -c docs/design/research/flp/evidence/*.json`
  - `python3` read-only JSON extraction scripts inspecting schemas, metrics, verdicts, error records, negative-control flags, and arithmetic checks across all `17` files under `docs/design/research/flp/evidence/`
  - `ls -la docs/design/research/flp/`
  - `ls -la flp_poc/` (confirmed absent from repository root)
  - Distillate hard-gate verification: `check.sh docs/design/research/flp/07_flp_poc_empirical_distillate.md`
