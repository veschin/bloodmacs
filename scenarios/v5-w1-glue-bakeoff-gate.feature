Feature: V5 Wave W1 Strict 8-Stage System Glue, Built-In Observability & (N+1) Extension Bake-Off Gate

  @bad @P0 @W1
  Scenario: Reject W1 glue winner if research critique is skipped, module list is hardcoded, tracer exceeds budget, or cycles exist
    Given Wave W1 executes all 8 stages (Analytics -> Research + Critique -> >=3-Pass Design -> Competing Blood 0.0.22 Glue PoCs -> Slicing -> Impl -> Review -> Integration) consuming W0's discovered module_ownership_map.yaml
    When any candidate fails sequential build, breaks open or holdout integration parity, exceeds 1% tracer-OFF or 15% tracer-ON overhead, fails to register an (N+1)-th module in 1 point without editing core, or introduces cyclic dependencies
    Then scripts/bakeoff/judge.py disqualifies that candidate and blocks Wave W2
    And invariant: no HostState monolith pattern is accepted

  @happy @P0 @W1
  Scenario: Lock empirically winning system glue skeleton parameterized on W0 module map
    Given competing Blood 0.0.22 glue PoCs selected via Stage 2-3 research, critique, and >=3-pass design compile and run sequentially on open and hidden holdout integration fixtures
    When scripts/bakeoff/judge.py --domain glue writes docs/arch/isotope/verdicts/W1_glue_verdict.yaml and Stage 7-8 review & acceptance pass
    Then the winning skeleton passes 100% parity, meets tracer budgets, proves 1-point (N+1) extensibility, and unlocks Wave W2
