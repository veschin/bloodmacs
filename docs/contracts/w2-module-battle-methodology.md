# W2 Module Architectural Battle Methodology (`W2_BATTLE_METHODOLOGY.v2` — FROZEN)

**Status:** **FROZEN** (2027-01-02) after Pilot L0 (`Core_Values_GC`, `G53`) passed independent Stage 7 Zero-Trust review (`VERDICT: ACCEPT`, `cand_a_cache_native` unanimous 4-axis Pareto winner at `0.0304x` GNU Emacs 32.0.50 `.eln`, `32.9x` faster, `max_gc_pause=0.106 ms`, `peak_rss=8,052 KiB`, `off=+0.04%`, `on=+12.76%`).
**Scope:** Empirical, code-driven architecture selection across ALL `14/14` Isotope modules (`L0..L6`) on compiled Blood 0.0.22 PoCs verified against live GNU Emacs 32.0.50 (`.eln` / `.elc` / PGTK Xvfb / compiled `.so` C-ABI v32). Zero production edits (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `workspace.blood` remain untouched).

---

## 1. Ten Grounded Engineering Best Practices Enforced

1. **Space-Time-Pause Curve (`DaCapo` / `Blackburn-McKinley`):** Never judge a module by a single throughput number at one heap/data profile. Evaluate across diverse workload regimes (churn, surviving live graphs/state, fragmentation/boundary stress) tracking throughput, true child RSS (`scripts/bakeoff/rusage_exec.c`), RSS delta stability across repeats, and maximum pause / tail latency.
2. **Algorithm Isolation Inside a Shared Harness (`MMTk` Principle):** Isolate competing module architectures inside a Judge-owned SHA-256 frozen `app/main.blood` driver dispatching typed binary operation tapes (`BOP1`) or contour-native scenes strictly through the module's opaque public API. Dispatch overhead and pause measurement are identical across candidates, eliminating throwaway benchmark-loop shortcuts and clock-spoofing.
3. **Differential Testing Against Live GNU Emacs 32.0.50:** Execute every pack twice on live GNU Emacs 32.0.50 (`.eln` for `class_a_micro`, `.elc` for `class_a_coarse`, live C/OS/PGTK for `class_b_ffi`) to verify 2x bit-exact determinism across 4 rolling checkpoints, domain invariants (e.g., weak-reference post-GC counts, raw `0x80..0xFF` preservation, C-ABI finalizers), and 2-phase negative fault recovery.
4. **Metamorphic Anti-Overfitting Testing:** Include at least 1 metamorphic pack per module (semantics-preserving perturbation, dead-garbage injection, or trigger shift) asserting invariant digests to defeat brittle fixture-specific tuning.
5. **Strict Open / Hidden Holdout Split:** Expose ONLY the 3 Open packs during authoring, compilation stabilization, and profiling. Execute the 2 Hidden Holdout packs and 1 Metamorphic pack strictly ONCE after SHA-256 freezing all candidates.
6. **Planted-Bad Oracle Calibration (`Mutation Calibration`):** Every Judge gate and oracle upgrade must prove `ref_good = PASS` and `100%` detection of planted defects (`13/13` module incl. bare `ffi: Ffi {` smuggling + `5/5` glue + `9/9` clean-room brief linter).
7. **Hardware Drift Cancellation (`Interleaved Runs` & `--lto thin`):** Discard a separate warm-up process, compile with `--opt 3 --lto thin` for zero-cost cross-package `NoopSink` monomorphization, measure true child RSS via `scripts/bakeoff/rusage_exec.c` (~2 MiB POSIX `wait4` wrapper preventing CPython `fork()` RSS inheritance), and execute `5` interleaved `(raw, off, on)` rounds + interleaved `--noop-probe` pairs per fixture.
8. **Clean-Room Isolation & Orthogonal Framing:** Hide legacy Bloodmacs v1 code (`core/`, `libs/`, `abi/`, `os/`, `editor/`, `ui/`, `text/`, `docs/contracts/elisp-runtime.md`, `AGENTS.md §3`) and ban coordinator algorithm prescriptions (`lint_neon_brief.py`), while assigning 3 orthogonal system-physics charters (`Charter A: cache_and_native_stack`, `Charter B: worst_case_and_zero_alloc`, `Charter C: alternative_paradigm`) plus a pre-build diversity gate to defeat 3-clone groupthink.
9. **Multi-Axis Pareto Selection With Measurement-Noise Bands:** Never hide trade-offs inside invented weighted scores. Apply binary disqualification first, then evaluate qualified candidates across 4 measured axes with explicit noise bands (`speed_ratio` + `worst_holdout` `2%` relative band, `max_gc_pause_ms` `2%` or `0.01 ms` band, `peak_rss_delta_kib` `256 KiB` band, clamped `max(0.0, trace_on_overhead_pct)` `0.5 pp` band — with mechanical Axis-4 dominance when candidate A beats/matches B on Axes 1–3 AND A's effective traced-ON latency `speed_a * (1 + on_a/100)` is strictly faster than B's by `> 2%` while clearing `< 15%` ON budget). A single Pareto-dominant winner advances automatically (`judge.py --require-winner` fails closed if `pareto_tradeoff_escalation: true`); a genuine non-dominated frontier escalates directly to the owner (or 1 bounded hybrid round re-judged on the same Judge).
10. **Independent Zero-Trust Review & Downstream Consumer Smoke (`RDD Walking Skeleton`):** Every batch of module winners undergoes 2 consecutive clean passes by a fresh independent reviewer auditing 6 Zero-Trust criteria plus real Blood 0.0.22 downstream consumer smoke tests (`L(k+1)` importing frozen `L(k)` unmodified) before unlocking dependent batches.

---

## 2. Topological Parallel Batch Execution Protocol (`L1..L6` Scale)

Modules whose upstream `depends_on` packages (per `docs/arch/isotope/module_ownership_map.yaml`) are all frozen in `rnd/isotope_bakeoff/modules/frozen_winners/` execute in **parallel topological batches** (`2-3` modules concurrently = `6-9` isolated `Gemini Neon (High)` architects authoring simultaneously across disjoint directories). All local compilations, profiling, and Judge evaluations remain strictly sequential, single-threaded, and lowest priority (`ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19`).

| Batch | Parallel Modules | Upstream Frozen Deps | Closing Blocking Gate |
|---:|---|---|---|
| **Pilot** | `L0 Core_Values_GC` (**DONE**, `G53`) | none | `G53` (`cand_a_cache_native` frozen) |
| **Batch 1** | `L1 Coding_Mule` \|\| `L6 NativeCodecs_Data` \|\| `L6 FFI_DynamicModules` | `L0` | `RETRO-W2-B1` (`G58`) |
| **Batch 2** | `L2 Buffer_Text_Markers` \|\| `L2 VFS_Files` | `L0, L1` | `RETRO-W2-B2` (`G61`) |
| **Batch 3** | `L3 TextProps_Overlays` \|\| `L4 Runtime_EventLoop` | `L0, L1, L2` | `RETRO-W2-B3` (`G64`) |
| **Batch 4** | `L3 Search_Syntax` | `L0..L3-TextProps` | **Mid-Wave `L0..L3` Glue Revision Gate** (`G66`) |
| **Batch 5** | `L4 ElispVM_Eval` \|\| `L5 Display_Core` | `L0..L3` + revised glue | `RETRO-W2-B5` (`G69`) |
| **Batch 6** | `L5 Input_CmdLoop` \|\| `L5 Observability_Dump` \|\| `L6 GUI_PGTK_Fonts` | `L0..L5` | **Post-W2 Final `L0..L6` Glue Revision Gate** (`G73`) -> `WAVE-EXIT W2` (`G10`) |

---

## 3. Six-Step Coordinator Execution Loop (Per Batch / Module)

1. **Pre-Batch Oracle & Frozen Reference Setup:** Upgrade every module in the upcoming batch from simplified `seed+rounds` packs to a rich self-contained `BOP1` v2 op tape (or live PGTK Xvfb / `.so` C-ABI contour) covering all core architectural pillars and 2-phase negative recovery, verify 2x determinism on live GNU Emacs 32.0.50, bump `oracle_version`, build a Judge-owned `_reference/` workspace containing immutable frozen lower-layer packages + SHA-256 frozen `app/main.blood` + opaque `API_CONTRACT.txt`, and verify `extract_module_packs.py --verify-all`.
2. **Parallel Isolated Competing Neon Packs (`3` per module = `6-9` concurrent Neons per batch):** Lint every clean-room brief via `scripts/bakeoff/lint_neon_brief.py` (enforcing zero algorithm prescriptions, zero Holdout references, zero legacy v1 anchoring, and zero worker `blood build/check/test` calls). Spawn isolated `Gemini Neon (High)` architects (`isotope-module-architect`) in disjoint directories (`rnd/isotope_bakeoff/modules/<ModuleId>/<cand_id>/`).
3. **Design Passports & Pre-Build Diversity Gate:** Each architect independently performs Stage 2 research (`emacs/src/*.c`, Blood 0.0.22 docs, `search_web`), adversarial critique, >=3 design passes, and emits `DESIGN_PASSPORT.md` + initial PoC + optional `seam_revision_proposal.yaml`. Coordinator audits passports per module before compiling; if two candidates converged on the same core architecture, one revises strictly within its charter.
4. **Bounded Coordinator-Mediated Stabilization (Open ONLY, Strictly Sequential Builds):**
   - **Compile + Open-Parity Loop (max `2` fix rounds per candidate):** return ONLY compiler diagnostics and Open-pack results; Holdout/Metamorphic packs are NEVER executed here. Any unused bug-fix slot may also be used strictly to fix a parity/hang regression introduced by the polish pass (zero extra tuning).
   - **Symmetric Open Profile Pass (`1` round for Open-passing candidates):** share wall time, true child RSS, and `blood profile --alloc` copy counts on Open packs, allowing `1` final polish edit so an accidental Blood 0.0.22 clone typo never masks a superior architecture.
   - Candidates failing to pass Open parity within the cap drop out cleanly.
5. **SHA-256 Freeze & Single-Shot Blind Judge Trial:** Record immutable SHA-256 hashes of every surviving candidate workspace, verify frozen lower-layer packages + `app/` hashes (+ `package.blood` for pure packages; FFI packages are validated via positive `caps`/dep/FFI allowlist so architects may link chosen C libraries/symbols), and execute `scripts/bakeoff/judge.py --domain <ModuleId>` ONCE across all Open, Hidden Holdout, and Metamorphic packs (`5` interleaved runs). Zero post-Holdout edits permitted.
   - **Fail-Closed `0/3` Escalation:** If zero candidates pass, NEVER weaken thresholds; classify root cause (oracle bug vs tight glue seam vs design weakness) and run a fresh round.
6. **Winner Freeze, Downstream Smoke, Independent Batch Stage 7 Review & Milestone Report:** Promote each batch winner into `rnd/isotope_bakeoff/modules/frozen_winners/<pkg>/` with `FROZEN_MANIFEST.json`, run downstream consumer smoke checks, execute fresh-Neon independent 6-point Zero-Trust review (`Pass 2 ACCEPT`) at the closing `RETRO` gate, update `AGENTS.md §0.2` for any caught failure class, run Glue Revision Gates at `L3` (`G66`) and `L6` (`G73`), commit/push, and deliver a concise 1-screen milestone table in chat.

---

## 4. Hard Binary Gates vs 4-Axis Pareto Evaluation

### Layer 1 — Hard Binary Disqualification (Any Failure = `FAIL`)
- `100%` exact match on all 4 rolling checkpoints, domain invariants, and 2-phase negative recovery across ALL Open (`3`), Hidden Holdout (`2`), and Metamorphic (`1`) packs.
- Static & runtime hygiene: `caps: []` pure isolation (or exact manifest `allow_caps_packages` + `allow_ffi_packages` allowlist), `0` Tarjan SCC cycles, `0` god-structs, `0` mutation of frozen lower-layer packages / `app/` / frozen glue files, `execve == 1` on all `batch_pure` Open + Holdout packs, anti-clock-spoof (`noop <= 25 ms`, `ingest <= max(2 ms, 5% eff_off)`), real trace events (`edge_popcount >= 4`, OFF `<= 1.0%`, ON `< 15.0%`).
- Live GNU Emacs 32.0.50 floor: `<= 1.00x` (`class_a_micro` / `class_a_coarse`) or `<= 1.05x` (`class_b_ffi`) on **every** Open and Holdout pack, true child peak RSS `<= Emacs`, RSS delta `<= 1.25x * max(4096 KiB, Emacs delta)`.

### Layer 2 — Four Measured Pareto Axes (Qualified Candidates Only)
1. **Throughput:** aggregate `speed_ratio_vs_emacs` (target `<= 0.80x`) and `worst_holdout_speed_ratio` (`2%` relative tie band).
2. **Tail / GC Pause Latency:** externally timed `max_gc_pause_ms` (`2%` or `0.01 ms` [10 us] tie band).
3. **Memory Footprint & Reuse:** true child `peak_rss_delta_kib` (`256 KiB` tie band) and steady-state RSS drift across repeated rounds.
4. **System Integration Cost:** clamped `max(0.0, trace_on_overhead_pct)` (`0.5 pp` tie band; or strictly lower effective traced-ON latency by `> 2%` within `< 15%` budget), public API cleanliness for upper layers, and required seam changes (`seam_revision_proposal.yaml`).
