Feature: Wave D3 P2 object printer parity, protocol/arg validation, GTK3 Oracle M8 calibration, and C-ABI/emacsclient gates

  @bad @P1
  Scenario: Reject unnamed #<process>/#<frame> printing or missing network/json/sound/serial argument validation
    Given Elisp prints a live process/frame or calls make-network-process, json-parse-string, play-sound-internal, or serial-process-configure with invalid args
    When Bloodmacs omits object names or fails to signal GNU Emacs 32.0.50 error symbols
    Then verification fails and blocks gates G21/G22
    And invariant: object printer formats and protocol/module error signals match GNU Emacs 32.0.50 1:1

  @bad @P1
  Scenario: Reject unverified M8 PGTK surface or broken emacsclient daemon wire protocol
    Given GTK3-enabled Oracle and headless Xvfb run the 51 M8 PGTK/GUI probes and emacsclient connects to --daemon
    When PGTK functions crash/bypass frame checks or emacsclient fails eval roundtrip
    Then verification fails and blocks gate G23
    And invariant: M8 PGTK probes pass against GTK3 Oracle in headless Xvfb and emacsclient --eval roundtrips cleanly

  @happy @P1
  Scenario: Wave D3 closes all remaining P2 defects (C9..C11) and reaches full 180-file 4-layer parity with 0 regressions
    Given Wave D3 tasks 21 through 24 are closed with two clean passes and independent review
    When WAVE-EXIT D3 re-runs the full 180-file 3-track differential judge, measure_delta.py gate vs snapshot_w3, 461/461 ERT, 66/66 bench_gate --strict-all, and poc_h6
    Then 0 actionable defects from the 72-item ledger remain, 0 regressions occur, and README.md is machine-synced
