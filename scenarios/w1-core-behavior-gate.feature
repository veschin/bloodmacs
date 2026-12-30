Feature: Wave W1 core behavioral parity, zero-idle event loop, unified command loop, and pure redisplay

  @bad @P0
  Scenario: Reject idle CPU polling wakeups in terminal mode or cross-bleed in accept-process-output
    Given Bloodmacs runs in -Q -nw terminal mode with no pending input or timers
    When idle wakeups exceed 1.0 Hz or accept-process-output with just-this-one drains another live process
    Then Wave W1 M7 fitness checks fail and block gate G09
    And invariant: M7 uses unified std.sys.Poll + TimerHeap with 0.0 Hz idle wakeups and strict just-this-one isolation

  @bad @P0
  Scenario: Reject depth-2 C-g over-unwind or duplicated command loops in cli/
    Given a live interactive session enters a depth-2 nested minibuffer via recursive-edit
    When a single C-g unwinds all the way to depth 0 instead of stepping from depth 2 to depth 1, or cli/ retains duplicated event loops
    Then poc_h5_m4_interactive_oracle.py and check_arch_yaml.py fail and block gate G13
    And invariant: M4 executes ONE unified recursive-edit command loop with 1:1 Oracle C-g step unwind and 0 interactive-form mismatches

  @bad @P0
  Scenario: Reject I/O or process side-effects inside pure redisplay layout engine
    Given core/ui/redisplay.blood implements pure layout and geometry calculation
    When any function in core/ui/redisplay.blood declares needs { std.sys.Fs / Process / Poll / Stdio } or extern FFI
    Then check_arch_yaml.py rule m6_pure_redisplay_no_io exits non-zero and blocks gate G15
    And invariant: pre-redisplay fontification runs in host M4 strictly before pure M6 layout

  @happy @P0
  Scenario: Wave W1 closes with 40/40 layered invariants, 0.0 Hz idle, 8/8 hooks, 0 regressions, and 461/461 ERT parity
    Given Wave W1 tasks 09 through 15 are closed with two distinct clean passes and independent reviews
    When Wave W1 acceptance executes measure_delta.py gate vs snapshot_w0.json, check_arch_yaml.py --wave W1 --report, poc_h3_layered_invariants.py, poc_h5_m4_interactive_oracle.py, and todo.py validate
    Then poc_h3 reaches 40/40, idle_wakeups_nw_bm_hz <= 1.0 Hz, c_hooks reaches 8/8, interactive_form_mismatches reaches 0, upstream ERT stays 461/461, and all W1 YAML rules pass with 0 blocking failures
