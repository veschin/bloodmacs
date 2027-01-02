# Competing Architect Brief — `Coding_Mule` (`L1`, Charter B: `worst_case_and_zero_alloc`)

## 1. Mission & Assigned Workspace
- **Module:** `Coding_Mule` (`L1`, `target_pkg = pkg_l1_coding`, `caps: []` (strictly pure Blood, zero FFI), `speed_class` = `class_a_micro` (`<= 1.00x` vs live GNU Emacs 32.0.50 `.eln`, target `<= 0.80x`)).
- **Your Disjoint Workspace:** `rnd/isotope_bakeoff/modules/Coding_Mule/cand_b_low_pause_zero_alloc/`
- **Frozen Files (DO NOT MODIFY — SHA-256 locked by Judge):**
  - `workspace.blood`
  - `pkg_l0_core/*` (immutable frozen L0 winner)
  - `pkg_l1_coding/package.blood` (`caps: []`)
  - `app/package.blood`, `app/main.blood`
- **Your Deliverables (strictly inside your workspace):**
  1. `DESIGN_PASSPORT.md`: concise English design record covering primary research findings, adversarial critique, >=3 design refinement passes, internal data structures/layouts, boundary/error invariants, memory/pause bounds, and Blood 0.0.22 zero-clone proof.
  2. Complete, zero-stub Blood 0.0.22 domain code in `pkg_l1_coding/*.blood` (excluding `package.blood`) implementing `CodingEngine` per `pkg_l1_coding/API_CONTRACT.txt`.
  3. Optional read-only `seam_revision_proposal.yaml` (zero scoring credit) if any lower-layer or W1 glue seam constrained a superior design.

## 2. Orthogonal Optimization Charter — Charter B: `worst_case_and_zero_alloc`
- **Primary Optimization Lens:** Minimize tail latency, worst-case pause spikes, peak RSS delta, and per-operation heap/FFI churn via bounded scratch buffers, deterministic pre-sized structures, and allocation-free hot loops.
- **Freedom of Architecture:** Zero internal data structures or algorithms are prescribed. Design purely from first principles, GNU Emacs 32.0.50 primary C semantics, and measured workload physics.

## 3. Primary Sources & Open Inputs (Byte-Identical Across All Competitors)
- **Open Executable Packs (`BOP1` v2 + corpora):** `e2e_fixtures/open/module_packs/Coding_Mule/` (`open_01`, `open_02`, `open_03`).
- **Exact Frozen Driver & Public API Contract:**
  - `rnd/isotope_bakeoff/modules/Coding_Mule/cand_b_low_pause_zero_alloc/app/main.blood`
  - `rnd/isotope_bakeoff/modules/Coding_Mule/cand_b_low_pause_zero_alloc/pkg_l1_coding/API_CONTRACT.txt`
  - `rnd/isotope_bakeoff/modules/Coding_Mule/cand_b_low_pause_zero_alloc/pkg_l0_core/API_CONTRACT.txt`
  - `docs/arch/isotope/w2_m02_coding_mule_spec.yaml`
- **Primary GNU Emacs 32.0.50 C Sources (read-only):** `emacs/src/coding.c`, `emacs/src/charset.c`, `emacs/src/chartab.c`, `emacs/src/character.c`, `emacs/src/casefiddle.c`, `emacs/src/fns.c` (base64).
- **Primary Blood 0.0.22 Reference:** `/home/veschin/.agents/skills/blood-lang/SKILL.md` (and sibling `references/`), plus read-only `blood map --sig 'std.*'` and `blood guide ...`. External SOTA literature search is permitted during Stage 2 research.

## 4. Measured Workload Physics & Target Domain Reality
- Heavy mixed ASCII + UTF-8 (Latin-1, Cyrillic, Greek, CJK, Emoji) + raw non-UTF-8 `0x80..0xFF` (`BYTE8` `0x3FFF80..0x3FFFFF`) transcoding across 6 coding systems (`utf-8-unix`, `utf-8-dos` CRLF/LF, `raw-text-unix`, `iso-latin-1-unix`, `utf-16le-unix`, `utf-16be-unix`).
- Dense hierarchical `char-table` lookups with 3-level parent inheritance (`ct2 -> ct1 -> ct0`) and dynamic range mutations over `0..0x3FFFFF`.
- High-frequency Unicode `upcase`/`downcase`, RFC 4648 Base64 encode (nowrap + 76-col wrap) & decode, `string-as-unibyte`/`string-as-multibyte`, and real raw-byte roundtrips with frozen `pkg_l0_core.CoreHeap`.

## 5. Exact Observable GNU Emacs 32.0.50 Invariants (Must Match Bit-For-Bit)
1. **Lossless Raw Bytes `0x80..0xFF` (`BYTE8`):** Invalid UTF-8 bytes under `utf-8-*` and all `0x80..0xFF` bytes under `raw-text-unix` decode to Emacs raw characters `0x3FFF80..0x3FFFFF` (2-byte MULE UTF-8 `0xC0 | ((b>>6)&1), 0x80 | (b&0x3F)`) and encode back verbatim — NEVER substitute U+FFFD.
2. **Exact Coding Systems (`0..5`):** `0=utf-8-unix`, `1=utf-8-dos` (CRLF<->LF), `2=raw-text-unix`, `3=iso-latin-1-unix`, `4=utf-16le-unix`, `5=utf-16be-unix` (surrogate pairs supported, no BOM).
3. **Hierarchical `char-table`:** `default_val == 0xFFFFFFFF` means `nil` (falls through to `parent_ct` chain); `lo_cp == 0xFFFFFFFF` sets default `t`; inclusive range `lo_cp..=hi_cp` overrides single/range entries; lookup returns `0` if unresolved.
4. **Unicode Casefold & Base64:** Exact Emacs 32 `upcase`/`downcase` on ASCII, Latin-1 (`U+00C0..U+00FF`), Cyrillic (`U+0400..U+045F` incl. `U+0401`/`U+0451`), and Greek (`U+0391..U+03C9`); RFC 4648 Base64 nowrap (mode 0), 76-char LF wrap (mode 1), and whitespace-skipping decode (mode 2).
5. **2-Phase Error Recovery:** `neg_fault` sets `ERR_CODING_SYSTEM (10)` on kinds 0/1, `ERR_INVALID_BASE64 (11)` on kind 2, `ERR_WRONG_TYPE (1)` on kind 3 while leaving all slots/char-tables uncorrupted.
6. **Zero-Cost Tracing:** Every `sink: T` method emits real `sink.emit_hot(1u16, op_id, payload)` (or `emit_boundary`) with distinct `op_id`s (`edge_popcount >= 4`, OFF `<= 1.0%`, ON `< 15.0%`).

## 6. Hard Governance, Clean-Room & Host Discipline
- **Clean-Room Ban:** NEVER access legacy v1 sources (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `libs/`, `abi/`, `os/`, `editor/`, `ui/`, `text/`), `docs/contracts/elisp-runtime.md`, `rnd/isotope_bakeoff/modules/calibration/`, or sibling candidates.
- **Zero Holdout Access:** Hidden Holdout and Metamorphic packs are strictly off-limits; evaluation runs single-shot after SHA-256 freeze across throughput, tail/GC pause, true child RSS delta, and trace ON overhead.
- **Host Isolation:** NEVER run `blood build`, `blood check`, or `blood test`. Only the coordinator runs sequential local builds and Open-pack stabilization (capped at 2 compile/parity rounds + 1 symmetric Open profiling pass).
- **Capability Isolation:** `pkg_l1_coding` stays strictly `caps: []` with zero `std.sys`, `std.perf`, `std.os.Libc`, `extern`, `ffi`, or `dbg(`.
