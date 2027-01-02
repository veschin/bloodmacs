# Competing Architect Brief — `FFI_DynamicModules` (`L6`, Charter B: `worst_case_and_zero_alloc`)

## 1. Mission & Assigned Workspace
- **Module:** `FFI_DynamicModules` (`L6`, `target_pkg = pkg_l6_ffi`, `caps: [.Fs]`, `allow_ffi: true` (real `dlopen`/`dlsym` + C-ABI v32 vtable required), `speed_class` = `class_b_ffi` (`<= 1.05x` vs live GNU Emacs 32.0.50 `.elc`, target `<= 0.80x`)).
- **Your Disjoint Workspace:** `rnd/isotope_bakeoff/modules/FFI_DynamicModules/cand_b_low_pause_zero_alloc/`
- **Frozen Files (DO NOT MODIFY — SHA-256 locked by Judge):**
  - `workspace.blood`
  - `pkg_l0_core/*` (immutable frozen L0 winner)
  - `pkg_l6_ffi/include/emacs-module.h` (official GNU Emacs 32.0.50 C-ABI header)
  - `app/package.blood`, `app/main.blood`
- **Your Deliverables (strictly inside your workspace):**
  1. `DESIGN_PASSPORT.md`: concise English design record covering primary research findings, adversarial critique, >=3 design refinement passes, internal data structures/layouts, boundary/error invariants, memory/pause bounds, and Blood 0.0.22 zero-clone proof.
  2. Complete, zero-stub Blood 0.0.22 + C-ABI v32 runtime files in `pkg_l6_ffi/` (including customized `ffi: Ffi { ... }` in `pkg_l6_ffi/package.blood` with `include_dirs: ["include"]`, `caps: [.Fs]`) implementing `DynModFfi` bundle and `DynModRuntime` per `pkg_l6_ffi/API_CONTRACT.txt`.
  3. Optional read-only `seam_revision_proposal.yaml` (zero scoring credit) if any lower-layer or W1 glue seam constrained a superior design.

## 2. Orthogonal Optimization Charter — Charter B: `worst_case_and_zero_alloc`
- **Primary Optimization Lens:** Minimize tail latency, worst-case pause spikes, peak RSS delta, and per-operation heap/FFI churn via bounded scratch buffers, deterministic pre-sized structures, and allocation-free hot loops.
- **Freedom of Architecture:** Zero internal data structures or algorithms are prescribed. Design purely from first principles, GNU Emacs 32.0.50 primary C semantics, and measured workload physics.

## 3. Primary Sources & Open Inputs (Byte-Identical Across All Competitors)
- **Open Executable Packs (`BOP1` v2 + corpora):** `e2e_fixtures/open/module_packs/FFI_DynamicModules/` (`open_01`, `open_02`, `open_03`).
- **Exact Frozen Driver & Public API Contract:**
  - `rnd/isotope_bakeoff/modules/FFI_DynamicModules/cand_b_low_pause_zero_alloc/app/main.blood`
  - `rnd/isotope_bakeoff/modules/FFI_DynamicModules/cand_b_low_pause_zero_alloc/pkg_l6_ffi/API_CONTRACT.txt`
  - `rnd/isotope_bakeoff/modules/FFI_DynamicModules/cand_b_low_pause_zero_alloc/pkg_l0_core/API_CONTRACT.txt`
  - `docs/arch/isotope/w2_m14_ffi_dynamicmodules_spec.yaml`
- **Primary GNU Emacs 32.0.50 C Sources (read-only):** `emacs/src/emacs-module.c`, `pkg_l6_ffi/include/emacs-module.h`, `scripts/e2e_xray/c_abi_probe/isotope_abi_probe.c`.
- **Primary Blood 0.0.22 Reference:** `/home/veschin/.agents/skills/blood-lang/SKILL.md` (and sibling `references/`), plus read-only `blood map --sig 'std.*'` and `blood guide ...`. External SOTA literature search is permitted during Stage 2 research.

## 4. Measured Workload Physics & Target Domain Reality
- Loads the real compiled GNU Emacs 32.0.50 shared object `artifacts/benchmarks/isotope_abi_probe.so` in-process via `dlopen`/`dlsym` (`plugin_is_GPL_compatible` + `emacs_module_init(struct emacs_runtime*)`).
- High-frequency C-ABI marshaling (`200,000+` calls across repeats): `isotope-abi-version` (verifying `env->size >= sizeof(struct emacs_env_32)` -> `32`), `isotope-abi-str-upper` (`copy_string_contents` 2-pass + `make_string`), `isotope-abi-vec-sum-and-scale` (`vec_size`, `vec_get`, `extract_integer`, `make_integer`, `vec_set` mutating L0 vectors in place), and `isotope-abi-user-ptr-create` / `isotope-abi-finalizer-count` with real GC-driven C finalizer execution.
- NOTE on Blood 0.0.22 FFI: export `pub bundle DynModFfi = { ... }` (provided once by frozen `app/main.blood`); use relative `include_dirs: ["include"]` in `package.blood` so `#include <emacs-module.h>` compiles cleanly inside the Judge's temporary staging directory.

## 5. Exact Observable GNU Emacs 32.0.50 Invariants (Must Match Bit-For-Bit)
1. **Genuine C-ABI v32 Execution (Zero Mocks):** MUST dynamically load `artifacts/benchmarks/isotope_abi_probe.so` and invoke its actual compiled C functions via a real `struct emacs_runtime` and `struct emacs_env_32` vtable — NEVER reimplement the probe functions in Blood/C.
2. **Real Frozen L0 Heap & `user_ptr` GC Finalizer Reclamation:** Strings and vectors marshal through frozen `pkg_l0_core.CoreHeap`. Unreachable `user_ptr`s created by `isotope-abi-user-ptr-create` MUST be detected via frozen `pkg_l0_core`'s real mark-sweep `gc_collect` (e.g., weak-value hash table tracking) so their C finalizer callbacks execute and increment `isotope-abi-finalizer-count` by exact `count - keep_count` on pass 1 and `keep_count` on pass 2.
3. **Zero Handle Leaks:** Local `emacs_value` handles created during each C call MUST be reclaimed on call exit so steady-state RSS stays bounded across all repeats.
4. **2-Phase Non-Local Exit & Error Recovery:** `neg_fault` sets `ERR_SIGNAL (30)` on `isotope-abi-signal-error`, `ERR_WRONG_ARITY (31)` on 2-arg `isotope-abi-str-upper`, `ERR_MODULE_OPEN (32)` on missing `.so`, `ERR_WRONG_TYPE (1)` on `isotope-abi-str-upper(42)`, clearing `non_local_exit` state cleanly afterward.
5. **In-Process & Zero-Cost Tracing:** `execve == 1`; every `sink: T` method emits real `sink.emit_hot(6u16, op_id, payload)` (or `emit_boundary`) with distinct `op_id`s (`edge_popcount >= 4`, OFF `<= 1.0%`, ON `< 15.0%`).

## 6. Hard Governance, Clean-Room & Host Discipline
- **Clean-Room Ban:** NEVER access legacy v1 sources (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `libs/`, `abi/`, `os/`, `editor/`, `ui/`, `text/`), `docs/contracts/elisp-runtime.md`, `rnd/isotope_bakeoff/modules/calibration/`, or sibling candidates.
- **Zero Holdout Access:** Hidden Holdout and Metamorphic packs are strictly off-limits; evaluation runs single-shot after SHA-256 freeze across throughput, tail/GC pause, true child RSS delta, and trace ON overhead.
- **Host Isolation:** NEVER run `blood build`, `blood check`, or `blood test`. Only the coordinator runs sequential local builds and Open-pack stabilization (capped at 2 compile/parity rounds + 1 symmetric Open profiling pass).
- **Capability Isolation:** `pkg_l6_ffi/package.blood` MUST keep `caps: [.Fs]` (no `.Process`, `.Net`, `.Stdio`, `.Env`, etc.), zero `std.perf` or `dbg(`, and zero `.Git` or out-of-workspace `.Path` dependencies.
