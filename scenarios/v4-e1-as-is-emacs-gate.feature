Feature: V4 Epic E1 (As-Is GNU Emacs 32.0.50) Architecture Gate

  @bad @P0 @E1
  Scenario: Reject shallow summary, hallucinated citations, or incomplete 180-file coverage
    Given the frozen judge scripts/audit/check_arch_vnext.py is calibrated with --planted-bad
    When a synthetic E1 document omits required sections, cites non-existent or out-of-bounds emacs/src/ lines, leaks Cyrillic or private paths, or covers fewer than 180 Emacs files
    Then the frozen judge exits non-zero and names every exact violated rule
    And invariant: Epic E1 remains blocked and product source files remain unmodified until every defect is fixed

  @bad @P0 @E1
  Scenario: Reject uninspected or malformed D2 diagrams
    Given an E1 document embeds a C4 or runtime SVG diagram
    When the sibling .d2 fails live d2-server /audit or its SHA-256 does not match its visual_audit.json record
    Then check_arch_vnext.py --epic E1 exits non-zero
    And invariant: no uninspected or failing diagram is accepted into E1 sign-off

  @happy @P0 @E1
  Scenario: Pass Epic E1 As-Is GNU Emacs 32.0.50 gate with 100% denominator and diagram audit
    Given artifacts/audit/emacs32_arch_digest.json has been extracted deterministically from all 204 passports and emacs/src/
    And all 6 documents under docs/arch/vnext/01-as-is-emacs/ and all 7 D2 diagrams are authored and visually audited
    When python3 scripts/audit/check_arch_vnext.py --verify-manifest --epic E1 is executed
    Then it exits 0 with 180/180 Emacs files classified into Must-Keep 1:1, Edge-Case, or Replaceable Nucleus
    And all live file:line citations resolve within actual file bounds and all 7 D2 diagrams pass /audit ok: true
