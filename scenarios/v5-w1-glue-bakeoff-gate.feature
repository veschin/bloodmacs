Feature: V5 Wave W1 System Integration & Glue Architecture Bake-Off Gate

  @bad @P0 @W1
  Scenario: Reject prose-only selection, excessive tracer overhead, or cyclic dependencies
    Given three competing Blood 0.0.22 glue PoCs (Entity-Handle World, Blood Effects, Tight Core + Event Bus) are authored
    When any candidate fails to compile sequentially, breaks the shared end-to-end flow contract, exceeds 1% tracer-off overhead, or introduces cyclic module dependencies
    Then scripts/bakeoff/judge.py disqualifies that candidate and blocks Wave W2 until a measured winner is locked
    And invariant: no global HostState monolith pattern is accepted

  @happy @P0 @W1
  Scenario: Lock winning system glue skeleton with built-in observability and extension point
    Given all three W1 glue PoCs are compiled and benchmarked sequentially on open and holdout integration fixtures
    When scripts/bakeoff/judge.py --domain glue writes docs/arch/isotope/verdicts/W1_glue_verdict.yaml
    Then the winning glue skeleton passes 100% parity, meets tracer-off <= 1% and tracer-on < 15% overhead budgets, proves 1-point extension registration, and unlocks Wave W2
