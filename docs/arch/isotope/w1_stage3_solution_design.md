# Wave W1 Stage 3 — Solution Design (3-Pass Refinement): Competing Blood 0.0.22 System-Glue Architectures, Integration Fixtures & Mechanical Judge Extensions

- **Task:** `27` (`W1-S3`, Gate `G27`)
- **Date:** 2027-01-02
- **Inputs:** `docs/arch/isotope/w1_stage1_analytics.yaml`, `docs/arch/isotope/verdicts/W1_stage2_research_critique.yaml`, `docs/arch/isotope/module_ownership_map.yaml`, `e2e_fixtures/manifest.json`.
- **Scope Boundary:** Zero mutations to production packages (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `workspace.blood`) or read-only oracles (`emacs/`, `artifacts/oracle/`, `flp/`, `docs/design/`). All W1 prototypes live under `rnd/isotope_bakeoff/glue/`.

---

## 1. Architect Gate Answers & Explicit `Keep / Fix / Remove` List (`BP-05`)

- **Why does W1 System Glue exist?** Bloodmacs v1 collapsed `130` files (`289,442` LOC) around a single mutable `vm.host[0]` (`HostState`) god-struct and central hardcoded `subr_id` switch, causing `405x` regressions on real `xdisp.c` editing and preventing modular replacement or `(N+1)` extension without editing core. Wave W1 empirically selects the acyclic Blood 0.0.22 composition backbone, built-in toggleable observability, and 1-point `(N+1)` extension seam BEFORE Wave W2 runs 14 per-module code bake-offs.
- **Keep:** W0's verified 14-module acyclic `L0..L6` ownership map (`38` DAG edges, `0` orphans — keeping `FFI_DynamicModules` as the dedicated bidirectional C-ABI v32 seam; parameterizable to 13 if owner overrides), W0's globally disjoint `36` Open / `25` Hidden Holdout `source_id` split (`0` cross-module leakage), sequential `nice -n 19` Blood 0.0.22 execution, and `@@BAKEOFF@@` stdout contract.
- **Fix:** Upgrade `scripts/bakeoff/judge.py` to close all 5 W1 Stage 1 Judge gaps (`JG-01..JG-05`: multi-package `Workspace` staging, `0-SCC` verifier, `HostState` monolith detector, paired uninstrumented `OFF <= 1%` measurement, live 1-point `(N+1)` external module injection + `5/5` `--planted-bad-glue` calibration).
- **Remove / Refuse:** Ban `G-B` (`Mutex`-wrapped mutable domain layers), `E4` (central core `match` router), `O4-alone` (chronology-blind bitmap), `U-DeferredOnly` (post-op-only hook queue), and `T1-SelfBaseline` (self-baseline tracer-OFF theater).

---

## 2. Explicit 3-Pass Design Refinement Log (`AGENTS.md §0.2 A1`)

### Pass 1 — Initial Architecture Sketch
1. Mapped all `14` W0 modules (`L0..L6`) into a 14-package Blood 0.0.22 `Workspace` (`pkg_l0_core` .. `pkg_l6_ffi` + `app` composition root) with `caps: []` on all 9 pure packages and OS/FFI capabilities restricted strictly to `pkg_l2_vfs`, `pkg_l4_runtime`, `pkg_l6_gui`, `pkg_l6_codecs`, `pkg_l6_ffi`, and `app`.
2. Sketched the 4 surviving candidates (`G1..G4`) from Stage 2c Critique sharing one common CLI contract (`--fixture <path> [--trace-on]`).
3. Drafted a high-span multi-module integration fixture format and initial Judge disqualification checks (`SCC`, `HostState`, `OFF <= 1%`, `ON < 15%`, `(N+1)`).

### Pass 2 — Adversarial Defect Hunt (5 Real Flaws Caught & Fixed)
1. **Defect P1-1 (`G2` Wrapping Layer Mutable Extension Access):** Pass 1 had `ExtRouter.handle(op, scalar)` returning only a `u64`, which prevented an `(N+1)` extension from interacting with kernel buffers or heap values without violating `layer_captures_borrow`.
   - **Fix:** Pass an explicit narrow `mut ctx: ExtView` capability handle (exposing strictly scoped buffer-byte read/hash + value-tag helpers, NEVER raw domain internals) into `ExtRouter.handle(mut ctx, op, arg) -> StepOutcome` — preserving `0` `Mutex` locks and `0` `HostState` leakage.
2. **Defect P1-2 (Conflating Tracer-OFF Tax vs Architecture Tax):** Comparing `G4` (Command Bus) OFF against `G1`'s uninstrumented baseline conflated bus dispatch overhead with tracer-OFF overhead, whereas self-baseline (`T1`) hid tracer-OFF overhead completely.
   - **Fix (Two-Tier Measurement):**
     - *Hard Disqualifier (`OFF <= 1.0%`):* Each candidate `Gx` provides an explicit uninstrumented entrypoint (`app.main_raw` — identical glue architecture, zero tracer hooks compiled in) built and measured by `judge.py` on identical fixtures. Judge enforces `(Gx_off_ms - Gx_raw_ms) / Gx_raw_ms <= 1.0%` AND `(Gx_on_ms - Gx_off_ms) / Gx_off_ms < 15.0%` AND `trace_events >= fixture.min_trace_events`.
     - *Winner Selection:* Among all qualified candidates, Judge ranks strictly by **absolute median `wall_ms`** (tie-broken by peak RSS, syscall count, and `build_ms`). Slow glue architectures lose honestly on wall time; leaky tracers fail `OFF <= 1%` honestly against their own `raw` baseline!
3. **Defect P1-3 (`HostState` Detector False Positive on `app` Root vs False Negative on Renamed Structs):** Banning every struct referencing `> 3` module types would reject the thin `app` composition root holding the 14 opaque module stores; grepping only for `"HostState"` would miss `"World"` or `"GlobalCtx"`.
   - **Fix:** Enforce two sharp structural invariants inside `judge.py`:
     - Inside `L0..L6` domain packages: ZERO structs may embed or aggregate storage fields from `>= 3` other W0 module domains, and ZERO functions may accept an omnibus context struct aggregating `> 4` unrelated domains.
     - Inside `L0..L5`: ZERO central extension `match` routers referencing external `(N+1)` op IDs.
     - Only the thin `app/` composition root may own the 14 disjoint module store bindings and wire them topologically.
4. **Defect P1-4 (Unexercised Upward Re-Entrancy, Non-Local Unwind, and Split-Store GC Rooting):** Pass 1 fixtures only exercised downward `L4 -> L2 -> L0` calls, missing `META-W1-01..03`.
   - **Fix:** Every W1 glue fixture (`4` Open + `3` Globally Hidden Holdout) executes **all 7 mandatory cross-module phases** derived deterministically from W0's high-span Emacs 32 scenario telemetry (`>= 10/14` modules):
     - Phase 1 (`L0 Core_Values_GC` + `L1 Coding_Mule`): tagged value interning + raw-byte/UTF-8 transcoding.
     - Phase 2 (`L2 Buffer` <-> `L3 TextProps` <-> `L3 Search_Syntax` tight kernel): repeated gap-buffer edits, interval-tree property lookups/updates, and syntax/regex scans calibrated to `>= 60 ms` non-foldable data-dependent work.
     - Phase 3 (`META-W1-01` Upward Re-Entrant Hooks): `L2 Buffer` yields `StepOutcome.YieldHook(BEFORE_CHANGE)` -> `L4 ElispVM_Eval` runs hook -> `L2 Buffer` commits edit -> yields `YieldHook(AFTER_CHANGE)` -> `L4` re-entrantly updates `L3 TextProps` and `L2 Buffer` metadata; plus `L2 VFS_Files` `file-name-handler-alist` yield -> `L4` path rewrite -> `L2 VFS` retry.
     - Phase 4 (`META-W1-02` Non-Local Abort/Unwind): `BEFORE_CHANGE` hook returns `StepOutcome.SignalErr(READ_ONLY)` -> verifies zero partial mutation to buffer bytes or interval digest.
     - Phase 5 (`META-W1-03` Split-Store GC Root Sweep): `app` drives cycle-free `visit_roots` across domain stores into `L0 GcHeap.mark_id(...)`, sweeps ephemeral conses (`98%` death ratio), and verifies 100% live-root survival digest.
     - Phase 6 (`L4 Runtime_EventLoop` + `L5 Input/Display/Obs` + `L6 GUI_Headless/NativeCodecs/FFI`): loose-edge dispatch across all remaining modules (strictly headless face/font path for `GUI_PGTK_Fonts`, honoring `ORACLE_BLOCKED_NEEDS_PGTK_32_0_50`).
     - Phase 7 (`(N+1)` Live Extension Phase): executed during Judge's automated live injection check using an unseen Judge-owned Holdout `mod_nplus1` package!
5. **Defect P1-5 (Candidate-Agnostic Live `(N+1)` Injection Protocol):** Pass 1 left `(N+1)` injection ambiguous across `fn`-pointer vs wrapping-layer vs bus-subscriber styles.
   - **Fix:** Standardize a clean 12-line `glue_candidate.json` manifest per candidate (`entry_traced`, `entry_raw`, `ext_mechanism`, `registration_file`, `dep_manifest`, `core_packages[]`). Judge freezes SHA-256 of every file inside `core_packages[]`, generates an unseen `mod_nplus1` package with a fresh Holdout op ID + digest formula, patches ONLY the 1 `Dep` line in `dep_manifest` and the 1 registration line at `// @ISOTOPE_EXT_REGISTER` inside `registration_file`, asserts **0 byte diffs in all 14 `core_packages[]`**, rebuilds sequentially, and verifies the `(N+1)` Holdout contract digest!

### Pass 3 — Fresh-Agent Readiness, Calibration & Disqualification Tightening
1. Verified strict global Open/Holdout disjointness: `scripts/bakeoff/extract_glue_fixtures.py` reads `e2e_fixtures/manifest.json` and selects `4` Open fixtures exclusively from W0's `36` globally Open high-span scenarios (`span >= 10/14`: `w2_08_snippets_wgrep_workflow`, `e2e_magit_dev_session`, `w0_doom_cluster_01_editing_navigation`, `w0_doom_cluster_04_tools_git_lsp_ui`) and `3` Hidden Holdout fixtures exclusively from W0's `25` globally Hidden Holdout high-span scenarios (`w2_02_org_contrib_calfw_markdown`, `w3_04_checkers_flycheck_packagelint_jsonrpc`, `w0_core_unicode_bidi_stress`) -> **`0` cross-module leakage**.
2. Calibrated workload scale factor so every single fixture runs **`60–120 ms`** on `--opt 3` native Zen 5 (eliminating `~1-2 ms` OS spawn jitter from `<= 1%` OFF calculations, per `AGENTS.md §0.2 B6`), and computed exact deterministic `expected_digest`, `expected_ops`, and `min_trace_events` from a clean Python reference oracle implementing the identical 7-phase state transition specification.
3. Locked exact `5/5` `--planted-bad-glue` calibration suite proving every mechanical Judge gate fires loudly (`exit 0` ONLY if `ref_good_glue` PASSES and ALL 5 planted-bad glue PoCs are DISQUALIFIED with their exact reason codes).

---

## 3. Specification of the 4 Competing Blood 0.0.22 Glue Architectures (`G1..G4`)

All 4 candidates share the **exact same 14-module acyclic `L0..L6` package layout** (`pkg_l0_core` through `pkg_l6_ffi` + `app`), implement all 7 fixture phases with bit-identical `expected_digest`, expose both `app.main` (traced OFF/ON via `--trace-on`) and `app.main_raw` (uninstrumented baseline), and declare `glue_candidate.json`:

| ID | Directory | Tight-Kernel Glue (`L0..L4`) | Upward Hooks & Unwind | Built-In Observability (`OFF <= 1%` / `ON < 15%`) | 1-Point `(N+1)` Extension Mechanism | Key Hypothesis Tested |
|---|---|---|---|---|---|---|
| **`G1`** | `rnd/isotope_bakeoff/glue/g1_direct_bool_fnptr/` | Direct static calls over split domain stores | `StepOutcome` trampoline (`Done \| YieldHook \| SignalErr`) | Runtime `bool` flag + pre-allocated flat ring buffer (`O1`) | Flat `fn(mut ExtView, u32, u64) -> StepOutcome` `ExtRegistry` (`E1`) | Does a simple runtime `bool` clear `<= 1%` OFF on realistic multi-module workloads without Blood effects or generics? |
| **`G2`** | `rnd/isotope_bakeoff/glue/g2_service_tracebus_hybrid/` | Direct static calls over split domain stores | `StepOutcome` trampoline | Native Blood `service TraceBus` (`TraceBus.Noop` OFF vs `TraceBus.Ring(view TraceRing)` over `Vec<Cell<TraceRec>>` ON) (`O2`) | Blood wrapping `layer` chain (`ExtRouter.Base` + `mod_nplus1.ExtLayer`) in root `provide { ... }` (`E2`) | Do native Blood `service`/`layer` seams keep `<= 1%` OFF & `< 15%` ON across 14 workspace packages with zero `mut trace` signature clutter? |
| **`G3`** | `rnd/isotope_bakeoff/glue/g3_generic_mono_edge_ring/` | Generic `<T: TraceSink>` monomorphized hot kernel over split stores | `StepOutcome` trampoline | Compile-time `NoopSink` OFF (0 instructions) vs 64 KiB edge-counter bitmap (inner loop) + structured boundary ring ON (`O3+O4`) | Flat `fn`-pointer `ExtRegistry` (`E1`) | Does compile-time monomorphization + edge-bitmap hybrid deliver the lowest OFF and ON overhead without excessive build time? |
| **`G4`** | `rnd/isotope_bakeoff/glue/g4_handle_command_bus/` | Opaque integer handle tables + synchronous typed `Command`/`Event` ring bus | Synchronous nested hook frame on command bus | Bus-level `TraceBus` observer (`Noop` OFF / `Cell<TraceRec>` ring ON) | Bus topic/op subscriber table (`E3`) | What is the exact empirical wall-time and RSS tax of full message-bus decoupling on tight Emacs inner-kernel workloads? |

---

## 4. Hard Automatic Disqualification Rules (`scripts/bakeoff/judge.py --domain glue`)

Any candidate triggering ANY of the following is immediately marked `qualified: false` (`FAIL`), regardless of raw speed:

1. **`build_failed`**: Non-zero exit or timeout during sequential `ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build ... --opt 3`.
2. **`scc_cycle_detected`**: Tarjan SCC count `> 0` across workspace `package.blood` dependencies OR intra-package namespace imports OR any upward dependency edge (`L_src < L_dst`).
3. **`hoststate_monolith_detected`**: Any struct inside `L0..L6` domain packages aggregating storage fields from `>= 3` other W0 module domains, OR any function inside `L0..L6` taking an omnibus context struct spanning `> 4` unrelated domains, OR any central `(N+1)` op `match` switch inside `L0..L5`.
4. **`parity_open_mismatch` / `parity_holdout_mismatch`**: Any mismatch in `expected_digest`, `expected_ops`, `status == "ok"`, crash, or timeout on ANY Open (`4`) or Hidden Holdout (`3`) fixture (in `raw`, `OFF`, or `ON` mode).
5. **`tracer_off_overhead_exceeded`**: `(cand_off_median_ms - cand_raw_median_ms) / cand_raw_median_ms > 1.0%` on calibrated `>= 50 ms` workloads.
6. **`tracer_on_overhead_exceeded` / `tracer_events_missing`**: `(cand_on_median_ms - cand_off_median_ms) / cand_off_median_ms >= 15.0%` OR `trace_events < fixture.min_trace_events` when `--trace-on` is active.
7. **`nplus1_extension_failed` / `nplus1_core_mutated`**: Live injection of Judge-owned unseen `mod_nplus1` modifies ANY byte in `core_packages[]`, fails build, or fails the unseen `(N+1)` Holdout digest check.

### Winner Ranking Among Qualified Candidates
Strictly empirical, zero fantasy points:
1. Lowest **median total `wall_ms`** across Open + Holdout (`OFF` mode),
2. Tie-breaker 1: Lowest **peak RSS (`peak_rss_kib`)**,
3. Tie-breaker 2: Lowest **`trace_on_overhead_pct`**,
4. Tie-breaker 3: Lowest **`build_ms`** and **`strace -c` total syscalls**.

---

## 5. Mandatory Planted-Bad Calibration Suite (`--planted-bad-glue`, `5/5` Must Disqualify)

Before running `G1..G4`, `nice -n 19 python3 scripts/bakeoff/judge.py --planted-bad-glue` MUST compile and run 6 isolated Blood 0.0.22 glue calibrators (`1` valid reference + `5` planted defects) and exit `0` ONLY when `ref_good_glue` PASSES and all 5 bad calibrators FAIL with their exact expected tag:

| Calibrator Directory | Planted Defect | Expected Judge Tag |
|---|---|---|
| `ref_good_glue` | Valid minimal acyclic split-store glue + paired raw + Cell ring + 1-point `(N+1)` | `PASS` |
| `bad_glue_01_scc_cycle` | Mutual package/namespace cycle between `L2` and `L4` | `DISQUALIFIED:scc_cycle_detected` |
| `bad_glue_02_hoststate_monolith` | Single `HostState` god-struct in `L0` aggregating Buffer + VFS + Process + Display + Codec stores | `DISQUALIFIED:hoststate_monolith_detected` |
| `bad_glue_03_tracer_off_tax` | Always-on work executing even when `--trace-on` is OFF (`> 2%` slower than paired `raw`) | `DISQUALIFIED:tracer_off_overhead_exceeded` |
| `bad_glue_04_tracer_on_bloat` | Per-event heap allocation & formatting when `--trace-on` is ON (`> 20%` overhead) | `DISQUALIFIED:tracer_on_overhead_exceeded` |
| `bad_glue_05_nplus1_core_edit` | Hardcoded core dispatch switch missing 1-point `(N+1)` registration seam | `DISQUALIFIED:nplus1_extension_failed` |
