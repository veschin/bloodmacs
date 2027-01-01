Feature: V5 Wave W0 Bottom-Up Module Discovery, Gap-Driven E2E Expansion, Fixtures, and Dynamic W2 Re-Plan Gate

  @bad @P0 @W0
  Scenario: Reject incomplete denominators, orphan primitives, or missing module fixtures
    Given artifacts/audit/emacs32_arch_digest.json and e2e_xray_out/doom_311_audit.yaml exist
    When any of the 1,516 active Linux C-primitives lacks an explicit module owner, or Doom package coverage is below 85%, or any non-batch contour (PTY, daemon, C-ABI, negative) is missing, or any discovered module has fewer than 3 open + 2 holdout fixtures, or W2 tasks are not reconciled to module_ownership_map.yaml
    Then Wave W0 remains blocked and Wave W1 does not start
    And invariant: production packages and read-only oracles remain unmodified

  @happy @P0 @W0
  Scenario: Pass Wave W0 closed-loop discovery gate and unlock parameterized Wave W1
    Given docs/arch/isotope/module_ownership_map.yaml maps 100% of 1,516 C-primitives with 0 orphans
    And gap-driven Doom + non-batch E2E waves pass deterministic validation on pinned GNU Emacs 32.0.50
    And e2e_fixtures/open and e2e_fixtures/holdout provide >= 3 open and >= 2 disjoint holdout fixtures per discovered module
    And scripts/bakeoff/judge.py passes --planted-bad and W2 atomic tasks are reconciled to module_ownership_map.yaml
    When the Wave W0 verification commands execute sequentially
    Then all checks exit 0 and unlock Wave W1 parameterized glue bake-off
