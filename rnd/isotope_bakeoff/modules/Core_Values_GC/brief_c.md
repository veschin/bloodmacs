# Competing Architect Brief — `Core_Values_GC` (`L0`, Charter C: `alternative_paradigm`)

## 1. Mission & Assigned Workspace
- **Module:** `Core_Values_GC` (`L0`, `target_pkg = pkg_l0_core`, `caps: []`, `speed_class = class_a_micro`, `execution_contour = batch_pure`).
- **Your Disjoint Workspace:** `rnd/isotope_bakeoff/modules/Core_Values_GC/cand_c_alt_paradigm/`
- **Frozen Files (DO NOT MODIFY — SHA-256 locked by Judge):**
  - `workspace.blood`
  - `app/package.blood`, `app/main.blood`
  - `pkg_l0_core/package.blood`, `pkg_l0_core/glue_core.blood`
- **Your Deliverables (strictly inside your workspace):**
  1. `DESIGN_PASSPORT.md`: concise English design record covering primary research findings, adversarial critique, >=3 design refinement passes, opaque `Value` and `CoreHeap` layout, memory reclamation strategy, equality/hashing/symbol/bignum/float invariants, worst-case bounds, and Blood 0.0.22 zero-clone proof.
  2. Complete, zero-stub Blood 0.0.22 domain code in `pkg_l0_core/*.blood` (excluding `glue_core.blood` and `package.blood`) implementing the exact public API required by `app/main.blood` and documented in `pkg_l0_core/API_CONTRACT.txt`.
  3. Optional read-only `seam_revision_proposal.yaml` (zero scoring credit) if any W1 glue boundary restricted a superior `L0` design.

## 2. Orthogonal Optimization Charter — Charter C (`alternative_paradigm`)
- **Primary Optimization Lens:** Explore a genuinely non-traditional structural paradigm (for example: distinct value encoding, region/epoch/compacting memory layout, structure-of-arrays tables, compact inline small-object or flat-byte-arena storage, or unconventional collection/hashing mechanics) to empirically test whether a radical break from classic Emacs C internals outperforms traditional designs on modern hardware.
- **Freedom of Architecture:** Zero internal data structures or algorithms are prescribed. Design purely from first principles, GNU Emacs 32.0.50 primary C semantics, and measured workload physics.

## 3. Primary Sources & Open Inputs (Byte-Identical Across All Competitors)
- **Open Executable Packs (`BOP1` v2 + corpora):** `e2e_fixtures/open/module_packs/Core_Values_GC/` (`open_01`, `open_02`, `open_03` — real `xdisp.c` slices + raw `0x80..0xFF` bytes).
- **Exact Frozen Driver & Public API Contract:**
  - `rnd/isotope_bakeoff/modules/Core_Values_GC/cand_c_alt_paradigm/app/main.blood`
  - `rnd/isotope_bakeoff/modules/Core_Values_GC/cand_c_alt_paradigm/pkg_l0_core/glue_core.blood`
  - `rnd/isotope_bakeoff/modules/Core_Values_GC/cand_c_alt_paradigm/pkg_l0_core/API_CONTRACT.txt`
  - `docs/arch/isotope/w2_m01_core_values_gc_spec.yaml`
- **Primary GNU Emacs 32.0.50 C Sources (read-only):** `emacs/src/alloc.c`, `emacs/src/data.c`, `emacs/src/fns.c`, `emacs/src/bignum.c`, `emacs/src/floatfns.c`, `emacs/src/timefns.c`, `emacs/src/sort.c`.
- **Primary Blood 0.0.22 Reference:** `/home/veschin/.agents/skills/blood-lang/SKILL.md` (and sibling `references/`), plus read-only `blood map --sig 'std.*'` and `blood guide ...`. External SOTA literature search is permitted during Stage 2 research.

## 4. Measured Real-World Emacs 32 Workload Physics (From X-Ray Atlas)
- `68,045,360` conses (`2,399.6` cons/ms), ephemeral cons death rate `98.2%` median (`100.0%` p90).
- `17,507,763` strings (`843.97 MiB` total), weighted average length `48.2` bytes, raw unibyte `0x00` and `0x80..0xFF` bytes preserved verbatim (NEVER substitute U+FFFD).
- `54,762,284` vector slots, `570,474` symbols, `2,396,832` floats.
- `407` automatic GC runs accounting for `10.0%` of total wall-clock execution time.
- Downstream consumers (`L1..L6`) require clean opaque `Value` (`@derive(Copy)`) and `CoreHeap` APIs including `string_bytes_copy`, `root_set`/`root_get`, `gc_collect`, `intern_or_make_symbol`, and `last_err`/`clear_err`.

## 5. Exact Observable GNU Emacs 32.0.50 Invariants (Must Match Bit-For-Bit)
1. **62-bit Fixnum & Bignum Seam:** Signed fixnum range is strictly `[-2^61, 2^61 - 1]` (`MOST_NEGATIVE_FIXNUM..MOST_POSITIVE_FIXNUM`). Overflowing arithmetic (`+`, `-`, `*`, `/`, truncating division toward zero) seamlessly promotes to exact arbitrary-precision bignum; results falling back into fixnum range MUST demote back to fixnum so `eq` holds against an equal fixnum.
2. **Float Equality (`eql` & `equal`):** Verified live on GNU Emacs 32.0.50: `(eql 0.0 -0.0)` is `nil`, `(equal 0.0 -0.0)` is `nil`, `(eql NaN NaN)` is `t`, `(equal NaN NaN)` is `t`.
3. **Cyclic-Safe `equal` & Weak Hash Tables:** `equal` MUST terminate cleanly and return `t` on isomorphic cyclic cons/vector graphs. On `gc_collect`, interned symbols remain rooted while uninterned symbols (`make-symbol`), unrooted conses, strings, vectors, floats, bignums, and hash tables are reclaimed; `weak_key` tables MUST keep values alive if their key is live and delete entries whose key is unreachable; `weak_val` tables MUST keep keys alive if their value is live and delete entries whose value is unreachable (ephemeron fixpoint).
4. **Canonical `observe_val(v) -> u32`:** Must match `w2-l0-observe-val` in `w2_m01_core_values_gc_spec.yaml` bit-for-bit:
   - `nil -> 0`, `t -> 1`
   - `fixnum`: `h = mix32(FNV32_OFFSET, 2)`, `mix32(h, low32(i64))`, `mix32(h, high32(i64))`
   - `bignum`: `h = mix32(FNV32_OFFSET, 3)`, `mix32(h, neg_bit)`, `mix32(h, abs_bits[0..32])`, `mix32(h, abs_bits[32..64])`, `mix32(h, abs_bits[64..96])`
   - `float`: `h = mix32(FNV32_OFFSET, 4)`; if `NaN` -> `mix32(h, 0x7ff80000)`; else if `0.0` -> `mix32(h, signbit ? 0x80000000 : 0)`; else `mix32(h, low32(trunc(f * 1024.0)))`
   - `string`: `h = mix32(FNV32_OFFSET, 5)`, `mix32(h, len)`, mix first `min(len, 16)` bytes, if `len > 0` mix `bytes[len - 1]`
   - `vector`: `mix32(mix32(FNV32_OFFSET, 6), len)`
   - `cons`: `mix32(mix32(FNV32_OFFSET, 7), is_cons(car) ? 1 : 0)`
   - `symbol`: `h = mix32(FNV32_OFFSET, 8)`, `mix32(h, (len << 1) | interned_bit)`, `hash_bytes32(h, name_bytes)`
   - `hash-table`: `mix32(mix32(FNV32_OFFSET, 9), count)`
5. **2-Phase Error Signaling:** `car_or_cdr` on non-nil/non-cons -> `ERR_WRONG_TYPE`; `vec_get`/`vec_set` on non-vector -> `ERR_WRONG_TYPE`; `vec_get`/`vec_set` out of range -> `ERR_ARGS_OUT_OF_RANGE`; `int_arith` div by 0 -> `ERR_ARITH`. Error must leave heap and roots 100% uncorrupted.
6. **Zero-Cost Tracing:** Every `CoreHeap` method accepting `sink: T` must call `sink.emit_hot(0u16, op_id, payload)` (or `sink.emit_boundary` on `gc_collect`) with distinct `op_id`s so Judge-stripped OFF overhead `<= 1.0%`, ON overhead `< 15.0%`, `edge_popcount >= 4`, and `trace_events >= min_trace_events`.

## 6. Hard Governance, Clean-Room & Host Discipline
- **Clean-Room Ban:** NEVER access legacy v1 sources (`core/`, `cli/`, `bootstrap/`, `compiler/`, `vm/`), `docs/contracts/elisp-runtime.md`, `rnd/isotope_bakeoff/modules/calibration/`, or sibling candidates.
- **Zero Holdout Access:** Hidden Holdout and Metamorphic packs are strictly off-limits; evaluation runs single-shot after SHA-256 freeze across throughput, `max_gc_pause_ms`, RSS delta, and trace ON overhead.
- **Host Isolation:** NEVER run `blood build`, `blood check`, or `blood test`. Only the coordinator runs sequential local builds and Open-pack stabilization (capped at 2 compile/parity rounds + 1 symmetric Open profiling pass).
- **Pure Isolation:** `pkg_l0_core` stays strictly `caps: []` with zero `std.sys`, `std.perf`, `std.os.Libc`, `extern`, or `dbg(`.
