Feature: V4 Research, Learning PoCs, and Bias-Free Isotope Design Gate

  @bad @P0 @R1
  Scenario: Reject unmeasured PoCs or pre-baked To-Be ADRs lacking alternatives and verification
    Given scripts/audit/check_arch_vnext.py validates R1 and E3 artifacts
    When any PoC-1..PoC-4 lacks live measured metrics in artifacts/audit/isotope_learning_pocs.json or an E3 ADR omits Rejected Alternatives or a runnable PoC Verification Command
    Then check_arch_vnext.py exits non-zero
    And invariant: To-Be Isotope decisions remain grounded in verified As-Is facts, external research, and Blood 0.0.22 PoCs

  @happy @P0 @R1
  Scenario: Pass pre-E3 As-Is + Research + Learning PoCs Owner Review Gate
    Given E1 (As-Is Emacs 32), E2 (As-Is Bloodmacs), and R1 (SOTA research + 4 executed Blood 0.0.22 learning PoCs) are complete
    When python3 scripts/audit/check_arch_vnext.py --as-is and --planted-bad are executed
    Then both exit 0 with intact frozen judge manifest and zero edits to production packages (core, cli, bootstrap, compiler, vm)
