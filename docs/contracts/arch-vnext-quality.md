# Contract: Isotope VNext Architecture Documentation Quality & Frozen Judge (`E1..E3`)

## 1. Purpose

This contract defines the non-negotiable mechanical quality rules for the three architectural design epics in `docs/arch/vnext/`:

1. **Epic 1 (`E1` — As-Is GNU Emacs 32.0.50):** `docs/arch/vnext/01-as-is-emacs/`
2. **Epic 2 (`E2` — As-Is Bloodmacs):** `docs/arch/vnext/02-as-is-bloodmacs/`
3. **Epic 3 (`E3` — To-Be Isotope):** `docs/arch/vnext/03-to-be-isotope/`

The goal is to eliminate shallow summaries, hallucinated citations, unverified claims, uninspected diagrams, and unactionable architecture prose. Every document MUST be directly usable as a blueprint for designing and building **Isotope**.

## 2. Hard Invariants (Mechanically Enforced by `scripts/audit/check_arch_vnext.py`)

1. **Strict Language & Public Hygiene:**
   - Strictly English-only (`0` Cyrillic characters).
   - Zero private local machine paths (`/home/<user>`, `/Users/<user>`).
   - Zero unfinished placeholders (`TBD`, `TODO`, `FIXME`, `to be determined`, `coming soon`).
2. **Machine-Extracted Ground Truth First (Zero Memory Estimation):**
   - `E1` MUST first generate `artifacts/audit/emacs32_arch_digest.json` deterministically from `artifacts/audit/v3_passports.tar.gz` (`204` slices, `180` files, `2,003` FPs, `1,677` contracts), `emacs/src/*.h/*.c`, and live Oracle Emacs 32.0.50 (`artifacts/oracle/install/bin/emacs`).
   - `E2` MUST first generate `artifacts/audit/bloodmacs_arch_xray.json` deterministically from every production `.blood` and `.c` file under `core/` and `cli/`, Blood 0.0.22 feature utilization scans, JIT bailout scans, and live measured profiles (`bdoom sync`, `bdoom run`, `SPC SPC`, `z m`, VM micro-matrix).
3. **Live-Verified Source Citations (Zero Hallucinations):**
   - Every backticked source citation `` `path/to/file.ext:LINE` `` or `` `path/to/file.ext:START-END` `` is checked live against the repository filesystem.
   - The target file MUST exist and `1 <= START <= END <= actual_line_count`.
   - Every deep domain document MUST meet its minimum distinct live-verified citation floor (`>= 25` for E1/E2 domain docs, `>= 30` for M4-M8 UI/redisplay, `>= 15` for E3 core specs).
4. **Formal D2 v0.12 Diagrams (`d2-server` `/audit` + Visual PNG Inspection):**
   - Every epic embeds required C4 (`--style c4 --auto-trace --best-seed`) and runtime sequence/dataflow (`layout: sequence` or `tala`) diagrams as `.svg` exported from sibling `.d2` sources in `diagrams/`.
   - Every `.d2` MUST pass live `POST http://localhost:3333/audit` with `ok: true` and `0` hard defects.
   - Every `.d2` MUST have a matching SHA-256 visual audit record (`diagrams/<stem>.visual_audit.json` for disjoint parallel workers, or an entry in `diagrams/visual_audit_log.json`) confirming PNG preview inspection and recording `>= 2` concrete `checks_performed`. Editing a `.d2` invalidates its SHA-256 until re-audited visually.
5. **100% Denominator Coverage (Zero Silent Omissions):**
   - `E1/05-compatibility-contract-matrix.md` MUST classify **100% of all `180` files** from `emacs32_arch_digest.json` into `Must-Keep 1:1`, `Edge-Case`, or `Replaceable Nucleus`.
   - `E2/05-keep-refactor-rewrite-matrix.md` MUST assign **100% of production `.blood` and `.c` files** from `bloodmacs_arch_xray.json` an explicit `Keep`, `Refactor`, `Rewrite`, or `Delete` disposition.
   - `E3/04-adr-catalog.md` MUST contain **at least `10` numbered ADRs** (`## ADR-01:` .. `## ADR-10:`+), each with all 8 mandatory subsections (`Context`, `Decision`, `Rejected Alternatives` with `>= 2` concrete alternatives, `Compatibility Invariants`, `Target Metrics`, `Failure and Invalidation Modes`, `PoC Verification Command` with a fenced code block, and `Risks and Rollback`).
   - `E3/05-poc-first-migration-roadmap.md` MUST trace every Top-10 E2 bottleneck (`B01..B10`) and every E1 domain (`M1..M8`) to explicit `ADR-NN` + `PoC-NN` + target wave.
6. **Frozen Judge Separation of Powers:**
   - The SHA-256 hashes of `scripts/audit/check_arch_vnext.py` and `docs/contracts/arch-vnext-quality.md` are pinned in `docs/contracts/arch_vnext_judge_manifest.json`.
   - Executing sessions MUST NOT weaken thresholds or edit the frozen judge without explicit owner approval.
   - `python3 scripts/audit/check_arch_vnext.py --planted-bad` MUST pass (`8/8` planted sabotages caught).
