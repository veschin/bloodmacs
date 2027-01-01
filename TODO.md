# TODO

Generated from `tasks/` by `todo.py render`. Edit task files, not this index.

Status: `[ ]` pending, `[-]` active, `[x]` done, `[!]` blocked.

## Stage W0

- [ ] 01 W0: Close 34th E2E X-Ray Scenario (which-key, hydra, transient) to Reach 34/34 PASS -- `tasks/01-w0-close-34th-e2e-scenario.toml` -- no deps -> G01 -- inline fail_cases
  Bad paths: Deliverable fails deterministic verification or modifies read-only oracles/production packages (`TZ.md` FR-13, NFR-11, FR-09, NFR-06).
- [ ] 02 W0: Bottom-Up 100% Ownership Audit of All 1,516 Emacs 32 C-Primitives and 170 E2E Steps -- `tasks/02-w0-bottom-up-1516-primitive-audit.toml` -- no deps -> G02 -- inline fail_cases
  Bad paths: Never leave any C-primitive, C-file, or E2E step unassigned; expose any unmapped domain honestly rather than hiding it under misc. (`TZ.md` FR-13, FR-15, NFR-11, NFR-12, FR-11).
- [ ] 03 W0: Refresh 34/34 Atlas and Extract Disjoint Open + Hidden Holdout Multi-E2E Fixtures -- `tasks/03-w0-extract-open-holdout-fixtures.toml` -- G01, G02 -> G03 -- inline fail_cases
  Bad paths: Deliverable fails deterministic verification or modifies read-only oracles/production packages (`TZ.md` FR-13, FR-15, NFR-03, NFR-11, FR-09, NFR-06).
- [ ] 04 W0: Build Calibrated Sequential Bake-Off Judge and Shared Blood 0.0.22 Harness -- `tasks/04-w0-build-calibrated-bakeoff-judge.toml` -- G01, G02 -> G04 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-15, NFR-03, NFR-10, NFR-11, NFR-01, NFR-08).
- [ ] 05 WAVE-EXIT W0: Sign Off 34/34 E2E Corpus, 0-Orphan Module Map, Fixtures, and Calibrated Judge -- `tasks/05-w0-wave-exit-foundation.toml` -- G03, G04 -> G05 -- `scenarios/v5-w0-foundation-gate.feature`
  Bad paths: Do not unlock Wave W1 until 0 orphan primitives and calibrated judge.py are confirmed. (`TZ.md` FR-13, FR-15, NFR-10, NFR-11, NFR-06).
## Stage W1

- [ ] 06 W1 Glue PoC S-A: Entity-Handle World Skeleton + Toggleable Tracer + Extension Hook -- `tasks/06-w1-glue-poc-a-entity-world.toml` -- G05 -> G06 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-15, NFR-03, NFR-05, NFR-11, NFR-02).
- [ ] 07 W1 Glue PoC S-B: Blood Capabilities & Services (needs/provide) + Effect Tracer -- `tasks/07-w1-glue-poc-b-blood-effects.toml` -- G05 -> G07 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-15, NFR-03, NFR-05, NFR-11, NFR-02).
- [ ] 08 W1 Glue PoC S-C: Tight Synchronous Kernel + Typed Event/Snapshot Bus + Subscribed Tracer -- `tasks/08-w1-glue-poc-c-kernel-bus.toml` -- G05 -> G08 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-15, NFR-03, NFR-05, NFR-11, NFR-02).
- [ ] 09 W1 Glue Judge: Sequential Build & Measurement of S-A vs S-B vs S-C on Open + Holdout Flows -- `tasks/09-w1-glue-bakeoff-judge.toml` -- G06, G07, G08 -> G09 -- inline fail_cases
  Bad paths: Zero fantasy scores: winner MUST be chosen strictly from sequential measured Blood 0.0.22 binary outputs. (`TZ.md` FR-15, NFR-03, NFR-05, NFR-10, NFR-02, NFR-08).
- [ ] 10 RETRO-1 / WAVE-EXIT W1: Audit Winning System Glue Skeleton and Observability Contract -- `tasks/10-w1-retro-1-glue-exit.toml` -- G09 -> G10 -- `scenarios/v5-w1-glue-bakeoff-gate.feature`
  Bad paths: Block Wave W2 if any cyclic dependency, HostState monolith smell, or tracer overhead > 1% OFF remains. (`TZ.md` FR-15, NFR-09, NFR-10, NFR-11).
## Stage W2

- [ ] 11 W2 Doc PoC D-A: Dual-Mode Gap Buffer + SIMD Index + Cursor Intervals + SoA Overlays + PPSS Cache -- `tasks/11-w2-doc-poc-a-dualgap-simd.toml` -- G10 -> G11 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-02, FR-03, FR-15, NFR-03, NFR-04).
- [ ] 12 W2 Doc PoC D-B: Unified B-Tree Rope with Text/UTF-8/Line/Prop/Syntax Aggregates -- `tasks/12-w2-doc-poc-b-btree-rope.toml` -- G10 -> G12 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-02, FR-03, FR-15, NFR-03).
- [ ] 13 W2 Doc PoC D-C: Coalesced Piece Table with Side-Table Intervals/Overlays and O(1) Snapshots -- `tasks/13-w2-doc-poc-c-piecetable.toml` -- G10 -> G13 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-02, FR-03, FR-15, NFR-03).
- [ ] 14 W2 Doc Judge: Sequential Parity & Perf Bake-Off of D-A vs D-B vs D-C on 4 Open + 2 Holdout Fixtures -- `tasks/14-w2-doc-bakeoff-judge.toml` -- G11, G12, G13 -> G14 -- inline fail_cases
  Bad paths: Disqualify any branch with even 1 parity mismatch on open or holdout fixtures; report exact p50/p99 ms and peak MiB per fixture class. (`TZ.md` FR-02, FR-03, FR-15, NFR-03, NFR-01).
- [ ] 15 W2 Memory PoC M-A: Dual-Region Safepoint Ephemeral Heap + 24B Inline/CoW Strings -- `tasks/15-w2-mem-poc-a-dualregion-cow.toml` -- G10 -> G15 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-01, FR-15, NFR-03, NFR-05).
- [ ] 16 W2 Memory PoC M-B: Generational Bump Nursery + Scoped std.mem.Arena + 24B SSO Strings -- `tasks/16-w2-mem-poc-b-nursery-arena.toml` -- G10 -> G16 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-01, FR-15, NFR-03, NFR-05).
- [ ] 17 W2 Memory PoC M-C: Immix-Lite Mark-Region Allocator + Chunked/Interned Strings -- `tasks/17-w2-mem-poc-c-markregion.toml` -- G10 -> G17 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-01, FR-15, NFR-03, NFR-05).
- [ ] 18 W2 Memory Judge: Sequential Bake-Off of M-A vs M-B vs M-C on Real Allocation Traces -- `tasks/18-w2-mem-bakeoff-judge.toml` -- G15, G16, G17 -> G18 -- inline fail_cases
  Bad paths: Measure exact throughput, GC pause p99, peak RSS, and adversarial rooting/eq-hash soundness. (`TZ.md` FR-01, FR-15, NFR-03, NFR-05, NFR-01).
- [ ] 19 W2 VFS/Git PoC V-A: Inotify Load-Path Index + Zero-Fork Read-Only Git + Poll Reactor -- `tasks/19-w2-vfs-poc-a-inotify-libgit2.toml` -- G10 -> G19 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-05, FR-08, FR-15, NFR-03, NFR-04).
- [ ] 20 W2 VFS/Git PoC V-B: Mtime Stat/Dir Cache + Persistent Git Co-Process Worker Pool -- `tasks/20-w2-vfs-poc-b-statcache-coproc.toml` -- G10 -> G20 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-05, FR-08, FR-15, NFR-03).
- [ ] 21 W2 VFS/Git PoC V-C: Pre-Indexed Mmap Load Snapshot + SIMD File-Handler Guard -- `tasks/21-w2-vfs-poc-c-snapshot-simd.toml` -- G10 -> G21 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-05, FR-08, FR-15, NFR-03).
- [ ] 22 W2 VFS/Git Judge: Sequential Syscall & Parity Bake-Off of V-A vs V-B vs V-C -- `tasks/22-w2-vfs-bakeoff-judge.toml` -- G19, G20, G21 -> G22 -- inline fail_cases
  Bad paths: Disqualify any branch returning stale results after live disk mutation or failing exact git output parity. (`TZ.md` FR-05, FR-08, FR-15, NFR-03, FR-09, NFR-01).
- [ ] 23 RETRO-2 / WAVE-EXIT W2: Audit Empirical Winners for Document, Memory, and VFS/Git -- `tasks/23-w2-retro-2-core-bottlenecks.toml` -- G14, G18, G22 -> G23 -- `scenarios/v5-w2-core-bottlenecks-gate.feature`
  Bad paths: Confirm all 3 winners beat GNU Emacs 32 with 100% open+holdout parity before unlocking Wave W3. (`TZ.md` FR-01, FR-02, FR-05, FR-15, NFR-09).
## Stage W3

- [ ] 24 W3 VM PoC E-A: Register Bytecode Lowering + Baseline x86-64 JIT + Polymorphic IC -- `tasks/24-w3-vm-poc-a-regvm-baseline-jit.toml` -- G23 -> G24 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-01, FR-04, FR-15, NFR-03, FR-10, FR-11).
- [ ] 25 W3 VM PoC E-B: Zero-Lowering Stack VM + Superinstructions + Inline Caches -- `tasks/25-w3-vm-poc-b-stackvm-ic.toml` -- G23 -> G25 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-01, FR-04, FR-15, NFR-03).
- [ ] 26 W3 VM PoC E-C: Interpreter + Speculative Hot-Block Native Compiler with Safe Deopt -- `tasks/26-w3-vm-poc-c-hotblock-jit.toml` -- G23 -> G26 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-01, FR-04, FR-15, NFR-03).
- [ ] 27 W3 VM Judge: Sequential Bake-Off of E-A vs E-B vs E-C on Real .elc Open + Holdout Traces -- `tasks/27-w3-vm-bakeoff-judge.toml` -- G24, G25, G26 -> G27 -- inline fail_cases
  Bad paths: Report both cold one-shot load speed and warm hot-loop throughput separately (never mask cold regressions in an average). (`TZ.md` FR-01, FR-04, FR-15, NFR-03, FR-10, NFR-01).
- [ ] 28 W3 Coding PoC C-A: Two-Level Paged Char-Table + u8x64 SIMD ASCII/UTF-8 Codec -- `tasks/28-w3-coding-poc-a-paged-simd.toml` -- G23 -> G28 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-02, FR-15, NFR-03, NFR-04).
- [ ] 29 W3 Coding PoC C-B: Range-Compressed Interval Char-Table + Streaming Table Codec -- `tasks/29-w3-coding-poc-b-interval-table.toml` -- G23 -> G29 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-02, FR-15, NFR-03).
- [ ] 30 W3 Coding Judge: Sequential Bake-Off of C-A vs C-B on Unicode, Raw-Byte & Char-Table Fixtures -- `tasks/30-w3-coding-bakeoff-judge.toml` -- G28, G29 -> G30 -- inline fail_cases
  Bad paths: Disqualify any branch substituting U+FFFD for raw Emacs bytes or failing char-table inheritance parity. (`TZ.md` FR-02, FR-15, NFR-03, NFR-01, NFR-04).
- [ ] 31 W3 Input/Keymap PoC K-A: Flattened Prefix-Trie Keymap Cache + Step-Wise C-g Command Loop -- `tasks/31-w3-input-poc-a-flat-trie.toml` -- G23 -> G31 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-06, FR-15, NFR-03).
- [ ] 32 W3 Input/Keymap PoC K-B: Hash-Indexed Keymap Inheritance Chain + Unified Event Queue -- `tasks/32-w3-input-poc-b-hash-chain.toml` -- G23 -> G32 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-06, FR-15, NFR-03).
- [ ] 33 W3 Input/Keymap Judge: Sequential Bake-Off of K-A vs K-B on Dense Keymaps & PTY Traces -- `tasks/33-w3-input-bakeoff-judge.toml` -- G31, G32 -> G33 -- inline fail_cases
  Bad paths: Disqualify any branch with wrong key precedence, missed C-g interrupt, or broken minibuffer recursion. (`TZ.md` FR-06, FR-15, NFR-03, NFR-01).
- [ ] 34 W3 Display PoC R-A: Pure caps: [] Viewport Retained DisplayList + 4 KiB Lazy Wrap Index -- `tasks/34-w3-display-poc-a-retained-dl.toml` -- G23 -> G34 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-06, FR-12, FR-15, NFR-03).
- [ ] 35 W3 Display PoC R-B: Incremental 2D Line-Hash Glyph Matrix + Scroll-Blit Diff Engine -- `tasks/35-w3-display-poc-b-matrix-blit.toml` -- G23 -> G35 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-06, FR-12, FR-15, NFR-03).
- [ ] 36 W3 Display Judge: Sequential Bake-Off of R-A vs R-B on PTY, 3.79 MiB Line & Overlay Frames -- `tasks/36-w3-display-bakeoff-judge.toml` -- G34, G35 -> G36 -- inline fail_cases
  Bad paths: Disqualify any branch with cell mismatch vs GNU Emacs 32 PTY frame or > 8 ms p99 frame time. (`TZ.md` FR-06, FR-12, FR-15, NFR-03, NFR-01).
- [ ] 37 W3 Edge/ABI PoC F-A: Thin Frontends + PinTable C-ABI v32 + Native JSON/XML/SQLite Codecs -- `tasks/37-w3-edge-poc-a-thin-pintable.toml` -- G23 -> G37 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-07, FR-08, FR-12, FR-15, FR-10).
- [ ] 38 W3 Edge/ABI PoC F-B: Direct Surface Multiplexer + Static Pinned C-ABI + Streaming Codecs -- `tasks/38-w3-edge-poc-b-direct-static.toml` -- G23 -> G38 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-07, FR-08, FR-12, FR-15).
- [ ] 39 W3 Edge/ABI Judge: Sequential Bake-Off of F-A vs F-B on TTY, Xvfb, Daemon, .so ABI & Codecs -- `tasks/39-w3-edge-bakeoff-judge.toml` -- G37, G38 -> G39 -- inline fail_cases
  Bad paths: Strictly isolate any GUI check under env -u WAYLAND_DISPLAY GDK_BACKEND=x11 xvfb-run -a (never touch live desktop). (`TZ.md` FR-07, FR-08, FR-12, FR-15, FR-10, NFR-01).
## Stage W4

- [ ] 40 RETRO-3 / WAVE-EXIT W3: Cross-Module Coherency Audit Across All Winning Branches -- `tasks/40-w4-retro-3-coherency-audit.toml` -- G27, G30, G33, G36, G39 -> G40 -- `scenarios/v5-w3-remaining-domains-gate.feature`
  Bad paths: Resolve every layout, ownership, or ABI mismatch explicitly before assembling the integrated vertical slice. (`TZ.md` FR-15, NFR-09, NFR-10, NFR-11).
- [ ] 41 W4: Assemble Isotope Integrated Vertical Slice Prototype with Live Built-In Tracer -- `tasks/41-w4-integrated-vertical-slice-poc.toml` -- G40 -> G41 -- inline fail_cases
  Bad paths: PoC violates Blood 0.0.22 taboos, diverges on E2E parity, or touches production packages (`TZ.md` FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-15, NFR-03, FR-11, NFR-01, NFR-02, NFR-08).
- [ ] 42 EPIC-EXIT V5 FINAL: Publish Evidence-Only Isotope Architecture, Audited C4/D2 Diagrams & Sign-Off -- `tasks/42-w4-epic-exit-v5-final-signoff.toml` -- G41 -> G42 -- `scenarios/v5-w4-final-signoff-gate.feature`
  Bad paths: Every ADR choice MUST cite observed ms/MiB/syscall numbers from W1..W4 verdict YAMLs; verify core/, cli/, bootstrap/, compiler/, vm/, emacs/, artifacts/oracle/ remain completely untouched. (`TZ.md` FR-13, FR-14, FR-15, NFR-07, NFR-10, NFR-11, NFR-12).
