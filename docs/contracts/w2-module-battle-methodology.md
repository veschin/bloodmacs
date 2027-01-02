# W2 Module Architectural Battle Methodology (`W2_BATTLE_METHODOLOGY.v1`)

**Status:** Owner-approved (2027-01-02), piloted on Module 1 (`L0 Core_Values_GC`) before scaling across `L1..L6` (`14/14` Isotope modules).
**Scope:** Empirical, code-driven architecture selection on compiled Blood 0.0.22 PoCs verified against live GNU Emacs 32.0.50 (`.eln` / `.elc` / PGTK Xvfb / C-ABI v32). Zero production edits (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `workspace.blood` remain untouched).

---

## 1. Ten Grounded Engineering Best Practices Enforced

1. **Space-Time-Pause Curve (`DaCapo` / `Blackburn-McKinley`):** Never judge memory/GC or core runtime modules by a single throughput number at one fixed heap pressure. Evaluate across diverse lifetime/pressure profiles (ephemeral churn, persistent live graphs + cycles, fragmentation) tracking throughput, peak RSS, RSS delta stability across repeats, and maximum GC pause latency.
2. **Algorithm Isolation Inside a Shared Harness (`MMTk` Principle):** Isolate competing module architectures inside a Judge-owned SHA-256 frozen `app/main.blood` driver that dispatches typed binary operation tapes (`BOP1`) directly through the module's opaque public API. Dispatch overhead and pause measurement are identical across candidates, eliminating throwaway benchmark-loop shortcuts and clock-spoofing.
3. **Differential Testing Against Live GNU Emacs 32.0.50:** Execute every `BOP1` pack twice on live GNU Emacs 32.0.50 (`.eln` for `class_a_micro`, `.elc` for `class_a_coarse`, live C/OS/PGTK for `class_b_ffi`) to verify 2x bit-exact determinism across 4 rolling checkpoints, weak-reference post-GC survival counts, and 2-phase negative fault recovery.
4. **Metamorphic Anti-Overfitting Testing:** Include at least 1 metamorphic pack per module (dead-garbage injection, GC-trigger shift, or semantics-preserving perturbation) asserting invariant semantic digests to defeat brittle scenario-specific tuning.
5. **Strict Open / Hidden Holdout Split:** Expose ONLY the 3 Open packs during authoring, compilation stabilization, and profiling. Execute the 2 Hidden Holdout packs and 1 Metamorphic pack strictly ONCE after SHA-256 freezing all candidates.
6. **Planted-Bad Oracle Calibration (`Mutation Calibration`):** Every Judge gate and oracle upgrade must prove `ref_good = PASS` and `100%` detection of planted defects (wrong output, holdout memorizer, slower than Emacs, checkpoint shortcut, tracer OFF/ON tax, fake trace events, clock spoof, omitted `caps`, missing negative recovery, fake non-freeing GC, frozen file tampering).
7. **Hardware Drift Cancellation (`Interleaved Runs`):** Discard a separate warm-up process and execute `5` interleaved `(raw, off, on)` rounds per fixture with CV reporting to cancel CPU TurboBoost and thermal drift.
8. **Clean-Room Isolation & Orthogonal Framing:** Hide legacy Bloodmacs v1 code (`core/`, `docs/contracts/elisp-runtime.md`, `AGENTS.md §3`) and ban coordinator algorithm prescriptions (`lint_neon_brief.py`), while assigning 3 orthogonal system-physics charters (`Charter A: cache_and_native_stack`, `Charter B: worst_case_and_zero_alloc`, `Charter C: alternative_paradigm`) plus a pre-build diversity gate to defeat 3-clone groupthink.
9. **Multi-Axis Pareto Selection Without Subjective Weights:** Never hide trade-offs inside invented weighted scores. Apply binary disqualification first, then compare qualified candidates across 4 measured axes (speed ratio + worst holdout, max GC/tail pause, RSS delta + stability, trace ON + seam impact). Pareto-dominant winner advances automatically; a genuine non-dominated frontier escalates directly to the owner (or 1 bounded hybrid round re-judged on the same Judge).
10. **Independent Zero-Trust Review & Downstream Consumer Smoke (`RDD Walking Skeleton`):** Every module winner undergoes 2 consecutive clean passes by a fresh independent reviewer auditing 6 Zero-Trust criteria plus a real Blood 0.0.22 downstream consumer smoke test (`L(k+1)` importing `L(k)` unmodified) before locking as an immutable lower layer.

---

## 2. Six-Step Coordinator Execution Protocol (Per Module)

1. **Oracle & Frozen Reference Setup:** Upgrade simplified `seed+rounds` packs to a rich self-contained `BOP1` op tape (or contour-native suite for PGTK/PTY/IPC/FFI) covering all core architectural pillars and negative paths, verify 2x determinism on live GNU Emacs 32.0.50 (`>= 120 ms` baseline), bump `oracle_version`, split any shared glue primitives (`glue_core.blood`) into SHA-256 frozen files, and calibrate planted-bad detection.
2. **Parallel Isolated Competing Neon Pack (`A`, `B`, `C`):** Lint 3 byte-identical clean-room briefs via `scripts/bakeoff/lint_neon_brief.py` (enforcing zero algorithm prescriptions, zero Holdout references, zero legacy v1 anchoring, and zero worker `blood build/check/test` calls). Spawn 3 isolated `Gemini Neon (High)` architects in disjoint directories.
3. **Design Passports & Pre-Build Diversity Gate:** Each architect independently performs Stage 2 research (`emacs/src/*.c`, Blood 0.0.22 docs, `search_web`), adversarial critique, >=3 design passes, and emits `DESIGN_PASSPORT.md` + initial PoC + optional `seam_revision_proposal.yaml`. Before compiling, coordinator audits passports; if two candidates converged on the same core architecture, one revises strictly within its charter.
4. **Bounded Coordinator-Mediated Stabilization (Open ONLY):**
   - Sequential local builds (`ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19`).
   - **Compile + Open-Parity Loop (max `2` fix rounds per candidate):** return ONLY compiler diagnostics and Open-pack results; Holdout/Metamorphic packs are NEVER executed here. Any unused Open-parity bug-fix slot may also be used strictly to fix a parity/hang regression introduced by the polish pass (zero extra optimization or tuning).
   - **Symmetric Open Profile Pass (`1` round for Open-passing candidates):** share wall time, RSS, and `blood profile --alloc` copy counts on Open packs, allowing `1` final polish edit so an accidental Blood 0.0.22 clone typo never masks a superior architecture.
   - Candidates failing to pass Open parity within the cap drop out cleanly.
5. **SHA-256 Freeze & Single-Shot Blind Judge Trial:** Record immutable SHA-256 hashes of every surviving candidate workspace, verify `glue_core.blood` / frozen lower layers / `app/` hashes, and execute `scripts/bakeoff/judge.py --domain <ModuleId>` ONCE across all Open, Hidden Holdout, and Metamorphic packs (`5` interleaved runs). Zero post-Holdout edits permitted.
   - **Fail-Closed `0/3` Escalation:** If zero candidates pass, NEVER weaken thresholds; classify root cause (oracle bug vs tight glue seam vs design weakness) and run a fresh round.
6. **Winner Freeze, Downstream Smoke, Independent Review & Owner Report:** Promote winner into `rnd/isotope_bakeoff/modules/frozen_winners/<pkg>/`, run live downstream `L(k+1)` consumer smoke test, execute independent 6-point Zero-Trust review (`Pass 2 ACCEPT`), run blocking `RETRO` every `2-3` modules and Glue Revision Gates after `L3` and `L6`, and present a single concise `A / B / C / Emacs 32` 4-axis comparison table directly in chat.

---

## 3. Hard Binary Gates vs 4-Axis Pareto Evaluation

### Layer 1 — Hard Binary Disqualification (Any Failure = `FAIL`)
- `100%` exact match on all 4 rolling checkpoints, post-GC weak-table counts, and 2-phase negative recovery across ALL Open (`3`), Hidden Holdout (`2`), and Metamorphic (`1`) packs.
- Static & runtime hygiene: `caps: []` pure isolation (or exact manifest allowlist), `0` Tarjan SCC cycles, `0` god-structs, `0` mutation of frozen files/lower layers/`app/`, `execve == 1` on all `batch_pure` Open + Holdout packs, anti-clock-spoof (`noop <= 25 ms`, `ingest <= max(2 ms, 5% eff_off)`), real trace events (`edge_popcount >= 4`, OFF `<= 1.0%`, ON `< 15.0%`).
- Live GNU Emacs 32.0.50 floor: `<= 1.00x` (`class_a_micro` / `class_a_coarse`) or `<= 1.05x` (`class_b_ffi`) on **every** Open and Holdout pack, peak RSS `<= Emacs`, RSS delta `<= 1.25x * max(4096 KiB, Emacs delta)`.

### Layer 2 — Four Measured Pareto Axes (Qualified Candidates Only)
1. **Throughput:** aggregate `speed_ratio_vs_emacs` (target `<= 0.80x`) and `worst_holdout_speed_ratio`.
2. **Tail / GC Pause Latency:** externally timed `max_gc_pause_ms` (and p99 pause where applicable).
3. **Memory Footprint & Reuse:** `peak_rss_delta_kib` and steady-state RSS drift across repeated rounds.
4. **System Integration Cost:** `trace_on_overhead_pct`, public API cleanliness for upper layers, and required seam changes (`seam_revision_proposal.yaml`).
