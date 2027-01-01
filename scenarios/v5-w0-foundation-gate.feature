Feature: V5 Wave W0 Foundation, 100% Primitive Ownership Audit, and Open/Holdout Fixtures Gate

  @bad @P0 @W0
  Scenario: Reject incomplete primitive ownership or uncalibrated bake-off judge
    Given the 34-scenario E2E X-ray corpus and GNU Emacs 32.0.50 digest exist
    When any of the 1,516 active Linux C-primitives lacks an explicit Isotope module owner, or holdout fixtures overlap open fixtures, or scripts/bakeoff/judge.py fails --planted-bad
    Then Wave W0 remains blocked and no Neon PoC bake-off may begin
    And invariant: production packages and read-only oracles remain unmodified

  @happy @P0 @W0
  Scenario: Pass Wave W0 foundation gate with 34/34 E2E corpus and 0 orphan primitives
    Given all 34 E2E X-ray scenarios pass deterministic validation against GNU Emacs 32.0.50
    And docs/arch/isotope/module_ownership_map.yaml assigns 100% of 1,516 C-primitives and 170 E2E steps with 0 orphans
    And e2e_fixtures/open and e2e_fixtures/holdout packs are SHA-256 pinned and scripts/bakeoff/judge.py passes --planted-bad
    When the Wave W0 verification commands execute sequentially
    Then all checks exit 0 and unlock Wave W1 system glue PoC bake-off
