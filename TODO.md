# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage W0

- [x] 01 Groom skills, upgrade global blood-lang skill, and clean stale build artifacts -- `tasks/01-groom-skills-bloodlang-artifacts.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Preserved P4+ skills modified or deleted; Stale references to retired v1 skills remain in AGENTS.md; Read-only oracle binary damaged during artifact cleanup (`TZ.md` NFR-08, NFR-10).
- [x] 02 Author V2 YAML architecture contracts (M1..M8) and calibrated fitness validator -- `tasks/02-arch-yaml-contracts-validator.toml` -- G01 -> G02 -- inline fail_cases
  Bad paths: Planted pure-layer Stdio leak or silent nil stub passes architecture validator; Invalid YAML syntax or missing emacs_src_refs / fitness_rules fields; Non-English prose leaked into docs/arch/*.yaml (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
- [x] 03 Fail-loud stub purge, remove shadowed subr duplicates, and fix unrooted HostState handle -- `tasks/03-fail-loud-purge-stubs-gc-root.toml` -- G02 -> G03 -- inline fail_cases
  Bad paths: Unimplemented primitive silently returns nil instead of signaling unimplemented-primitive; Duplicate register_subr silently shadows an earlier registration or dead fake readline bypass remains; HostState Lisp handle child_env_head collected by GC while referenced (`TZ.md` FR-01, NFR-02, NFR-05, NFR-10).
- [x] 04 RETRO-W0-1: Hygiene, YAML architecture contracts, and fail-loud baseline audit -- `tasks/04-retro-w0-hygiene-arch-audit.toml` -- G03 -> G04 -- inline fail_cases
  Bad paths: Risk of rubber-stamping RETRO without running live checks — mitigated by executing measure_delta.py, check_arch_yaml.py, and todo.py validate inside verify. (`TZ.md` NFR-09, NFR-10).
- [x] 05 Fix all 6 upstream GNU Emacs ERT divergences (454/460 -> 460/460) -- `tasks/05-fix-six-upstream-ert-divergences.toml` -- G04 -> G05 -- inline fail_cases
  Bad paths: Lexical closure parameter shadowed by defvar special binding (bug#47552); Special-form symbol marked SYM_SPECIAL breaks align-tests.el; Non-atomic replace corrupts save-excursion markers/overlays or quadratic regex/syntax times out (`TZ.md` FR-01, FR-03, FR-04, NFR-01, NFR-06).
- [x] 06 Fix the 4 live vanilla -Q -nw interactive bugs and 109 ms XTVERSION stall -- `tasks/06-fix-interactive-nw-bugs-stall.toml` -- G05 -> G06 -- inline fail_cases
  Bad paths: Pressing C-n in vanilla -Q -nw throws Wrong type argument: t; Menu-bar order is reversed or mode-line format diverges from Oracle; Startup stalls 109 ms waiting on XTVERSION reply (`TZ.md` FR-06, NFR-01, NFR-03).
- [x] 07 Replace gap-moving search with GapSliceView (<=0.80x) and split cli/main.blood -- `tasks/07-gap-slice-view-and-cli-split.toml` -- G06 -> G07 -- inline fail_cases
  Bad paths: Search pattern spans the exact gap boundary and returns nil or wrong match-beginning; Any callsite in core/ still calls ensure_accessible_contiguous on hot search path; cli/main.blood exceeds 600 LOC after sibling-file split (`TZ.md` FR-03, FR-04, FR-07, NFR-02, NFR-03).
- [x] 08 WAVE-EXIT W0: 5-axis Baseline B0 gate, PoC decision, and empirical Wave W1 slicing -- `tasks/08-wave-exit-w0-reeval-poc-w1-slice.toml` -- G07 -> G08 -- `scenarios/w0-redesign-gate.feature`
  Bad paths: Re-evaluation criterion 1 (Semantics & UX): 460/460 Oracle-clean ERT PASS, 0 live -Q -nw divergences, gui_fd1_stdout_leak_bytes = 0, real_ux_audit = 6/6, HostState GC rooting = 100%, 0 shadowed duplicates. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
## Stage W1

- [x] 09 M7: Unified Poll + TimerHeap event loop (0.0 Hz idle), input priority, and just-this-one isolation -- `tasks/09-m7-unified-poll-zero-idle-just-this-one.toml` -- G08 -> G09 -- inline fail_cases
  Bad paths: Idle -nw terminal session wakes 20 times per second polling stdin with 50 ms timeout; accept-process-output with JUST-THIS-ONE drains output from another ready subprocess (`TZ.md` FR-05, FR-07, NFR-03, NFR-04).
- [x] 10 M1: Delete eval_spill_loop and close all 4 remaining L1 runtime invariants (L1 12/12) -- `tasks/10-m1-remove-eval-spill-loop-and-l1-invariants.toml` -- G08 -> G10 -- inline fail_cases
  Bad paths: eval_spill_loop remains in core/runtime/eval.blood or deep recursion crashes under ulimit -s 8192; quit-flag leaks into unwind-protect cleanup, defvar inside lexical let fails to signal, char-table lacks #^[ syntax, or format %S leaks text properties (`TZ.md` FR-01, FR-02, NFR-01, NFR-03).
- [x] 11 RETRO-W1-1: Audit Batch 1 (M7 + M1 + M2/M3: 0.0 Hz idle, L1/L3/L4 100%, 36/40) against snapshot_w0 -- `tasks/11-retro-w1-1-m7-m1-audit.toml` -- G09, G10, G12 -> G11 -- inline fail_cases
  Bad paths: Risk of silent perf or ERT regression after deleting eval_spill_loop or changing the -nw poll loop — mitigated by running measure_delta.py quick snapshot, poc_h3, poc_h4, bench_gate, and todo.py validate. (`TZ.md` FR-01, FR-05, NFR-03, NFR-09, NFR-10).
- [x] 12 M2+M3: Close all 6 remaining L3 buffer/textprop/hook/category invariants (L3 14/14, c_hooks 8/8) -- `tasks/12-m2-m3-l3-textprop-hooks-category-parity.toml` -- G08 -> G12 -- inline fail_cases
  Bad paths: Deleting read-only text succeeds, inhibit-read-only hole blocks edits, put-text-property mutates a read-only buffer, or insert-in-front/behind-hooks fail to fire; combine-after-change-calls fires per-insert instead of coalescing, or modify-category-entry is ignored by \cX regex matching (`TZ.md` FR-03, FR-04, NFR-01, NFR-03).
- [x] 13 M4: Unified recursive-edit command loop, step-wise depth-2 C-g unwind, and 0 interactive mismatches -- `tasks/13-m4-unified-command-loop-cg-unwind-interactive.toml` -- G11 -> G13 -- inline fail_cases
  Bad paths: Single C-g at minibuffer depth 2 unwinds all the way to depth 0 instead of stepping depth 2 -> 1 -> 0; Duplicated run_nw_loop / run_gui_loop remain in cli/ or interactive_form_mismatches > 0 (`TZ.md` FR-06, FR-08, NFR-01).
- [x] 14 RETRO-W1-2: Audit Batch 2 (M4 + M5/M6: 40/40 invariants, poc_h5 4/4, pure redisplay) and triage diff-fuzz -- `tasks/14-retro-w1-2-m2-m3-m4-audit.toml` -- G13, G15 -> G14 -- inline fail_cases
  Bad paths: Risk of M4 command-loop unification silently regressing GUI stdout isolation, TUI startup latency, or Vertico/Evil interactive UX — mitigated by running real_ux_audit --strict, poc_h4 --strict, poc_h5, and check_arch_yaml. (`TZ.md` FR-03, FR-04, FR-06, NFR-09, NFR-10).
- [x] 15 M5+M6: Pure redisplay boundary (0 I/O needs) and all 4 remaining L5 face/geometry invariants (poc_h3 40/40) -- `tasks/15-m5-m6-pure-redisplay-and-l5-faces-geometry.toml` -- G11 -> G15 -- inline fail_cases
  Bad paths: core/ui/redisplay.blood still declares needs { std.sys.Fs / Process / Poll / Stdio } or extern FFI; face-attributes-as-vector or internal-copy-lisp-face returns unspecified, or posn-at-point returns constant (0 . 0), or pos-visible-in-window-p diverges from Oracle (`TZ.md` FR-06, FR-12, NFR-01, NFR-03).
- [x] 16 WAVE-EXIT W1: Full 5-axis snapshot_w1 gate (40/40 invariants, 0.0 Hz idle, 461/461 ERT) and Wave W2 slicing -- `tasks/16-wave-exit-w1-gate-and-w2-slice.toml` -- G14 -> G16 -- `scenarios/w1-core-behavior-gate.feature`
  Bad paths: Re-evaluation criterion 1 (Behavior): poc_h3 40/40 (100%), c_hooks 8/8, interactive_form_mismatches = 0, poc_h5 4/4 Oracle match, upstream ERT 461/461 (0 divergent). (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
## Stage W2

- [x] 17 M6: Viewport-only incremental DisplayList (0 whole-buffer redisplay copies, <15 ms on 30 MiB JSON) -- `tasks/17-m6-viewport-displaylist-no-whole-buf-copy.toml` -- G16 -> G17 -- inline fail_cases
  Bad paths: Redisplay copies the entire [begv_b, zv_b] buffer per frame causing multi-second stalls on 28 MiB / 1.17M-line files; DisplayList migration introduces I/O effects in core/ui/redisplay.blood or regresses live syntax/overlay/line-number rendering (`TZ.md` FR-06, FR-12, NFR-01, NFR-03).
- [x] 18 M8b: Clean official GTK3/Pango/Cairo C-bridge (0 raw GdkEvent offsets), Wayland ping/event pump, HiDPI & IM -- `tasks/18-m8b-clean-gtk3-pango-cairo-bridge-wayland.toml` -- G16 -> G18 -- inline fail_cases
  Bad paths: pgtk_bridge.c uses hardcoded memcpy(..., p + N, ...) byte offsets to decode GdkEvent structs; Direct GTK3 linking slows down --batch cold start or GUI writes ANSI bytes to FD 1 stdout (`TZ.md` FR-06, FR-12, NFR-01, NFR-03).
- [x] 19 Surface Debt Part 1: diff-fuzz 5 -> 0 (plist order), non-destructive string nreverse, and OS/libs stub cleanup -- `tasks/19-surface-diff-fuzz-zero-nreverse-stubs-part1.toml` -- G16 -> G19 -- inline fail_cases
  Bad paths: propertize / add-text-properties reverses plist key order causing 5 diff-fuzz and 1 targeted divergence; (nreverse str) mutates str in place instead of returning a fresh reversed string like GNU Emacs 32.0.50 (`TZ.md` FR-01, FR-03, FR-05, NFR-01, NFR-05).
- [x] 20 RETRO-W2-1: Audit Batch 1 (Viewport DisplayList, clean GTK3/Wayland bridge, 0 diff-fuzz, 30 MiB JSON smoothness) -- `tasks/20-retro-w2-1-display-gui-fuzz-audit.toml` -- G17, G18, G19 -> G20 -- inline fail_cases
  Bad paths: Risk of viewport-only DisplayList or GTK3 bridge rewrite silently regressing TUI latency, GUI font rendering, or 0-byte GUI stdout — mitigated by strict poc_h3, poc_h4, poc_h5, real_ux_audit, and bench_gate checks. (`TZ.md` FR-06, FR-12, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 21 Surface Debt Part 2: Close all 126 subr_arity_mismatches, 9 unbound defvars, and defvar value mismatches -- `tasks/21-surface-arities-defvars-zero-debt.toml` -- G20 -> G21 -- inline fail_cases
  Bad paths: subr-arity returns mismatched (min . max) for any of the 126 divergent C primitives; Core C DEFVARs remain unbound or carry mismatched defaults compared to Oracle Emacs 32.0.50 (`TZ.md` FR-01, FR-03, FR-05, NFR-01, NFR-05).
- [x] 22 M5+M6+M8: Unified DisplayList backend polish, per-face font metrics, and remaining UI/PGTK/comp stubs -- `tasks/22-m5-m6-m8-displaylist-fonts-stubs-part2.toml` -- G20 -> G22 -- inline fail_cases
  Bad paths: TTY/PGTK backends diverge on DisplayList spans or font metrics break GUI startup; Silent nil-returning UI/PGTK/treesit/comp trivial stubs remain active (`TZ.md` FR-06, FR-12, NFR-01, NFR-03, NFR-05).
- [x] 23 RETRO-W2-2: Audit Batch 2 (0 arities, 0 unbound defvars, 0 diff-fuzz, DisplayList + GTK3 + stubs) -- `tasks/23-retro-w2-2-surface-display-audit.toml` -- G21, G22 -> G23 -- inline fail_cases
  Bad paths: Risk of mass arity/defvar updates introducing subtle ERT regressions or breaking Doom/Eglot startup — mitigated by running real_ux_audit --strict, poc_h3, poc_h4, poc_h5, and targeted ERT suites before the full 498-file census in Task 24. (`TZ.md` FR-01, FR-06, FR-12, NFR-01, NFR-05, NFR-09, NFR-10).
- [ ] 24 WAVE-EXIT W2: Full 5-axis snapshot_w2 gate (DisplayList, clean GTK3, 0 fuzz/arity/defvar debt, 461/461 ERT) and W3 slice -- `tasks/24-wave-exit-w2-gate-and-w3-slice.toml` -- G23 -> G24 -- `scenarios/w2-display-gui-surface-gate.feature`
  Bad paths: Re-evaluation criterion 1 (Display & GUI): 0 whole-buffer copies on redisplay, 0 raw GdkEvent memcpy offsets, responsive GTK3/Wayland on 28 MiB JSON, 0 GUI stdout leak, 6/6 real_ux_audit, 3/3 poc_h4, 4/4 poc_h5. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
