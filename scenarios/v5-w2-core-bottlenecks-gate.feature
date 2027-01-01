Feature: V5 Wave W2 Core Bottleneck Module Bake-Offs Gate (Document, Memory, VFS/Git)

  @bad @P0 @W2
  Scenario: Reject candidates overfitting open fixtures or regressing on holdout E2E traces
    Given competing Blood 0.0.22 PoCs for Document/Syntax/Search, Memory/Values/Strings, and VFS/Loader/Git are built atop the winning W1 glue skeleton
    When any candidate diverges from GNU Emacs 32.0.50 contract on open or hidden holdout fixtures, or suffers catastrophic regression on stress fixtures (3 MiB single-line JSON, 4000 overlays, raw bytes, 305-pkg lookup)
    Then scripts/bakeoff/judge.py disqualifies the failing candidate and records exact failure diagnostics
    And invariant: Wave W3 remains blocked until all three bottleneck winners are empirically locked

  @happy @P0 @W2
  Scenario: Lock empirically measured winners for Document, Memory, and VFS/Git modules
    Given all 9 competing Blood 0.0.22 PoCs across Document (3), Memory (3), and VFS/Git (3) are sequentially compiled and judged on open + holdout real E2E fixtures
    When W2_doc_verdict.yaml, W2_mem_verdict.yaml, and W2_vfs_verdict.yaml are verified at RETRO-2
    Then all three winners pass 100% open+holdout parity with measured speed/RAM/syscall wins over GNU Emacs 32.0.50 and unlock Wave W3
