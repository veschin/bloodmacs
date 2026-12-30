Feature: Wave W2 viewport incremental DisplayList, clean GTK3/Wayland bridge, and surface parity closure

  @bad @P0
  Scenario: Reject whole-buffer copy on redisplay or Wayland ANR on 30 MiB JSON
    Given Bloodmacs opens a 28 MiB formatted JSON file (1.17M lines) or a 6.5 MiB single-line minified JSON file
    When redisplay copies the full [begv, zv] buffer into scratch per frame or blocks GTK3/Wayland event dispatch
    Then frame layout exceeds budget or triggers Wayland Application Not Responding and blocks gate G17/G18
    And invariant: M6 slices only the visible viewport window into incremental DisplayList while M8b pumps GLib/Wayland events cleanly

  @bad @P0
  Scenario: Reject hardcoded GdkEvent byte-offset memcpy hacks in PGTK C bridge
    Given core/abi/c_bridge/pgtk_bridge.c decodes GTK3/GDK3 events
    When any raw memcpy(..., p + N, ...) byte-offset hack remains in pgtk_bridge.c or core/ui/pgtk.blood
    Then check_arch_yaml.py rule m8_no_raw_gdk_offset_memcpy exits non-zero and blocks gate G18
    And invariant: M8b uses official <gtk/gtk.h>/<gdk/gdk.h>/<pango/pangocairo.h> structs while keeping lazy dlopen for zero batch/TTY cost

  @bad @P0
  Scenario: Reject remaining diff-fuzz, subr arity, or unbound defvar parity debt
    Given the differential surface and fuzzer audit runs against vanilla GNU Emacs 32.0.50
    When diff_fuzz_unique_divergences > 0, subr_arity_mismatches > 0, or defvar_unbound > 0
    Then RETRO-W2-1 / RETRO-W2-2 gates fail and block Wave W2 closure
    And invariant: text-property plist order, string nreverse, C subr arities, and core DEFVARs match Oracle Emacs 32.0.50 1:1

  @happy @P0
  Scenario: Wave W2 closes with DisplayList, clean GTK3/Wayland bridge, 0 fuzz/arity/defvar debt, and 0 regressions
    Given Wave W2 tasks 17 through 23 are closed with two distinct clean passes and independent reviews
    When Wave W2 acceptance executes measure_delta.py gate vs snapshot_w1.json, check_arch_yaml.py --wave W2 --report, poc_h3, poc_h4, poc_h5, real_ux_audit, and bench_gate
    Then m8_no_raw_gdk_offset_memcpy passes, diff_fuzz_unique_divergences == 0, subr_arity_mismatches == 0, defvar_unbound == 0, poc_h3 == 40/40, ERT == 461/461, and 0 regressions occur
