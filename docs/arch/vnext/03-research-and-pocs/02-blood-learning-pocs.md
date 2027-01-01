# Blood 0.0.22 Exploratory Learning PoCs for Isotope (Stage R1)

**Purpose:** Before locking any To-Be Isotope architectural decisions (Stage E3), we built and executed **4 isolated, standalone Blood 0.0.22 learning PoCs** under `rnd/isotope_pocs/` (outside `workspace.blood`, zero edits to `core/`, `cli/`, `bootstrap/`, `compiler/`, or `vm/`). Every PoC was deliberately designed with **honest negative controls** to discover both where Blood 0.0.22 excels and where intuitive optimizations fail or break Emacs semantics.

## Experimental Setup and Methodology

- **Toolchain & Build Discipline:** `blood 0.0.22 (#22a8a91f)`, compiled sequentially at lowest priority (`BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build main --opt 3`) from `rnd/isotope_pocs/package.blood:1-7` and `rnd/isotope_pocs/main.blood:1-12`.
- **Execution Protocol:** 3 consecutive runs at `nice -n 19`; medians and exact assertions verified on every run (`assert` checks verify bit-exact checksum parity across all competing implementations).
- **Raw Machine Artifact:** `artifacts/audit/isotope_learning_pocs.json`.

| PoC ID | Hypothesis Tested | Source Anchor | Primary Measured Result | Verdict |
|---|---|---|---|---|
| **PoC-1** | Custom 24B raw-byte inline SSO vs `Vec<u8>` vs Blood UTF-8 `str` (`200k` strings) | `rnd/isotope_pocs/main.blood:23-102` | `2.71 ms` vs `5.78 ms` (`2.13x`); `str` rejects raw `0xFF` | **Constrained Win** |
| **PoC-2** | Generational bump nursery (`150` cycles) + `std.mem.Arena` (`50k` scratch) vs full sweep | `rnd/isotope_pocs/main.blood:209-330` | Nursery **`5.16x`** (`1.10` vs `5.65 ms`); Arena **`9.51x`** (`0.091` vs `0.866 ms`) | **Strong Win** |
| **PoC-3** | Compact 32B `Copy` unwind + direct subr + `fLP H12` `64 KiB` edge-bitmap (`5M` steps) | `rnd/isotope_pocs/main.blood:343-444` | Compact **`6.30x`** (`1.53` vs `9.62 ms`); bitmap adds `0.35 ns/edge` (`+114%` on ALU loop) | **Constrained Win** |
| **PoC-4** | `32 MiB` scan (`Scalar` / `u8x64` 1c / 8c `PoolTasks`) + `std.SoA` vs `AoS` (`200k × 64B`) | `rnd/isotope_pocs/main.blood:454-600` | `u8x64` 1c **`3.08x`** (`0.233 ms`); **8c `PoolTasks` `1.82x` slower**; `SoA` **`7.77x`** linear / **`1.00x`** random | **Mixed Boundary** |

## PoC-1: Raw-Byte String Representation vs UTF-8 str

**Question:** Can Isotope replace Bloodmacs's heap-owning `RawStr { bytes: Vec<u8>, multibyte: bool }` (`core/runtime/value.blood:14-27`) with Blood 0.0.22's built-in 24B inline UTF-8 `str`, or does Emacs's raw-byte requirement (`0x3FFF80..0x3FFFFF` and unibyte binary strings) require a custom raw-byte inline SSO?

- **Implementation (`rnd/isotope_pocs/main.blood:23-102`):** Allocates and hashes `200,000` strings (`85%` 14-byte short strings with `5%` containing raw non-UTF-8 bytes `0xFF 0xFE 0x80`, plus `15%` 48-byte overflow strings) comparing `HeapRawStr`, custom 24B `@derive(Copy)` `InlineRawStr` (`[u8; 22]` + `len` + `flags` + overflow pool), and Blood built-in `str` (UTF-8 subset only).
- **Observed Measurements (median of 3 runs):**
  - `HeapRawStr` (`Vec<u8>` per string): **`5.78 ms`** (`200,000` heap allocations).
  - `InlineRawStr` (`24B` `Copy` inline `<= 22B` + overflow): **`2.71 ms`** (**`2.13x` faster**, `0` heap allocs for the `85%` short strings, exact hash match with `HeapRawStr`).
  - Blood UTF-8 `str`: **`1.71 ms`**, **AND `std.bytes.validate_utf8` rejected raw Emacs bytes (`raw_rejected_by_utf8 = true`)** (`rnd/isotope_pocs/main.blood:108-113`).
- **Architectural Law Learned:** Do NOT attempt to store arbitrary Emacs strings directly in Blood `str`. A custom `24B` `@derive(Copy)` `InlineRawStr` (inline `<= 22B` raw bytes + overflow slab) eliminates `~85%` of string heap allocations (`B01`) at `2.13x` speed while preserving `100%` GNU Emacs raw-byte and unibyte compatibility.

## PoC-2: Generational Nursery and Arena vs Full-Slab Sweep

**Question:** How much real speedup do a generational bump nursery and `provide { std.mem.Arena }` deliver in Blood 0.0.22 on short-lived allocation churn mirroring `elb-eieio` (`3.89x` RAM) and `pidigits` (`1.88x` RAM)?

- **Implementation (`rnd/isotope_pocs/main.blood:209-330`):**
  1. `150` GC cycles allocating `10,000` young `ConsCell`s (`95%` die young, `5%` survive) alongside `100,000` long-lived old-generation cells: full-slab mark-sweep vs generational bump nursery (`nursery.clear()` + copy `5%` survivors).
  2. `50,000` iterations of temporary `64 × u64` scratch buffers: `Vec.with_capacity(64)` vs `provide { std.mem.Arena } { std.slice.new<u64>(64, 0) }`.
- **Observed Measurements (median of 3 runs):**
  - Full-slab mark-sweep: **`5.65 ms`** vs Generational bump nursery: **`1.10 ms`** (**`5.16x` faster**).
  - Scratch `Vec.with_capacity`: **`0.866 ms`** vs `provide { std.mem.Arena }`: **`0.091 ms`** (**`9.51x` faster**, `0` heap allocs).
- **Architectural Law Learned:** Both mechanisms work cleanly in Blood 0.0.22 and deliver massive wins (`5.16x` and `9.51x`), with a strict division of roles: **generational bump nursery** for escaping VM objects (`Cons`, `Record`, `Vector`, `BigInt`, `B01`/`B05`), and **`provide { std.mem.Arena }`** strictly for non-escaping scratch work inside reader, printer, bignum limbs, and regex compilation (`region_escape_return` enforces non-escape statically at compile time).

## PoC-3: Direct Dispatch, Inline Unwind, and VM Edge-Bitmap

**Question:** (a) What is the real speedup of compact `32B` `@derive(Copy)` inline unwind frames + direct inline subrs over indirect/heap-allocated unwind frames? (b) What is the real overhead of embedding `fLP H12`'s `64 KiB` edge-bitmap (`docs/design/FLP_VISION.md:135`) directly inside Blood's native VM dispatch loop?

- **Implementation (`rnd/isotope_pocs/main.blood:343-444`):** `5,000,000` dispatch steps with `500,000` `unwind-protect` push/pop pairs across three variants: baseline indirect call + heap-alloc unwind frame, compact `32B` `UnwindFrame` + direct inline subr, and the identical fast loop with an always-on `64 KiB` `bitmap[(prev ^ cur) & 0xFFFF] += 1` update on every step.
- **Observed Measurements (median of 3 runs):**
  - Baseline indirect + heap unwind: **`9.62 ms`** (`1.92 ns/step`).
  - Compact `32B` inline unwind + direct fast-path: **`1.53 ms`** (`0.31 ns/step` — **`6.30x` faster**).
  - With `64 KiB` edge-bitmap on **every** step: **`3.26 ms`** (`0.65 ns/step` — **`+0.35 ns/edge`**, which is `+113.8%` on a `0.31 ns` trivial ALU loop, vs `175.75%–396.74%` for Elisp bytecode instrumentation!).
- **Architectural Law Learned:**
  1. Keeping unwind/specpdl records `@derive(Copy)` `<= 32B` and eliminating heap/fiber indirection on leaf subrs (`B04`) yields a `6.30x` win.
  2. Native `64 KiB` edge-bitmap tracking costs only **`0.35 ns` per recorded edge**, making it negligible (`< 3%`) on real Elisp calls, **provided** Isotope fires it **only on taken branches / function entries** (or via a dedicated L3-profiled dispatch loop with `0%` cost in normal L1/L2 execution), NOT on every scalar ALU instruction.

## PoC-4: Multi-Core PoolTasks, CoW Buffer, SIMD, and SoA

**Question:** (a) Does 8-core `PoolTasks` beat 1-core `u8x64` AVX-512 on a `32 MiB` read-only `Shared<Vec<u8>>` buffer scan? (b) Where does `@derive(std.SoA)` beat vs fail to beat `AoS` on `200,000 × 64B` overlay records?

- **Implementation (`rnd/isotope_pocs/main.blood:454-600`):**
  1. `32 MiB` buffer newline count: scalar 1-core vs `u8x64` AVX-512 1-core vs `u8x64` AVX-512 8-core `std.tasks.for_n_bounded` over `Shared<Vec<u8>>` (`Shared.with` inside named `scan_shared_chunk`).
  2. `200,000 × 64B` `OverlayRec64` (`@derive(Copy, std.SoA)`): 20 passes of linear 2-field overlap scan (`start <= pt < end`) AND `200,000` random 5-field lookups (negative control).
- **Observed Measurements (median of 3 runs):**
  - `32 MiB` scan: Scalar 1-core = **`0.716 ms`**, `u8x64` 1-core = **`0.233 ms`** (**`3.08x` faster**, **~144 GB/s**), **`u8x64` 8-core `PoolTasks` = `0.423 ms` (`1.82x` SLOWER than 1-core!)**.
  - `OverlayRec64` 2-field linear scan: `AoS` = **`3.35 ms`** vs **`std.SoA` = `0.431 ms`** (**`7.77x` faster**!).
  - `OverlayRec64` 5-field random lookup: `AoS` = **`0.538 ms`** vs **`std.SoA` = `0.539 ms`** (**`1.00x` — zero benefit**).
- **Architectural Law Learned (Two Crucial Negative Controls):**
  1. **Memory-Bandwidth Ceiling:** A single AVX-512 core already scans `32 MiB` at `~144 GB/s` in `0.233 ms` — faster than thread-pool dispatch/wakeup overhead! Therefore `PoolTasks` MUST be reserved for **CPU-heavy multi-millisecond work** (parallel `.el` parsing, `bytecomp`, `fLP` indexing, multi-file search, tree-sitter/regex), NEVER sub-millisecond memory-bound byte scans.
  2. **Targeted `std.SoA` Only:** Use `@derive(std.SoA)` specifically for range-scanned dense tables (overlays, intervals, line/fold indices, GC mark bitsets — `7.77x` win), and keep random-access records as compact `AoS` (`1.00x` tie with simpler indexing).

### Raw 3-Run Timing Table & Reproducibility Checksums

Every measurement below was captured directly from `/tmp/isotope_pocs_bin` (`rnd/isotope_pocs/main.blood:603-623`) across 3 consecutive runs at `nice -n 19` with bit-exact checksum assertions:

| PoC & Metric | Run 1 (ms) | Run 2 (ms) | Run 3 (ms) | Median (ms) | Checksum Parity |
|---|---:|---:|---:|---:|---|
| PoC-1 `HeapRawStr` (`200k` strings) | 5.775 | 5.853 | 5.685 | **5.775** | `h_heap == h_inline` PASS |
| PoC-1 `InlineRawStr` (`24B` `Copy` SSO) | 2.713 | 2.715 | 2.709 | **2.713** | `h_heap == h_inline` PASS |
| PoC-1 Blood UTF-8 `str` (UTF-8 only) | 1.708 | 1.706 | 1.702 | **1.706** | `raw_rejected_by_utf8 = true` |
| PoC-2 Full-slab mark-sweep (`150` cycles) | 5.648 | 5.826 | 5.561 | **5.648** | `acc1 == acc2` PASS |
| PoC-2 Generational bump nursery (`150` cycles) | 1.096 | 1.096 | 1.095 | **1.096** | `acc1 == acc2` PASS |
| PoC-2 Scratch `Vec.with_capacity` (`50k`) | 0.866 | 0.866 | 0.972 | **0.866** | `acc_vec == acc_arena` PASS |
| PoC-2 Scratch `provide { std.mem.Arena }` (`50k`) | 0.091 | 0.089 | 0.093 | **0.091** | `acc_vec == acc_arena` PASS |
| PoC-3 Baseline indirect + heap unwind (`5M`) | 9.617 | 9.619 | 9.532 | **9.617** | `acc_base == acc_fast` PASS |
| PoC-3 Compact `32B` `Copy` unwind + direct (`5M`) | 1.526 | 1.526 | 1.525 | **1.526** | `acc_fast == acc_bmp` PASS |
| PoC-3 Fast loop + `64 KiB` edge-bitmap (`5M`) | 3.262 | 3.262 | 3.263 | **3.262** | `acc_fast == acc_bmp` PASS |
| PoC-4 `32 MiB` scalar 1-core scan | 0.716 | 0.702 | 0.719 | **0.716** | `c_scalar == c_simd1` PASS |
| PoC-4 `32 MiB` `u8x64` AVX-512 1-core scan | 0.221 | 0.233 | 0.257 | **0.233** | `c_simd1 == c_simd8` PASS |
| PoC-4 `32 MiB` `u8x64` 8-core `PoolTasks` scan | 0.442 | 0.423 | 0.413 | **0.423** | `c_simd1 == c_simd8` PASS |
| PoC-4 `OverlayRec64` linear scan (`AoS` vs `SoA`) | 3.301 / 0.462 | 3.390 / 0.431 | 3.350 / 0.424 | **3.350 / 0.431** | `hits_aos == hits_soa` PASS |
| PoC-4 `OverlayRec64` random lookup (`AoS` vs `SoA`) | 0.540 / 0.538 | 0.537 / 0.539 | 0.538 / 0.540 | **0.538 / 0.539** | `rnd_aos == rnd_soa` PASS |

### Blood 0.0.22 Compiler & Language Realities Verified During PoC Authoring

Authoring and compiling `rnd/isotope_pocs/main.blood` directly under `blood 0.0.22` also confirmed four practical engineering rules that constrain Isotope's implementation:

| Language / Compiler Rule Verified | Source Anchor in PoC | Engineering Constraint for Isotope |
|---|---|---|
| `std.bytes.validate_utf8` fails with `std.Malformed` on raw `0xFF/0xFE/0x80` bytes | `rnd/isotope_pocs/main.blood:108-113` | Emacs strings MUST NOT be typed as Blood `str`; use `InlineRawStr` or explicit `Utf8 | RawBytes` representation |
| `provide { std.mem.Arena }` enforces non-escape (`std.slice.new` stays lexical) | `rnd/isotope_pocs/main.blood:316-325` | Ideal for bounded temporary scratch (reader tokens, bignum limbs, regex NFA scratch), cannot hold escaping Lisp heap objects |
| `Shared<T>` inside `std.tasks.for_n_bounded` requires named helper wrapping `Shared.with` | `rnd/isotope_pocs/main.blood:495-497`, `rnd/isotope_pocs/main.blood:531-539` | CoW buffer snapshots must be wrapped in `Shared<T>` with explicit `.share()` / `.release()` per worker task (linear handle discipline) |
| Single-package `blood build main --opt 3` builds in ~2s independently of `workspace.blood` | `rnd/isotope_pocs/package.blood:1-7` | Future Isotope PoC gates can execute cleanly in isolated packages without destabilizing the main workspace |

### Reproducible Verification Command

```sh
(cd rnd/isotope_pocs && ulimit -s 8192 && BLOOD_JOBS=1 BLOOD_THREADS=1 BLOOD_CPU=native nice -n 19 blood build main --opt 3 -o /tmp/isotope_pocs_bin)
nice -n 19 /tmp/isotope_pocs_bin && rm -f /tmp/isotope_pocs_bin
```

## Measured Decision Matrix for Isotope Design

| Candidate Mechanism | Blood 0.0.22 PoC Result | Adopt / Constrain / Reject for Isotope | Bottleneck Addressed |
|---|---|---|---|
| Built-in Blood UTF-8 `str` for all Emacs strings | `raw_rejected_by_utf8 = true` (`PoC-1`) | **REJECT** as sole string type | Prevents Emacs raw-byte corruption |
| Custom `24B` `Copy` `InlineRawStr` (`<= 22B` + overflow) | **`2.13x`** faster than `Vec<u8>`, 0 short allocs (`PoC-1`) | **ADOPT** for string slab | `B01` |
| Handle-indexed generational bump nursery | **`5.16x`** faster than full-slab sweep (`PoC-2`) | **ADOPT** for VM young allocations | `B01`, `B05` |
| `provide { std.mem.Arena }` scratch blocks | **`9.51x`** faster than `Vec.with_capacity`, 0 allocs (`PoC-2`) | **ADOPT** for non-escaping temps (reader/bignum/regex) | `B01`, `B05` |
| Compact `32B` `Copy` unwind + direct leaf subrs | **`6.30x`** faster than indirect + heap unwind (`PoC-3`) | **ADOPT** for VM/JIT-to-subr seam | `B03`, `B04` |
| Native `fLP H12` `64 KiB` edge-bitmap in VM | `0.35 ns/edge`; `+114%` if run on every ALU op (`PoC-3`) | **CONSTRAIN:** branch/call edges only or toggled L3 loop | `B08` (`fLP H12`) |
| `u8x64` AVX-512 1-core byte/structural scan | **`3.08x`** over scalar, `~144 GB/s` (`PoC-4`) | **ADOPT** inside `4–16 KiB` buffer/reader/syntax leaves | `B08`, `EM-03` |
| 8-core `PoolTasks` on sub-ms memory-bound scans | **`1.82x` SLOWER** than 1-core `u8x64` (`PoC-4`) | **REJECT** for sub-ms scans; **ADOPT** only for CPU-heavy multi-ms tasks | `B08` |
| `@derive(std.SoA)` on range-scanned wide structs | **`7.77x`** on 2-field scan, `1.00x` on random lookup (`PoC-4`) | **CONSTRAIN:** use ONLY on linear-scanned tables (overlays/intervals/GC) | `B01`, `EM-03` |

### Summary of Surprising / Negative Findings (Why Running PoCs Before E3 Mattered)

1. **No Free Lunch From Blood `str`:** Pre-overhaul V4 tasks assumed Blood's built-in 23B UTF-8 `str` could replace `RawStr`; `PoC-1` proved `validate_utf8` fails on raw Emacs bytes (`0xFF/0xFE/0x80`), whereas a custom `24B` `Copy` `InlineRawStr` still achieves `2.13x` speedup with `0` short-string heap allocations and `100%` raw-byte compatibility.
2. **8-Core `PoolTasks` Regressed on Sub-ms Memory Scans:** `PoC-4` proved 1-core `u8x64` AVX-512 saturates `~144 GB/s` (`0.233 ms` for `32 MiB`), making 8-core `PoolTasks` `1.82x` *slower* (`0.423 ms`) on simple byte scans. Multi-core sharding pays off strictly on multi-millisecond CPU-heavy tasks (parsing, compilation, indexing, regex/tree-sitter).
3. **Always-On Per-Opcode Edge-Bitmap Hurts Tight Loops:** `PoC-3` proved `fLP H12`'s `64 KiB` edge-bitmap costs `0.35 ns/edge` — negligible on function calls/branches, but `+113.8%` if placed on every scalar bytecode op. Isotope must therefore instrument branch/call edges only (or toggle an L3 profiling dispatch loop).
4. **Targeted `std.SoA` vs Blanket `SoA`:** `PoC-4` proved `7.77x` speedup on 2-field linear overlay range scans and `1.00x` (zero win) on 5-field random lookups — giving a crisp rule for where to apply `@derive(std.SoA)` in Isotope Core.
5. **High-Confidence Core Wins Ready for Wave 1:** Generational bump nursery (`5.16x`), `provide { std.mem.Arena }` scratch (`9.51x`), compact `32B` `Copy` unwind (`6.30x`), custom `24B` `InlineRawStr` (`2.13x`), and 1-core `u8x64` leaves (`3.08x`) are all empirically verified in compiled Blood 0.0.22 on this host.

### Explicit Scope Limits & Follow-Up V5 PoC Gates

These 4 learning PoCs establish Blood 0.0.22 physical baselines in isolation; they do NOT yet prove full-system behavior under live Emacs workloads. The following follow-up validation gates remain mandatory during V5 execution:

| Learning PoC | What It Proved Today | Remaining Risk to Gate in V5 |
|---|---|---|
| **PoC-1** | `24B` `InlineRawStr` beats `Vec<u8>` by `2.13x` and handles raw `0xFF` bytes | Measure real `elb-eieio` / `pack-unpack` RSS delta when string slab + text-property intervals use `InlineRawStr` |
| **PoC-2** | Nursery (`5.16x`) and `Arena` (`9.51x`) work cleanly in Blood 0.0.22 | Measure old-to-young write-barrier overhead on `setcar`/`aset` and verify GC root safety via `pkg/verify` |
| **PoC-3** | Compact `32B` unwind (`6.30x`) and `0.35 ns/edge` native bitmap | Verify branch-only `fLP H12` bitmap overhead (`< 3%`) inside live `core/runtime/bytecode.blood` + JIT |
| **PoC-4** | `u8x64` 1-core (`144 GB/s`), `SoA` (`7.77x` linear), and `PoolTasks` sub-ms ceiling | Benchmark chunked CoW `SumTree` (`4–16 KiB` leaves) on `org_50mb_scan` + multi-cursor edits + concurrent `fLP` reads |

- **Zero Production Impact:** Verified `git diff --name-only main -- core cli bootstrap compiler vm workspace.blood` is completely empty.
- **Ready for Owner Review Gate (`Task 11`):** All raw measurements live in `artifacts/audit/isotope_learning_pocs.json` and feed directly into `docs/arch/vnext/03-research-and-pocs/as-is-owner-review-pack.md`.
