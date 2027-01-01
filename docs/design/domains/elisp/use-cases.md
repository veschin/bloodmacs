# Domain Design Specification: Emacs Lisp (`elisp`) Language Pack (`fLP` Pilot)

- **Vector:** `language-pack`
- **Technology:** `elisp`
- **Architecture Foundation:** [`docs/design/FLP_VISION.md`](../../FLP_VISION.md) (`fLSP`, `fREPL`, `fRefactor`, `fSynth`, `fFormat`)
- **Capability Specs:** [`base_language-pack.yaml`](base_language-pack.yaml) (`1.1`..`10.2`, `29` atomic capabilities extending `common/general_language-pack_base.yaml`) and [`qol_language-pack.yaml`](qol_language-pack.yaml) (`Q1.1`..`Q10.1`, `10` multi-role capabilities extending `common/general_language-pack_qol.yaml`)
- **Reference Contract:** [`docs/design/vectors/language-pack/CONTRACT.md`](../../vectors/language-pack/CONTRACT.md)

---

## Scope

First-class **Emacs Lisp (`elisp`)** empirical pilot built strictly on top of the five **`fLP` (Future Language Pack)** modules — **`fLSP`**, **`fREPL`** (*Fork & Eval*, *Persistent Mock World*, *Probe & Snapshot*), **`fRefactor`**, **`fSynth`**, and **`fFormat`** — so that every higher Bloodmacs platform layer (**Inspector**, **Mutator**, **Generator**, **Lens**, and **AI-Native Co-Author**) consumes Emacs Lisp strictly through the unified **SQL + Procedure Router** (`SELECT ... FROM flp.<table_or_view>` and `CALL {flsp|frepl|frefactor|fsynth|fformat}.<proc>(...)`).

All **8 empirically locked architectural laws from `H01..H16`** govern every capability in this bundle:
1. **Semi-transient green-red CST + edit-anchored string resync (`H01`)**: fast cold native scanner for closed files (`1,679` `.el`, `2.03M` LOC, `114 ms` / `15.1 MiB`), lossless CSTs only for open files with edit-anchored multi-line docstring quote-parity resync.
2. **100% curated C-primitive effect table + scope localizers + L2/L3 fusion (`H02`)**: all `1,516` Emacs C-subrs plus `let`/`save-excursion`/`save-match-data`/`with-temp-buffer` localizers; never fakes purity on `unknown_dynamic`.
3. **4-stage macro `Shape Summary + widening` + Tier-2 byte-compile gate (`H03`, `H04`, `H16`)**: `0` exec and `0` hangs on untrusted repos, Racket-style `'origin` tracking at L2, and mandatory Tier-2 `byte-compile` gating on `fRefactor` renames and `lexical-binding: t` codemods.
4. **Static teleports + `CauseId` causal stitching + SLY stickers (`H05`, `H11`)**: static `add-hook`/`advice-add`/`autoload`/`keymap` discovery paired with zero-GC-retention integer `CauseId` + Span-Link stitching (closing `96.7%` L1 `funcall` opacity), `DROPPED_UNINVOKED` silent-swallow detection, and non-intrusive virtual Lens AST stickers.
5. **Direct zero-VM `.elc` L1 parsing + three-way drift (`H06`)**: parses `.elc` v31 (`1,646/1,646` in `29 ms`) with zero Lisp VM startup and audits `.el` vs `.elc`/`.eln` vs live `obarray`.
6. **Weighted Hypergraph Pareto Solver + bounded `flp.closure` (`H07`, `H08`)**: `Leiden` + `λ-1` shared-`defvar` hyperedges + Bunch hub stripping + Git co-change, UI-blocking `PERT/CPM` / `N+1` hazards, and sink/domain-seeded bounded `flp.closure` with dirty-SCC patching and `file_id` incremental invalidation (`138 µs`).
7. **OS COW `fork()` + fail-closed 6-archetype auto-mocks + VM-native `64 KiB` edge bitmap (`H09`, `H10`, `H12`, `H13`)**: COW `fork()` primary (`0.185 ms` p50) + undo-journal fast path (`3.8–12.9 µs` p95), fail-closed VM/capability boundary (banning partial `cl-letf`, disabling native-comp subr trampolines, `escalate_to_record_replay`), `EXPLAIN` dump sizing + live `Auto-Degrade` (`Raw -> Delta -> O(1)`), cyclic `#1=(a . #1#)` guard, and `Behavior IR` + `Compare(A, B)` + choice-stream shrinking + concolic/L3 trace seeds.
8. **Stratified `Algorithm L` + mandatory 3-stage invariant loop + `@hole` TDD + SQL `Live Pins` (`H14`, `H15`)**: `O(1)` RAM reservoir preserving rare `0.01%` errors, banning raw Daikon (`35.7%` P -> `98.4%` P via `Daikon + L1 Filter + Live Falsification`), Unsat Guard, branch-guided buffer-invariant `@hole` ERT TDD (`match-data`/`point`), and SQL `Live Pins`.

## Non-Goals

- Visual editor chrome, color themes, or keybinding distributions (UI shell layer).
- Direct SQLite, PostgreSQL, HTTP, or `auth-source` vault connections inside the Elisp Language Pack (all cross-domain joins flow exclusively through Supervisor `flp.*` SQL).
- Running arbitrary user macros, `eval-when-compile`, `#.`, or `.dir-locals.el` on untrusted repositories (`INV-01`).
- Using raw Daikon without L1 filtering and live falsification (`H14`), partial `cl-letf` mocking in place of fail-closed VM containment (`H10`), or Elisp bytecode instrumentation in place of the VM-native `64 KiB` edge bitmap (`H12`).
- Bypassing `fLP` with ad-hoc editor plugins or direct Inspector-to-Inspector coupling (`INV-08`).

## Actors

- **Developer:** authors and maintains Emacs Lisp packages and core libraries; relies on `fLSP` X-Ray/effects/teleports, `fFormat` semi-transient CST and SLY stickers, `fRefactor` Tier-2-gated renames and `lexical-binding: t` codemods, `fREPL` COW-forked playgrounds, and `fSynth` `@hole` ERT TDD.
- **Data Analyst / Power-User Analyst:** profiles `100,000+`-entry live alists, hash-tables, and `obarray` symbol tables in `O(window)` using `fSynth` stratified `Algorithm L` sketches (`table`/`analytics`/`pie` Lenses) and compiles declarative Supervisor pipelines into lexical `seq`/`cl-loop` Elisp.
- **Architect / Package Maintainer:** executes `fLSP` Weighted Hypergraph Pareto modularization (`Leiden` + `λ-1` + Bunch hubs + Git co-change), UI-blocking `PERT/CPM` / `N+1` audits, `:override` `advice-add` collision audits, and continuous SQL `Live Pins`.
- **SRE / Daemon Operator:** attaches read-only over `elisp-live-attach-tls` via `fREPL` with verified VCS commit/`.elc` SHA-256 identity, `EXPLAIN`-budgeted `Auto-Degrade` VM-native `64 KiB` edge-bitmap flamegraphs, `CauseId` stitched chains (`DROPPED_UNINVOKED`), and auto-TTL redacted tracepoints.
- **AI-Agent Co-Author:** sits strictly above `fLP` querying read-only `SELECT ... FROM flp.*` tables joined with sibling domains without visual Lenses, then invokes typed `CALL frefactor.*`, `CALL frepl.*`, `CALL fsynth.*`, and `CALL fformat.*` procedures.

---

## Contract Mapping

Every capability slot and invariant from `docs/design/vectors/language-pack/CONTRACT.md` maps onto `fLP` modules below:

| Contract ID | Status | `fLP` Module & Emacs Lisp Mapping |
|---|---|---|
| `CAP-01` | Supported | **`fLSP` / `fFormat` (`L1`):** fail-closed manifest discovery (`Eask`, `Cask`, `*-pkg.el`, `straight.el`/`elpaca`, `init.el`, core trees), active Emacs version / `load-path` profile isolation, and cold native scanner paired with semi-transient green-red CST + edit-anchored docstring string resync (`base#1.1..1.3`, `H01`, `H03`, `H06`). |
| `CAP-02` | Supported | **`fLSP` (`L1->L2`):** unified 9-category `flp.*` catalog with `file_id` `< 1 ms` stale invalidation, direct zero-VM `.elc` v31 parsing, sink/domain-seeded bounded `flp.closure` + dirty-SCC patching, static teleport discovery (`add-hook`, `advice-add`, `autoload`, `keymap`) flagging opaque `funcall`, and Weighted Hypergraph Pareto Solver (`base#2.1..2.4`, `qol#Q1.1`, `qol#Q4.1`, `H05`, `H06`, `H07`, `H08`). |
| `CAP-03` | Supported | **`fLSP` (`L1->L3`):** 4-stage macro `Shape Summary + widening` (`0` exec, `0` hangs), 100% curated `1,516` C-subr effect lattice + scope localizers + L2/L3 fusion, lazy trusted macroexpand with Racket-style `'origin` provenance, read-only `.elc` LAP disassembly, and scoping/`:override` advice hazard audit (`base#3.1..3.3`, `qol#Q10.1`, `H02`, `H03`, `H04`, `H16`). |
| `CAP-04` | Supported | **`fLSP` (`L1->L3`):** typed cross-domain hints (`flp.integrations`, `flp.storage_lifecycle`, `flp.configs`, `flp.observability`, silent `ignore-errors` holes) plus bottom-up library unwinding (`tramp`, `sqlite`, `call-process`) and UI-blocking `PERT/CPM` / `N+1` modeling for Supervisor SQL joins (`base#4.1`, `base#4.2`, `qol#Q2.1`, `H05`, `H07`). |
| `CAP-05` | Supported | **`fRefactor` / `fFormat` (`L1->L2`):** Tier-2 byte-compile-gated 6-surface symbol/prefix renames merging dirty `ram://` forks with redacted diffs and SQL literal guards, dark-matter `safe_delete` blockers, legacy `lexical-binding: t` codemod (handling compact `lexical-binding:t`), atomic rollback, `(declare (indent ...))` range formatting, and scoped `FIM` (`base#5.1..5.4`, `H01`, `H04`, `H16`). |
| `CAP-06` | Supported | **`fREPL` / `fLSP` (`L1->L2`):** OS COW `fork()` primary + in-VM undo-journal fast path, fail-closed VM/capability containment with 6 persistent auto-mock archetypes (banning partial `cl-letf`, disabling native-comp subr trampolines, `escalate_to_record_replay`), `O(window)` cyclic `#1=(a . #1#)` live inspection, isolated `ert`/`buttercup` execution, and 3-way `.el`/`.elc`/live-`obarray` drift audit (`base#6.1..6.4`, `qol#Q3.1`, `H06`, `H09`, `H10`, `H12`). |
| `CAP-07` | Supported | **`fREPL` (`L2->L3`):** ephemeral COW/undo-journal RAM playground bound to project `load-path`, fail-closed mocks, and Supervisor `$var` samples (`0` disk writes, `0` live `obarray` mutation), plus speculative multi-variant A/B fork comparison (`ert` + single-unit `benchmark-run` + `Compare(A, B)`) (`base#7.1`, `qol#Q5.1`, `H09`, `H10`, `H13`). |
| `CAP-08` | Supported | **`fREPL` / `fFormat` (`L2->L3`):** TLS live daemon attach with commit/`.elc` SHA-256 verification, pre-flight `EXPLAIN` dump sizing + live `Auto-Degrade` (`Raw -> Delta -> O(1)`), VM-native `64 KiB` edge-bitmap flamegraphs, zero-GC-retention `CauseId` + Span-Link causal stitching (`DROPPED_UNINVOKED`), auto-TTL redacted tracepoints, SLY-style non-intrusive virtual Lens stickers, and `Behavior IR` `Compare(A, B)` with choice-stream shrinking + concolic/L3 seeds (`base#8.1..8.4`, `qol#Q6.1`, `H11`, `H12`, `H13`). |
| `CAP-09` | Supported | **`fSynth` (`L1->L3`):** stratified Vitter `Algorithm L` reservoir feeding mandatory 3-stage `Daikon + L1 Filter + Live Falsification` (raw Daikon banned) with Unsat Guard, branch-guided buffer-state + `cl-defstruct`/`defcustom`/`pcase` boundary fixtures, `@hole` `ert` TDD with `match-data`/`point` guards, and declarative pipeline-to-Elisp (`seq`/`cl-loop`) compilation (`base#9.1`, `base#9.2`, `qol#Q7.1`, `qol#Q8.1`, `H14`, `H15`). |
| `CAP-10` | Supported | **`fLSP` / `fSynth` (`L1->L3`):** unified read-only `SELECT flp.*` SQL catalog + `CALL {flsp|frepl|frefactor|fsynth|fformat}.*` router, `O(window)` live collection analytics with `Algorithm L` sketches, and debounced SQL `Live Pins` with automatic stale-run cancellation (`base#10.1`, `base#10.2`, `qol#Q9.1`, `H08`, `H14`, `H15`). |

### Invariant & Resource Floor Alignment

- `INV-01`: enforced by `fLSP` L1 static discovery & 4-stage macro `Shape Summary + widening` (`0` top-level eval, `0` `eval-when-compile`, `0` `#.`, `0` macro exec, `0` `.dir-locals.el` eval until trust elevation).
- `INV-02`: enforced across `flp.*` via `(level, confidence, freshness, origin_id)` tags, explicit `unresolved_dynamic` records (`96.7%` `funcall` opacity, `unknown_dynamic` effects, widened macros, broken RAM forks), and `unresolved_count` meta fields.
- `INV-03`: enforced by `fREPL` `O(window)` bounded inspection with cyclic `#1=(a . #1#)` `print-circle` guards and `0 ms` UI blocking.
- `INV-04`: enforced by `fRefactor` Tier-2 `byte-compile` gate, `0`-byte `dry_run`, optimistic SHA-256 verification, dirty `ram://` fork merging, `cross_schema_migration_required` SQL literal guards, dark-matter `safe_delete` blockers, and atomic chained rollback.
- `INV-05`: enforced by `fREPL` binary/commit/`.elc` SHA-256 match verification, `prod_strict_ro` block on blocking `edebug`/`eval`/`fset`/STW GC dumps, `EXPLAIN` + `Auto-Degrade` dump caps (`<= 16 MiB`), `<= 65536`-byte / `max_hits` / `auto_ttl <= 60 s` tracepoints, and fail-closed VM/capability containment with disabled native-comp subr trampolines.
- `INV-06`: enforced via typed `redacted_secret` sentinels carrying full 64-char hex SHA-256 digests across `auth-source`, `process-environment`, `init.el`/`custom.el`, tracepoints, and `fRefactor` diff previews, plus complete exclusion of redacted secret value spans from `find_refs` and token search.
- `INV-07`: enforced by `fREPL` COW `fork()` + undo-journal playgrounds and A/B comparisons leaving `0` repository files modified/untracked and `0` live `obarray`/`load-history` mutations.
- `INV-08`: enforced via mandatory `[json, yaml]` lenses, schema-valid `meta.lens_bindings` (single-unit purity on every chart/flamegraph), and unified `fLP` SQL/Procedure routing with zero direct sibling Inspector coupling.
- **Resource Floor:** cold native scan `114 ms` / `15.1 MiB` (`1,679` `.el`, `2.03M` LOC), direct `.elc` scan `29 ms`, `file_id` incremental patch `138 µs` (`29.36 MiB` Peak RSS `<= 128 MiB`), COW `fork()` `0.185 ms` p50, undo journal `3.8–12.9 µs` p95, mock rollback `0.19 µs` avg, `64 KiB` VM-native edge bitmap, `12.1 KiB` active `Algorithm L` reservoir (`< 256 KiB`), and `16 MiB` `.el.gz` decompression-bomb cap.

---

## Use Cases

### UC-01: Untrusted Discovery, Semi-Transient CST, Zero-VM `.elc`, Macro Shape Summary, Effect Lattice & Bounded `flp.closure`
- **Actor:** Developer / Architect / AI-Agent Co-Author
- **Trigger:** User or AI opens an Emacs Lisp repository containing `Eask`/`Cask`/`*-pkg.el`, `.dir-locals.el`, `.el`/`.elc` files, multi-line docstrings, `defmacro`, `eval-when-compile`, `#.`, `advice-add`, and large recursive call SCCs (`base#1.1..4.2`, `qol#Q1.1`, `qol#Q4.1`, `qol#Q10.1`).
- **Preconditions:** Target repository exists on disk; workspace may be untrusted and may include unsaved `ram://` forks, unclosed docstrings, or opaque `funcall` sites.
- **Observable Outcome:** Untrusted open executes `0` top-level forms, `0` `eval-when-compile`, `0` `#.`, `0` macro expansions, and `0` `.dir-locals.el` forms; closed files use the cold native scanner (`114 ms` / `15.1 MiB`) while open files use semi-transient green-red CSTs with edit-anchored string resync; `.elc` v31 files parse with `0` VM startup (`29 ms`); 4-stage `Shape Summary + widening` classifies macros with `0` hangs; curated `1,516` C-subr effects keep `unknown_dynamic` honest; bounded `flp.closure` patches dirty SCCs incrementally; and `fLSP` emits static teleports, library unwind (`tramp`/`sqlite`/`call-process`), `PERT/CPM` / `N+1` hazards, and Weighted Hypergraph Pareto partitions.
- **Failure & Recovery:** Truncated `.elc` artifacts emit `bytecode_decode_error` without aborting sibling files; unclosed multi-line docstrings trigger edit-anchored string resync with `0` quote-parity inversion across untouched lines; infinite `(while t ...)` `defmacro` loops widen cleanly in `< 1 ms`.
- **Definition of Done:**
  - [ ] Untrusted open executes `0` top-level forms, `0` `eval-when-compile`, `0` `#.` reader-evals, `0` macro expansions, and `0` `.dir-locals.el` evaluations, and neutralizes infinite `defmacro` loops via `Shape Summary + widening`.
  - [ ] `fLSP` publishes all 9 canonical `flp.*` fact categories (`flp.units`, `flp.symbols`, `flp.edges`, `flp.closure`, `flp.deps`, `flp.processes`, `flp.effects`, `flp.integrations`, `flp.configs`, `flp.observability`, `flp.evolution`) within `<= 128 MiB` RSS with `< 1 ms` `file_id` incremental patch and `0` unbounded closure blowups on `1,408`-node SCCs.
  - [ ] Closed files do not retain lossless CSTs in RAM, open files recover multi-line docstring edits via edit-anchored string resync, `.elc` files parse with `0` VM boot, and `unknown_dynamic` effects or opaque `funcall` sites never report fake purity or `unresolved_count: 0`.

### UC-02: COW `fork()` / Undo-Journal `fREPL`, Fail-Closed 6-Archetype Auto-Mocks, `O(window)` Cyclic Inspection & 3-Way Drift
- **Actor:** Developer / Data Analyst / SRE
- **Trigger:** User inspects a `100,000`-entry live alist or cyclic `#1=(a . #1#)` cons cell, runs `ert`/`buttercup` tests under fail-closed auto-mocks, absorbs destructive `fset`/infinite-loop experiments, or audits `.el` vs `.elc`/`.eln` vs live `obarray` drift (`base#6.1..6.4`, `qol#Q3.1`, `qol#Q9.1`).
- **Preconditions:** Trusted `local/dev` workspace wired through `fREPL` and `fLSP`.
- **Observable Outcome:** Routine evals roll back via in-VM undo journal (`3.8–12.9 µs` p95) and crash/infinite-loop runs isolate via OS COW `fork()` (`0.185 ms` p50) with `0` drift; fail-closed VM/capability containment blocks ALL OS/FS/Net/Proc/SQLite primitives by default across 6 persistent mock archetypes (disabling native-comp subr trampolines, emitting `escalate_to_record_replay` when fidelity breaks); live inspection halts at `sample_size = 50` (`unrealized_tail: true`, `cycle_detected: true`, `ui_blocking_ms: 0`); and 3-way drift reports stale `.elc`, deleted `defun`s, and orphaned `advice-add` with explicit Mutator/fREPL handles.
- **Failure & Recovery:** Oversized `10 MiB` single-line `*Messages*`, `2 GiB` `.el.gz` zip-bombs, or abrupt daemon socket EOF emit explicit error codes (`stream_line_truncated_64k`, `archive_expansion_limit_exceeded`, `daemon_socket_eof`) while keeping cached Supervisor RAM snapshots intact.
- **Definition of Done:**
  - [ ] OS COW `fork()` and in-VM undo journal roll back destructive `fset`/`setq`/`advice-add`/infinite-loop runs with `0` live `obarray` drift and `0` disk bytes written.
  - [ ] Fail-closed auto-mocks block `100%` of unmocked OS/FS/Net/Proc/SQLite primitives (including native-comp subr trampolines), emit `0` leaked subprocesses or disk writes, and raise `escalate_to_record_replay` when substitute fidelity is exceeded.
  - [ ] Inspecting `100,000`-entry alists stops at `sample_size = 50` in `O(window)` memory, cyclic `#1=(a . #1#)` terminates at `max_depth = 4` (`cycle_detected: true`), and 3-way drift executes `0` silent live mutations.

### UC-03: Tier-2 Byte-Compile-Gated `fRefactor`, Dark-Matter `safe_delete`, Legacy `lexical-binding: t` Codemod & `fFormat` Scoped FIM
- **Actor:** Developer / AI-Agent Co-Author
- **Trigger:** User or AI renames a symbol across 6 Elisp surfaces, attempts `safe_delete`, migrates legacy pre-lexical files to `lexical-binding: t`, formats ranges honoring `(declare (indent ...))`, or submits scoped `FIM` edits (`base#5.1..5.4`, `qol#Q10.1`).
- **Preconditions:** `fLSP` L1 index is loaded; affected `.el` files may contain dirty `ram://` forks, compact `lexical-binding:t` headers, adjacent secrets in `init.el`/`custom.el`, or mapped SQLite columns.
- **Observable Outcome:** Every rename and `lexical-binding: t` codemod passes through the mandatory **Tier-2 `byte-compile` gate** (`H04`, `H16`) with dirty `ram://` fork merging, `0` disk bytes on `dry_run`, redacted diff hunks (`0` plaintext secrets), `cross_schema_migration_required` SQL literal guards, and `compensatable` rollback; `safe_delete` hard-blocks on dark-matter `funcall`/`intern`/`advice-add` returning actionable `blocking_items` URIs; `fFormat` validates balanced S-exprs, `(declare (indent ...))`, `checkdoc`, and `package-lint` inside the RAM fork.
- **Failure & Recovery:** External disk modifications trigger `optimistic_hash_conflict` with `0` disk bytes written and intact RAM fork; partial failure at file #7/10 rolls back all prior edits atomically byte-exact; invalid `FIM` bodies fail inside the RAM fork without modifying disk.
- **Definition of Done:**
  - [ ] Every `fRefactor` rename and `lexical-binding: t` codemod passes Tier-2 `byte-compile` (`0` errors, `0` unused-lexical warnings, `100%` comments preserved) before disk commit and records a `compensatable` rollback step.
  - [ ] `safe_delete` returns `unresolved_references_block_safe_delete` with actionable `blocking_items` URIs and `0` disk bytes written whenever dark-matter dynamic references exist.
  - [ ] `dry_run` diff previews redact adjacent secrets with 64-char hex SHA-256 sentinels (`0` plaintext bytes), emit `cross_schema_migration_required` for raw SQL literals, and abort with `optimistic_hash_conflict` on concurrent edits.

### UC-04: Ephemeral RAM Playground & Speculative A/B Fork Verification (`fREPL`)
- **Actor:** Developer / Data Analyst / AI-Agent Co-Author
- **Trigger:** User or AI evaluates PoC expressions against project `load-path` and Supervisor `$var` datasets or compares `fork:variant-a` vs `fork:variant-b` across `ert`, single-unit `benchmark-run`, and `Compare(A, B)` (`base#7.1`, `qol#Q5.1`).
- **Preconditions:** Trusted `local/dev` workspace with active `fREPL` COW/undo-journal forks and fail-closed auto-mocks.
- **Observable Outcome:** Ephemeral playground writes `0` bytes to disk, leaves `git_dirty: false`, `live_obarray_mutated: false`, and `live_load_history_mutated: false` (supporting `discard` or `promote_to_ert_deftest`/`promote_to_defun`); speculative A/B comparison isolates failing Variant A from passing Variant B with single-unit latency series (`unit_purity: "us"`) and `Behavior IR` divergence counts.
- **Failure & Recovery:** Runaway `(while t ...)` loops abort on timeout with `eval_interrupted_timeout`, leaving `0` modified/untracked files and `0` live `obarray` mutations.
- **Definition of Done:**
  - [ ] Ephemeral playground runs over project `load-path`, Supervisor `$var` bindings, and fail-closed mocks with `disk_bytes_written: 0`, `git_dirty: false`, `live_obarray_mutated: false`, and `live_load_history_mutated: false`.
  - [ ] Speculative A/B comparison isolates `2+` parallel RAM forks across `ert`, single-unit `benchmark-run` (`unit_purity: "us"`), and `Behavior IR` with `0` cross-variant contamination.
  - [ ] Interrupting a `(while t ...)` playground expression terminates via timeout leaving `0` repository files modified and `0` live `obarray` symbols altered.

### UC-05: Live Daemon X-Ray (`EXPLAIN` + `Auto-Degrade`, `64 KiB` VM Bitmap, `CauseId`, Stickers & `Compare(A, B)`)
- **Actor:** SRE / Daemon Operator / Developer
- **Trigger:** Operator attaches over `elisp-live-attach-tls` to diagnose UI stalls, broken dynamic stacks, silently-swallowed `:around` advice, or behavioral divergences (`base#8.1..8.4`, `qol#Q6.1`).
- **Preconditions:** Isolated TLS channel and credentials exist; target daemon reports commit and `.elc` SHA-256 identity.
- **Observable Outcome:** Attach verifies commit/`.elc` SHA-256 match (opening matching commit or read-only `.elc` LAP disassembly on mismatch); pre-flight `EXPLAIN` sizing + live `Auto-Degrade` (`Raw -> Delta -> O(1)`) caps dumps (`<= 16 MiB`, `100%` error capture) over a VM-native `64 KiB` edge bitmap (never Elisp bytecode instrumentation); integer `CauseId` + Span-Link stitching reconstructs broken stacks with `0` non-scalar closure retention and pinpoints `DROPPED_UNINVOKED` advice; SLY-style AST stickers project virtually with `0` source bytes modified; `Compare(A, B)` pairs choice-stream shrinking with concolic/L3 trace seeds; `prod_strict_ro` blocks blocking `edebug`, `eval`, `fset`, and STW GC dumps; tracepoints auto-detach on cap/TTL/disconnect with 64-hex secret redaction.
- **Failure & Recovery:** Commit mismatches block misaligned local source line mapping; hit-cap saturation, TTL expiry, or socket drop removes all trace hooks leaving `0` residual advice; oversized payloads truncate at `65536` bytes.
- **Definition of Done:**
  - [ ] Live daemon attach verifies commit/`.elc` SHA-256 identity, enforces `prod_policy_blocked` on blocking `edebug`/`eval`/`fset`/STW GC dumps, and keeps `EXPLAIN`-capped `Auto-Degrade` dumps `<= 16 MiB` using the VM-native `64 KiB` edge bitmap (`bytecode_instrumentation_used: false`).
  - [ ] `CauseId` + Span-Link stitching retains `0` non-scalar closures in its bounded `256`-slot ring, flags silently-swallowing `:around` advice with `DROPPED_UNINVOKED`, and SLY stickers write `0` source bytes to disk.
  - [ ] Auto-TTL tracepoints truncate at `65536` bytes, redact secrets with full 64-char hex SHA-256 fingerprints (`0` plaintext bytes), auto-detach on cap/TTL/disconnect, and `Compare(A, B)` enables concolic + L3 trace seeds alongside choice-stream shrinking.

### UC-06: `fSynth` Stratified `Algorithm L`, 3-Stage Daikon, Buffer-Invariant `@hole` TDD, Pipeline-to-Elisp, `Live Pins` & `flp.*` SQL
- **Actor:** Developer / Data Analyst / Architect / AI-Agent Co-Author
- **Trigger:** User or AI infers invariants from live traces, synthesizes schema/boundary fixtures and `@hole` `ert` suites, compiles a declarative pipeline into `seq`/`cl-loop`, runs cross-domain `SELECT flp.*` SQL joins, or configures SQL `Live Pins` (`base#9.1..10.2`, `qol#Q2.1`, `qol#Q7.1`, `qol#Q8.1`).
- **Preconditions:** `flp.*` tables are published inside Supervisor in-memory DBMS; optional sibling schemas and L3 traces exist in RAM.
- **Observable Outcome:** Stratified Vitter `Algorithm L` reservoir runs in `O(1)` RAM (`< 256 KiB`) capturing `100%` of sampled rare `0.01%` errors and feeding **mandatory 3-stage `Daikon + L1 Filter + Live Choice-Stream Falsification`** (raw Daikon banned, Unsat Guard enforced); `fSynth` emits seed-deterministic `cl-defstruct`/`defcustom`/`pcase` fixtures, branch-guided buffer-invariant `@hole` `ert` suites (`match-data`/`point` guards, `0` LLM calls, `0` disk writes), and lexical `seq`/`cl-loop` pipeline code; AI agents join `flp.processes`, `flp.closure`, and `flp.integrations` with sibling DB tables via SQL with `0` visual Lenses; SQL `Live Pins` catch 3-hop `post-command-hook -> call-process` chains and debounce rapid edits.
- **Failure & Recovery:** Contradictory `defcustom` `:type` range bounds fail fast via Unsat Guard before emitting fixture `1`; unsupported/cyclic pipeline nodes fail upfront with exact node IDs; stale in-flight pin runs cancel automatically on new edits.
- **Definition of Done:**
  - [ ] Stratified `Algorithm L` operates in `< 256 KiB` active RAM capturing rare `0.01%` errors, and invariant inference enforces all 3 stages (`Daikon + L1 Filter + Live Falsification`, `raw_daikon_banned: true`) with Unsat Guard.
  - [ ] Repeating fixture synthesis, `@hole` buffer-invariant `ert` TDD (`match-data`/`point`), or pipeline-to-Elisp (`seq`/`cl-loop`) compilation with identical `seed` yields bit-for-bit identical RAM-fork hunks with `0` LLM calls and `0` disk bytes written.
  - [ ] Higher layers and AI agents execute cross-domain joins solely through `SELECT ... FROM flp.*` and `CALL f*.*` (always emitting `unresolved_count`, `0` direct sibling coupling), and SQL `Live Pins` flag 3-hop UI-hook blocking chains while canceling stale runs on edit bursts.

---

## Assumptions

- Target Emacs Lisp workspaces follow GNU Emacs `29.1+` / `32.0.50` conventions (`Eask`, `Cask`, `*-pkg.el`, `straight.el`, `elpaca`, Doom/vanilla multi-file configs, or core `emacs/lisp/` trees); when no local Emacs binary is installed, `fLSP` operates strictly at `L1` (`static_only`).
- Live daemon introspection and `fREPL` probes attach over isolated `elisp-live-attach-tls` or local Unix server sockets (`emacsclient` / daemon RPC); permission denials emit `attach_permission_denied`.
- All empirical baseline numbers cited in this bundle (`1,679` `.el`, `2.03M` LOC, `1,646` `.elc`, `114 ms` / `15.1 MiB`, `29 ms`, `138 µs`, `1,408`-node SCC, `0.185 ms` COW `fork()`, `3.8–12.9 µs` undo journal, `0.19 µs` mock rollback, `96.7%` `funcall` opacity, `1,516` C-subrs, `35.7% -> 64.9% -> 98.4%` Daikon precision, `12.1 KiB` `Algorithm L`, `88.55%` `defmacro` classification, `66 -> 3` `λ-1`) come directly from `docs/design/FLP_VISION.md` (`H01..H16` measured evidence).

---

## Contract Gaps

None — all ten `language-pack` capability slots (`CAP-01`..`CAP-10`) and all eight invariants (`INV-01`..`INV-08`) map completely onto the five `fLP` modules (`fLSP`, `fREPL`, `fRefactor`, `fSynth`, `fFormat`) without platform-level conflicts.
