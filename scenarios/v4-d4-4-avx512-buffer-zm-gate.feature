Feature: Wave D4.4 AVX-512 Vectorized Structural Buffer Engine and Instant z m Folding

  @bad @P0
  Scenario: Reject 35-second synchronous UI freeze on 250k-line Org z m folding
    Given a 250,000-line Org file opened in interactive -nw PTY
    When the user runs org-overview (z m folding) and redisplay
    Then total fold time stays < 500 ms and maximum synchronous UI frame stall stays <= 16 ms
    And invariant: pty_org_250k_zm_ui_stall eliminates the >35s freeze and honors the 16 ms interactive frame budget

  @happy @P0
  Scenario: AVX-512 structural line and heading index accelerates 50.8 MiB buffer scans by >= 10x
    Given a 50.8 MiB / 890,000-line Org buffer with 133,500 headings
    When Bloodmacs counts lines, indexes headings, and runs re-search-forward across the buffer
    Then org_50mb_fold_scan completes in <= 18 ms with zero-alloc hot scanning and exact Oracle parity
    And invariant: buffer mutations incrementally invalidate dirty index ranges without corrupting 461/461 ERT or L3 gap invariants
