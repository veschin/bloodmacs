# Comparative SOTA Architecture Research for Isotope (Stage R1)

**Purpose:** Before locking any To-Be Isotope architectural decisions (Stage E3), this dossier compares how proven high-performance VMs, modern text editors, and sandboxed extension platforms solve the exact bottlenecks exposed by Epic E1 (`EM-01..EM-06`) and Epic E2 (`B01..B10`), explicitly recording **failure modes and architectural pivots** rather than marketing slogans.

## Research Questions Mapped to As-Is Bottlenecks

| Research Axis | Linked As-Is Bottlenecks | Core Question for Isotope | Reference Systems Studied |
|---|---|---|---|
| **A1. VM Tiering, Cold Code & FFI** | `EM-02`, `B03`, `B04` | How do modern dynamic VMs eliminate interpreter/JIT bailout cliffs and FFI boundary costs without GCC-scale build complexity? | V8 (Ignition + Sparkplug + TurboFan), SpiderMonkey Stencil, LuaJIT FFI, GNU Emacs `comp.c` (`libgccjit`) |
| **A2. Memory & Generational GC** | `EM-01`, `B01`, `B05`, `B07` | How do dynamic runtimes eliminate `3.89x` short-lived allocation cliffs and stop-the-world pauses while keeping C/ABI safety? | GNU Emacs `feature/igc` (Ravenbrook MPS), V8 Scavenger/Nursery, SpiderMonkey immortal/XDR stencils |
| **A3. Text Structures, Layout & Concurrency** | `EM-03`, `EM-04`, `EM-06`, `B08`, `B09` | Should Isotope replace contiguous gap buffers with Ropes/SumTrees, and how should multi-core work interact with single-threaded UI/Elisp? | Zed (GPUI + SumTree), Xi-editor retrospective, Helix (Ropey), Neovim (`libuv` + LuaJIT + Msgpack-RPC) |
| **A4. Compatibility Isolation & Sandboxing** | `B02`, `B06`, `B08` | How do real platforms isolate legacy scripting/plugin compatibility and fail-closed sandboxing without Xi/VS Code IPC latency traps? | VS Code Extension Host, Neovim co-located core, Zed single-process CoW snapshots, `fLP` empirical laws (`H09`, `H10`, `H12`) |

## VM Execution, Cold Startup, and FFI Boundaries

### Comparative Analysis

| System | Execution Tiering & Startup Strategy | Native/FFI Boundary Mechanism | Verified Strength | Known Failure Mode / Trade-Off |
|---|---|---|---|---|
| **V8 (Ignition + Sparkplug + TurboFan)** | Bytecode interpreter (`Ignition`) -> zero-analysis 1:1 baseline compiler (`Sparkplug`) -> optimizing JIT (`TurboFan`) | Direct fast C-call paths for leaf builtins; full frame setup only when GC/deopt is possible | Eliminates interpreter dispatch cliff almost instantaneously on warm code without waiting for full profiling | 3 tiers increase compiler maintenance; optimizing JIT deopts (`bailouts`) still hurt polymorphic call sites |
| **SpiderMonkey Stencil** | Decouples parser/emitter from GC heap into standalone immutable `Stencil` (bytecode + scopes + constants), serializable via XDR | Off-thread parsing produces GC-free `Stencil` instantiated onto main-thread heap | Enables true multi-core parsing and cross-session bytecode caching without GC lock contention | Requires strict cache invalidation when macros or compile-time environment change (especially severe in Lisp `defmacro` / `eval-when-compile`) |
| **LuaJIT** | Hand-tuned asm interpreter + tracing JIT compiler with integrated FFI | Tracing JIT inlines Lua->C FFI calls down to ~few cycles inside hot traces | Near-C throughput and zero marshalling boilerplate for hot native loops | **Asymmetry:** C->Lua callbacks remain expensive; tracing JITs suffer severe trace-abort cliffs on polymorphic / recursive / host-call-heavy code (mirroring Bloodmacs `map-closure` `1.724x` and `dhrystone` `1.576x`) |
| **GNU Emacs `comp.c` (`libgccjit`)** | AOT/JIT Elisp -> LIMPLE -> `libgccjit` -> native `.eln` shared objects (`3,906` live `.eln` subrs in Oracle `--batch -Q`) | Direct native C-ABI calls between `.eln` and C subrs (`emacs/src/comp.c:1-40` architecture) | `2x–40x` speedup over bytecode; offloads register allocation and vectorization to GCC | Heavy external GCC toolchain dependency; huge `.eln` disk cache; background compilation storms; speeds up allocation rate without fixing GC pauses |
| **GNU Emacs `feature/igc` (MPS)** | Replaces stop-the-world mark-sweep `alloc.c` with Ravenbrook Memory Pool System (moving, generational, incremental GC) | Requires explicit root/pinning discipline across C code | Eliminates multi-hundred-millisecond UI freezes and sweeps short-lived objects in young generations | Massive refactoring cost in C code assuming pinned non-moving pointers; platform/architecture portability gaps (e.g. ARM constraints) |

### Lessons for Bloodmacs Bottlenecks `B01`, `B03`, `B04`, `B05`, `B07`
1. **Fix Tier-2 Bailout Cliffs Before Adding More Tiers (`B03`, `B04`):** Bloodmacs's `core/compiler/jit_x64.blood` (`9,905` LOC) already beats GNU Emacs `.eln` on `8/14` `elisp-benchmarks` (`0.08x–0.70x`). Its `6/14` regressions come from specific bailout/trampoline defects (`256`-element `mapc` cap at `core/compiler/jit_x64.blood:5599`, missing self-tail-call lowering at `:63-66`, fiber-yield host calls at `:6370`) — matching LuaJIT's classic trace-abort pathology. Fixing direct leaf C-ABI calls (V8 Fast API model) and removing artificial bailout caps yields larger wins than adding a third JIT tier.
2. **SpiderMonkey Stencil Warning for Elisp:** Unlike JavaScript, Elisp's `defmacro` and `eval-when-compile` make cross-session `.el` caching unsafe unless keyed by exact macro-expansion environment hash (`load-path`, feature versions, macro definitions). Furthermore, Bloodmacs ALREADY loads raw `.el` faster than Oracle (`13.07 ms` vs `25.19 ms` = `0.519x`), so a disk stencil cache is lower priority than fixing `B01` GC memory churn and `B07` `.bdmp` copy-on-load.
3. **Generational Nursery Without Full Moving-GC Complexity (`B01`, `B05`):** Because Bloodmacs uses indexed handle slabs (`ConsId`, `StrId`, `VecLikeId` in `core/runtime/value.blood:14-27`) rather than raw C pointers, Bloodmacs has a **huge structural advantage over GNU Emacs `feature/igc`**: a young-generation nursery + immortal read-only `.bdmp` segment does NOT suffer raw-pointer relocation hazards across C code.

## Text Representation, Incremental Display, and Concurrency

### Comparative Analysis

| Editor | Text Data Structure | Concurrency & Process Model | UI / Display Pipeline | Verified Retrospective Lesson |
|---|---|---|---|---|
| **Xi-editor** | Persistent Rope ("Rope Science") | Strict **multi-process** (core process + UI process + plugin processes over async JSON-RPC) + CRDTs | Bespoke native OS front-ends per platform talking over RPC | **Critical cautionary tale (Raph Levien post-mortem):** Spending "novelty points" on async multi-process IPC + CRDTs caused severe serialization latency, state desync bugs, and fragmented UIs — simple editor features became prohibitively hard |
| **Zed** | **SumTree** (thread-safe CoW B+ tree indexing arbitrary cached summaries: bytes, UTF-8/16 cols, lines, syntax, git diffs, wraps) | **Single-process monolithic Rust** with lock-free CoW snapshots shared across OS threads (`Arc`/channels) | **GPUI:** single unified direct-to-GPU renderer (Metal / Vulkan / DirectX), zero native OS widget sprawl | **Modern SOTA winner:** Co-located single process + CoW `SumTree` snapshots delivers zero-IPC latency AND true multi-core background parsing/indexing/search, while a unified GPU/surface backend eliminates GNU Emacs's `138k`-LOC per-OS backend duplication (`EM-06`, `B09`) |
| **Helix** | **Ropey** (B-tree Rope of small immutable chunks) | Single-process Rust + async Tokio tasks for LSP | Terminal cell renderer with structural tree-sitter queries | $O(\log N)$ predictable performance for multi-cursor and `100 MB` files without gap-shift $O(N)$ cliffs; trade-off is pointer-chasing overhead on tiny sequential edits and streaming regex adapters (`regex-cursor`) |
| **Neovim** | Contiguous line/buffer store + LuaJIT + `libuv` async I/O | Single-threaded core state + `libuv` non-blocking I/O + decoupled UI clients via Msgpack-RPC (`nvim --embed`) | Headless server emitting grid redraw events to TUI/GUI clients | Proves a single-threaded mutable editing core remains ultra-low-latency when paired with non-blocking OS I/O (`std.sys.Poll` in Bloodmacs) and clean client/renderer separation (`DisplayList`), avoiding cross-process state sync inside core editing |

### Lessons for Isotope (`EM-03`, `EM-04`, `EM-06`, `B08`, `B09`)
1. **Reject Xi-Style Multi-Process Splitting Between Core and `fLP`:** Today `flp/` spawns external `bloodmacs --batch` subprocesses (`flp/elisp/repl_bridge.blood:88-100`), paying the exact Xi/VS Code IPC tax. Co-locating Isotope Core + `fLP` in one Blood process with immutable CoW buffer snapshots (Zed model) eliminates IPC serialization completely.
2. **SumTree / Chunked CoW vs Contiguous Gap Buffer:** Bloodmacs's `GapSliceView` + `u8x64` SIMD (`core/editor/simd_index.blood:23`) already beats Emacs by `6.6x` on `50 MiB` scans (`0.152x`), but a single contiguous `Vec<u8>` gap buffer cannot be shared lock-free across `PoolTasks` threads during live edits and degrades to $O(N)$ under multi-cursor/non-local edits. A chunked CoW rope/SumTree (or page-chunked gap-tree with cached line/byte/overlay summaries) bridges both worlds: SIMD-friendly 4–16 KiB contiguous leaves + $O(\log N)$ CoW snapshots for `PoolTasks` and `fLP`.
3. **Unified Surface Backend for `FR-12` (`B09`):** Copying GNU Emacs's `19` Windows `w32*` + `8` macOS `.m` + Linux PGTK backends (`138,826` LOC) repeats a 30-year mistake. Bloodmacs already proved a clean zero-I/O `DisplayList` (`core/ui/redisplay.blood:80-146`); putting a minimal cross-platform surface/glyph/event backend (or GPU/text-atlas backend like GPUI/Alacritty) beneath `DisplayList` solves Linux, macOS, and Windows once.

### Deep Dive: Why Gap Buffers vs Ropes vs SumTrees Diverge Under Real Editor Workloads

| Operation / Workload | Contiguous Gap Buffer (Emacs / Bloodmacs) | Classic Rope (`Ropey` / Helix) | Annotated CoW B+ Tree (`SumTree` / Zed) | Implication for Isotope Core |
|---|---|---|---|---|
| Local sequential typing at cursor | $O(1)$ pointer bump | $O(\log N)$ chunk split/merge | $O(\log N)$ chunk split + summary update | Gap buffer wins tiny local edits by constant factor |
| Multi-cursor or scattered global edits (`M` cursors) | $O(M \cdot N)$ repeated `memmove` shifts | $O(M \log N)$ localized leaf edits | $O(M \log N)$ localized leaf edits | Contiguous gap degrades sharply on large files |
| Concurrent read-only indexing (`fLP` / `PoolTasks`) | **Unsafe / must copy whole buffer** | $O(1)$ immutable `Arc` snapshot | $O(1)$ immutable `Arc` snapshot | CoW tree is mandatory for lock-free multi-core scanning |
| Line-number / UTF-8-to-char / fold-offset lookup | Separate caches (`region-cache.c`, cursor cache) | Built-in line/char metrics in tree | **Arbitrary cached summaries** (lines, bytes, chars, overlays, folds, git hunks) | Eliminates Emacs's 3-tree desync (gap + intervals + itree) |
| SIMD / Regex scanning (`u8x64`, `regex-emacs`) | Direct 2-segment `GapSliceView` (`0.152x`) | Requires chunk-iterator cursor (`regex-cursor`) | 4–16 KiB contiguous leaves scanned via `u8x64` | Large leaves (`4–16 KiB`) keep AVX-512 near peak memory bandwidth |

### Deep Dive: Memory & GC Lessons From Production Dynamic Runtimes

| Runtime | Young Generation / Allocation | Old / Immortal Heap | Write Barrier Cost | Relevance to Bloodmacs `B01` (`3.89x` RAM) |
|---|---|---|---|---|
| **V8 Scavenger (Cheney copying)** | Bump pointer in semi-space (`1–16 MiB`); minor GC copies only ~5% live survivors | Mark-sweep-compact old space + read-only immortal snapshot space | Card table (`1` byte per `512B` page) | Directly eliminates `elb-eieio` (`206.5 MiB` vs `53.1 MiB`) and `pack-unpack` (`97.9` vs `47.8 MiB`) churn |
| **GNU Emacs `feature/igc` (MPS)** | Moving generational pools managed by Ravenbrook MPS | Incremental major collection | Page-fault / software barriers across C structs | Proves generational GC solves Emacs UI jank, but C raw-pointer legacy makes adoption painful |
| **Bloodmacs Handle Slabs (`core/runtime/value.blood:14-27`)** | Currently **no nursery**; flat slabs with `GC_BYTES_FLOOR = 48 MiB` (`core/runtime/gc.blood:429-438`) | Full-slab mark-sweep on every cycle; `bootstrap/dump.blood` copies all 9 segments into fresh heap `Vec`s | None today | Because `Value` uses integer handle IDs (`ConsId`, `StrId`, `VecLikeId`) instead of raw C pointers, a generational nursery + immortal read-only `.bdmp` slab is dramatically simpler and safer than in C Emacs |
| **QuickJS / CPython Small-Object Pools** | Reference counting + cycle collector / arena pools | Pool-allocated fixed-size cells | Refcount increment/decrement on every value copy | Refcounting hurts tight Elisp loops (atomic/branch overhead on every register move); tracing nursery beats RC for Lisp cons churn |

## Isolating Legacy Compatibility Layers and Sandboxed Extensions

| Isolation Pattern | Representative System | Mechanism | Latency / Compatibility Verdict |
|---|---|---|---|
| **Out-of-Process Extension Host** | VS Code (Electron + Node.js child process) | Extensions run in separate OS process; every edit/query crosses async JSON-RPC | Strong crash isolation, **incompatible** with synchronous GNU Emacs `Outer Chemistry` (`post-command-hook`, `before-change-functions`, `xdisp` mode-line `:eval` expect synchronous zero-copy buffer access) |
| **In-Process Co-Located Core + Capability Boundary** | Blood 0.0.22 `caps` + `fLP` `H10` + `H09` COW `fork()` | Normal editing runs synchronously in-process with zero IPC; speculative `fREPL` / untrusted runs execute under fail-closed VM capability gates (`H10`, `docs/design/FLP_VISION.md:133`) or sub-ms OS COW `fork()` (`0.185 ms` p50 in `docs/design/FLP_VISION.md:132`) | **Best fit for Isotope:** Preserves `100%` synchronous Emacs compatibility on the normal path while delivering fail-closed sandboxing and crash/infinite-loop isolation for `fLP` and `AI-Native` |
| **Native VM Instrumentation vs Guest Instrumentation** | AFL++ / V8 feedback vectors / `fLP` `H12` | Embed `64 KiB` edge-bitmap directly in native VM dispatch rather than rewriting guest bytecode | `docs/design/FLP_VISION.md:135` proved Elisp bytecode instrumentation costs `175.75%–396.74%` overhead; native VM instrumentation is measured empirically in [02-blood-learning-pocs.md](02-blood-learning-pocs.md) (PoC-3) |

### Architectural Failure Modes Observed in Real Industry Projects (Do Not Repeat)

1. **Xi-Editor "Novelty Points" Failure (Async Multi-Process Core):** Separating core text state from UI and plugins across async JSON-RPC forced complex state reconciliation, laggy scrolling, and duplicated frontend logic across platforms. **Rule for Isotope:** Keep core text, layout (`DisplayList`), and `fLP` fact engine co-located in one process; use OS `fork()` strictly for speculative untrusted evaluation (`H09`), never for normal editing.
2. **LuaJIT Trace-Abort / FFI Callback Cliffs:** Fast tracing JITs collapse whenever hot loops cross uninlined host boundaries or polymorphic closures (`map-closure` `1.724x`, `dhrystone` `1.576x`). **Rule for Isotope:** Design the VM-to-native subr boundary as a direct, low-overhead leaf ABI without fiber-stack swaps on non-reentrant primitives, and handle tail-call & higher-order loops (`mapc`) natively without arbitrary `256`-element caps.
3. **Emacs `libgccjit` Build & Disk Sprawl:** Delegating compilation to GCC created heavy external toolchain lock-in and compilation storms while leaving GC pauses untouched. **Rule for Isotope:** Keep the compiler self-contained in Blood (no external GCC runtime dependency) and prioritize fixing GC/memory churn (`B01`, `B05`) alongside JIT bailout removal (`B03`, `B04`).
4. **Partial Subr Mocking Leaks (`fLP H10`):** Intercepting only statically discovered primitives via Elisp `cl-letf` leaked real `git` subprocesses and SQLite writes (`docs/design/FLP_VISION.md:133`). **Rule for Isotope:** Split `core/abi/c_bridge/abi_trampoline.c` (`147` exports) into capability-scoped bridges so a single VM capability flag fails closed on ALL OS/FS/Net/Proc/SQLite calls.
5. **Naive UTF-8 Assumption on Emacs Strings:** Treating Emacs buffers/strings as strict UTF-8 fails on raw bytes (`0x3FFF80..0x3FFFFF`) and unibyte binary buffers. **Rule for Isotope:** Verify custom raw-byte inline SSO in Blood 0.0.22 empirically (PoC-1) before changing `RawStr`.

### Architectural Decision Questions Open for Owner Review (Gate 11)

The SOTA evidence narrows Isotope's core architectural choices down to four concrete forks to decide with the owner after reviewing Stage R1's Blood 0.0.22 Learning PoCs:
- **Fork 1 (Core Identity):** Pure native Isotope Core (chunked CoW text/SumTree + native runtime + virtual Lens `DisplayList`) with Emacs Compatibility as an explicit adapter layer vs incremental refactoring of the existing Elisp-centric `core/`.
- **Fork 2 (Platform Scope):** First-class in-process integration of `fLP` (`H09`/`H10`/`H12`) and the `6` P4+ vectors (`Supervisor`, `Inspector`, `Mutator`, `Generator`, `Lens`, `AI-Native`) inside Isotope Core from Wave 1 vs deferred integration.
- **Fork 3 (Cross-Platform Display for `FR-12`):** Single unified GPU/surface backend beneath `DisplayList` (Zed GPUI model covering Linux/macOS/Windows once) vs maintaining separate per-OS C bridges (`pgtk_bridge.c` + future AppKit/Win32 bridges).
- **Fork 4 (Memory & String Representation):** Adopting the PoC-verified raw-byte inline SSO + generational nursery + immortal read-only `.bdmp` slab design immediately in Wave 1.

## Synthesis: Proven Patterns and Anti-Patterns for Isotope

| Verdict | Architectural Pattern | Evidence Source | Directly Addresses |
|---|---|---|---|
| **ADOPT** | Single-process co-located core with CoW immutable snapshots for multi-core `PoolTasks` | Zed SumTree + Xi retrospective | `B08`, `EM-01`, `EM-03` |
| **ADOPT** | Handle-indexed generational young nursery + read-only immortal `.bdmp` heap | Bloodmacs handle slabs + Emacs `igc` analysis | `B01`, `B05`, `B07` |
| **ADOPT** | Direct leaf native subr calls + tail-call lowering + removing artificial JIT bailout caps | V8 Fast API + LuaJIT cliff analysis | `B03`, `B04` |
| **ADOPT** | Split `abi_trampoline.c` into capability-scoped bridges + fail-closed VM gate + COW `fork()` | `fLP` `H09`/`H10` + Blood 0.0.22 `caps` | `B06`, `B08` |
| **ADOPT** | Thin cross-platform display surface beneath pure `DisplayList` (plus virtual Lens overlay layer) | Zed GPUI + Neovim headless grid + `fFormat` | `B09`, `B08`, `EM-06` |
| **AVOID** | Multi-process IPC split between core editor, `fLP`, and UI loop | Xi-editor retrospective + VS Code ExtHost latency | Prevents re-introducing `flp` subprocess tax |
| **AVOID** | Unvalidated cross-session `.el` macro stencil caching without full macro-env hashing | SpiderMonkey Stencil vs Elisp `defmacro` semantics | Prevents subtle stale-macro corruption |
| **AVOID** | Replicating GNU Emacs's 138k-LOC per-OS native widget backends (`w32*`, `ns*.m`) | E1 `02-ui-redisplay-platforms.md` + Zed GPUI | Prevents permanent 3x platform maintenance debt |

### Cross-Check: Mapping SOTA Findings Against Existing Bloodmacs Strengths (`Keep` vs `Change`)

A disciplined redesign must preserve what Bloodmacs already got right while replacing only structurally broken strata:

| Bloodmacs Component | Current Status vs SOTA | Recommendation From Comparative Research |
|---|---|---|
| `core/os/` (`std.sys.Poll` + `TimerHeap`) | Matches Neovim `libuv` single-loop async I/O (`0.0 Hz` idle) | **Keep** as the foundation of Isotope's event loop |
| `core/ui/redisplay.blood` (Pure `DisplayList`) | Matches Zed/Neovim separation of layout from I/O (`9.51 ms` `-Q -nw`) | **Keep and extend** with virtual Lens overlay layer + unified cross-OS surface |
| `core/editor/simd_index.blood` (`u8x64`) | Matches SOTA SIMD text scanning (`0.152x` vs Emacs) | **Keep** inside 4–16 KiB leaves of a CoW chunked buffer/SumTree |
| `core/os/git_fast.blood` & `core/libs/json_simd.blood` | Outperforms Emacs by `2.2x–9.9x` (`0.451x` / `0.101x`) | **Keep** as native core services |
| `core/runtime/gc.blood` (STW full-slab, `48 MiB` floor) | Behind V8 Scavenger & Emacs `feature/igc` (`3.89x` RAM cliff) | **Replace** with generational bump nursery + immortal read-only `.bdmp` |
| `core/host*.blood` (`89,184` LOC on 1 `HostState`) | Worse than both Neovim and Zed (`2.6:1` glue bloat) | **Replace** with cleanly separated Isotope Core + Emacs Compatibility adapter |
| `core/abi/c_bridge/abi_trampoline.c` (`147` exports) | Violates capability isolation (`fLP H10`) and leaks fiber overhead (`B04`) | **Split** into small capability-scoped bridges + direct leaf native calls |
| `compiler/` (`7,714` LOC) + `vm/` (`663` LOC) | Dead/phantom workspace packages (`0` prod calls) | **Delete** immediately to cut workspace entropy |

### Open Questions Handed to Stage R1 Learning PoCs (`02-blood-learning-pocs.md`)

External research alone cannot predict Blood 0.0.22's exact LLVM/codegen behavior on this host. Four concrete physical questions are therefore tested directly in compiled Blood 0.0.22 code before Gate 11:
1. **Raw-Byte SSO Reality (PoC-1):** Does Blood `str` reject Emacs raw bytes (`0xFF/0xFE/0x80`), and how fast is a custom 24B `@derive(Copy)` `InlineRawStr` compared to `Vec<u8>`?
2. **Nursery & Arena Reality (PoC-2):** What actual speedup do a generational bump nursery and `provide { std.mem.Arena }` deliver in Blood 0.0.22 under short-lived churn?
3. **VM Unwind & Native `fLP H12` Bitmap Cost (PoC-3):** How much overhead does an always-on `64 KiB` edge-bitmap add to a tight native Blood VM dispatch loop compared to `175–397%` Elisp bytecode instrumentation?
4. **Multi-Core `PoolTasks` & `std.SoA` Boundaries (PoC-4):** When does 8-core `PoolTasks` actually beat 1-core `u8x64` AVX-512, and where does `@derive(std.SoA)` beat vs tie `AoS`?

### Summary Traceability (`B01..B10` -> Research Axis -> Learning PoC)

| Bottleneck | Research Axis | SOTA Reference Pattern | Verified by Learning PoC |
|---|---|---|---|
| `B01` (GC / `3.89x` RAM) | A2 Memory & GC | V8 Scavenger + Emacs `igc` | `PoC-1`, `PoC-2` |
| `B02` (`89k` `host*.blood` glue) | A4 Isolation | Co-located Core + Adapter | Architecture fork (Gate 11) |
| `B03` (`map-closure` / `listlen-tc`) | A1 VM Tiering | V8/LuaJIT bailout elimination | `PoC-3` |
| `B04` (`dhrystone` fiber yield) | A1 FFI Boundary | V8 Fast API leaf calls | `PoC-3` |
| `B05` (`pidigits` BigInt churn) | A2 Scratch Memory | Reusable scratch limbs / `Arena` | `PoC-2` |
| `B06` (`abi_trampoline.c` monolith) | A4 Sandboxing | Capability-scoped bridges (`H10`) | Architecture fork (Gate 11) |
| `B07` (`bootstrap/dump.blood` copy) | A2 Immortal Heap | Read-only snapshot segments | `PoC-2` |
| `B08` (`fLP` / P4+ detachment) | A3/A4 Concurrency | Zed CoW snapshots + `H09/H10/H12` | `PoC-3`, `PoC-4` |
| `B09` (Linux-only PGTK GUI) | A3 Display | Unified surface beneath `DisplayList` | Architecture fork (Gate 11) |
| `B10` (`12.7k` LOC dead debt) | Hygiene | Delete `compiler/`, `vm/`, legacy SQLite | Verified by E2 X-ray |

### References & Primary Evidence Sources

- **Zed & Xi-Editor:** Zed GPUI/SumTree CoW B+ tree architecture vs Raph Levien's Xi-editor multi-process IPC and CRDT retrospective.
- **Dynamic VMs:** V8 Ignition/Sparkplug/TurboFan tiering, SpiderMonkey Stencil XDR bytecode decoupling, LuaJIT tracing FFI asymmetry, and GNU Emacs `comp.c` (`libgccjit`) vs `feature/igc` (Ravenbrook MPS).
- **Local Empirical Baselines:** `artifacts/audit/emacs32_arch_digest.json`, `artifacts/audit/bloodmacs_arch_xray.json`, `artifacts/audit/isotope_learning_pocs.json`, and `docs/design/FLP_VISION.md:132-160`.
