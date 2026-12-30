---
name: bloodmacs-profile
description: "Use when profiling Bloodmacs performance against GNU Emacs 32.0.50 on real user workflows (bdoom sync, bdoom sync -u, bdoom run -nw, cold start, .el/.elc load, macroexpand, bytecomp), hunting allocation/PMU hotspots, or investigating why a command is slower than Emacs."
---

HARD GATE: Never guess performance causes from code reading or quote metrics from memory. Every claim MUST come from a live A/B run of `./artifacts/tools/bloodmacs` against `artifacts/oracle/install/bin/emacs` via the scripts below, strictly single-threaded and lowest priority (`nice -n 19`).

## Current state
- Verified 2026-12-29 against `artifacts/tools/bloodmacs` + `artifacts/oracle/install/bin/emacs` (GNU Emacs 32.0.50).
- Available hardware/runtime profilers: `blood profile --bin` (PMU insns/cycles/IPC/branch/L1D/regime + ABBA `--against` + `--alloc` runtime sites + `--profdata`), `strace -f -tt -e trace=execve`, `hyperfine`, and Elisp load/GC/subprocess advice instrumentation.
- `perf` and `libprof.so` are not installed (`perf_event_paranoid=2`); use `blood profile --alloc` + `blood profile --against` + `profile-elisp.py` + `strace` instead of `--sample`.

## Scripts (absolute paths)

| Script | Purpose | Mutates state? |
|---|---|---|
| `/home/veschin/work/bloodmacs/scripts/audit/poc_h3_layered_invariants.py` | Layered L1–L5 invariants + 500 KiB mid-edit gap-search latency ratio vs Oracle GNU Emacs 32.0.50 | No |
| `/home/veschin/work/bloodmacs/scripts/audit/measure_delta.py` | 5-axis non-compensatory Pareto snapshot/diff/gate against `artifacts/audit/baseline_b0.json` (incl. `l3_gap_cliff_500k` and idle wakeups Hz) | No (writes only to `--out`) |
| `/home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/scout-env.py` | Probe binaries, `.bdmp` flags (`post_inited`, `native_comp`), PMU/tool availability (JSON) | No |
| `/home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-workflow.py` | Paired ABBA PMU, `--alloc`, PTY first-frame boot, and `execve` profiling across user workflows | No (unless `--allow-mutate` for live `doom-sync`/`doom-sync-u`) |
| `/home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-elisp.py` | Ranked Elisp `load`, `call-process`, and GC breakdown vs GNU Emacs 32 (JSON) | No |

## Mandatory Profiling Protocol (4 Steps)

1. **Scout the environment first (always):**
   ```sh
   python3 /home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/scout-env.py
   ```
   Verify `bloodmacs.exists`, `oracle_emacs.exists`, `vm_flags.parsed` (`post_inited`, `native_comp`), and `capabilities.blood_profile_pmu`.

2. **Profile real user workflows A/B (never micro-only):**
   ```sh
   # Cold startup + PMU + exact runtime allocation sites
   python3 /home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-workflow.py --workflow cold-eval --with-alloc
   # Real Doom CLI & interactive -nw boot with child-process execve waterfall
   python3 /home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-workflow.py --workflow doom-version --with-execve
   python3 /home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-workflow.py --workflow doom-boot-nw --with-execve --timeout 15
   # Real Elisp macroexpand & byte-compile A/B + allocs
   python3 /home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-workflow.py --workflow el-macroexpand --with-alloc
   python3 /home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-workflow.py --workflow el-bytecomp --with-alloc
   # Real cold-sync & native-comp package audit (loaddefs-generate, multi-package byte-compile, magit .elc/.eln + MD5)
   python3 /home/veschin/work/bloodmacs/scripts/real_ux_audit.py --strict
   ```
   For mutating `doom-sync` / `doom-sync-u`, explicitly pass `--allow-mutate --with-execve --timeout 300` ONLY when authorized, or isolate `DOOMDIR`/`EMACSDIR` in `/tmp`. NEVER cite synthetic tight-loop JIT benchmarks as proof of `.eln` performance; always measure compiling and running a real multi-file package (`magit`) with bit-exact output MD5 parity against Oracle Emacs 32.

3. **Break down Elisp loads, hooks, GC, and subprocesses:**
   ```sh
   python3 /home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-elisp.py --preset doom-cli-lib
   python3 /home/veschin/work/bloodmacs/.agents/skills/bloodmacs-profile/scripts/profile-elisp.py --preset doom-init
   ```

4. **Produce the mandatory Profiling Artifact:**
   Every profiling session MUST end with a table showing:
   - Workflow name, Bloodmacs median ms / RSS / insns, Oracle Emacs 32 median ms / RSS / insns, Ratio (`BM/Emacs`), Regime (`ALLOCATOR_BOUND` / `FRONTEND_BOUND` / `COMPUTE_BOUND` / `SUBPROCESS_BOUND`), and exact top hotspot (`file:line`, Elisp file, or spawned binary).

## Escape Valves
- `[PERF_UNAVAILABLE]`: `blood profile --sample` fails when `perf` / `libprof.so` are absent; fall back to `blood profile --alloc` + `blood profile --profdata` (PGO) + `profile-elisp.py` + `strace`.
- `[MUTATION_GUARD]`: Never run `doom-sync` / `doom-sync-u` against the owner's live `~/.config/emacs` without explicit approval or `--allow-mutate`.

## Failure Modes

| Symptom | Cause | Fix |
|---|---|---|
| `blood profile --against` exits with even runs error | `--against` requires even `--runs >= 6` for ABBA pairing | Use `profile-workflow.py` (auto-clamps to even `>= 6`) |
| `regime=ALLOCATOR_BOUND` with huge `heap_allocs` | Hot `Vm` helper (`Vm.equal`, reader, dump loader) allocates per call | Run `--with-alloc` and inspect `top_sites` (`file:line`) |
| `doom-boot-nw` takes >5s before first PTY byte | Synchronous child spawns (`straight` rebuilds, `native-compile-async`) during startup | Run `--workflow doom-boot-nw --with-execve` and inspect `first_spawns` |
| `post_inited=nil` in `scout-env.py` | `bloodmacs.bdmp` lacks `bloodmacs--dump-post-inited`, triggering slow `post_init_expr` every startup | Check `cli/main.blood` dump-post-init fast path and `.bdmp` generation |
| `blood profile --sample` says `perf not found` | Host lacks `perf` and `libprof.so` | State `[PERF_UNAVAILABLE]` and use `--alloc` + `--profdata` + `profile-elisp.py` |
| `loaddefs-generate` or `emacs-lisp-mode` `re-search-forward` is 5x–20x slower than Emacs while raw ASCII buffer search is faster | `parse-sexp-lookup-properties = t` triggers full-buffer `collect_syntax_prop_runs` on regexes with `uses_syntax == false` (disabling `fastmap`), or non-cached `bytepos_to_charpos` is O(N^2) on multibyte buffers | Guard `collect_syntax_prop_runs` behind `prog.uses_syntax`, restrict to `[search_lo..search_hi]`, and use `*_cached` byte/char conversions |
| Real-package `.eln` runs slower than `.elc` despite faster tight loops | `exec_native_func` allocates & copies the entire unit `consts_buf` per call / per `vm.mut_epoch` bump, or bounces via `NC_HOST_*` trampolines | Cache `consts_cache` on `CompUnitCode` keyed by `(cu_val, gc_epoch)`, never refresh on `vm.mut_epoch`, and profile real package calls (`magit`) |

## Session Mistakes
- Never benchmark `loaddefs-generate` twice into the same output file without deleting it between runs (`loaddefs-generate` incremental mode skips unchanged files on run 2!).
- Never run `(setq noninteractive nil)` globally inside `--batch` probes (Oracle Emacs hangs waiting for interactive input); bind `(let ((noninteractive nil)) ...)` locally.

Self-check before yielding: did every latency, instruction count, RSS, and hotspot come from live A/B script output above (`nice -n 19`), with zero guessed causes?
