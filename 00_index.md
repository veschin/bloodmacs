# bloodmacs / Isotope — V4 Architecture Epics Workspace Index

1. **Read first (empty-session entrypoint):**
   - [AGENTS.md](AGENTS.md) (Zero-Trust rules, Owner Architect/PO communication contract — zero code dumps to owner, English-only repo artifacts).
   - [TZ.md](TZ.md) (`FR-01..15`, `NFR-01..12`, including `2027-01-01` V4 Isotope Architecture Design Epics `E1..E3`).
   - [TODO.md](TODO.md) (generated from atomic `tasks/01..22-*.toml`), [card.json](card.json), [docs/contracts/arch-vnext-quality.md](docs/contracts/arch-vnext-quality.md), and [docs/contracts/arch_vnext_judge_manifest.json](docs/contracts/arch_vnext_judge_manifest.json).
   - Frozen Mechanical Judge: [scripts/audit/check_arch_vnext.py](scripts/audit/check_arch_vnext.py) (MUST NOT be weakened; SHA-256 pinned in `arch_vnext_judge_manifest.json`; calibrated `8/8` via `--planted-bad`).
   - D2 Diagram Server: local `d2-server` at `http://localhost:3333` via `/home/veschin/.gemini/config/skills/d2/scripts/d2ctl.sh` (`--style c4 --auto-trace --best-seed` for C4 diagrams; `layout: sequence` or `--best-seed` for runtime diagrams; mandatory PNG preview visual inspection logged with SHA-256 in `diagrams/visual_audit_log.json`).

2. **Active V4 Architecture Epics (`01..22`, Pure Architecture Design — Zero Product Code Mutations):**
   - **Epic 1 (`E1`, Tasks `01..08`) — As-Is GNU Emacs 32.0.50 (`docs/arch/vnext/01-as-is-emacs/`):**
     - `01` (`probe`, `architect-neon`): Deterministic extractor over `artifacts/audit/v3_passports.tar.gz` (`204` slices, `180` files, `2,003` FPs, `1,677` contracts) + `emacs/src/*.h/*.c` -> `artifacts/audit/emacs32_arch_digest.json`.
     - Parallel Batch `E1-B1` (`worker`, disjoint files): `02` (`M1` Runtime/VM/GC), `03` (`M2+M3` Buffer/Text/Search), `04` (`M4+M5+M6+M8` UI/Redisplay/PGTK), `05` (`M7` OS/IO/ABI/Daemon) — each with live-verified `emacs/` citations and audited D2 diagram.
     - `06` (`gate`, `retro`): `RETRO-E1-1` — deep audit of `01..04` vs digest + live citations + visual PNG inspection.
     - `07` (`impl`, `architect-neon`): `00-overview.md` (3 C4 D2 diagrams) + `05-compatibility-contract-matrix.md` (100% 180-file classification into `Must-Keep 1:1 / Edge-Case / Replaceable Nucleus`).
     - `08` (`gate`, `wave_exit`): `EPIC-EXIT E1` — `check_arch_vnext.py --epic E1` + independent 6-point Zero-Trust review.
   - **Epic 2 (`E2`, Tasks `09..16`) — As-Is Bloodmacs (`docs/arch/vnext/02-as-is-bloodmacs/`):**
     - `09` (`probe`, `architect-neon`): Deterministic full codebase X-ray (`core/` + `cli/` `.blood`/`.c`), Blood 0.0.22 feature census, JIT bailout census, live profiles (`bdoom sync`, `bdoom run`, `SPC SPC`, `z m`, VM micro-matrix) -> `artifacts/audit/bloodmacs_arch_xray.json`.
     - Parallel Batch `E2-B1` (`worker`, disjoint files): `10` (`M1` VM/JIT/GC forensics), `11` (`M2+M3` Text/Search/SIMD forensics), `12` (`M4..M8` UI/Display/PGTK forensics), `13` (`M7` OS/IO/C-Bridge forensics) — all 5 forensic axes + live-verified `core/` citations + audited D2 diagrams.
     - `14` (`gate`, `retro`): `RETRO-E2-1` — deep audit of `01..04` vs X-ray + live profiles + visual PNG inspection.
     - `15` (`impl`, `architect-neon`): `00-overview.md` (3 C4 D2 diagrams) + `05-keep-refactor-rewrite-matrix.md` (100% production file `Keep/Refactor/Rewrite/Delete` matrix + Blood 0.0.22 gap + ranked `B01..B10` bottlenecks).
     - `16` (`gate`, `wave_exit`): `EPIC-EXIT E2` — `check_arch_vnext.py --epic E2` + independent 6-point Zero-Trust review.
   - **Epic 3 (`E3`, Tasks `17..22`) — To-Be Isotope (`docs/arch/vnext/03-to-be-isotope/`):**
     - Parallel Batch `E3-B1` (`worker`, disjoint files): `17` (`01-isotope-vm-core.md`), `18` (`02-emacs-compatibility-layer.md`), `19` (`03-concurrency-display-and-daemon.md`) — each with target budgets tied to E2 baselines, Blood 0.0.22 superpower mapping, failure/invalidation paths, and audited D2 diagram.
     - `20` (`gate`, `retro`): `RETRO-E3-1` — adversarial principal-engineer critique of `01..03` (attack cache invalidation, GC roots, thread safety, Elisp edge cases) + visual PNG inspection.
     - `21` (`impl`, `architect-neon`): `00-overview.md` (3 C4 D2 diagrams) + `04-adr-catalog.md` (`>= 10` ADRs with all 8 mandatory subsections including Rejected Alternatives and runnable PoC commands) + `05-poc-first-migration-roadmap.md` (100% traceability `B01..B10` + `M1..M8` -> `ADR-NN` + `PoC-NN` + Wave).
     - `22` (`gate`, `wave_exit`): `EPIC-EXIT E3 FINAL` — `check_arch_vnext.py --all` + `check_arch_vnext.py --planted-bad` + independent 6-point Zero-Trust review + `todo.py validate && audit-links`.

3. **Immutable Archives & Frozen Data:**
   - Archives: `archive/v1-pre-redesign`, `archive/v2-w0-w3`, `archive/v3-d1-d4`.
   - Self-contained Emacs 32.0.50 204-slice passport archive: `artifacts/audit/v3_passports.tar.gz` (`204` JSONs, `180` files, `2,003` FPs, `1,677` contracts).
   - Frozen performance & parity baselines: `artifacts/audit/snapshot_w3.json`, `artifacts/audit/snapshot_d4.json`, `artifacts/audit/d4_profile_final.json`.
   - Read-only oracles (NEVER modify): `emacs/`, `artifacts/oracle/`, `docs/design/`, `flp/`.

4. **Start-of-Session Commands (MUST exit `0`):**
   ```sh
   TODO="python3 /home/veschin/.gemini/config/skills/rdd/scripts/todo.py --root /home/veschin/work/bloodmacs"
   $TODO validate && $TODO audit-links && $TODO next
   python3 scripts/audit/check_arch_vnext.py --verify-manifest && python3 scripts/audit/check_arch_vnext.py --planted-bad
   ```
