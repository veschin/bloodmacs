# Wave W1 Stage 2c (Blocking RETRO) — 5-Point Adversarial Research Critique & Breakdown

- **Task:** `26` (Gate `G26`, Blocking RETRO)
- **Date:** 2027-01-02
- **Verdict Summary:** **`5` KILLED**, **`4` KEPT**, **`5` COMBINED**, **`5` Meta-Blind-Spots Caught (`META-W1-01..05`)** -> Narrowed cleanly to **4 genuinely distinct Blood 0.0.22 PoC architectures (`G1..G4`)** for Stage 3 Design & Stage 4 Empirical Bake-Off.

## 1. Live Host Verification Probe (Zero Unverified Claims)
Before issuing Kill/Keep verdicts, we ran an isolated 4-package Blood 0.0.22 Workspace probe (`l0_core`, `l2_buf`, `ext_n1`, `app`) over **15,000,000** `@inline(never)` buffer-mutating hash steps (`eq=true`):

| Mode | Wall Time, ms | Delta vs Uninstrumented, % | Events Recorded |
|---|---:|---:|---:|
| Uninstrumented baseline (`raw`) | 32.06 | 0.00 | 0 |
| Runtime `bool` OFF (`O1`) | 32.01 | -0.16 | 0 |
| Cross-pkg `service TraceBus.Noop` OFF (`O2`) | 32.00 | -0.18 | 0 |
| Cross-pkg `service TraceBus.Ring(Cell<TraceRec>)` ON (`O2`) | 33.99 | +6.04 | 15,000,000 |

Cross-package wrapping extension `ext_n1.ExtN1` over `l0_core.ExtRouter` compiled and dispatched (`ext_out=83`) with `0` edits to `l0_core` or `l2_buf`. Simultaneously, `blood map --sig 'std.cell.*'` confirmed Blood 0.0.22 has `Cell<T: Copy + Storable>` only (NO `RefCell`), and `layer` refuses `mut` borrow capture (`layer_captures_borrow`).

## 2. Explicit `KILL` Verdicts (5 Eliminated Approaches)
1. **`KILL` `G-B` (Pure `service`/`layer` Everywhere for Mutable Domain Stores):** Blood 0.0.22 lacks `RefCell` and rejects `mut` captures in `layer`. Wrapping `BufferStore`/`GcHeap`/`IntervalStore` in `Shared<Mutex<T>>` imposes mutex overhead on every `car`/`point`/`get-text-property` AND **immediately deadlocks** on re-entrant `after-change-functions` (`L2 -> L4 -> L2`). (`service`/`layer` survives strictly for stateless/Copy-`Cell` cross-cutting seams like `TraceBus` and `ExtRouter`.)
2. **`KILL` `E4` (Central Compile-Time `match` Router in Core):** Directly reproduces Bloodmacs v1's `core/host.blood` monolith and violates the 1-point `(N+1)` zero-core-edit law.
3. **`KILL` `O4-alone` (64 KiB Edge-Counter Bitmap Without Chronological Ring):** Destroys exact causal ordering across re-entrant hooks and non-local exits. Allowed only combined with a boundary ring (`G3`).
4. **`KILL` `U-DeferredOnly` (Post-Op Deferred Hook Queue Only):** Breaks synchronous `before-change-functions` abort and `file-name-handler-alist` interception. Replaced by the two-phase `StepOutcome` trampoline (`Done | YieldHook | SignalErr`).
5. **`KILL` `T1-SelfBaseline` (Self-Baseline Tracer-OFF Check in Current `judge.py`):** Always reports `0.00%` OFF overhead even if the architecture imposes an always-on 15% tax. Replaced by mandatory paired uninstrumented baseline measurement.

## 3. Five Meta-Blind-Spots Caught (`META-W1-01..05`)
1. **`META-W1-01` Upward Re-Entrant Callbacks (`L0..L3 -> L4 -> L0..L3`):** Every surviving PoC MUST prove live re-entrant `before/after-change-functions` and `file-name-handler-alist` execution with `0` SCC cycles and `0` borrow conflicts.
2. **`META-W1-02` Non-Local Unwind Across Modular Seams (`signal` / `throw` / `C-g`):** Every PoC MUST prove clean rollback/abort when a pre-change hook rejects an edit (`SignalErr`) without corrupting buffer/property digests.
3. **`META-W1-03` Split-Store Precise GC Root Traversal (`NFR-05`):** Splitting `HostState` breaks central root scanning unless each module exposes cycle-free `visit_roots` driven by the session composition root into `L0 Core_Values_GC`. Every PoC MUST execute a live GC root-mark pass across split stores!
4. **`META-W1-04` 14-Package Workspace Build Ergonomics & Temp Staging:** `judge.py` MUST stage multi-package `Workspace` candidates cleanly and record `build_ms` + binary size alongside runtime metrics.
5. **`META-W1-05` Anti-DCE Calibration & Paired Uninstrumented OFF Baseline:** Every glue fixture MUST run `>= 50 ms` of data-dependent non-foldable multi-module mutations, verify `trace_events >= min_events` when ON, and verify `OFF <= 1%` against a real uninstrumented reference build.

## 4. Four Surviving Competing Blood 0.0.22 Glue Architectures (`G1..G4`)
- **`G1` (`G1_direct_split_bool_fnptr`):** 14-package acyclic `Workspace` + direct split-store hot kernel + `StepOutcome` trampoline + runtime `bool` ring tracer + flat `fn`-pointer `ExtRegistry` (1-point `N+1`).
- **`G2` (`G2_service_tracebus_hybrid`):** 14-package acyclic `Workspace` + direct split-store hot kernel + `StepOutcome` trampoline + Blood-native `service TraceBus` (`Noop` OFF / `Cell<TraceRec>` ring ON) + wrapping `ExtRouter` `layer` (1-point `N+1`).
- **`G3` (`G3_generic_mono_edge_ring`):** 14-package acyclic `Workspace` + `<T: TraceSink>` monomorphized hot kernel (`NoopSink` OFF / 64 KiB edge-bitmap + boundary-ring ON) + `StepOutcome` trampoline + flat `fn`-pointer `ExtRegistry` (1-point `N+1`).
- **`G4` (`G4_handle_command_bus`):** 14-package acyclic `Workspace` + opaque integer handle stores + synchronous typed `Command`/`Event` ring bus + bus-level `TraceBus` observer + subscriber table (1-point `N+1`).
