Feature: Wave D2 P1 core runtime, doom doctor, intervals/coding, command loop, and face table parity

  @bad @P1
  Scenario: Reject doom doctor (listp :all) crash, non-native obarray errors, or fmakunbound on constants
    Given Bloodmacs runs doom doctor or evaluates fmakunbound on nil/t and internal--obarray-buckets
    When doom doctor fails on (listp :all), fmakunbound succeeds on nil/t, or internal--obarray-buckets signals wrong-type-argument
    Then verification fails and blocks gate G14
    And invariant: doom doctor loads Doom cleanly and core runtime/obarray/eval edge cases match GNU Emacs 32.0.50

  @bad @P1
  Scenario: Reject missing default-text-properties fallback, empty markers-in, or empty frame-face-hash-table
    Given Elisp queries default-text-properties, markers-in, coding-system-aliases for utf-8, or frame-face-hash-table
    When Bloodmacs returns nil, omits cp65001, or returns an empty face hash table
    Then verification fails and blocks gates G15/G18/G19
    And invariant: intervals, markers, coding/charset metadata, and frame face tables match GNU Emacs 32.0.50

  @happy @P1
  Scenario: Wave D2 closes all 34 P1 defects across C5..C8 with 0 regressions vs snapshot_w3.json
    Given Wave D2 tasks 14 through 19 are closed with two clean passes and independent review
    When WAVE-EXIT D2 executes measure_delta.py gate, 461/461 ERT, bench_gate --strict-all, and the differential judge
    Then all 34 P1 defects across M1/M2/M4/M5/M6/M7 pass with 0 regressions
