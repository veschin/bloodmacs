Feature: V5 Wave W3-W4 Integrated Vertical Slice Prototype & Final Evidence-Only Architecture Sign-Off Gate

  @bad @P0 @W4
  Scenario: Reject final Isotope architecture sign-off if vertical slice fails E2E parity or cites unmeasured claims
    Given all empirically won branches from W1..W2 are assembled into rnd/isotope_bakeoff/integrated_slice/ via the 8-stage lifecycle
    When the integrated prototype fails any E2E parity check against GNU Emacs 32.0.50, or FINAL_ARCHITECTURE.md cites unmeasured fantasy scores instead of observed PoC tables, or production code was modified
    Then EPIC-EXIT V5 FINAL fails and blocks sign-off
    And invariant: core/, cli/, bootstrap/, compiler/, vm/, emacs/, artifacts/oracle/ remain unmodified

  @happy @P0 @W4
  Scenario: Pass EPIC-EXIT V5 FINAL with verified integrated prototype and evidence-backed architecture
    Given rnd/isotope_bakeoff/integrated_slice/ builds sequentially in Blood 0.0.22 with live toggleable tracer and passes real E2E verification against GNU Emacs 32.0.50
    And docs/arch/isotope/FINAL_ARCHITECTURE.md and audited C4/D2 diagrams cite exclusively measured bake-off tables from W1..W3 verdicts
    When todo.py validate, todo.py audit-links, and the final verification suite execute
    Then all gates exit 0 and unlock Isotope production implementation
