Feature: V5 Wave W0 Strict 8-Stage Lifecycle — Blind-Spot Discovery Research, Critique, PoC Selection & Foundation Gate

  @bad @P0 @W0
  Scenario: Reject W0 progress if research critique, competing PoCs, or empirical blind-spot closure is skipped
    Given artifacts/audit/emacs32_arch_digest.json, e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.json, and e2e_xray_out/doom_311_audit.yaml exist
    When Wave W0 skips Stage 2 adversarial research critique, selects a discovery/decomposition method without running competing PoCs against planted blind spots, leaves any of 1,516 active Linux C-primitives unowned, fails to close empirically discovered blind spots, or lacks >= 3 open + >= 2 disjoint holdout fixtures per discovered module
    Then Wave W0 remains blocked and Wave W1 does not start
    And invariant: production packages and read-only oracles remain unmodified

  @happy @P0 @W0
  Scenario: Pass Wave W0 Stage 8 Acceptance & Live Integration Gate
    Given Stage 1 analytics, Stage 2 blind-spot & decomposition research, Stage 2c 5-point adversarial research critique, Stage 3 >=3-pass design, Stage 4 competing PoC empirical selection, and Stage 5 iterative slicing of W0 Stages 6-7 are complete
    And docs/arch/isotope/module_ownership_map.yaml maps 100% of 1,516 C-primitives with 0 orphans
    And empirically discovered blind spots across core C-primitives, >= 85% working Doom packages, non-batch contours, and negative paths are closed and 3x deterministic on pinned GNU Emacs 32.0.50
    And e2e_fixtures/open and e2e_fixtures/holdout provide >= 3 open and >= 2 disjoint holdout fixtures per discovered module with calibrated judge.py passing --planted-bad
    When the Wave W0 Stage 8 verification suite executes sequentially
    Then all checks exit 0 and unlock Wave W1 iterative 8-stage slicing
