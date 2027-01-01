Feature: V4 Epic E2 (As-Is Bloodmacs) Forensic Architecture Gate

  @bad @P0 @E2
  Scenario: Reject unbacked performance claims or incomplete Bloodmacs file disposition
    Given the frozen judge scripts/audit/check_arch_vnext.py is pinned in docs/contracts/arch_vnext_judge_manifest.json
    When an E2 forensic document omits live measured profiles from artifacts/audit/bloodmacs_arch_xray.json, uses TBD placeholders, cites invalid core/ lines, or omits production .blood/.c files from the disposition matrix
    Then check_arch_vnext.py --epic E2 exits non-zero
    And invariant: Epic E2 remains blocked and core/ sources remain untouched until 100% of production files and all 5 forensic axes are grounded

  @bad @P0 @E2
  Scenario: Reject missing ranked bottlenecks or uninspected E2 diagrams
    Given docs/arch/vnext/02-as-is-bloodmacs/05-keep-refactor-rewrite-matrix.md is audited
    When any bottleneck ID B01..B10 is missing or any of the 7 E2 D2 diagrams fails live /audit or has a stale visual_audit.json SHA-256
    Then check_arch_vnext.py --epic E2 exits non-zero
    And invariant: Epic E3 remains locked until B01..B10 and all 7 E2 diagrams pass

  @happy @P0 @E2
  Scenario: Pass Epic E2 As-Is Bloodmacs forensic gate with full X-ray and live profiles
    Given artifacts/audit/bloodmacs_arch_xray.json captures 100% of production files, Blood 0.0.22 feature census, JIT bailouts, and live measured profiles
    And all 6 documents under docs/arch/vnext/02-as-is-bloodmacs/ and all 7 D2 diagrams are authored and visually audited
    When python3 scripts/audit/check_arch_vnext.py --verify-manifest --epic E2 is executed
    Then it exits 0 with 100% Keep/Refactor/Rewrite/Delete disposition, Blood 0.0.22 gap table, ranked B01..B10 bottlenecks, and 7/7 D2 diagrams passing /audit ok: true
