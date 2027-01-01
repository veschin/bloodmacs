# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage A0

- [x] 01 Behavior-first live pain stands and traces (bdoom sync, Vertico autocomplete, z m folding) -- `tasks/01-behavior-first-live-pain-stands-and-traces.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Auditing 80 C files alphabetically wastes tokens on rarely hit code and misses cross-file interactive seams; behavior-first tracing ensures Wave-0 slices target exact failing Vertico and z m chains. (`TZ.md` FR-05, FR-06, FR-09, NFR-01, NFR-03, NFR-10).
- [x] 02 Permanent 3-track differential audit engine (summary-first slicer, batch/stream/PTY-cursor judge, Evidence v2) -- `tasks/02-permanent-three-track-differential-audit-engine.toml` -- no deps -> G02 -- inline fail_cases
  Bad paths: Uncalibrated judge exits 0 on --planted-bad or misclassifies an Oracle-failing probe as a Bloodmacs defect; C slicer truncates large functions silently without recording omitted branches for Evidence v2 coverage (`TZ.md` FR-06, NFR-01, NFR-06, NFR-10).
- [x] 03 Build 4-layer 180-file compatibility manifest and 231 deterministic slices (src/*.c, src/*.h, lib-src/*.c, core lisp/*.el) -- `tasks/03-four-layer-180-file-manifest-and-slices.toml` -- G01, G02 -> G03 -- inline fail_cases
  Bad paths: Manifest omits any of the 4 compatibility layers (src/*.c, src/*.h, lib-src/*.c, core interface lisp/*.el) or drops active Linux DEFUN files (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-10, FR-11, FR-12, NFR-01, NFR-06, NFR-10).
- [x] 04 Stage 1: Parallel cheap-model fleet extraction of all 180 file passports (231 slices: FPs, contracts, probes, seams) -- `tasks/04-stage1-parallel-fleet-file-passports.toml` -- G03 -> G04 -- inline fail_cases
  Bad paths: Workers must NEVER read Bloodmacs code (zero visual confirmation bias) and every slice result must persist incrementally to disk so any transient worker failure retries cleanly without losing prior slices. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-10, FR-11, FR-12, NFR-01, NFR-06, NFR-10).
- [x] 05 RETRO-A0-1: Audit Stage 1 fleet completeness (180/180 files, 231/231 slices, schema & Evidence v2 integrity) -- `tasks/05-retro-a0-1-stage1-fleet-completeness.toml` -- G04 -> G05 -- inline fail_cases
  Bad paths: Catch any silent empty slices, missing layers, or probe-schema drift before feeding passports into Stage 2 reference architecture synthesis and Stage 3 differential judging. (`TZ.md` FR-01, FR-06, FR-07, FR-10, NFR-01, NFR-06, NFR-09, NFR-10).
- [x] 06 Stage 2 & 3: Synthesize reference Emacs 32 architecture, evaluate Bloodmacs M1..M8, and compute 3-track FP/contract diff -- `tasks/06-stage2-3-reference-arch-and-fp-contract-diff.toml` -- G05 -> G06 -- inline fail_cases
  Bad paths: Bloodmacs binary MUST be frozen at clean snapshot_w3 (main) with zero mixed development edits so the diff is 100% apples-to-apples. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-03, NFR-06, NFR-10).
- [x] 07 WAVE-EXIT A0 (Stage 4): Owner review of architecture & FP/contract diff and development backlog slicing -- `tasks/07-wave-exit-a0-stage4-dev-backlog-slice.toml` -- G06 -> G07 -- `scenarios/v3-a0-differential-audit-gate.feature`
  Bad paths: Every sliced development task in Stage 4 MUST map directly to a verified architectural or contract gap in full_diff_ledger.json (zero speculative tasks). (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
## Stage D1

- [x] 08 C1: Live --batch PTY streaming, posix_spawn+Poll call-process, and CP-09 getenv-internal -- `tasks/08-d1-c1-batch-streaming-callproc-cp09.toml` -- G07 -> G08 -- inline fail_cases
  Bad paths: Batch stdout buffers until CLI arg completion (0.0 ms PTY spread); getenv-internal returns nil instead of t for negative custom ENV entries (`TZ.md` FR-05, FR-07, FR-09, NFR-01, NFR-03, NFR-05).
- [x] 09 C3: Window/frame geometry parity (window-text-height, set-frame-width, minibuf PTY contents, window errors) -- `tasks/09-d1-c3-window-frame-minibuf-geometry.toml` -- G07 -> G09 -- inline fail_cases
  Bad paths: window-text-height returns 22 instead of Oracle 23 on default batch/TTY frame; set-frame-width on TTY root frame fails to signal 'Cannot set width of tty root frame' (`TZ.md` FR-06, NFR-01, NFR-03, NFR-05).
- [x] 10 C4: Folding ellipsis, invisible+display overlays, org-modern, line-number gutter, and XD-09/KM-03 cursor parity -- `tasks/10-d1-c4-folding-ellipsis-display-and-cursor.toml` -- G07 -> G10 -- inline fail_cases
  Bad paths: Minibuffer with expanded multi-line or hook-updated after-string places cursor on wrong (row, col) (XD-09/KM-03); Custom string ellipsis in buffer-invisibility-spec or display prop on invisible overlay collapses to hardcoded '...' (`TZ.md` FR-06, NFR-01, NFR-03, NFR-05).
- [x] 11 RETRO-D1-1: Sequential release build & Zero-Trust audit of D1-B1 (Tasks 08, 09, 10) -- `tasks/11-retro-d1-1-audit-batch-b1.toml` -- G08, G09, G10 -> G11 -- inline fail_cases
  Bad paths: Verify zero FD 1 GUI leak after batch streaming changes, zero regression in 28.75 MiB JSON redisplay latency, and exact cursor parity on XD-09/KM-03. (`TZ.md` FR-05, FR-06, FR-07, FR-09, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 12 C2: Vertico file completion (completion-regexp-list in dired/fileio), file-attributes-lessp, and file-system-info -- `tasks/12-d1-c2-vertico-file-completion-dired-fileio.toml` -- G11 -> G12 -- inline fail_cases
  Bad paths: file-name-all-completions and read-file-name-internal ignore completion-regexp-list (breaks Vertico + Orderless C-x C-f); file-system-info returns nil instead of (TOTAL FREE AVAIL) or file-attributes-lessp signals wrong-type-argument (`TZ.md` FR-05, FR-06, FR-09, NFR-01, NFR-03).
- [x] 13 WAVE-EXIT D1: Verify all 24 P0 defects (bdoom sync, Vertico, z m) and 5-axis Pareto gate vs snapshot_w3 -- `tasks/13-wave-exit-d1-p0-ux-gate.toml` -- G12 -> G13 -- `scenarios/v3-d1-p0-ux-parity-gate.feature`
  Bad paths: Re-verify every P0 cluster (C1..C4) directly via ./artifacts/tools/bloodmacs and capture artifacts/audit/snapshot_d1.json before unlocking Wave D2. (`TZ.md` FR-05, FR-06, FR-07, FR-09, NFR-01, NFR-03, NFR-05, NFR-07, NFR-09, NFR-10).
## Stage D2

- [x] 14 C5: M1 runtime, signal, obarray, garbage-collect-maybe, and bytecode error parity -- `tasks/14-d2-c5-doom-doctor-and-m1-runtime-parity.toml` -- G13 -> G14 -- inline fail_cases
  Bad paths: fmakunbound on nil/t returns nil instead of signaling setting-constant, or internal--obarray-buckets fails on global obarray; signal on undefined error symbol bypasses (error ...) handler or garbage-collect-maybe triggers prematurely on fresh startup (`TZ.md` FR-01, FR-02, FR-09, NFR-01, NFR-05).
- [x] 15 C6a: Text intervals default-text-properties, markers-in, category-table, composite-get-gstring, casefiddle -- `tasks/15-d2-c6a-intervals-markers-category-parity.toml` -- G13 -> G15 -- inline fail_cases
  Bad paths: get-char-property ignores default-text-properties or markers-in returns nil for active buffer markers (`TZ.md` FR-03, NFR-01, NFR-03, NFR-05).
- [x] 16 C7: Interactive callint prefix-arg PTY, keyboard-translate-table, event-convert-list, posn-point, x-popup-dialog -- `tasks/16-d2-c7-callint-keyboard-menu-parity.toml` -- G13 -> G16 -- inline fail_cases
  Bad paths: posn-point silently returns nil on non-list or x-popup-dialog crashes on invalid args (`TZ.md` FR-06, NFR-01, NFR-05).
- [x] 17 RETRO-D2-1: Sequential release build & Zero-Trust audit of D2-B1 (Tasks 14, 15, 16) -- `tasks/17-retro-d2-1-audit-batch-b1.toml` -- G14, G15, G16 -> G17 -- inline fail_cases
  Bad paths: Verify M1/M2 edits preserved 66/66 bench_gate --strict-all and zero GC root regressions. (`TZ.md` FR-01, FR-03, FR-06, FR-09, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 18 C6b: Coding & charset metadata parity (cp65001 alias, plists, priority list) and daemon-initialized error -- `tasks/18-d2-c6b-coding-charset-daemon-parity.toml` -- G17 -> G18 -- inline fail_cases
  Bad paths: coding-system-aliases for utf-8 omits cp65001 or daemon-initialized returns nil outside daemon mode (`TZ.md` FR-03, FR-07, NFR-01).
- [x] 19 C8: Populated frame-face-hash-table, face validation, dispnew state flags, overlay-arrow-variable-list, image defaults -- `tasks/19-d2-c8-faces-dispnew-images-parity.toml` -- G17 -> G19 -- inline fail_cases
  Bad paths: frame-face-hash-table is empty, internal-set-lisp-face-attribute ignores invalid attr type, or overlay-arrow-variable-list omits overlay-arrow-position (`TZ.md` FR-06, FR-12, NFR-01, NFR-05).
- [x] 20 WAVE-EXIT D2: Verify all 34 P1 defects (C5..C8) and 5-axis Pareto gate vs snapshot_d1 and snapshot_w3 -- `tasks/20-wave-exit-d2-p1-core-gate.toml` -- G18, G19 -> G20 -- `scenarios/v3-d2-p1-core-text-faces-gate.feature`
  Bad paths: Capture artifacts/audit/snapshot_d2.json and verify zero regressions across all 5 axes before unlocking Wave D3. (`TZ.md` FR-01, FR-02, FR-03, FR-06, FR-07, FR-09, FR-12, NFR-01, NFR-03, NFR-05, NFR-07, NFR-09, NFR-10).
## Stage D3

- [x] 21 C9: Object printer parity (#<process NAME>, #<frame NAME 0x...>, unibyte string print) -- `tasks/21-d3-c9-object-printer-parity.toml` -- G20 -> G21 -- inline fail_cases
  Bad paths: prin1-to-string on a live process prints #<process> without its process name (`TZ.md` FR-01, FR-05, FR-06, NFR-01).
- [x] 22 C10: Process, JSON, sound, serial, and dynamic C-module ABI validation parity -- `tasks/22-d3-c10-process-json-sound-module-validation.toml` -- G20 -> G22 -- inline fail_cases
  Bad paths: make-network-process accepts invalid args without host/service, or json/sound signal wrong error symbols (`TZ.md` FR-05, FR-10, FR-12, NFR-01).
- [x] 23 C11: PGTK argument guards, GTK3-Oracle M8 calibration (51 probes), and emacsclient daemon wire gate -- `tasks/23-d3-c11-pgtk-gtk3-oracle-and-emacsclient-gate.toml` -- G20 -> G23 -- inline fail_cases
  Bad paths: pgtk-set-monitor-scale-factor crashes in batch, pgtk-use-im-context is void, or emacsclient daemon roundtrip fails (`TZ.md` FR-07, FR-12, NFR-01, NFR-10).
- [x] 24 RETRO-D3-1: Sequential release build & Zero-Trust audit of D3-B1 (Tasks 21, 22, 23) -- `tasks/24-retro-d3-1-audit-batch-b1.toml` -- G21, G22, G23 -> G24 -- inline fail_cases
  Bad paths: Confirm all GUI checks ran strictly in headless Xvfb with 0-byte FD 1 stdout leak and zero bench_gate --strict-all regressions. (`TZ.md` FR-01, FR-05, FR-07, FR-10, FR-12, NFR-01, NFR-03, NFR-09, NFR-10).
- [x] 25 WAVE-EXIT D3: Full 180-file 4-layer re-audit, 5-axis Pareto gate vs snapshot_w3, and README sync -- `tasks/25-wave-exit-d3-full-parity-closure.toml` -- G24 -> G25 -- `scenarios/v3-d3-p2-printer-abi-gtk3-gate.feature`
  Bad paths: Every single cluster C1..C11 must pass directly against ./artifacts/tools/bloodmacs with 0 regressions vs snapshot_w3.json. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
## Stage D4

- [x] 26 D4.1: Permanent real-workload profiler, official elisp-benchmarks suite, and UI-stall/Peak-RAM baseline -- `tasks/26-d4-real-workload-profiler-and-baseline.toml` -- G25 -> G26 -- inline fail_cases
  Bad paths: Profiler gate fails to catch a regression in latency, Peak RSS, or interactive UI stall (> 16 ms); Child Peak RSS is inflated by parent Python fork HWM inheritance (false identical RSS across tiny and large children); A benchmark passes with wrong/truncated output or skips checksum parity vs Oracle GNU Emacs 32.0.50 (`TZ.md` FR-06, FR-09, NFR-01, NFR-03, NFR-07, NFR-08, NFR-09, NFR-10).
- [x] 27 WAVE-EXIT D4.1: Review real-workload profile + PoC-X/PoC-Y and slice prioritized D4.2..D4.5 tasks -- `tasks/27-wave-exit-d4-1-profile-review-and-slice.toml` -- G26 -> G27 -- `scenarios/v4-d4-1-real-profiler-gate.feature`
  Bad paths: Never slice speculative engine rewrites before the D4.1 profiling report and PoC-X/PoC-Y confirm exact bottlenecks and thread-safety seams. (`TZ.md` FR-06, FR-09, NFR-01, NFR-03, NFR-07, NFR-08, NFR-09, NFR-10).
## Stage D4-2

- [x] 28 D4.2: Formally verified 8-core scheduler, COW revision registry, and pkg/verify TLA+ gate -- `tasks/28-d4-2-verified-scheduler-pool-and-task-registry.toml` -- G27 -> G28 -- inline fail_cases
  Bad paths: Lost wakeup, stale COW snapshot overwrite, or leaked active task counter slips into scheduler transitions (`TZ.md` FR-05, FR-06, FR-07, NFR-01, NFR-03, NFR-05, NFR-09, NFR-10).
- [x] 29 D4.2: Zero-alloc 8ms preemption safe-points in bytecode VM, evaluator, and OSR-JIT (PoC-X) -- `tasks/29-d4-2-8ms-elisp-and-jit-preemption-safepoints.toml` -- G27 -> G29 -- inline fail_cases
  Bad paths: Live C-g during an interpreted or OSR-JIT loop is ignored or corrupts specpdl/save-excursion/match-data (`TZ.md` FR-01, FR-02, FR-06, NFR-01, NFR-03, NFR-05).
- [x] 30 D4.2: Emacs-style [⟳ N] mode-line indicator, *Tasks* buffer, TTY typeahead ring, and 8ms Wayland pump -- `tasks/30-d4-2-progress-indicator-tasks-buffer-and-8ms-ui-pump.toml` -- G27 -> G30 -- inline fail_cases
  Bad paths: Progress micro-pump leaks ANSI bytes to FD 1 in GUI mode or drops user keystrokes typed during a long command (`TZ.md` FR-06, FR-12, NFR-01, NFR-05, NFR-10).
- [x] 31 WAVE-EXIT D4.2 + RETRO: Integrate scheduler, 8ms preemption, pkg/verify CI, and progress UI -- `tasks/31-wave-exit-d4-2-scheduler-preemption-gate.toml` -- G28, G29, G30 -> G31 -- `scenarios/v4-d4-2-scheduler-preemption-gate.feature`
  Bad paths: Sequential release build ONLY (BLOOD_JOBS=4 BLOOD_THREADS=4 nice -n 19); verify hot loop overhead < 2% and live PTY C-g aborts in < 20 ms. (`TZ.md` FR-01, FR-02, FR-05, FR-06, FR-07, FR-12, NFR-01, NFR-03, NFR-05, NFR-09, NFR-10).
## Stage D4-3

- [x] 32 D4.3: Auto-GC in hot loops, Cons slab hysteresis fix, and zero-copy Unix LF file loading -- `tasks/32-d4-3-auto-gc-loop-hygiene-and-zero-copy-file-open.toml` -- G31 -> G32 -- inline fail_cases
  Bad paths: Auto-GC fails to fire during tight allocating loops or 50 MiB Unix file open still copies buffer 5x (`TZ.md` FR-01, FR-03, FR-05, NFR-01, NFR-03, NFR-05).
- [x] 33 D4.3: Lazy AVX-512 (u8x64) structural tape + SoA JSON/LSP engine with transparent Elisp facade -- `tasks/33-d4-3-lazy-avx512-soa-json-lsp-engine.toml` -- G31 -> G33 -- inline fail_cases
  Bad paths: Lazy JSON facade breaks puthash/maphash/equal semantics or still allocates > 65 MiB on 10 MiB LSP JSON (`TZ.md` FR-01, FR-09, FR-10, NFR-01, NFR-03, NFR-05).
- [x] 34 D4.3: Fast bignum arithmetic (pidigits), closures (map-closure), and records/structs (dhrystone, pack-unpack) -- `tasks/34-d4-3-bignum-closure-and-record-vm-hotspots.toml` -- G31 -> G34 -- inline fail_cases
  Bad paths: pidigits still times out or dhrystone/map-closure/pack-unpack remain slower than Oracle Emacs 32 (`TZ.md` FR-01, FR-02, NFR-01, NFR-03).
- [x] 35 WAVE-EXIT D4.3 + RETRO: Verify Auto-GC RAM fix, lazy AVX-512 JSON/LSP, and 14/14 elisp-benchmarks < 1.0x -- `tasks/35-wave-exit-d4-3-memory-json-vm-gate.toml` -- G32, G33, G34 -> G35 -- `scenarios/v4-d4-3-memory-json-vm-gate.feature`
  Bad paths: Conduct explicit RETRO checking live bdoom -nw peak RAM and startup latency before proceeding to Wave D4.4. (`TZ.md` FR-01, FR-02, FR-03, FR-05, FR-09, FR-10, NFR-01, NFR-03, NFR-05, NFR-09, NFR-10).
## Stage D4-4

- [x] 36 D4.4: AVX-512 (u8x64) structural line/heading/UTF-8 index over 2-segment gap buffer with 8-core rebuild -- `tasks/36-d4-4-avx512-structural-buffer-line-heading-index.toml` -- G35 -> G36 -- inline fail_cases
  Bad paths: Buffer edit leaves stale line/heading index or moves the gap on scan (`TZ.md` FR-03, NFR-01, NFR-03, NFR-05).
- [x] 37 D4.4: AVX-512 search acceleration and O(N^2) overlay/interval elimination for instant 250k-line z m -- `tasks/37-d4-4-avx512-search-and-fast-overlay-interval-zm-folding.toml` -- G35 -> G37 -- inline fail_cases
  Bad paths: 250k-line org-overview (z m) still exhibits O(N^2) multi-second freeze (`TZ.md` FR-03, FR-04, FR-06, NFR-01, NFR-03).
- [x] 38 WAVE-EXIT D4.4 + RETRO: Verify AVX-512 buffer engine, instant 250k-line z m, and zero regressions -- `tasks/38-wave-exit-d4-4-avx512-buffer-zm-gate.toml` -- G36, G37 -> G38 -- `scenarios/v4-d4-4-avx512-buffer-zm-gate.feature`
  Bad paths: Verify zero regression on L3 500 KiB gap cliff and 28.75 MiB JSON viewport redisplay. (`TZ.md` FR-03, FR-04, FR-06, NFR-01, NFR-03, NFR-09, NFR-10).
## Stage D4-5

- [ ] 39 D4.5: Close all 9 PoC-Y C-bridge thread-safety blockers (JIT slab, child env, dlopen, SQLite, SIGPIPE) -- `tasks/39-d4-5-c-bridge-thread-safety-poc-y-blockers.toml` -- G38 -> G39 -- inline fail_cases
  Bad paths: Concurrent 8-thread Vm execution triggers data race or crash in JIT slab, child env, dlopen, or SQLite bridge (`TZ.md` FR-05, FR-07, FR-10, NFR-01, NFR-05).
- [ ] 40 D4.5: 8-core in-process compilation (.elc/.eln) and autoload scanning over shared read-only .bdmp -- `tasks/40-d4-5-8core-inprocess-shared-bdmp-compile-and-autoloads.toml` -- G38 -> G40 -- inline fail_cases
  Bad paths: Parallel compilation produces non-deterministic or divergent .elc/loaddefs output or collides on temp files (`TZ.md` FR-02, FR-08, FR-09, NFR-01, NFR-03).
- [ ] 41 D4.5: Built-in Zero-Fork Git fast path (rev-parse/symbolic-ref) and parallel file walk accelerator -- `tasks/41-d4-5-zero-fork-git-and-parallel-file-walk.toml` -- G38 -> G41 -- inline fail_cases
  Bad paths: Zero-fork Git fast path returns wrong SHA-1 on packed-refs/detached HEAD or mishandles worktrees/GIT_DIR (`TZ.md` FR-05, FR-07, FR-09, NFR-01, NFR-03).
- [ ] 42 WAVE-EXIT D4 FINAL: Full next-gen verification, snapshot_d4 Pareto gate, live bdoom sync A/B, and README sync -- `tasks/42-wave-exit-d4-final-nextgen-gate.toml` -- G39, G40, G41 -> G42 -- `scenarios/v4-d4-5-final-d4-gate.feature`
  Bad paths: Zero hand-written slogans; every number in README.md and final report MUST come directly from d4_profile_final.json, snapshot_d4.json, and parity_report.sh. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
