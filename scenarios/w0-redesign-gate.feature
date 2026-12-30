Feature: Wave W0 clean-room architectural baseline and vanilla GNU Emacs 32.0.50 parity gate

  @bad @P0
  Scenario: Reject any regression against immutable Baseline B0 on any of the 5 Pareto axes
    Given immutable Baseline B0 exists at artifacts/audit/baseline_b0.json
    When a candidate snapshot regresses upstream ERT pass count or introduces a GUI stdout leak while improving surface counts
    Then measure_delta.py gate exits non-zero with HARD_REGRESSION and blocks Wave W0 closure
    And invariant: no improvement on one axis may mask a regression on semantics, UX, perf, or GC safety

  @bad @P0
  Scenario: Reject planted architectural boundary violation in YAML fitness validator
    Given docs/arch/*.yaml defines pure-layer capability limits, file LOC caps, and fail-loud stub rules
    When check_arch_yaml.py runs with --planted-bad simulating an illegal Stdio need in a pure package or silent nil stub
    Then check_arch_yaml.py exits non-zero reporting the exact violated YAML rule
    And invariant: architecture fitness checks cannot pass on broken boundaries

  @bad @P0
  Scenario: Reject unintended edits to preserved P4+ vector and contribute skills
    Given .agents/skills/bloodmacs-vector-author and .agents/skills/bloodmacs-design-contribute are frozen during V2 grooming
    When Wave W0 grooming completes
    Then git diff against archive/v1-pre-redesign reports zero changes inside those two skill directories
    And invariant: P4+ vector authoring and contribution contracts remain byte-identical

  @happy @P0
  Scenario: Wave W0 closes with 460/460 upstream ERT parity, zero live -Q -nw bugs, and calibrated W1 slicing criteria
    Given Wave W0 tasks 01 through 07 are closed with clean passes and independent reviews
    When Wave W0 acceptance executes measure_delta.py gate, check_arch_yaml.py, poc_h4_interactive_tui_diff.py, and todo.py validate
    Then upstream ERT reaches 460/460 Oracle-clean parity, live -Q -nw divergences reach 0, gap-search cliff is <= 0.80x, HostState GC rooting is 100%, and Wave W1 PoC and slicing decisions are documented
