# Competing Architect Brief — `Buffer_Text_Markers` (`L2`, Charter C: `alternative_paradigm`)

## 1. Mission & Assigned Workspace
- **Module:** `Buffer_Text_Markers` (`L2`, `target_pkg = pkg_l2_buffer`, `caps: []` (strictly pure Blood, zero FFI), `speed_class` = `class_a_micro` (`<= 1.00x` vs live GNU Emacs 32.0.50 `.eln`, target `<= 0.80x`)).
- **Your Disjoint Workspace:** `rnd/isotope_bakeoff/modules/Buffer_Text_Markers/cand_c_alt_paradigm/`
- **Frozen Files (DO NOT MODIFY — SHA-256 locked by Judge):**
  - `workspace.blood`
  - `pkg_l0_core/*` (immutable frozen L0 winner)
  - `pkg_l1_coding/*` (immutable frozen L1 winner)
  - `pkg_l2_buffer/package.blood` (`caps: []`)
  - `app/package.blood`, `app/main.blood`
- **Your Deliverables (strictly inside your workspace):**
  1. `DESIGN_PASSPORT.md`: concise English design record covering primary research findings, adversarial critique, >=3 design refinement passes, internal storage/index/marker layouts, boundary/error invariants, memory/pause bounds, and Blood 0.0.22 zero-clone proof.
  2. Complete, zero-stub Blood 0.0.22 domain code in `pkg_l2_buffer/*.blood` (excluding `package.blood`) implementing `BufferEngine`, `BufStepOutcome`, and constants per `pkg_l2_buffer/API_CONTRACT.txt`.
  3. Optional read-only `seam_revision_proposal.yaml` (zero scoring credit) if any lower-layer or W1 glue seam constrained a superior design.

## 2. Orthogonal Optimization Charter — Charter C: `alternative_paradigm`
- **Primary Optimization Lens:** Explore a fundamentally non-Emacs-C paradigm from modern systems/editor-engine literature (e.g., sublinear-random-edit structural representation, summarized hierarchical indexing, append-only or split-block architecture) that avoids linear byte-shifting cliffs on far-apart edits while maintaining fast char/byte coordinate translation.
- **Freedom of Architecture:** Zero specific internal data structures or algorithms are prescribed. Design purely from first principles, GNU Emacs 32.0.50 primary C semantics, and measured workload physics.

## 3. Primary Sources & Open Inputs (Byte-Identical Across All Competitors)
- **Open Executable Packs (`BOP1` v2 + corpora):** `e2e_fixtures/open/module_packs/Buffer_Text_Markers/` (`open_01`, `open_02`, `open_03`).
- **Exact Frozen Driver & Public API Contract:**
  - `rnd/isotope_bakeoff/modules/Buffer_Text_Markers/cand_c_alt_paradigm/app/main.blood`
  - `rnd/isotope_bakeoff/modules/Buffer_Text_Markers/cand_c_alt_paradigm/pkg_l2_buffer/API_CONTRACT.txt`
  - `rnd/isotope_bakeoff/modules/Buffer_Text_Markers/cand_c_alt_paradigm/pkg_l1_coding/API_CONTRACT.txt`
  - `rnd/isotope_bakeoff/modules/Buffer_Text_Markers/cand_c_alt_paradigm/pkg_l0_core/API_CONTRACT.txt`
  - `docs/arch/isotope/w2_m03_buffer_text_markers_spec.yaml`
- **Primary GNU Emacs 32.0.50 C Sources (read-only):** `emacs/src/buffer.c`, `emacs/src/buffer.h`, `emacs/src/insdel.c`, `emacs/src/marker.c`, `emacs/src/editfns.c`, `emacs/src/character.c`.
- **Primary Blood 0.0.22 Reference:** `/home/veschin/.agents/skills/blood-lang/SKILL.md` (and sibling `references/`), plus read-only `blood map --sig 'std.*'` and `blood guide ...`. External SOTA literature search is permitted during Stage 2 research.

## 4. Measured Workload Physics & Target Domain Reality
- Both unibyte buffers (raw bytes `0x00..0xFF`, `char_pos == byte_pos`) and multibyte MULE UTF-8 buffers (ASCII + Latin-1/Cyrillic/Greek/CJK/Emoji + lossless raw `BYTE8` `0x3FFF80..0x3FFFFF`) across 48 KiB to 128+ KiB active buffers.
- Workload spans clustered localized typing, random far-apart point jumps across 128 KiB text, large-block inserts/deletes, dense `position-bytes`/`byte-to-position`/`char-after` queries, 32 active markers across 2 buffers with exact `m.pos == pt` boundary insertions, narrowing/widening, two-phase upward `after-change-functions` hook yields, `insert-buffer-substring`, and L2->L1->L0 extraction.

## 5. Exact Observable GNU Emacs 32.0.50 Invariants (Must Match Bit-For-Bit)
1. **Unibyte & Multibyte Positions:** 1-based char positions `[1, size+1]` and 1-based byte positions `[1, byte_len+1]`. Invalid UTF-8 bytes `b in 0x80..0xFF` decode to Emacs `BYTE8` `0x3FFF80 | (b & 0x7F)` (2-byte MULE UTF-8 `0xC0|((b>>6)&1), 0x80|(b&0x3F)`) and round-trip losslessly via `extract_l0_l1_mix` through frozen `pkg_l1_coding` + `pkg_l0_core`.
2. **Exact 32-Marker Semantics:** On insert of `n > 0` chars at `old_pt`, markers on that buffer with `m > old_pt` shift `+n`; markers with `m == old_pt` shift `+n` iff `insertion_type == true`. On delete `[lo, hi)`, markers in `(lo, hi]` clamp to `lo` and markers `> hi` shift `-(hi - lo)`.
3. **Narrowing & Bounds:** `narrow_to_region` validates `[1, size+1]` and clamps `point`; `goto_char_rel` clamps to `[begv, zv]`; `delete_region` validates `[begv, zv]` and checks `read_only` when `lo < hi`.
4. **Two-Phase `BufStepOutcome` Hook Yield:** Never use `Mutex` layers; when `after_change_hook` is enabled on a buffer and an edit mutates `> 0` chars, return `STEP_YIELD_AFTER_CHANGE { beg, end, old_len }`. Init and failed ops MUST NEVER yield.
5. **2-Phase Error Recovery:** Read-only insert/delete returns `STEP_SIGNAL_ERR (ERR_BUFFER_READ_ONLY = 20)`; out-of-range narrow/delete returns `STEP_SIGNAL_ERR (ERR_ARGS_OUT_OF_RANGE = 2)` leaving text, point, narrowing, and all 32 markers uncorrupted.
6. **Zero-Cost Tracing:** Every `sink: T` method emits real `sink.emit_hot(2u16, op_id, payload)` (or `emit_boundary`) with distinct `op_id`s (`edge_popcount >= 4`, OFF `<= 1.0%`, ON `< 15.0%`).

## 6. Hard Governance, Clean-Room & Host Discipline
- **Clean-Room Ban:** NEVER access legacy v1 sources (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `libs/`, `abi/`, `os/`, `editor/`, `ui/`, `text/`), `docs/contracts/elisp-runtime.md`, `rnd/isotope_bakeoff/modules/calibration/`, or sibling candidates.
- **Zero Holdout Access:** Hidden Holdout and Metamorphic packs are strictly off-limits; evaluation runs single-shot after SHA-256 freeze across throughput, tail/GC pause, true child RSS delta, and trace ON overhead.
- **Host Isolation:** NEVER run `blood build`, `blood check`, or `blood test`. Only the coordinator runs sequential local builds and Open-pack stabilization (capped at 2 compile/parity rounds + 1 symmetric Open profiling pass).
- **Capability Isolation:** `pkg_l2_buffer` stays strictly `caps: []` with zero `std.sys`, `std.perf`, `std.os.Libc`, `extern`, `ffi`, or `dbg(`.
