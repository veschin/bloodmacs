# As-Is Architecture Overview: Bloodmacs & Platform Boundary

**Evidence Basis:** Deterministically extracted by `scripts/audit/extract_bloodmacs_xray.py` into `artifacts/audit/bloodmacs_arch_xray.json` covering all **5 workspace production packages** (`core`, `cli`, `bootstrap`, `compiler`, `vm`: `130` files, `289,442` LOC), read-only platform boundaries (`flp/`, `docs/design/`), Blood 0.0.22 feature utilization, JIT census, and strictly reproducible vanilla/open A/B profiles against read-only GNU Emacs 32.0.50 (`artifacts/oracle/install/bin/emacs`).

## Workspace Scope and Package Inventory

Auditing the full `workspace.blood` dependency graph rather than only `core/` + `cli/` exposed two major dead/phantom packages (`11` files, `8,377` LOC) and the true startup-memory role of `bootstrap/`:

| Package (`workspace.blood`) | Files | Total LOC | Declared Deps | Reachable from `cli`? | Live Call Sites | Disposition | Architectural Diagnosis |
|---|---:|---:|---|---|---|---|---|
| `core` | 101 | 271,414 | none (FFI) | Yes | Primary engine | **Refactor** | Strong runtime/SIMD/Poll/DisplayList core buried under `89,184` LOC (`20` files) of `host*.blood` glue and `52` files `> 1,500` LOC |
| `cli` | 15 | 5,859 | `core`, `compiler`, `bootstrap` | Entrypoint | Entrypoint | **Refactor** | Clean batch/TUI/GUI dispatch (`cli/main_batch.blood:376`), but carries phantom `compiler` dep (`cli/package.blood:8`) and PGTK-coupled daemon |
| `bootstrap` | 3 | 3,792 | `core` | Yes | `.bdmp` boot | **Rewrite** | `bootstrap/dump.blood` (`3,248` LOC, `109` `Vec` sites) copies all 9 segments into fresh `Vec`s at cold start instead of zero-copy immortal mapping |
| `compiler` | 8 | 7,714 | `core` | Yes (manifest) | **0** in prod | **Delete** | Phantom dependency in `cli/package.blood:8`; live compilation runs unmodified `emacs/lisp/emacs-lisp/bytecomp.el` |
| `vm` | 3 | 663 | `core` | **No** | **0** in prod | **Delete** | Completely unreachable orphan duplicating `core/runtime/bytecode.blood` and `core/runtime/elc_loader.blood` |
| **Total Production Workspace** | **130** | **289,442** | — | **4 of 5** | — | — | **`55` `.blood` files violate the `1,500`-LOC hygiene cap** |
| `flp` *(separate read-only workspace)* | 25 | 11,611 | standalone | No (subprocess) | Spawns `--batch` | **Integrate** | Proven `fLP` engine (`flp/elisp/repl_bridge.blood:88`) isolated outside process due to missing VM hooks |

### Top Oversized Production Files Violating the `1,500`-LOC Hygiene Cap (`55` Total)

| File | Package | LOC | Cap Multiple | Primary Architectural Responsibility & Debt |
|---|---|---:|---:|---|
| `core/runtime/bytecode.blood` | `core` | 21,236 | 14.2x | Bytecode interpreter, JIT dispatch glue, and 105 `Vec` allocation sites |
| `core/host_os.blood` | `core` | 14,178 | 9.5x | OS, file I/O, and process `DEFUN` glue over `HostState` |
| `core/host_editor.blood` | `core` | 12,143 | 8.1x | Buffer, marker, interval, and overlay `DEFUN` glue over `HostState` |
| `core/host_ui.blood` | `core` | 10,201 | 6.8x | Window, frame, face, and GUI `DEFUN` glue over `HostState` |
| `core/compiler/jit_x64.blood` | `core` | 9,905 | 6.6x | Tier-2 x86-64 JIT emitter (`256`-cap `mapc`, no tail-call lowering) |
| `core/runtime/eval.blood` | `core` | 7,894 | 5.3x | Lisp evaluator, macros, `condition-case`/`handler-bind`, `unwind-protect` |
| `core/host_tui_keyboard.blood` | `core` | 7,006 | 4.7x | Unified command loop, `recursive-edit`, and `8 ms` preemption micro-pump |
| `core/host_tui_keymap.blood` | `core` | 6,463 | 4.3x | Keymap lookup, input decoding, and key-translation tables |
| `core/host_libs_ext.blood` | `core` | 6,121 | 4.1x | JSON, XML, zlib, and SQLite subr wrappers |
| `core/host_editor_edit.blood` | `core` | 6,058 | 4.1x | Text editing, coding, and undo host wrappers |
| `core/abi/c_bridge/abi_trampoline.c` | `core` (C) | 5,723 | 3.8x | 10-subsystem C monolith (`147` `bm_abi_*` exports, fiber & coop-thread pools) |
| `core/host_ui_treesit_dbus.blood` | `core` | 5,453 | 3.6x | Tree-sitter and D-Bus FFI wrappers |
| `core/compiler/native_comp.blood` | `core` | 5,249 | 3.5x | Native `.eln` compilation pipeline |
| `core/runtime/subr_fns.blood` | `core` | 5,092 | 3.4x | Core sequence, hash-table, and predicate C-subrs |
| `core/ui/redisplay.blood` | `core` | 4,987 | 3.3x | Pure viewport-only `DisplayList` renderer (`VIEWPORT_MAX_BYTES = 65536`) |
| `core/runtime/gc.blood` | `core` | 4,928 | 3.3x | Stop-the-world full-slab GC (`GC_BYTES_FLOOR = 48 MiB`) |
| `bootstrap/dump.blood` | `bootstrap` | 3,248 | 2.2x | `.bdmp` binary dump reader/writer (`109` `Vec` sites copying all 9 segments) |

### Subsystem-Level Disposition Matrix (`M1..M8` + Workspace Packages)

| Subsystem | Current Files / LOC | Verified Strength | Verified Debt | Disposition |
|---|---|---|---|---|
| `core/editor/` + `core/text/` (M2/M3) | 16 / 32,000+ | `GapSliceView`, `u8x64` `simd_index` (`0.152x`), `100%` search/regex parity | No CoW snapshots for `PoolTasks`; scalar `regex`/`syntax` | **Keep + Extend** |
| `core/ui/` (M5/M6) | 10 / 18,000+ | Pure zero-I/O viewport `DisplayList` (`9.51 ms` `-Q -nw`), zero GUI stdout leak | Missing virtual Lens overlays; `@budget` only doc comment | **Keep + Extend** |
| `core/os/` + `core/libs/` (M7) | 19 / 37,000+ | `std.sys.Poll` + `TimerHeap` (`0.0 Hz` idle), `git_fast` (`0.101x`), `json_simd` (`0.451x`) | Dual SQLite (`sqlite_bridge` 4,355 LOC vs `sqlite_native` 706 LOC); unused interactive `TaskRegistry` | **Refactor** |
| `core/runtime/` + `core/compiler/` (M1) | 24 / 88,000+ | 8-byte tagged `Value`, `0.313x` cold start, `0.36x–0.61x` VM micro wins | No nursery GC (`3.89x` RAM on EIEIO), `21k`-LOC `bytecode.blood`, JIT `mapc`/TC/fiber cliffs, `BigInt` churn | **Rewrite / Refactor** |
| `core/host*.blood` (Glue) | 20 / 89,184 | Full `1,516` DEFUN parity surface wired live | `2.6:1` glue-to-subsystem bloat on one 70+-field `HostState` god-struct | **Rewrite** (isolate behind clean compat boundary) |
| `core/abi/` (FFI & PGTK) | 7 / 12,000+ | Clean official-header `pgtk_bridge.c` (`0` raw GdkEvent offsets), lazy `dlopen` | `5,723`-LOC `abi_trampoline.c` monolith (`147` exports); Linux-only GUI (`FR-12` gap) | **Refactor** (split per capability + cross-OS trait) |
| `bootstrap/` (`.bdmp`) | 3 / 3,792 | Fast `4.83 ms` batch boot with compact `13 MiB` dump | Copies all 9 segments into heap `Vec`s at boot (`109` `Vec` sites) | **Rewrite** (read-only immortal segment mapping) |
| `compiler/` + `vm/` | 11 / 8,377 | None in production | `0` production call sites (`vm/` unreachable; `compiler/` phantom dep) | **Delete** |

## Building Block View (C4)

### Level 1: System Context
![Bloodmacs System Context](diagrams/bloodmacs-c4-l1-context.svg)

### Level 2: Five Workspace Packages & C Bridges
![Bloodmacs Containers](diagrams/bloodmacs-c4-l2-containers.svg)

### Level 3: Internal `core/` Subsystems & Coupling
![Bloodmacs Modules](diagrams/bloodmacs-c4-l3-modules.svg)

Deep subsystem forensics live in [01-engine-compiler-bootstrap-forensics.md](01-engine-compiler-bootstrap-forensics.md) (`core/runtime`, `core/compiler`, `compiler`, `vm`, `bootstrap`, `core/editor`, `core/text`) and [02-ui-os-abi-platform-forensics.md](02-ui-os-abi-platform-forensics.md) (`core/ui`, `core/os`, `core/abi`, `core/libs`, `cli`, and `flp/` + P4+ vector boundary).

## Reproducible Performance and Memory Baseline

All numbers below come strictly from reproducible vanilla/open workloads (`artifacts/audit/bloodmacs_arch_xray.json` and `artifacts/audit/d4_profile_final.json`) with exact Oracle parity:

| Workload (Vanilla / Open) | Oracle Emacs 32 | Bloodmacs | Ratio (BM/Ora) | Memory (BM vs Ora) | Verdict |
|---|---:|---:|---:|---|---|
| `cold_batch_Q` (`--batch -Q (+ 1 2)`) | 15.42 ms | **4.83 ms** | **0.313x** | 38.78 vs 46.39 MiB (0.84x) | **Strong win** |
| `pty_Q_nw_first_frame` (live `-Q -nw`) | 9.90 ms | **9.51 ms** | **0.961x** | — | **Win** |
| `source_el_load` (`seq.el` + `cl-seq.el`) | 25.19 ms | **13.07 ms** | **0.519x** | — | **Strong win** |
| `byte_compile_batch` (`cl-seq.el`) | 40.78 ms | **27.96 ms** | **0.686x** | — | **Strong win** |
| `vm_micro` (`fib_28` / `unwind_protect_100k` / `subr_mix_200k`) | 33.9 / 36.9 / 23.0 ms | **12.3 / 22.5 / 8.6 ms** | **0.36x–0.61x** | Exact parity | **Win** (disproves stale 4.76x claim) |
| `org_50mb_scan` / `git_150_repos_head` / `json_parse_10mb` | 174.8 / 76.1 / 95.8 ms | **26.6 / 7.7 / 43.2 ms** | **0.10x–0.45x** | 0.63x–0.96x RAM | **Strong win** (SIMD + zero-fork) |
| `elisp-benchmarks` regressions (`6/14 > 1.0x`): `map-closure` | 2,078.91 ms | **3,584.99 ms** | **1.724x** | 38.3 vs 49.0 MiB (0.78x) | **Regression** (`jit_x64` 256-cap) |
| `elisp-benchmarks`: `dhrystone` | 1,287.47 ms | **2,028.82 ms** | **1.576x** | 38.6 vs 46.8 MiB (0.83x) | **Regression** (JIT fiber yield) |
| `elisp-benchmarks`: `pidigits` | 2,795.51 ms | **3,816.11 ms** | **1.365x** | **191.4 vs 101.7 MiB (1.88x)** | **Regression** (BigInt alloc + 300 GCs) |
| `elisp-benchmarks`: `listlen-tc` | 951.20 ms | **1,190.70 ms** | **1.252x** | 38.8 vs 50.2 MiB (0.77x) | **Regression** (no JIT tail-call) |
| `elisp-benchmarks`: `pack-unpack` | 250.08 ms | **296.72 ms** | **1.187x** | **97.9 vs 47.8 MiB (2.05x)** | **Regression** (heap Vec churn) |
| `elisp-benchmarks`: `elb-eieio` | 749.71 ms | **876.52 ms** | **1.169x** | **206.5 vs 53.1 MiB (3.89x)** | **Severe RAM regression** (no nursery) |

## Blood 0.0.22 Reality Check

Live scanning across all `130` production files (`bloodmacs_arch_xray.json`) separates real language opportunities from invalid assumptions:

| Blood 0.0.22 Feature | Observed Usage | Real Architectural Assessment |
|---|---|---|
| `std.simd.u8x64` / `u8x32` | `110` hits (`8` files) / `28` hits (`2` files) | Already drives `0.152x` Org scan & `0.451x` JSON (`core/editor/simd_index.blood:23`); absent (`0` hits) in `reader`, `regex`, `syntax` |
| `std.sys.Poll` + `TimerHeap` | `100` hits (`6` files) / `16` hits (`4` files) | Solid `0.0 Hz` idle multiplexing foundation — **Keep** |
| `std.tasks.PoolTasks` | `2` files (`cli/main_batch.blood:379`) | Wired ONLY for batch `-f batch-byte-compile`; interactive `TaskRegistry.submit` is never invoked live |
| `@derive(std.SoA)` | **`0` files** | Useful ONLY on linear 1–2 field scans of wide structs (`>= 64B`), NOT random VM lookups (verified in Stage R1 PoC-4) |
| `provide { std.mem.Arena }` | **`0` files** | Zero-alloc scratch inside non-escaping blocks (`region_escape_return` forbids escaping VM heap objects; verified in PoC-2) |
| Built-in 24B UTF-8 `str` vs `RawStr` | `27` `RawStr` refs (`4` files) | Blood `str` traps on non-UTF-8; Emacs raw bytes (`0x3FFF80..0x3FFFFF`) require custom inline raw-byte SSO or hybrid (verified in PoC-1) |
| `Vec.new` / `Vec.with_capacity` | **`2,153` sites (`101` files)** | Primary driver of `elb-eieio` (`3.89x` RAM), `pack-unpack` (`2.05x` RAM), and `pidigits` (`1.88x` RAM) heap churn |
| `@budget(...)` & `pkg/verify` | **`0` live `@budget`** (`1` doc comment); `2` `verify` test files | Only `tests/d4-scheduler/` is model-checked; GC, unwind, and buffer invariants lack formal `pkg/verify` proofs |

## Platform Boundary (fLP and P4+ Vectors)

Bloodmacs currently operates strictly as a standalone Emacs-compatible engine with **zero in-process link** to the platform architecture already designed in `docs/design/README.md` (`6` vectors: `Supervisor`, `Inspector`, `Mutator`, `Generator`, `Lens`, `AI-Native`, `Language Pack`) and implemented in `flp/` (`25` `.blood` files, `11,611` LOC). Today `flp/elisp/repl_bridge.blood:88-100` spawns external `bloodmacs --batch` subprocesses because `core/` lacks three VM-level primitives proven necessary by `docs/design/FLP_VISION.md`:

| Platform Layer / Hypothesis | Required Core Capability | Current Bloodmacs Status | Architectural Consequence for Isotope |
|---|---|---|---|
| **fLP H09 (`fREPL` Fork & Eval)** | OS COW `fork()` sandbox + in-VM undo journal (`3.8–12.9 us` rollback) decoupled from daemon `setsid()` | Missing (`daemon_fork` in `abi_trampoline.c` is daemon-only) | `fLP` must spawn external `--batch` processes instead of sub-ms speculative forks |
| **fLP H10 (`fREPL` Auto-Mocks)** | Fail-closed capability containment at the VM/OS primitive boundary | Defeated by ambient `core/package.blood:5` caps + `147`-export `AbiBridge` | Speculative runs risk leaking real subprocesses/files unless capability-gated |
| **fLP H12 (`fREPL` Probe & Snapshot)** | Always-on native `64 KiB` edge-bitmap + `path_id` / `CauseId` inside VM dispatch | Absent in `core/runtime/bytecode.blood` and `jit_x64.blood` | Elisp-level instrumentation costs `175–397%` overhead (tested natively in Stage R1 PoC-3) |
| **Supervisor & Language Pack** | Immutable CoW buffer snapshots readable across `PoolTasks` workers | `core/editor/gap.blood` is single-thread mutable only | Background indexing/search cannot safely read live edited buffers without copying |
| **Lens & AI-Native (`fFormat`)** | Virtual non-mutating Lens overlays (inline stickers, effect badges, diff overlays) in `DisplayList` | `core/ui/redisplay.blood` reads only Emacs buffer overlays/text-props | Virtual projections require polluting buffer overlays or duplicating renderers |
| **Inspector / Mutator / Generator** | Clean non-Emacs core APIs for streaming data, dry-run diff, and sandboxed background jobs | `TaskRegistry.submit` unused live; all APIs assume Emacs `HostState` | Isotope Core must expose a clean native runtime/buffer/display API beneath Emacs compat |

### Concrete Read-Only Platform Inventory (`docs/design/` & `flp/`)

- **Active P4+ Design Vectors (`6`):** `inspector`, `mutator`, `generator`, `lens`, `ai-native`, `language-pack` (backed by `docs/design/README.md:30-45`).
- **Completed Analytical Domain Bundles (`6`):** `postgresql`, `clojure`, `java`, `typescript`, `go`, `elisp`.
- **Empirical `fLP` Core (`25` `.blood` files, `11,611` LOC):** already proves native Blood 0.0.22 cold scanning of all `1,679` `emacs/lisp/*.el` (`2.03M` LOC) in `114 ms` at `15.1 MiB` RSS and all `1,646` `.elc` files in `29 ms` (`docs/design/FLP_VISION.md:145-152`).
- **Key Architectural Lesson:** `fLP` and the 6 vectors already run in Blood 0.0.22; the ONLY reason they are detached from Bloodmacs today is that Bloodmacs `core/` couples everything to `HostState` and lacks clean core isolation boundaries.

## Ranked Bottleneck Ledger (B01-B10)

Every bottleneck below is anchored in live measured profiles and verified source locations from `bloodmacs_arch_xray.json`:

| ID | Domain / Package | Measured Impact | Verified Source Root Cause |
|---|---|---|---|
| **B01** | M1 GC & Memory (`core/runtime/gc.blood`) | `elb-eieio` **`3.89x` RAM** (`206.5` vs `53.1 MiB`), `pack-unpack` **`2.05x` RAM** (`97.9` vs `47.8 MiB`) | No generational nursery; separate heap `Vec` per `Record`/`Vector`/`RawStr`; `GC_BYTES_FLOOR = 48 MiB` (`core/runtime/gc.blood:429-438`) + retained `<= 64B` dead string buffers (`core/runtime/gc.blood:4195-4198`) |
| **B02** | M1 Structural Monoliths (`core/runtime`, `core/host*`) | `55` files `> 1,500` LOC (`bytecode.blood` `21,236` LOC); **`89,184` LOC `host*.blood`** (`2.6:1` glue ratio) | All host state and subr dispatch hung off one 70+-field `HostState` god-struct (`core/host.blood:197-274`) |
| **B03** | M1 JIT `mapc` & Tail-Call Cliffs (`core/compiler/jit_x64.blood`) | `map-closure` **`1.724x` slower** (`3,585` vs `2,079 ms`); `listlen-tc` **`1.252x` slower** (`1,191` vs `951 ms`) | Hard `256`-element `mapc` pre-check cap (`core/compiler/jit_x64.blood:5599-5616`) + zero self-tail-call lowering hitting `CTX_MAX_JIT_DEPTH <= 200` (`core/compiler/jit_x64.blood:63-66`) |
| **B04** | M1 JIT <-> Host Fiber Boundary (`jit_x64.blood`, `bytecode.blood`) | `dhrystone` **`1.576x` slower** (`2,029` vs `1,287 ms`); `16` `emit_host_call` + `21` fiber-fallback refs | Tier-2 `JIT_HOST_SUBR_CALL` yields across C fiber trampoline (`core/runtime/bytecode.blood:12885`) with `BmJitCtx` epoch resync (`core/compiler/jit_x64.blood:6370-6423`) |
| **B05** | M1 Bignum Allocation Churn (`value.blood`, `subr_arith.blood`) | `pidigits` **`1.365x` slower** (`3,816` vs `2,796 ms`), **`1.883x` RAM** (`191.4` vs `101.7 MiB`, `300` GCs) | Base-`2^32` `BigInt` (`core/runtime/value.blood:163-167`) allocates fresh `Vec<u32>` per op vs reusable scratch limbs |
| **B06** | M7/ABI Omnipotent C Monolith (`core/abi/c_bridge/abi_trampoline.c`) | `5,723` LOC, `147` `bm_abi_*` exports, `32+ MiB` pre-allocated fiber/thread pools | 10 unrelated subsystems bundled behind one ambient `AbiBridge`, blocking capability isolation (`fLP H10`) |
| **B07** | M1/Bootstrap Cold `.bdmp` Copy (`bootstrap/dump.blood`) | `3.5 MiB` strings + `2.8 MiB` char-tables copied into fresh heap `Vec`s on every cold load | `bootstrap/dump.blood` (`3,248` LOC, `109` `Vec` sites) copies instead of mapping immutable dump segments read-only |
| **B08** | Platform Gap (`flp/`, P4+ Vectors, Interactive `PoolTasks`) | `0` in-process links to `flp/` (`11,611` LOC); `0` live interactive `TaskRegistry.submit` calls | Missing `H09` COW fork/undo, `H10` fail-closed capability gate, `H12` native VM edge-bitmap, and CoW buffer snapshots |
| **B09** | M8 Cross-Platform GUI Gap (`core/package.blood`, `pgtk_bridge.c`) | `0` macOS/Windows GUI backends (`FR-12` uncovered outside Linux/Wayland) | `pgtk_bridge.c` is Linux-only (`core/package.blood:20-52`); no cross-platform surface/font/event trait |
| **B10** | Dead / Duplicate Workspace Debt (`compiler/`, `vm/`, `sqlite_bridge`) | **`12,732` LOC** dead or duplicated (`compiler` `7,714`, `vm` `663`, legacy `sqlite_bridge` `4,355`) | Phantom `compiler` dep in `cli/package.blood:8`, unreachable `vm/`, and dual SQLite bridges on `HostState` |

### Key Diagnostic Corrections (Measured Reality vs Prior Assumptions)

Running a full 5-package X-ray and live reproducible vanilla A/B profiles disproved several inherited assumptions:
1. **`unwind-protect` and `subr-mix` Are NOT Regressed on Bytecode:** Live A/B measurements show `unwind_protect_100k` at `22.54 ms` vs Oracle `36.93 ms` (`0.610x`) and `subr_mix_200k` at `8.56 ms` vs `22.96 ms` (`0.373x`); the real runtime regressions are specifically `map-closure` (`1.724x`), `dhrystone` (`1.576x`), `pidigits` (`1.365x`), `listlen-tc` (`1.252x`), `pack-unpack` (`1.187x`), and `elb-eieio` (`1.169x` time / `3.891x` RAM).
2. **Memory Churn (`3.89x` RAM) Outweighs Raw Dispatch Speed:** On allocation-heavy workloads (`elb-eieio`, `pack-unpack`, `pidigits`), stop-the-world full-slab GC (`GC_BYTES_FLOOR = 48 MiB`), per-object heap `Vec`s, and permanently retained `<= 64B` dead string buffers are the dominant cliff — not cold startup (`0.313x`) or `.el` source loading (`0.519x`).
3. **Dead Code Was Hidden Outside `core/`:** Auditing all 5 workspace packages revealed `11` dead/phantom files (`compiler/` `7,714` LOC + `vm/` `663` LOC) plus `4,355` LOC of legacy `sqlite_bridge.blood`, totaling `12,732` LOC of immediately removable debt.
4. **Structural Entropy Is Concentrated in Glue, Not Core Algorithms:** Clean Blood subsystems (`core/ui/`, `core/os/`, `core/editor/`) total `~66k` LOC and already beat Emacs (`0.10x–0.68x`), while `20` `core/host*.blood` glue files (`89,184` LOC) and the `5,723`-LOC `abi_trampoline.c` monolith create `2.6:1` structural bloat and block capability isolation for `fLP`.
5. **Blood 0.0.22 Constraints Require Empirical Verification:** Built-in UTF-8 `str` cannot directly replace Emacs `RawStr` (raw bytes `0x3FFF80..0x3FFFFF`), `std.mem.Arena` slices cannot escape blocks, and `std.SoA` only helps linear scans — making Stage R1's standalone Blood 0.0.22 learning PoCs mandatory before designing Isotope.

### Readiness Handoff to Stage R1 (Research & Learning PoCs)

- **Machine-Verified Ground Truth:** Every file count, LOC figure, dependency edge, feature count, and benchmark number above is backed by `artifacts/audit/bloodmacs_arch_xray.json`.
- **Zero Production Code Touched:** All `5` workspace packages (`core`, `cli`, `bootstrap`, `compiler`, `vm`) and read-only `emacs/` / `flp/` remained untouched during Epic E2.
- **Next Gate:** Stage R1 compares SOTA VM/editor architectures against `B01..B10` and runs 4 standalone Blood 0.0.22 learning PoCs before returning to the owner at Gate `11`.
