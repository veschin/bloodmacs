Feature: V4 Epic E2 (As-Is Bloodmacs & Platform Boundary) Architecture Gate

  @bad @P0 @E2
  Scenario: Reject missing workspace packages, personal benchmark leaks, or unmeasured bottlenecks
    Given the frozen judge scripts/audit/check_arch_vnext.py is pinned in docs/contracts/arch_vnext_judge_manifest.json
    When an E2 document omits any of the 5 workspace packages (core, cli, bootstrap, compiler, vm), references private personal benchmarks, omits measured B01..B10 table rows, or cites invalid lines
    Then check_arch_vnext.py --epic E2 exits non-zero
    And invariant: Epic E2 remains blocked until 100% of workspace packages and reproducible vanilla profiles are grounded

  @happy @P0 @E2
  Scenario: Pass Epic E2 As-Is Bloodmacs gate with 5-package X-ray and reproducible profiles
    Given artifacts/audit/bloodmacs_arch_xray.json covers core, cli, bootstrap, compiler, vm, flp platform boundary, Blood 0.0.22 census, and live reproducible vanilla A/B profiles
    And all 3 E2 documents and 5 D2 diagrams are authored and visually audited
    When python3 scripts/audit/check_arch_vnext.py --verify-manifest --epic E2 is executed
    Then it exits 0 with 5/5 packages classified, B01..B10 measured in tables, and 5/5 D2 diagrams passing /audit ok: true
