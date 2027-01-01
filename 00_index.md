# Isotope — V5 Code-Driven Architecture & Multi-E2E PoC Bake-Offs Index

1. **Read first (empty-session entrypoint):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust rules, Owner Architect/PO communication contract, English-only repo artifacts, sequential build discipline).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`).
   - [TODO.md](TODO.md) (generated from 42 hyper-atomic `tasks/01..42-*.toml`), [card.json](card.json), [docs/contracts/isotope-bakeoff.md](docs/contracts/isotope-bakeoff.md).
   - Measured E2E Oracle & 311-Package Doom Audit: `scripts/e2e_xray/`, `e2e_xray_out/GLOBAL_ARCHITECTURE_ATLAS.yaml`, `e2e_xray_out/doom_311_audit.yaml`.

2. **Active V5 Plan (`01..42`, Zero Fantasy Points, Zero Production Code Mutations):**
   - **Wave `W0` (`01..05`) — Foundation, 100% Primitive Audit & Open/Holdout Fixtures:**
     - `01` (`W0-B1`): Fix 34th E2E scenario (`w4_03_whichkey_hydra_transient_menus.el`) -> `34/34` PASS (`170` steps).
     - `02` (`W0-B1`): Bottom-up 100% ownership audit of all `1,516` GNU Emacs 32 C-primitives + `170` E2E steps (`0` orphans) -> `docs/arch/isotope/module_ownership_map.yaml`.
     - `03` (`W0-B2`): Extract SHA-256 pinned **Open** and **Hidden Holdout** Multi-E2E Fixture Packs (`e2e_fixtures/open/`, `e2e_fixtures/holdout/`).
     - `04` (`W0-B2`): Build calibrated Bake-Off Judge (`scripts/bakeoff/judge.py`) + Blood 0.0.22 shared harness (`rnd/isotope_bakeoff/common/`).
     - `05` (`wave_exit`): `WAVE-EXIT W0`.
   - **Wave `W1` (`06..10`) — System Integration & Glue Architecture Bake-Off (3 Parallel Neons -> Judge):**
     - `06..08` (`W1-B1`): 3 competing Blood 0.0.22 glue PoCs (`S-A` Entity-Handle World, `S-B` Blood Effects `needs`/`provide`, `S-C` Tight Core + Typed Event/Snapshot Bus) with built-in toggleable tracer & 1-point extension hook.
     - `09` (`gate`): Sequential Glue Bake-Off Judge (`W1_glue_verdict.yaml`).
     - `10` (`retro`): `RETRO-1 / WAVE-EXIT W1`.
   - **Wave `W2` (`11..23`) — Top-3 Measured Bottleneck Module Bake-Offs (9 Parallel Neons -> 3 Judges):**
     - `11..14` (`W2-DOC` -> Judge): Document, Syntax & Search (`D-A` Dual-Mode Gap+SIMD+Cursor+PPSS, `D-B` B-Tree Rope, `D-C` Piece Table).
     - `15..18` (`W2-MEM` -> Judge): Memory, Values & Strings (`M-A` Dual-Region CoW, `M-B` Bump Nursery+Arena+SSO, `M-C` Mark-Region Immix-lite).
     - `19..22` (`W2-VFS` -> Judge): Reactor, VFS, Loader & Subprocesses (`V-A` Inotify+ZeroFork Git, `V-B` StatCache+GitCoProc, `V-C` Mmap Snapshot+SIMD Handler Guard).
     - `23` (`retro`): `RETRO-2 / WAVE-EXIT W2`.
   - **Wave `W3` (`24..39`) — Remaining Core Domain Bake-Offs (11 Parallel Neons -> 5 Judges):**
     - `24..27` (`W3-VM` -> Judge): Execution Engine & Compiler (`E-A` RegVM+BaselineJIT, `E-B` StackVM+IC, `E-C` Hot-Block Compiler).
     - `28..30` (`W3-CHAR` -> Judge): Coding, Char-Tables & Unicode (`C-A` Paged+SIMD, `C-B` Range-Interval).
     - `31..33` (`W3-INP` -> Judge): Interactive Command Loop, Keymaps & Input (`K-A` Flat Prefix-Trie, `K-B` Epoch Hash-Chain).
     - `34..36` (`W3-DISP` -> Judge): Scene, Layout & Pure Redisplay (`R-A` Pure Viewport RetainedDL, `R-B` 2D Matrix+ScrollBlit).
     - `37..39` (`W3-EDGE` -> Judge): Built-in Codecs & Frontends/Daemon/C-ABI v32 (`F-A` Thin Frontends+PinTable ABI, `F-B` Direct Multiplexer+Static ABI).
   - **Wave `W4` (`40..42`) — Vertical Slice Prototype & Final Evidence-Backed Sign-Off:**
     - `40` (`retro`): `RETRO-3` Cross-Module Coherency Audit across all winning branches.
     - `41` (`W4-INT`): Integrated Vertical Slice Prototype (`rnd/isotope_bakeoff/integrated_slice/`) with live built-in tracer tested against GNU Emacs 32 E2E oracle.
     - `42` (`wave_exit`): `EPIC-EXIT V5 FINAL` (`docs/arch/isotope/FINAL_ARCHITECTURE.md`, audited C4/D2 diagrams, evidence-only ADRs).

3. **Immutable Archives & Read-Only Inputs:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`, `archive/v4-as-is-e2e-xray`, `artifacts/audit/v3_passports.tar.gz`.
   - Read-only oracles & platform specs (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.
