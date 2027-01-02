# Wave W2 Phase 0 — Stage 2a Research (Track A): Executable Real GNU Emacs 32.0.50 Module Oracle, Apples-to-Apples Measurement & Layered Contracts

- **Task:** `34` (`W2-P0 Stage 2a — Research Track A`)
- **Date:** `2027-01-02`
- **Scope:** Research questions `RQ-O1` through `RQ-O5` from `docs/arch/isotope/w2_p0_stage1_analytics.yaml`, targeting the transition from W0's `0 / 482` non-executable observational X-Ray summaries and W1's synthetic C-oracle FNV-1a spin-loop (`scripts/bakeoff/extract_glue_fixtures.py`) to an honest, bit-exact, executable real-Emacs-32.0.50 module oracle across all `14` Isotope V5 modules (`L0..L6`).
- **Primary Evidence Grounding:** `docs/arch/isotope/w2_p0_stage1_analytics.yaml`, `docs/arch/isotope/module_ownership_map.yaml`, `docs/arch/isotope/W2_HANDOFF_CONTEXT.md`, `e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.json`, `scripts/bakeoff/judge.py`, `scripts/bakeoff/extract_glue_fixtures.py`, `rnd/isotope_bakeoff/glue/winner_skeleton/`, `scripts/e2e_xray/scenarios/`, `scripts/e2e_xray/c_abi_probe/isotope_abi_probe.c`, `artifacts/oracle/install/include/emacs-module.h`, and live read-only scout probes executed against pinned `artifacts/oracle/install/bin/emacs` (`GNU Emacs 32.0.50`, commit `6e3df2a4b3e9`).

---

## 1. Research Methodology, Pre-Registered Evaluation Axes & Read-Only Scout Probes

### 1.1 Pre-Registered Evaluation Axes (Defined Before Evaluating Candidates)

Every executable oracle candidate (`M-A` through `M-E`) is evaluated against eight fixed, non-compensatory engineering axes established prior to candidate comparison:

1. **Semantic Fidelity to Real GNU Emacs 32.0.50:** Ability to enforce true Emacs 32 C-primitive edge semantics rather than simplified approximations (62-bit fixnum/bignum overflow boundaries, raw non-UTF-8 codepoints `0x3FFF80..0x3FFFFF` and multibyte raw-byte merges, sticky text properties, `itree` empty-overlay EOF rules and `evaporate`, 2-char `b`/`c` comment flags in `parse-partial-sexp`, greedy `\{m,n\}?` regex matching, `emacs_env_32` GC rooting and non-local exits, and exact error symbols on negative inputs).
2. **Resistance to W1-Style Synthetic Hash Theater:** Elimination of synthetic spin-loops (`extract_glue_fixtures.py` mixing a 4 KiB byte array via FNV-1a over 15M rounds) in favor of real corpora (`emacs/src/xdisp.c`, `emacs/lisp/subr.el`, `emacs/lisp/emacs-lisp/seq.el`, real raw-byte files, real gzip/XML/JSON/SQLite payloads, real `.elc` bytecode, real `.so` C-ABI v32 binaries) and verifiable multi-step domain state transitions.
3. **Apples-to-Apples Timing, GC, RSS & Syscall Fairness vs GNU Emacs 32.0.50:** Clean separation of Emacs cold process startup, Elisp loop dispatch (`.el` vs `.elc` vs `.eln`), GC accounting, and Blood 0.0.22 fixture-parse cost so neither Blood PoCs nor Emacs 32 receive artificial advantages.
4. **Blood 0.0.22 Ingestion Overhead & `caps: []` Ergonomics:** Ingestion/decoding overhead kept strictly `< 5%` of measured workload time with zero DOM allocation spikes, raw-byte safety (no UTF-8 loss), and compatibility with `winner_skeleton/`'s `caps: []` pure-package boundary (`app` performs file I/O once and passes immutable `[u8]` views into `pkg_l*`).
5. **Cross-Layer Contract Propagation (`L0 -> L1 -> L2 -> L3 -> L4 -> L5 -> L6`):** Ability for lower-layer winners (`L0 Core_Values_GC`, `L1 Coding_Mule`, `L2 Buffer_Text_Markers`, `L3 TextProps_Overlays`) to lock concrete memory/view layouts for upper-layer battles while keeping identical Open and Holdout inputs/outputs across all competing Neon architects inside each module.
6. **Heterogeneous Module Support (`NativeCodecs_Data` & `FFI_DynamicModules`):** Clean separation of pure-Blood compute codecs (`json.c`, `decompress.c`, `fns.c` crypto hashes, `lcms.c`) from pinned C-library FFI adapters (`treesit.c`, `sqlite.c`, `xml.c`, `gnutls.c`, `dbusbind.c`, `sound.c`), PGTK-gated `image.c`, and live compiled ELF `.so` C-ABI v32 dynamic modules (`dynlib.c`, `emacs-module.c`).
7. **Metamorphic Anti-Memorization & Anti-Cheat Strength:** Resistance to open-only lookup tables, dead-code elision, hardcoded seed shortcuts, uncollected bump-allocation tricks, and silent error swallowing, while maintaining 100% deterministic reproducibility for audit replays.
8. **Engineering Effort & Operational Tractability Across 14 Modules:** Shared framing schema, reusable Elisp reference driver template, and bounded judge execution time under strictly sequential, lowest-priority local runs (`nice -n 19`, `BLOOD_JOBS=1`, `BLOOD_THREADS=1`).

---

### 1.2 Read-Only Scout Probes (Verbatim Observed Measurements & Exact Commands)

Before designing or comparing oracle architectures, three read-only scout probes were executed sequentially (`nice -n 19`, closed `stdin`, 5 runs per timed benchmark) against pinned `artifacts/oracle/install/bin/emacs` and existing repository artifacts.

#### Scout Probe 0 — Host Binary ELF Symbols, Kernel Tracing Restrictions, Real Corpus Sizes & W0 Fixture Audit

Exact inspection command:
```sh
readelf -h artifacts/oracle/install/bin/emacs | grep -E "Type:|Machine:"
readelf --dyn-syms -W artifacts/oracle/install/bin/emacs | awk '$8 ~ /^F[a-z]/ {c++} END {print c+0}'
readelf --syms -W artifacts/oracle/install/bin/emacs | awk '$8 ~ /^F[a-z]/ {c++} END {print c+0}'
stat -c "%s %n" emacs/src/xdisp.c emacs/lisp/subr.el emacs/lisp/emacs-lisp/seq.el artifacts/benchmarks/isotope_abi_probe.so
cat /proc/sys/kernel/perf_event_paranoid /proc/sys/kernel/yama/ptrace_scope
```

Verbatim observed findings:

| Verified Host / Artifact Property | Observed Value | Architectural Implication |
|---|---:|---|
| Oracle ELF binary type (`artifacts/oracle/install/bin/emacs`) | PIE x86-64 (`DYN`) | Position-independent executable; not built with `-rdynamic` for `F*` |
| `.dynsym` exported `F*` C-primitives | `0` | **Hard eliminator for `LD_PRELOAD`:** `0 / 1,516` `F*` primitives can be interposed via PLT/GOT |
| `.symtab` local/global `F*` symbols | `2,197` | Present in unstripped binary, but internal calls bypass dynamic linker |
| `emacs/src/bytecode.c` `DEFINE(B*, ...)` opcodes / direct `F*` refs | `163` / `65` | `83` `byte-opcode` primitives bypass `S*` subr dispatch in `.elc`/`.eln` |
| `/proc/sys/kernel/perf_event_paranoid` | `2` | Unprivileged `perf` / eBPF uprobes blocked without `CAP_BPF`/`CAP_PERFMON` |
| `/proc/sys/kernel/yama/ptrace_scope` | `1` | `ptrace` restricted to direct child processes only |
| Real corpora on disk (`xdisp.c` / `subr.el` / `seq.el` / `isotope_abi_probe.so`) | `1,303,148` / `339,754` / `26,035` / `16,352` B | Ready immutable real inputs inside repo |
| Installed host Tree-Sitter `.so` grammars (`/usr/lib/libtree-sitter*.so`) | `5` grammars (`c`, `lua`, `markdown`, `markdown-inline`, `query`) | Live `libtree-sitter.so.0.26` + `libtree-sitter-c.so.15.0` available offline |
| W0 `e2e_fixtures/` footprint & partition | `482` JSON files (`15 MiB`), `36` Open + `25` Holdout unique `source_id`s (`0` overlap) | `0 / 482` contain replayable op-streams or `expected_digest`; all are observational summaries |
| W1 `winner_skeleton` Blood 0.0.22 baseline (`W1_glue_verdict.yaml`) | `27,352` KiB RSS, `-1.642%` OFF, `+12.177%` ON | Establishes Blood workspace RSS floor (`26.7 MiB`) vs Emacs `.pdmp` (`46.4 MiB`) |

#### Scout Probe 1 — Emacs 32.0.50 Cold Boot Floor vs Real `emacs/src/xdisp.c` Steady-State C-Primitive Timing & `.el`/`.elc`/`.eln` Loop Dispatch Tax

Exact commands (each executed 5 times sequentially with `nice -n 19` and `os.wait4` for exact per-process `ru_maxrss`; `strace -c` executed separately for cold boot syscall count):
```sh
# Probe 1A (5 runs): cold startup floor
nice -n 19 artifacts/oracle/install/bin/emacs -Q --batch --eval '(princ "ok")'
strace -c artifacts/oracle/install/bin/emacs -Q --batch --eval '(princ "ok")'

# Probe 1B (5 runs): real 1.30 MiB emacs/src/xdisp.c (load + 200 edits w/ 8 markers + 212 parse-partial-sexp + full-file ^DEFUN regex + 50 narrow replace-match)
# Probe 2A (5 runs): isolated .el vs .elc vs .eln on 1M empty loop, 1M char-after, and 50k equal hash-table + 1M ephemeral cons churn
```

Verbatim observed medians (5 runs each):

| Workload / Measurement | Mode | Median Wall (ms) | Per-Op Cost (ns) | GC Inside Window (ms / runs) | Peak RSS (KiB) | Syscalls | Deterministic Verification |
|---|---|---:|---:|---:|---:|---:|---|
| Cold boot `(princ "ok")` | `.pdmp` | `16.102` (min `14.946`, max `19.235`) | — | `0.00 / 0` | `47,536` | `1,389` | `ok` (5/5) |
| Full Probe 1B subprocess (loads `bytecomp`+`json`, runs both interp & bc) | subprocess | `70.658` | — | — | `52,512` (`+4,976` delta) | — | `5/5` identical |
| Real `xdisp.c` (`1.30 MiB`) `insert-file-contents` | `.elc` | `1.475` | — | — | `52,512` | — | `1,303,148` B |
| Real `xdisp.c` 200 edits + 8 live markers (`insertion-type t`) | `.elc` | `0.212` | `1,060` | — | `52,512` | — | 8 marker offsets exact |
| Real `xdisp.c` 212 incremental `parse-partial-sexp` (300 lines) | `.elc` | `0.089` | `420` | — | `52,512` | — | `ppss_calls = 212` |
| Real `xdisp.c` full-buffer `re-search-forward "^DEFUN..."` | `.elc` | `1.806` | — | — | `52,512` | — | `defun_cnt = 24` |
| Real `xdisp.c` 50 narrowed `replace-match` (`\bstruct\b`) | `.elc` | `0.121` | `2,420` | — | `52,512` | — | `rep_cnt = 50` |
| Real `xdisp.c` 4-phase core work total (`edit+ppss+re+repl`) | `.el` / `.elc` | `2.226` / `2.230` | — | `3.707` / `3.733` (in load+hash) | `52,512` | — | `sha256[0..16] = 46c49450d97691d1` (interp==bc, 5/5) |
| Empty loop (`1,000,000` iters) | `.el` (interp) | `60.811` | `60.81` | `0.00 / 0` | `62,908` | — | `1000000` |
| Empty loop (`1,000,000` iters) | `.elc` (bytecomp) | `5.499` | `5.50` | `0.00 / 0` | `61,780` | — | `1000000` (`11.1x` vs `.el`) |
| Empty loop (`1,000,000` iters) | `.eln` (native) | `2.131` | `2.13` | `0.00 / 0` | `61,976` | — | `1000000` (`28.5x` vs `.el`; compile `193.44 ms`, `17,040 B`) |
| `char-after` (`1,000,000` calls) | `.el` (interp) | `102.911` | `102.91` | `0.00 / 0` | `62,908` | — | identical |
| `char-after` (`1,000,000` calls) | `.elc` (bytecomp) | `18.624` | `18.62` | `0.00 / 0` | `61,780` | — | `5.53x` vs `.el` |
| `char-after` (`1,000,000` calls) | `.eln` (native) | `14.359` | `14.36` | `0.00 / 0` | `61,976` | — | `1.30x` vs `.elc` (`~12.2 ns/op` pure C/bounds work) |
| `Core_Values_GC` churn (`50k` equal HT + `10k` lookup + `1M` ephemeral conses) | `.el` (interp) | `173.001` | — | `14.55 / 3` | `62,908` | — | `[50000, 10000, 2599000000]` |
| `Core_Values_GC` churn (`50k` equal HT + `10k` lookup + `1M` ephemeral conses) | `.elc` (bytecomp) | `42.411` | — | `12.53 / 3` | `61,780` | — | `4.08x` vs `.el` |
| `Core_Values_GC` churn (`50k` equal HT + `10k` lookup + `1M` ephemeral conses) | `.eln` (native) | `37.808` | — | `12.46 / 3` | `61,976` | — | `1.12x` vs `.elc` (GC identical: `12.46 ms`) |

**Key Empirical Insights from Scout Probe 1:**
1. **Startup-floor distortion is catastrophic on unscaled workloads:** Real `xdisp.c` editing/regex/syntax took **`2.230 ms`**, which is **`7.2x` smaller** than Emacs 32's **`16.102 ms`** cold boot and **`31.7x` smaller** than full subprocess wall time (`70.658 ms`). Comparing subprocess wall time against a fast Blood binary booting in ~1 ms creates pure measurement theater.
2. **Elisp loop dispatch vs C-primitive time is sharply bimodal:** On coarse C-primitives (`re-search-forward`, `parse-partial-sexp`, `insert-file-contents`), interpreted `.el` and byte-compiled `.elc` are statistically indistinguishable (`2.226 ms` vs `2.230 ms`). On fine-grained micro-primitives (`char-after`, `car`, `gethash`), interpreted `.el` adds **`~55–88 ns/op`** (`4x–11x` distortion), whereas `.elc` reduces loop overhead to **`5.50 ns/iter`** and `.eln` reduces it to **`2.13 ns/iter`** (leaving `.eln` only `1.12x–1.30x` ahead of `.elc` on real `char-after` and `Core_Values_GC` churn).
3. **GC placement can silently invert per-phase timings:** In Probe 1B, `gc_ms` (`3.733 ms`) exceeded the sum of the 4 edit/search phases (`2.230 ms`) because GC triggered during `insert-file-contents` and `secure-hash`. Every timed phase MUST explicitly force `(garbage-collect)` before entering the steady-state window and record `(gc_runs, gc_ms)` exclusively inside the timed window.

#### Scout Probe 2 — `Coding_Mule` Raw-Byte Roundtrip, `NativeCodecs_Data` Subsystems, `FFI_DynamicModules` C-ABI v32 & Fixture Framing Cost

Verbatim observed medians (5 runs each, byte-compiled `lexical-binding: t`, `nice -n 19`, `artifacts/oracle/install/bin/emacs -Q --batch`):

| Module / Subsystem | Real Workload & Corpus | Median Steady-State (ms) | Throughput / Size | Deterministic Output Contract |
|---|---|---:|---|---|
| `Coding_Mule` | `40x` `9,984 B` mixed UTF-8 + all 128 raw bytes (`0x3FFF80..0x3FFFFF`) `no-conversion`->`utf-8-unix` + `string-width` + `400x` `ucs-normalize-NFC-region` | `9.903` | `~400 KiB` transcoded + `13.6 KiB` NFC | `wsum = 12840`, `nfc_len = 13600`, `sha256[0..16] = 123bb9c39823ad33` (`5/5`) |
| `NativeCodecs_Data` — JSON (`json.c`) | `1,550` real records from `emacs/lisp/emacs-lisp/seq.el` (`2,884,216 B` single-line JSON): `json-serialize` / `json-parse-string` | `1.644` (ser) / `6.579` (parse) | `1,754 MiB/s` ser / `438 MiB/s` parse | `plen = 1550`, `sha256[0..16] = 34295a21ab57227e` (`5/5`) |
| `NativeCodecs_Data` — Zlib (`decompress.c`) | `400x` real 644 B gzip -> 5,109 B XML catalog (`2.04 MiB` output) | `1.573` | `1,299 MiB/s` | `xml_bytes = 5109` |
| `NativeCodecs_Data` — LibXML (`xml.c`) | `100x` real 5,109 B XML catalog -> Elisp DOM (`511 KiB` XML) | `5.841` | `87.5 MiB/s` | `xml_children = 80` |
| `NativeCodecs_Data` — SQLite (`sqlite.c`) | `5x` in-memory 500-row tx INSERT + 20-row ROLLBACK + `SUM` | `2.456` | `2,600` rows + `5` rollbacks | `sql_sum = 251250` |
| `NativeCodecs_Data` — GnuTLS (`gnutls.c`) | `200x` `AES-256-CBC` encrypt+decrypt + `HMAC-SHA256` on 1 KiB | `0.457` | `400 KiB` crypto + `200` MACs | roundtrip exact |
| `NativeCodecs_Data` — Tree-Sitter (`treesit.c`) | `treesit-parser-create 'c` on `1.30 MiB` `emacs/src/xdisp.c` + `function_definition` query | `125.460` (parse) / `20.020` (query) | `10.4 MiB/s` parse | `root = translation_unit`, `837` children, `405` captures |
| `FFI_DynamicModules` (`isotope_abi_probe.so`) | `module-load` + `20k` `vec-sum-and-scale` + `20k` `str-upper` + `2,000` `user_ptr` + `100` `non_local_exit_signal` + GC | `0.043` (load) / `7.753` (`42.1k` calls) | `~184 ns/ABI call` | `abi_ver = 32`, `fin_delta = 2000`, `sig_ok = 100`, `sum_acc = 900000`, `u_acc = 380000` |
| Framing Probe (`50,000` real ops: insert 48B, delete, put-prop, ppss, regex) | JSON (`3,343,759 B`) vs JSONL (`3,343,749 B`) vs Compact 16 B binary + raw slab `BOP1` (`1,280,016 B`) | Emacs `json-parse-buffer`: `12.103` vs Emacs `.elc` binary scan: `2.731` | Binary is **`2.61x` smaller** and **`4.43x` faster** to decode in Emacs (`14.12 ms` vs `8.57 ms` in Python) | Zero-copy `[u8]` slice indexing in Blood 0.0.22 (`0` DOM heap allocs) |

---

## 2. Deep Comparative Evaluation of 5 Executable Oracle Methods (`M-A` through `M-E`)

### 2.1 Method `M-A`: Live Emacs 32 Operation-Log Capture & Replay Streams

- **Mechanism:** Instrument real E2E Emacs 32.0.50 sessions (`scripts/e2e_xray/scenarios/*.el` operating on `emacs/src/xdisp.c`, `emacs/lisp/subr.el`, `3 MiB` JSON, real raw bytes, `.elc` bytecode, compiled `.so` C-ABI v32) at the Elisp scenario/wrapper boundary to emit canonical operation transcripts (binary `BOP1` or JSONL op-streams) paired with Emacs-computed step-by-step golden outputs and rolling checkpoint digests. Both Open (`36` W0 sources) and Globally Hidden Holdout (`25` W0 sources) become immutable replay streams. Competing Blood 0.0.22 PoCs replay the exact operation stream and match every golden checkpoint.
- **Fit & Strengths:**
  - Directly grounds operation distributions in real Doom/GNU Emacs sessions (`97.2%` edit locality within `256 B`, `48.1 B` avg insert, `583k` `parse-partial-sexp` calls, `98.2%` ephemeral cons death from `GLOBAL_ARCHITECTURE_ATLAS.json`).
  - Completely decouples replay speed from Emacs's `16.102 ms` startup floor during multi-run candidate evaluation.
  - Naturally supports raw non-UTF-8 byte payloads (`0x80..0xFF`) when serialized as binary records + raw payload slab rather than JSON strings.
- **Failure Modes:**
  1. **Capture Blindness on Byte-Opcoded Primitives (W0 Verified Trap):** Blanket `advice-add` in GNU Emacs 32.0.50 segfaults in `subr--trampoline-*.eln` AND silently misses all `83` `byte-opcode` primitives (`car`, `cdr`, `point`, `goto-char`, `insert`, `delete-region`, `set-marker`, `narrow-to-region`, `char-after`) when called from compiled `.elc`/`.eln` Doom packages! Recording via Elisp advice captures an incomplete, distorted trace.
  2. **No Built-In Apples-to-Apples Emacs 32 Baseline:** The captured whole-scenario Emacs wall time includes loading 100+ `.elc` packages, `git` subprocesses, and unrelated modules — it cannot serve as an honest per-module Emacs 32 speed/RSS floor (`MJG-03` remains open unless Emacs ALSO replays the exact isolated op-stream!).
  3. **Static-Stream Overfitting & Memorization:** Frozen Open/Holdout streams with single end-of-file digests allow lookup-table shortcuts or parameter-specific heuristics unless combined with multi-checkpoint chaining and unseen metamorphic mutations.
  4. **State-Space Explosion on Complex Modules:** Capturing every `cons`/`car`/`cdr` (`68.0M` conses in W0!) or every `ElispVM_Eval` bytecode step as an external op-log produces gigabytes of I/O where fixture reading dominates kernel time.

---

### 2.2 Method `M-B`: Live Differential Subprocess Oracle

- **Mechanism:** For every Open fixture, Holdout fixture, and randomized metamorphic mutation, the judge spawns `artifacts/oracle/install/bin/emacs -Q --batch` on the fly with the exact fixture input, captures live stdout/exit-status/error-symbol/state-digest from Emacs 32.0.50, spawns the Blood 0.0.22 candidate on the same input, and performs live bit-exact differential comparison.
- **Fit & Strengths:**
  - **Highest semantic truth guarantee:** Zero stale golden files, zero divergence between specification and reference implementation; any newly added edge case or randomized mutation gets an exact Emacs 32.0.50 answer immediately.
  - Immune to pre-baked fixture drift when updating error contracts or adding negative fault probes.
  - Ideal backend for `FFI_DynamicModules` (loading unseen compiled `.so` probes) and `ElispVM_Eval` (running arbitrary `.el`/`.elc` expressions live).
- **Failure Modes:**
  1. **Catastrophic Process-Boot Fairness Trap (Verified in Scout Probe 1A/1B):** Spawning `emacs -Q --batch` adds **`16.102 ms`**, **`47,536 KiB` RSS**, and **`1,389` syscalls** per invocation. Comparing subprocess wall time against a Blood binary booting in ~`1 ms` gives Blood a fake **`7x–31x`** speedup on `2–10 ms` real workloads, violating `bloodmacs-bench` Rule 2 and hiding slow Blood algorithms!
  2. **Sequential Judge Latency Explosion:** Running 14 modules × 3 competing Neons × (5 Open + 5 Holdout + 5 metamorphic) × 5 timed runs × 2 modes (OFF/ON) would trigger thousands of live Emacs subprocesses unless oracle outputs are computed once per fixture/seed and cached by content SHA-256.
  3. **Non-Determinism Leakage Into Live Diffs:** Live Emacs outputs containing PIDs, temp paths, `(current-time)`, `random` (`ox-html`), hash-table iteration order under ASLR/GC addresses, or `dbus-get-unique-name` cause false parity failures unless strictly canonicalized.
  4. **Unable to Isolate Sub-Module C-Primitive Timing Without an In-Process Driver:** Running whole `.el` scripts as black-box subprocesses still mixes package loading, Elisp loop interpretation, and GC with the target module's C-primitives.

---

### 2.3 Method `M-C`: Hybrid Real-Corpus Dual-Driver Harness

- **Mechanism:** Construct shared, immutable **Real-Corpus Workload Packs** (`e2e_fixtures/exec/{open,holdout}/<module_id>/`) anchored strictly to W0's globally disjoint `36` Open / `25` Holdout `source_id` split (`0` cross-module overlap). Each workload pack contains:
  1. **Real corpus slice(s)** (verbatim slices of `emacs/src/xdisp.c`, `emacs/lisp/subr.el`, `emacs/lisp/emacs-lisp/seq.el`, real raw-128+UTF-8 byte blobs, real gzip/XML/JSON/SQLite schemas, real `.elc` modules, or real compiled `.so` probes),
  2. **Compact binary op-stream (`BOP1`)** — fixed 16-byte little-endian records `(u8 op, u8 flags, u16 sub_id, u32 a0, u32 a1, u32 a2)` + contiguous raw payload slab (eliminating JSON parse bloat and preserving raw bytes `0x80..0xFF` losslessly), OR direct real `.el`/`.elc` payloads for `ElispVM_Eval` / `Observability_Dump`,
  3. **Frozen golden semantic manifest & Emacs 32 steady-state baseline** produced by running a minimal **compiled `.elc` (and optional `.eln`) GNU Emacs 32.0.50 reference driver** over that exact `BOP1` pack — recording step-by-step checkpoint digests, exact return/error contracts, steady-state in-process `kernel_ms` (excluding cold boot and fixture load), `gc_ms`/`gc_runs`, `peak_rss_kib` (both absolute and delta above Emacs's `47,536 KiB` idle floor), and syscall delta.
  - Competing Blood 0.0.22 PoCs ingest the exact same `BOP1` pack via zero-copy `[u8]` slice indexing (`app` reads file once before timed kernel window; `pkg_l*` stays `caps: []`), execute real domain operations through `winner_skeleton/`'s `<T: TraceSink>` and `StepOutcome` seams, and emit matching multi-checkpoint digests + split-phase timings (`ingest_ms`, `kernel_ms`, `peak_rss_kib`).
- **Fit & Strengths:**
  - **Solves `MJG-01..MJG-05` simultaneously:** Bit-exact Emacs 32 semantic truth (`M-B` fidelity on pack generation), genuine real-corpus domain execution (zero synthetic FNV spin-loops), fair isolated steady-state timing (`2.731 ms` binary scan in Emacs `.elc`, `< 0.1 ms` zero-copy indexing in Blood), and explicit per-module Emacs 32 speed/RSS floors.
  - **Unified format across 14 modules:** Every module uses the same `BOP1` container header, split-phase `@@BAKEOFF@@` v2 contract, and judge verification pipeline, while choosing module-appropriate opcodes (`L0` cons/hash/bignum/weak-GC, `L2` gap/marker/narrow/undo, `L3` itree/props/regex/ppss, `L6` codecs/C-ABI).
  - **Scale-calibrated without synthetic filler:** Real workloads like `xdisp.c` (`2.230 ms` for 1 pass) are calibrated to `>= 50 ms` on Blood `--opt 3` by scaling real corpus passes/edits (e.g., `25x` realistic edit/search/ppss sessions across `xdisp.c` + `subr.el`) rather than padding with synthetic LCG/FNV loops.
- **Failure Modes:**
  1. **Driver Loop-Tax Asymmetry (Subtle Fairness Trap):** Even in compiled `.elc`, Emacs's `BOP1` binary decoder loop costs `2.731 ms` per `50,000` ops (`54.6 ns/op` to decode bytes + dispatch `cond`/`pcase`), whereas Blood decodes a 16-byte struct in `~1–2 ns/op`! If a workload executes `50,000` trivial `10 ns` ops (like `char-after`), Emacs spends `85%` of its time inside the Elisp `BOP1` decoder rather than the C-primitive, inflating Blood's apparent speedup! **Mitigation:** Pre-decode the `BOP1` op-stream into an Emacs vector/compiled bytecode sequence *during Phase 0 (untimed ingestion)* — OR compile the op-stream into a direct `.elc`/`.eln` function (`(defun run-pack ...)` with zero runtime opcode decoding!) before entering the timed Phase 2 steady-state window!
  2. **Over-Abstraction of Module Opcodes (Leakage Into Toy DSL):** If `BOP1` opcodes are designed carelessly as high-level synthetic abstractions (`op=STEP_HASH`) instead of 1:1 GNU Emacs C-primitives (`insert`, `delete-region`, `set-marker-insertion-type`, `narrow-to-region`, `parse-partial-sexp`, `re-search-forward`, `overlays-in`, `put-text-property`), `M-C` silently degrades back into W1 hash theater.
  3. **Fixed Holdout Memorization Risk if Used Alone:** Static Holdout `BOP1` files remain vulnerable to structural overfitting or subtle leakage unless paired with `M-E` unseen metamorphic Holdout mutations.
  4. **Authoring Effort Across 14 Modules:** Requires writing 14 clean, minimal Elisp reference drivers (one per module, ~80–150 LOC each) plus `BOP1` opcode specs; manageable if generated from one shared driver skeleton and staged wave-by-wave (`L0` first, then `L1..L6`).

---

### 2.4 Method `M-D`: Low-Level C-Boundary `LD_PRELOAD` / `ptrace` / `GDB` / `eBPF` Interception of `F*` C-Primitives

- **Mechanism:** Intercept C-primitive entries/exits (`Finsert`, `Fparse_partial_sexp`, `Fjson_parse_string`, `Fcar`, etc.) directly inside unmodified `artifacts/oracle/install/bin/emacs` via dynamic linker interposition (`LD_PRELOAD`), kernel uprobes (`eBPF`/`perf`), or debugger/tracer traps (`ptrace`/`GDB`), dumping exact C-level arguments and return `Lisp_Object` values to build zero-instrumentation capture/replay traces.
- **Fit & Strengths:**
  - Theoretically requires zero modifications to Elisp scripts and would observe every C function call if the host binary and kernel supported low-overhead interception.
- **Failure Modes (Empirically Disqualified on This Host):**
  1. **Hard Host Elimination #1 — `0 / 1,516` `.dynsym` Symbols (Verified in Scout Probe 0):** `readelf --dyn-syms -W artifacts/oracle/install/bin/emacs` contains **exact `0`** `F*` symbols. `LD_PRELOAD` PLT/GOT interposition intercepts **nothing** (`0%`).
  2. **Hard Host Elimination #2 — Kernel `perf_event_paranoid = 2` (Verified in Scout Probe 0):** Unprivileged `eBPF` uprobes and `perf` kernel probes are blocked by host security policy without root/`CAP_BPF`, violating non-bypass host discipline.
  3. **Bytecode-Opcode Blindness (`bytecode.c`):** `emacs/src/bytecode.c` implements `163` bytecode opcodes (`83` byte-opcoded primitives such as `car`, `cdr`, `point`, `goto-char`, `char-after`) directly inline inside `exec_byte_code` without calling `Fcar`/`Fpoint` at all — C-boundary traps still miss the hottest `L0`/`L2` primitives!
  4. **Severe `ptrace`/`GDB` Distortion & `longjmp` Corruption:** Software breakpoint traps (`INT3` + `ptrace` context switches) cost `3–15 us` per call. Intercepting W0's `2.34M` `looking-at` + `583k` `parse-partial-sexp` + `68M` conses adds `> 100x–1,000x` wall-time distortion, makes timing measurements meaningless, and breaks call/return pairing whenever Emacs unwinds via C `siglongjmp` (`Fsignal` / `Fthrow` / `quit`).
  5. **Tagged `Lisp_Object` Deep-Graph Serialization Tax:** Arguments to `F*` are raw tagged C pointers (`Lisp_Object`) pointing into live cyclic Lisp cons graphs, buffers, markers, and obarrays; decoding them out-of-process via `process_vm_readv` requires re-implementing Emacs's internal C struct layouts and GC invariants inside the tracer.

---

### 2.5 Method `M-E`: Metamorphic & Property-Based Differential Oracle Layer

- **Mechanism:** Augment real-corpus benchmarks with an automated generator of **unseen, judge-seeded metamorphic transformations, algebraic invariants, and negative fault injections** over the same Holdout corpora (e.g., splicing raw bytes + UTF-8 prefixes into `xdisp.c`, permuting overlay spans/priorities, shifting narrowing windows, shuffling JSON keys, injecting `args-out-of-range` / `buffer-read-only` / corrupt gzip / invalid C-ABI types). For each generated unseen variant, the judge derives the exact expected output live via `artifacts/oracle/install/bin/emacs -Q --batch` (cached per seed digest) AND verifies domain algebraic laws (`insert`+`delete` invertibility, `decode(encode(s)) == s`, `overlays-at` priority monotonicity, `ROLLBACK` invariance, post-error non-corruption).
- **Fit & Strengths:**
  - **Eliminates memorization and open-fixture overfitting (`MJG-05`):** Even if a candidate saw the schema and Open fixtures, it cannot precompute digests for fresh judge-seeded Holdout permutations or unseen negative edge mutations.
  - **Catches silent semantic bugs that single-digest traces miss:** Explicitly enforces GNU Emacs 32 invariants from `.agents/skills/emacs-parity/SKILL.md` (empty overlay at EOF `Z`, `overlays-in` when `beg > end`, sticky `rear-nonsticky` property merging, raw-byte UTF-8 boundary snapping, `i64::MIN / -1` SQLite trap, `NULL` return without NLE in C-ABI v32).
  - **100% deterministic & auditable:** Seeds are derived deterministically from `(module_id, wave_epoch, holdout_source_id)` and recorded in the verdict YAML so any failed candidate is trivially reproducible.
- **Failure Modes:**
  1. **Cannot Stand Alone as a Performance Oracle:** Synthetic random mutations and algebraic property checks do not faithfully represent real Emacs workload physics (`97.2%` edit locality, `1.30 MiB` real C syntax nesting, `3 MiB` real JSON) and can distort memory/cache access patterns if used to rank speed winners.
  2. **Invalid Metamorphic Relations Create False Disqualifications:** If a metamorphic transform inadvertently triggers an unstable Emacs edge case (e.g., splicing bytes that create a valid UTF-8 sequence across a raw-byte boundary changes `charpos` by `-1`, or altering a JSON key changes hash-table collision order), naive equality assertions produce false `FAIL` verdicts! Every metamorphic relation MUST either be checked against **live GNU Emacs 32.0.50** (differential) or mathematically proven invariant under GNU Emacs 32 semantics.
  3. **Live Emacs Regeneration Budget:** Generating 100 unseen metamorphic cases per module with separate Emacs invocations would add `100 × 16.1 ms = 1.61 s` per module — easily avoided by batching all metamorphic variants for a module inside **one single** `emacs -Q --batch` invocation (`~25–60 ms` total!).

---

### 2.6 Comparative Evaluation Matrix (Pre-Critique, Zero Fantasy Points)

| Method | 1. Emacs 32 Semantic Fidelity | 2. Anti-Hash-Theater | 3. Apples-to-Apples Speed/RSS Fairness | 4. Blood 0.0.22 `<5%` Ingest & `caps:[]` | 5. `L0..L6` Layer Propagation | 6. Heterogeneous (`Codecs` + `FFI`) | 7. Anti-Cheat / Metamorphic | 8. 14-Module Engineering Effort | Preliminary Disposition |
|---|---|---|---|---|---|---|---|---|---|
| **`M-A`** Op-Log Capture & Replay | Partial (misses `83` byte-opcodes via advice) | High (real traces) | **Weak** (no isolated per-module Emacs baseline) | High (with `BOP1` binary) | Medium | Medium | Weak (static streams only) | High (capture fragile) | **Fold binary `BOP1` format into `M-C`** |
| **`M-B`** Live Diff Subprocess Oracle | **Highest** (live Emacs 32) | High | **FAIL** (`16.1 ms` / `47.5 MiB` boot distortion) | Medium | Medium | High | High (if seeded) | Low | **Keep ONLY as batched live truth generator for `M-C` / `M-E`** |
| **`M-C`** Hybrid Real-Corpus Dual-Driver | **High** (1:1 C-prim opcodes + compiled `.elc`/`.eln` driver) | **Highest** (real corpora + checkpoints) | **Highest** (isolated steady-state `.elc`/`.eln` + RSS delta) | **Highest** (`BOP1` zero-copy `[u8]`, `<0.2%`) | **Highest** (shared `winner_skeleton` views) | **Highest** (4-tier codec + live `.so`) | Medium alone (static Holdout) | Medium (14 thin drivers on 1 template) | **Primary Combine Winner (with `M-E`)** |
| **`M-D`** C-Boundary `LD_PRELOAD`/`ptrace`/`eBPF` | Broken (`83` opcodes + `longjmp`) | High on paper | **FAIL** (`>100x` ptrace tax) | N/A | Low | Low | Low | Extreme | **IMMEDIATE KILL (host-proven impossible)** |
| **`M-E`** Metamorphic & Property Diff Layer | **Highest** (differential + parity laws) | **Highest** (kills lookup tables) | **Weak alone** (not real-corpus perf) | High (same `BOP1` runner) | High | High (fault injection) | **Highest** | Low-Medium (batched 1-proc Emacs gen) | **Primary Combine Winner (paired with `M-C`)** |

---

## 3. Dedicated Deep-Dive Analyses (`RQ-O1` .. `RQ-O5`)

### 3.1 Apples-to-Apples Timing, GC, RSS & Syscall Fairness (`RQ-O2`)

Scout Probes 1 and 2 expose **five distinct fairness hazards** that would invalidate W2 module bake-offs if left unaddressed:

1. **Emacs Boot Floor Swamping (`16.102 ms`, `47,536 KiB`, `1,389` syscalls):** Real single-pass `xdisp.c` editing/regex/syntax took `2.230 ms`, which is buried `7.2x` beneath Emacs's cold boot.
2. **Elisp Interpretation Tax (`11.1x–28.5x` on loops):** Comparing Blood `--opt 3` against interpreted `.el` (`60.81 ns/iter` empty loop, `102.91 ns/call` `char-after`) manufactures fake speedups.
3. **Runtime Decoder Asymmetry (`54.6 ns/op` in Emacs `.elc` vs `~1.5 ns/op` in Blood):** Decoding a `BOP1` binary op-stream *inside* the timed Emacs loop penalizes Emacs by `2.731 ms` per 50k ops (`12.103 ms` if JSON).
4. **Blood Fixture-Parse Cost (`std.json.decode` vs `BOP1`):** Parsing `3.34 MiB` of 50k-op JSON via `std.json.decode` consumes megabytes of transient heap and milliseconds of wall time; if included inside a `50 ms` workload it breaks the `< 5%` ingestion budget, whereas if excluded without verification a cheating candidate could hide real work inside `ingest_ms`.
5. **RSS Base-Image Masking (`47.5 MiB` Emacs `.pdmp` vs `26.7 MiB` Blood `winner_skeleton`):** A Blood candidate that leaks `15 MiB` (`41.7 MiB` total) would still pass a naive `cand_rss <= emacs_rss` check (`41.7 <= 52.5 MiB`), even though Emacs's actual workload RSS delta was only `+4.98 MiB`!

#### Mandatory 4-Rule Apples-to-Apples Protocol

1. **Split-Phase Execution Contract (Identical Across Emacs 32 & Blood 0.0.22):**
   - **Phase 0 — Ingestion & Setup (Untimed for Kernel Floor, Audited Separately):**
     - *Emacs 32 Reference Driver:* Reads the real corpus and `BOP1` pack, **pre-compiles** the op sequence into a direct byte-compiled `.elc` function (`lexical-binding: t`) — AND for tight micro-op modules (`L0 Core_Values_GC`, `L1 Coding_Mule`, `L2 Buffer_Text_Markers`, `L3 TextProps_Overlays`, `L3 Search_Syntax`) also generates a native-compiled `.eln` reference (cached per pack SHA-256 so compile time `~193 ms` is paid once offline, never during judging!). Thus, **zero runtime opcode decoding occurs inside Emacs's timed loop**.
     - *Blood 0.0.22 Candidate:* `app.main` reads the immutable `BOP1` bytes once via `std.sys.Fs.read_bytes` into a contiguous `Vec<u8>` (`ingest_ms` recorded), keeping all `pkg_l*` packages `caps: []`.
   - **Phase 1 — Warmup (`1x` untimed, isolated state):** Touches caches/allocators cleanly, then calls `(garbage-collect)` in Emacs and resets arena/GC state in Blood.
   - **Phase 2 — Steady-State Real-Corpus Kernel (`kernel_ms`):**
     - Calibrated so Blood `--opt 3` runs **`>= 50 ms`** per fixture (eliminating `~1–2 ms` OS spawn jitter, per `AGENTS.md §0.2 B.6`) strictly by scaling real corpus passes/edits (never synthetic FNV spin-loops!).
     - Records `kernel_ms` via `(float-time)` in Emacs and `std.sys.Clock.now()` in Blood (`@inline(never)` top-level runner for `OFF`, `ON`, and paired `app_raw`).
     - In `L0 Core_Values_GC` and all heap-allocating modules, includes mandatory GC sweep checkpoints inside Phase 2 so bump-allocating without reclaiming cannot fake zero-GC latency.
   - **Phase 3 — Multi-Checkpoint Verification & Anti-Smuggling Audit:**
     - Emits extended `@@BAKEOFF@@` v2 JSON: `status`, `digest`, `checkpoints` (array of 4 intermediate SHA-256/FNV digests at 25%/50%/75%/100%), `ops`, `trace_events`, `ingest_ms`, `kernel_ms`, `gc_runs`, `gc_ms`, `error_events`.
     - **Judge Anti-Smuggling Gate:** Enforces **ALL THREE**:
       - `ingest_ms / (ingest_ms + kernel_ms) < 0.05` (`< 5%` ingestion cap — easily cleared by `BOP1` at `< 0.2%`),
       - `abs(proc_wall_ms - (ingest_ms + kernel_ms)) <= max(10.0 ms, 0.15 * proc_wall_ms)` (proves candidate did not fabricate internal timestamps or hide work outside `kernel_ms`),
       - `kernel_ms` compared against **both** Emacs `.elc` steady-state `kernel_ms` (hard disqualification floor: candidate MUST achieve `<= 1.00x` vs `.elc`, stop-tuning target `<= 0.80x`) AND published alongside Emacs `.eln` `kernel_ms` (and empty-loop floor `2.13 ns/iter`) for full engineering transparency!
2. **Dual RSS Gate (Absolute + Workload Delta):**
   - Measure `idle_rss_kib` once per binary (`--noop-probe` exiting immediately after startup) and `peak_rss_kib` via `os.wait4` `ru_maxrss`.
   - Enforce **both** `cand_peak_rss_kib <= emacs_peak_rss_kib` AND `cand_delta_rss_kib <= max(1.0 * emacs_delta_rss_kib, 4096 KiB)` so no Blood module can hide memory leaks beneath Emacs's `47.5 MiB` `.pdmp` floor.
3. **Syscall Fairness Gate:**
   - Compare `cand_syscalls - cand_boot_syscalls` against `emacs_syscalls - emacs_boot_syscalls` (`strace -c`, `1,389` Emacs boot syscalls subtracted), preventing `L2 VFS_Files` or `L6 NativeCodecs_Data` from inflating syscalls while keeping `L0`/`L1`/`L3` pure packages strictly at `0` workload syscalls.
4. **Honesty Boundary (`bloodmacs-bench` Rule 1):**
   - W2 module verdicts explicitly label Phase 2 baselines as **`[module-kernel vs Emacs 32 .elc/.eln]`**, never conflated with full-VM Elisp end-to-end parity (which is gated independently at `L4 ElispVM_Eval` and Wave W3 vertical integration executing unmodified `.elc` files).

---

### 3.2 Layered Cross-Module Data Contracts (`L0 -> L1 -> L2 -> L3 -> L4 -> L5 -> L6`) (`RQ-O3`)

Per `docs/arch/isotope/module_ownership_map.yaml`, the 14 modules form a strict 7-layer DAG (`38` directed edges, `0` SCC cycles):

```text
L0: Core_Values_GC (264 DEFUNs, deps=[])
  └─> L1: Coding_Mule (135 DEFUNs, deps=[L0])
        ├─> L2: Buffer_Text_Markers (105 DEFUNs, deps=[L0, L1])
        │     ├─> L3: TextProps_Overlays (41 DEFUNs, deps=[L0, L2])
        │     │     └─> L3: Search_Syntax (49 DEFUNs, deps=[L0, L1, L2, L3-TextProps])
        │     │           ├─> L4: ElispVM_Eval (84 DEFUNs, deps=[L0, L1, L2-VFS, L2-Buf, L3-TP, L3-Search])
        │     │           └─> L5: Display_Core (230 DEFUNs, deps=[L0, L1, L2-Buf, L3-TP, L3-Search])
        │     │                 └─> L6: GUI_PGTK_Fonts (120 DEFUNs, deps=[L0, L1, L5-Display])
        └─> L2: VFS_Files (71 DEFUNs, deps=[L0, L1])
              └─> L4: Runtime_EventLoop (112 DEFUNs, deps=[L0, L1, L2-VFS])
                    ├─> L5: Input_CmdLoop (111 DEFUNs, deps=[L0, L2-Buf, L4-Eval, L4-RT])
                    └─> L5: Observability_Dump (68 DEFUNs, deps=[L0, L2-VFS, L4-Eval, L4-RT])
L0 -> L6: NativeCodecs_Data (134 DEFUNs, deps=[L0])
L0 -> L6: FFI_DynamicModules (1 DEFUN, deps=[L0])
```

#### Critical Topological Ordering Catch in `W2_HANDOFF_CONTEXT.md`

Auditing `module_ownership_map.yaml` against `W2_HANDOFF_CONTEXT.md §3` exposes a real dependency inversion: `W2_HANDOFF_CONTEXT.md` lists `L2 Buffer_Text_Markers` as Battle #2 and `L1 Coding_Mule` as Battle #6, yet `Buffer_Text_Markers` explicitly depends on `Coding_Mule` (for UTF-8 / raw-byte `0x3FFF80..0x3FFFFF` decoding, multibyte raw-byte merges in `insdel.c`, and `charpos <-> bytepos` conversion). Running `L1 Coding_Mule` **before** `L2 Buffer_Text_Markers` (strict topological order: `L0 -> L1 -> L2-Buffer -> L3-TextProps -> L3-Search -> L2-VFS -> L4-Eval -> L4-Runtime -> L5-Input -> L5-Obs -> L5-Display -> L6-GUI -> L6-Codecs -> L6-FFI`, with independent leaf `L6-Codecs`/`L6-FFI` schedulable any time after `L0`) eliminates temporary L1 shims and guarantees zero rework.

#### Two-Contract Separation Principle (How Lower Winners Lock Layouts Without Biasing Competing Neons)

1. **Invariant External Fixture Contract (Identical Across Competing Neons):**
   - Inside any module battle `M`, all competing Neons (`cand_a`, `cand_b`, `cand_c`) receive the **exact same `BOP1` Open + Holdout packs** and compile against the **exact same frozen lower-layer packages** already locked in `winner_skeleton/pkg_l0..pkg_l(k-1)/`.
   - Competing Neons may ONLY edit `pkg_l<k>_<module>/` plus thin adapter glue in `app/` and `app_raw/`; all previously locked lower-layer packages are SHA-256-frozen by the judge (generalizing W1's `nplus1_core_mutated` check!).
2. **Representation-Neutral View Seams Locked After Each Winner Promotion (Blood 0.0.22 Compliant):**
   Because Blood 0.0.22 has **no `dyn Trait`**, **no associated types**, **no `RefCell`**, and a **3,600x deep-clone trap** on non-`Copy` slice indexing (`AGENTS.md §4`), upper layers must consume lower layers via **zero-copy `@derive(Copy)` handle/view types and concrete monomorphized methods** locked when each lower layer wins:
   - **`L0 Core_Values_GC` locks:** 8-byte `@derive(Copy) Value`, `SymId`, `GcHeap`, `RootAccumulator` / `visit_roots`, `StepOutcome`, `TraceSink`, and raw-byte-safe string/vector slab accessors (`as_bytes() -> [u8]`).
   - **`L1 Coding_Mule` locks:** `CodingTables`, `CharTable`, raw-byte `0x3FFF80..0x3FFFFF` encode/decode cursors, `char_width`, Unicode case-fold & UAX #9 `BidiScratch`.
   - **`L2 Buffer_Text_Markers` locks (without pre-judging Gap Buffer vs Rope vs Piece Table!):** During the L2 battle, Neons are free to build a gap buffer, B-tree rope, or piece table. Regardless of internal storage, every L2 candidate MUST expose a minimal **Zero-Copy Segment View Contract** (`segment_count() -> u64`, `segment_bytes(idx: u64) -> [u8]` or `for_each_segment_in(byte_beg, byte_end, ...)`, `char_at(charpos)`, `bytepos_of(charpos)`, `narrow_bounds() -> (u64, u64)`, `StepOutcome` edit hooks). Once the L2 winner is empirically selected, its concrete view type (e.g., 2-segment `GapSliceView` if Gap Buffer wins, or `ChunkView` if Rope wins) is promoted into `winner_skeleton/pkg_l2_buffer/` and consumed directly at zero abstraction cost by `L3 TextProps_Overlays`, `L3 Search_Syntax`, and `L5 Display_Core`.
   - **`L3 TextProps_Overlays` locks:** Zero-copy interval/overlay query views (`prop_at`, `next_prop_change`, `overlays_at_sorted`, `overlays_in`) directly consumed by `L3 Search_Syntax` (`702k` `Regex <-> TextProps` calls) and `L5 Display_Core` (`face`/`display`/`invisible`).
   - **`L3 Search_Syntax` locks:** `RegexProg`, `MatchData`, incremental `PpssCache`, and `SyntaxTable` directly consumed by `L4 ElispVM_Eval` and `L5 Display_Core`.
   - **`L4 ElispVM_Eval` locks:** Real `.elc` bytecode VM + `StepOutcome` hook trampoline + `specpdl` unwind stack. At `L4`, executable fixtures expand from `BOP1` op-streams to real unmodified `.el`/`.elc` modules (`emacs/lisp/emacs-lisp/seq.el`, `cl-lib`, `subr` subsets).
   - **Seam Revision Escape Valve:** If an upper-layer Neon discovers that a locked lower-layer view lacks a zero-copy accessor (e.g., a bulk syntax-property run iterator or generational write-barrier hook), it MUST NOT mutate frozen lower packages during the battle; instead it records a structured `glue_seam_proposals` entry consumed by the **mandatory Post-W2 Glue Revision Gate**.

---

### 3.3 Heterogeneous Modules: `NativeCodecs_Data` & `FFI_DynamicModules` (`RQ-O4`)

#### A. `NativeCodecs_Data` (`134` DEFUNs across `11` C-Files — Verified Breakdown)

Auditing `module_ownership_map.yaml` confirms that `NativeCodecs_Data` is NOT a monolithic codec — it spans **11 C-files (`121` headless_live + `11` pgtk_gui_pending + `1` debug_flag + `1` non_linux_dead)** requiring **four distinct, non-compensatory executable oracle tiers**:

| Tier | Subsystems & C-Files | DEFUNs (Live / PGTK / Other) | Allowed Implementation Boundary | Real-Corpus Executable Oracle Workloads & Negative Paths |
|---|---|---:|---|---|
| **Tier 1A: Pure-Blood Data Codecs** | `json.c` (`4`), `decompress.c` (`2`), `fns.c` hashes (`3`) | `9` / `0` / `0` | **Strictly pure Blood 0.0.22 (`caps: []`, zero C FFI)** — SIMD (`std.simd`) encouraged | `2.88 MiB` `seq.el`-derived single-line JSON serialize/parse (`json-serialize`/`json-parse-string`/`json-parse-buffer`); `400x` real gzip+zlib streams (`2.04 MiB` output); `sha256`/`md5`/`sha512` over raw bytes. Negatives: `±Infinity`/`NaN`, bare `:` plist key, trailing tokens, corrupt RFC 1950/1952 header returning `nil` leaving buffer unchanged. |
| **Tier 1B: Pure-Math Color** | `lcms.c` (`8`) | `8` / `0` / `0` | Pure Blood OR pinned `liblcms2` FFI | Deterministic `lcms-temp->white-point`, `xyz<->jch<->jab` roundtrip, `cam02-ucs`, `cie-de2000` checked against Emacs 32 within explicit `1e-6` float tolerance + invalid white-point error check. |
| **Tier 2: Pinned C-Library FFI Adapters** | `treesit.c` (`58`), `gnutls.c` (`19`), `sqlite.c` (`17`), `dbusbind.c` (`6`), `xml.c` (`3`), `sound.c` (`1` live + `1` `w32-sound-volume`) | `104` / `0` / `1` | **Explicit FFI adapter in `pkg_l6_codecs`** linking pinned host C libs (`libtree-sitter.so.0.26`, `libsqlite3`, `libxml2`, `libgnutls`, `libdbus-1`) | **Tree-Sitter:** live C parse of `1.30 MiB` `emacs/src/xdisp.c` (`837` root children, `405` `function_definition` captures) + incremental edit + invalid query error. **SQLite:** 500-row tx + 20-row rollback + JOIN/GROUP BY (`sql_sum = 251250`) + `i64::MIN / -1` guard + `UNIQUE` atomicity + corrupt DB error. **LibXML:** real 80-entry XML + HTML5 DOM parse + malformed HTML recovery. **GnuTLS:** offline `AES-256-CBC` + `SHA256` + `HMAC-SHA256` + bad key-size error. **D-Bus/Sound:** offline marshal + clean error when bus/audio absent. **Zero leaked handles/FDs** enforced across 1,000 open/close cycles. |
| **Tier 3: PGTK-Gated Images** | `image.c` (`11` PGTK + `1` debug) | `0` / `11` / `1` | `ORACLE_BLOCKED_NEEDS_PGTK_32_0_50` until Track B PGTK oracle lands | Real PNG (`libpng 1.6.59`), JPEG (`libjpeg 3.2.2`), SVG (`librsvg 2.63.5`) decode & `image-cache` lifecycle under headless `Xvfb` PGTK 32.0.50 oracle. |

**Non-Compensatory Judge Rule for `NativeCodecs_Data`:** Tier 1A (pure Blood compute throughput) and Tier 2 (FFI adapter marshaling overhead + safety/zero-leak audit) MUST be gated separately. A candidate cannot compensate for a slow Tier 1A JSON/zlib implementation with a fast Tier 2 C wrapper, and static `package.blood` inspection forbids linking `libjansson`/`libz` inside Tier 1A pure packages.

#### B. `FFI_DynamicModules` (`1` DEFUN `module-load`, `2` C-Files `dynlib.c` + `emacs-module.c`)

`FFI_DynamicModules` cannot be tested via synthetic in-Blood mocks (`AGENTS.md §0`). Its executable oracle MUST load and execute **real compiled native ELF64 x86-64 `.so` binaries** matching `artifacts/oracle/install/include/emacs-module.h` (`struct emacs_env_32`, `39` fields including Emacs 32's newly added `canvas_data` ARGB32 accessor):

1. **Open Compiled `.so` Fixture:** Existing read-only `artifacts/benchmarks/isotope_abi_probe.so` (`scripts/e2e_xray/c_abi_probe/isotope_abi_probe.c`), exercising `abi_version == 32`, `copy_string_contents`/`make_string` (`20k` calls), `vec_size`/`vec_get`/`vec_set` (`20k` calls), `make_user_ptr` + atomic GC finalizers (`2,000` allocations -> exact `fin_delta == 2000`), `non_local_exit_signal` (`100` catches), `wrong-type-argument` checks, and `open_channel` pipe write (`ISOTOPE_PIPE_OK\n`).
2. **Hidden Holdout Compiled `.so` Fixture (Unseen by Competing Neons):** A judge-private C module compiled against the exact same `artifacts/oracle/install/include/emacs-module.h` testing:
   - `make_global_ref` / `free_global_ref` survival across forced GC waves vs automatic local-ref frame reclamation on return,
   - `extract_big_integer` / `make_big_integer` (>62-bit GMP/limb roundtrip) and `make_unibyte_string`,
   - Bidirectional re-entrant `env->funcall` (Blood -> C `.so` -> Blood callback -> C `.so`) with nested `non_local_exit_throw` & `non_local_exit_clear`,
   - **Mandatory Negative ABI Traps (from `.agents/skills/emacs-parity/SKILL.md §15`):**
     - Passing a unibyte string with raw byte `>= 0x80` to `copy_string_contents` -> must signal `(wrong-type-argument unicode-string-p ...)`,
     - C function returning `NULL` (`EMACS_VALUE_NULL`) without setting pending `non_local_exit` -> must signal `error` (NEVER silently return `nil`),
     - Loading an ELF `.so` missing `plugin_is_GPL_compatible` OR having `STV_HIDDEN` symbol visibility in `SHT_DYNSYM` OR truncated ELF bytes -> clean `module-open-failed` / `file-error` with zero `SIGSEGV`.

---

### 3.4 Metamorphic & Property-Based Anti-Memorization Layer (`RQ-O5`)

A single static `expected_digest` + `ops` integer (`MJG-05`) is easily defeated by open-only lookup tables, metadata-only hashing, or ignoring negative recovery paths. Pairing `M-C` with a judge-owned **`M-E` Metamorphic Differential Layer** closes all four attack vectors while keeping runs 100% reproducible:

1. **Deterministic Hidden Seed Derivation:**
   - For each judge invocation, the judge derives `meta_seed = sha256(module_id || wave_epoch || holdout_source_id)` (never visible in `e2e_fixtures/open/`, stored verbatim in the verdict YAML for deterministic replay).
2. **Five Concrete Metamorphic Transformation & Invariant Families:**
   - **Family 1 — Real-Corpus Perturbation + Batched Live Emacs 32 Oracle:** Splice deterministic UTF-8 + raw-byte (`0x3FFF80..0x3FFFFF`) prefixes into Holdout slices of `xdisp.c` / `subr.el` / `seq.el`, shift edit offsets, permute record order, and evaluate all unseen Holdout variants in **one batched `artifacts/oracle/install/bin/emacs -Q --batch` call** (`~30–60 ms` total, cached by transformed pack SHA-256). Competing Blood PoCs never see these transformed packs beforehand.
   - **Family 2 — Multi-Checkpoint Rolling State Digests:** Every `BOP1` execution emits a `4`-checkpoint vector (`25%`, `50%`, `75%`, `100%` of ops) hashing canonicalized observable state (buffer bytes, marker offsets, property runs, overlay bounds, live GC counts, return values), defeating shortcuts that compute final summaries without executing intermediate mutations.
   - **Family 3 — Domain Algebraic Laws (Checked Both Differentially & Structurally):**
     - `Core_Values_GC`: `sort` stability under equal-key permutations; strong weak-table entries `100%` retained while unreachable entries drop below threshold after GC; `(abs most-negative-fixnum)` promotes to bignum `2305843009213693952`.
     - `Coding_Mule`: `decode(encode(s, 'no-conversion), 'utf-8-unix) == s` for arbitrary mixed UTF-8 + raw-128 bytes; `NFC(NFD(s)) == NFC(s)`.
     - `Buffer_Text_Markers`: `insert(s)` followed by `delete-region(p, p + len(s))` restores bit-exact buffer SHA-256 while advancing `mod_tick`; `marker-insertion-type` `nil` stays fixed while `t` advances by `len(s)`.
     - `TextProps_Overlays`: `(overlays-in beg end) == nil` when `beg > end`; `(overlays-at pos t)` strictly non-increasing in `priority`; `evaporate` removes collapsed overlays.
     - `NativeCodecs_Data`: `json-parse(json-serialize(obj))` roundtrip invariance under object-key permutations; SQLite `ROLLBACK` leaves post-rollback query digest bit-identical to pre-transaction snapshot.
   - **Family 4 — Negative Fault Injection & Post-Error State Integrity:** Inject out-of-bounds edits (`args-out-of-range`), read-only edits (`buffer-read-only`), circular lists (`circular-list`), malformed JSON/zlib/ELF, and `max-lisp-eval-depth` (`excessive-lisp-nesting`), then run valid operations immediately afterward to prove **atomic non-corruption** (exact error symbol AND clean state continuation).
   - **Family 5 — Dual-Scale Complexity Sanity Check (`1x` vs `2x` Real Corpus):** Execute one Holdout pack at `0.5x` and `1.0x` real corpus size (e.g., half vs full `xdisp.c`) to verify expected scaling behavior — catching both `O(N^2)` cliffs (like Bloodmacs v1's `405x` gap/syntax cliff) and `O(1)` lookup-table fakes whose runtime stays flat across `2x` data!

---

## 4. Pre-Critique Synthesis & Open Risks Flagged for Stage 2b Adversarial Critique

### 4.1 Preliminary Architecture Recommendation (`M-C + M-E` Composite; `M-D` Killed)

Based strictly on observed host probes and the 8 pre-registered evaluation axes:
- **KILL `M-D` (`LD_PRELOAD`/`ptrace`/`GDB`/`eBPF`):** Empirically disqualified (`0` `.dynsym` `F*` symbols, `perf_event_paranoid = 2`, `83` bytecode-opcode bypasses, `> 100x` ptrace distortion).
- **ADOPT `M-C + M-E` Composite (with `M-B` as batched truth generator and `M-A`'s `BOP1` binary stream format):**
  - Shared `BOP1` binary corpus/op-stream packs (`2.61x` smaller than JSON, raw-byte safe, `< 0.2%` zero-copy Blood ingestion) derived strictly from W0's globally disjoint `36` Open / `25` Holdout `source_id` split (`0` overlap).
  - Compiled `.elc` (and optional `.eln` reference) Emacs 32.0.50 split-phase drivers with **pre-compiled op execution** (zero runtime decoder tax inside Emacs's timed window) establishing exact semantic checkpoints, steady-state `kernel_ms`, GC metrics, and dual RSS (`absolute + delta`) floors.
  - Batched live Emacs 32 (`M-B`) evaluation of seeded **`M-E`** metamorphic Holdout variants, algebraic laws, and negative fault injections to eliminate overfitting and theater.
  - Strict topological W2 battle ordering (`L0 -> L1 -> L2 -> L3 -> L4 -> L5 -> L6`) with locked zero-copy view seams and 4-tier non-compensatory evaluation for `NativeCodecs_Data` + real compiled Open & Holdout `.so` probes for `FFI_DynamicModules`.

### 4.2 Explicit Risks Flagged for Blocking Stage 2b Adversarial Critique

To ensure Stage 2b conducts a rigorous 5-axis adversarial breakdown rather than rubber-stamping `M-C + M-E`, five specific weaknesses MUST be stress-tested before Stage 3 Design:

1. **Pre-Compiled `.elc` Op-Stream Size Limit:** Translating a `50,000`-op `BOP1` stream directly into one giant `(defun ...)` Elisp AST could hit Emacs byte-compiler stack/constant-pool limits or slow compilation (`> 500 ms`); Stage 3 must evaluate chunked `.elc` blocks vs parameterized tight `.elc` loops over pre-decoded Emacs vectors so Emacs's driver overhead stays `< 5%` without compiler blowup.
2. **Risk of `BOP1` Schema Drift Across 14 Heterogeneous Modules:** One overly rigid 16-byte opcode layout may fit `L2`/`L3` cleanly yet feel awkward for `L4 ElispVM_Eval` (real `.elc` files) or `L5 Display_Core` (window trees + glyph matrices). Stage 3 should determine whether `BOP1` is a **universal outer envelope** carrying typed sub-payloads (`op-stream`, `elc-program`, `codec-blob`, `cabi-script`) rather than forcing every module into identical 16-byte records.
3. **Blood 0.0.22 `std.sys.Clock.now()` vs `os.wait4` Clock-Spoofing Vector:** Candidates report internal `ingest_ms` and `kernel_ms` in `@@BAKEOFF@@`; while the anti-smuggling bound (`abs(proc_wall - (ingest + kernel))`) limits gross cheating, a malicious candidate could still shift `~5–8 ms` across the boundary unless the judge ALSO enforces a hard outer `proc_wall_ms` tie-breaker and verifies `--noop-probe` boot latency.
4. **Native-Comp `.eln` Variance & Nondeterministic Cache Side Effects:** Probe 2A showed `native-compile` took `193.44 ms` and wrote a `17,040 B` `.eln` artifact; running `native-compile` inside a live judge run risks `libgccjit` temp-dir pollution or thermal drift unless `.eln` baselines are pre-generated once per immutable pack inside an isolated cache dir and verified bit-identical to `.elc` outputs.
5. **Cross-Layer Lock-In Risk:** Locking `L0`/`L2` views too tightly after early battles could force awkward adapters in `L3 Search_Syntax` or `L5 Display_Core`; Stage 3 must explicitly specify the lightweight `glue_seam_proposals` protocol feeding the mandatory Post-W2 Glue Revision Gate.
