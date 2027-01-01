Feature: V5 Wave W2 Strict 8-Stage Per-Module Blood 0.0.22 Code Bake-Offs Gate

  @bad @P0 @W2
  Scenario: Reject module candidates skipping research critique, overfitting open fixtures, or regressing on holdout traces
    Given Wave W2 iteratively slices 8-stage bake-offs for EVERY module discovered in docs/arch/isotope/module_ownership_map.yaml atop W1's locked glue skeleton
    When any module skips adversarial research critique or any candidate diverges from GNU Emacs 32.0.50 contract on open or hidden holdout fixtures or fails stress/negative checks
    Then scripts/bakeoff/judge.py disqualifies the failing candidate and blocks Wave W3
    And invariant: every discovered module must have an empirically won Blood 0.0.22 PoC (zero fantasy points)

  @happy @P0 @W2
  Scenario: Lock empirically measured Blood 0.0.22 winners for all W0-discovered modules
    Given all competing Blood 0.0.22 PoCs across all W0-discovered modules compile and run sequentially on open + disjoint hidden holdout E2E fixtures
    When every per-module verdict passes Stage 7 adversarial review and blocking RETRO gates every 2-3 battles
    Then all module winners achieve 100% open+holdout parity with measured speed/RAM/syscall wins over GNU Emacs 32.0.50 and unlock Wave W3
