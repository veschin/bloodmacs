# W0 Stage 2c — Mandatory Adversarial Research Critique & Breakdown (`RETRO`, Gate `G04`)

**Date:** 2027-01-02
**Inputs Critiqued:**
- `docs/arch/isotope/research/w0_blindspot_discovery_research.md` (Track A — 7 method families, 11 sub-methods)
- `docs/arch/isotope/research/w0_module_decomposition_research.md` (Track B — 4 decomposition methodologies)
**Machine-Readable Verdict:** `docs/arch/isotope/verdicts/W0_stage2_research_critique.yaml`

---

## 1. Live Host Feasibility Verification (Closing Open Research Questions Before Design)
Before issuing Kill/Keep verdicts, we executed two direct empirical checks on the host:
1. **Live GDB hit-once benchmark across all `1,412` exact `F*` text symbols** on unmodified `artifacts/oracle/install/bin/emacs-32.0.50`:
   - Clean `-Q --batch` eval (`sqlite-available-p` + `json-parse-string`): **`20.5 ms`**.
   - GDB with `1,412` internal breakpoints (`bp.enabled = False` on hit): **`bp_setup = 543.5 ms`**, **`run = 11,453.4 ms` (`588x` slowdown!)**, **`hits = 281`**, accurately reporting `Fsqlite_available_p = True`, `Fjson_parse_string = True`, `Fxml_parse_region = False`.
   - **Two brutal findings:** (a) bare Emacs startup already hits **`281 / 1,412` (`19.9%`)** C-primitives — proving baseline subtraction / step-window gating (`PB-06`) is mandatory; (b) `bp.enabled = False` leaves `1,412` breakpoint slots churning GDB's ptrace loop — Candidate `P1` in Stage 4 MUST test `bp.delete()` + step-window arming to see if overhead collapses to tolerable levels.
2. **Tooling & build-tree check:** `clang-query` is installed at `/usr/bin/clang-query`; `artifacts/oracle/build/config.status`, `artifacts/oracle/build/src/Makefile`, and `emacs/src/module-env-32.h` all exist read-only on disk — confirming both out-of-tree coverage builds (`M1`) and exact preprocessor/AST extraction (`D1`/`D4`) are feasible without touching `emacs/`.

---

## 2. Explicit `KILL` Verdicts (Methods Disqualified Before Stage 3)

| ID | Method | Primary Failure Proof (5-Axis Stress Test) | Disposition |
|---|---|---|---|
| **M2a** | `LD_PRELOAD` on `F*` C-primitives | `nm -D` proves **`0`** `F*` exports in `.dynsym` (100% false negatives). | **KILL** |
| **M3a** | Blanket `advice-add` / `elp` on C-primitives | Empirically **segfaults** (`SIGSEGV`) this `NATIVE_COMP` Emacs 32.0.50 oracle in `subr--trampoline-*.eln` AND silently bypasses `83` `byte-opcode` + `26` `byte-compile` primitives (including 4 of `xray_probe.el`'s own 26 ops). | **KILL** |
| **M3b** | Standalone static `.elc` constant-pool scan as coverage metric | Reports unreachable dead code in loaded `.elc` files as "covered" (fails `PB-05` false-positive trap) while missing dynamic `funcall`/`apply` and C-to-C calls. | **KILL** (as coverage metric) |
| **D1** | Standalone static C call-graph / file clustering | Collapses **`48 / 97`** active Linux files into 1 Tarjan mega-SCC due to ambient hubs (`Fcons` = 269 noise edges, `specpdl` in 56 files, `current_buffer` in 50 files), preserves 1985 monolith files (`fns.c`, `editfns.c`, `keyboard.c`), and drops tiny codecs via modularity resolution limit. | **KILL** (as partitioner; keep AST/ELF inventory only) |
| **D2** | Standalone dynamic co-occurrence & current `xray_runner.py` 10-bucket classifier | Current `xray_runner.py:132-217` is a hardcoded 10-bucket substring heuristic with silent fallback to `ElispVM_Eval` and hardcoded `LOOSE_OR_ASYNC` verdicts; pure dynamic clustering leaves `~1,000+` cold primitives and `22/97` zero-`DEFUN` C-files orphaned. | **KILL** (purge 10-bucket heuristic; keep true hot-edge telemetry only) |

---

## 3. Surviving `KEEP` / `COMBINE` Verdicts
- **KEEP:** `M1` (out-of-tree `gcov`/`llvm-cov` — sole method with exact C-line, C-branch, C-to-C, and `Bcar`/`Bpoint` bytecode-opcode recall), `M4` (4-tier `load-history` package execution funnel solving `BS-03` / `PB-04`), `M6` (5-cell multi-contour & fault-injection matrix closing `BS-04` / `BS-05` with honest `C5` PGTK tag), `D4` (hybrid state-authority + AST/ELF exact conservation + mechanical `XC-01..XC-06` anti-drop guards + measured hot-path views).
- **COMBINE (to test empirically in Stage 4):** `M2b` (optimized `bp.delete()` GDB hit-once on exact `NATIVE_COMP` oracle), `M2c` (`.data` `S*` trampoline `.so`), `M3c` (`profiler.el` strictly for CPU/memory hotspots), `M5` (upstream `emacs/test/` + `NEWS` + `straight/repos/` mining ranked by novel coverage delta — never raw ERT theater), `M7` (`strace` + external-lib `LD_PRELOAD` for OS ground truth & non-root `ENOSPC`/`EINTR` fault injection), `D3` (pure state-authority DAG baseline to measure trait-dispatch vs zero-copy view overhead).

---

## 4. Meta-Blind-Spot Hunt (6 Whole Classes Caught That Research Under-Addressed)
1. **`META-01` Existing X-Ray Tooling Contamination:** `xray_probe.el` silently misses compiled calls to 4 of its own 26 ops (`insert`, `delete-region`, `set-marker`, `narrow-to-region`), and `xray_runner.py` fakes its coupling graph via 10 hardcoded substrings. W0 MUST replace/re-calibrate these tools rather than trusting legacy coupling data.
2. **`META-02` Multi-Package Interaction Blind Spots:** Single-package activation (`M4`) and single-repo test mining (`M5`) miss cross-package hook/keymap/advice collisions (`evil` + `smartparens` + `undo-fu` + `corfu` + `vertico` + `magit`).
3. **`META-03` Performance Pathology & Memory/GC Retention Blind Spots:** Boolean primitive hits (`0 -> 1`) miss asymptotic cliffs (405x `xdisp.c` cliff, `3.79M`-char single lines, 4,000 overlapping overlays, `openat` storms) and finalizer/GC retention leaks — W0 must enforce an explicit stress/pathology axis.
4. **`META-04` Non-ASCII, Unicode, BiDi/RTL & Mule Raw-Byte Blind Spots:** `99.74%` of current corpus characters are pure ASCII; W0 must enforce a multilingual/BiDi (`bidi.c`)/casefold/raw-byte (`0x3FFF80..0x3FFFFF`) coverage axis.
5. **`META-05` Startup, `pdumper` & `.elc`-vs-`.eln` Parity Blind Spots:** Bare startup executes `281/1,412` primitives; loadup/pdumper restore, `custom-delayed-init-variables`, and `.elc`-vs-`.eln` equivalence must be tracked explicitly rather than discarded purely as noise.
6. **`META-06` Exact Denominator Reconciliation (`1,526 -> 1,525` real `DEFUN`s; `115` absent split into 4 classes):** Exclude commented-out `testme` (`alloc.c:4925`) and 3 dead/wrong-OS `#ifdef` entries (`read-function`, `process-connection`, `w32-sound-volume`); track `~10` debug-flag, `4` `gfilenotify`, `~98–100` PGTK GUI `DEFUN`s, `1,410` live `--without-x` `DEFUN`s + `2` internal `Aligned_Lisp_Subr` GC watchers = `1,412` live `S*` structs, and all `97` active Linux C-files (including `22` zero-`DEFUN` files).

---

## 5. Three Surviving Competing PoC Candidates Advancing to Stage 3 Design & Stage 4 Bake-Off
1. **`P1` — Unmodified-Oracle Optimized GDB Hit-Once (`bp.delete()` + Step-Window) + `M4` Package Funnel + `D3` State-Authority Audit:** Zero Emacs rebuild, runs on production `NATIVE_COMP` oracle; tests whether `bp.delete()` slashes `11.45 s` overhead and quantifies exact recall loss on `Bcar`/`Bpoint`.
2. **`P2` — Out-of-Tree Instrumented Coverage (`gcov`/`llvm-cov`) + `M4` Package Funnel + `M5`/`M6`/`M7` + `D4` Hybrid Ownership & `XC-01..XC-06` Guards:** Maximum C-line, C-branch, C-to-C, and `Bcar`/`Bpoint` recall with baseline subtraction; quantifies real build/runtime cost and `SIGKILL`/`NATIVE_COMP`-off mitigation.
3. **`P3` — In-Process `.data` `S*` Subr-Trampoline (`.so`) + `M4` Package Funnel + `M6`/`M7` + `D4` Hybrid Ownership:** Near-native speed on unmodified `NATIVE_COMP` oracle with zero GDB ptrace overhead; quantifies exact recall loss on `PB-01` (`Bcar`/`Bpoint`) and `PB-02` (direct `bytecode.c` `F*` calls) vs `P1` and `P2`.
