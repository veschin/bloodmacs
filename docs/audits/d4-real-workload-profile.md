# Wave D4.1 Real-Workload Profiling Baseline & Priority Matrix

- **Generated:** `2026-12-31T22:22:33Z`
- **Git HEAD:** `7b008c6`
- **Bloodmacs binary:** `/home/veschin/work/bloodmacs/artifacts/tools/bloodmacs`
- **Oracle binary:** `/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs` (GNU Emacs 32.0.50)
- **Host CPU:** `AMD Ryzen 7 9800X3D 8-Core Processor`

## 1. Official GNU ELPA `elisp-benchmarks` (Byte-Compiled Parity A/B)

| Benchmark | Oracle, ms | Bloodmacs, ms | Time BM/Ora | Oracle RSS, MiB | BM RSS, MiB | Mem BM/Ora | Ora GC | BM GC | Parity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `pidigits` | 2916.25 | 25010.52 | **8.58x** | 100.7 | 457.5 | 4.54x | 286 | 0 | FAIL |
| `dhrystone` | 1301.49 | 2884.96 | **2.22x** | 45.9 | 33.8 | 0.74x | 0 | 0 | PASS |
| `map-closure` | 2060.22 | 3172.00 | **1.54x** | 48.3 | 38.1 | 0.79x | 0 | 0 | PASS |
| `pack-unpack` | 248.28 | 327.22 | **1.32x** | 47.1 | 104.2 | 2.21x | 35 | 0 | PASS |
| `listlen-tc` | 945.05 | 1167.77 | **1.24x** | 49.4 | 39.0 | 0.79x | 0 | 0 | PASS |
| `elb-eieio` | 745.63 | 897.16 | **1.20x** | 52.2 | 257.6 | 4.93x | 54 | 0 | PASS |
| `elb-pcase` | 2584.76 | 3083.36 | **1.19x** | 46.0 | 38.6 | 0.84x | 0 | 0 | PASS |
| `nbody` | 2873.62 | 2171.31 | **0.76x** | 47.3 | 47.2 | 1.00x | 560 | 0 | PASS |
| `flet` | 2595.45 | 785.17 | **0.30x** | 48.2 | 38.7 | 0.80x | 0 | 0 | PASS |
| `bubble` | 2278.73 | 467.96 | **0.20x** | 47.8 | 419.4 | 8.77x | 308 | 0 | PASS |
| `fibn` | 651.92 | 106.35 | **0.16x** | 45.7 | 38.0 | 0.83x | 0 | 0 | PASS |
| `inclist-type-hints` | 3775.55 | 599.01 | **0.16x** | 48.9 | 39.7 | 0.81x | 0 | 0 | PASS |
| `inclist` | 3827.46 | 603.55 | **0.16x** | 49.0 | 38.3 | 0.78x | 0 | 0 | PASS |
| `bubble-no-cons` | 3297.85 | 499.01 | **0.15x** | 47.2 | 35.7 | 0.76x | 3 | 0 | PASS |
| **Geomean (14 benchmarks)** | — | — | **0.64x** | — | — | — | — | — | — |

## 2. Real Editor & Package Workloads (Clean Isolated Peak RSS + Exact Parity)

| Workload | Category | Oracle, ms | Bloodmacs, ms | Time BM/Ora | Oracle RSS, MiB | BM RSS, MiB | Mem BM/Ora | Parity |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `cold_batch_Q` | startup | 15.8 | 4.2 | **0.27x** | 45.6 | 36.9 | **0.81x** | PASS |
| `source_el_early_init` | source_eval | 57.7 | 53.2 | **0.92x** | 61.9 | 55.6 | **0.90x** | PASS |
| `macroexpand_200_subr_el` | compiler | 22.5 | 9.9 | **0.44x** | 47.3 | 35.5 | **0.75x** | PASS |
| `org_50mb_fold_scan` | buffer_simd | 182.6 | 91.0 | **0.50x** | 92.9 | 136.0 | **1.46x** | PASS |
| `org_50k_lines_overview` | folding_zm | 178.8 | 86.4 | **0.48x** | 67.3 | 72.0 | **1.07x** | PASS |
| `json_parse_10mb_lsp` | json_lsp | 104.2 | 110.1 | **1.06x** | 124.5 | 218.1 | **1.75x** | PASS |
| `pkg_24_files_bytecomp` | compiler_par | 61.3 | 37.3 | **0.61x** | 52.0 | 44.9 | **0.86x** | PASS |
| `scan_1679_elisp_autoloads` | autoload_par | 291.2 | 269.2 | **0.92x** | 51.6 | 54.2 | **1.05x** | PASS |
| `git_150_repos_head` | git_subprocess | 83.4 | 66.7 | **0.80x** | 46.5 | 34.7 | **0.75x** | PASS |
| `doom_nw_cold_boot`* | real_doom | 1289.9 | 992.8 | **0.77x** | 407.4 | 246.4 | **0.60x** | PASS |

## 3. Interactive PTY UI-Stall (> 16 ms) & `C-g` Responsiveness

| Scenario | Budget, ms | Oracle, ms | Bloodmacs, ms | Exceeds 16 ms Frame? | Details |
|---|---:|---:|---:|---|---|
| `pty_Q_nw_first_frame` | 150.0 | 12.1 | **16.9** | NO | Cold interactive TTY time to first rendered byte |
| `pty_org_250k_zm_ui_stall` | 16.0 | 35005.6 | **35007.2** | YES (BLOCKER) | Synchronous main-thread block during 250k-line org-overview + redisplay (must drop <= 16 ms after D4.2/D4.3) |
| `pty_busy_loop_cg_abort` | 150.0 | 12014.5 | **383.6** | YES (BLOCKER) | C-g sent 100ms into a 40M-iteration Elisp loop; aborted=false proves current loop ignores live TTY C-g until loop finishes (Ora aborted=False, BM aborted=False) |

## 4. Live Allocation Forensics (`blood profile --alloc`)

### `source_el_early_init` — `ALLOC: allocs 65.5K  bytes 113.5MiB (1816.6 B/alloc)  buf-copies 689  runtime-sites=15  static-relocs=0`

| Bytes | Count | Elem | Allocation Site (`file:line`) |
|---:|---:|---:|---|
| 56.4MiB | 2 | 16B | `std.buf.reserve#dff20ec02ad808c505cf9663a80b721a36ccf0b45382632afd8311d243c76f73 (std/vec.blood:42)` |
| 8.0MiB | 7 | 1B | `std.buf.reserve#3b1f6e0e581c9ac1be7adf2bf6d839f6bc499c1657b80caf73b6805993dbc224 (std/vec.blood:42)` |
| 6.5MiB | 304 | 8B | `std.buf.reserve#36fb20f9b18d921872b2786d1466abf72ffd42185c0b6ad31f5d2baae1329a11 (std/vec.blood:42)` |
| 3.5MiB | 1 | 1B | `bootstrap:bootstrap.dump.load_seg_strings (bootstrap/dump.blood:1434)` |
| 3.2MiB | 1778 | 1B | `std.bytes.Bytes.with_capacity (std/bytes.blood:46)` |
| 2.8MiB | 41 | 8B | `bootstrap:bootstrap.dump.load_seg_char_tables_fast (bootstrap/dump.blood:2531)` |

### `json_parse_10mb_lsp` — `ALLOC: allocs 804.1K  bytes 349.3MiB (455.5 B/alloc)  buf-copies 1  runtime-sites=15  static-relocs=0`

| Bytes | Count | Elem | Allocation Site (`file:line`) |
|---:|---:|---:|---|
| 68.2MiB | 8 | 168B | `core:runtime.gc.Vm.alloc_hash_table_slab (core/runtime/gc.blood:2185)` |
| 62.5MiB | 3 | 40B | `core:runtime.gc.Vm.alloc_bytes (core/runtime/gc.blood:1762)` |
| 20.8MiB | 160001 | 8B | `core:runtime.tables.make_hash_table (core/runtime/tables.blood:380)` |
| 20.8MiB | 160001 | 8B | `core:runtime.tables.make_hash_table (core/runtime/tables.blood:389)` |
| 20.8MiB | 160001 | 8B | `core:runtime.tables.make_hash_table (core/runtime/tables.blood:390)` |
| 16.0MiB | 1 | 40B | `std.buf.reserve#1850ceff9a1c596ff496a575f2df8920d30e7af5a8a63f1345a66a724b1946dc (std/vec.blood:42)` |

### `org_50mb_fold_scan` — `ALLOC: allocs 4.0K  bytes 286.7MiB (75867.6 B/alloc)  buf-copies 1  runtime-sites=15  static-relocs=0`

| Bytes | Count | Elem | Allocation Site (`file:line`) |
|---:|---:|---:|---|
| 101.7MiB | 5 | 1B | `std.bytes.Bytes.grow (std/bytes.blood:193)` |
| 58.8MiB | 2 | 1B | `std.buf.reserve#3b1f6e0e581c9ac1be7adf2bf6d839f6bc499c1657b80caf73b6805993dbc224 (std/vec.blood:42)` |
| 50.8MiB | 1 | 1B | `std.Vec.resize_u8 (std/bytes.blood:2742)` |
| 50.8MiB | 2 | 1B | `core:text.coding_full.convert_eol_decode (core/text/coding_full.blood:436)` |
| 4.5MiB | 1 | 16B | `std.buf.reserve#dff20ec02ad808c505cf9663a80b721a36ccf0b45382632afd8311d243c76f73 (std/vec.blood:42)` |
| 3.5MiB | 1 | 1B | `bootstrap:bootstrap.dump.load_seg_strings (bootstrap/dump.blood:1434)` |

## 5. Empirical Priority Matrix for Wave D4.2..D4.5

| Rank | Bottleneck / Pain Class | Measured Evidence | Target Wave D4 Block |
|---:|---|---|---|
| 1 | **UI Freezes & Live `C-g` Unresponsiveness** | `pty_org_250k_zm_ui_stall`: 35007.2 ms freeze (> 16 ms); `pty_busy_loop_cg_abort`: aborted=False, 383.6 ms | D4.2 (Formally Verified Non-Blocking Scheduler + 8ms Preemption + `[⟳ N]` Progress) |
| 2 | **LSP JSON RAM Bloat & Scalar Parsing** | `json_parse_10mb_lsp`: 218.1 MiB vs 124.5 MiB (1.75x RAM), 110.1 ms | D4.4 (Lazy AVX-512 Structural Tape + `SoA` JSON/LSP + Startup Cons Slab Fix) |
| 3 | **Giant Buffer Folding & Structural Scanning (`z m`)** | `org_50mb_fold_scan`: 91.0 ms; `org_50k_lines_overview`: 86.4 ms (1-thread scalar) | D4.3 (AVX-512 `u8x64` Structural Line/Fold Index + 8-Core Background Chunk Scan) |
| 4 | **Uncompiled `.el` Source Loading & VM Outliers** | `source_el_early_init`: 53.2 ms (0.92x); worst `elisp-benchmarks`: `pidigits` (8.58x), `dhrystone` (2.22x), `map-closure` (1.54x) | D4.4 (Zero-Copy `.el` Reader + Cons Slab Hysteresis + VM Hotspots) |
| 5 | **Single-Threaded Package Compile, Autoloads & Git Subprocesses** | `scan_1679_elisp_autoloads`: 269.2 ms; `git_150_repos_head`: 66.7 ms; `pkg_24_files_bytecomp`: 37.3 ms | D4.5 (8-Core In-Process Compilation over Shared `.bdmp` + Zero-Fork Git/Walk) |
