Feature: V3 Wave A0 contract-driven differential audit engine, immediate bdoom/PoC fixes, and Wave-0 Helium fleet ledger

  @bad @P0
  Scenario: Reject buffered --batch PTY output or slow fork/sleep_ms(1) call-process regression
    Given a batch Elisp script emits two lines separated by external subprocess work without sleep-for
    When Bloodmacs buffers output until process exit (spread_ms < 40% of Oracle) or call-process with pipe capture falls back to fork/sleep_ms(1) (> 1.5x slower than Oracle)
    Then the Track-2 differential judge fails and blocks gate G03
    And invariant: --batch streams stdout/stderr incrementally in real time (1:1 PTY spread with GNU Emacs 32.0.50) and call-process uses posix_spawn + poll() with zero sleep_ms(1) spinning

  @bad @P0
  Scenario: Reject uncalibrated differential judge or silent false positives from cheap-model noise
    Given the 3-track differential audit engine runs with --planted-bad or receives a broken probe that fails on Oracle GNU Emacs 32.0.50
    When --planted-bad exits 0 or a broken probe is reported as a Bloodmacs defect instead of INVALID_PROBE
    Then judge calibration fails and blocks gate G02
    And invariant: --planted-bad always exits non-zero and Oracle self-calibration guarantees 0% false positives across all 3 tracks

  @bad @P0
  Scenario: Reject minibuffer overlay cursor divergence in live -Q -nw PTY sessions
    Given a live 80x24 -Q -nw session opens read-from-minibuffer with resize-mini-windows enabled and multi-line or hook-updated after-string overlays
    When Bloodmacs renders the cursor at a different VT100 row or column than Oracle GNU Emacs 32.0.50 (XD-09 or KM-03)
    Then the Track-3 PTY judge flags UI_GAP and blocks gate G05
    And invariant: minibuffer overlay rendering places the terminal cursor at the exact same (row, col) as GNU Emacs 32.0.50

  @bad @P0
  Scenario: Reject Wave-0 audit report that omits Evidence v2 blind-spot accounting or misses live pain seams
    Given Wave-0 parallel Helium fleet executes across the 14 hot Linux C files (52 batch/stream + 14 interactive PTY slices)
    When the resulting ledger omits per-file covered_batch / covered_pty / uncovered counters or fails to trace real bdoom sync, Vertico, and z m failures
    Then RETRO-A0-2 rejects the ledger and blocks gate G08
    And invariant: wave0_defect_ledger.json provides 0%-FP machine-verified defect clusters plus explicit Evidence v2 coverage for all 14 hot files

  @happy @P0
  Scenario: Wave A0 closes with live bdoom sync fixes, verified Wave-0 defect ledger, 0 regressions vs snapshot_w3, and Wave A1 sliced
    Given Wave A0 tasks 01 through 08 are closed with two distinct clean passes and independent reviews
    When WAVE-EXIT A0 runs measure_delta.py gate snapshot_w3.json snapshot_a0.json, bench_gate --strict-all, and the 3-track differential suite
    Then 0 regressions occur against snapshot_w3.json (461/461 ERT, 40/40 invariants, 66/66 strict bench_gate), bdoom sync streams live, XD-09/KM-03/CP-09 pass, and Wave A1 repair tasks are sliced strictly from verified root causes
