Feature: V4 Epic E3 (To-Be Isotope) Architecture and ADR Final Gate

  @bad @P0 @E3
  Scenario: Reject weak ADRs lacking alternatives, failure modes, or runnable PoC verification
    Given docs/arch/vnext/03-to-be-isotope/04-adr-catalog.md is evaluated by check_arch_vnext.py
    When fewer than 10 numbered ADRs exist or any ADR omits Rejected Alternatives (>= 2), Failure and Invalidation Modes, or a fenced PoC Verification Command
    Then check_arch_vnext.py --epic E3 exits non-zero
    And invariant: Epic E3 Final gate rejects unfalsifiable blueprints and leaves V5 rewrite locked

  @bad @P0 @E3
  Scenario: Reject broken cross-epic traceability or frozen judge tampering
    Given docs/arch/vnext/03-to-be-isotope/05-poc-first-migration-roadmap.md is evaluated
    When any E2 bottleneck B01..B10 or E1 domain M1..M8 lacks traceability to ADR-NN and PoC-NN, or scripts/audit/check_arch_vnext.py SHA-256 differs from arch_vnext_judge_manifest.json
    Then check_arch_vnext.py --all exits non-zero
    And invariant: frozen judge integrity and 100% cross-epic traceability remain strictly enforced

  @happy @P0 @E3
  Scenario: Pass Epic E3 To-Be Isotope Final Gate across all 3 epics and 20 D2 diagrams
    Given all 18 documents across 01-as-is-emacs, 02-as-is-bloodmacs, and 03-to-be-isotope are complete
    And all 20 D2 diagrams pass live d2-server /audit with matching visual_audit.json SHA-256 entries
    When python3 scripts/audit/check_arch_vnext.py --all and --planted-bad are executed
    Then both commands exit 0 with 100% cross-epic traceability, intact frozen judge manifest, and zero tracker errors in todo.py validate and audit-links
