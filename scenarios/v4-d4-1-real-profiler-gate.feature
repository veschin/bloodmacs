Feature: Wave D4.1 Real-Workload Profiling Baseline and Priority Slicing Gate

  @bad @P0
  Scenario: Profiler regression gate rejects planted latency, Peak RSS, and UI-stall regressions
    Given the calibrated profiler scripts/audit/d4_real_profiler.py exists
    When I run the profiler with "--planted-bad"
    Then it exits non-zero after detecting planted time, Peak RSS, and UI-stall (> 16 ms) regressions
    And invariant: d4_real_profiler.py --planted-bad always exits non-zero across all three regression classes

  @bad @P0
  Scenario: Reject polluted child Peak RSS or unchecked benchmark outputs
    Given frozen Bloodmacs snapshot_d3 and read-only Oracle GNU Emacs 32.0.50
    When child Peak RSS inherits parent Python HWM or a workload skips Oracle checksum parity
    Then verification fails and blocks gate G26
    And invariant: isolated child Peak RSS reflects true process memory and every comparable benchmark has parity_ok true

  @happy @P0
  Scenario: Baseline captures official elisp-benchmarks, real workloads, UI stalls, and allocation forensics to slice D4.2..D4.5
    Given frozen Bloodmacs snapshot_d3 and read-only Oracle GNU Emacs 32.0.50
    When the D4.1 profiling baseline artifacts/audit/d4_profile_baseline.json and docs/audits/d4-real-workload-profile.md are generated
    Then at least 10 official GNU ELPA elisp-benchmarks and 8 real editor workloads pass with exact parity, UI stalls > 16 ms and blood profile --alloc hotspots are recorded, and Wave D4.2..D4.5 priorities are sliced strictly from measured evidence
    And invariant: Wave D4.2..D4.5 tasks are sliced solely from verified speed, Peak RSS, and UI-stall measurements with zero regressions vs snapshot_d3.json
