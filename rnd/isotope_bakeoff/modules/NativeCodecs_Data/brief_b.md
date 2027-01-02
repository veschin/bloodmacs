# Competing Architect Brief — `NativeCodecs_Data` (`L6`, Charter B: `worst_case_and_zero_alloc`)

## 1. Mission & Assigned Workspace
- **Module:** `NativeCodecs_Data` (`L6`, `target_pkg = pkg_l6_codecs`, `caps: [.Fs]`, `allow_ffi: true` (pure Blood and/or C-FFI mix permitted), `speed_class` = `class_b_ffi` (`<= 1.05x` vs live GNU Emacs 32.0.50 `.elc`, target `<= 0.80x`)).
- **Your Disjoint Workspace:** `rnd/isotope_bakeoff/modules/NativeCodecs_Data/cand_b_low_pause_zero_alloc/`
- **Frozen Files (DO NOT MODIFY — SHA-256 locked by Judge):**
  - `workspace.blood`
  - `pkg_l0_core/*` (immutable frozen L0 winner)
  - `app/package.blood`, `app/main.blood`
- **Your Deliverables (strictly inside your workspace):**
  1. `DESIGN_PASSPORT.md`: concise English design record covering primary research findings, adversarial critique, >=3 design refinement passes, internal data structures/layouts, boundary/error invariants, memory/pause bounds, and Blood 0.0.22 zero-clone proof.
  2. Complete, zero-stub Blood 0.0.22 (plus optional `*.c`/`*.h` + customized `ffi: Ffi { ... }` in `pkg_l6_codecs/package.blood` keeping `caps: [.Fs]`) implementing `CodecFfi` bundle and `CodecEngine` per `pkg_l6_codecs/API_CONTRACT.txt`.
  3. Optional read-only `seam_revision_proposal.yaml` (zero scoring credit) if any lower-layer or W1 glue seam constrained a superior design.

## 2. Orthogonal Optimization Charter — Charter B: `worst_case_and_zero_alloc`
- **Primary Optimization Lens:** Minimize tail latency, worst-case pause spikes, peak RSS delta, and per-operation heap/FFI churn via bounded scratch buffers, deterministic pre-sized structures, and allocation-free hot loops.
- **Freedom of Architecture:** Zero internal data structures or algorithms are prescribed. Design purely from first principles, GNU Emacs 32.0.50 primary C semantics, and measured workload physics.

## 3. Primary Sources & Open Inputs (Byte-Identical Across All Competitors)
- **Open Executable Packs (`BOP1` v2 + corpora):** `e2e_fixtures/open/module_packs/NativeCodecs_Data/` (`open_01`, `open_02`, `open_03`).
- **Exact Frozen Driver & Public API Contract:**
  - `rnd/isotope_bakeoff/modules/NativeCodecs_Data/cand_b_low_pause_zero_alloc/app/main.blood`
  - `rnd/isotope_bakeoff/modules/NativeCodecs_Data/cand_b_low_pause_zero_alloc/pkg_l6_codecs/API_CONTRACT.txt`
  - `rnd/isotope_bakeoff/modules/NativeCodecs_Data/cand_b_low_pause_zero_alloc/pkg_l0_core/API_CONTRACT.txt`
  - `docs/arch/isotope/w2_m13_nativecodecs_data_spec.yaml`
- **Primary GNU Emacs 32.0.50 C Sources (read-only):** `emacs/src/json.c`, `emacs/src/decompress.c`, `emacs/src/sqlite.c`, `emacs/src/xml.c`, `emacs/src/gnutls.c`, `emacs/src/treesit.c`.
- **Primary Blood 0.0.22 Reference:** `/home/veschin/.agents/skills/blood-lang/SKILL.md` (and sibling `references/`), plus read-only `blood map --sig 'std.*'` and `blood guide ...`. External SOTA literature search is permitted during Stage 2 research.

## 4. Measured Workload Physics & Target Domain Reality
- Six authentic Emacs 32 native data codec families exercised continuously: JSON parse/canonical serialize into frozen `pkg_l0_core.CoreHeap`, RFC 1950 Zlib decompression, SQLite3 in-memory DDL + parameterized upsert + aggregate `SELECT`, LibXML2 DOM parsing with attributes & entities (`&amp;`), SHA-256 & SHA-512 digests, and Tree-Sitter C parsing.
- Host C libraries verified available: `zlib` (`libs: ["z"]`), `sqlite3` (`libs: ["sqlite3"]`), `libxml2` (`libs: ["xml2"]`, `c_flags: ["-I/usr/include/libxml2"]`), `gnutls` (`libs: ["gnutls"]`), `tree-sitter` (`libs: ["tree-sitter"]`, runtime C grammar `/usr/lib/libtree-sitter-c.so` symbol `tree_sitter_c` via `dlopen`).
- NOTE on Blood 0.0.22 FFI: `provide { ExternSvc }` only works at `main`, so export `pub bundle CodecFfi = { ... }` (provided once by frozen `app/main.blood`); pass `-I/usr/include/libxml2` via `c_flags` (absolute paths are refused in `include_dirs`).

## 5. Exact Observable GNU Emacs 32.0.50 Invariants (Must Match Bit-For-Bit)
1. **JSON + L0 CoreHeap Integration:** Parse real JSON objects (`id`, `name`, `vals`, `ok`) storing `name` into `heap` via `make_unibyte_string` + `root_set`, and perform canonical `{"id":...,"name":...,"vals":[1..N],"ok":true}` serialize + re-parse roundtrips.
2. **Real Codec Semantics (Zero Fakes):** Decompress arbitrary RFC 1950 zlib streams, run genuine SQLite3 DDL/upserts/queries across slots `0..3` without leaking handles on `destroy`, parse arbitrary XML documents counting `(root_tag_hash, elements, attrs, decoded_text_bytes)`, compute exact FIPS 180-4 SHA-256/SHA-512 digests, and parse C source with real `tree-sitter-c` counting `(child_count, named_child_count, first_named_child_type_hash)`.
3. **2-Phase Error Recovery:** `neg_fault` sets `ERR_JSON (20)` on malformed JSON, `ERR_SQLITE (21)` on invalid SQL against slot 0, `ERR_ZLIB (22)` on corrupt zlib bytes, `ERR_CRYPTO (23)` on unknown hash algorithm, leaving DB slot 0 and codecs fully usable.
4. **In-Process Execution (`execve == 1`):** NEVER spawn subprocesses (`sqlite3`, `python`, etc.); all work runs in-process.
5. **Zero-Cost Tracing:** Every `sink: T` method emits real `sink.emit_hot(6u16, op_id, payload)` (or `emit_boundary`) with distinct `op_id`s (`edge_popcount >= 4`, OFF `<= 1.0%`, ON `< 15.0%`).

## 6. Hard Governance, Clean-Room & Host Discipline
- **Clean-Room Ban:** NEVER access legacy v1 sources (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`, `libs/`, `abi/`, `os/`, `editor/`, `ui/`, `text/`), `docs/contracts/elisp-runtime.md`, `rnd/isotope_bakeoff/modules/calibration/`, or sibling candidates.
- **Zero Holdout Access:** Hidden Holdout and Metamorphic packs are strictly off-limits; evaluation runs single-shot after SHA-256 freeze across throughput, tail/GC pause, true child RSS delta, and trace ON overhead.
- **Host Isolation:** NEVER run `blood build`, `blood check`, or `blood test`. Only the coordinator runs sequential local builds and Open-pack stabilization (capped at 2 compile/parity rounds + 1 symmetric Open profiling pass).
- **Capability Isolation:** `pkg_l6_codecs/package.blood` MUST keep `caps: [.Fs]` (no `.Process`, `.Net`, `.Stdio`, `.Env`, etc.), zero `std.perf` or `dbg(`, and zero `.Git` or out-of-workspace `.Path` dependencies.
