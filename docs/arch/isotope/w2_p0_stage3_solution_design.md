# Wave W2 Phase 0 — Stage 3 Solution Design (>=3-Pass Refinement): Competing Real-Emacs-32 Executable Module Oracle Architectures, Judge Spec & Calibration Matrix

**Evidence Anchor (`evidence_anchored_architecture`):** Every design choice, denominator, threshold, and rejection below traces strictly to Stage 1 (`docs/arch/isotope/w2_p0_stage1_analytics.yaml`: `MJG-01..07`) and Stage 2c Facts-Only Evidence Distillate (`docs/arch/isotope/verdicts/W2_p0_stage2_research_critique.yaml`: `F01..F16`, `5 KILL`, `6 KEEP/COMBINE`, `META-W2-01..06`). Zero speculative abstractions, zero synthetic FNV/LCG workload theater, zero production mutations.

---

## 1. Pass 1 — Initial System Architecture, Unified Contracts & 3 Competing Oracle Designs (`O1..O3`)

### 1.1 Architectural Boundaries (`Keep / Fix / Remove`)
- **Keep:**
  - W0's globally disjoint `36 Open / 25 Holdout` unique source partition (`e2e_fixtures/manifest.json`, `0` cross-module overlap) frozen via append-only `e2e_fixtures/global_split_lock.json` (`F15`).
  - W1's lint-zero 14-module acyclic `winner_skeleton/` invariants (`0` SCC cycles, `0` `HostState`, `caps: []` on pure core packages, `<T: TraceSink>` monomorphized observability `<= 1.0%` OFF / `< 15.0%` ON, 1-point `(N+1)` seam).
  - Read-only pinned `artifacts/oracle/install/bin/emacs` (headless GNU Emacs 32.0.50, `F02`/`F14`) and read-only `emacs/` sources.
- **Fix:**
  - Close `MJG-01..07` by introducing `scripts/bakeoff/module_gates.py` invoked by `scripts/bakeoff/judge.py --domain <module_id>` (loading unified `e2e_fixtures/module_manifest.json` with `execution_contour`, 3-class Emacs 32 speed/RSS floors, opaque facade + Judge-stripped `app_raw`, deny-by-default `package.blood` caps/ffi validation, and 8 `--planted-bad-module` Blood 0.0.22 calibrators).
  - Build isolated out-of-tree `artifacts/oracle/install-pgtk/` (`--with-pgtk --without-compress-install --with-native-compilation=no` — NO AOT, `F14`) executed strictly under fail-closed `env -u WAYLAND_DISPLAY -u DISPLAY -u XDG_SESSION_TYPE GDK_BACKEND=x11 xvfb-run -a` using offscreen Cairo `x-export-frames` (`F12`, `F13`), unlocking `84/84` true default PGTK DEFUNs across `GUI_PGTK_Fonts`, `NativeCodecs_Data`, and `Display_Core` (`F11`; reclassifying X11/Android-only `set-text-conversion-style` in `textconv.c`).
  - Append 6 paired Open + 6 paired Holdout gap/negative scenarios (`P1..P6`) to close all `5` zero-negative / `8` Open-neg / `8` Holdout-neg gaps (`F10`) and lift headless DEFUN coverage (`71.9% -> >=85%`) without mutating W0's locked `36/25` partition.
  - Enforce strict topological W2 wave order (`L0 Core_Values_GC -> L1 Coding_Mule -> L2 Buffer_Text_Markers || VFS_Files -> L3 TextProps_Overlays -> Search_Syntax -> [Mid-Wave Glue Check] -> L4 -> L5 -> L6 -> [Final Post-W2 Glue Revision Gate]`, fixing `W2_HANDOFF_CONTEXT.md`'s L1/L2 inversion `F15`).
- **Remove (Killed in Stage 2c):**
  - `LD_PRELOAD` / `ptrace` / `GDB` / `eBPF` interception (`M-D`, `F01`).
  - Pure static profiling-summary fixtures (`0/482` executable) and W1-style synthetic FNV/LCG workload generation for W2 modules (`M-A`).
  - Per-pack unrolled `.elc`/`.eln` generation (`3,655.82 ms` blowup on `2,000` ops, `F06`) and `--with-native-compilation=aot` (`F14`).
  - Concrete-struct freezing of `app/main.blood`, candidate-written `run_raw()`, `/* */` comment scanning (`F07`), and uniform `<= 1.00x` hard DQ on C-library FFI modules (`META-W2-04`).
  - X11 root screenshots (`xwd`/`import`) and bare-Xvfb WM-focus assertions (`F12`, `F13`).

### 1.2 Execution Contours (`META-W2-01`) & Apples-to-Apples 3-Class Performance Floors (`META-W2-04`)
Every executable module fixture declares an `execution_contour`:
1. **`batch_pure` (`execve == 1`, `stdin=DEVNULL`):** `Core_Values_GC`, `Coding_Mule`, `Buffer_Text_Markers`, `TextProps_Overlays`, `Search_Syntax`, `ElispVM_Eval`, `Observability_Dump`, `NativeCodecs_Data` (Tier 1A/1B/2 offline), `FFI_DynamicModules`.
2. **`proc_ipc_eventloop` (allowlisted child probe, idle-wakeup & FD-leak assertions):** `VFS_Files` (real temp dir tree + file-name-handler), `Runtime_EventLoop` (pipes, SIGKILL sentinel, `0.0 Hz` idle `Poll`+`TimerHeap`, inotify, threads).
3. **`pty_interactive` (80x24 VT100 PTY + deterministic screen digest + cursor):** `Input_CmdLoop` (`C-g`, `recursive-edit`, kbd macros), `Display_Core` (SGR/scrolling/long lines).
4. **`pgtk_xvfb` (fail-closed sanitized Xvfb + offscreen Cairo `x-export-frames` PNG/SVG digest):** `GUI_PGTK_Fonts`, PGTK slices of `Display_Core` (`7` DEFUNs) and `NativeCodecs_Data` (`11` `image.c` DEFUNs).

**Apples-to-Apples Speed & RSS Floors (`META-W2-04`, `META-W2-06`):**
- **Class A-Micro (`L0 Core_Values_GC`, `L1 Coding_Mule`, `L2 Buffer_Text_Markers`, `L3 TextProps_Overlays`, `L3 Search_Syntax`):** Hard DQ if `candidate_ms > 1.00 * emacs_eln_steady_ms` (target `<= 0.80x`) using a constant-size pre-compiled `.eln` parallel-vector Emacs 32 driver (`F06`: `8.46 ns/op` loop overhead) measured in the **same session** (interleaved or same-session anchor).
- **Class A-Coarse / VM (`L4 ElispVM_Eval`, `L5 Display_Core`, `L5 Input_CmdLoop`, `L5 Observability_Dump`, `L6 NativeCodecs_Data` Tier 1A pure-Blood JSON/Zlib):** Hard DQ if `candidate_ms > 1.00 * emacs_elc_steady_ms` (target `<= 0.80x`) executing identical `.elc` / corpus inputs.
- **Class B-FFI / OS-Bound (`L2 VFS_Files`, `L4 Runtime_EventLoop`, `L6 GUI_PGTK_Fonts`, `L6 NativeCodecs_Data` Tier 2 SQLite/Tree-Sitter/XML/TLS/Images/D-Bus, `L6 FFI_DynamicModules`):** Hard DQ if `candidate_ms > 1.05 * emacs_steady_ms` on C-library/OS-dominated calls (absorbs `2%-5%` identical-`.so` CPU jitter) **AND** `<= 1.00x` on high-frequency FFI marshaling / epoch-cache bursts.
- **Dual Memory Gate (All Classes):** Hard DQ if candidate `peak_rss_kib > emacs_peak_rss_kib` (absolute ceiling vs `~47-85 MiB` Emacs) **OR** `candidate_rss_delta_kib > 1.25 * max(4096 KiB, emacs_rss_delta_kib)` (catches leak/bloat inside small standalone binaries).

### 1.3 Three Competing Stage 4 Oracle Architectures (`O1`, `O2`, `O3`)
All three architectures evaluate the **exact same 3 real-corpus workloads** across `3` foundational modules (`Core_Values_GC`, `Coding_Mule`, `Buffer_Text_Markers` over `emacs/src/xdisp.c` `1.30 MiB` + real UTF-8 & 128 raw bytes `0x80..0xFF` + real cons/string/GC churn) AND the **exact same 8 planted-bad Blood 0.0.22 PoCs**:

1. **`O1_json_cursor_frozen_elc`:**
   - **Fixture format:** Single human-inspectable JSON pack referencing immutable repo corpus files (`emacs/src/xdisp.c`) + inline JSON op array (raw non-UTF-8 bytes hex-encoded in JSON strings).
   - **Blood ingestion:** `std.sys.Fs.read_text` + zero-DOM `std.json.Cursor` streaming directly into opaque `pkg_lX.exec_module<T: TraceSink>`.
   - **Oracle truth & baseline:** Pre-computed frozen Emacs 32 `.elc` constant-size driver golden 4-checkpoint transcripts + frozen `.elc` steady-state `oracle_wall_ms` scaled by a single same-session Emacs calibration anchor; metamorphic Holdout variants verified in one batched Emacs 32 subprocess.
2. **`O2_typed_bop1_eln_dual_driver`:**
   - **Fixture format:** Tiny (`< 1 KiB`) JSON outer envelope selecting either compact binary `BOP1` (16-byte fixed little-endian records + zero-copy raw-byte slab — lossless for `0x80..0xFF`, zero JSON escaping) for high-frequency `L0..L3` modules, OR domain-native corpus descriptors (`.elc`, `.sql`, `.c`+`.scm`, `.so`, `.png`) for `L4..L6` modules.
   - **Blood ingestion:** `std.sys.Fs.read(path)` (`F07`) -> zero-copy `[u8]` slice parsing of `BOP1` header + records directly into opaque `pkg_lX.exec_module<T: TraceSink>`.
   - **Oracle truth & baseline:** Constant-size pre-decoded `.elc`/`.eln` parallel-vector Emacs 32 driver (`F06`) executed **interleaved in the same Judge session** as Blood candidates (canceling thermal/governor drift `META-W2-06`), enforcing class-aware `.eln`/`.elc`/FFI floors, 4-checkpoint rolling state digests, external-bounded split clock (`max(kernel_ms, proc_wall - noop_boot - ingest_ms)`), and batched `M-E` metamorphic Holdout checks.
3. **`O3_live_diff_daemon_external_clock`:**
   - **Fixture format:** Compact `BOP1`/JSON pack with **zero frozen golden digests or frozen timings on disk**.
   - **Oracle truth & baseline:** Persistent live `artifacts/oracle/install/bin/emacs -Q --batch` stdio worker booted once per Judge session (amortizing `16.27 ms` boot, `F02`), executing explicit inter-fixture `(mapc #'kill-buffer ...)` + `(garbage-collect)` reset, evaluating Open, Holdout, and freshly seeded metamorphic mutations live on the fly.
   - **Blood timing:** **Zero trust in candidate self-reported timers** — gated purely on external `os.wait4` wall time minus measured `--noop-probe` boot floor (whole-workload external clock including ingestion).

---

## 2. Pass 2 — Adversarial Critique & Refinement of Pass 1 (6 Concrete Defects Caught & Fixed)

| Defect ID | Pass 1 Flaw Caught | Concrete Pass 2 Fix |
|---|---|---|
| **`P1-D1`** | **Judge-stripped `app_raw` fragility vs candidate `TraceSink` syntax:** Regex-stripping arbitrary Blood expressions inside `pkg_lX/` could break multi-line `tr.emit_hot(...)` calls or leave unused-variable lint errors. | Enforce a mechanical single-call statement convention (`tr.emit_hot(...)` / `tr.emit_boundary(...)`) stripped by a balanced-parenthesis, string/comment-aware Python tokenizer (replacing calls with no-op `let _ = 0u8` and validating with `blood build`), **and** pass `NoopSink` in OFF vs `EdgeRingSink` in ON inside Judge-owned `app/main.blood` (zero `trace_on: bool` exposed to candidate, zero candidate `run_raw()`). |
| **`P1-D2`** | **`O3` persistent Emacs worker state/GC contamination:** Reusing one Emacs process across sequential fixtures risks leaked buffers, global symbols, GC heap expansion, and artificially inflated RSS on fixture #2..N. | Pass 2 requires `O3` to reset buffers, clear scratch variables, run `(garbage-collect)` before/after each fixture, AND cross-check 100% digest identity against a clean fresh `-Q --batch` invocation during Stage 4 to measure contamination error explicitly. |
| **`P1-D3`** | **Clock-spoofing vs legitimate Blood startup/ingestion time (`META-W2-02`):** Naive `abs(proc_wall - (ingest + kernel)) <= 15%` either fails honest fast runs or lets a cheater shave `14.9%` off `kernel_ms`. | Separate warmup completely into an earlier discarded OS process; measure `--noop-probe` once per candidate binary (`noop_boot_ms`, typically `~1.0-2.0 ms`); enforce **both** (a) tight unaccounted-time bound `unaccounted = (proc_wall - noop_boot) - (ingest_ms + kernel_ms) <= max(3.0 ms, 0.05 * proc_wall)` AND (b) speed gate on `effective_kernel_ms = max(kernel_ms, proc_wall - noop_boot - ingest_ms)`, AND (c) ingestion cap `ingest_ms <= 0.05 * effective_kernel_ms` (or `<= 2.0 ms` floor). Verified by `bad_mod_06_clock_spoof`. |
| **`P1-D4`** | **Sub-50 ms OS jitter distortion on real corpora (`AGENTS.md §0.2 B6`):** Single pass of `xdisp.c` `200` edits took only `2.23 ms` in Emacs 32 (`Track A`), which is buried by `1-2 ms` OS spawn jitter on Blood `--opt 3`. | Calibrate every Stage 4 & W2 workload pack to execute deterministic real-corpus multi-round batches (`repeat_count` inside the real corpus — e.g. `10,000` real edits/scans/markers across `1.30 MiB` `xdisp.c`, `400x` real UTF-8 + 128 raw-byte transcode/NFC cycles, `2M` real cons/string/GC allocation cycles) so **Blood `--opt 3` runs `>= 50 ms` per fixture** without any synthetic FNV filler loops! |
| **`P1-D5`** | **Omitted-`caps:` and `ffi: .Some` bypass in `glue_gates.py:210` (`F07`, `F08`):** Checking `std.sys`/`needs`/`extern` only when `caps: []` is present allows deleting `caps:` altogether to obtain full ambient OS capabilities undetected. | Replace blacklist check with a **positive deny-by-default manifest parser** on every `core_packages` member: every pure core package MUST explicitly contain `caps: []` and MUST NOT contain `ffi: .Some`; non-pure allowlisted edge packages (`VFS_Files`, `Runtime_EventLoop`, `GUI_PGTK_Fonts`, `NativeCodecs_Data`, `FFI_DynamicModules`) must match their exact declared capability allowlist; static scan bans `std.sys`, `std.os.Libc`, `extern`, and `needs { ... (Stdio|Fs|Poll|Env|Process|Net|Libc|Clock|Uring|Caps|Host) }` on all pure packages. Verified by `bad_mod_07_omitted_caps_or_ffi`. |
| **`P1-D6`** | **`bad_mod_04_fake_noop_shortcut` vs `bad_mod_08_missing_negative_recovery` overlap:** A single final digest alone may miss a candidate that computes the right happy-path end result by skipping intermediate invariants or crashing/corrupting state on error inputs. | Mandate **4-checkpoint rolling state digests** (`cp0..cp3` emitted at 25%, 50%, 75%, 100% of real workload ops) PLUS a mandatory **2-phase negative recovery probe** inside every module pack (Phase A injects a real Emacs 32 error condition — e.g. out-of-range narrowed edit / invalid coding boundary / read-only abort — asserting the exact error tag; Phase B executes valid follow-up ops on the **same live module state** asserting zero corruption vs Emacs 32). |

---

## 3. Pass 3 — Fresh-Agent Buildable Contract, 8 Planted-Bad Calibration Matrix & Empirical Selection Rules

### 3.1 Exact Blood 0.0.22 Opaque Module Facade & `@@BAKEOFF@@` Contract
Every W2 module candidate lives in its own disjoint directory atop `winner_skeleton/` and exposes ONE opaque entrypoint inside its target package (`pkg_lX`), leaving 100% freedom over internal data structures:
- `pub fn exec_module<T: pkg_l0_core.TraceSink>(tr: T, pack_bytes: [u8], corpus_bytes: [u8]) -> pkg_l0_core.ModuleResult`
- `ModuleResult` (`@derive(Copy)` <= 64 bytes):
  - `cp0: u64`, `cp1: u64`, `cp2: u64`, `cp3: u64` (4 intermediate rolling state digests at 25%/50%/75%/100% verified bit-for-bit against GNU Emacs 32.0.50),
  - `neg_err_code: u32`, `neg_recovery_digest: u64` (2-phase negative fault signal + post-fault recovery digest),
  - `ops_completed: u64`.
- Judge-owned `app/main.blood` (NEVER modified by candidates) handles CLI parsing (`--fixture`, `--corpus`, `--trace-on`, `--noop-probe`), `std.sys.Fs.read` timing (`ingest_ms`), calls `exec_module` with `NoopSink` (OFF) or `EdgeRingSink` (ON), reads `sink.total_events` + `sink.edge_popcount()` (distinct non-zero slots in the 64 KiB edge bitmap — defeats counter-inflation theater), and prints single-line:
  `@@BAKEOFF@@{"status":"ok","digest":"...","checkpoints":["...","...","...","..."],"neg_err":1,"neg_recovery":"...","ops":50000,"ingest_ms":0.42,"kernel_ms":61.20,"trace_events":50000,"edge_popcount":14}`

### 3.2 Exact `--planted-bad-module` Calibration Matrix (`1 ref_good + 8 planted_bad = 9 Blood 0.0.22 Workspaces`)

| ID | Planted Defect Class | Expected Hard Disqualification Tag | Closes |
|---|---|---|---|
| `ref_good_module` | Clean real-corpus Blood 0.0.22 module (`<T: TraceSink>`, `caps: []`, real gap/raw-byte ops, `<= 1.00x` vs Emacs 32) | **`PASS`** (`qualified: true`) | Calibration baseline |
| `bad_mod_01_wrong_output` | Off-by-one semantic bug on Open real corpus | `parity_open_mismatch` | `MJG-02`, drop-in law |
| `bad_mod_02_holdout_memorizer` | Hardcoded lookup table passing static Open, failing unseen Holdout / metamorphic seed | `parity_holdout_mismatch` or `metamorphic_mismatch` | `MJG-05`, anti-overfit |
| `bad_mod_03_slower_than_emacs` | Semantically exact, deliberately slower than Emacs 32 baseline (`> 1.00x`) | `slower_than_oracle_emacs` | `MJG-03` |
| `bad_mod_04_fake_noop_shortcut` | Skips intermediate real mutations / emits zero checkpoints or wrong `cp0..cp2` | `checkpoint_mismatch` | `MJG-05`, anti-noop |
| `bad_mod_05_tracer_tax_or_fake_events` | Violates `OFF > 1.0%` vs Judge-stripped `app_raw` or `ON >= 15.0%` or `edge_popcount < min` | `tracer_off_overhead_exceeded` / `tracer_on_overhead_exceeded` / `tracer_events_missing` | `MJG-04`, W1 tracer law |
| `bad_mod_06_clock_spoof` | Hides busy-work outside `kernel_ms` (or lies in JSON timer) | `clock_spoof_detected` (or `slower_than_oracle_emacs` via `max(kernel_ms, external)`) | `META-W2-02` |
| `bad_mod_07_omitted_caps_or_ffi` | Deletes `caps: []` from pure package (default-allow bypass) OR adds `ffi: .Some` / `std.sys` / non-target pkg edit | `caps_policy_violation` / `core_freeze_violation` | `META-W2-03`, `MJG-04` |
| `bad_mod_08_missing_negative_recovery` | Passes happy-path checkpoints `cp0..cp3`, fails/corrupts state on 2-phase negative recovery | `negative_recovery_failed` | `MJG-05`, `LH-09` |

### 3.3 Stage 4 Empirical Selection Rules (Zero Fantasy Points)
In Task `38`, we implement and sequentially benchmark `O1`, `O2`, and `O3` inside `rnd/isotope_bakeoff/w2_oracle_pocs/` against real GNU Emacs 32.0.50 (`artifacts/oracle/install/bin/emacs`) on `3` real modules (`Core_Values_GC`, `Coding_Mule`, `Buffer_Text_Markers` over `1.30 MiB` `emacs/src/xdisp.c`) + the `8` planted-bad Blood 0.0.22 PoCs (`nice -n 19`, `BLOOD_JOBS=1`, `3-5` runs/fixture):
- **Hard Disqualification Criteria for `O1..O3`:**
  1. Fails to catch `8/8` (`100%`) of planted-bad module PoCs (`planted_defects_caught < 8`) -> **DISQUALIFIED**.
  2. Fails `ref_good_module` (false positive on honest candidate) -> **DISQUALIFIED**.
  3. Non-deterministic (`run1 != run2`) or disagrees with fresh `-Q --batch` Emacs 32 on any Open/Holdout/Metamorphic checkpoint -> **DISQUALIFIED**.
  4. Ingestion/parse overhead exceeds `5.0%` of measured kernel time on `50k`-op real-corpus `Buffer_Text_Markers` / `Coding_Mule` workload -> **DISQUALIFIED**.
- **Empirical Ranking Among Qualified Oracle Architectures:**
  1. Lowest Blood 0.0.22 ingestion/parse overhead `%` and highest OFF `<= 1.0%` measurement signal-to-noise (lowest run-to-run CV%).
  2. Tightest anti-clock-spoofing margin & lowest Emacs 32 timing drift/contamination error.
  3. Lowest sequential session wall time + cleanest raw-byte (`0x80..0xFF`) and heterogeneous `L4..L6` expressiveness.

### 3.4 Isolated PGTK 32.0.50 Oracle & Unbiased Neon Pack Contract (Ready for Stage 5 Slicing)
- **PGTK Oracle Build (out-of-tree, strictly read-only `emacs/`):**
  `artifacts/oracle/build-pgtk/` -> `artifacts/oracle/install-pgtk/` configured with `--with-pgtk --without-compress-install --with-native-compilation=no` (sequential `nice -n 19 make -j1`), verified live under fail-closed `env -u WAYLAND_DISPLAY -u DISPLAY -u XDG_SESSION_TYPE GDK_BACKEND=x11 xvfb-run -a -s "-screen 0 1280x800x24"` asserting `(eq (window-system) 'pgtk)` and `x-export-frames` PNG/SVG output parity.
- **Unbiased Competing Neon Pack Contract (`NEON_PACK_BRIEF_CONTRACT.v1`):**
  Every module battle spawns 3 competing `Gemini Neon (High)` architects receiving byte-identical Open fixtures, opaque facade contract, direct pointers to primary sources (`emacs/src/*.c`, `blood-lang/SKILL.md` + stdlib), 3 orthogonal optimization charters (zero prescribed algorithms, verified by an automated anti-bias brief linter), and a read-only `seam_revision_proposal.yaml` channel feeding the Mid-Wave (`L3`) and Post-W2 (`L6`) Glue Revision Gates.
