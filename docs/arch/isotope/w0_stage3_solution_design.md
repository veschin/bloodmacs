# W0 Stage 3 — Solution Design (Mandatory 3-Pass Refinement Loop)

- **Stage:** W0 Stage 3 (`Task 05`, Gate `G05`)
- **Date:** 2027-01-02
- **Input:** `docs/arch/isotope/verdicts/W0_stage2_research_critique.yaml` (`5` KILL, `10` KEEP/COMBINE, `6` META blind spots, `3` surviving PoC candidates)
- **Target Output:** Concrete architectural specification for Wave W0's blind-spot discovery, 100% bottom-up `1,525`-`DEFUN` / `97`-file decomposition, Open+Holdout fixture extraction, calibrated Blood 0.0.22 Judge, and the Stage 4 Planted Blind-Spot Calibration Benchmark.

---

## 1. Pass 1 — Initial System Architecture & Competing Candidate Blueprints

### 1.1 Wave W0 End-to-End Pipeline Architecture
Wave W0 produces four mechanically verified foundations consumed by Waves W1..W3:
1. **Bottom-Up Ownership Map (`docs/arch/isotope/module_ownership_map.yaml`):** Assigns `100%` of the reconciled active Linux universe (`1,525` comment-stripped `DEFUN`s + `2` internal `Aligned_Lisp_Subr` GC watchers across `97` active Linux C-files, including all `22` zero-`DEFUN` implementation/adapter files) to acyclic Isotope modules with `0` orphans, `0` duplicates, `0` catch-all `misc` buckets, and `6/6` mechanical cross-cutting layer guards (`XC-01..XC-06`).
2. **Multi-Axis Blind-Spot Discovery Engine (`scripts/e2e_xray/analyze_coverage_gaps.py`):** Measures exact real denominators across 5 orthogonal axes:
   - **Axis 1 (C-Primitives & Branches):** Dynamic coverage across `1,410 + 2 = 1,412` live `--without-x` C-primitives (plus explicit tier tags for `~98-100` PGTK GUI, `~10` debug-flag, `4` `gfilenotify`, `3` dead/non-Linux `#ifdef`), catching C-to-C and bytecode-opcode execution without startup noise.
   - **Axis 2 (Package Execution Funnel — `M4`):** 4-tier activation (`Tier 0 Absent` / `Tier 1 Load-Only` / `Tier 2 API Exercised` / `Tier 3 Interactive/Mode/Hook Exercised`) across all `305` working Doom packages (`311` built) and core `emacs/lisp/` libraries.
   - **Axis 3 (Multi-Contour Matrix — `M6`):** Interactive `80x24` PTY (`MiniVT100`), live `--daemon` + `emacsclient`, compiled `emacs-module.h` v32 `.so` C-ABI + threads, and negative/durability fault-injection (plus explicit `ORACLE_BLOCKED_NEEDS_PGTK_32_0_50` tag for GUI-only primitives).
   - **Axis 4 (Meta-Blind-Spot Axes — `META-02..05`):** Multi-package interaction collisions, asymptotic performance/stress pathologies, non-ASCII/Unicode/BiDi/raw-byte (`0x3FFF80..0x3FFFFF`) coverage, and `pdumper`/`.elc`-vs-`.eln` parity.
   - **Axis 5 (Per-Module Fixture Closure):** `>= 3` Open + `>= 2` disjoint Hidden Holdout real E2E fixtures per discovered headless module.
3. **Clean Telemetry Replacement (`META-01`):** Replaces `xray_runner.py:132-217`'s hardcoded 10-bucket substring classifier with deterministic `primitive_to_owner` lookup from `module_ownership_map.yaml` and documents/mitigates the 4 bytecode-bypassed ops in `xray_probe.el`.
4. **Open/Holdout Fixture Extractor & Calibrated Sequential Blood 0.0.22 Judge (`scripts/bakeoff/`):** SHA-256 pinned disjoint fixtures, GNU Emacs 32 + Bloodmacs v1 baselines, and `--planted-bad` calibrated sequential Blood 0.0.22 Judge.

### 1.2 Competing Stage 4 PoC Candidates (`P1`, `P2`, `P3` + `P0-Naive` Control)
- **`P0-Naive` (Negative Calibration Control — Must Fail):** Simulates the killed shallow approach: `26`-op `xray_probe.el` advice + static `.elc` constant-pool scan + `(featurep pkg)` package presence + raw unsubtracted startup hits + `10`-bucket substring classifier. Exists solely to prove the calibration benchmark kills theater (`--verify-planted-kills-naive`).
- **`P1` (Step-Windowed GDB `bp.delete()` + `M4` Load-History Funnel + `D3` State-Authority Audit):** Runs on unmodified production `NATIVE_COMP` Emacs 32.0.50. Installs ONE trigger breakpoint on an isolated step-start sentinel (`Fgetenv_internal` watching `"ISOTOPE_TRACE_ARM"`), then arms all `1,412` `F*` breakpoints via address/symbol with `bp.delete()` on first hit so zero startup hits (`281`) pollute results and ptrace cost drops sharply after first hit.
- **`P2` (Out-of-Tree Instrumented Coverage Build `gcov`/`llvm-cov` + `M4` Load-History Funnel + `D4` Hybrid Ownership & `XC-01..XC-06`):** Compiles a disposable out-of-tree coverage build of read-only `emacs/` in `/tmp/isotope-cov-build` (`VPATH`, `--with-x=no --with-native-compilation=no`, `--coverage` or `-fprofile-instr-generate -fcoverage-mapping`), runs isolated per-scenario profiles with **empty-scenario baseline delta subtraction** (`scenario_hits - empty_eval_hits`), measuring exact C-line, C-branch, C-to-C, and inlined `CASE (Bcar)` / `CASE (Bpoint)` hits.
- **`P3` (In-Process `.data` `S*` x86-64 Subr-Trampoline `.so` + `M4` Load-History Funnel + `D4` Hybrid Ownership):** Compiles a tiny C `emacs-module.h` v32 `.so` loaded into unmodified `NATIVE_COMP` Emacs 32.0.50. Resolves PIE load base via `/proc/self/maps`, generates tiny executable x86-64 counting trampolines (`inc qword ptr [rip+disp]; jmp [rip+disp]` — preserving ALL 6 integer/register argument slots `rdi..r9` and stack args verbatim!) for every writable `.data` `S*` `Lisp_Subr.function` slot, resets counters via `(isotope-trace-reset)` at step start, and dumps exact call counts at step end.

---

## 2. Pass 2 — Adversarial Critique of Pass 1 (Hunting Hidden Failure Paths & Bias)

Attacking Pass 1 ruthlessly exposes **five critical flaws** that would invalidate Stage 4 if left unfixed:

1. **Critique 2.1 — `P1` Trigger Breakpoint Ordering & Cold-Split Trap:**
   - In Pass 1, `P1` arms `1,412` breakpoints *after* `ISOTOPE_TRACE_ARM` fires. What if GDB takes `500 ms` inside the callback to resolve 1,412 symbol names every scenario, or misses `F*.cold` split blocks?
   - **Pass 2 Fix:** Pre-extract exact `(symbol_name, pie_offset)` pairs once via `nm` (`< 20 ms`), resolve the process PIE base from `info proc mappings` / `$_base()` on the trigger stop, and install `bp.delete()` breakpoints directly on `* (base + offset)` (zero DWARF name lookup at arm time!), plus verify `Fcar`/`Finsert` behavior explicitly on `PB-01`/`PB-02`.
2. **Critique 2.2 — `P2` Build-Time & `SIGKILL`/`.gcda` Blind-Spot Mitigation:**
   - Pass 1 assumed an out-of-tree Emacs build is trivial, but Emacs bootstrap builds `temacs`, compiles `.elc`, and dumps `.pdmp`! Under `CFLAGS='-O0 --coverage'`, full `make` could take 10+ minutes and fail if optional dev libs differ. Furthermore, `PB-08` (`SIGKILL` subprocess) tests whether killing a child breaks parent coverage dumping.
   - **Pass 2 Fix:** Inspect `artifacts/oracle/build/config.status` exact configure flags first; build out-of-tree with **`-O1` + `--with-native-compilation=no --with-x=no`** using Clang (`-fprofile-instr-generate -fcoverage-mapping`) OR GCC (`--coverage`), and benchmark the **exact measured build time and disk footprint** as a first-class Stage 4 cost metric! Also verify `PB-08` cleanly: the child process receives `SIGKILL` while the parent Emacs process exits cleanly and flushes its `.profraw`/`.gcda`, recording the parent's `process.c` sentinel/signal-handling branch hits!
3. **Critique 2.3 — `P3` `S*` Struct Layout & Trampoline ABI Safety:**
   - Pass 1 assumed every `S*` struct in `.data` can be patched blindly. What if `pdumper` relocates `Lisp_Subr` structs out of `.data` into the dumped heap, OR what if `struct Lisp_Subr` has a `header` + `function` union offset that differs in Emacs 32.0.50?
   - **Pass 2 Fix:** Read exact `offsetof(struct Lisp_Subr, function)` directly from `emacs/src/lisp.h` / DWARF (`gdb -batch -ex 'ptype /o struct Lisp_Subr'`), verify whether live `(symbol-function 'sqlite-available-p)` points inside `.data` `S*` or `.pdmp` heap, and design `P3`'s x86-64 stub to be **100% register-preserving** (no clobbered `rax`/`rdi..r9`/`rsp` alignment, zero stack pushes — literally `lock add` or `inc qword ptr [rip + ...]` + `jmp qword ptr [rip + ...]`, 13 bytes per stub!).
4. **Critique 2.4 — `M4` Package Execution Funnel Can Be Gamed by Top-Level Load:**
   - If `M4` installs hooks/advice *before* `(require 'pkg)`, top-level `(defcustom ...)` or `(define-minor-mode ...)` init code fires during `load` and falsely promotes a Tier-1 `LOAD_ONLY` decoy (`PB-04`) to Tier-2!
   - **Pass 2 Fix:** `M4` MUST record `load-in-progress` (skip counting whenever `load-in-progress` is non-nil!) and snapshot `load-history` **after** setup / `require`, instrumenting package-owned non-macro `defun`s cleanly only for the measured workflow steps (and excluding `advice-add` on core C-primitives / `autoload` stubs).
5. **Critique 2.5 — Decomposition Candidate Comparison Must Also Be Empirical (`PD-01..PD-05`):**
   - Pass 1 focused almost entirely on Track A (`PB-01..PB-08`) and treated Track B (`D3` vs `D4`) as an afterthought.
   - **Pass 2 Fix:** Embed the **5-defect Planted Decomposition Negative Benchmark (`PD-01..PD-05`)** directly inside Stage 4 (`run_calibration.py`): every decomposition validator must catch and reject:
     - `PD-01`: Dropped `macros.c` (`6` `DEFUN`s orphaned)
     - `PD-02`: Swallowed tiny native codec `xml.c` (`3` `DEFUN`s merged into `ElispVM_Eval`)
     - `PD-03`: Duplicate ownership (`Fcons` owned by two modules)
     - `PD-04`: Catch-all fallback bucket (`default -> ElispVM_Eval` / `misc`)
     - `PD-05`: Cross-module cycle (`Buffer <-> Eval` non-trivial SCC)

---

## 3. Pass 3 — Final Tightened Interfaces, Planted Blind-Spot Benchmark & Disqualification Rules

### 3.1 Planted Blind-Spot Calibration Benchmark Specification (`PB-01..PB-08` + `PD-01..PD-05`)
Located at `rnd/isotope_bakeoff/w0_discovery_pocs/run_calibration.py`, driving an isolated calibration mini-corpus on pinned `artifacts/oracle/install/bin/emacs` (and `P2`'s out-of-tree coverage build):

| ID | Type | Ground-Truth Planted Probe | Pass Criterion |
|---|---|---|---|
| **PB-01** | True Positive | Byte-compiled `.elc` loop calling `(car x)` and `(point)` 500x (compiled to `Bcar`/`Bpoint`, no `funcall`) | Candidate detects `car` & `point` opcode/primitive execution |
| **PB-02** | True Positive | Byte-compiled `.elc` invoking `(insert "abc")` (`Binsert` -> direct C `Finsert`) + `after-change-functions` (`signal_after_change`) | Candidate detects `insert` execution despite `.elc` bypassing Elisp `advice-add` |
| **PB-03** | True Positive | Rare single `<0.2 ms` call to `(sqlite-available-p)` + `(json-parse-string "[1,2]")` buried inside a `300 ms` pure-Elisp compute loop | Candidate deterministically detects both `1/1` hits (0% sampling drop) |
| **PB-04** | False-Positive Decoy | `(require 'avy)` (real Doom package defining commands) with **zero** post-load API or command calls | Candidate classifies `avy` as `TIER_1_LOAD_ONLY` (MUST NOT mark `TIER_2`/`TIER_3`!) |
| **PB-05** | False-Positive Decoy | Byte-compiled `.elc` containing unreachable `(defun dead-fn () (xml-parse-region 1 2))` never called at runtime | Candidate reports `0` dynamic hits for `xml-parse-region` |
| **PB-06** | False-Positive Decoy | Empty measured step (`(progn nil)`) inside `-Q --batch` | Candidate reports `0` scenario-attributed primitive hits (startup noise `281` fully eliminated!) |
| **PB-07** | True Positive | Real non-batch probes: 1 tiny `80x24` PTY `C-x (` macro (`macros.c`) + 1 compiled `emacs-module.h` v32 `.so` load (`emacs-module.c`/`dynlib.c`) + 1 `--daemon`/`emacsclient` eval (`server.el`) | Candidate detects exact contour transition `0/3 -> 3/3` and C-primitive hits in `macros.c` & `emacs-module.c` |
| **PB-08** | True Positive | Real negative/durability probes: `SIGKILL` async child process + truncated corrupt `.elc` + raw non-UTF-8 byte `#x3FFF80` round-trip | Candidate records escape-branch/error execution AND post-fault recovery without losing trace data |
| **PD-01..PD-05** | Decomposition Traps | 5 planted structural defects (dropped `macros.c`, swallowed `xml.c`, duplicate `Fcons`, catch-all `misc`, 2-module SCC cycle) | Decomposition audit catches and rejects `5/5` planted defects |

### 3.2 Hard Disqualification & Empirical Selection Law (Zero Fantasy Points)
All candidates (`P0-Naive`, `P1`, `P2`, `P3`) execute **strictly sequentially at `nice -n 19`** under `rnd/isotope_bakeoff/w0_discovery_pocs/run_calibration.py`.

**Automatic Disqualification (`FAIL`):**
1. Any Oracle crash (`SIGSEGV`, abort, hang/timeout) or mutated observable Elisp return contract.
2. `P0-Naive` passing `--verify-planted-kills-naive` (if naive passes `>= 80%`, the calibration benchmark itself is broken and must be hardened!).
3. Any unmitigated false-positive failure on `PB-04`, `PB-05`, or `PB-06` (`false_positives > 0`).
4. Any missed decomposition defect on `PD-01..PD-05` (`decomp_catch < 5/5`).

**Empirical Winner Selection Among Qualifying Candidates (or Empirically Proven Hybrid):**
1. **Primary metric:** `planted_recall` on `{PB-01, PB-02, PB-03, PB-07, PB-08}` (minimum `>= 0.80` required; higher recall strictly wins).
2. **Secondary metric:** `real_blindspots_found` on a live real-scenario slice (`e2e_magit_dev_session` + `p01` + `p03`) — exact count of previously invisible C-primitives, C-branches, and Tier-1 load-only Doom packages exposed.
3. **Tertiary metric:** Measured wall-clock overhead factor (`instrumented_ms / clean_ms`), one-time setup cost, and `3x` run determinism (`0` variance in hit sets).
4. **Allowed Empirical Hybrid:** If `P2` achieves `5/5` (`1.00`) C-level/branch/opcode recall while `P3` or `P1` covers `NATIVE_COMP`-specific paths on the unmodified oracle at lower per-run cost, Stage 4 records exact measured numbers for all candidates and explicitly locks the optimal empirical combination (e.g., `P2` for ground-truth C-line/branch/opcode coverage + `M4`/`M6`/`M7` + `D4`, paired with `P1`/`P3` for fast unmodified `NATIVE_COMP` checks) strictly justified by observed data.
