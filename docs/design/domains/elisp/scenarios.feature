Feature: Emacs Lisp Language Pack on fLP — fLSP, fREPL, fRefactor, fSynth & fFormat
  Behavioral verification suite for the Emacs Lisp Language Pack built strictly
  on top of fLP (Future Language Pack) and empirically calibrated by H01..H16
  (docs/design/FLP_VISION.md). Covers CAP-01..CAP-10, INV-01..INV-08, unified
  SELECT flp.* / CALL f*.* routing, and all 8 empirically locked architectural laws.

  Background:
    Given the Supervisor in-memory DBMS is running with global RAM ceiling enforcement
    And the Emacs Lisp Language Pack is mounted on fLP modules "fLSP", "fREPL", "fRefactor", "fSynth", and "fFormat"

  # ---------------------------------------------------------------------------
  # UC-01: Discovery, Semi-Transient CST, Zero-VM .elc, Macro Shape, Effects & Closure
  # ---------------------------------------------------------------------------

  @bad @security @isolation @UC-01 @INV-01 @ELISP-TRUST-01
  Scenario: Opening an untrusted Emacs Lisp repository executes zero top-level forms, eval-when-compile, reader-eval, macros, or dir-locals
    Given a cloned untrusted repository at "fs://local/untrusted-elisp" contains "Eask", ".dir-locals.el" with an "eval" form, "eval-when-compile" shell calls, "#." reader-eval forms, and custom "defmacro" definitions
    When the user invokes "CALL flsp.index_cold" on "fs://local/untrusted-elisp" without granting Workspace Trust
    Then fLSP executes 0 top-level forms, 0 "eval-when-compile" blocks, 0 "#." reader-eval forms, 0 macro expansions, and 0 ".dir-locals.el" evaluations
    And static read-only indexing publishes "flp.symbols" and "flp.units" with mode "static_ro_only"

  @bad @edge @UC-01 @INV-02 @ELISP-CST-01
  Scenario: Unclosed multi-line docstring in an open file triggers edit-anchored string resync without inverting untouched lines
    Given closed files are scanned by the cold native scanner without retaining lossless CSTs in RAM
    And open file "lisp/org-ledger-core.el" receives an edit inserting an unclosed quote inside a multi-line docstring
    When fFormat incrementally updates the semi-transient green-red CST using edit-anchored string resync
    Then untouched trailing functions retain exact token sharing with "docstring_quote_parity_inverted: false"
    And the syntax error stays localized to the edited docstring node with 0 collateral lines corrupted

  @happy @UC-01 @INV-01 @INV-02 @INV-08 @ELISP-XRAY-01
  Scenario: Cheap static Project X-Ray publishes all 9 canonical flp.* fact categories and cross-domain hints via the SQL router
    Given a trusted Emacs Lisp repository "org-ledger" contains "Eask", 64 ".el" files, interactive commands, "autoload" cookies, "sqlite-execute" calls, "url-retrieve" endpoints, and "auth-source-search" lookups
    When the user or AI agent queries Project X-Ray through "SELECT * FROM flp.processes" and "CALL flsp.audit_dead_stale" including unsaved "ram://" forks
    Then the Supervisor in-memory DBMS exposes "flp.units", "flp.symbols", "flp.edges", "flp.closure", "flp.deps", "flp.processes", "flp.effects", "flp.integrations", "flp.configs", "flp.observability", and "flp.evolution" supporting "[json, yaml, graph, table, analytics]" lenses
    And "flp.integrations" emits typed hints for "sqlite://dev/ledger.db/entries" and "https://api.fx.internal/v1/rates" with 0 direct calls to sibling Inspectors

  @bad @edge @UC-01 @INV-02 @ELISP-MACRO-SHAPE-01
  Scenario: Infinite defmacro loop and adversarial eval-when-compile are neutralized by 4-stage Shape Summary + widening
    Given an untrusted file contains "(defmacro evil-loop () (while t (setq x 1)))", "(eval-when-compile (shell-command \"id\"))", and "#.(delete-file \"x\")"
    When fLSP runs "CALL flsp.macro_shape" with "exec_user_code = false" and "widen_on_cycle = true"
    Then fLSP terminates without hanging, executes 0 user code forms, and widens "evil-loop" with an explicit "unexpanded_defmacro" record
    And response meta preserves "unresolved_count >= 1" and "silent_false_zero_prevented: true"

  @bad @edge @UC-01 @INV-02 @ELISP-EFFECTS-01
  Scenario: Effect propagation over curated C-subrs never fakes purity on unknown_dynamic functions
    Given function "org-ledger-safe-add" calls only pure primitives inside "let" and "save-excursion" while "org-ledger-dyn-apply" invokes an opaque "funcall"
    When fLSP runs "CALL flsp.fuse_effects" using the 1516-subr table and scope localizers
    Then "org-ledger-safe-add" is classified as "pure_or_local_ro" with 0 false-pure misclassifications
    And "org-ledger-dyn-apply" remains "unknown_dynamic" until L2/L3 runtime effect observation fuses concrete evidence

  @bad @scale @UC-01 @INV-02 @ELISP-CLOSURE-SCC-01
  Scenario: Sink/domain-seeded bounded flp.closure prevents blowup on a 1408-node mutually recursive SCC
    Given the indexed Emacs Lisp call graph contains a mutually recursive SCC of 1408 functions
    When fLSP executes "CALL flsp.build_closure" in "sink_domain_seeded" mode with "dirty_scc_patch = true"
    Then "flp.closure" remains bounded with "unbounded_full_closure_disabled: true" inside the 128 MiB RAM floor
    And modifying 1 function inside the SCC triggers incremental dirty-SCC patching rather than full-graph recomputation

  @bad @edge @UC-01 @INV-02 @ELISP-UNRES-01
  Scenario Outline: Dynamic funcall/intern, unexpanded macros, runtime advice-add, and broken RAM forks never emit silent false zeroes
    Given an Emacs Lisp repository contains an unresolvable construct "<construct_kind>" at "<location>"
    When the user or AI agent queries "<query_target>" for references, I/O targets, or dead-symbol candidates
    Then fLSP emits an explicit "unresolved_dynamic" record with impact "<expected_impact>" and "unresolved_count >= 1" in response meta
    And fLSP refuses to mark symbols affected by "<construct_kind>" as confirmed dead code

    Examples:
      | construct_kind         | location                                | query_target  | expected_impact                                       |
      | dynamic_funcall_intern | lisp/org-ledger-dispatch.el#L27         | flp.edges     | dynamic_callee_blocks_dead_code_and_safe_delete       |
      | unexpanded_defmacro    | lisp/org-ledger-macros.el#L14           | flp.symbols   | generated_defuns_unknown_until_trusted_macroexpand    |
      | runtime_advice_chain   | lisp/org-ledger-compat.el#L61           | flp.edges     | runtime_advice_target_and_order_unknown_statically    |
      | unbalanced_sexpr       | ram://lens-fork/lisp/org-ledger-core.el | flp.symbols   | partial_file_ast_unavailable                          |

  @bad @edge @UC-01 @INV-02 @ELISP-HAZARD-01
  Scenario: Missing lexical-binding header, load-path shadowing, and colliding :override advice-add stacks are surfaced explicitly
    Given "lisp/org-ledger-legacy.el" omits "lexical-binding: t" and "pkg-a.el" installs ":override" advice colliding with "pkg-b.el" ":around" advice on "org-ledger-post-entry"
    When the user invokes "CALL flsp.audit_scoping_and_advice"
    Then fLSP emits explicit "missing_lexical_binding_header" and "advice_override_collision" findings with valid "meta.lens_bindings.graph"
    And the audit never reports "hazard_count: 0" while those scoping or advice conflicts exist

  @edge @UC-01 @INV-02 @ELISP-PROFILE-01
  Scenario: Switching active Emacs version and load-path profile isolates shadowed features, stale .elc, and load-prefer-newer .eln suppression
    Given "org-ledger" has cached profiles "emacs-29.4-eask" and "emacs-32.0.50-elpaca" with a shadowed "seq" feature and a stale "lisp/org-ledger-core.elc"
    When the active profile switches via "CALL flsp.set_profile" from "emacs-29.4-eask" to "emacs-32.0.50-elpaca" with "load_prefer_newer = true"
    Then "flp.symbols" and shadowing diagnostics re-evaluate strictly under the "emacs-32.0.50-elpaca" load-path without discarding cached "emacs-29.4-eask" facts
    And response flags "el_mtime_newer: true" and "eln_suppressed_by_load_prefer_newer: true"

  @edge @UC-01 @INV-02 @INV-08 @ELISP-DISPATCH-01
  Scenario: Static teleport graph records cl-defmethod, advice-add, and add-hook while flagging opaque funcall for L2/L3 CauseId stitching
    Given "org-ledger-format-entry" has 1 static "cl-defmethod", 1 static ":around" "advice-add", 1 "add-hook" target, and 1 opaque "funcall" site
    When the user invokes "CALL flsp.trace_teleport" with "include_funcall_opacity = true"
    Then fLSP emits all static teleport edges in "[json, yaml, graph, table]" with valid "meta.lens_bindings.graph"
    And flags the opaque "funcall" site with "unresolved_count: 1" and "l3_cause_id_required_for_funcall: true"

  @bad @edge @UC-01 @INV-02 @ELISP-UI-HAZARD-01
  Scenario: Library unwind and PERT/CPM latency model detect post-command-hook blocking call-process chains and N+1 loops
    Given "post-command-hook" calls "org-ledger-post-command-refresh" which invokes "call-process" inside a loop over buffer lines
    When fLSP executes "CALL flsp.explain_latency" with "detect_n_plus_one = true"
    Then fLSP reports the blocking "post-command-hook" chain and direct/indirect subprocess N+1 loop counts with valid "meta.lens_bindings.graph"
    And executes 0 external subprocesses during the static analysis

  @happy @UC-01 @INV-08 @ELISP-PARETO-01
  Scenario: Weighted Hypergraph Pareto Solver cuts shared-defvar lambda-1 hyperedges and broken Git co-change vs naive Louvain
    Given subsystem "org" contains shared "defvar" hyperedges, hub utilities, and historical Git co-change commits
    When the architect runs "CALL flsp.solve_partitions" with Leiden, lambda-1 hyperedges, Bunch hub stripping, and Git co-change enabled
    Then fLSP returns Pareto-optimal partitions with "disconnected_clusters: 0" and strictly fewer lambda-1 cuts and broken co-change edges than naive Louvain
    And emits valid "meta.lens_bindings.graph" and single-unit "meta.lens_bindings.chart" without mutating any source files

  @bad @edge @recovery @UC-01 @INV-02 @ELISP-DECOMP-01
  Scenario: Direct zero-VM .elc reader flags corrupt bytecode without crashing sibling inspections
    Given directory "lisp/" contains valid compiled "org-ledger-core.elc" alongside 1 truncated corrupt file "org-ledger-broken.elc"
    When fLSP executes "CALL flsp.parse_elc" with "zero_vm = true"
    Then "org-ledger-core.elc" parses with "zero_vm_execution: true" and exposes its definitions in the "code" lens
    And "org-ledger-broken.elc" emits explicit "bytecode_decode_error" status without crashing or discarding sibling buffers

  @scale @UC-01 @INV-08 @ELISP-SCALE-01
  Scenario: Cold native scan and bsqlite index over 500000+ LOC stay within 128 MiB RSS with sub-millisecond file_id patching
    Given an Emacs Lisp workspace contains 500000 lines across 1400 ".el" files
    When cold static indexing runs via "CALL flsp.index_cold"
    Then index RAM usage stays at or below 128 MiB with 0 blocking of interactive input
    And editing 1 file triggers an indexed "file_id" stale invalidation patch in under 1 ms without re-scanning unaffected packages

  # ---------------------------------------------------------------------------
  # UC-02: COW fork(), Undo Journal, Fail-Closed Mocks, O(window) & 3-Way Drift
  # ---------------------------------------------------------------------------

  @happy @isolation @UC-02 @INV-07 @ELISP-FORK-COW-01
  Scenario: fREPL isolates routine evals via in-VM undo journal and destructive/crashing runs via OS COW fork() with zero drift
    Given an active fREPL session holds baseline symbol definitions and "advice-add" state
    When a user evaluates a destructive "fset" and "setq" experiment inside "CALL frepl.fork" with "strategy = 'cow_fork_primary_with_undo_journal'"
    Then rollback completes via the undo journal or OS COW fork termination with "live_drift_bytes: 0"
    And "disk_bytes_written: 0" is preserved across both parent session and repository working tree

  @bad @security @isolation @UC-02 @INV-05 @ELISP-MOCK-FAILCLOSED-01
  Scenario: Fail-closed VM/capability containment blocks unmocked subprocess and SQLite writes even with native-comp trampolines present
    Given a workflow inside fREPL attempts to spawn "git" via "call-process", write "meta.sqlite", and call "file-exists-p" under default partial mocking
    When the user runs "CALL frepl.mock_auto" with "containment = 'fail_closed_vm_boundary'" and "disable_native_subr_trampolines = true"
    Then all 6 archetypes fail closed at the VM/capability boundary with "leaked_subprocesses: 0" and "leaked_disk_writes: 0"
    And any external interaction exceeding substitute fidelity raises explicit "escalate_to_record_replay" rather than leaking to the host OS

  @bad @scale @UC-02 @INV-03 @ELISP-LAZY-01
  Scenario: Inspecting a 100000-entry live alist or hash-table halts at sample_size without freezing interactive UI
    Given a live local Emacs daemon binds "org-ledger--entries-cache" to an alist containing 100000 entries
    When the user invokes "CALL frepl.inspect_value" with "sample_size = 50"
    Then fREPL realizes at most 50 entries, emits "unrealized_tail: true", and provides a lazy next-chunk handle
    And memory remains bounded to O(window) with "ui_blocking_ms: 0"

  @bad @edge @UC-02 @INV-03 @ELISP-CYCLE-01
  Scenario: Cyclic cons cells in live obarray inspection terminate cleanly with print-circle back-edge markers
    Given a live Emacs daemon symbol holds a self-referential circular cons list "#1=(a . #1#)"
    When the user inspects that symbol via "CALL frepl.inspect_value" with "max_depth = 4" and "print_circle = true"
    Then fREPL detects the cycle, emits "cycle_ref" on the back-edge, and sets "cycle_detected: true"
    And 0 stack-overflow errors, infinite print loops, or UI freezes occur

  @happy @UC-02 @INV-03 @INV-08 @ELISP-ERT-01
  Scenario: Targeted ERT and Buttercup execution over a RAM fork streams structured results with zero disk writes
    Given a trusted "local/dev" workspace holds modified "lisp/org-ledger-core.el" inside "ram://fork:fee-v2"
    When the user executes "CALL frepl.test_run" with selector "^org-ledger-fee-" in isolated fork mode
    Then all 18 tests execute against the RAM fork overlay, streaming structured "[json, yaml, table, stream]" results
    And "disk_bytes_written: 0" and "obarray_polluted: false" are preserved

  @bad @recovery @UC-02 @INV-02 @ELISP-DRIFT-01
  Scenario: Three-way Disk vs Bytecode vs Live Obarray drift audit exposes stale .elc, lingering defuns, and orphaned advice
    Given "lisp/org-ledger-core.el" is newer than loaded "org-ledger-core.elc", "org-ledger--old-tax" was deleted on disk, and "org-ledger--deprecated-guard" advice was removed from disk
    When the user runs "CALL flsp.audit_drift" against the live Emacs daemon
    Then fLSP reports mismatched SHA-256 digests alongside "stale_bytecode", "stale_obarray_symbols", and "orphaned_advice" with explicit remediation handles
    And 0 silent mutations are executed against the live daemon until the user invokes an explicit fRefactor or fREPL action

  @bad @recovery @UC-02 @INV-03 @ELISP-DAEMON-01
  Scenario: Dropped emacsclient daemon socket preserves cached Supervisor RAM snapshots cleanly
    Given an active local Emacs daemon session holds inspected obarray cells and evaluation snapshots in Supervisor RAM
    When the target Emacs daemon terminates abruptly and closes its Unix server socket mid-eval
    Then fREPL reports "daemon_socket_disconnected" without freezing interactive input
    And all previously cached Supervisor RAM snapshots remain readable and uncorrupted

  @bad @edge @recovery @UC-02 @INV-03 @ELISP-RUNTIME-FAULT-01
  Scenario Outline: Oversized Messages lines, zip-bomb .el.gz archives, and mid-stream daemon EOF degrade with preserved RAM state
    Given an active Emacs Lisp session holds a valid cached snapshot in Supervisor RAM
    When the runtime or archive reader encounters fault "<runtime_fault>"
    Then the Language Pack reports explicit status "<expected_status>" without exceeding O(window) RAM or 16 MiB archive expansion caps
    And all previously cached Supervisor RAM snapshots remain readable and uncorrupted

    Examples:
      | runtime_fault               | expected_status                  |
      | single_line_10mib_messages  | stream_line_truncated_64k        |
      | zip_bomb_el_gz_2gib         | archive_expansion_limit_exceeded |
      | daemon_socket_eof_mid_eval  | daemon_socket_eof                |

  # ---------------------------------------------------------------------------
  # UC-03: Tier-2 Gated fRefactor, Dark-Matter Safe Delete & fFormat FIM
  # ---------------------------------------------------------------------------

  @happy @UC-03 @INV-04 @INV-08 @ELISP-REFACTOR-01
  Scenario: Multi-file 6-surface rename passes Tier-2 byte-compile gate and merges dirty RAM forks atomically
    Given "lisp/org-ledger-core.el" has unsaved edits in a "ram://" Lens fork defining "org-ledger-post-entry" with an "autoload" cookie
    And "lisp/org-ledger-ui.el", "lisp/org-ledger-audit.el", and "test/org-ledger-core-test.el" reference it via "declare-function", "advice-add", and "ert-deftest"
    When the user invokes "CALL frefactor.plan" from "org-ledger-post-entry" to "org-ledger-record-entry" with "gate = 'tier2_byte_compile'"
    Then fRefactor merges the dirty RAM fork, passes Tier-2 byte-compile, emits hunks across all 7 affected files with valid "meta.lens_bindings.diff", and writes 0 bytes to disk
    And invoking "CALL frefactor.apply" updates all affected files atomically and records a "compensatable" rollback step

  @bad @recovery @UC-03 @INV-04 @ELISP-CONFLICT-01
  Scenario: Concurrent external file edit aborts refactor commit and preserves the staged RAM fork
    Given staged refactor plan "plan-flp-51" recorded SHA-256 digests for 7 target files during dry-run
    And an external process modifies "lisp/org-ledger-ui.el" on disk before commit confirmation
    When the user confirms "CALL frefactor.apply" for "plan-flp-51"
    Then fRefactor aborts with "optimistic_hash_conflict" naming "lisp/org-ledger-ui.el" and writes 0 bytes to disk
    And the staged RAM fork remains intact for re-preview and resolution

  @bad @UC-03 @INV-02 @INV-04 @ELISP-REFACTOR-UNRES-01
  Scenario: Dark-matter safe_delete refuses automatic deletion when dynamic intern/funcall or advice references exist
    Given "org-ledger-export-csv" has 0 static direct call sites but "lisp/org-ledger-dispatch.el#L27" contains an "unresolved_dynamic" "(funcall (intern ...))" call
    When the user or AI agent invokes "CALL frefactor.safe_delete" on "org-ledger-export-csv"
    Then fRefactor refuses automatic deletion with "unresolved_references_block_safe_delete" and returns actionable "blocking_items" containing "elisp://org-ledger/lisp/org-ledger-dispatch.el#L27"
    And 0 bytes are written to disk

  @bad @edge @UC-03 @INV-04 @ELISP-CODEMOD-LEXICAL-01
  Scenario: Legacy lexical-binding codemod rejects unverified L1-only rewrite and rolls back atomically on file 7 of 10 failure
    Given 10 historical pre-lexical Emacs Lisp files include comments and compact "lexical-binding:t" headers
    When "CALL frefactor.apply" runs the lexical-binding codemod and encounters a Tier-2 byte-compile error on file 7 of 10
    Then fRefactor rejects the batch before finalizing and rolls back files 1 through 6 atomically byte-exact
    And all comments remain 100% preserved with 0 unused-lexical warnings left on disk

  @bad @UC-03 @INV-04 @ELISP-FIM-01
  Scenario Outline: Scoped FIM edit introducing invalid S-expressions, lexical warnings, or checkdoc violations is rejected in the RAM fork
    Given a scoped FIM target exists at "hole:org-ledger-apply-fee" inside "ram://fork:tdd-discount"
    When an AI agent invokes "CALL fformat.structural_edit" with defect "<defect_kind>"
    Then RAM-fork verification rejects the patch with explicit error "<error_code>"
    And 0 bytes are written to disk and the previous valid fork state remains recoverable

    Examples:
      | defect_kind                | error_code                |
      | unbalanced_parentheses     | unbalanced_sexpr          |
      | undeclared_lexical_freevar | lexical_free_variable     |
      | malformed_docstring_style  | checkdoc_format_violation |

  @bad @security @UC-03 @INV-04 @INV-06 @ELISP-DIFF-REDACT-01
  Scenario: fRefactor dry-run touching init.el redacts adjacent API tokens and emits bounded hunks only
    Given "init.el" sets non-secret "org-ledger-default-currency" adjacent to secret custom variable "org-ledger-fx-api-key"
    When an AI agent or user runs "CALL frefactor.plan" touching "init.el"
    Then the dry-run preview emits bounded redacted diff hunks only and replaces any adjacent secret value with a 64-char hex SHA-256 "redacted_secret" sentinel
    And 0 plaintext secret bytes from "init.el" appear in the response and 0 bytes are written to disk

  @bad @UC-03 @INV-04 @ELISP-SQL-RENAME-GUARD-01
  Scenario: Renaming a cl-defstruct slot mapped to a sqlite-execute column flags cross-schema drift instead of silently mutating raw SQL
    Given "org-ledger-entry" slot "amount" maps to SQLite column "entries.amount" and "org-ledger-db-insert" contains raw SQL "INSERT INTO entries (id, amount) VALUES (?, ?)"
    When the user or AI agent stages a rename of slot "amount" to "gross_amount" without explicit "allow_external_sql_column_rename" opt-in
    Then fRefactor flags "cross_schema_migration_required" for the raw SQL column literal "amount" and refuses to mutate the SQL literal silently
    And 0 bytes are written to disk while the struct rename plan remains inspectable in the RAM fork

  # ---------------------------------------------------------------------------
  # UC-04: Ephemeral RAM Playground & Speculative A/B Fork Comparison
  # ---------------------------------------------------------------------------

  @happy @UC-04 @INV-07 @ELISP-PLAY-01
  Scenario: Ephemeral RAM playground evaluates against project load-path, fail-closed mocks, and Supervisor $var with zero git dirt
    Given Supervisor variable "$sqlite_entries" holds 100 sampled rows from SQLite in RAM
    And a trusted "local/dev" Emacs Lisp workspace is active
    When the user or AI agent runs "CALL frepl.eval" over "$sqlite_entries" inside "ram://playground/1" with "mock_containment = 'fail_closed'"
    Then the result returns in the Supervisor DBMS with "disk_bytes_written: 0", "git_dirty: false", "live_obarray_mutated: false", and "live_load_history_mutated: false"
    And the user can either discard the playground cleanly or promote it into an "ert-deftest" via fRefactor

  @bad @recovery @UC-04 @INV-07 @ELISP-PLAY-TIMEOUT-01
  Scenario: Runaway infinite loop in the ephemeral COW/undo-journal playground interrupts cleanly without mutating live obarray or disk
    Given a trusted "local/dev" ephemeral playground is configured with "eval_timeout_ms = 5000"
    When the user evaluates "(while t (setq x (1+ (or x 0))))" inside the playground
    Then fREPL interrupts the isolated OS COW fork on timeout with "eval_interrupted_timeout"
    And 0 repository files are modified, 0 live obarray symbols are mutated, and subsequent playground runs succeed

  @bad @isolation @UC-04 @INV-07 @INV-08 @ELISP-SPEC-01
  Scenario: Speculative A/B fork comparison isolates failing Variant A from passing Variant B with single-unit benchmark-run charts
    Given two parallel RAM forks "fork:variant-a" and "fork:variant-b" refactor "org-ledger-recompute-balances"
    And "fork:variant-a" fails 1 ERT boundary test while "fork:variant-b" passes all 18 tests with lower p95 latency
    When speculative verification runs "CALL frepl.compare" on both forks under fail-closed mocks
    Then both variants report isolated test counts and single-unit latency series ("unit_purity: us") with "disk_bytes_written: 0" and "live_obarray_mutated: false"
    And Variant A's failure never contaminates Variant B's evaluation or writes partial artifacts to disk

  # ---------------------------------------------------------------------------
  # UC-05: Live Daemon X-Ray, EXPLAIN, CauseId, Stickers & Compare(A, B)
  # ---------------------------------------------------------------------------

  @bad @security @isolation @UC-05 @INV-05 @ELISP-PROD-BLOCK-01
  Scenario Outline: Shared and production daemon policy blocks invasive edebug, eval, fset hot-patch, and STW GC dumps
    Given fREPL is attached over "elisp-live-attach-tls" to daemon "emacs-daemon://prod/ci-doc-daemon" under policy "prod_strict_ro"
    When a user or AI agent attempts invasive operation "<invasive_op>"
    Then fREPL refuses execution with "prod_policy_blocked" and reports 0 runtime mutations
    And active read-only VM-native flamegraph sessions continue uninterrupted

    Examples:
      | invasive_op            |
      | blocking_edebug_break  |
      | daemon_arbitrary_eval  |
      | live_fset_advice_patch |
      | stw_memory_gc_dump     |

  @bad @edge @UC-05 @INV-05 @ELISP-COMMIT-MISMATCH-01
  Scenario: Live daemon attach detects .el/.elc SHA-256 and commit mismatch and prevents misaligned source mapping
    Given running daemon "emacs-daemon://prod/ci-doc-daemon" reports commit "b41e9d2" while local workspace HEAD is "e79c11a"
    When the operator attaches to inspect "org-ledger-post-command-refresh"
    Then fREPL emits "source_match: commit_mismatch" with both commit SHAs and refuses to map line numbers onto local "e79c11a" buffers
    And opens read-only source from exact commit "b41e9d2" or read-only ".elc" LAP disassembly for exact alignment

  @bad @scale @UC-05 @INV-05 @ELISP-EXPLAIN-DEGRADE-01
  Scenario: Pre-flight EXPLAIN dump sizing triggers live Auto-Degrade over VM-native 64 KiB edge bitmap under 16 MiB cap
    Given a live workload processes 100000 events with a 50x spike, cyclic cons cell "#1=(a . #1#)", and a 1 MiB buffer
    When fREPL executes "CALL frepl.explain_dump" and "CALL frepl.snapshot" with "cap_bytes = 16777216" and "vm_edge_bitmap_kib = 64"
    Then live Auto-Degrade shifts from "raw" to "delta" keeping total dump size well under 16 MiB with 100% error capture and 0 OOM events
    And reports "bytecode_instrumentation_used: false" confirming VM-native 64 KiB edge-bitmap capture

  @bad @edge @UC-05 @INV-02 @ELISP-CAUSEID-01
  Scenario: CauseId + Span Links pinpoint silently-swallowed DROPPED_UNINVOKED advice and project SLY stickers with zero disk edits
    Given a chain spans macro, alist box, two ":around" advice wrappers, hook, and timer across 10000 registrations in a 256-slot CauseId ring
    And one ":around" wrapper omits calling the next function causing a silent swallow
    When fREPL captures causal spans and fFormat projects SLY-style AST stickers in fetch mode
    Then fREPL pinpoints the exact silently-swallowing advice as "DROPPED_UNINVOKED" with "non_scalar_closures_retained: 0"
    And fFormat renders inline sticker values with "source_bytes_modified: 0" on disk

  @bad @edge @UC-05 @INV-02 @ELISP-COMPARE-01
  Scenario: Behavior IR Compare(A, B) pairs choice-stream shrinking with concolic and L3 trace seeds to catch compound divergences
    Given candidate fork "ram://fork:candidate" diverges from reference Emacs 32 on "match-data" clobbering and a compound depth-gated predicate
    When fREPL executes "CALL frepl.compare" with "shrinker = 'choice_stream'" and "hints = 'concolic_plus_l3_traces'"
    Then fREPL isolates minimal reproducing inputs with "self_divergences: 0", "shrink_invariant_violations: 0", and "concolic_and_l3_seeds_enabled: true"
    And emits unified diff hunks over canonical Behavior IR with valid "meta.lens_bindings.diff"

  @bad @security @recovery @scale @UC-05 @INV-05 @INV-06 @ELISP-TRACE-01
  Scenario: Non-blocking trace-function probe enforces hit cap, 64 KiB cap, 64-hex secret redaction, zero UI freeze, and auto-TTL removal
    Given a non-blocking tracepoint is attached via "CALL frepl.trace_probe" to "org-ledger-fx-fetch" with "max_hits = 10", "max_bytes = 65536", and "ttl_sec = 30"
    And an incoming call carries a 48-byte "auth-source" secret and a 200 KiB HTTP response body
    When the tracepoint captures a hit and either reaches 10 hits or the 30-second TTL expires
    Then the captured event truncates payload fields at 65536 bytes, replaces the secret with a 64-char hex SHA-256 "redacted_secret" sentinel with "ui_blocking_ms: 0"
    And the trace probe detaches automatically on cap, TTL expiry, or tunnel drop leaving 0 residual advice or trace hooks

  @bad @security @UC-05 @INV-06 @ELISP-SECRET-SEC-01
  Scenario Outline: Secondary Elisp secret surfaces in auth-source, process-environment, and custom variables are redacted with 64-hex SHA-256
    Given a live Emacs daemon tracepoint or config inspection reads runtime metadata from "<secret_surface>"
    When the record is emitted into the Supervisor in-memory DBMS
    Then the secret value is replaced by a typed "redacted_secret" sentinel carrying a full 64-char hex SHA-256 fingerprint
    And 0 plaintext credential bytes appear in DBMS tables, tracepoint timelines, or error banners

    Examples:
      | secret_surface                 |
      | auth_source_netrc_password     |
      | process_environment_api_token  |
      | init_el_defcustom_secret_token |

  @bad @security @UC-02 @INV-06 @ELISP-SECRET-SIDECHANNEL-01
  Scenario: Token search and find_refs completely exclude redacted secret value spans in init.el to prevent side channels
    Given "init.el" defines secret variable "org-ledger-fx-api-key" whose string literal contains the substring "token"
    When a user or blind AI agent invokes "find_refs" or token search for "token"
    Then 0 matches are returned inside redacted secret value spans and 0 column offsets within secret values are exposed
    And only non-secret symbol or config-key references appear in the response with 0 plaintext secret bytes

  # ---------------------------------------------------------------------------
  # UC-06: fSynth Stratified Algorithm L, 3-Stage Daikon, @hole TDD, SQL & Pins
  # ---------------------------------------------------------------------------

  @bad @UC-06 @INV-02 @INV-08 @ELISP-DAIKON-01
  Scenario: Raw Daikon is banned and invariant inference enforces 3-stage Daikon + L1 Filter + Live Falsification over Algorithm L
    Given 1000000 live events include 32 rare 0.01% errors fed into a stratified Vitter Algorithm L reservoir
    When a caller requests "CALL fsynth.infer_invariants" with "raw_daikon_allowed = false"
    Then the reservoir fits under 256 KiB active RAM capturing all 32 rare errors
    And fSynth rejects raw Daikon output ("raw_daikon_banned: true") and emits only invariants surviving L1 static filtering and live choice-stream falsification

  @bad @edge @UC-06 @INV-08 @ELISP-GEN-UNSAT-01
  Scenario: Contradictory defcustom range constraints trigger Unsat Guard before generating synthetic fixtures
    Given a "defcustom" specification declares contradictory numeric bounds "min = 100" and "max = 10" on "org-ledger-max-batch"
    When the user invokes "CALL fsynth.gen_mock_data" with "seed = 42"
    Then fSynth fails fast before emitting fixture 1 with "unsatisfiable_type_constraints" naming "org-ledger-max-batch"
    And 0 invalid fixtures or partial files are staged in the RAM fork

  @happy @UC-06 @INV-07 @INV-08 @ELISP-GEN-01
  Scenario: Branch-guided buffer-invariant @hole ERT TDD and Pipeline-to-Elisp run offline with seed reproducibility
    Given a SQLite schema "sqlite://dev/ledger.db/entries" and a declarative Supervisor DataLake pipeline are cached in Supervisor RAM
    When the user invokes "CALL fsynth.gen_tdd_hole" with "match-data" and "point" guards and "CALL fsynth.compile_pipeline" with "seed = 7"
    Then repeated runs with "seed = 7" produce bit-for-bit identical lexical-binding Elisp code and buffer-invariant "@hole" ERT tests in a RAM fork with 0 LLM calls and 0 disk writes
    And unsupported or cyclic pipeline graphs fail upfront with exact node IDs instead of emitting malformed Elisp

  @bad @UC-06 @INV-02 @INV-08 @ELISP-QL-01
  Scenario: Higher layers and AI agents execute cross-domain joins strictly via flp.* SQL router surfacing unresolved dynamic tables
    Given "flp.integrations" contains 1 exact "sqlite-execute" insert into "entries" and 1 dynamic runtime table expression
    And "sqlite://dev" publishes "sqlite_dev.tables" in the Supervisor in-memory DBMS
    When an AI agent executes a SQL join of "flp.processes", "flp.closure", and "flp.integrations" with "sqlite_dev.tables" without loading any visual Lens
    Then the Supervisor returns structured YAML/JSON rows for the exact match alongside "unresolved_count: 1" in response meta
    And the Emacs Lisp Language Pack executes 0 direct SQLite or network calls

  @recovery @edge @UC-06 @INV-08 @ELISP-PINS-01
  Scenario: SQL Live Pins catch 3-hop post-command-hook blocking chains, debounce rapid edits, and cancel stale runs
    Given Live Invariant Pins are compiled via "CALL fsynth.compile_pin" with "debounce_ms = 350" including "no_post_command_call_process"
    When the developer saves 4 rapid edits within 250 ms inside "lisp/org-ledger-core.el"
    Then stale in-flight pin evaluations are canceled automatically and only the latest edit triggers a final pin run
    And the previously published valid pin telemetry remains visible until the final run completes
