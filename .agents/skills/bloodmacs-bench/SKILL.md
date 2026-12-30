---
name: bloodmacs-bench
description: "Honest NFR-03 benchmark gate authoring rules for scripts/bench_gate/main.blood in Bloodmacs. Read before adding or tuning any benchmark workload."
---

# Bloodmacs `bench-gate` Standard (Honest End-to-End Rules)

Every benchmark in `scripts/bench_gate/main.blood` MUST measure **apples-to-apples real work** and exit `0` (`< 1.0x` vs byte-compiled GNU Emacs 32.0.50, RSS `<=` C) while `--planted-slow` exits `2`.

## Mandatory Honesty Rules (Zero Exceptions)

1. **NO In-Process Blood Struct vs Emacs Elisp Cheating:**
   - **FORBIDDEN:** Calling a raw Blood struct (`BufferTable.insert`, `TimerQueue`, `DisplayEngine`, `json_parse_bytes`, `doom_boot_tty_smoke`) directly in Blood and comparing it to GNU Emacs executing Elisp or spawning a fresh `emacs` process.
   - **REQUIRED:** Any Elisp-visible feature (buffers, search/regex, files, processes, timers, JSON/XML/SQLite, keymaps, packages, Doom) MUST execute the **exact same Elisp / `.elc` workload** (or the **exact same CLI subprocess command**) on both `./artifacts/tools/bloodmacs` and `artifacts/oracle/install/bin/emacs`.
   - Pure Blood data-structure microbenchmarks (e.g., slab allocator, gap-buffer raw throughput) are allowed ONLY for low-level engine profiling and MUST be clearly segregated under `[micro-internal]` — they NEVER count as Emacs subsystem parity or replace the Elisp end-to-end benchmark!

2. **NO Process-vs-InProcess Comparison:**
   - If the Emacs oracle spawns a subprocess (`artifacts/oracle/install/bin/emacs`), Bloodmacs MUST ALSO spawn a subprocess (`artifacts/tools/bloodmacs`) with the exact same flags, dump image, and input files.
   - Startup / `.bdmp` / Doom boot benchmarks MUST compare comparable images (full `loadup.el` `.bdmp` vs full Emacs `.pdmp` — never a 3-file dump vs full Emacs!).

3. **NO Toy Mocks Labeled as Real Systems:**
   - Never label a 10-file synthetic fixture as `Doom Emacs` or a 3-file list as `loadup.el`.
   - `doom_sync` and `doom_boot_*` benchmarks MUST invoke real `bin/doom` and real unmodified Doom Emacs sources on the exact same `DOOMDIR`.

4. **Oracle Must Be Byte-Compiled (`lexical-binding: t`):**
   - Wrap Emacs in-process Elisp loops in `(let ((lexical-binding t)) (require 'bytecomp) (let ((fn (byte-compile (lambda ...)))) ...))`. Never benchmark Blood against uncompiled interpreted Emacs unless explicitly benchmarking `eval` itself.

5. **Exact Inputs, Warmup + Median of 5, Post-GC RSS, Anti-Constant-Folding:**
   - Identical deterministic seeds, sizes, iteration counts, and verified checksums on both sides.
   - 1 warmup + 5 timed runs (`median5`), forced GC before reading RSS (`VmRSS`).
   - `@inline(never)` + `.black_box()`; `--planted-slow` executes genuine un-foldable work and MUST exit `2`.

6. **Single-Threaded Lowest-Priority Execution (Rebuild After Every `core/` Change):**
   ```sh
   ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build bench_gate.main --opt 3 --lto thin -o artifacts/tools/bench_gate
   BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bench_gate
   BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bench_gate --planted-slow # must exit 2
   ```

7. **Stop-Tuning Threshold:** Once an honest end-to-end workload is **`<= 0.80x`** vs byte-compiled Emacs C and RSS `<=` C, STOP tuning and move on.

8. **Real-Package Compiler, 5-Axis Pareto Ratchet & Native-Comp Honesty (NO Synthetic Loop Substitution):**
   - **FORBIDDEN:** Citing tight integer/list micro-loop JIT numbers as proof that `.eln` native compilation or `bdoom sync` cold builds are fast or equivalent to GNU Emacs, or masking a perf regression (e.g. `l3_gap_cliff_500k` or idle wakeup Hz) behind wins on another axis.
   - **REQUIRED:** Verify real multi-file packages (`magit` single-file + full 47-file `.elc`/`.eln` compile times, real `.eln` vs `.elc` runtime on `magit-status-setup-buffer` / `magit-process-git-arguments` with bit-exact output MD5 parity, `loaddefs-generate` deleting the output file before each run, and multi-package `byte-compile-file`) against `artifacts/oracle/install/bin/emacs`, and pass `python3 scripts/audit/measure_delta.py gate artifacts/audit/baseline_b0.json <curr.json>`.
