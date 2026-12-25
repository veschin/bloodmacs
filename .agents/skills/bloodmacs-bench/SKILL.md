---
name: bloodmacs-bench
description: "Honest NFR-03 benchmark gate authoring rules for scripts/bench_gate/main.blood in Bloodmacs. Read before adding or tuning any benchmark workload."
---

# Bloodmacs `bench-gate` Standard

Every P0–P3 task adds its performance workloads to `scripts/bench_gate/main.blood` and MUST exit `0` (`< 1.0x` vs byte-compiled GNU Emacs 32.0.50, RSS `<=` C) while `--planted-slow` exits `2`.

## Mandatory Rules
1. **Oracle must be byte-compiled (`lexical-binding: t`):** Always wrap the GNU Emacs 32.0.50 benchmark harness in `(let ((lexical-binding t)) (require 'bytecomp) (let ((fn (byte-compile (lambda ...)))) ...))`. Never benchmark Blood against uncompiled interpreted Emacs unless explicitly benchmarking `eval` itself (where the outer harness is still byte-compiled and calls `(eval form t)`).
2. **Exact apples-to-apples inputs:** Use identical deterministic seeds, identical list/vector sizes, identical iteration counts, and identical verification checksums on both Blood and Emacs.
3. **Warmup + Median of 5 + Post-GC RSS:** Run 1 warmup pass, then 5 timed passes (`std.perf.now_ns()` in Blood, `(truncate (* 1e9 (- (float-time) t0)))` in Emacs), take `median5`, force GC on both sides before reading RSS (`std.perf.rss_bytes()` vs `/proc/self/status VmRSS`). Zero RSS parsing fails the gate.
4. **Anti-constant-folding:** Wrap benchmark runners in `@inline(never)` and pass accumulators/results to `.black_box()`. For `--planted-slow`, execute a genuine non-foldable `slow_scan_sim(vm, i)` inside the loop (never fake-scale timers!).
5. **Single-threaded lowest-priority execution:**
   ```sh
   ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build bench_gate.main --opt 3 --lto thin -o artifacts/tools/bench_gate
   BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bench_gate
   BLOOD_THREADS=1 nice -n 19 ./artifacts/tools/bench_gate --planted-slow # must exit 2
   ```
6. **Stop-Tuning Threshold:** If every new workload is **`<= 0.80x`** vs byte-compiled Emacs C and RSS `<=` C (and within task RSS cap), STOP optimizing and proceed directly to review and the next task!
7. **Profiling on `RETRO` (every 2 tasks):**
   - `blood profile bench_gate.main --prove` (verify 100% loop-proved)
   - `blood profile bench_gate.main --fn <hot_fn> --asm`
   - `blood profile bench_gate.main --alloc --runs 1 --warmup 0` (verify `copy=0` on hot sites!)
