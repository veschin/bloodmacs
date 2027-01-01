# Wave D4.1 Real-Workload Profiling Baseline & Priority Matrix

- **Generated:** `2027-01-01T01:14:40Z`
- **Git HEAD:** `24eb11c`
- **Bloodmacs binary:** `/home/veschin/work/bloodmacs/artifacts/tools/bloodmacs`
- **Oracle binary:** `/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs` (GNU Emacs 32.0.50)
- **Host CPU:** `AMD Ryzen 7 9800X3D 8-Core Processor`

## 1. Official GNU ELPA `elisp-benchmarks` (Byte-Compiled Parity A/B)

| Benchmark | Oracle, ms | Bloodmacs, ms | Time BM/Ora | Oracle RSS, MiB | BM RSS, MiB | Mem BM/Ora | Ora GC | BM GC | Parity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `map-closure` | 2078.91 | 3584.99 | **1.72x** | 49.0 | 38.3 | 0.78x | 0 | 0 | PASS |
| `dhrystone` | 1287.47 | 2028.82 | **1.58x** | 46.8 | 38.6 | 0.82x | 0 | 0 | PASS |
| `pidigits` | 2795.51 | 3816.11 | **1.36x** | 101.7 | 191.4 | 1.88x | 286 | 300 | PASS |
| `listlen-tc` | 951.20 | 1190.70 | **1.25x** | 50.2 | 38.8 | 0.77x | 0 | 0 | PASS |
| `pack-unpack` | 250.08 | 296.72 | **1.19x** | 47.8 | 97.9 | 2.05x | 35 | 1 | PASS |
| `elb-eieio` | 749.71 | 876.52 | **1.17x** | 53.1 | 206.5 | 3.89x | 54 | 9 | PASS |
| `nbody` | 2875.29 | 2001.24 | **0.70x** | 48.2 | 53.6 | 1.11x | 560 | 85 | PASS |
| `flet` | 2586.11 | 801.04 | **0.31x** | 49.1 | 38.7 | 0.79x | 0 | 0 | PASS |
| `bubble` | 2207.09 | 540.78 | **0.24x** | 48.5 | 54.2 | 1.12x | 295 | 29 | PASS |
| `fibn` | 628.92 | 109.74 | **0.17x** | 46.4 | 40.2 | 0.87x | 0 | 0 | PASS |
| `inclist` | 3750.36 | 602.99 | **0.16x** | 49.5 | 38.9 | 0.78x | 0 | 0 | PASS |
| `inclist-type-hints` | 3803.16 | 603.92 | **0.16x** | 49.6 | 39.5 | 0.80x | 0 | 0 | PASS |
| `bubble-no-cons` | 3231.92 | 489.41 | **0.15x** | 48.1 | 40.4 | 0.84x | 3 | 0 | PASS |
| `elb-pcase` | 2598.87 | 201.10 | **0.08x** | 46.6 | 38.6 | 0.83x | 0 | 0 | PASS |
| **Geomean (14 benchmarks)** | — | — | **0.46x** | — | — | — | — | — | — |

## 2. Real Editor & Package Workloads (Clean Isolated Peak RSS + Exact Parity)

| Workload | Category | Oracle, ms | Bloodmacs, ms | Time BM/Ora | Oracle RSS, MiB | BM RSS, MiB | Mem BM/Ora | Parity |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `cold_batch_Q` | startup | 14.5 | 3.8 | **0.26x** | 46.2 | 38.6 | **0.83x** | PASS |
| `source_el_early_init` | source_eval | 54.1 | 49.6 | **0.92x** | 62.5 | 60.5 | **0.97x** | PASS |
| `macroexpand_200_subr_el` | compiler | 21.4 | 9.0 | **0.42x** | 48.0 | 40.0 | **0.83x** | PASS |
| `org_50mb_fold_scan` | buffer_simd | 174.8 | 26.6 | **0.15x** | 93.5 | 89.4 | **0.96x** | PASS |
| `org_50k_lines_overview` | folding_zm | 161.4 | 78.6 | **0.49x** | 75.9 | 83.1 | **1.10x** | PASS |
| `json_parse_10mb_lsp` | json_lsp | 95.8 | 43.2 | **0.45x** | 125.2 | 79.1 | **0.63x** | PASS |
| `pkg_24_files_bytecomp` | compiler_par | 59.4 | 34.1 | **0.57x** | 52.6 | 50.1 | **0.95x** | PASS |
| `pkg_24_batch_byte_compile` | compiler_par | 997.2 | 867.4 | **0.87x** | 64.4 | 122.0 | **1.89x** | PASS |
| `scan_1679_elisp_autoloads` | autoload_par | 283.2 | 190.4 | **0.67x** | 52.5 | 58.5 | **1.11x** | PASS |
| `git_150_repos_head` | git_subprocess | 76.1 | 7.7 | **0.10x** | 47.0 | 40.4 | **0.86x** | PASS |
| `doom_nw_cold_boot`* | real_doom | 1264.0 | 1062.6 | **0.84x** | 408.8 | 198.5 | **0.48x** | PASS |

## 3. Interactive PTY UI-Stall (> 16 ms) & `C-g` Responsiveness

| Scenario | Budget, ms | Oracle, ms | Bloodmacs, ms | Exceeds 16 ms Frame? | Details |
|---|---:|---:|---:|---|---|
| `pty_Q_nw_first_frame` | 150.0 | 10.8 | **12.0** | NO | Cold interactive TTY time to first rendered byte |
| `pty_org_250k_zm_ui_stall` | 16.0 | 114.9 | **58.2** | YES (BLOCKER) | Synchronous main-thread block during 250k-line org-overview + redisplay (must drop <= 16 ms after D4.2/D4.3) |
| `pty_busy_loop_cg_abort` | 150.0 | 12002.3 | **88.8** | NO | C-g sent 100ms into a 40M-iteration Elisp loop; aborted=false proves current loop ignores live TTY C-g until loop finishes (Ora aborted=False, BM aborted=True) |

## 4. Live Allocation Forensics (`blood profile --alloc`)

### `source_el_early_init` — `ALLOC: allocs 65.6K  bytes 69.5MiB (1110.8 B/alloc)  buf-copies 667  runtime-sites=15  static-relocs=0`

| Bytes | Count | Elem | Allocation Site (`file:line`) |
|---:|---:|---:|---|
| 13.3MiB | 2 | 16B | `std.buf.reserve#dff20ec02ad808c505cf9663a80b721a36ccf0b45382632afd8311d243c76f73 (std/vec.blood:42)` |
| 6.9MiB | 7 | 1B | `std.buf.reserve#3b1f6e0e581c9ac1be7adf2bf6d839f6bc499c1657b80caf73b6805993dbc224 (std/vec.blood:42)` |
| 6.6MiB | 304 | 8B | `std.buf.reserve#36fb20f9b18d921872b2786d1466abf72ffd42185c0b6ad31f5d2baae1329a11 (std/vec.blood:42)` |
| 3.5MiB | 1 | 1B | `bootstrap:bootstrap.dump.load_seg_strings (bootstrap/dump.blood:1437)` |
| 3.2MiB | 1775 | 1B | `std.bytes.Bytes.with_capacity (std/bytes.blood:46)` |
| 2.8MiB | 41 | 8B | `bootstrap:bootstrap.dump.load_seg_char_tables_fast (bootstrap/dump.blood:2534)` |

### `json_parse_10mb_lsp` — `ALLOC: allocs 4.0K  bytes 68.2MiB (17946.5 B/alloc)  buf-copies 1  runtime-sites=15  static-relocs=0`

| Bytes | Count | Elem | Allocation Site (`file:line`) |
|---:|---:|---:|---|
| 7.5MiB | 2 | 40B | `core:runtime.gc.alloc_veclike_data (core/runtime/gc.blood:2044)` |
| 7.0MiB | 1 | 1B | `std.Vec.resize_u8 (std/bytes.blood:2742)` |
| 6.9MiB | 1 | 1B | `std.buf.reserve#3b1f6e0e581c9ac1be7adf2bf6d839f6bc499c1657b80caf73b6805993dbc224 (std/vec.blood:42)` |
| 5.6MiB | 59 | 4B | `std.buf.reserve#325f7d662608960f7826eaa27ce5f40cdf9b5dcf4c11d05b22ded0fe2d19ccdb (std/vec.blood:42)` |
| 4.4MiB | 1 | 16B | `std.buf.reserve#dff20ec02ad808c505cf9663a80b721a36ccf0b45382632afd8311d243c76f73 (std/vec.blood:42)` |
| 3.5MiB | 1 | 1B | `bootstrap:bootstrap.dump.load_seg_strings (bootstrap/dump.blood:1437)` |

### `org_50mb_fold_scan` — `ALLOC: allocs 3.9K  bytes 82.2MiB (21889.5 B/alloc)  buf-copies 1  runtime-sites=15  static-relocs=0`

| Bytes | Count | Elem | Allocation Site (`file:line`) |
|---:|---:|---:|---|
| 50.8MiB | 1 | 1B | `std.Vec.resize_u8 (std/bytes.blood:2742)` |
| 6.9MiB | 1 | 1B | `std.buf.reserve#3b1f6e0e581c9ac1be7adf2bf6d839f6bc499c1657b80caf73b6805993dbc224 (std/vec.blood:42)` |
| 4.4MiB | 1 | 16B | `std.buf.reserve#dff20ec02ad808c505cf9663a80b721a36ccf0b45382632afd8311d243c76f73 (std/vec.blood:42)` |
| 3.5MiB | 1 | 1B | `bootstrap:bootstrap.dump.load_seg_strings (bootstrap/dump.blood:1437)` |
| 2.8MiB | 41 | 8B | `bootstrap:bootstrap.dump.load_seg_char_tables_fast (bootstrap/dump.blood:2534)` |
| 2.3MiB | 66 | 8B | `std.buf.reserve#36fb20f9b18d921872b2786d1466abf72ffd42185c0b6ad31f5d2baae1329a11 (std/vec.blood:42)` |

## 5. Empirical Priority Matrix for Wave D4.2..D4.5

| Rank | Bottleneck / Pain Class | Measured Evidence | Target Wave D4 Block |
|---:|---|---|---|
| 1 | **UI Freezes & Live `C-g` Unresponsiveness** | `pty_org_250k_zm_ui_stall`: 58.2 ms freeze (> 16 ms); `pty_busy_loop_cg_abort`: aborted=True, 88.8 ms | D4.2 (Formally Verified Non-Blocking Scheduler + 8ms Preemption + `[⟳ N]` Progress) |
| 2 | **LSP JSON RAM Bloat & Scalar Parsing** | `json_parse_10mb_lsp`: 79.1 MiB vs 125.2 MiB (0.63x RAM), 43.2 ms | D4.4 (Lazy AVX-512 Structural Tape + `SoA` JSON/LSP + Startup Cons Slab Fix) |
| 3 | **Giant Buffer Folding & Structural Scanning (`z m`)** | `org_50mb_fold_scan`: 26.6 ms; `org_50k_lines_overview`: 78.6 ms (1-thread scalar) | D4.3 (AVX-512 `u8x64` Structural Line/Fold Index + 8-Core Background Chunk Scan) |
| 4 | **Uncompiled `.el` Source Loading & VM Outliers** | `source_el_early_init`: 49.6 ms (0.92x); worst `elisp-benchmarks`: `map-closure` (1.72x), `dhrystone` (1.58x), `pidigits` (1.36x) | D4.4 (Zero-Copy `.el` Reader + Cons Slab Hysteresis + VM Hotspots) |
| 5 | **Single-Threaded Package Compile, Autoloads & Git Subprocesses** | `scan_1679_elisp_autoloads`: 190.4 ms; `git_150_repos_head`: 7.7 ms; `pkg_24_files_bytecomp`: 34.1 ms | D4.5 (8-Core In-Process Compilation over Shared `.bdmp` + Zero-Fork Git/Walk) |
