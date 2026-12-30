Feature: Wave W3 real multi-file compiler parity, native .eln speedup, bench_gate --strict-all, and daily workflow closure

  @bad @P0
  Scenario: Reject broken native batch-byte-compile shim failing real magit 47-file compilation
    Given real unmodified magit (47 .el files) is compiled via bloodmacs --batch -f batch-byte-compile
    When a native bypass intercepts batch-byte-compile and fails on define-minor-mode, defclass, or pcase macros (9/47)
    Then batch-byte-compile exits non-zero and blocks gate G25
    And invariant: -f batch-byte-compile executes real unmodified emacs/lisp/emacs-lisp/bytecomp.el and compiles 47/47 magit files with exit code 0

  @bad @P0
  Scenario: Reject native .eln recursion crash or slower-than-libgccjit execution
    Given a recursive and iterative Elisp workload (bm-fib 28 + bm-sieve 50000) is compiled via native-compile and loaded via native-elisp-load
    When recursive native calls crash with "Native fiber nesting exceeded limit" or execute slower than 0.80x of Oracle GNU Emacs 32 libgccjit
    Then native compiler verification fails and blocks gate G26
    And invariant: native .eln executes recursive and iterative Lisp with 1:1 Oracle value parity at <= 0.80x of Oracle libgccjit runtime

  @bad @P0
  Scenario: Reject any bench_gate workload >= 1.0x under --strict-all or remaining diff-fuzz divergence
    Given bench_gate --strict-all executes all 66 honest apples-to-apples workloads against GNU Emacs 32.0.50
    When any single workload exceeds 1.0x of Oracle or diff-fuzz reports > 0 unique divergences
    Then bench_gate --strict-all exits non-zero and blocks gate G27
    And invariant: 66/66 workloads are strictly < 1.0x with geomean <= 0.80x, post-GC RSS <= C, and 0/500 diff-fuzz divergences

  @happy @P0
  Scenario: Wave W3 closes with 47/47 magit faster than Oracle, <=0.80x .eln, 66/66 strict bench_gate, and 0 regressions
    Given Wave W3 tasks 25 through 30 are closed with two distinct clean passes and independent reviews
    When Wave W3 acceptance executes measure_delta.py gate vs snapshot_w2.json and baseline_b0.json, bench_gate --strict-all, poc_h6_daily_workflow.py, real_ux_audit --strict, and full 498-file ERT census
    Then magit 47/47 compiles with rc=0 faster than Oracle, native .eln runs <= 0.80x vs libgccjit, bench_gate --strict-all is 66/66 PASS, ERT is 461/461, and 0 regressions occur
