# Isotope V5 — Fresh-Agent Onboarding & Wave W0 Context Dossier

Read this document in full before starting ANY V5 task. It provides the complete operational context so a cold-start agent needs zero prior chat history.

## 1. Product Mission & Strict Scope
- **Target Product:** **Isotope** — clean-room native rewrite of **GNU Emacs 32.0.50** (`emacs/src/*.c`) in **Blood 0.0.22** (`/home/veschin/work/bloodmacs`).
- **Strict Product Priorities:**
  1. **#1 — 100% Drop-In Replacement for GNU Emacs 32.0.50:** Black-box behavioral equivalence. Unmodified `emacs/lisp/` and unmodified user packages (including the 311-package Doom Emacs configuration) MUST run with identical observable behavior (Fast Path for 99% common cases + Guarded Cold Escape Path for 1% rare Emacs semantics: raw non-UTF-8 bytes `0x3FFF80..0x3FFFFF`, `narrow-to-region`, marker `insertion-type`, `after-change-functions`, `file-name-handler-alist`, dynamic binding, `recursive-edit` + `C-g`, `emacs-module.h` v32, `emacsclient`).
  2. **#2 — Xx Faster Across All Parameters:** Cold start, package load, editing + syntax highlighting, regex/search, memory/GC, frame latency (`< 8 ms`), and OS/VFS/subprocess throughput.
- **Explicit Out-of-Scope:** `fLP` / P4+ platform vectors are **OUT OF SCOPE** in V5. NEVER touch `flp/` or `docs/design/`.
- **Zero Production Edits During V5:** NEVER modify `core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `workspace.blood`, `emacs/`, `artifacts/oracle/`, or `/home/veschin/.config/`. All V5 PoC code lives exclusively under `rnd/isotope_bakeoff/`.

## 2. Verified Ground Truth & Existing Assets on Disk
- **Canonical Read-Only Oracle Binary:** `artifacts/oracle/install/bin/emacs` (GNU Emacs **32.0.50**, built `--without-x` with `MODULES`, `THREADS`, `SQLITE3`, `TREE_SITTER`, `GNUTLS`, `DBUS`, `INOTIFY`, `LIBXML2`, `NATIVE_COMP`, `SECCOMP`, `SOUND`, `ZLIB`, `GMP`, `LCMS2`, plus `artifacts/oracle/install/bin/emacsclient`).
  - **WARNING:** System `/usr/bin/emacs` is **31.1** — NEVER use it as a 32.0.50 oracle!
- **Current Bloodmacs v1 Binary (Read-Only Baseline):** `artifacts/tools/bloodmacs` (note: passes 66/66 synthetic `bench_gate` yet runs **405x slower** on real `1.3 MiB` `xdisp.c` `c-mode` editing: `51.1 s` vs `0.26 s` on Emacs 32!).
- **Host Toolchain:** `blood 0.0.22`, `gcc`, `clang`, `strace`, `tmux`, `xvfb-run` on `PATH` (no `perf`). Source tree of pinned Emacs 32.0.50 is read-only at `emacs/` (including `emacs/src/*.c`, `emacs/lisp/`, `emacs/test/`).
- **Doom Emacs Package Tree (Read-Only):** `/home/veschin/.config/emacs/.local/straight/build-32.0.50/` (`311` built packages; `305` load cleanly in `-Q --batch`, `4` need external/unbuilt deps: `vterm`, `aidermacs`, `mu4e-compat`, `company-coq`; `2` are asset-only) and `/home/veschin/.config/emacs/.local/straight/repos/` (`303` git repos containing upstream tests & source).
- **Existing Verified Artifacts (Read First):**
  - `artifacts/audit/emacs32_arch_digest.json` — Complete deterministic extraction of all `152` `emacs/src/*.c` (`73` active Linux C-files + `17` omitted Linux files + macOS/Windows adapters), `98` `*.h`, `1,516` unique Linux `DEFUN`s, `1,679` `emacs/lisp/*.el`.
  - `artifacts/audit/bloodmacs_arch_xray.json` — Full 5-package Bloodmacs v1 forensics & `B01..B10` bottlenecks.
  - `artifacts/audit/isotope_learning_pocs.json` — 4 executed Blood 0.0.22 learning PoCs (SSO `24B` `InlineRawStr` `2.13x`, generational nursery `5.16x`, `std.mem.Arena` `9.51x`, `32B` unwind `6.30x`, 1-core `u8x64` SIMD `144 GB/s` / `3.08x`, `PoolTasks` `1.82x` SLOWER on sub-ms scans, `@derive(std.SoA)` `7.77x` on 2-field scan).
  - `scripts/e2e_xray/` — 6-layer E2E X-ray probe (`xray_probe.el`), runner + anti-theater validator (`xray_runner.py`), authoring rules (`SCENARIO_CONTRACT.md`), aggregator (`aggregate_xrays.py`), 311-package auditor (`audit_311_doom_packages.py`), and 33 validated `.el` scenarios under `scripts/e2e_xray/scenarios/` (+ `e2e_magit_dev_session.el`; note `w4_03_whichkey_hydra_transient_menus.el` currently fails on step 4).
  - `scripts/audit/pty_screen_judge.py` — Reusable deterministic `MiniVT100(cols=80, rows=24)` terminal emulator & `encode_key()`.
  - `e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.json` & `.yaml` — Aggregated physics across 33 validated scenarios (`165` steps, `705` features, `155/305` Doom pkgs, `59.1M` conses, `98.8%` median ephemeral death, `45.8 B` avg string, `4.51M` syscalls / `86.5%` `openat`, `97.9%` edit locality within `256 B`, `4.21M` regex calls, `569k` `parse-partial-sexp` calls avg span `88.7k` chars, `99.74%` ASCII, max single line `3.79M` chars).
  - `e2e_xray_out/doom_311_audit.yaml` — Load status, timings, and `1,438`-edge dependency graph of all 311 Doom packages.

## 3. Mandatory Engineering Laws for V5 (Applies to Wave W0 AND Every Downstream Wave!)
1. **Unbreakable 8-Stage Lifecycle (`AGENTS.md §0.0`):** NEVER exempt Wave 0 or any tooling/foundation wave from the 8 stages. Every wave executes strictly in order:
   - Stage 1: Analytics (Problem Discovery & Next Steps)
   - Stage 2: Research **+ Mandatory Blocking Adversarial Research Critique & Breakdown** (5-point stress test: false negatives, false positives/theater, host feasibility, side effects, meta-blind-spot hunt -> explicit Kill/Keep/Combine verdicts)
   - Stage 3: Solution Design (Mandatory >=3-Pass Refinement Loop)
   - Stage 4: Prototyping & Empirical Approach Selection (run 2–3 competing PoCs sequentially against real Emacs 32 + planted ground-truth cases; select winner strictly by measured metrics)
   - Stage 5: Analytics — Atomic Task Decomposition (slice Stages 6–7 strictly from Stage 4's empirical winner — ZERO pre-baked implementation guesses before Stage 4!)
   - Stage 6: Implementation
   - Stage 7: Adversarial Review (2 consecutive clean passes, failure paths, whole-class sweep, `AGENTS.md §0.2` postmortem)
   - Stage 8: Acceptance & Live Integration into the running project contour (`--no-ff` merge)
2. **Zero Fantasy Points:** Both W0 discovery/decomposition approach selection (Stage 4) and W1..W3 Isotope architecture choices are decided strictly by running competing PoCs against real GNU Emacs 32.0.50 workloads and planted ground-truth checks.
3. **Closed-Loop Denominators:** Always measure `numerator / real denominator` (`X/1,516` C-primitives, `X/305` Doom packages, non-batch contours, negative/durability paths, `>=3 open + >=2 holdout` fixtures per discovered module).
4. **Sequential Local Host Discipline:** Parallel agents author ONLY disjoint files and NEVER run `blood build/check/test` or heavy Oracle runs concurrently. All local builds/validations execute sequentially with `nice -n 19 BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native`.
5. **English-Only Repository Artifacts:** Every file written into this repository MUST be strictly English.
