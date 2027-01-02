# Competing Architect Brief — `VFS_Files` (`L2`, Charter C: `alternative_paradigm`)

## 1. Mission & Assigned Workspace
- **Module:** `VFS_Files` (`L2`, `target_pkg = pkg_l2_vfs`, `caps: [.Fs]` (strictly Blood `std.sys.Fs` only, zero FFI, zero `.Process`/`.Env`/`.Stdio`), `speed_class` = `class_b_ffi` (`<= 1.05x` vs live GNU Emacs 32.0.50 `.elc` + real OS syscalls, target `<= 0.80x`)).
- **Your Disjoint Workspace:** `rnd/isotope_bakeoff/modules/VFS_Files/cand_c_alt_paradigm/`
- **Frozen Files (DO NOT MODIFY — SHA-256 locked by Judge):**
  - `workspace.blood`
  - `pkg_l0_core/*` (immutable frozen L0 winner)
  - `pkg_l1_coding/*` (immutable frozen L1 winner)
  - `pkg_l2_vfs/package.blood` (`caps: [.Fs]`)
  - `app/package.blood`, `app/main.blood`
- **Your Deliverables (strictly inside your workspace):**
  1. `DESIGN_PASSPORT.md`: concise English design record covering primary research findings, adversarial critique, >=3 design refinement passes, internal handler-matching / path-normalization / OS-dispatch layouts, boundary/error invariants, memory/pause bounds, and Blood 0.0.22 zero-clone proof.
  2. Complete, zero-stub Blood 0.0.22 domain code in `pkg_l2_vfs/*.blood` (excluding `package.blood`) implementing `VfsEngine`, `VfsStepOutcome`, and constants per `pkg_l2_vfs/API_CONTRACT.txt`.
  3. Optional read-only `seam_revision_proposal.yaml` (zero scoring credit) if any lower-layer or W1 glue seam constrained a superior design.

## 2. Orthogonal Optimization Charter — Charter C: `alternative_paradigm`
- **Primary Optimization Lens:** Explore a fundamentally non-Emacs-C paradigm from modern systems/VFS literature (e.g., compiled matcher automaton / indexed byte-prefix & suffix discrimination, streaming positional I/O `open`/`read_exact_at` avoiding whole-file reads, or pure zero-copy span algebra) while preserving 100% genuine OS `std.sys.Fs` semantics.
- **Freedom of Architecture:** Zero specific internal data structures or algorithms are prescribed. Design purely from first principles, GNU Emacs 32.0.50 primary C semantics, and measured workload physics.

## 3. Primary Sources & Open Inputs (Byte-Identical Across All Competitors)
- **Open Executable Packs (`BOP1` v2 + corpora):** `e2e_fixtures/open/module_packs/VFS_Files/` (`open_01`, `open_02`, `open_03`).
- **Exact Frozen Driver & Public API Contract:**
  - `rnd/isotope_bakeoff/modules/VFS_Files/cand_c_alt_paradigm/app/main.blood`
  - `rnd/isotope_bakeoff/modules/VFS_Files/cand_c_alt_paradigm/pkg_l2_vfs/API_CONTRACT.txt`
  - `rnd/isotope_bakeoff/modules/VFS_Files/cand_c_alt_paradigm/pkg_l1_coding/API_CONTRACT.txt`
  - `rnd/isotope_bakeoff/modules/VFS_Files/cand_c_alt_paradigm/pkg_l0_core/API_CONTRACT.txt`
  - `docs/arch/isotope/w2_m04_vfs_files_spec.yaml`
- **Primary GNU Emacs 32.0.50 C Sources (read-only):** `emacs/src/fileio.c`, `emacs/src/dired.c`, `emacs/src/filelock.c`.
- **Primary Blood 0.0.22 Reference:** `/home/veschin/.agents/skills/blood-lang/SKILL.md` (and sibling `references/`), plus read-only `blood map --sig 'std.sys.Fs.*'`, `blood show std.sys.Fs`, `blood show std.sys.Stat`, `blood show std.sys.IoKind`. External SOTA literature search is permitted during Stage 2 research.

## 4. Measured Workload Physics & Target Domain Reality
- Real OS filesystem operations (`std.sys.Fs.exists`, `stat`/`lstat` + symlink resolution, sorted `list`, bounded `read` decoded through frozen `pkg_l1_coding` into frozen `pkg_l0_core`, and `resolve`/`file-truename`) interleaved with high-frequency Emacs 32 path algebra (`expand-file-name`, `file-name-directory`, `file-name-nondirectory`, `file-name-as-directory`, `directory-file-name`).
- Every file operation checks 11–19 registered `file-name-handler-alist` rules (prefix and suffix matchers, with active inhibit-handler re-entry), yielding a two-phase `@derive(Copy)` `VfsStepOutcome.STEP_YIELD_HANDLER` without invoking OS syscalls when matched.

## 5. Exact Observable GNU Emacs 32.0.50 Invariants (Must Match Bit-For-Bit)
1. **Handler Dispatch & Inhibit Re-Entry:** First matching non-inhibited rule in registration order returns `STEP_YIELD_HANDLER { handler_id, op_kind, val_u64: path.len() }` without calling `std.sys.Fs`. Never use `Mutex` layers.
2. **Exact Emacs 32 `expand-file-name`:** Collapses `//` and `/./`, resolves `seg/..`, PRESERVES leading `/..` above `/` (`expand("/a/../../x", "/tmp") == "/../x"`, `expand("../../x", "/a/b") == "/x"`), strips trailing `/` when collapsed by `..` (`/x/y/..` -> `/x`), preserves explicit trailing `/` (`/a/b//c/./d/` -> `/a/b/c/d/`), and keeps `"/"` as `"/"`.
3. **Exact Path Components:** `file-name-directory` returns `""` when no `/` is present; `directory-file-name` preserves `"/"`; `file-name-as-directory` appends `/` if non-empty and missing trailing `/`.
4. **Genuine OS Syscalls (Zero Caching Cheats Across Unrelated Calls / Real `std.sys.Fs`):** Every real `exists`, `attributes`, `directory_files`, `read`, and `truename` call must genuinely execute against `std.sys.Fs` (note `std.sys.Fs.stat` is `lstat`; follow symlinks via `resolve` if `FileKind.Symlink`; filter dotfiles `name[0] != '.'` and byte-sort in `directory_files_mix`).
5. **2-Phase Error Recovery:** Missing file/dir returns `STEP_SIGNAL_ERR (ERR_FILE_MISSING = 40)`; `NotDir`/`IsDir`/other OS error returns `STEP_SIGNAL_ERR (ERR_FILE_ERROR = 41)` with zero leaked file descriptors.
6. **Zero-Cost Tracing:** Every `sink: T` method emits real `sink.emit_hot(3u16, op_id, payload)` (or `emit_boundary`) with distinct `op_id`s (`edge_popcount >= 4`, OFF `<= 1.0%`, ON `< 15.0%`).

## 6. Hard Governance, Clean-Room & Host Discipline
- **Clean-Room Ban:** NEVER access legacy v1 sources (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `libs/`, `abi/`, `os/`, `editor/`, `ui/`, `text/`), `docs/contracts/elisp-runtime.md`, `rnd/isotope_bakeoff/modules/calibration/`, or sibling candidates.
- **Zero Holdout Access:** Hidden Holdout and Metamorphic packs are strictly off-limits; evaluation runs single-shot after SHA-256 freeze across throughput, tail/GC pause, true child RSS delta, and trace ON overhead.
- **Host Isolation:** NEVER run `blood build`, `blood check`, or `blood test`. Only the coordinator runs sequential local builds and Open-pack stabilization (capped at 2 compile/parity rounds + 1 symmetric Open profiling pass).
- **Capability Isolation:** `pkg_l2_vfs` stays strictly `caps: [.Fs]` with zero `extern`, `ffi`, `std.perf`, `std.os.Libc`, `dbg(`, or extra host capabilities.
