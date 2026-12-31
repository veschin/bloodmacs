Feature: Wave D1 P0 user-pain closure (bdoom sync streaming & call-process, Vertico file completion, window/minibuffer cursor, z m folding)

  @bad @P0
  Scenario: Reject buffered --batch output, slow separate-stderr call-process, or broken CP-09 getenv-internal
    Given Bloodmacs executes a batch script printing around an external subprocess or 50x git call-process with separate stderr
    When PTY output spread is < 150 ms, call-process spins on sleep_ms(1), or getenv-internal returns nil on negative ENV entry
    Then verification fails and blocks gate G08
    And invariant: --batch streams live in PTY, call-process uses posix_spawn + Poll, and getenv-internal matches GNU Emacs 32.0.50

  @bad @P0
  Scenario: Reject unfiltered file completions ignoring completion-regexp-list (broken Vertico C-x C-f)
    Given completion-regexp-list is bound to '("conf") while calling file-name-all-completions or read-file-name-internal
    When Bloodmacs returns all unfiltered directory entries instead of matching files only
    Then Vertico file completion fails and blocks gate G12
    And invariant: file-name-all-completions, file-name-completion, and read-file-name-internal filter strictly by completion-regexp-list

  @bad @P0
  Scenario: Reject off-by-1 window-text-height, wrong minibuffer overlay cursor, or hardcoded folding ellipsis
    Given live -Q -nw PTY runs expanded minibuffer overlays (XD-09/KM-03) or folded invisible regions with custom ellipsis / display overlay
    When cursor (row, col) diverges from Oracle, window-text-height returns 22 instead of 23, or custom ellipsis collapses to "..."
    Then Track-3 PTY verification fails and blocks gates G09/G10
    And invariant: window/minibuffer geometry, overlay cursor placement, custom invisibility ellipsis, and invisible+display overlays match GNU Emacs 32.0.50 1:1

  @happy @P0
  Scenario: Wave D1 closes all 24 P0 defects across C1..C4 with 0 regressions against snapshot_w3.json
    Given Wave D1 tasks 08 through 12 are closed with two clean passes and independent review
    When WAVE-EXIT D1 executes measure_delta.py gate vs snapshot_w3.json, bench_gate --strict-all, real_ux_audit --strict, and all 3 live pain stands
    Then bdoom sync streams live and fast, Vertico C-x C-f filters accurately, z m renders custom ellipsis and [3 lines...] cleanly, and 0 regressions occur
