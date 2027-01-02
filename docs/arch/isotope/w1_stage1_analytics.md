# Wave W1 Stage 1 — Analytics: 14-Module Coupling Physics, Upward Callbacks, 14-vs-13 Verdict & Judge Gaps

## 1. Verified Wave W0 Handoff Denominators
All figures below were re-verified live on disk via `todo.py`, `audit_module_completeness.py --strict --planted-pd`, `analyze_coverage_gaps.py`, and `extract_fixtures.py --verify-all-modules`:

| Dimension | Verified Value | Source / Verification |
|---|---:|---|
| Discovered bottom-up modules | 14 | `module_ownership_map.yaml` (`L0..L6`, `0` orphans, `0` SCC cycles) |
| Module DAG edges | 38 | `module_ownership_map.yaml` (`Core_Values_GC` fan-in `13`; leaf layers fan-in `0`) |
| Active Linux C-files / DEFUNs | 97 / 1,525 (+2 GC watchers) | `audit_module_completeness.py --strict` (`6/6` `XC`, `5/5` `PD`) |
| Live C-primitives exercised (`--without-x`) | 1,014 / 1,412 (`71.81%`) | `coverage_gaps.yaml` (isolated Clang `llvm-cov`, `256` startup hits removed) |
| Working Doom packages covered | 303 / 305 (`99.34%`) | `coverage_gaps.yaml` (`116/305` Tier 2/3 profiler active) |
| Globally disjoint fixtures | 36 Open / 25 Holdout (`61` records) | `e2e_fixtures/manifest.json` (`0` global cross-module overlap, `14/14` verified) |
| High-span scenarios (`>= 10/14` modules) | 18 Open / 15 Holdout | Directly usable as W1 multi-module glue integration seeds |
| Pending GUI-only DEFUNs | 86 | Tagged `ORACLE_BLOCKED_NEEDS_PGTK_32_0_50` |

## 2. Two-Speed Coupling Physics Across the 14 Modules
Empirical tracing across `GLOBAL_ARCHITECTURE_ATLAS.json` splits the 14-module DAG cleanly into two distinct physical regimes:

1. **Tight Zero-Copy Inner Kernel (`12` tight edges):** `Core_Values_GC` (L0), `Buffer_Text_Markers` (L2), `TextProps_Overlays` (L3), `Search_Syntax` (L3), and `ElispVM_Eval` (L4).
   - Hot co-occurrence peaks: `702,370` `Regex <-> TextProps`, `518,054` `Regex <-> Syntax`, `249,162` `Syntax <-> TextProps`, `104,172` `Buffer <-> Regex`.
   - Heap churn: `68.0M` conses (`98.2%` median ephemeral death, `10.0%` wall time in GC), `844 MB` strings (`48.2 B` weighted mean).
   - Historical failure proof (`comparison_bloodmacs_v1.yaml`): Bloodmacs v1 passed `66/66` synthetic `bench_gate` yet ran **405x slower** on real `1.3 MiB` `xdisp.c` `c-mode` editing (`68.7k` `parse-partial-sexp`, `65.3k` `looking-at`, `18.8k` `re-search-forward`, `9.3k` `get-text-property`).
2. **Loose, Async & Syscall Boundaries (`12` loose edges):** `VFS_Files` (L2 — `5.96M` `openat` = `87.8%` of `6.78M` total syscalls), `Runtime_EventLoop` (L4), `Input_CmdLoop` (L5), `Observability_Dump` (L5), `Display_Core` (L5), `GUI_PGTK_Fonts` (L6), `NativeCodecs_Data` (L6), and `FFI_DynamicModules` (L6).

## 3. Critical Architectural Tension: 30 Upward Re-Entrant Callbacks in Lower Layers (`L0..L3`)
Scanning `emacs/src/*.c` across `L0..L3` reveals **30 `DEFVAR_LISP` hook/callback/handler surfaces** owned by lower layers that must invoke `L4 ElispVM_Eval` mid-operation and tolerate re-entrant mutation of `L0..L3` state:
- `L0 Core_Values_GC` (`1`): `post-gc-hook`.
- `L1 Coding_Mule` (`10`): `select-safe-coding-system-function`, `auto-composition-function`, `compose-chars-after-function`, etc.
- `L2 Buffer_Text_Markers` (`9`): `before-change-functions`, `after-change-functions`, `first-change-hook`, `buffer-list-update-hook`, `kill-buffer-query-functions`, `buffer-access-fontify-functions`, etc.
- `L2 VFS_Files` (`6`): `file-name-handler-alist`, `after-insert-file-functions`, `set-auto-coding-function`, `write-region-annotate-functions`, etc.
- `L3 TextProps_Overlays` (`2` + interval/overlay property hooks): `char-property-alias-alist`, `inhibit-point-motion-hooks`, `modification-hooks`, `insert-in-front-hooks`, `insert-behind-hooks`.
- `L3 Search_Syntax` (`2`): `forward-comment-function`, `find-word-boundary-function-table`.

Any glue design that only connects `L4 -> L3 -> L2 -> L1 -> L0` top-down fails real Emacs semantics; any design that imports `L4` from `L2` creates an illegal SCC cycle. Wave W1 MUST solve upward re-entrant callbacks cleanly under Blood 0.0.22 ownership rules.

## 4. Bloodmacs v1 `HostState` Monolith Root-Cause Anatomy
From `artifacts/audit/bloodmacs_arch_xray.json` and `core/host.blood`:
- `130` production files (`289,442` LOC), `55` files exceeding `1,500` LOC (up to `21,236` LOC in `core/runtime/bytecode.blood`, `14,178` in `host_os.blood`, `12,143` in `host_editor.blood`, `10,201` in `host_ui.blood`).
- Single mutable god-struct `vm.host[0]` aggregates processes, buffers, overlays, keymaps, frames, codecs, and symbol caches inside one monolithic `core` package holding every host capability and FFI link.
- Hardcoded central `subr_id` dispatch router (`600..1435`) requires modifying core files whenever any new subsystem is added.

## 5. `FFI_DynamicModules` Evaluation (`14` vs `13` Modules)
- **Facts:** `FFI_DynamicModules` (L6) owns `1` Elisp DEFUN (`module-load`), `2` C files (`dynlib.c`, `emacs-module.c`), `deps: [Core_Values_GC]`, `100%` hit (`1/1`), `5` sub-probes (`3` Open / `2` Holdout).
- **Recommendation: Keep `14` modules.** Although it exposes only 1 Lisp `DEFUN`, `emacs-module.h` v32 defines a bidirectional host C-ABI (~70 `emacs_env` function pointers, global/local GC handle reference counts, non-local-exit crossing, and C-to-Lisp `funcall` re-entrancy) fundamentally different from `NativeCodecs_Data`'s one-way leaf C library calls (`SQLite`/`JSON`/`XML`/`Zlib`/`TLS`/`TreeSitter`). Keeping `14` preserves W0's audited `0`-leakage manifest and prevents C-ABI safety invariants from being buried inside a 134-DEFUN codec battle in W2.

## 6. Live-Verified Blood 0.0.22 Compiler Constraints
Verified directly against `blood 0.0.22 (#22a8a91f)` in an isolated multi-package workspace probe:
- **Absent in 0.0.22:** NO `dyn Trait`, NO associated types, NO generic trait methods, NO storable closures (`layer` also forbids capturing `mut` borrows -> `layer_captures_borrow`).
- **Present and verified live:** multi-package `Workspace` (`workspace.blood` + `.Path` deps + per-package `caps: []`), `fn(mut State, u64) -> u64` function pointers stored in `Vec<Slot>`, first-class `service` / `layer` / `provide` with `std.cell.Cell<u64>` interior mutability, and generic `<T: Trait>` monomorphization.
- **Preliminary hardware signal (50M-iter synthetic probe):** `service/layer` (`Tracer.Noop` `1.20 ms`, `TracerCell` `1.20 ms`) and direct static calls (`1.20 ms`) inline cleanly at `--opt 3`, whereas indirect `fn` pointers block cross-call inlining (`271.05 ms`, `~5.4 ns/call`). Stage 4 MUST use realistic non-foldable `>= 50 ms` multi-module workloads to measure true dispatch and tracing cost.

## 7. Judge & Fixture Gaps Discovered (`JG-01..JG-05`)
Before Stage 4 runs `judge.py --domain glue`, Wave W1 MUST close 5 concrete gaps in W0's harness:
1. **`JG-01` Missing `glue` Open/Holdout fixtures:** Derive `>= 3` Open and `>= 2` globally disjoint Hidden Holdout multi-module integration fixtures strictly from W0's high-span Open (`36`) and Holdout (`25`) records (`0` leakage, `>= 50 ms`).
2. **`JG-02` Single-package staging only:** Upgrade `judge.py:stage_candidate` to stage multi-package `Workspace` candidates cleanly.
3. **`JG-03` Self-baseline tracer-OFF loophole:** Enforce `OFF <= 1%` against a real paired uninstrumented baseline, not `single_binary_self_baseline`.
4. **`JG-04` No structural `0-SCC` or `HostState` monolith check:** Add mechanical DAG cycle and god-struct monolith verification over candidate Blood sources.
5. **`JG-05` No live 1-point `(N+1)` extension injection test:** Mechanically inject an external `(N+1)`-th module at 1 registration point, verify `0` diffs in core packages, rebuild, and verify its Open/Holdout contract.

## 8. Stage 2 Research Agenda (Zero Pre-Selected Architecture)
- **Track A (`Task 24`):** Answer `RQ-G1..RQ-G5` on Blood 0.0.22 acyclic composition, tight-kernel zero-copy seams, upward re-entrant callbacks (`L0..L3 -> L4 -> L0..L3`), and non-local unwind across module boundaries.
- **Track B (`Task 25`):** Answer `RQ-O1..RQ-O5` on toggleable built-in observability (`<= 1%` OFF vs uninstrumented / `< 15%` ON), 1-point `(N+1)` extensibility without `dyn Trait`, and anti-theater mechanical Judge gates.
- **Blocking Critique (`Task 26`):** Subject every Track A & B option to a 5-point adversarial breakdown with explicit `KILL` / `KEEP` / `COMBINE` verdicts and meta-blind-spot audit before Stage 3 Design.
