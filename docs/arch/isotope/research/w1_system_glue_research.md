# Wave W1 Stage 2a (Research Track A) — Blood 0.0.22 System-Glue, Acyclic Composition & Upward Re-Entrant Callback Patterns

- **Task:** `24` (`W1-S2`, Gate `G24`)
- **Date:** 2027-01-02
- **Primary Evidence Grounding:** `docs/arch/isotope/w1_stage1_analytics.yaml`, `docs/arch/isotope/module_ownership_map.yaml`, `e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.json`, `artifacts/audit/bloodmacs_arch_xray.json`, Blood 0.0.22 compiler guide (`blood guide language|effects|packages|traps`), and live isolated compiler probes against `blood 0.0.22 (#22a8a91f)`.

---

## 1. Verified Blood 0.0.22 Platform Realities (Hard Eliminators)

Any system-glue architecture borrowed blindly from Rust, C++, or Go fails at compile time or hits severe runtime cliffs in Blood 0.0.22 unless grounded in verified language semantics:

| Construct / Pattern | Blood 0.0.22 Reality (Live-Verified) | Architectural Consequence |
|---|---|---|
| `dyn Trait` / trait objects | **Absent** (`No dyn`, `gotchas.md:38`) | Eliminates OOP plugin interfaces (`Vec<Box<dyn Module>>`) and classic dynamic trait dispatch. |
| Associated types / generic trait methods | **Absent** (`gotchas.md:38`) | Traits must use concrete or top-level generic parameters (`<T: Trait>`). |
| Storable closures (`Vec<Fn>`) | **Absent** (second-class closures only, `language.md:302`) | Callbacks cannot be stored in structs or registries; only named `fn(...)` pointers or `service` layers persist. |
| Multi-package `Workspace` + `.Path` deps + `caps: []` | **Verified working** (`probe4`) | Enforces compile-time acyclic package DAG (`0` SCCs); must pair `caps: []` with static `needs { Stdio/Fs/Poll }` + `extern` ban in pure packages. |
| `fn(mut State, u64) -> u64` in `Vec<Slot>` | **Verified working** (`probe4`, `eq_check`) | Supports flat dynamic dispatch tables; blocks cross-call inlining (`~5.4 ns/call`, `271 ms` vs `1.2 ms` on 50M synthetic ops). |
| First-class `service` + `layer` + `provide` + `..` forwarding | **Verified working** (`probe4`, `stage2_probe`) | Open cross-package interface; monomorphizes/inlines at `--opt 3` (`1.20 ms` vs `1.20 ms` direct); wrapping layers stack cleanly. |
| Stateful `layer` capturing `mut` borrow | **Refused** (`layer_captures_borrow`, `effects.md:24`) | Layers may only capture `view`/`move`; interior mutability requires `std.cell.Cell<Copy>` (verified with `Vec<Cell<TraceRec>>`), `Atomic<T>`, or `Shared<Mutex<T>>`. |
| `std.cell.RefCell` | **Absent** (`blood map --sig 'std.cell.*'`) | Only `Cell<T: Copy + Storable>` exists; non-`Copy` stores (`BufferStore`, `Heap`) cannot be mutated through a `view`-captured `layer` without `Mutex` or explicit `mut` parameter passing. |
| Silent deep-clone on `slice[i]` for non-`Copy` structs | **Verified 3,600x cliff** (`AGENTS.md §4 #1`) | Split stores MUST keep non-`Copy` domain data in dense slabs indexed in place, never copied across module boundaries. |

---

## 2. Candidate Family Survey (`G-A` .. `G-E`)

### G-A: Strict Multi-Package Acyclic `Workspace` + Split-Store Direct Kernel + Edge Function-Pointer Table
- **Sources:** Blood `Workspace` + `Dep { source: .Path }` (`blood guide packages`); classic compiler/VM split-store architecture (separate domain stores owned by the session root, borrowed disjointly by call sites); GNU Emacs `L0..L6` bottom-up DAG (`module_ownership_map.yaml`).
- **Mechanism:**
  - Every W0 module (`L0..L6`, `14` packages) lives in its own Blood package with explicit `.Path` dependencies matching the `38` acyclic DAG edges (`Core_Values_GC` at `L0` with `caps: []`; OS/IO/FFI caps restricted exclusively to leaf/edge packages `VFS_Files`, `Runtime_EventLoop`, `GUI_PGTK_Fonts`, `NativeCodecs_Data`, `FFI_DynamicModules`).
  - No `HostState` god-struct: each package defines and owns its own encapsulated store (`GcHeap`, `CodingTables`, `VfsCache`, `BufferStore`, `IntervalStore`, `SearchEngine`, `VmStack`, `EventLoop`, `CmdLoop`, `ObserverState`, `DisplayState`, `GuiBridge`, `CodecPool`, `DynModTable`) with `priv` internals.
  - Inside the tight inner kernel (`L0..L4`), callers pass disjoint `mut` borrows of only the stores needed (`fn edit_and_scan(mut heap: GcHeap, mut bufs: BufferStore, mut props: IntervalStore, mut search: SearchEngine)`), enabling full zero-copy inlining across `Buffer <-> TextProps <-> Search <-> ElispVM`.
  - Loose/extensible boundaries (`L5/L6` + `(N+1)` external modules) register explicit `fn(...)` pointers into a flat `SubrTable` / `ExtRegistry` held at the composition root.
- **Fit Notes:** Zero runtime indirection inside the 12 tight kernel edges; compiler rejects cyclic package imports automatically; directly mirrors W0's 14-module ownership map.
- **Failure Modes:**
  1. *Argument-list bloat (split-borrow plumbing):* High-layer operations touching 5–6 stores require passing 5–6 explicit `mut` parameters unless grouped into narrow layer-scoped view/borrow structs (risking creeping back toward a disguised `HostState` monolith!).
  2. *Compile-time rebuild cost:* Changing a type in `L0 Core_Values_GC` (fan-in `13`) triggers recompilation across all 13 downstream packages.
  3. *Upward callback tension:* Lower packages (`L2 Buffer_Text_Markers`, `L2 VFS_Files`) cannot import `L4 ElispVM_Eval` to invoke `after-change-functions` or `file-name-handler-alist` without an explicit callback-inversion contract.

### G-B: Blood-Native `service` / `layer` Open Effect Architecture Across Every Module Seam
- **Sources:** Blood 0.0.22 `service` / `layer` / `provide` / forwarding `..` (`references/effects.md`, `references/language.md:250-298`); algebraic-effect modular interpreters (Plotkin/Pretnar; Koka/Eff/Blood).
- **Mechanism:**
  - `L0` (or thin contract packages) defines open `service` interfaces for each subsystem (`service BufferSvc`, `service PropsSvc`, `service SearchSvc`, `service VfsSvc`, `service TraceSvc`, `service HookSvc`).
  - Each module package implements its `layer <Mod>.Live: <Mod>Svc` independently with zero direct dependency on sibling implementations.
  - The composition root (`app`) wires all layers inside one topologically sorted `provide { ... }` block; wrapping layers (`layer BufferSvc.Trace: BufferSvc needs { BufferSvc } { ... .. }`) intercept cross-module calls transparently.
- **Fit Notes:** Maximum modularity on paper; native Blood 0.0.22 idiom; verified to inline/specialize stateless and `Cell`-based layers at `--opt 3`.
- **Failure Modes:**
  1. **CRITICAL (`layer_captures_borrow` + no `RefCell`):** A Blood `layer` CANNOT capture a `mut` borrow to a non-`Copy` store (`BufferStore`, `GcHeap`, `IntervalStore`). Every stateful `layer` mutating heap/buffer data would have to wrap its store inside `Shared<Mutex<T>>` (paying lock/unlock overhead on every `car`, `point`, `get-text-property`, and `parse-partial-sexp`, PLUS deadlocking immediately on re-entrant `after-change-functions`!).
  2. *Re-entrant lock deadlock:* If `BufferSvc.insert` acquires `Mutex<BufferStore>` and calls `HookSvc.after_change` -> `ElispVM_Eval` -> `BufferSvc.insert`, the same thread re-acquires the non-reentrant `Mutex` and deadlocks/traps!
  3. *Pervasive `needs { ... }` row explosion:* Every leaf function accumulates 6–10 services in its signature unless bundled into one monolithic `bundle Everything` (recreating `HostState` coupling in the effect row).

### G-C: Static Generic Kernel Facade (`<T: Tracer>`) + Acyclic Layered Split Stores + Open `(N+1)` Extension Registry
- **Sources:** Zero-cost monomorphized policy design (C++ policy-based design, Rust/Blood `<T: Trait>` static specialization, `probe4` verified `<T: StaticTracer>` + multi-package `Workspace`); V8/SpiderMonkey split-context embedding.
- **Mechanism:**
  - Keeps W0's strict acyclic multi-package `L0..L6` DAG (`0` SCCs, `caps: []` on pure packages).
  - Instead of putting all state in a single `HostState` struct OR wrapping mutable stores in `Mutex` layers, separates **three explicit architectural planes**:
    1. *Kernel Plane (`L0..L3` + `L4 ElispVM`):* Domain-owned split stores (`GcHeap`, `CodingTables`, `BufferStore`, `IntervalStore`, `SearchEngine`, `EvalState`) passed via narrow layer-specific mutable references; hot inner-kernel ops are parameterized generically over `<T: TraceSink>` (monomorphized into zero-instruction `NoopTrace` when OFF and dense lock-free `RingTrace` when ON) OR dual-provided via a pure `service TraceSink` (`Cell<TraceRec>` ring — no `Mutex` needed because the tracer only writes `Copy` records!).
    2. *Upward Callback & Unwind Plane (Trampoline / Cooperative Yield):* Lower layers (`L0..L3`) NEVER import `L4` and NEVER hold mutable locks across hooks. Operations that can trigger Emacs's 30 lower-layer hooks (`after-change-functions`, `before-change-functions`, `file-name-handler-alist`, `post-gc-hook`) return a compact `@derive(Copy)` `StepOutcome` (`Done(u64) | YieldHook { hook_id, arg0, arg1 } | SignalErr(u32)`). `L4 ElispVM_Eval` executes the Lisp hook cleanly (allowing full re-entrancy, `condition-case`, `throw`, and `C-g`) and resumes phase 2 without borrow conflicts or cycles!
    3. *Edge & Extension Plane (`L5..L6` + `(N+1)`):* Flat `ExtRegistry` holding `fn(...)` dispatch descriptors for loose boundaries and external `(N+1)` modules, registered at **1 composition root point** without editing any `L0..L5` package.
- **Fit Notes:** Combines zero-overhead tight-kernel execution, verified `Cell<TraceRec>` / generic zero-cost tracing, deadlock-free re-entrant upward hooks, and compile-time acyclic package boundaries.
- **Failure Modes:**
  1. *Code-size / compile-time blowup under generics:* Monomorphizing `<T: TraceSink>` across hundreds of Elisp primitives doubles compiled LLVM IR (`Noop` + `Ring` copies of every hot function) unless restricted to the outer dispatch seam or replaced with Blood `service TraceSink`!
  2. *Two-phase trampoline complexity:* Splitting `insert`/`delete`/`expand-file-name` into pre-hook / core-op / post-hook state transitions requires careful engineering to preserve exact GNU Emacs 32 `combine-after-change-calls` and `inhibit-modification-hooks` ordering.

### G-D: Data-Oriented Handle/Slot Tables + Command/Event Ring Bus (ECS / Actor-Inspired Decoupling)
- **Sources:** Data-Oriented Design / ECS architectures (Mike Acton, Bevy/Flecs handle tables); event-sourced command queues; microkernel message passing.
- **Mechanism:**
  - Every entity (`BufferId(u32)`, `MarkerId(u32)`, `IntervalId(u32)`, `OverlayId(u32)`, `SymId(u32)`, `ProcId(u32)`) is an opaque integer handle.
  - Modules NEVER call each other directly. Every cross-module request pushes a `@derive(Copy)` `Command` onto a central ring bus; a single scheduler drains commands, dispatches by target `module_id` to each module's handler `fn(mut ModStore, cmd) -> Vec<Event>`, and emits `Event`s back to subscribers (including the built-in tracer and any `(N+1)` external subscriber).
- **Fit Notes:** Maximally decoupled (`0` compile-time cross-module calls except shared `Command`/`Event` types); trivial `(N+1)` module subscription; uniform tracing of every bus message.
- **Failure Modes:**
  1. *Tight-kernel throughput cliff:* Real Emacs editing executes `702k` `Regex <-> TextProps` and `518k` `Regex <-> Syntax` checks per session (`68.7k` `parse-partial-sexp` in `xdisp.c`). Encoding/decoding every `get-text-property` or `syntax-table` byte probe as a queued `Command` + ring round-trip destroys L1 cache locality and adds 10–50x dispatch tax.
  2. *Synchronous return-value impedance mismatch:* Elisp primitives like `char-after`, `get-text-property`, `looking-at`, and `car` are synchronous value-returning calls, not fire-and-forget async messages; emulating synchronous request/reply over a command ring reintroduces a central dispatch switch (a message-passing `HostState` in disguise!).
  3. *Re-entrant hook ordering:* Synchronous `before-change-functions` / `after-change-functions` / `condition-case` non-local exits are fragile when flattened into an asynchronous FIFO queue.

### G-E: Hybrid Two-Speed Architecture (Direct In-Process Inner Kernel + Blood `service` Observability/Hook Seam + Open `fn`-Pointer Edge Bus)
- **Sources:** Operating-system microkernel-vs-hybrid lessons (Mach IPC tax -> XNU/L4 fast-path); W0 empirical coupling graph (`12` tight edges vs `12` loose/async edges in `GLOBAL_ARCHITECTURE_ATLAS.json`); Blood 0.0.22 `service`/`layer` + `fn(...)` pointer verified capabilities.
- **Mechanism:**
  - Matches the physical boundary measured in W0 directly:
    - **Zone 1 — Tight Kernel (`L0..L4`):** Acyclic multi-package Blood `Workspace` with direct static calls over domain-owned split stores (no `HostState`, no `Mutex`, no message-bus serialization) + cooperative `StepOutcome` upward-hook trampoline for `L0..L3 -> L4` re-entrancy.
    - **Zone 2 — Observability Seam:** Native Blood `service TraceBus` with `TraceBus.Noop` (OFF) vs `TraceBus.Ring(view TraceRing)` (ON, lock-free `Vec<Cell<TraceRec>>`), letting every module emit structured spans via `needs { TraceBus }` with zero generic monomorphization bloat and zero `mut` borrow conflict.
    - **Zone 3 — Loose Boundaries & `(N+1)` Extensions (`L4 Runtime_EventLoop`, `L5..L6`, external modules):** Typed descriptor/vtable registry (`ModuleDescriptor { id, name, capabilities, dispatch: fn(...) }` or command-router slice) registered at 1 single entrypoint in the composition root (`app/registry.blood`) with zero edits to `L0..L5`.
- **Fit Notes:** Aligns dispatch cost strictly to W0's two-speed physics (nanosecond static calls inside the tight kernel; flexible `fn`-pointer/descriptor extensibility at loose boundaries).
- **Failure Modes:**
  1. *Two paradigms to learn:* Contributors must respect which seam uses direct split-store calls (`L0..L4` tight kernel) vs `ExtRegistry` descriptors (`L5..L6` / `(N+1)`).
  2. *Unverified `service TraceBus` cost under realistic cross-package calls:* While `probe4` showed `service` inlined in a synthetic loop, we MUST empirically prove in Stage 4 whether Blood 0.0.22 inlines `TraceBus.Noop` across 14 workspace packages to `<= 1.0%` overhead against a true uninstrumented build!

---

## 3. Upward Re-Entrant Callback & Non-Local Unwind Comparison (`RQ-G2`, `RQ-G5`)

| Mechanism | Handles `after-change-functions` Re-Entrancy? | `0` Compile-Time SCC Cycles? | Blood 0.0.22 `mut` Borrow Safe? | `signal` / `throw` / `C-g` Unwind Safety |
|---|---|---|---|---|
| Direct `L2 -> L4` import | Yes | **NO (cycle!)** | Fails on re-entrant `mut buf` | Unsafe if partial mutation left live |
| `L0 service Hook` + `Shared<Mutex<Store>>` | **DEADLOCKS** on re-entrant edit | Yes | Requires runtime `Mutex` on every op | Lock poison risk on trap/unwind |
| Two-Phase `StepOutcome` Trampoline (`Done \| YieldHook \| SignalErr`) | **YES** (releases `mut` before hook runs) | **YES** (`L4` drives `L2` -> hook -> `L2`) | **YES** (100% static exclusive borrows) | **YES** (explicit `specpdl` / rollback before `YieldHook`) |
| Deferred Post-Op `HookQueue` only | Partial (breaks synchronous `before-change-functions` & `file-name-handler-alist` interception) | Yes | Yes | Misses pre-change abort semantics |

---

## 4. Comparative Matrix (Pre-Critique Summary)

| Candidate | `0` SCC Cycles | Zero `HostState` | Tight-Kernel Speed Risk | Upward Re-Entrant Hooks | Blood 0.0.22 Verified? | Primary Suspected Weakness |
|---|---|---|---|---|---|---|
| **G-A** Direct Workspace + `fn` Edge Table | Compile-time | Yes (split stores) | Lowest (static calls) | Needs `StepOutcome` | Verified | Split-borrow param plumbing; runtime bool tracer branch? |
| **G-B** Pure `service`/`layer` Everywhere | Compile-time | Yes (per-service) | **HIGH (`Mutex` tax)** | **DEADLOCK** | Verified (`layer_captures_borrow`) | No `RefCell` in Blood 0.0.22; `Mutex` deadlocks re-entrant hooks |
| **G-C** Generic `<T: Tracer>` + Split Stores + `ExtRegistry` | Compile-time | Yes (split stores) | Lowest (`0` inst OFF) | `StepOutcome` | Verified | Binary/compile bloat from monomorphizing `<T>` everywhere |
| **G-D** Handle Tables + Command/Event Ring Bus | Compile-time | Risk (central bus switch) | **HIGH (bus tax on 702k ops)** | Fragile sync order | Verified | Serialization/queue tax on tight inner kernel |
| **G-E** Hybrid (Direct Kernel + `service TraceBus` + `fn` Edge Registry) | Compile-time | Yes (split stores) | Low (needs real `OFF<=1%` proof) | `StepOutcome` | Verified | Dual seam discipline; cross-pkg `TraceBus.Noop` inline proof needed |
