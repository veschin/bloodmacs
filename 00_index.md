# bloodmacs / Isotope — V4 Architecture, Research & Learning PoCs Index

1. **Read first (empty-session entrypoint):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust rules, Owner Architect/PO communication contract, English-only repo artifacts).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`, including `2027-01-01 (Rev 2)` Bias-Free V4 Overhaul).
   - [TODO.md](TODO.md) (generated from atomic `tasks/01..12-*.toml`), [card.json](card.json), [docs/contracts/arch-vnext-quality.md](docs/contracts/arch-vnext-quality.md), and [docs/contracts/arch_vnext_judge_manifest.json](docs/contracts/arch_vnext_judge_manifest.json).
   - Frozen Mechanical Judge: [scripts/audit/check_arch_vnext.py](scripts/audit/check_arch_vnext.py) (SHA-256 pinned, `8/8` `--planted-bad` calibrated, substantive citation check, table-row check, live `d2-server /audit`, zero pre-baked E3 solutions).

2. **Active V4 Plan (`01..12`, Zero Production Code Mutations):**
   - **Epic 1 (`E1`, Tasks `01..04`) — As-Is GNU Emacs 32.0.50 (`docs/arch/vnext/01-as-is-emacs/`):**
     - `01` (`probe`): Full deterministic extractor (`152` `src/*.c` incl. omitted Linux C files & macOS/Windows adapters, `98` `src/*.h`, `lib-src`, `emacs/lisp` census, `204` V3 passports) -> `artifacts/audit/emacs32_arch_digest.json`.
     - Parallel Batch `E1-B1`: `02` (`01-core-runtime-text-os.md` + D2), `03` (`02-ui-redisplay-platforms.md` + D2).
     - `04` (`wave_exit`): `00-overview.md` (3 C4 D2 diagrams + full denominator reconciliation) + `EPIC-EXIT E1`.
   - **Epic 2 (`E2`, Tasks `05..08`) — As-Is Bloodmacs & Platform Boundary (`docs/arch/vnext/02-as-is-bloodmacs/`):**
     - `05` (`probe`): Full 5-package workspace X-ray (`core`, `cli`, `bootstrap`, `compiler`, `vm`) + `flp/` & P4+ boundary + Blood 0.0.22 census + JIT census + reproducible vanilla A/B profiles -> `artifacts/audit/bloodmacs_arch_xray.json`.
     - Parallel Batch `E2-B1`: `06` (`01-engine-compiler-bootstrap-forensics.md` + D2), `07` (`02-ui-os-abi-platform-forensics.md` + D2).
     - `08` (`wave_exit`): `00-overview.md` (3 C4 D2 diagrams + 5-package disposition + ranked `B01..B10`) + `EPIC-EXIT E2`.
   - **Stage `R1` (Tasks `09..10`) — Comparative Research & Blood 0.0.22 Learning PoCs (`docs/arch/vnext/03-research-and-pocs/`):**
     - `09` (`probe`): SOTA architecture research (VMs, editors, compatibility isolation, sandboxing).
     - `10` (`probe`): 4 standalone compiled Blood 0.0.22 learning PoCs (`rnd/isotope_pocs/`) -> `artifacts/audit/isotope_learning_pocs.json` + `02-blood-learning-pocs.md`.
   - **Epic 3 (`E3`, Tasks `11..12`) — Owner Review Gate & Bias-Free To-Be Isotope (`docs/arch/vnext/04-to-be-isotope/`):**
     - `11` (`retro` gate): Present verified As-Is (`E1 + E2`) + Research & PoCs (`R1`) to owner before locking Isotope scope/ADRs.
     - `12` (`impl`): To-Be Isotope Architecture, C4 diagrams, ADRs, and Migration Roadmap (unlocked strictly after Owner Review Gate `G11`).

3. **Immutable Archives & Read-Only Inputs:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`, `artifacts/audit/v3_passports.tar.gz`.
   - Read-only oracles & platform specs (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.
