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
   - Embedding thousands of lines of custom Elisp clones (`compat/core_ext`, `compat/packages`, `compat/doom`) or reimplementing `doom sync`/`doom doctor`/`package.el`/`straight.el` in Blood instead of loading the real frozen `emacs/lisp/` and running real external tools.
   - **Rule:** Blood implements Emacs C-primitives (`emacs/src/*.c`) and, ONLY AFTER real Doom runs end-to-end, profiled hot-path replacements under the exact Elisp names. Never create fake `compat/` reimplementations of Emacs Lisp or Doom.

3. **Toy Fixtures Masquerading as Real Integration:**
   - Creating a 10-file mock tree and claiming "unmodified Doom Emacs works" or dumping 3 tiny files and claiming "`loadup.el` bootstrap works".
   - **Rule:** Integration gates MUST run the real `./artifacts/tools/bloodmacs` binary against real frozen `emacs/lisp/loadup.el`, real `emacs/test/`, and real read-only Doom Emacs (`bin/doom`, `early-init.el`, `lisp/doom*.el`, real `DOOMDIR`).

4. **Fake "Interactive" Bypass:**
   - Throwing away the Elisp `Vm` before entering `-nw` and running a hardcoded nano-like key loop (`cli/tty_app.blood` style).
   - **Rule:** `bloodmacs -nw` MUST run a real Emacs command loop over the live `Emacs`/`Vm` instance (keymaps, buffers, windows, minibuffer, `call-interactively`, `redisplay`).

5. **Speculative Future-Task Spam & Hollow Stubs:**
   - Pre-creating untracked `??` directories for future tasks (`gui/` with 0 X11/Wayland/FFI calls, `compiler_native/` with 0 native codegen, etc.).
   - **Rule:** Work ONLY on the current active task/phase. Never pre-write future tasks. Never write "in-memory struct" fakes for OS/GUI/native-comp layers.

6. **Hand-Invented Progress / Parity Numbers:**
   - Writing "88%" or "100%" in `README.md` or `TODO.md` by hand from internal checkboxes.
   - **Rule:** Every parity number in `README.md` MUST come verbatim from running `scripts/parity_report.sh` against real `./artifacts/tools/bloodmacs` on `emacs/test/` and real Doom.

---

## 2. Mandatory Gate Evidence Checklist (Before Closing ANY Task)

Every task closure and adversarial review MUST verify all 5 items:
1. **Live CLI Proof:** Exact command `./artifacts/tools/bloodmacs ...` proving the new primitives/behavior work from Elisp (not just Blood unit tests).
2. **Real Oracle Proof:** Exact pass/fail count from `scripts/parity_report.sh` on real `emacs/test/` files (showing real delta before -> after).
3. **End-to-End Honest Benchmark:** Same Elisp / `.elc` / CLI workload executed on both `./artifacts/tools/bloodmacs` and `artifacts/oracle/install/bin/emacs` (see `bloodmacs-bench` skill).
4. **Zero Dead/Untracked Artifacts:** `git status` has zero untracked `??` files and zero dead packages outside the live binary dependency graph.
5. **Adversarial Review Must Try to Break the Claim:** Reviewers MUST run `./artifacts/tools/bloodmacs` directly against real `emacs/test/` or real Doom — never rubber-stamp passing unit tests!
