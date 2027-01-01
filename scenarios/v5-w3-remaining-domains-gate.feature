Feature: V5 Wave W3 Remaining Core Domain Bake-Offs Gate (VM, Coding, Input, Display, Edge/ABI)

  @bad @P0 @W3
  Scenario: Reject unverified domain seams or cross-module contract contradictions
    Given competing Blood 0.0.22 PoCs for Execution/VM, Coding/CharTables, Input/Keymaps, Scene/Redisplay, and Codecs/Frontends/C-ABI are benchmarked
    When any domain lacks a parity-passing measured winner or introduces contradictory value/buffer/display/ABI layouts against W1-W2 winners
    Then RETRO-3 rejects integration and records exact cross-module conflicts
    And invariant: Wave W4 integration does not begin with unresolved seam conflicts

  @happy @P0 @W3
  Scenario: Lock all remaining domain winners and pass RETRO-3 cross-module coherency audit
    Given W3_vm_verdict.yaml, W3_coding_verdict.yaml, W3_input_verdict.yaml, W3_display_verdict.yaml, and W3_edge_verdict.yaml are produced by sequential judge runs on open + holdout fixtures
    When RETRO-3 audits all 9 functional modules plus the S0 observability/extension layer against module_ownership_map.yaml
    Then 100% of 1,516 primitives are covered with zero seam contradictions and Wave W4 unlocks
