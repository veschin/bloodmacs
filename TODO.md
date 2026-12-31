# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage A0

- [ ] 01 Behavior-first live pain stands and traces (bdoom sync, Vertico autocomplete, z m folding) -- `tasks/01-behavior-first-live-pain-stands-and-traces.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Auditing 80 C files alphabetically wastes tokens on rarely hit code and misses cross-file interactive seams; behavior-first tracing ensures Wave-0 slices target exact failing Vertico and z m chains. (`TZ.md` FR-05, FR-06, FR-09, NFR-01, NFR-03, NFR-10).
- [ ] 02 Permanent 3-track differential audit engine (summary-first slicer, batch/stream/PTY-cursor judge, Evidence v2) -- `tasks/02-permanent-three-track-differential-audit-engine.toml` -- no deps -> G02 -- inline fail_cases
  Bad paths: Uncalibrated judge exits 0 on --planted-bad or misclassifies an Oracle-failing probe as a Bloodmacs defect; C slicer truncates large functions silently without recording omitted branches for Evidence v2 coverage (`TZ.md` FR-06, NFR-01, NFR-06, NFR-10).
- [ ] 03 Fix confirmed bdoom sync and PoC B gaps (live --batch PTY streaming, posix_spawn+poll call-process, CP-09 getenv-internal) -- `tasks/03-fix-batch-streaming-call-process-and-getenv-cp09.toml` -- no deps -> G03 -- inline fail_cases
  Bad paths: Batch princ/message buffers output until CLI argument completion (0.0 ms PTY spread during external subprocess work); getenv-internal returns nil instead of t for negative ENV list entries without '=' (PoC B CP-09); call-process with separate stdout/stderr pipe capture spins on sleep_ms(1) or falls back to slow fork() (`TZ.md` FR-05, FR-07, FR-09, NFR-01, NFR-03, NFR-05).
- [ ] 04 RETRO-A0-1: Audit behavior-first traces, 3-track judge calibration, and bdoom sync + CP-09 fixes -- `tasks/04-retro-a0-1-traces-judge-and-bdoom-sync.toml` -- G01, G02, G03 -> G04 -- inline fail_cases
  Bad paths: Verify batch stdout flushing did not introduce any FD 1 leak in headless Xvfb GUI mode or regress bench_gate --strict-all 66/66. (`TZ.md` FR-05, FR-06, FR-07, FR-09, NFR-01, NFR-03, NFR-09, NFR-10).
- [ ] 05 Fix confirmed PoC C minibuffer overlay cursor parity (XD-09 multi-line after-string and KM-03 live hook) -- `tasks/05-fix-minibuffer-overlay-cursor-parity.toml` -- G04 -> G05 -- inline fail_cases
  Bad paths: Expanded minibuffer with multi-line after-string overlay places cursor on wrong terminal row (XD-09: row 20 vs Oracle row 23); Live post-command-hook updating minibuffer after-string places cursor on wrong column (KM-03: col 10 vs Oracle col 27) (`TZ.md` FR-06, NFR-01, NFR-03, NFR-05).
- [ ] 06 Wave-0 14-file slice manifest, batch-of-10 fleet orchestrator, and Evidence v2 coverage aggregator -- `tasks/06-wave0-manifest-and-fleet-orchestrator.toml` -- G04 -> G06 -- inline fail_cases
  Bad paths: Wave-0 manifest omits one of the 14 hot C files or fails to separate Track-1/2 batch slices from Track-3 interactive PTY slices; Coverage aggregator collapses batch and PTY results into a single misleading 100% metric (`TZ.md` FR-06, NFR-01, NFR-06, NFR-10).
- [ ] 07 Execute Wave-0 parallel Gemini Helium Low fleet (52+14 slices) and 3-track differential judge -- `tasks/07-execute-wave0-helium-fleet-and-defect-ledger.toml` -- G05, G06 -> G07 -- inline fail_cases
  Bad paths: Never treat raw failing probe counts as task counts; cluster all confirmed gaps by root cause and verify each cluster reproduces cleanly on vanilla GNU Emacs 32.0.50 vs Bloodmacs. (`TZ.md` FR-05, FR-06, FR-09, NFR-01, NFR-03, NFR-06, NFR-10).
- [ ] 08 RETRO-A0-2: Independent audit of Wave-0 Helium recall, Evidence v2 blind spots, and root-cause clusters -- `tasks/08-retro-a0-2-wave0-recall-and-root-cause-audit.toml` -- G07 -> G08 -- inline fail_cases
  Bad paths: Verify that every live failure recorded in Task 01 (Vertico autocomplete, z m responsiveness/folding, remaining bdoom sync gaps) maps explicitly to at least one confirmed root-cause cluster in wave0_defect_ledger.json. (`TZ.md` FR-05, FR-06, FR-09, NFR-01, NFR-06, NFR-09, NFR-10).
- [ ] 09 WAVE-EXIT A0: 5-axis Pareto gate vs snapshot_w3, graduate Wave-0 probes, and slice Wave A1 from verified ledger -- `tasks/09-wave-exit-a0-gate-and-wave-a1-slice.toml` -- G08 -> G09 -- `scenarios/v3-a0-differential-audit-gate.feature`
  Bad paths: Re-evaluation criterion 1 (Non-Regression): measure_delta.py gate snapshot_w3.json snapshot_a0.json PASS with 0 regressions on any of the 5 axes and bench_gate --strict-all 66/66 PASS. (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, NFR-01, NFR-02, NFR-03, NFR-04, NFR-05, NFR-06, NFR-07, NFR-08, NFR-09, NFR-10).
