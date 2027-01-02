# Isotope V5 — Cold-Start Handoff Dossier for Wave W2 (Per-Module Blood 0.0.22 Code Bake-Offs & Post-W2 Glue Revision Gate)

Read `AGENTS.md` (§0.0, §0.2, §4), `00_index.md`, and this dossier FIRST when starting Wave W2 from a clean session. Zero prior chat history is required.

---

## 1. Completed Wave W0 & Wave W1 Results (Single Source of Truth on Disk)

| Deliverable | Exact Path | Verified Metric / Outcome |
|---|---|---|
| **W0 Foundation Sign-Off** | `docs/arch/isotope/verdicts/W0_foundation_signoff.yaml` | `PASS` (`18/18` tasks): `14` acyclic modules (`L0..L6`, `38` edges, `0` orphans), `1,014/1,412` live C-prims, `303/305` Doom pkgs, `4/4` non-batch contours, `36` globally Open + `25` globally Hidden Holdout unique source records (`0` cross-module overlap) |
| **W1 Stage 4 Four-Way Glue Bake-Off** | `docs/arch/isotope/verdicts/W1_stage4_poc_selection.yaml` | `4` competing 14-module Neon Blood 0.0.22 PoCs (`G1..G4`, `5` runs each, Open + Holdout + live `(N+1)`): **`G3` (`g3_generic_mono_edge_ring`) sole qualified winner (`535.83 ms`, `-0.78%` OFF, `+11.69%` ON)**; `G2` (`528.41 ms`, `-2.40%` OFF) disqualified on ON (`+18.15% >= 15%`); `G1` (`558.96 ms`) disqualified on OFF (`+5.26% > 1%`); `G4` (`7,177.12 ms`, `13.39x` slower) disqualified on OFF (`+7.40%`) |
| **W1 Productionized Glue Winner Skeleton** | `rnd/isotope_bakeoff/glue/winner_skeleton/` | Lint-zero (`blood check` + `blood lint`: `ok: 0 lint findings`) 16-package Blood 0.0.22 Workspace (`14` core `caps: []` packages + `app` + `app_raw`), `<T: TraceSink>` monomorphized hot kernel (`NoopSink` OFF / 64 KiB edge bitmap + packed 8B boundary ring ON), `StepOutcome` upward re-entrant hook trampoline, root-driven GC `visit_roots`, 1-point `fn_registry` `(N+1)` seam |
| **W1 Final Locked Glue Verdict** | `docs/arch/isotope/verdicts/W1_glue_verdict.yaml` | `winner: winner_skeleton` (`PASS`): `538.51 ms` (`307.14 ms` Open + `231.37 ms` Holdout), `-1.642%` OFF vs paired `app_raw` (`312.27 ms`), `+12.177%` ON across `67.90M` (`67,897,200`) Open events, `27,352 KiB` RSS, `220` syscalls, `0` SCC cycles, `0` `HostState` violations, live `(N+1)` Holdout `op_id=9473` `PASS` with `28/28` core files frozen & `0` mutated |
| **W1 Calibrated Glue Judge & Fixtures** | `scripts/bakeoff/judge.py`, `scripts/bakeoff/glue_gates.py`, `scripts/bakeoff/extract_glue_fixtures.py`, `e2e_fixtures/glue_manifest.json` | `--planted-bad` **`5/5` PASS** + `--planted-bad-glue` **`5/5` PASS** (`ref_good_glue`: `85.79 ms` raw / `84.40 ms` off / `169.98 ms` total, `-1.630%` OFF, `+11.302%` ON; `bad_glue_05` verifies `nplus1_core_mutated`), `4` Open + `3` Globally Hidden Holdout glue fixtures (`0` overlap) |

---

## 2. Mandatory Owner Directives for Wave W2 Execution

1. **Per-Module Pack of Competing `Gemini Neon (High)` Agents (NON-NEGOTIABLE):**
   - For **EVERY single one of the 14 modules separately**, allocate a dedicated pack of competing **`Gemini Neon (High)`** agents (2–3 competing architects per module) to perform independent SOTA design and competing Blood 0.0.22 PoC authoring on top of `rnd/isotope_bakeoff/glue/winner_skeleton/`.
   - **Strict Isolation & Host Discipline:**
     - Each Neon authors ONLY inside its own 100% disjoint directory (`rnd/isotope_bakeoff/modules/<module_id>/<cand_id>/`).
     - Competing Neons NEVER read `e2e_fixtures/holdout/` (Open fixtures only) and NEVER run `blood build`, `blood check`, or `blood test`.
     - Only the coordinator executes sequential builds, `blood lint`, and `scripts/bakeoff/judge.py` (`ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19`).
2. **Mandatory Post-W2 Glue Revision Gate (`W2 -> W3` Boundary — NON-NEGOTIABLE):**
   - After all 14 module winners are empirically selected in Wave W2, execute an explicit **Glue Revision Gate** BEFORE locking Wave W3 vertical slice!
   - Specifically review whether real W2 winning data layouts require refining `winner_skeleton/`'s boundaries — e.g.:
     - Zero-copy two-segment `GapSliceView` across `Buffer_Text_Markers <-> TextProps_Overlays <-> Search_Syntax <-> Display_Core`,
     - Generational/nursery GC write-barrier hooks across `Core_Values_GC`,
     - Adopting `G2`'s `service_layer` (`bundle ExtStack`, measured `1.23 ms` vs `2.29 ms` `fn_registry` on `(N+1)` dispatch) alongside `G3`'s `<T: TraceSink>` hybrid tracer if W2 modules benefit from it.
3. **Full 8-Stage Lifecycle Per Wave / Module Cluster (`AGENTS.md §0.0`):**
   - Every module battle runs: Analytics -> Research + Blocking 5-Point Adversarial Critique -> >=3-Pass Design -> Competing Neon Blood 0.0.22 PoCs -> Sequential Judge Empirical Selection on Open + Globally Hidden Holdout -> Implementation/Integration into Skeleton -> 2-Pass Independent Adversarial Review (blocking `RETRO` every 2–3 modules) -> Acceptance.

---

## 3. Exact 14-Module Battle Roster (1:1 From `module_ownership_map.yaml`)

Keep all **14 modules** (confirmed by Owner in Wave W1: `FFI_DynamicModules` stays distinct from `NativeCodecs_Data` due to bidirectional `emacs_env` v32 GC rooting & non-local exit semantics):

| Order | Layer | Module ID | DEFUNs | Open / Holdout Fixtures | Key W2 Focus / Oracle Note |
|---:|---|---|---:|---:|---|
| 1 | L0 | `Core_Values_GC` | 264 | 29 / 17 | 8B tagged `Value`, 98.2% ephemeral cons death (`68M` conses), 23B SSO raw bytes, nursery/compacting GC |
| 2 | L2 | `Buffer_Text_Markers` | 105 | 28 / 21 | Gap buffer (`GapSliceView`) vs rope/piece-table, markers, narrowing, undo, 200-edit bursts (`405x` v1 cliff) |
| 3 | L3 | `TextProps_Overlays` | 41 | 24 / 17 | Interval trees / B-trees / flat sorted runs (`702k` `Regex<->TextProps` co-occurrence) |
| 4 | L3 | `Search_Syntax` | 49 | 27 / 18 | `parse-partial-sexp` cache (`68.7k` burst), SIMD regex/syntax scan (`518k` `Regex<->Syntax`) |
| 5 | L4 | `ElispVM_Eval` | 84 | 30 / 20 | Bytecode VM dispatch, inline `specpdl`/unwind, closures, zero-copy reader/printer |
| 6 | L1 | `Coding_Mule` | 135 | 4 / 8 | Raw non-UTF-8 byte tags (`0x3FFF80..0x3FFFFF`), char-tables, BiDi, SIMD transcoding |
| 7 | L2 | `VFS_Files` | 71 | 28 / 18 | Epoch VFS/stat cache attacking `5.96M` `openat` (`87.8%` of `6.78M` syscalls!), `file-name-handler-alist` |
| 8 | L4 | `Runtime_EventLoop` | 112 | 16 / 11 | `std.sys.Poll` + `TimerHeap` + linear `Waker` (`0` idle wakeups), PTY/subprocess, cooperative threads |
| 9 | L5 | `Input_CmdLoop` | 111 | 20 / 16 | Keymap trie/lookup, `recursive-edit`, `C-g` quit-flag, minibuffer recursion, keyboard macros |
| 10 | L5 | `Observability_Dump` | 68 | 26 / 19 | `.bdmp` zero-copy snapshot/restore, profiler sampling, native-comp metadata, hook registry |
| 11 | L5 | `Display_Core` | 230 | 8 / 4 | Viewport-only `O(viewport)` glyph matrix redisplay (500k+ long lines), scroll cost, TUI cursor motion |
| 12 | L6 | `GUI_PGTK_Fonts` | 120 | 24 / 17 | `45` headless face/font DEFUNs live now; `86` PGTK-only DEFUNs tagged **`ORACLE_BLOCKED_NEEDS_PGTK_32_0_50`** (build dedicated pinned read-only 32.0.50 PGTK oracle from `emacs/` before live GUI battles; NEVER use system Emacs 31.1!) |
| 13 | L6 | `NativeCodecs_Data` | 134 | 14 / 13 | Leaf SIMD JSON/XML/SQLite/Zlib/Tree-Sitter/TLS/Images/D-Bus |
| 14 | L6 | `FFI_DynamicModules` | 1 | 3 / 2 | Bidirectional `emacs-module.h` v32 `emacs_env` trampoline, global/local GC handles, non-local exit crossing |

---

## 4. Verified Blood 0.0.22 Engineering Laws Carried From Wave W1
1. **Register-Frame Isolation (`@inline(never)`):** Isolate `--trace-on`, `--trace-off`, and `--raw` top-level hot runners with `@inline(never)`; inlining both ON and OFF loops into `main` spills registers and creates `+2.5%..+3.9%` phantom OFF overhead.
2. **Tracer Strategy:** Runtime `bool` guards fail `<= 1%` OFF (`+5.26%` in `G1`); compile-time `<T: TraceSink>` (`winner_skeleton`: `-1.64%` OFF, `+12.18%` ON via 64 KiB edge bitmap + packed 8B boundary ring) is the proven baseline.
3. **No Message Bus Inside `L0..L4` Tight Kernel:** Full command-ring bus (`G4`) measured **`13.39x` slower** (`7,177 ms` vs `535.8 ms`); reserve async queues strictly for loose/OS boundaries.
4. **Upward Re-Entrant Hooks Without Cycles:** Lower layers (`L0..L3`) use two-phase `@derive(Copy)` `StepOutcome` yields (`Done | YieldHook | SignalErr`) — NEVER `Shared<Mutex<Store>>` layers (deadlocks on re-entrant `after-change-functions`, no `RefCell` in Blood 0.0.22).

## 5. Pre-Flight Verification Commands Before Starting Wave W2
```sh
TODO="python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs"
$TODO validate && $TODO audit-links && $TODO next
python3 scripts/e2e_xray/audit_module_completeness.py --strict --planted-pd
python3 scripts/bakeoff/extract_fixtures.py --verify-all-modules
python3 scripts/bakeoff/extract_glue_fixtures.py --verify
nice -n 19 python3 scripts/bakeoff/judge.py --planted-bad
nice -n 19 python3 scripts/bakeoff/judge.py --planted-bad-glue
```
