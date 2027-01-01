Feature: V5 Wave W1 Parameterized System Glue, Built-In Observability, and (N+1) Extension Bake-Off Gate

  @bad @P0 @W1
  Scenario: Reject glue PoC with hardcoded module list, excessive tracer overhead, or cyclic dependencies
    Given three competing Blood 0.0.22 glue PoCs (Entity-Handle World, Blood Effects, Tight Core + Typed Bus) consume module_ownership_map.yaml
    When any candidate fails sequential build, breaks integration parity, exceeds 1% tracer-OFF or 15% tracer-ON overhead, fails to register an (N+1)-th module in 1 point without editing core, or introduces cyclic dependencies
    Then scripts/bakeoff/judge.py disqualifies that candidate and blocks Wave W2
    And invariant: no HostState monolith pattern is accepted

  @happy @P0 @W1
  Scenario: Lock empirically winning system glue skeleton parameterized on W0 module map
    Given all three W1 glue PoCs compile and run sequentially on open and hidden holdout integration fixtures
    When scripts/bakeoff/judge.py --domain glue writes docs/arch/isotope/verdicts/W1_glue_verdict.yaml and RETRO-1 passes
    Then the winning skeleton passes 100% parity, meets tracer budgets, proves 1-point (N+1) module extensibility, and unlocks Wave W2
