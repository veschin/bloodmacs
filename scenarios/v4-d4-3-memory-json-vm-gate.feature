Feature: Wave D4.3 Auto-GC Memory Hygiene, Lazy AVX-512+SoA JSON/LSP, and elisp-benchmarks Parity

  @bad @P0
  Scenario: Reject unchecked loop memory leaks and redundant full-file open copies
    Given allocating elisp-benchmarks (bubble, elb-eieio, pack-unpack) and a 50.8 MiB Unix LF Org file
    When Bloodmacs executes them end-to-end
    Then auto-GC reclaims loop garbage (bm_gcs > 0; bubble RSS <= 75 MiB, elb-eieio <= 80 MiB) and 50.8 MiB file open avoids redundant EOL/Bytes copies (RSS <= 80 MiB)
    And invariant: no real or elisp-benchmark workload exceeds 1.5x Oracle Peak RSS

  @bad @P0
  Scenario: Reject slow scalar JSON HashTable bloat on 10 MiB LSP payloads
    Given a 10 MiB LSP JSON payload with 80,000 symbol records (160,001 JSON objects)
    When Bloodmacs parses and queries all 80,000 records via standard Elisp json-parse-buffer and gethash
    Then execution completes in <= 15 ms and <= 60 MiB Peak RSS with exact Oracle checksum parity and copy-on-write puthash compatibility
    And invariant: json_parse_10mb_lsp beats Oracle Emacs 32 by >= 5x in speed and >= 2x in memory with parity_ok true

  @happy @P0
  Scenario: All 14 official GNU ELPA elisp-benchmarks pass with parity and beat Oracle Emacs 32
    Given the official read-only GNU ELPA elisp-benchmarks corpus
    When d4_real_profiler.py runs all 14 benchmarks including pidigits, dhrystone, map-closure, and pack-unpack
    Then 14/14 pass with parity_ok true and every benchmark clears < 1.0x vs Oracle GNU Emacs 32.0.50
    And invariant: zero regressions vs snapshot_d3.json across 461/461 ERT and 66/66 bench_gate --strict-all
