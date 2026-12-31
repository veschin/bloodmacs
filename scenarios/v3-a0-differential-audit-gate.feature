Feature: V3 Wave A0 pure 4-layer full-surface reverse engineering, reference architecture synthesis, and Bloodmacs FP/contract diff

  @bad @P0
  Scenario: Reject incomplete compatibility surface that audits only src/*.c without headers, lib-src, or core lisp interfaces
    Given the GNU Emacs 32.0.50 compatibility surface spans 4 layers (80 src/*.c, 70 src/*.h, 6 lib-src/*.c, 24 core interface lisp/*.el)
    When full_re_manifest.json omits any layer or silently drops files or uncovered branches
    Then full_manifest.py --validate exits non-zero and blocks gate G03
    And invariant: all 180 files and 231 slices across all 4 layers are accounted for with explicit Evidence v2 metadata

  @bad @P0
  Scenario: Reject uncalibrated differential judge or silent false positives from cheap-model probe noise
    Given the 3-track differential audit engine runs with --planted-bad or receives a broken probe failing on Oracle GNU Emacs 32.0.50
    When --planted-bad exits 0 or a broken probe is misreported as a Bloodmacs defect instead of INVALID_PROBE
    Then calibration fails and blocks gate G02/G06
    And invariant: --planted-bad always exits non-zero and Oracle self-calibration guarantees 0% false positives across all 3 tracks

  @bad @P0
  Scenario: Reject premature engine edits before Stage 4 architecture and FP/contract diff review
    Given Wave A0 is a pure reverse-engineering and gap-analysis phase over frozen snapshot_w3
    When product engine code is mutated before full_diff_ledger.json and bloodmacs-architecture-and-fp-diff.md are reviewed
    Then WAVE-EXIT A0 rejects mixed measurements and blocks gate G07
    And invariant: all Stage 3 differential measurements run against the clean frozen snapshot_w3 binary

  @happy @P0
  Scenario: Wave A0 produces complete 4-layer reference architecture, 0%-FP diff ledger, and data-driven Stage 4 development backlog
    Given Tasks 01 through 06 are closed with verified passports across all 180 files and 231 slices
    When WAVE-EXIT A0 validates reference-architecture-emacs32.md, bloodmacs-architecture-and-fp-diff.md, and full_diff_ledger.json
    Then all 4 compatibility layers have verified per-subsystem FP/contract diff matrices and Stage 4 development tasks are sliced strictly from verified gaps
