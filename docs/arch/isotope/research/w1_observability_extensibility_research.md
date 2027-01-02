# Wave W1 Stage 2b (Research Track B) — Built-In Toggleable Observability (`<= 1%` OFF / `< 15%` ON), 1-Point `(N+1)` Extensibility & Anti-Theater Judge Gates in Blood 0.0.22

- **Task:** `25` (`W1-S2`, Gate `G25`)
- **Date:** 2027-01-02
- **Primary Evidence Grounding:** `docs/arch/isotope/w1_stage1_analytics.yaml`, `scripts/bakeoff/judge.py`, `rnd/isotope_bakeoff/common/harness.blood`, `AGENTS.md §0.2 B6`, Blood 0.0.22 compiler probes (`probe4`, `stage2_probe`, `s2_verify`).

---

## 1. Built-In Toggleable Observability Options (`O1..O4`, `RQ-O1`, `RQ-O2`, `RQ-O5`)

Hard W1 requirements:
- **OFF overhead:** `<= 1%` wall-time penalty measured against a **true uninstrumented baseline** (NOT self-baseline!), on realistic non-foldable multi-module workloads `>= 50 ms` per run (calibrating above `~1-2 ms` OS process-spawn jitter).
- **ON overhead:** `< 15%` wall-time penalty when `--trace-on` is active while capturing structured cross-module trace spans (`seq`, `mod_id`, `op_id`, `depth`, `payload`/digest) with `0` heap allocations on hot paths (`@budget(max_heap_allocs: 0)`).

### O1: Runtime Boolean Flag + Fixed Pre-Allocated Ring Buffer (`if trace.enabled { ... }`)
- **Mechanism:** Every traced seam receives `mut trace: TraceBuffer` (or checks `trace.enabled: bool`). When `false`, a predicted not-taken branch skips recording; when `true`, writes a 24B `@derive(Copy)` `TraceRec` into `trace.slots[seq & mask]` (`@overflow(wrap)`, zero heap allocs).
- **Pros:** Single binary supports runtime `--trace-on` toggling (`bloodmacs --trace-on` or live Elisp toggle at runtime); zero code-size duplication; trivial mental model.
- **Failure Modes:**
  1. *Non-zero OFF footprint:* Even a well-predicted `cmp + jne` inside hot `68k`-call loops plus passing `mut trace` across call boundaries consumes an extra register and icache bytes; on very tight ops, OFF overhead can creep past `1.0%` vs an uninstrumented build!
  2. *Mut-borrow plumbing:* Passing `mut trace` through every lower-layer function adds signature noise and conflicts if two helpers need to trace simultaneously.

### O2: Blood-Native `service TraceBus` + `layer` (`TraceBus.Noop` vs `TraceBus.Ring(view TraceRing)`)
- **Mechanism:** `L0` defines `pub service TraceBus { fn emit(mod_id: u16, op_id: u16, depth: u16, payload: u64) }`. At runtime root (`main`), `--trace-on` picks `provide { TraceBus.Ring(ring) } { run(...) }` vs `provide { TraceBus.Noop } { run(...) }`. The ring uses `Vec<std.cell.Cell<TraceRec>>` (live-verified on `blood 0.0.22` in `s2_verify` — zero locks, zero heap allocs, zero `layer_captures_borrow`!).
- **Pros:** Zero `mut trace` parameter clutter (ambient typed effect `needs { TraceBus }`); single binary toggles OFF/ON cleanly at the root `provide` branch; `probe4` proved LLVM inlines `TraceBus.Noop` down to `0` overhead on a single-loop test; wrapping layers (`layer S.Wrap: S needs { S } { ... .. }`) can also wrap module services declaratively.
- **Failure Modes:**
  1. *Cross-package specialization uncertainty:* Must verify empirically whether `blood 0.0.22` monomorphizes/inlines `TraceBus.Noop` across 14 workspace packages (if `blood` passes an indirect evidence vtable pointer across non-inlined package boundaries, OFF overhead could exceed `1%`!).
  2. *Single-thread `Cell` boundary:* `std.cell.Cell<TraceRec>` is `!Shareable` across `PoolTasks` threads; background worker threads in `L4 Runtime_EventLoop` need per-thread local rings merged at join, or `Atomic<u64>` counters.

### O3: Compile-Time Generic Monomorphization (`<T: TraceSink>`) Dual-Instantiated Entrypoint
- **Mechanism:** The engine execution loop is generic over `<T: TraceSink>` with two concrete `@derive(Copy)`/`view` types: `NoopSink` (empty body) and `RingSink` (writes to pre-allocated `Vec<Cell<TraceRec>>` or `mut TraceRing`). `main()` checks `args.trace_on` ONCE at startup and calls `run_engine<NoopSink>(...)` vs `run_engine<RingSink>(...)`!
- **Pros:** Single binary STILL supports runtime `--trace-on`! Because `NoopSink.emit` is statically known empty inside the `run_engine<NoopSink>` instantiation, LLVM dead-code-eliminates 100% of trace code -> mathematically guaranteed `~0.0%` OFF overhead!
- **Failure Modes:**
  1. *Compile-time and binary-size 2x multiplier:* Every generic function instantiated for both `NoopSink` and `RingSink` doubles BIR/LLVM codegen unless the generic boundary is scoped cleanly to the core dispatchers.
  2. *Trait-signature ergonomics:* Blood 0.0.22 lacks associated types and generic trait methods, so `TraceSink` methods must take fixed concrete scalar parameters (`u16, u16, u16, u64`), which actually keeps trace records cache-friendly (24B `Copy`).

### O4: Edge-Counter 64 KiB Bitmap + Cold Structured Ring (Sampling/Coalesced Hybrid)
- **Mechanism:** Hot inner-kernel edges increment a 1-byte/8-byte counter in a fixed 64 KiB `Vec<Cell<u32>>` edge table (`edge[(prev_op ^ op_id) & 0x3FFF]`) while structured `TraceRec` ring entries are written only at module-boundary transitions (`L0..L6` crossings, hooks, syscalls, GC runs).
- **Pros:** Extremely low ON overhead (`< 3-5%`) even on millions of inner-kernel iterations, because hot intra-module loops avoid full 24B record writes while still recording exact transition counts and boundary spans.
- **Failure Modes:**
  1. *Lossy intra-loop ordering:* An edge bitmap loses exact chronological event order inside tight loops (acceptable for profiler heatmaps, NOT sufficient if a debugging trace needs exact step-by-step sequence of the last `N` events — mitigated by combining with the power-of-2 ring on boundary crossings).
  2. *Still needs zero-cost OFF gating:* Without `O2` (`TraceBus.Noop`) or `O3` (`<T: TraceSink>`), checking whether the bitmap is enabled inside hot loops still incurs `O1`'s runtime branch cost.

---

## 2. 1-Point `(N+1)` Extensibility Mechanisms Without `dyn Trait` (`E1..E4`, `RQ-O3`)

Hard W1 requirement: **Register a brand-new `(N+1)`-th external module at ONE single registration point without editing ANY core/kernel file**, compile it, and verify it runs live on integration fixtures!

| ID | Mechanism in Blood 0.0.22 | Registration Point (Exact 1 Place) | Core Files Edited? | Verified Feasibility | Failure Modes |
|---|---|---|---|---|---|
| **E1** | **Flat `fn`-Pointer Descriptor Registry (`ExtRegistry`)** — `struct ModuleDescriptor { id: u16, op_base: u16, op_count: u16, dispatch: fn(mut KernelApi, u16, u64) -> StepOutcome }` | `app/registry.blood:register_extensions(mut reg)` — 1 line `reg.register(mod_ext.descriptor())` + 1 `Dep` line in `app/package.blood` | **0 core/kernel files** (`L0..L5` untouched) | **Live-verified** (`probe4`) | Fixed `fn` signature ABI (`KernelApi` must stay narrow and versioned, never grow into `HostState`); ~5.4 ns indirect call cost per extension invocation (negligible at loose edges, unacceptable if used inside L0..L3 hot loops). |
| **E2** | **Blood `service` Extension Chain (`layer ExtN.Wrap: ExtRouter needs { ExtRouter }`)** — `(N+1)` module provides a wrapping `layer` over `ExtRouter` intercepting its own `op_id` range and forwarding `..` / `ExtRouter.dispatch(...)` | `app/main.blood` root `provide { ExtRouter.Base, mod_ext.Layer }` + 1 `Dep` in `app/package.blood` | **0 core/kernel files** | **Live-verified** (`stage2_probe`) | Linear chain depth `O(k)` if `k` extensions wrap sequentially (fine for `k <= 32`, degrades if hundreds of extensions chain); stateful extension still cannot capture `mut` borrow in `layer` without `Cell` or `ExtStore` slab! |
| **E3** | **Typed Command-Bus Subscriber Table** — external module registers a `(topic_mask, fn(mut BusCtx, Command) -> Event)` subscriber on the bus | `app/bus_wiring.blood:wire_subscribers(mut bus)` + 1 `Dep` in `app/package.blood` | **0 core/kernel files** | **Live-verified** (`probe4`) | Inherits `G-D`'s command-serialization tax if used on synchronous hot primitives; requires fan-out routing checks on every bus event. |
| **E4** | **Compile-Time Enum / Match Router (Baseline Anti-Pattern)** — central `match mod_id` switch in `core/` | Requires editing `core/dispatch.blood` enum + match arm | **FAILS (edits core!)** | Trivial | **AUTOMATIC DISQUALIFICATION:** directly violates the 1-point `(N+1)` zero-core-edit law and reproduces Bloodmacs v1's `core/host.blood` monolith trap. |

---

## 3. Anti-Theater Loopholes & Mechanical Judge Gates (`RQ-O4`, Closing `JG-01..JG-05`)

Every W1 requirement has a concrete "theater" loophole that a weak PoC could accidentally or intentionally exploit. `scripts/bakeoff/judge.py --domain glue` MUST mechanically close all 6 loopholes AND verify every single one via `--planted-bad-glue` (`5/5` planted-bad Blood 0.0.22 glue PoCs MUST be disqualified!):

| Loophole / Theater Risk | How a PoC Could Cheat | Mechanical Closure in `scripts/bakeoff/judge.py --domain glue` | Planted-Bad Calibrator |
|---|---|---|---|
| **T1: Tracer-OFF Self-Baseline Cheat** | Comparing `--trace-on=false` against itself (`0.00%`) while hiding a 15% always-on abstraction tax vs clean code | Compile a paired **uninstrumented reference build** (or require `--off-baseline-ms` from a stripped no-tracer baseline over identical fixtures) and enforce `(cand_off_ms - base_ms) / base_ms <= 1.0%` on workloads `>= 50 ms`! | `bad_glue_03_tracer_off_tax` (always-on branch/atomic work when OFF -> `> 1%` -> DISQUALIFIED) |
| **T2: LLVM Dead-Code Folding of Toy Loop** | Running a pure arithmetic loop that LLVM reduces to `O(1)` (`1.2 ms`), making `ON` look `0%` overhead | Fixtures MUST drive data-dependent multi-module state transitions (gap-buffer mutations + interval-tree property queries + syntax scan + upward hook yield + FNV digest over live mutated buffer bytes) calibrated to `>= 50 ms` per fixture and verified via `expected_digest` + `expected_ops` + `trace_events >= min_trace_events` when ON! | `bad_glue_04_tracer_on_bloat` (heap-allocating string format per trace event -> `> 15%` ON -> DISQUALIFIED) |
| **T3: Hidden Cyclic Dependency (`SCC > 0`)** | Two modules mutually calling each other inside one flat directory or via cyclic package deps | Parse `workspace.blood` + every member `package.blood` `deps` + intra-workspace namespace cross-references, run Tarjan SCC, and DISQUALIFY if `non_trivial_sccs > 0` OR if any lower-layer package imports a higher-layer package (`L_src < L_dst`)! | `bad_glue_01_scc_cycle` (mutual dependency between two modules -> DISQUALIFIED) |
| **T4: Disguised `HostState` God-Struct** | Renaming `HostState` to `World`/`Ctx`/`Engine` with 40+ fields mixing buffers, overlays, VFS, processes, display, and codecs in one struct/file | Static AST/structural analyzer over candidate `.blood` sources: DISQUALIFY any single `struct` aggregating fields from `> 3` distinct non-adjacent W0 layers OR containing raw domain storage from `>= 4` unrelated modules (buffers + vfs + procs + display/codecs), OR any `core/` dispatch switch hardcoding extension IDs! Note: thin composition-root session tuple holding opaque per-module store instances at `app` root is distinct from a monolithic `core` `HostState` passed into every leaf! | `bad_glue_02_hoststate_monolith` (single god-struct owning all domain tables in core -> DISQUALIFIED) |
| **T5: Fake `(N+1)` Extension (Pre-Baked or Core-Edited)** | Hardcoding the `(N+1)` extension inside core upfront or editing core files when adding it | **Automated Live `(N+1)` Injection Test:** Judge hashes all non-registration files (`L0..L6` core packages), injects an unseen Judge-owned `mod_nplus1` Blood package (with a fresh Holdout op ID + digest formula) into the candidate's **single declared registration file** (via a clean manifest declaration `glue_candidate.json`: `registration_file`, `registration_marker`, `dep_manifest`), asserts **SHA-256 of ALL core packages unchanged (`0` core edits)**, rebuilds sequentially, and runs an `(N+1)` Holdout fixture asserting exact `expected_digest`! | `bad_glue_05_nplus1_core_edit` (lacks 1-point registration or mutates core -> DISQUALIFIED) |
| **T6: Open/Holdout Leakage** | Generating glue fixtures from scenarios already visible in Open | `extract_glue_fixtures.py` MUST read `e2e_fixtures/manifest.json`'s globally partitioned `36` Open and `25` Hidden Holdout `source_id`s strictly — `open/glue/` uses ONLY globally Open high-span `source_id`s, `holdout/glue/` uses ONLY globally Hidden Holdout high-span `source_id`s (`0` overlap verified mechanically!). | Enforced by `assert_disjoint_fixtures` + global manifest cross-check |

---

## 4. Failure Modes Summary (Input to Stage 2c Adversarial Critique)
1. `O1` (runtime bool) risks failing `<= 1%` OFF against a true uninstrumented baseline on hot tight-kernel paths.
2. `O2` (`service TraceBus`) might emit indirect evidence calls across workspace packages if Blood 0.0.22 does not inline cross-package `provide` layers — MUST be measured live, never assumed!
3. `O3` (`<T: TraceSink>`) guarantees `0%` OFF but risks doubling compile times across 14 packages if over-applied.
4. `O4` (edge bitmap alone) loses exact chronological trace order inside loops unless paired with boundary-ring recording.
5. `E1` (`fn`-pointer registry) blocks inlining (`~5.4 ns/call`) — safe at loose edges and `(N+1)` extensions, toxic inside `L0..L3` hot loops.
6. `E2` (wrapping `layer` chain) hits `O(k)` dispatch depth as extension count `k` grows and cannot capture `mut` extension state directly without `Cell`/slab storage.
7. `E4` (central match switch) is dead on arrival (violates 1-point `(N+1)` zero-core-edit law).
