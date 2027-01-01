# Contract: Isotope V4 Architecture, Research & Learning PoCs Quality Gate

## 1. Purpose

This contract defines the mechanical quality rules for the V4 architecture blueprint under `docs/arch/vnext/`:

1. **Epic 1 (`E1` — As-Is GNU Emacs 32.0.50):** `docs/arch/vnext/01-as-is-emacs/`
2. **Epic 2 (`E2` — As-Is Bloodmacs & Platform Boundary):** `docs/arch/vnext/02-as-is-bloodmacs/`
3. **Stage R1 (`R1` — Comparative Research & Blood 0.0.22 Learning PoCs):** `docs/arch/vnext/03-research-and-pocs/`
4. **Epic 3 (`E3` — To-Be Isotope, Rolling-Wave, Owner-Gated):** `docs/arch/vnext/04-to-be-isotope/` (unlocked ONLY after owner review of `E1 + E2 + R1`, with ZERO pre-baked technical solutions hardcoded in the judge).

## 2. Hard Invariants (Enforced by `scripts/audit/check_arch_vnext.py`)

1. **Strict Language & Public Hygiene:**
   - Strictly English-only (`0` Cyrillic characters).
   - Zero private local machine paths (`/home/<user>`, `/Users/<user>`).
   - Zero personal/unreproducible environment names (`metabase`, `bdoom`) in public architecture contracts or docs.
   - Zero unfinished placeholders (`TBD`, `TODO`, `FIXME`, `to be determined`, `coming soon`).
2. **Complete, Honest Machine-Extracted Ground Truth (Zero Omissions):**
   - `E1` generates `artifacts/audit/emacs32_arch_digest.json` covering **all `152` `emacs/src/*.c`** (classified into active Linux/PGTK, macOS, Windows, and other platform files — explicitly including active Linux C files omitted from V3's 180-file passport set), **all `98` `emacs/src/*.h`**, `emacs/lib-src/`, `emacs/lisp/` scale census, and full reconciliation with `artifacts/audit/v3_passports.tar.gz` (`204` slices, `180` files, `2,003` FPs, `1,677` contracts).
   - `E2` generates `artifacts/audit/bloodmacs_arch_xray.json` covering **all 5 production workspace packages** (`core`, `cli`, `bootstrap`, `compiler`, `vm`) plus read-only boundary inventory of `flp/` & `docs/design/`, an honest Blood 0.0.22 feature census, JIT eligibility/bailout scan, and live reproducible vanilla/open A/B profiles (`cold_batch_Q`, `source_el_load`, `elisp_benchmarks`, `json_parse_10mb`, `org_50mb_scan`, `org_folding`, `byte_compile_batch`, `pty_interactive_responsiveness`, `alloc_profile`).
   - `R1` executes standalone Blood 0.0.22 learning PoCs under `rnd/isotope_pocs/` (never mutating production packages) and records raw measured results in `artifacts/audit/isotope_learning_pocs.json`.
3. **Substantive Live-Verified Source Citations (Zero Blank-Line Gaming):**
   - Every backticked citation `` `path/to/file.ext:LINE` `` or `` `path/to/file.ext:START-END` `` MUST resolve to an existing file, stay within line bounds, AND contain at least one substantive non-empty, non-comment-only line inside the cited range.
4. **Formal D2 v0.12 Diagrams (`d2-server` `/audit` + Visual PNG Inspection):**
   - Every required C4 (`--style c4 --auto-trace --best-seed`) and runtime/sequence `.d2` MUST pass live `POST http://localhost:3333/audit` (`ok: true`) and have a sibling `.svg` + `.visual_audit.json` whose `d2_sha256` matches the `.d2` file and records `>= 2` concrete visual inspection checks.
5. **Real Table-Row Verification (Not Substring Gaming):**
   - `E1/00-overview.md` MUST contain Markdown table rows covering all `8` domains (`M1..M8`) and explicitly reconciling the `152` `src/*.c` files (including omitted Linux C files and macOS/Windows platform adapters).
   - `E2/00-overview.md` MUST contain Markdown table rows for all `5` workspace packages (`core`, `cli`, `bootstrap`, `compiler`, `vm`) with explicit disposition (`Keep`/`Refactor`/`Rewrite`/`Delete`) and ranked bottlenecks `B01..B10` backed by numeric measurements in table cells.
   - `R1/02-blood-learning-pocs.md` MUST contain Markdown table rows for all `4` learning PoCs (`PoC-1`..`PoC-4`) with numeric measurements matching `artifacts/audit/isotope_learning_pocs.json`.
   - `E3` (when unlocked after owner review) enforces open-ended architectural rigor (scope, boundaries, `>= 6` falsifiable 8-section ADRs with `Rejected Alternatives` and runnable `PoC Verification Command`, and traceability to `B01..B10` + `M1..M8`) without pre-dictating any specific technical mechanism.
6. **Frozen Judge Separation of Powers:**
   - SHA-256 hashes of `scripts/audit/check_arch_vnext.py` and `docs/contracts/arch-vnext-quality.md` are pinned in `docs/contracts/arch_vnext_judge_manifest.json`.
   - `python3 scripts/audit/check_arch_vnext.py --planted-bad` MUST catch `8/8` synthetic sabotage cases.
