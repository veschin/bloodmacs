Feature: Wave D4.2 Formally Verified Non-Blocking 8-Core Scheduler, 8ms Preemption, and Progress UI

  @bad @P0
  Scenario: Reject deadlocks, stale COW snapshot commits, lost wakeups, or progress counter leaks
    Given the formal TLA+-style scheduler model in tests/d4-scheduler/scheduler_tests.blood
    When pkg/verify explores safety, temporal liveness, implementation conformance, and 3 planted mutation bugs
    Then safety, liveness, and conformance are Proved and all 3 planted mutants are caught
    And invariant: zero deadlocks, zero stale snapshot corruptions, and zero progress counter leaks across all reachable states

  @bad @P0
  Scenario: Reject uninterruptible Elisp or OSR-JIT loops and lost TTY typeahead
    Given a live interactive -nw PTY session running a 15M-iteration Elisp or OSR-JIT loop
    When the user presses C-g or types ahead while the loop runs
    Then C-g aborts execution within 20 ms without corrupting specpdl or save-excursion and non-quit typeahead is preserved
    And invariant: pty_busy_loop_cg_abort records bm_aborted true with zero GUI FD 1 stdout leaks

  @happy @P0
  Scenario: Mode-line displays compact task indicator and *Tasks* buffer controls active jobs
    Given one or more background jobs are active in the scheduler task registry
    When the UI renders its mode-line and opens *Tasks*
    Then the mode-line shows the compact [⟳ N] indicator while active and hides it at zero, with < 2% hot bytecode overhead
    And invariant: 461/461 ERT, 6/6 real_ux_audit, and d4_real_profiler.py --gate pass with zero regressions
