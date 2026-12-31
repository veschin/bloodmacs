# Contract-Driven Differential Reverse Engineering (Best Practice)

**Status:** Active Reference Methodology (Bloodmacs V2+)
**Scope:** Systematic parity auditing and gap discovery against upstream **GNU Emacs 32.0.50** (`emacs/src/*.c`) using low-cost parallel worker models (`Gemini Helium (Low)`) paired with a deterministic Oracle-vs-Target differential judge.

---

## 1. Why Surface Audits Fail (Problem Statement)

Traditional rewrite audits check static registration (`1,515/1,515 DEFUN`s present, matching arities, zero trivial stubs) and upstream batch unit tests (`461/461` ERT). Those gates are necessary, but they leave massive blind spots:

1. **Upstream test blind spots:** GNU Emacs's own ERT suite (`emacs/test/`) runs largely in `--batch` and barely exercises interactive redisplay (`xdisp.c`: 39,911 LOC), keyboard/command loops (`keyboard.c`: 15,302 LOC), live minibuffer overlays/resizing (Vertico), code-folding invisibility, or incremental PTY streaming (`bdoom sync`).
2. **Visual code-review hallucinations:** Asking an LLM to "read `emacs/src/foo.c`, list features, and check our implementation by eye" produces false green checkmarks whenever a mechanism exists in code but misfires at runtime (e.g., flushing stdout only at CLI argument boundaries instead of per-print, or falling back from `posix_spawn` to `fork()` + `sleep_ms(1)` on separate stdout/stderr pipes).
3. **Cross-file interaction bugs:** Real user workflows traverse 4–6 subsystems simultaneously (`minibuf` -> `keymap` -> `keyboard` -> `overlay`/`intervals` -> `window`/`xdisp`). Per-file prose checklists miss seam failures.

---

## 2. Core Methodology (6-Step Deductive Pipeline)

Adapted with key practices from **REA (`morluto/rea`, Reverse Engineer Anything)** — specifically *behavior-first tracing*, *summary-first slicing*, *explicit blind-spot accounting (`Evidence v2`)*, and *reproducible session harnesses* — tailored to open-source reference engines where both C source and a live reference binary exist:

```
[Live Pain Scenarios] ──(1. Behavior-First Trace)──▶ Hot C Files & Branches
                                                            │
                                          (2. Zero-Token Summary-First Slicer)
                                                            ▼
                                            Compact C Slices (~600-800 LOC)
                                                            │
                              ┌─────────────────────────────┴─────────────────────────────┐
                              ▼ (3. Blind Parallel Extraction: Gemini Helium Low)         ▼
                     Worker #1..N (NEVER reads Bloodmacs code; outputs strict JSON probes)
                                                            │
                                          (4. Oracle Self-Calibration Gate)
                                                            ▼
                   Run every probe on Oracle GNU Emacs 32.0.50 FIRST
                   ├── Fails / mismatches Oracle ──▶ INVALID_PROBE (discarded; 0% false positives)
                   └── Valid on Oracle ───────────▶ (5. Differential Judge: Oracle vs Bloodmacs)
                                                            │
                     ├── MATCH ───────────────────▶ Verified parity (graduates to regression guard)
                     └── GAP (Semantic / Stream / Perf / UI)
                                                            │
                                          (6. Root-Cause Clustering + Evidence v2)
                                                            ▼
                   Defect Classes + Explicit Coverage Map (Batch / PTY / Uncovered)
```

### Deductive Rules per Original Emacs File

Given an arbitrary upstream C source file `F` in `emacs/src/`:

1. **Prioritize by observed runtime behavior (`behavior-first`):** Never audit 321,886 LOC alphabetically. First capture traces of failing/slow real-world scenarios to identify hot C files, primitives, hooks, and text/overlay properties.
2. **Deterministic zero-token slicing (`summary-first`):** A deterministic script extracts a branch/DEFUN map and splits `F` into self-contained slices (`~1 slice per 2,500 raw LOC`, condensed to `600–800 LOC`, ~15–22% of raw size), recording explicitly which branches are included vs omitted.
3. **Blind cheap-model contract mining:** Each slice is assigned to an independent parallel worker on a lightweight model (`Gemini Helium (Low)`). The worker **never reads Bloodmacs code**; it reads only the Emacs C slice and emits `18–20` formal behavioral contracts with self-contained runnable probes in strict JSON.
4. **Oracle self-calibration (0% false-positive guarantee):** Every probe runs on frozen `artifacts/oracle/install/bin/emacs` FIRST. If a probe syntax-errors, crashes, times out, or fails its own expected assertions on Oracle GNU Emacs 32.0.50, it is automatically discarded as `INVALID_PROBE`. Cheap-model mistakes reduce recall only — they can **never** inject false defects.
5. **Three-track differential execution:** Valid probes run sequentially (`nice -n 19`, `BLOOD_THREADS=1`) on both Oracle and Bloodmacs across three judge tracks (Section 3).
6. **Root-cause clustering & explicit blind-spot reporting (`Evidence v2`):** Confirmed failures are clustered by root cause into whole-class engineering fixes. Every audited file records three separate counters: **Batch-covered**, **PTY-interactive-covered**, and **Uncovered (out of scope)** — eliminating "100% green batch hides broken UI" illusions.

---

## 3. The Three Verification Tracks

| Track | Harness | What It Catches | Mandatory Anti-Masking Rule |
|---|---|---|---|
| **Track 1: Batch Semantics** | `-Q --batch --eval` wrapped in `condition-case` + `prin1` | Return values, side effects, edge-case flags, error symbols, collection types | Test negative/error cases explicitly (`expect_error: true`) |
| **Track 2: PTY Streaming & Load Timing** | Real PTY chunk arrival timestamps (`first_ms`, `spread_ms`) + tight-loop wall-clock ratio | Buffered `--batch` stdout bursts, slow subprocess spawn/poll loops (`call-process` pipe/stderr variants) | **NEVER** use `(sleep-for ...)` between prints to test streaming (`sleep-for` flushes stdio and masks buffering); use real external work (e.g., `/bin/sleep` subprocess or CPU loop) |
| **Track 3: Interactive PTY Screen & Input** | Live `80x24` `-Q -nw` PTY with VT100 virtual screen grid + deterministic keystroke replay | Overlays (`before-string`/`after-string`), `invisible` ellipsis / folding, `display` property, dynamic `resize-mini-windows`, `minibuffer-setup-hook`, `post-command-hook`, `C-g` abort, keymap precedence | Set up clean buffer without blocking `--eval`; trigger interactive prompts via bound keys in `keys`; verify `expect_present`/`expect_absent` on Oracle's rendered VT100 grid first |

---

## 4. Measured Economics & Linux-Core Sizing

### Measured Per-Slice Baseline (`Gemini Helium (Low)`)

| Slice | Track | Raw C, LOC | Condensed Slice, LOC | Contracts | Valid on Oracle, % | Worker Time, s | Fresh Input, k tok | Output, k tok |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `minibuf.c` (PoC A) | Track 1 (`--batch`) | 2,771 | 607 | 20 | 100 | 18 | 33.9 | 4.6 |
| `callproc.c` + `print.c` (PoC B) | Track 1 + Track 2 (`PTY` stream/perf) | 5,343 | 779 | 18 | 100 | 22 | 65.4 | 4.9 |
| `xdisp.c` (PoC C1) | Track 3 (interactive `PTY` grid) | 39,911 | 613 | 10 | 90 | 14 | 43.3 | 3.2 |
| `keyboard.c` + `minibuf.c` (PoC C2) | Track 3 (interactive `PTY` grid) | 18,073 | 612 | 10 | 80 | 16 | 15.0 | 3.9 |
| **Planning Norm per Slice** | **All 3 Tracks** | **2,500** | **650–700** | **15–20** | **85–100** | **18–20** | **40–50** | **4.2–4.7** |

*(Prompt-cache reads add ~52–97k cached tokens per worker. On Track 3 PoC C, Oracle self-calibration automatically filtered 3/20 noisy interactive probes with 0% false positives, while cursor-position diffing immediately surfaced real minibuffer-overlay cursor placement divergences on `XD-09` and `KM-03`.)*

### Full Active Linux-Core Wave Sizing (`80` C Files, `10` Parallel Workers)

| Wave | C Files | Raw C, LOC | DEFUNs | Slices (Helium Tasks) | Est. Contracts | Fresh Input, M tok | Output, k tok | Wall Time (Gen + Judge), min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Wave 0:** Hot interactive / IO / display core | 14 | 111,237 | 352 | 52 | 988 | 2.60 | 244.4 | 5 |
| **Wave 1:** Remaining interactive / editor / OS | 22 | 77,207 | 446 | 45 | 855 | 2.25 | 211.5 | 4 |
| **Wave 2:** Remaining Linux core | 44 | 133,442 | 717 | 75 | 1,425 | 3.75 | 352.5 | 7 |
| **Total (100% Linux Core)** | **80** | **321,886** | **1,515** | **172** | **3,268** | **8.60** | **808.4** | **16** |

**Key takeaway:** Discovery across the entire 321k-LOC Linux C engine costs ~16 minutes and ~8.6M low-tier input tokens. The real bottleneck is **triaging and fixing** discovered defect classes — therefore always execute wave-by-wave (`Wave 0 -> cluster & fix -> graduate to permanent regression guard -> Wave 1 -> Wave 2`), never all 172 slices in one dump.

---

## 5. Architectural Boundaries & Non-Goals

- **Single-threaded Emacs parity ceiling:** Upstream GNU Emacs executes Elisp and redisplay on a single main thread (cooperative threads with a global lock). This methodology catches every case where Bloodmacs is slower, blocks worse, or ignores `C-g` compared to GNU Emacs; moving heavy work off the main thread altogether is a separate post-parity architectural layer.
- **No per-package hacks:** Every confirmed gap from a real user workflow (e.g., Vertico, folding, `bdoom sync`) MUST be traced back to its generic Emacs C-primitive or display/command-loop contract and fixed for vanilla GNU Emacs 32.0.50 parity.
- **Host resource discipline:** Cheap-model contract mining runs in parallel (`8–10` workers), while differential judge runs and Blood builds remain strictly sequential and lowest-priority (`nice -n 19`, `BLOOD_THREADS=1`).
