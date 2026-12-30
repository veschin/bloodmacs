---
name: bloodmacs-integrity
description: "Mandatory anti-deception, end-to-end integration, and real-oracle verification rules for Bloodmacs. Read BEFORE starting, reviewing, or closing ANY task."
---

# Bloodmacs Engineering Integrity & Anti-Deception Standard

This skill exists because an earlier run produced ~45,000 lines of unwired libraries, fake `compat/` Elisp shims, 10-file mock "Doom" fixtures, apples-to-apples-violating benchmarks, and a hand-fabricated "88% parity" table while only 2/49 `emacs/test/src/*-tests.el` files actually passed and real Doom crashed on line 12 of `early-init.el`.

**Never repeat those failure modes. Every rule below is a hard blocker.**

---

## 1. The Six Forbidden Anti-Patterns (Instant Reject)

1. **Library Graveyard (Unwired Subsystems):**
   - Writing Blood modules (`editor/`, `os/`, `text/`, `ui/`, `libs/`, `abi/`, etc.) that are only tested from Blood unit tests and NOT callable as real Elisp `subr`/`DEFUN` functions in `./artifacts/tools/bloodmacs --batch --eval '(...)'`.
   - **Rule:** A subsystem does NOT exist until its Emacs Lisp primitives are live in `bloodmacs` CLI and pass the frozen `emacs/test/` suite for that subsystem.

2. **Fake `compat/` Shims & Embedded Elisp Clones:**
   - Embedding custom Elisp clones (`compat/core_ext`, `compat/packages`, `compat/doom`, or `ERT_BOOTSTRAP`-style shadows of `emacs/lisp/emacs-lisp/ert.el`) or reimplementing `doom sync`/`doom doctor`/`package.el`/`straight.el` in Blood instead of loading the real frozen `emacs/lisp/` and running real external tools.
   - **Rule:** Blood implements Emacs C-primitives (`emacs/src/*.c`) and, ONLY AFTER real unmodified `emacs/lisp/` runs end-to-end, profiled hot-path replacements under the exact Elisp names. Never create fake `compat/` or embedded `.el` shadows of Emacs Lisp or Doom.

3. **Toy Fixtures Masquerading as Real Integration:**
   - Creating a 10-file mock tree and claiming "unmodified Doom Emacs works" or dumping 3 tiny files and claiming "`loadup.el` bootstrap works".
   - **Rule:** Integration gates MUST run the real `./artifacts/tools/bloodmacs` binary against real frozen `emacs/lisp/loadup.el`, real `emacs/test/`, and real read-only Doom Emacs (`bin/doom`, `early-init.el`, `lisp/doom*.el`, real `DOOMDIR`).

4. **Fake "Interactive" Bypass:**
   - Throwing away the Elisp `Vm` before entering `-nw` and running a hardcoded nano-like key loop (`cli/tty_app.blood` style).
   - **Rule:** `bloodmacs -nw` MUST run a real Emacs command loop over the live `Emacs`/`Vm` instance (keymaps, buffers, windows, minibuffer, `call-interactively`, `redisplay`).

5. **Speculative Future-Task Spam & Hollow Stubs:**
   - Pre-creating untracked `??` directories for future tasks (`gui/` with 0 X11/Wayland/FFI calls, `compiler_native/` with 0 native codegen, etc.).
   - **Rule:** Work ONLY on the current active task/phase. Never pre-write future tasks. Never write "in-memory struct" fakes for OS/GUI/native-comp layers.

6. **Hand-Invented Progress / Parity Numbers & "DEFUN 100% = Parity" Fallacy:**
   - Writing "80% ready", "88%", or "100%" in chat, `README.md`, or `TODO.md` by hand from internal checkboxes or DEFUN registration counts alone.
   - **Rule:** NEVER conflate `1,516/1,516 DEFUN` registration with full engine/UI parity. Every parity report MUST come verbatim from running `python3 scripts/engine_parity_audit.py` (which machine-extracts `DEFUN`, `face-list`, `features`, `frame-parameters`, `system-configuration-features`, `error-message`, `defvar` types, `emacs/src/*.c` C-invoked hooks & `*-function(s)` callbacks, and `xdisp.c` render properties, printing both per-layer breakdowns and the equal-weight composite `TOTAL PARITY %` + bottleneck layer). Public `README.md` numbers MUST come from `./scripts/parity_report.sh`.

7. **Shallow / Synthetic-Only Verification Theater ("Green Smoke" While Core UX Is Broken) & Silent Stubs:**
   - Treating a shallow smoke pass (`M-x emacs-version` via a fake readline bypass, batch `font-family-list` returning 8 hardcoded strings, or synthetic loop JIT benchmarks) as proof that interactive editing, fonts, GUI, or native-comp actually work — or leaving unimplemented primitives silently returning `nil` instead of failing loudly.
   - **Rule:** Interactive, GUI, font, startup, and compiler claims MUST pass `python3 scripts/real_ux_audit.py --strict`, `python3 scripts/audit/poc_h4_interactive_tui_diff.py` (vanilla `-Q -nw` PTY diff against GNU Emacs 32.0.50), `python3 scripts/audit/check_arch_yaml.py` (`docs/arch/*.yaml` fitness rules), and the 5-axis non-compensatory Pareto ratchet `python3 scripts/audit/measure_delta.py gate artifacts/audit/baseline_b0.json <curr.json>` (zero regression on semantics, UX, perf, or GC safety even if another axis improves). Every fix targets vanilla GNU Emacs 32.0.50 first (never distribution-specific hacks).

---

## 2. Mandatory Gate Evidence Checklist (Before Closing ANY Task)

Every task closure and adversarial review MUST verify all 6 items:
1. **Live CLI Proof:** Exact command `./artifacts/tools/bloodmacs ...` proving the new primitives/behavior work from Elisp after regenerating `bloodmacs.bdmp` (not just Blood unit tests).
2. **Vanilla Oracle, YAML Fitness & 5-Axis Delta Proof:** `python3 scripts/audit/check_arch_yaml.py` PASS, `python3 scripts/audit/measure_delta.py` shows zero regressions vs `artifacts/audit/baseline_b0.json`, upstream ERT parity (`scripts/audit/poc_h1_full_ert_census.py`) does not regress, and on UI/startup/minibuffer/perf tasks `python3 scripts/real_ux_audit.py --strict` EXIT `0` + `scripts/audit/poc_h4_interactive_tui_diff.py` EXIT `0`.
3. **End-to-End Honest Benchmark:** Rebuilt `./artifacts/tools/bench_gate` EXIT `0` (`<= 0.80x` geomean vs byte-compiled Emacs 32.0.50, `RSS <= C`) AND `./artifacts/tools/bench_gate --planted-slow` EXIT `2` (see `bloodmacs-bench` skill).
4. **Tracker & Zero Dead/Untracked Artifacts:** `todo.py validate` EXIT `0`, `todo.py audit-links` EXIT `0`, `blood lint` clean, and `git status` has zero untracked `??` files and zero dead packages outside the live binary dependency graph.
5. **Whole-Class Fix Sweep:** Whenever any bug or doc error is found, sweep and fix the entire class of that bug across the repository, not only the single failing test.
6. **Adversarial Independent Review:** Fresh reviewer runs `./artifacts/tools/bloodmacs` directly against real vanilla GNU Emacs 32.0.50 (`emacs/test/` and `-Q -nw`), verifying all 6 points before `todo.py review NN "accept: ..."` and `todo.py done NN`!
