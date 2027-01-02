# Isotope V5 — Cold-Start Handoff Dossier for Wave W2 (Per-Module Blood 0.0.22 Code Bake-Offs & Glue Revision Gates)

Read `AGENTS.md` (§0.0, §0.2, §4), `00_index.md`, `docs/contracts/neon-pack-brief.md`, and this dossier FIRST when starting Wave W2 module battles from a clean session. Zero prior chat history is required.

---

## 1. Completed Wave W0, Wave W1 & Wave W2-P0 (Executable Oracle & Judge) Results

| Deliverable | Exact Path | Verified Metric / Outcome |
|---|---|---|
| **W0 Foundation Sign-Off** | `docs/arch/isotope/verdicts/W0_foundation_signoff.yaml` | `PASS`: `14` acyclic modules (`L0..L6`, `38` edges, `0` orphans), `1,525` DEFUNs (`1,410` headless + `2` GC watchers + `85` PGTK + `1` X11/Android `textconv.c` + `29` other), `36` globally Open + `25` globally Hidden Holdout W0 sources locked in `e2e_fixtures/global_split_lock.json` |
| **W1 Locked System Glue Skeleton** | `docs/arch/isotope/verdicts/W1_glue_verdict.yaml`, `rnd/isotope_bakeoff/glue/winner_skeleton/` | `winner_skeleton` (`G3`): `538.51 ms`, `-1.642%` OFF vs paired `app_raw`, `+12.177%` ON across `67.90M` Open events, `27,352 KiB` RSS, `0` SCC cycles, `0` `HostState`, live 1-point `(N+1)` `PASS` with `28/28` core files frozen & `0` mutated, `0` lint findings |
| **W2-P0 Executable Oracle Selection** | `docs/arch/isotope/verdicts/W2_p0_stage4_poc_selection.yaml` | 3-way empirical bake-off (`O1..O3`) on real Emacs 32 corpora (`xdisp.c`, `subr.el`, `seq.el`, `0x80..0xFF`): **`O2_typed_bop1_eln_dual_driver`** won (`8/8` Stage 4 PoC caught, `0.134 ms` / `0.107%` ingest = `16.5x` faster than `O1`, lowest `0.597%` CV; `O3` disqualified on `+1.80%` external-clock jitter false-FAIL on honest `ref_good`) |
| **W2-P0 Hardened Module Judge (`13/13`)** | `scripts/bakeoff/module_gates.py`, `scripts/bakeoff/judge.py`, `scripts/bakeoff/glue_gates.py`, `e2e_fixtures/judge_module_calibration.json` | `--planted-bad-module` **`13/13` PASS** (`ref_good_module` `PASS` at `242.44 ms` vs `325.88 ms` Emacs 32 `.eln` = **`0.744x`**, `ref_good_l0_core` `PASS` at `0.054x`; covers `0-SCC`, multi-domain `HostState`, comment/string-stripped `caps:[]`, `allow_caps_packages` smuggling, bare `ffi: Ffi {` smuggling `bad_mod_13`, non-target + `app/` SHA-256 freeze, `P1-D3` ingest & `--noop-probe` caps, dual RSS+delta via `rusage_exec`, `execve==1` on all `batch_pure` packs, ON bloat `bad_mod_09`, fake events `bad_mod_10`, L0 fake-GC `bad_mod_11`, `glue_core` tamper `bad_mod_12`), `--planted-bad-glue` **`5/5` PASS**, `--planted-bad` **`5/5` PASS** |
| **W2-P0 Isolated PGTK 32.0.50 Oracle** | `artifacts/oracle/install-pgtk/bin/emacs`, `scripts/e2e_xray/run_pgtk_xvfb_suite.py`, `e2e_xray_out/nonbatch_pgtk_suite.json` | Out-of-tree `--with-pgtk --without-compress-install --with-native-compilation=no` under fail-closed sanitized Xvfb: `ws=pgtk`, **`84/84` default PGTK DEFUNs live** (`84/85` with opt-in `Simagemagick_types`, `textconv.c` reclassified to `alt_backend_x11_android`), **`6/6` distinct 2x bit-exact offscreen Cairo PNG & SVG profiles** (`3` Open + `2` Holdout + `1` Metamorphic, distinct Open vs Holdout negative fault recovery, real `os.wait4` RSS `~129 MiB`, `noop_rss=119,916 KiB`), `1,304` font families, zero owner desktop impact |
| **W2-P0 14-Module Executable Packs** | `e2e_fixtures/module_manifest.json`, `e2e_fixtures/global_split_lock.json`, `scripts/bakeoff/extract_module_packs.py`, `e2e_xray_out/nonbatch_w2_negatives.json` | **`14/14` modules verified** (`oracle_version=2.4.0`, `84` real 2x-deterministic Emacs 32.0.50 packs: `3` Open + `2` Holdout + `1` Metamorphic per module; `Core_Values_GC`, `Coding_Mule`, `Buffer_Text_Markers`, `VFS_Files`, `NativeCodecs_Data`, and `FFI_DynamicModules` on rich `BOP1` v2 op tapes with live Emacs 32 metamorphic invariance, `GUI_PGTK_Fonts` on `6/6` Xvfb scenes; `0` duplicate checkpoints, `0` cross-module overlap, `0` W0 split lock drift) |
| **W2-M01 Pilot `L0 Core_Values_GC` CLOSED (G53)** | `docs/contracts/w2-module-battle-methodology.md`, `docs/arch/isotope/verdicts/W2_m01_pilot_signoff.yaml`, `rnd/isotope_bakeoff/modules/frozen_winners/pkg_l0_core/` | **UNANIMOUS 4-AXIS PARETO WINNER: `cand_a_cache_native`** (`113.42 ms` = `0.0304x` vs GNU Emacs 32 `.eln` `3,732.98 ms`, worst Holdout `0.0309x`, `gc_max=0.106 ms`, `peak_rss=8,052 KiB` / `delta=5,768 KiB` via `scripts/bakeoff/rusage_exec.c`, `off=+0.04%`, `on=+12.76%`, `cv=0.756%`). Live `L1` consumer smoke PASS, Independent Stage 7 Pass 2 `VERDICT: ACCEPT` |
| **W2 Batch 1 (`M02`, `M13`, `M14`) WON & FROZEN (`G55..G57`)** | `docs/arch/isotope/verdicts/W2_m02_*`, `W2_m13_*`, `W2_m14_*`, `rnd/isotope_bakeoff/modules/frozen_winners/pkg_{l1_coding,l6_codecs,l6_ffi}/` | **3/3 UNANIMOUS 4-AXIS PARETO WINNERS (`escalation=False`, `3/3` qualified per module):** `L1 Coding_Mule` -> **`cand_a_cache_native`** (`108.09 ms`, `0.041x`, `616 KiB` delta); `L6 NativeCodecs_Data` -> **`cand_c_alt_paradigm`** (`307.17 ms`, `0.202x`, `2,776 KiB` delta, Diversity Gate pivot); `L6 FFI_DynamicModules` -> **`cand_b_low_pause_zero_alloc`** (`112.07 ms`, `0.032x`, `588 KiB` delta). All 3 consumer smokes `ok:true` |
| **Unbiased Neon Pack Brief Contract** | `docs/contracts/neon-pack-brief.md`, `scripts/bakeoff/lint_neon_brief.py` | `NEON_PACK_BRIEF_CONTRACT.v1` + calibrated anti-bias/anti-leakage/clean-room linter (`--planted-bad` **`9/9` PASS**) guaranteeing primary-source Blood 0.0.22 + `emacs/src/*.c` access, zero algorithm prescription, zero legacy v1 anchoring, zero Holdout leaks, full `blood build/check/test` worker ban, 3 orthogonal charters, and read-only `seam_revision_proposal.yaml` channel |

---

## 2. Mandatory Owner Directives & Layered Topological Pipeline (`L0 -> L6`)

1. **Per-Module Pack of Competing `Gemini Neon (High)` Agents (`NEON_PACK_BRIEF_CONTRACT.v1`):**
   - For **EVERY single one of the 14 modules separately**, spawn `3` competing `Gemini Neon (High)` architects (`Charter A: cache_and_native_stack`, `Charter B: worst_case_and_zero_alloc`, `Charter C: alternative_paradigm`) over byte-identical Open packs (`e2e_fixtures/open/module_packs/<module_id>/`).
   - Every brief MUST pass `python3 scripts/bakeoff/lint_neon_brief.py <brief.md>` before spawning Neons.
   - Strict Isolation: each Neon writes ONLY inside `rnd/isotope_bakeoff/modules/<module_id>/<cand_id>/`, NEVER reads `e2e_fixtures/holdout/`, and NEVER runs `blood build`, `blood check`, or `blood test`. Only the coordinator runs sequential builds and `scripts/bakeoff/judge.py --domain <module_id> --reference-dir <ref_ws>` (defaulting to `5` interleaved `(raw, off, on)` runs per fixture).
2. **Strict Topological Parallel Batches (`W2_BATTLE_METHODOLOGY.v2` FROZEN) + Two Glue Revision Gates:**
   - Independent modules whose upstream `depends_on` packages (per `module_ownership_map.yaml`) are all frozen execute in parallel batches (`6-9` concurrent isolated Neon architects; strictly sequential coordinator builds/judging):
     - **Pilot (`L0`, DONE at `G53`):** `Core_Values_GC` (`cand_a_cache_native` frozen)
     - **Batch 1 (`55 || 56 || 57` -> `58 RETRO-W2-B1`):** `L1 Coding_Mule` || `L6 NativeCodecs_Data` || `L6 FFI_DynamicModules` (all depend only on frozen `L0`)
     - **Batch 2 (`59 || 60` -> `61 RETRO-W2-B2`):** `L2 Buffer_Text_Markers` || `L2 VFS_Files` (depend on frozen `L0, L1`)
     - **Batch 3 (`62 || 63` -> `64 RETRO-W2-B3`):** `L3 TextProps_Overlays` || `L4 Runtime_EventLoop` (depend on frozen `L0..L2`)
     - **Batch 4 (`65` -> `66 MID-WAVE L0..L3 GLUE REVISION GATE`):** `L3 Search_Syntax` + Mid-Wave Glue Revision Gate reviewing all `seam_revision_proposal.yaml` and verifying `L0..L3` glue seams before `L4/L5`
     - **Batch 5 (`67 || 68` -> `69 RETRO-W2-B5`):** `L4 ElispVM_Eval` || `L5 Display_Core`
     - **Batch 6 (`70 || 71 || 72` -> `73 POST-W2 FINAL L0..L6 GLUE REVISION GATE` -> `10 WAVE-EXIT W2`):** `L5 Input_CmdLoop` || `L5 Observability_Dump` || `L6 GUI_PGTK_Fonts` -> final `winner_skeleton/` alignment against all `14/14` won module layouts -> `W2_all_modules_verdict.yaml` -> unlocks `W3`.
3. **3-Class Apples-to-Apples Emacs 32.0.50 Performance Floors (`META-W2-04`):**
   - `class_a_micro` (`L0`, `L1`, `L2-Buffer`, `L3`): hard DQ `> 1.00x` vs live GNU Emacs 32.0.50 `.eln` (target `<= 0.80x`).
   - `class_a_coarse` (`L4-Eval`, `L5`): hard DQ `> 1.00x` vs live GNU Emacs 32.0.50 `.elc` (target `<= 0.80x`).
   - `class_b_ffi` (`L2-VFS`, `L4-Runtime`, `L6`): hard DQ `> 1.05x` on C-library/OS-bound calls PLUS `<= 1.00x` on FFI marshaling/cache bursts.

---

## 3. Exact 14-Module Topological Battle Roster (`module_ownership_map.yaml` + `module_manifest.json`)

| Batch | Layer | Module ID | DEFUNs | Speed Class | Contour | Packs (O/H/M) | Standalone Negatives (O/H) | Min Emacs Floor, ms | Status |
|---:|---|---|---:|---|---|---|---|---:|---|
| Pilot | L0 | `Core_Values_GC` | 264 | `class_a_micro` | `batch_pure` | `3 / 2 / 1` | `3 / 2` | 606.72 | **FROZEN (`cand_a`)** |
| B1 | L1 | `Coding_Mule` | 135 | `class_a_micro` | `batch_pure` | `3 / 2 / 1` | `1 / 2` | 526.87 | **FROZEN (`cand_a`)** |
| B2 | L2 | `Buffer_Text_Markers` | 105 | `class_a_micro` | `batch_pure` | `3 / 2 / 1` | `1 / 3` | 309.81 | Ready (`BOP1` v2) |
| B2 | L2 | `VFS_Files` | 71 | `class_b_ffi` | `proc_ipc_eventloop` | `3 / 2 / 1` | `2 / 1` | 446.51 | Ready (`BOP1` v2) |
| B3 | L3 | `TextProps_Overlays` | 41 | `class_a_micro` | `batch_pure` | `3 / 2 / 1` | `1 / 1` | 166.17 | Pending B3 |
| B4 | L3 | `Search_Syntax` | 49 | `class_a_micro` | `batch_pure` | `3 / 2 / 1` | `1 / 2` | 128.17 | Pending B4 |
| B5 | L4 | `ElispVM_Eval` | 84 | `class_a_coarse` | `batch_pure` | `3 / 2 / 1` | `5 / 3` | 131.00 | Pending B5 |
| B3 | L4 | `Runtime_EventLoop` | 112 | `class_b_ffi` | `proc_ipc_eventloop` | `3 / 2 / 1` | `2 / 1` | 135.08 | Pending B3 |
| B6 | L5 | `Input_CmdLoop` | 111 | `class_a_coarse` | `pty_interactive` | `3 / 2 / 1` | `2 / 1` | 131.90 | Pending B6 |
| B6 | L5 | `Observability_Dump` | 68 | `class_a_coarse` | `batch_pure` | `3 / 2 / 1` | `1 / 2` | 121.99 | Pending B6 |
| B5 | L5 | `Display_Core` | 230 | `class_a_coarse` | `pty_interactive` | `3 / 2 / 1` | `2 / 2` (`7/7` PGTK) | 128.07 | Pending B5 |
| B6 | L6 | `GUI_PGTK_Fonts` | 120 | `class_b_ffi` | `pgtk_xvfb` | `3 / 2 / 1` | `1 / 1` (`67/67` PGTK, `6/6` distinct) | 3180.81 | Pending B6 (`Xvfb`) |
| B1 | L6 | `NativeCodecs_Data` | 134 | `class_b_ffi` | `batch_pure` | `3 / 2 / 1` | `2 / 2` (`10/11` PGTK) | 300.50 | **FROZEN (`cand_c`)** |
| B1 | L6 | `FFI_DynamicModules` | 1 | `class_b_ffi` | `batch_pure` | `3 / 2 / 1` | `1 / 1` (live `.so` v32) | 702.13 | **FROZEN (`cand_b`)** |

---

## 4. Exact Cold-Start Runbook & Pack-Format Status

### Known Pack-Format Status (`4/14` Won & Frozen, `2/14` Batch 2 Ready, `8/14` Downstream Remaining)
- **Won & Frozen (`4/14` — rich `BOP1` v2 tapes):** `L0 Core_Values_GC` (`cand_a`), `L1 Coding_Mule` (`cand_a`), `L6 NativeCodecs_Data` (`cand_c`), `L6 FFI_DynamicModules` (`cand_b`).
- **Batch 2 Ready (`2/14` — rich `BOP1` v2 tapes + `_reference/` importing frozen `L0+L1`):** `L2 Buffer_Text_Markers`, `L2 VFS_Files`.
- **`GUI_PGTK_Fonts` (`L6`):** maps 1:1 to `6` distinct 2x-verified live PGTK 32.0.50 Xvfb Cairo scenes (`e2e_xray_out/nonbatch_pgtk_suite.json`).
- **Remaining `7/14` modules (`Batch 3..6`):** upgrade each module's pack just-in-time from `seed + rounds` to a rich self-contained `BOP1` v2 op tape before its batch under `docs/contracts/w2-module-battle-methodology.md`, bumping `oracle_version` monotonically.

### Exact Tool Invocation Reference (Fresh Session)
1. **Reference candidate contract (`app/main.blood`, `--format`, `--fixture`, `--corpus`, `--repeats`, `--trace-on`, `--noop-probe`, `@@BAKEOFF@@` JSON):** inspect `rnd/isotope_bakeoff/modules/calibration/ref_good_module/`.
2. **Lint every competing Neon brief BEFORE spawning subagents (mandatory):**
   ```sh
   python3 scripts/bakeoff/lint_neon_brief.py <brief_a.md> <brief_b.md> <brief_c.md>
   ```
3. **Evaluate a module's competing Neon workspaces sequentially (defaults to `5` interleaved `(raw, off, on)` runs, enforces 0-SCC, god-struct, comment/raw-string-stripped `caps:[]`/`Dep`/`src:`, non-target + `app/` SHA-256 freeze, dual RSS+delta, `execve==1`, and 3-class Emacs 32 speed floors):**
   ```sh
   nice -n 19 python3 scripts/bakeoff/judge.py \
     --domain <ModuleId> \
     --reference-dir <ref_workspace_with_frozen_lower_layers_and_app> \
     --candidates <cand_a_dir> <cand_b_dir> <cand_c_dir> \
     --out-yaml docs/arch/isotope/verdicts/W2_<module_slug>_verdict.yaml \
     --require-winner
   ```
4. **Regenerate / re-verify all 14 module packs after upgrading a driver or bumping `oracle_version`:**
   ```sh
   nice -n 19 python3 scripts/bakeoff/extract_module_packs.py
   ```
5. **Re-run isolated PGTK 32.0.50 Xvfb suite (never touches owner desktop):**
   ```sh
   nice -n 19 python3 scripts/e2e_xray/run_pgtk_xvfb_suite.py
   ```

---

## 5. Pre-Flight Verification Commands Before Launching Wave 1 (`L0 Core_Values_GC`)
```sh
TODO="python3 /home/veschin/.agents/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs"
$TODO validate && $TODO audit-links && $TODO next
python3 scripts/e2e_xray/audit_module_completeness.py --strict --planted-pd
python3 scripts/bakeoff/extract_fixtures.py --verify-all-modules
python3 scripts/bakeoff/extract_module_packs.py --verify-all
python3 scripts/e2e_xray/run_pgtk_xvfb_suite.py --verify
python3 scripts/bakeoff/lint_neon_brief.py --planted-bad
nice -n 19 python3 scripts/bakeoff/judge.py --planted-bad-module
```
