# E2E X-Ray Scenario Authoring Contract (Strict)

Every E2E scenario `.el` file under `scripts/e2e_xray/scenarios/` MUST follow this contract so the automated 6-layer X-ray runner (`scripts/e2e_xray/xray_runner.py`) can record, profile, validate, and diff it across GNU Emacs 32.0.50 and candidate engines.

## 1. Boilerplate Header (Exact)

```elisp
;;; <scenario_id>.el --- <short English title> -*- lexical-binding: t; -*-

(load (expand-file-name "scripts/e2e_xray/xray_probe.el") nil t)
(require 'cl-lib)

(defvar xray-doom-build-dir "/home/veschin/.config/emacs/.local/straight/build-32.0.50")
(defvar xray-out-dir (or (getenv "XRAY_TMPDIR") "/tmp/isotope_xray"))
(make-directory xray-out-dir t)

;; Register Doom straight build dirs on load-path (read-only)
(let ((xray--in-probe t))
  (dolist (d (directory-files xray-doom-build-dir t "^[^.]"))
    (when (file-directory-p d)
      (add-to-list 'load-path d))))
```

## 2. Step Structure (`xray-run-step`)

- A scenario MUST have **4 to 6 real, cohesive user workflow steps** wrapped in `(xray-run-step "step_N_slug" ...)`.
- **Step 1** MUST load the target package cluster (`require`) inside `xray-run-step` so the package dependency graph (`require` edges) and `.elc` loading cost are captured cleanly.
- Each `xray-run-step` body MUST return an alist with keys:
  - `'contract`: deterministic, human-readable observable outputs (buffer size, line count, point, `visible_faces_sample`, query results, filtered candidates, transformed text excerpt, disk file byte count & SHA-256). Use `(xray--buffer-snapshot)` for buffer-centric steps and append extra contract keys to `(cdr (assq 'contract snap))`.
  - `'data_shape`: structural metrics (e.g. candidate count, headings count, overlays count — automatically populated by `xray--buffer-snapshot`).
  - `'invariants`: alist of semantic invariants actually exercised in that step (e.g., `(cons 'overlays_active t)`, `(cons 'text_properties_active t)`, `(cons 'narrowing_active t)`, `(cons 'undo_tree_used t)`, `(cons 'regex_engine_used t)`). Use `:json-false` for boolean false (never raw `nil` if you want JSON `false`).

## 3. Hard Quality & Anti-Theater Rules (Mechanically Enforced)

1. **ZERO unit-test wrappers:** NEVER call `ert-run-test` or `ert-deftest`. Exercise real end-user package workflows on real data (real repo files like `emacs/src/xdisp.c`, `emacs/lisp/org/org.el`, `emacs/lisp/emacs-lisp/seq.el`, or realistic generated inputs of substantial size — e.g. 200+ headings / 3,000+ candidates / 50+ edit operations).
2. **100% Deterministic across 3 runs:** NEVER embed wall-clock timestamps, `current-time`, PIDs, random numbers, or `XRAY_TMPDIR` absolute paths inside `'contract` fields! (Write temp files to `xray-out-dir`, but only put deterministic counts/excerpts/SHA-256 in `'contract`.)
3. **Zero side effects on repo or user home:** NEVER modify files in `/home/veschin/work/bloodmacs` or `/home/veschin/.config/`. Write ONLY inside `xray-out-dir`. Keep all temp buffers cleaned up or isolated.
4. **Runs cleanly in `--batch -Q`:** Avoid commands that block waiting for interactive TTY input (e.g., `read-from-minibuffer`, `y-or-n-p`, `read-char`). Drive package APIs programmatically so batch execution completes in `< 5 seconds` on GNU Emacs 32.
   - **Simulated command-loop tip (learned from Pilot 3):** When calling commands that depend on interactive command boundaries (like `undo-fu-only-undo`/`redo`, `evil` repeat, or `transient`), explicitly call `(undo-boundary)` after each simulated command and set `last-command` / `this-command` cleanly.
   - **Determinism tip (learned from Pilot 1):** Avoid `ox-html` (`org-export-new-reference` calls `random`) and avoid `current-time`/`format-time-string`/user-specific paths inside `'contract`.
5. **Non-trivial real workload:** Total scenario MUST exercise `>= 4` steps, `>= 3` rich contract steps, `>= 5,000` cons allocations, `>= 100` elementary ops, and `>= 5` distinct tracked operation types.
6. **Author-only rule:** Subagents MUST ONLY read target packages and write the single assigned `.el` file under `scripts/e2e_xray/scenarios/`. Subagents MUST NOT run `xray_runner.py`, `emacs`, or `bloodmacs` (the coordinator runs all validations sequentially).
