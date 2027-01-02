# NEON_PACK_BRIEF_CONTRACT.v1 — Unbiased Per-Module Competing Architect Brief Contract

**Purpose:** Guarantee that every Wave W2 per-module pack of competing `Gemini Neon (High)` architects (`2-3` independent architects per module across all `14` modules in `docs/arch/isotope/module_ownership_map.yaml`) receives byte-identical inputs/outputs, full architectural freedom unobstructed by coordinator preconceptions, and direct primary-source access to Blood 0.0.22 and GNU Emacs 32.0.50.

---

## 1. Non-Negotiable Anti-Bias & Anti-Leakage Laws

1. **Byte-Identical Blind Packet:** Every competing Neon inside a module pack receives the **exact same**:
   - Open executable packs (`e2e_fixtures/open/module_packs/<module_id>/`),
   - Opaque module facade signature (`pub fn exec_module<T: pkg_l0_core.TraceSink>(...) -> pkg_l0_core.ModuleResult`),
   - GNU Emacs 32.0.50 behavioral invariants, speed class (`class_a_micro` | `class_a_coarse` | `class_b_ffi`), execution contour, and capability allowlist.
2. **Zero Coordinator Algorithm Prescription (Enforced by `scripts/bakeoff/lint_neon_brief.py`):**
   - A brief MUST NEVER prescribe or hint specific internal data structures or algorithms (e.g., *"use a gap buffer"*, *"implement a piece table"*, *"build a B-tree"*, *"use a nursery GC"*).
   - Briefs state **ONLY** workload physics (measured counts/sizes from `GLOBAL_ARCHITECTURE_ATLAS.json`), exact inputs/outputs, observable Emacs 32.0.50 invariants, and Blood 0.0.22 platform constraints.
3. **Zero Holdout Leakage (Enforced by `scripts/bakeoff/lint_neon_brief.py`):**
   - Briefs MUST NEVER reference `e2e_fixtures/holdout/`, Holdout filenames, Holdout `source_id`s, or Holdout checkpoint digests.
4. **Mandatory Primary-Source Grounding (Defeats Coordinator Knowledge Ceiling):**
   - Every brief MUST point directly to primary sources on disk so Neons never rely on second-hand coordinator summaries:
     - Read-only GNU Emacs 32.0.50 C sources (`emacs/src/*.c` files owned by `<module_id>`),
     - Live Blood 0.0.22 specification & stdlib reference (`/home/veschin/.gemini/config/skills/blood-lang/SKILL.md` + `references/` + `blood map --sig std/...`),
     - External SOTA literature search (`search_web`) permitted during each Neon's Stage 2 research phase.
5. **Three Orthogonal System-Physics Optimization Charters (Defeats "3-Clone" Groupthink):**
   - Without dictating algorithms, the 3 competing Neons in a pack are assigned strictly orthogonal optimization lenses over the identical input/output contract:
     - **Charter A (`cache_and_native_stack`):** Maximize CPU cache locality, flat memory layouts, and native Blood 0.0.22 zero-copy/SIMD/ownership primitives.
     - **Charter B (`worst_case_and_zero_alloc`):** Minimize worst-case tail latency, pathological-input asymptotic cliffs (500k-char lines, dense overlays, burst edits), and heap allocation/copy counts.
     - **Charter C (`alternative_paradigm`):** Explore a genuinely distinct structural paradigm (lazy/incremental materialization, compact bitset/indexed encodings, immutable/persistent sharing, or safe parallel/vectorized execution) to test whether a non-traditional design beats classic Emacs C internals on modern hardware.
6. **Read-Only Glue Seam Revision Channel (`seam_revision_proposal.yaml`):**
   - Competing Neons work strictly inside their disjoint directory (`rnd/isotope_bakeoff/modules/<module_id>/<cand_id>/`) and NEVER edit `winner_skeleton/` or production packages.
   - Any Neon discovering that a W1 glue boundary restricts a superior module layout MAY emit an optional read-only `seam_revision_proposal.yaml` (carrying ZERO bake-off scoring credit) for empirical evaluation at the **Mid-Wave Glue Check (`L3`)** and the **Post-W2 Glue Revision Gate (`L6`)**.
7. **Monotonic Oracle Hardening Ratchet (`oracle_version`):**
   - Whenever any module battle or blocking `RETRO` uncovers a new behavioral blind spot, boundary condition (like Stage 4's `OP_INSERT_AT_MARKER`), or cheating vector, the coordinator increments `oracle_version` in `e2e_fixtures/module_manifest.json`, appends a new calibrated check, and re-verifies previously locked lower-layer winners against the hardened oracle.
8. **Strict Host Isolation:**
   - Competing Neons NEVER run `blood build`, `blood check`, or `blood test`. Only the coordinator runs sequential builds and `scripts/bakeoff/judge.py --domain <module_id>` at `nice -n 19`, `BLOOD_JOBS=1`.
