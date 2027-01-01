Feature: V4 Epic E1 (As-Is GNU Emacs 32.0.50) Architecture Gate

  @bad @P0 @E1
  Scenario: Reject shallow summary, non-substantive citations, or incomplete denominator
    Given the frozen judge scripts/audit/check_arch_vnext.py is calibrated with --planted-bad
    When an E1 document omits required sections, cites blank/comment-only or out-of-bounds emacs/ lines, leaks Cyrillic or private paths, or fails to reconcile all 152 emacs/src/*.c files
    Then the frozen judge exits non-zero and names every exact violated rule
    And invariant: Epic E1 remains blocked and product source files remain unmodified

  @bad @P0 @E1
  Scenario: Reject uninspected or malformed D2 diagrams
    Given an E1 document embeds a C4 or runtime SVG diagram
    When the sibling .d2 fails live d2-server /audit or its SHA-256 does not match its visual_audit.json record
    Then check_arch_vnext.py --epic E1 exits non-zero
    And invariant: no uninspected or failing diagram is accepted into E1 sign-off

  @happy @P0 @E1
  Scenario: Pass Epic E1 As-Is GNU Emacs 32.0.50 gate with honest full denominator
    Given artifacts/audit/emacs32_arch_digest.json covers all 152 emacs/src/*.c, 98 emacs/src/*.h, lib-src, emacs/lisp census, and V3 204-passport reconciliation including omitted Linux C files
    And all 3 E1 documents and 5 D2 diagrams are authored and visually audited
    When python3 scripts/audit/check_arch_vnext.py --verify-manifest --epic E1 is executed
    Then it exits 0 with Outer Chemistry vs Legacy C Nucleus cleanly separated and 5/5 D2 diagrams passing /audit ok: true
