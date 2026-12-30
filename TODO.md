# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage P0

- [x] 01 Oracle, TDD corpus, 1:1 testbed, and build scaffold -- `tasks/01-oracle-tdd.md` -- no deps -> G01 -- `scenarios/01-oracle-tdd.feature`
  Bad paths: see task file (`TZ.md` NFR-01, NFR-06, NFR-07, NFR-08, NFR-10).
- [x] 02 8B tagged Value (62-bit Fixnum), typed pools, exact GC, and `bench-gate` -- `tasks/02-value-slabs-gc-benchgate.md` -- G01 -> G02 -- `scenarios/02-value-slabs-gc-benchgate.feature`
  Bad paths: see task file (`TZ.md` FR-01, NFR-01, NFR-02, NFR-03, NFR-05, NFR-10).
- [x] 03 Bit-flagged symbols, Obarray, `hash-table`, `char-table`, and `purecopy` -- `tasks/03-symbols-obarray-tables.md` -- G02 -> G03 -- `scenarios/03-symbols-obarray-tables.feature`
  Bad paths: see task file (`TZ.md` FR-01, NFR-01, NFR-03, NFR-05, NFR-09, NFR-10).
- [x] 04 Zero-copy `[u8]` Reader, `Bytes` Printer, `format`, and compact Unicode -- `tasks/04-reader-printer-format.md` -- G03 -> G04 -- `scenarios/04-reader-printer-format.feature`
  Bad paths: see task file (`TZ.md` FR-01, NFR-01, NFR-03, NFR-04, NFR-05, NFR-10).
- [x] 05 Hybrid zero-alloc evaluator, `lex_stack`/`specpdl`, and unified `HandlerStack` -- `tasks/05-evaluator-control-hybrid.md` -- G04 -> G05 -- `scenarios/05-evaluator-control-hybrid.feature`
  Bad paths: see task file (`TZ.md` FR-01, NFR-01, NFR-03, NFR-04, NFR-05, NFR-09, NFR-10).
- [x] 06 Core C built-ins (`data`, `fns`, `arith`, lists, vectors, strings) -- `tasks/06-core-subrs-builtins.md` -- G05 -> G06 -- `scenarios/06-core-subrs-builtins.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-11, NFR-01, NFR-03, NFR-10).
- [x] 07 Macros, backquote, `macroexp`, `load`/`require`/`autoload`, and `load-history` -- `tasks/07-macros-load-env.md` -- G06 -> G07 -- `scenarios/07-macros-load-env.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-08, NFR-01, NFR-03, NFR-04, NFR-09, NFR-10).
- [x] 08 CLI `--batch`/`--eval` and MVP-1 gate: real oracle ERT faster than C -- `tasks/08-cli-batch-mvp1-gate.md` -- G07 -> G08 -- `scenarios/08-cli-batch-mvp1-gate.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-07, NFR-01, NFR-03, NFR-06, NFR-08, NFR-10).
- [x] 09 Bytecode VM (all Emacs 32 opcodes, shared `HandlerStack`) and `.elc` loader -- `tasks/09-bytecode-vm-elc-loader.md` -- G08 -> G09 -- `scenarios/09-bytecode-vm-elc-loader.feature`
  Bad paths: see task file (`TZ.md` FR-02, NFR-01, NFR-03, NFR-05, NFR-09, NFR-10).
- [x] 10 Native Blood Elisp compiler frontend: macroexp, `cconv`, and IR -- `tasks/10-compiler-frontend-cconv.md` -- G09 -> G10 -- `scenarios/10-compiler-frontend-cconv.feature`
  Bad paths: see task file (`TZ.md` FR-02, NFR-01, NFR-03, NFR-05, NFR-10).
- [ ] 100 WAVE-EXIT 2: machine parity audit >= 85%, live Doom -nw 100%, bench_gate 66/66 < 1.0x, commit & slice Wave 3 (Wayland GUI + 440-file corpus) -- `tasks/100-gate-wave-exit-2-tui-parity-and-jit2.toml` -- G93, G99, G76 -> G100 -- inline fail_cases
  Bad paths: Wave 3 leaf tasks are sliced ONLY after Wave 2 passes engine_parity_audit.py --with-live, tui-smoke-suite.py --strict --oracle-strict, bench_gate --strict-all, and todo.py validate. (`TZ.md` FR-01, FR-02, FR-05, FR-06, FR-07, FR-08, FR-09, FR-11, FR-12, NFR-01, NFR-03, NFR-07, NFR-10).
- [x] 101 RETRO-N1A: verify jit-lock faces, centered Doom banner, and shortcut hints in live -nw before overlays -- `tasks/101-gate-retro-n1a-redisplay-faces-display.toml` -- G90 -> G101 -- inline fail_cases
  Bad paths: Ensure tty_frame_200x60 and tty_longline_500k do not regress in bench_gate. (`TZ.md` FR-06, FR-09, NFR-01, NFR-03, NFR-09).
- [x] 102 RETRO-N2A: profile scratch bytecode decoder, surgical BcCache, and JIT-2 inline QOP_CONS before QOP_CALL IC -- `tasks/102-gate-retro-n2a-jit2-inline-cons.toml` -- G95 -> G102 -- inline fail_cases
  Bad paths: Confirm macroexpand_all_1k drops below 100% and alloc-tests/bytecomp-tests pass 100%. (`TZ.md` FR-01, FR-02, NFR-01, NFR-03, NFR-05, NFR-09).
- [x] 103 Wire all 7 remaining -nw interactive loop hooks (loop_hooks_nw 7/14 -> 14/14 = 100%) -- `tasks/103-impl-nw-loop-remaining-7-hooks.toml` -- G88 -> G103 -- inline fail_cases
  Bad paths: Buffer switch, window selection change, and focus-in/out events in live -nw session with erroring hook function (`TZ.md` FR-06, FR-09, NFR-01).
- [x] 104 Wire C-invoked hooks (c_hooks_all 9/23 -> >=18/23) and replace live UI/OS no-op stubs -- `tasks/104-impl-c-hooks-and-live-ui-os-stubs.toml` -- G88 -> G104 -- inline fail_cases
  Bad paths: Triggering post-gc-hook, window-state-change-hook, internal-lisp-face-empty-p, and frame-or-buffer-changed-p (`TZ.md` FR-05, FR-06, FR-09, NFR-01).
- [x] 105 Wire remaining C-invoked *-function(s) callbacks (c_callbacks 11/25 -> >=20/25) -- `tasks/105-impl-c-callbacks-load-message-coding.toml` -- G88 -> G105 -- inline fail_cases
  Bad paths: Custom load-path-filter-function and set-message-function bound during load and message (`TZ.md` FR-01, FR-05, FR-06, NFR-01).
- [x] 106 RETRO-P5: audit loop_hooks_nw 100%, c_hooks_all >=78%, c_callbacks >=80%, and stub elimination -- `tasks/106-gate-retro-p5-hooks-callbacks-stubs.toml` -- G103, G104, G105 -> G106 -- inline fail_cases
  Bad paths: Verify zero ERT or bench_gate regressions from newly wired C-hooks and callbacks. (`TZ.md` FR-01, FR-05, FR-06, NFR-01, NFR-09, NFR-10).
- [x] 107 Deep design + verified objdump PoC: Native AOT x86-64 compiler + relocatable .eln/.beln cache (replacing fake LIMPLE) -- `tasks/107-probe-native-aot-x64-compiler-design-poc.toml` -- G88 -> G107 -- inline fail_cases
  Bad paths: Must preserve 100% exact GC rooting, dynamic specpdl unwinds, condition-case/catch handlers, fset redefinition safety, and comp-tests.el semantics without libgccjit. (`TZ.md` FR-02, FR-10, NFR-01, NFR-03, NFR-05).
- [x] 108 Deep design + PoC: Live re-entrant (redisplay)/sit-for/which-key + full unified xdisp (display, overlays, invisible) -- `tasks/108-probe-xdisp-live-redisplay-design-poc.toml` -- G89 -> G108 -- inline fail_cases
  Bad paths: Must keep tty_frame_200x60 <= 45% and tty_longline_500k <= 45% while avoiding re-entrant borrow conflicts when Elisp calls (redisplay) inside read-key-sequence or sit-for. (`TZ.md` FR-03, FR-06, FR-09, FR-12, NFR-01, NFR-03).
- [x] 109 Deep root-cause probe + PoC: .bdmp v2 COW mmap arena, bench_gate 66/66 tails, and 6 Doom -nw module bugs -- `tasks/109-probe-bdmp-v2-bench66-and-doom-bugs.toml` -- G88 -> G109 -- inline fail_cases
  Bad paths: Every root cause must be backed by a live Oracle vs Bloodmacs differential repro command, never guesswork. (`TZ.md` FR-01, FR-06, FR-07, FR-09, NFR-01, NFR-03).
- [x] 11 Bytecode codegen, optimizer (`byte-opt`), and atomic `.elc` emitter -- `tasks/11-compiler-codegen-opt-elc.md` -- G10 -> G11 -- `scenarios/11-compiler-codegen-opt-elc.feature`
  Bad paths: see task file (`TZ.md` FR-02, NFR-01, NFR-03, NFR-04, NFR-09, NFR-10).
- [x] 110 Wire live re-entrant (redisplay), sit-for, and force-mode-line-update frame flush in -nw (GUI unified in Task 92) -- `tasks/110-impl-live-reentrant-redisplay-and-sit-for.toml` -- G108, G90 -> G110 -- inline fail_cases
  Bad paths: Pressing SPC in live Doom -nw triggers which-key idle timer -> (redisplay) inside read-key-sequence (`TZ.md` FR-06, FR-09, NFR-01).
- [!] 111 Fix remaining live Doom -nw module failures (magit, org-fold, treesit-rust, dashboard RET, window splits -> 19/19 PASS) -- `tasks/111-impl-doom-nw-modules-magit-org-treesit-ret-splits.toml` -- G109, G110, G92 -> G111 -- inline fail_cases
  Bad paths: Full 19-scenario live Doom -nw interactive run including magit-status, org-mode TAB fold, rust-ts-mode, SPC leader, dashboard RET, and C-x 2 splits (`TZ.md` FR-03, FR-06, FR-08, FR-09, NFR-01).
- [ ] 112 RETRO-P6: verify Vanilla 9/9 + Doom -nw 19/19 PASS, live (redisplay), and xdisp_props >= 50% -- `tasks/112-gate-retro-p6-doom-nw-19-of-19.toml` -- G111, G93 -> G112 -- inline fail_cases
  Bad paths: Verify --planted-bad still exits 2 on both vanilla and doom modes and zero performance regressions on tty_frame_200x60. (`TZ.md` FR-06, FR-09, NFR-01, NFR-09, NFR-10).
- [x] 113 Full-coverage x86-64 codegen: direct C-subr call table, native QOP_SWITCH, specpdl varbind/unbind, and bump-slab jit_alloc -- `tasks/113-impl-full-x64-codegen-subrs-switch-specpdl-slab.toml` -- G107, G96 -> G113 -- inline fail_cases
  Bad paths: Native x86-64 function with QOP_SWITCH, dynamic let-binding (specpdl), and C-subr call that signals an error mid-execution (`TZ.md` FR-02, NFR-01, NFR-03, NFR-05).
- [!] 114 Persistent relocatable x86-64 AOT disk cache (.beln/.eln) and baked native core in bloodmacs.bdmp -- `tasks/114-impl-persistent-x64-aot-cache-and-bdmp-baked-native.toml` -- G119 -> G114 -- inline fail_cases
  Bad paths: Corrupted or stale-fingerprint native cache image and read-only cache directory (`TZ.md` FR-02, FR-07, NFR-01, NFR-03).
- [ ] 115 Replace fake LIMPLE interpreter in native_comp.blood with real x86-64 AOT backend (NATIVE_COMP 20/20, comp-tests 100%, unblock Task 50) -- `tasks/115-impl-real-native-comp-backend-unblock-50.toml` -- G114 -> G115 -- inline fail_cases
  Bad paths: native-compile of Elisp function + subr-native-elisp-p + invalid form signaling native-compiler-error (`TZ.md` FR-02, FR-10, NFR-01, NFR-03).
- [ ] 116 RETRO-AOT: audit true x86-64 AOT native-comp, .bdmp v2 (<3.5ms), el-bytecomp (<0.75x), and bench_gate 66/66 < 1.0x -- `tasks/116-gate-retro-aot-and-bench-66.toml` -- G115, G97, G98 -> G116 -- inline fail_cases
  Bad paths: Verify zero regressions on RSS (<= C Emacs), comp-tests.el 100%, and honest --planted-slow exit 2. (`TZ.md` FR-02, FR-07, FR-10, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 117 Eliminate live PGTK GUI stubs in host_ui_pgtk.blood and build automated Wayland GUI smoke suite -- `tasks/117-impl-pgtk-gui-stubs-and-gui-smoke-harness.toml` -- G92, G106 -> G117 -- inline fail_cases
  Bad paths: Headless/Wayland GUI launch opening buffer with styled faces, mouse-1 click, and clear-face-cache/font queries (`TZ.md` FR-06, FR-12, NFR-01, NFR-10).
- [ ] 118 RETRO-GUI: verify composite parity >=90%, Doom -nw 19/19, PGTK GUI smoke, real AOT native-comp, and bench_gate 66/66 -- `tasks/118-gate-retro-gui-and-full-readiness.toml` -- G117, G116, G112 -> G118 -- inline fail_cases
  Bad paths: Confirm zero remaining fake LIMPLE or silent UI stubs on the critical daily-driver path. (`TZ.md` FR-02, FR-06, FR-09, FR-10, FR-12, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 119 RETRO-AOT1: verify full x86-64 codegen (C-subrs, QOP_SWITCH, specpdl, bump slab) before disk AOT cache -- `tasks/119-gate-retro-aot1-codegen.toml` -- G113 -> G119 -- inline fail_cases
  Bad paths: Confirm zero GC/specpdl unwind regressions under condition-case error stress before adding disk persistence. (`TZ.md` FR-02, NFR-01, NFR-03, NFR-05, NFR-09).
- [x] 12 Bidirectional `.elc` Gate (`Blood <-> Emacs 32`) and MVP-2 exit -- `tasks/12-compiler-cross-elc-mvp2-gate.md` -- G11 -> G12 -- `scenarios/12-compiler-cross-elc-mvp2-gate.feature`
  Bad paths: see task file (`TZ.md` FR-02, NFR-01, NFR-03, NFR-06, NFR-10).
- [x] 13 Core PoC pipeline: `loadup.el` 108/108 and compact `.bdmp` (<= 20 MiB, <= 20 ms) -- `tasks/13-core-loadup-and-dump.md` -- G12 -> G13 -- `scenarios/13-core-loadup-and-dump.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-07, FR-11, NFR-01, NFR-02, NFR-03, NFR-05, NFR-10).
- [x] 14 Core Runtime & Data 100%: `eval`, `data`, `fns`, `lread`, `print`, `bignum`, `bytecode` -- `tasks/14-core-runtime-data-parity.md` -- G13 -> G14 -- `scenarios/14-core-runtime-data-parity.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, NFR-01, NFR-03, NFR-05, NFR-06, NFR-10).
- [x] 15 RETRO-1 (Core Runtime): course reassessment, Zero-Trust audit, profiling, and debt -- `tasks/15-retro-core-runtime.md` -- G14 -> G15 -- `scenarios/15-retro-core-runtime.feature`
  Bad paths: see task file (`TZ.md` NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 16 Core Editor & Search 100%: `buffer`, `editfns`, `marker`, `intervals`, `undo`, `search`, `regex`, `syntax` -- `tasks/16-core-editor-search-parity.md` -- G15 -> G16 -- `scenarios/16-core-editor-search-parity.feature`
  Bad paths: see task file (`TZ.md` FR-03, FR-04, NFR-01, NFR-03, NFR-05, NFR-06, NFR-10).
- [x] 17 Core OS, Codings & Formats 100%: `fileio`, `process`, `coding`, `charset`, `inotify`, `json`, `zlib`, `sqlite`, `emacs-module` -- `tasks/17-core-os-formats-parity.md` -- G15 -> G17 -- `scenarios/17-core-os-formats-parity.feature`
  Bad paths: see task file (`TZ.md` FR-03, FR-05, FR-10, NFR-01, NFR-03, NFR-04, NFR-06, NFR-10).
- [x] 18 RETRO-2 (Core Editor + OS): course reassessment, Zero-Trust audit, profiling, and regressions -- `tasks/18-retro-core-editor-os.md` -- G16, G17 -> G18 -- `scenarios/18-retro-core-editor-os.feature`
  Bad paths: see task file (`TZ.md` NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 19 Pure Elisp verification: `emacs/test/lisp/emacs-lisp/*-tests.el` (1,161 unmodified ERT) -- `tasks/19-core-pure-elisp-corpus.md` -- G18 -> G19 -- `scenarios/19-core-pure-elisp-corpus.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, FR-11, NFR-01, NFR-03, NFR-06, NFR-10).
- [x] 20 WAVE-EXIT Core Checkpoint: end-to-end core acceptance, honest `bench-gate`, owner report -- `tasks/20-wave-exit-core-checkpoint.md` -- G19 -> G20 -- `scenarios/20-wave-exit-core-checkpoint.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-07, FR-10, FR-11, NFR-01, NFR-03, NFR-06, NFR-07, NFR-10).
- [x] 21 Core eval_spill & eval_builtin_inner parity (aliases, :success, SymWithPos, bt_frames) -- `tasks/21-core-eval-spill-parity.md` -- G20 -> G21 -- `scenarios/21-core-eval-spill-parity.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-11, NFR-01, NFR-05).
- [x] 22 Core read-positioning-symbols uninterned (#:foo/#_foo) & char-literal reader parity -- `tasks/22-core-reader-sympos-uninterned.md` -- G20 -> G22 -- `scenarios/22-core-reader-sympos-uninterned.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-11, NFR-01).
- [x] 23 Core SQLite UPSERT (ON CONFLICT DO UPDATE) & multisession-tests.el 5/5 parity -- `tasks/23-core-sqlite-upsert-multisession.md` -- G20 -> G23 -- `scenarios/23-core-sqlite-upsert-multisession.feature`
  Bad paths: see task file (`TZ.md` FR-05, FR-11, NFR-01, NFR-04).
- [x] 24 RETRO-3 (Sterile Core Batch A): release build, bench_gate, Zero-Trust & regression audit -- `tasks/24-retro-3-sterile-core-batch-a.md` -- G21, G22, G23 -> G24 -- `scenarios/24-retro-3-sterile-core-batch-a.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-05, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 25 Core bytecode stack-set & lexbind parity (bytecomp-tests-lexbind) -- `tasks/25-core-bytecomp-stack-set-lexbind.md` -- G24 -> G25 -- `scenarios/25-core-bytecomp-stack-set-lexbind.feature`
  Bad paths: see task file (`TZ.md` FR-02, FR-11, NFR-01, NFR-03).
- [x] 26 Core bytecomp resolve_fun SymWithPos, byte-op-error-backtrace & fun-value-as-head -- `tasks/26-core-bytecomp-sympos-backtrace-head.md` -- G25 -> G26 -- `scenarios/26-core-bytecomp-sympos-backtrace-head.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, FR-11, NFR-01).
- [x] 27 Core function-put, function-attributes, mountpoint & gv-tests.el 10/10 (bytecomp 111/111) -- `tasks/27-core-bytecomp-gv-function-put-100.md` -- G26 -> G27 -- `scenarios/27-core-bytecomp-gv-function-put-100.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, FR-05, FR-11, NFR-01).
- [x] 28 RETRO-4 (Bytecomp 100% & gv): release build, bench_gate, README 100% & Zero-Trust audit -- `tasks/28-retro-4-bytecomp-100-and-gv.md` -- G27 -> G28 -- `scenarios/28-retro-4-bytecomp-100-and-gv.feature`
  Bad paths: see task file (`TZ.md` FR-02, FR-11, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 29 Core macroexp (6/6), cconv (18/18) & nadvice (13/13) closure/advice parity -- `tasks/29-core-macroexp-cconv-nadvice-100.md` -- G28 -> G29 -- `scenarios/29-core-macroexp-cconv-nadvice-100.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, FR-11, NFR-01).
- [x] 30 Core cl-macs (79/79), cl-seq (61/61) & cl-generic Core parity -- `tasks/30-core-cl-macs-seq-generic-100.md` -- G28 -> G30 -- `scenarios/30-core-cl-macs-seq-generic-100.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-11, NFR-01).
- [x] 31 Core eieio-tests.el (46/46) Record type-error & cl-struct/oclosure parity -- `tasks/31-core-eieio-record-dispatch-100.md` -- G28 -> G31 -- `scenarios/31-core-eieio-record-dispatch-100.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-11, NFR-01).
- [x] 32 RETRO-5 (Core Stdlib & EIEIO): release build, bench_gate, Zero-Trust & regression audit -- `tasks/32-retro-5-core-stdlib-eieio.md` -- G29, G30, G31 -> G32 -- `scenarios/32-retro-5-core-stdlib-eieio.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, FR-11, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 33 Core syntax (1/1), lisp (36/36) & lisp-mode (25/25) parse-partial-sexp parity -- `tasks/33-core-syntax-lisp-mode-100.md` -- G32 -> G33 -- `scenarios/33-core-syntax-lisp-mode-100.feature`
  Bad paths: see task file (`TZ.md` FR-03, FR-04, FR-11, NFR-01).
- [x] 34 Core pp (5/5), unsafep (5/5) & copyright (4/4) printer/editing parity -- `tasks/34-core-pp-unsafep-copyright-100.md` -- G32 -> G34 -- `scenarios/34-core-pp-unsafep-copyright-100.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-03, FR-04, FR-11, NFR-01).
- [x] 35 Core track-changes (1/1) & before/after-change-functions hook parity -- `tasks/35-core-track-changes-hooks-100.md` -- G32 -> G35 -- `scenarios/35-core-track-changes-hooks-100.feature`
  Bad paths: see task file (`TZ.md` FR-03, FR-11, NFR-01).
- [x] 36 WAVE-EXIT Sterile Core 100%: 100% Core src-tests & pure-Elisp corpus, honest bench_gate, owner demo -- `tasks/36-wave-exit-sterile-core-100.md` -- G33, G34, G35 -> G36 -- `scenarios/36-wave-exit-sterile-core-100.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-07, FR-10, FR-11, NFR-01, NFR-02, NFR-03, NFR-05, NFR-06, NFR-07, NFR-08, NFR-10).
- [x] 37 TUI keymap.c primitives & keymap-tests.el 100% parity -- `tasks/37-tui-keymap-primitives.md` -- G36 -> G37 -- `scenarios/37-tui-keymap-primitives.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-11, NFR-01, NFR-02).
- [x] 38 TUI keyboard.c & kbd primitives (keyboard-tests.el / kbd-tests.el 100%) -- `tasks/38-tui-keyboard-input-primitives.md` -- G36 -> G38 -- `scenarios/38-tui-keyboard-input-primitives.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-11, NFR-01, NFR-02).
- [x] 39 TUI minibuf.c & completion primitives (minibuf-tests.el 100%) -- `tasks/39-tui-minibuf-completion-primitives.md` -- G36 -> G39 -- `scenarios/39-tui-minibuf-completion-primitives.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-11, NFR-01, NFR-02).
- [x] 40 RETRO-6 (TUI Input/Keymap/Minibuf): release build, bench_gate & Zero-Trust audit -- `tasks/40-retro-6-tui-input-keymap-minibuf.md` -- G37, G38, G39 -> G40 -- `scenarios/40-retro-6-tui-input-keymap-minibuf.feature`
  Bad paths: see task file (`TZ.md` FR-06, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 41 TUI window.c & frame.c primitives (window-tests.el / frame-tests.el 100%) -- `tasks/41-tui-window-frame-primitives.md` -- G40 -> G41 -- `scenarios/41-tui-window-frame-primitives.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-11, NFR-01, NFR-02).
- [x] 42 TUI xdisp.c, dispnew.c, indent.c & bidi.c primitives (bidi-tests.el / xdisp-tests.el 100%) -- `tasks/42-tui-xdisp-indent-bidi-primitives.md` -- G40 -> G42 -- `scenarios/42-tui-xdisp-indent-bidi-primitives.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-11, NFR-01, NFR-02).
- [x] 43 TUI term.c, terminal.c, cm.c & terminfo primitives (term-tests.el 100%) -- `tasks/43-tui-term-terminal-terminfo-primitives.md` -- G40 -> G43 -- `scenarios/43-tui-term-terminal-terminfo-primitives.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-11, NFR-01, NFR-02).
- [x] 44 RETRO-7 (TUI Display/Window/Term): full TUI judge --strict, bench_gate & Zero-Trust audit -- `tasks/44-retro-7-tui-display-window-term.md` -- G41, G42, G43 -> G44 -- `scenarios/44-retro-7-tui-display-window-term.feature`
  Bad paths: see task file (`TZ.md` FR-06, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 45 TUI live interactive bloodmacs -nw command-loop over Vm (remove cli/tty_app.blood stub) -- `tasks/45-tui-live-nw-command-loop.md` -- G44 -> G45 -- `scenarios/45-tui-live-nw-command-loop.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-07, FR-11, NFR-01, NFR-02, NFR-04).
- [x] 46 TUI unmodified startup.el, package.el, use-package.el, straight.el & TUI emacs-lisp tests -- `tasks/46-tui-packages-and-remaining-elisp-tests.md` -- G45 -> G46 -- `scenarios/46-tui-packages-and-remaining-elisp-tests.feature`
  Bad paths: see task file (`TZ.md` FR-07, FR-08, FR-11, NFR-01).
- [x] 47 TUI internal unmodified Doom Emacs -nw gate (doom sync/doctor/-nw & subprocess bench_gate) -- `tasks/47-tui-doom-emacs-nw-internal-gate.md` -- G46 -> G47 -- `scenarios/47-tui-doom-emacs-nw-internal-gate.feature`
  Bad paths: see task file (`TZ.md` FR-08, FR-09, FR-11, NFR-01, NFR-03).
- [x] 48 WAVE-EXIT TUI Checkpoint: 100% TUI src-tests, live -nw, packages, Doom -nw & bench_gate, owner demo -- `tasks/48-wave-exit-tui-checkpoint.md` -- G47 -> G48 -- `scenarios/48-wave-exit-tui-checkpoint.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-07, FR-08, FR-09, FR-11, NFR-01, NFR-02, NFR-03, NFR-07, NFR-10).
- [x] 49 UI Linux pgtk GUI (Wayland/X11) + xfaces + font + image primitives -- `tasks/49-ui-linux-pgtk-faces-fonts-images.md` -- G48 -> G49 -- `scenarios/49-ui-linux-pgtk-faces-fonts-images.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-12, NFR-01, NFR-02).
- [!] 50 UI native Elisp compilation (comp.c) & bench_gate --strict-all 66/66 < 1.0x -- `tasks/50-ui-native-comp-strict-bench.md` -- G48 -> G50 -- `scenarios/50-ui-native-comp-strict-bench.feature`
  Bad paths: see task file (`TZ.md` FR-02, FR-10, NFR-01, NFR-03).
- [x] 51 UI treesit.c, --daemon / emacsclient, D-Bus & lib-src tools -- `tasks/51-ui-treesit-daemon-dbus-libsrc.md` -- G48 -> G51 -- `scenarios/51-ui-treesit-daemon-dbus-libsrc.feature`
  Bad paths: see task file (`TZ.md` FR-05, FR-07, FR-12, NFR-01, NFR-04).
- [ ] 52 RETRO-8 (UI, Native Comp & Daemon): full 1,516 DEFUN judge --all --strict & Zero-Trust audit -- `tasks/52-retro-8-ui-gui-comp-daemon.md` -- G49, G50, G51 -> G52 -- `scenarios/52-retro-8-ui-gui-comp-daemon.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-10, FR-12, NFR-01, NFR-03, NFR-09, NFR-10).
- [ ] 53 UI full emacs/test/ corpus (6,914 ERT unmodified) & PGO/LTO release optimization -- `tasks/53-ui-full-emacs-test-corpus-pgo.md` -- G52 -> G53 -- `scenarios/53-ui-full-emacs-test-corpus-pgo.feature`
  Bad paths: see task file (`TZ.md` FR-11, NFR-01, NFR-03, NFR-06, NFR-08).
- [ ] 55 WAVE-EXIT UI Checkpoint & Final Cutover: 6,914 ERT, --strict-all < 1.0x, rollback & release -- `tasks/55-wave-exit-ui-final-cutover.md` -- G53, G54, G59 -> G55 -- `scenarios/55-wave-exit-ui-final-cutover.feature`
  Bad paths: see task file (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
- [x] 56 UI native Linux PGTK C-bridge (GTK3/Cairo/Pango/HarfBuzz) & live Wayland/X11 window lifecycle -- `tasks/56-ui-native-pgtk-gtk3-window-lifecycle.md` -- G49 -> G56 -- `scenarios/56-ui-native-pgtk-gtk3-window-lifecycle.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-12, NFR-01, NFR-02).
- [x] 57 UI native PGTK glyph/face/font/ligature/image/fringe & childframe renderer -- `tasks/57-ui-native-pgtk-cairo-pango-renderer-childframe.md` -- G56 -> G57 -- `scenarios/57-ui-native-pgtk-cairo-pango-renderer-childframe.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-12, NFR-01, NFR-02).
- [x] 58 UI native PGTK keyboard/mouse/scroll/clipboard/IME input & live daemon/emacsclient -c -- `tasks/58-ui-native-pgtk-input-clipboard-ime-daemon.md` -- G57 -> G58 -- `scenarios/58-ui-native-pgtk-input-clipboard-ime-daemon.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-08, FR-12, NFR-01).
- [ ] 59 RETRO-9 (Live PGTK GUI & Full GNU Emacs 32.0.50 Readiness Audit) -- `tasks/59-retro-9-live-pgtk-gui-full-readiness-audit.md` -- G53, G54, G58 -> G59 -- `scenarios/59-retro-9-live-pgtk-gui-full-readiness-audit.feature`
  Bad paths: see task file (`TZ.md` FR-06, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-08).
- [x] 60 Anti-theater audit of closed TUI/GUI gates (45,47,48,56-58) and README birth defects -- `tasks/60-probe-anti-theater-audit.toml` -- G48 -> G60 -- inline fail_cases
  Bad paths: Closing Waves 2 and 3 on batch unit tests hid 6/10 interactive Doom -nw failures and 5 unimplemented README birth defects. (`TZ.md` FR-06, FR-09, FR-12, NFR-01, NFR-10).
- [x] 61 Design 3-layer Real User Judge (GUARD + TARGET + BENCH) and planted-bad calibration -- `tasks/61-probe-real-user-judge-design.toml` -- G60 -> G61 -- inline fail_cases
  Bad paths: Oracle artifacts/oracle/install/bin/emacs was compiled without GTK3/X11 and errors on set-fringe-mode in user Doom config; judge design must cleanly pair GNU Emacs 32.0.50 (core/batch/vanilla -nw) with system /usr/bin/emacs 31.1 (full GTK3 Doom oracle). (`TZ.md` FR-06, FR-09, NFR-01, NFR-03, NFR-10).
- [x] 62 Extend tui-smoke-suite.py to 15+ scenarios with system Emacs Doom oracle and --planted-bad calibration -- `tasks/62-impl-calibrate-tui-smoke-judge.toml` -- G61 -> G62 -- inline fail_cases
  Bad paths: Planted bad binary or injected failure in --planted-bad mode; Missing binary path passed via --bloodmacs /nonexistent (`TZ.md` FR-06, FR-09, NFR-01, NFR-10).
- [x] 63 Root-cause probe of bdoom doctor (:all) crash and straight 9-package startup rebuilds -- `tasks/63-probe-doctor-and-straight-root-cause.toml` -- G60 -> G63 -- inline fail_cases
  Bad paths: Guessing why straight triggers byte-recompile-directory (e.g. assuming mtime vs symlink vs file-attributes precision vs straight build-cache) wastes impl cycles; must trace actual Elisp predicates live. (`TZ.md` FR-05, FR-08, FR-09, NFR-01).
- [x] 64 RETRO-W0: audit reopened debt, calibrated Real User Judge, and Helium PoC #1 3-axis score -- `tasks/64-gate-retro-w0-judge-and-helium-poc.toml` -- G62, G63 -> G64 -- inline fail_cases
  Bad paths: Never scale worker delegation without grading PoC #1 on all 3 Zero-Trust axes (code quality, runtime speed, oracle parity). (`TZ.md` FR-06, FR-09, NFR-01, NFR-09, NFR-10).
- [x] 65 WAVE-EXIT 0: freeze Real User Judge contract and unlock Wave 1 performance execution -- `tasks/65-gate-wave-exit-0.toml` -- G64 -> G65 -- inline fail_cases
  Bad paths: Entering Wave 1 without a frozen calibrated baseline risks repeating batch-only green illusions. (`TZ.md` FR-06, FR-09, NFR-01, NFR-03, NFR-07, NFR-10).
- [x] 66 Wave 1 performance design and p50/p99 baseline (reader, Vm.equal, .bdmp, BcCache, comp, kill-emacs-hook) -- `tasks/66-probe-wave1-perf-design.toml` -- G65 -> G66 -- inline fail_cases
  Bad paths: Every hot-path change must keep exact Elisp semantics (100k nesting in reader, cycle-safe & multibyte/unibyte parity in Vm.equal, clean recursive-unwind BcCache pooling, zero trusted-content global pollution in .bdmp). (`TZ.md` FR-01, FR-02, FR-07, FR-10, NFR-03).
- [x] 67 Eliminate 15 GiB ReadFrame over-allocation in core/runtime/reader.blood:1457 -- `tasks/67-impl-fix-reader-frame-overallocation.toml` -- G66 -> G67 -- inline fail_cases
  Bad paths: Malformed unbalanced parentheses and 10,000-level deep nested list; Form-by-form reading of large Elisp files (seq.el, doom CLI) (`TZ.md` FR-01, NFR-01, NFR-03, NFR-05).
- [x] 68 Add zero-alloc fast path to Vm.equal in core/runtime/gc.blood:1698 -- `tasks/68-impl-zero-alloc-vm-equal-fastpath.toml` -- G66 -> G68 -- inline fail_cases
  Bad paths: Non-ASCII unibyte vs multibyte strings with identical raw bytes and bisimilar cyclic cons lists; Tight string equality loop (assoc/member over coding systems) (`TZ.md` FR-01, NFR-01, NFR-03, NFR-05).
- [x] 69 Bake bloodmacs--dump-post-inited into bloodmacs.bdmp to cut cold start below 10 ms (<= 0.65x) -- `tasks/69-impl-bake-dump-post-init.toml` -- G68 -> G69 -- inline fail_cases
  Bad paths: Launched outside repository (/tmp) with custom TMPDIR or without EMACSDATA (`TZ.md` FR-07, NFR-01, NFR-03).
- [x] 70 RETRO-W1A: before/after profile of reader, Vm.equal, and baked .bdmp plus regression audit -- `tasks/70-gate-retro-w1a-alloc-and-coldstart.toml` -- G67, G69 -> G70 -- inline fail_cases
  Bad paths: Record exact before/after p50 wall time, instructions, and heap MiB from blood profile --against --alloc on the rebuilt release binary. (`TZ.md` FR-01, FR-07, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 71 Reuse pooled pop_bc_cache in exec_bytecode (core/runtime/bytecode.blood:12832) -- `tasks/71-impl-pool-bccache-exec-bytecode.toml` -- G70 -> G71 -- inline fail_cases
  Bad paths: Nested top-level (byte-code ...) signaling an error 200 times in a row (`TZ.md` FR-02, NFR-01, NFR-03, NFR-05).
- [x] 72 Gate fake LIMPLE AOT native-comp behind BLOODMACS_ENABLE_LIMPLE_COMP=1 until real x86-64 AOT exists -- `tasks/72-impl-gate-limple-native-comp-default.toml` -- G70 -> G72 -- inline fail_cases
  Bad paths: Default run without BLOODMACS_ENABLE_LIMPLE_COMP; Opt-in run with BLOODMACS_ENABLE_LIMPLE_COMP=1 (`TZ.md` FR-09, FR-10, NFR-01, NFR-03).
- [x] 73 Execute kill-emacs-hook in subr_kill_emacs (core/runtime/subr_data.blood:1823) for straight/savehist/recentf persistence -- `tasks/73-impl-run-kill-emacs-hook.toml` -- G70 -> G73 -- inline fail_cases
  Bad paths: A function inside kill-emacs-hook signals an error or recursively calls (kill-emacs 0); A hook function writes persistence state before exit (matching straight/savehist) (`TZ.md` FR-01, FR-07, FR-08, FR-09, NFR-01).
- [x] 74 Include exact predicate symbol in wrong-type-argument signals (subr_fns.blood, load.blood, subr_data.blood) -- `tasks/74-impl-wrong-type-argument-predicates.toml` -- G71, G72 -> G74 -- inline fail_cases
  Bad paths: Passing non-list :all to member/add-to-list or non-string to load (`TZ.md` FR-01, FR-09, NFR-01).
- [x] 75 RETRO-W1B: profile all bdoom CLI workflows, verify kill-emacs-hook persistence, and 3-axis audit Helium 73-74 -- `tasks/75-gate-retro-w1b-cli-perf-and-review.toml` -- G73, G74, G77 -> G75 -- inline fail_cases
  Bad paths: Inspect Helium diffs on subr_data.blood, subr_fns.blood, and load.blood for Blood 0.0.22 idioms, zero non-Copy clones, and zero regressions. (`TZ.md` FR-01, FR-02, FR-08, FR-09, FR-10, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 76 WAVE-EXIT 1: bench_gate --strict-all 66/66 < 1.0x, cold-eval < 10 ms (<= 0.65x), and all bdoom CLI workflows faster than Emacs 32 -- `tasks/76-gate-wave-exit-1-perf-and-cli.toml` -- G98 -> G76 -- inline fail_cases
  Bad paths: Wave 2 leaf tasks are sliced ONLY after WAVE-EXIT 1 passes all release profiling, bench_gate --strict-all, and todo.py validate gates. (`TZ.md` FR-01, FR-02, FR-07, FR-08, FR-09, FR-10, NFR-01, NFR-03, NFR-07, NFR-10).
- [x] 77 Lazy atom ReadFrame + leading-paren reserve, lazy Set in Vm.equal_containers, and fast equal_including_props_impl -- `tasks/77-impl-reader-equal-bench-gate-polish.toml` -- G71 -> G77 -- inline fail_cases
  Bad paths: Deep 10,000 nested parens, cyclic cons lists, and strings with differing text properties (`TZ.md` FR-01, NFR-01, NFR-03, NFR-05).
- [x] 78 Gate call_slow_path BcCache lending to re-entrant callback subrs and single-pass push deep parens -- `tasks/78-impl-gate-bccache-lending-and-deep10k.toml` -- G75 -> G78 -- inline fail_cases
  Bad paths: Non-reentrant leaf subr loop inside bytecode vs re-entrant mapcar/load/macroexpand inside bytecode (`TZ.md` FR-01, FR-02, NFR-01, NFR-03).
- [x] 79 Wire pre/post-command-hook, tty-init pre-hooks, honest mode-line-format nil, and menu-bar in -nw -- `tasks/79-impl-nw-loop-hooks-modeline-menubar-tty-init.toml` -- G78 -> G79 -- inline fail_cases
  Bad paths: Buffer sets mode-line-format to nil (Doom *doom* dashboard) or pre-command-hook signals Quit (`TZ.md` FR-06, FR-07, FR-09, NFR-01).
- [x] 80 Populate all 62 missing built-in error-message plists and 4 missing error symbols (eliminate peculiar error) -- `tasks/80-impl-obarray-error-messages-and-missing-errors.toml` -- G78 -> G80 -- inline fail_cases
  Bad paths: Signaling user-error and search-failed and formatting with error-message-string (`TZ.md` FR-01, FR-09, NFR-01).
- [x] 81 Resolve standalone Escape in active minor/emulation maps before ESC-prefix (fix Evil Escape and C-x C-s) -- `tasks/81-impl-evil-escape-key-sequence-resolution.toml` -- G78 -> G81 -- inline fail_cases
  Bad paths: Emulation/minor-mode map binds [escape] or [27] to a command while global-map binds ESC to ESC-prefix (`TZ.md` FR-06, FR-09, NFR-01).
- [x] 82 Fix tui-smoke-suite.py Return/quit bugs and add live interactive magit, dired, org, treesit Doom scenarios -- `tasks/82-impl-tui-smoke-suite-calibration-and-modules.toml` -- G78 -> G82 -- inline fail_cases
  Bad paths: Planted broken binary in --planted-bad mode or Oracle failing any new Doom module scenario (`TZ.md` FR-06, FR-09, NFR-01, NFR-10).
- [x] 83 RETRO-P1: audit engine_parity_audit.py delta, live TUI smoke delta, and 3-axis Helium 79-82 score -- `tasks/83-gate-retro-p1-errors-hooks-escape.toml` -- G79, G80, G81, G82 -> G83 -- inline fail_cases
  Bad paths: Record exact before/after composite % from scripts/engine_parity_audit.py --with-live and reopen any regressions before advancing to Tasks 84-87. (`TZ.md` FR-01, FR-06, FR-09, NFR-01, NFR-09, NFR-10).
- [x] 84 Populate system-configuration-features (0/20->20/20), 7 missing frame-parameters, and multi-tty/tty-child-frames -- `tasks/84-impl-config-features-frame-params-features.toml` -- G83 -> G84 -- inline fail_cases
  Bad paths: Checking system-configuration-features for TREE_SITTER, SQLITE3, MODULES, CAIRO, GTK3, HARFBUZZ and default frame-parameters for background-mode/buffer-list/modeline (`TZ.md` FR-06, FR-07, FR-12, NFR-01).
- [x] 85 Reset dump-mode to nil post-dump and fix mismatched obarray defvars (command-error-function, terminal-frame, lisp-directory, font tables) -- `tasks/85-impl-dump-mode-nil-and-obarray-defvars.toml` -- G84 -> G85 -- inline fail_cases
  Bad paths: Cold launch from bloodmacs.bdmp checking dump-mode, command-error-function, terminal-frame, and lisp-directory (`TZ.md` FR-01, FR-07, NFR-01).
- [x] 86 Fix expand_path tilde fallback when HOME is unset (vc-tests) and TRAMP remote relative paths (eglot-tests 52/52) -- `tasks/86-impl-host-os-tilde-home-and-tramp-paths.toml` -- G83 -> G86 -- inline fail_cases
  Bad paths: Expanding ~/foo with HOME removed from process-environment and resolving relative path under TRAMP /mock: prefix (`TZ.md` FR-05, FR-11, NFR-01).
- [x] 87 Wire C-engine command/focus/window/frame hooks and real down-mouse-1 keymap dispatch in GUI loop -- `tasks/87-impl-gui-loop-hooks-and-lisp-mouse-events.toml` -- G83 -> G87 -- inline fail_cases
  Bad paths: GUI frame receives focus change, resize, command execution, or button-1 click on a button/link (`TZ.md` FR-06, FR-12, NFR-01).
- [x] 88 RETRO-P2: audit engine_parity_audit.py jump (config_features, frame_params, defvars, gui hooks, eglot/vc) and Helium 84-87 -- `tasks/88-gate-retro-p2-obarray-os-gui-hooks.toml` -- G85, G86, G87 -> G88 -- inline fail_cases
  Bad paths: Audit all 4 Helium tasks (84-87) on code quality, speed, and oracle parity before merging into unified redisplay. (`TZ.md` FR-05, FR-06, FR-11, FR-12, NFR-01, NFR-09, NFR-10).
- [x] 89 Wire fontified -> fontification-functions (jit-lock) and face/font-lock-face ANSI 256/truecolor in unified redisplay -- `tasks/89-impl-redisplay-fontified-jitlock-and-faces-nw.toml` -- G83 -> G89 -- inline fail_cases
  Bad paths: Buffer with unfontified viewport lines (jit-lock) and 19+ face property runs (*doom*) (`TZ.md` FR-06, FR-09, NFR-01, NFR-03).
- [x] 90 Implement non-image display property ((space :align-to/:width), string replacements) in unified redisplay -- `tasks/90-impl-redisplay-display-space-align-to-strings.toml` -- G89 -> G90 -- inline fail_cases
  Bad paths: Single space character with (display (space :align-to 21)) and button label with right-aligned shortcut string display property (`TZ.md` FR-06, FR-09, NFR-01, NFR-03).
- [x] 91 Implement overlays (before-string, after-string, face, priority, window) in unified redisplay -- `tasks/91-impl-redisplay-overlays-before-after-priority.toml` -- G101 -> G91 -- inline fail_cases
  Bad paths: Overlapping overlays with differing priority, window-local filter, and before-string/after-string properties (`TZ.md` FR-03, FR-06, FR-09, NFR-01).
- [x] 92 Implement invisible, line-prefix/wrap-prefix, window-margins, header-line-format, cursor-type and unify gui_loop onto redisplay -- `tasks/92-impl-redisplay-invisible-margins-and-gui-unify.toml` -- G91, G87 -> G92 -- inline fail_cases
  Bad paths: Buffer with invisible section reaching EOB and non-zero left/right window-margins (`TZ.md` FR-06, FR-09, FR-12, NFR-01).
- [ ] 93 RETRO-P3: live tui-smoke-suite 100% (Vanilla 9/9 + Doom 15/15 + magit/dired/org/treesit) and engine_parity_audit.py delta -- `tasks/93-gate-retro-p3-live-tui-100-and-audit.toml` -- G88, G92 -> G93 -- inline fail_cases
  Bad paths: Reopen any failing interactive scenario immediately before moving to final Wave 2 performance signoff. (`TZ.md` FR-06, FR-09, FR-12, NFR-01, NFR-09, NFR-10).
- [x] 94 Lazy read_elc_form stacks, zero-alloc scratch bytecode decoder, and surgical BcCache.sync_epochs invalidation -- `tasks/94-impl-elc-loader-scratch-decode-and-surgical-bccache.toml` -- G78 -> G94 -- inline fail_cases
  Bad paths: Mutating a closure's constant vector via aset between two calls to the same bytecode closure (`TZ.md` FR-02, NFR-01, NFR-03, NFR-05).
- [x] 95 Add inline x86-64 QOP_CONS and QOP_LIST1..4 bitmap freelist allocation to jit_x64.blood -- `tasks/95-impl-jit-x64-inline-cons-and-list-alloc.toml` -- G94 -> G95 -- inline fail_cases
  Bad paths: Tight byte-compiled loop allocating 500,000 cons cells triggering multiple GC cycles mid-loop (`TZ.md` FR-01, FR-02, NFR-01, NFR-03, NFR-05).
- [x] 96 Add direct QOP_CALL monomorphic IC in jit_x64.blood and split 3,675-line exec_bytecode_loop_inner into L1-resident hot core -- `tasks/96-impl-jit-x64-direct-call-ic-and-l1-bytecode-core.toml` -- G102 -> G96 -- inline fail_cases
  Bad paths: Redefining a hot JIT-called function via fset mid-loop and hitting max-lisp-eval-depth in mutual recursion (`TZ.md` FR-02, NFR-01, NFR-03, NFR-05).
- [!] 97 Fast single-pass .el->QuickCode for cold .el load and flat mmap .bdmp v2 string/veclike arena (cold-eval < 3.5 ms) -- `tasks/97-impl-fast-el-load-and-flat-mmap-bdmp-v2.toml` -- G96 -> G97 -- inline fail_cases
  Bad paths: Mutating a string loaded from bloodmacs.bdmp via aset and verifying corrupted .bdmp checksum rejection (`TZ.md` FR-01, FR-02, FR-07, NFR-01, NFR-03).
- [x] 98 Close remaining bench_gate tails to 66/66 < 1.0x and eliminate warm bdoom nw startup straight rebuilds (< 1000 ms) -- `tasks/98-impl-bench-gate-66-of-66-and-fast-doom-boot.toml` -- G96, G86 -> G98 -- inline fail_cases
  Bad paths: Planted slowdown in bench_gate --planted-slow and warm bdoom nw boot latency (`TZ.md` FR-03, FR-05, FR-08, FR-09, NFR-03).
- [ ] 99 RETRO-P4: full release profile (cold-eval, macroexpand, bytecomp, early-init, doom-version) and bench_gate 66/66 audit -- `tasks/99-gate-retro-p4-jit2-mmap-and-66-of-66.toml` -- G97, G98 -> G99 -- inline fail_cases
  Bad paths: Record paired ABBA PMU & alloc measurements against Oracle Emacs 32 on quiet CPU load. (`TZ.md` FR-01, FR-02, FR-07, NFR-01, NFR-03, NFR-09, NFR-10).
## Stage P1

- [ ] 54 UI cross-OS adapters (macOS Cocoa/NS & Windows W32) & rollback verification -- `tasks/54-ui-cross-os-macos-windows-adapters.md` -- G52 -> G54 -- `scenarios/54-ui-cross-os-macos-windows-adapters.feature`
  Bad paths: see task file (`TZ.md` FR-12, NFR-04, NFR-07, NFR-08).
