Feature: Java Language Pack — Open-Source Enterprise Editor-DBMS Static X-Ray, Safe Runtime, Refactoring, Playgrounds, Live JVM & Synthesis
  Behavioral verification suite for the Java Language Pack covering
  CAP-01..CAP-10 and INV-01..INV-08 across Maven/Gradle multi-module
  workspaces, JDK 17/21/25, Spring Boot, JPA/JPQL, Lombok/MapStruct APT,
  JUnit 5/TestNG/JMH, JDWP, and live JVM jattach/JFR/async-profiler workflows.

  Background:
    Given the Supervisor in-memory DBMS is running with global RAM ceiling enforcement
    And the Java Language Pack is registered under Vector "language-pack"

  # ---------------------------------------------------------------------------
  # UC-01: Discovery, Workspace Trust, Cheap Static X-Ray & Honest Uncertainty
  # ---------------------------------------------------------------------------

  @bad @security @isolation @UC-01 @INV-01 @JAVA-TRUST-01
  Scenario: Opening an untrusted Maven and Gradle repository executes zero build scripts, plugins, or annotation processors
    Given a cloned untrusted repository at "fs://local/untrusted-java" contains "pom.xml" with an exec-maven-plugin hook, "build.gradle.kts" with top-level shell commands, and Lombok APT dependencies
    When the user opens "fs://local/untrusted-java" without granting Workspace Trust
    Then the Java Language Pack executes 0 Maven processes, 0 Gradle scripts, and 0 annotation processors
    And static read-only stub indexing still publishes types, annotations, and entrypoints with mode "static_ro_only"

  @happy @UC-01 @INV-01 @INV-02 @INV-08 @JAVA-XRAY-01
  Scenario: Cheap static Project X-Ray publishes deterministic Java DBMS tables and cross-domain Supervisor hints
    Given a trusted multi-module Spring Boot repository "payments-platform" contains "pom.xml", "@RestController" routes, "@KafkaListener" consumers, "@Scheduled" jobs, "@Entity" models, and "@Value" keys
    When the user or AI agent runs Project X-Ray under JDK "--release 21" including unsaved "ram://" forks
    Then the Supervisor in-memory DBMS receives "java.symbols", "java.refs", "java.beans", "java.endpoints", "java.io_ops", and "java.unresolved" tables supporting "[json, yaml, graph, table, analytics]" lenses
    And "java.io_ops" emits typed external hints for "pg://dev/public/orders", "kafka://dev/orders.created", and "yaml://application-dev.yml#payments.tax.rate" with 0 direct calls to sibling Inspectors

  @bad @edge @UC-01 @INV-02 @JAVA-UNRES-01
  Scenario Outline: Unexpanded APT codegen, reflection, dynamic Criteria SQL, and syntax-broken forks never emit silent false zeroes
    Given a Java repository contains an unresolvable construct "<construct_kind>" at "<location>"
    When the user or AI agent queries "<query_target>" for references, I/O targets, or dead-code candidates
    Then the Java Language Pack emits an explicit "unresolved_dynamic" record with impact "<expected_impact>" and "unresolved_count >= 1" in response meta
    And the Java Language Pack refuses to mark symbols affected by "<construct_kind>" as confirmed dead code

    Examples:
      | construct_kind       | location                                         | query_target | expected_impact                                          |
      | unexpanded_apt_lombok | payments-core/src/main/java/OrderDto.java#L9     | java.refs    | generated_getters_builders_unknown_until_trusted_apt     |
      | reflection_dynamic   | payments-core/src/main/java/PluginLoader.java#L41 | java.refs    | reflective_instantiation_blocks_dead_code_and_safe_delete |
      | dynamic_criteria_sql | payments-core/src/main/java/OrderSearchRepo.java#L63 | java.io_ops  | external_table_predicate_runtime_only                    |
      | syntax_broken_fork   | ram://lens-fork/payments-core/OrderService.java  | java.symbols | partial_compilation_unit_ast_unavailable                 |

  @bad @edge @UC-01 @INV-02 @JAVA-AOP-01
  Scenario: Internal this-call bypassing Spring @Transactional or @Cacheable proxy is surfaced explicitly
    Given "OrderService#createBatch" invokes "this.saveSingle(item)" where "saveSingle" is annotated with "@Transactional"
    When the user or AI agent runs the Spring AOP and Project X-Ray audit
    Then the Language Pack emits an explicit "spring_aop_self_invocation" finding naming "OrderService#createBatch" and "OrderService#saveSingle"
    And the audit never reports "aop_trap_count: 0" while that direct self-invocation edge exists

  @edge @UC-01 @INV-02 @JAVA-PROFILE-01
  Scenario: Switching JDK --release target and Spring profile isolates per-profile beans and diagnostics
    Given "payments-platform" declares "@Profile(\"dev\")" bean "devClockBean" and "@Profile(\"prod\")" bean "prodClockBean"
    When the active context switches from release "17" profile "dev" to release "21" profile "prod"
    Then "java.beans" and diagnostics re-evaluate strictly under release "21" and profile "prod" without discarding cached "dev" facts
    And "devClockBean" is excluded from active "prod" bean wiring and injection resolution

  @bad @edge @recovery @UC-01 @INV-02 @JAVA-DECOMP-01
  Scenario: Corrupt class entry during classpath JAR bytecode decompilation surfaces explicit error without crashing sibling classes
    Given classpath archive "spring-tx-6.2.1.jar" contains a valid class "TransactionAspectSupport.class" alongside 1 truncated corrupt entry "BrokenStub.class"
    When the user requests read-only Vineflower bytecode decompilation for both entries
    Then "TransactionAspectSupport.class" opens in a read-only "code" lens with complete decompiled Java source
    And "BrokenStub.class" emits an explicit "bytecode_decode_error" status without crashing the decompiler or discarding valid sibling buffers

  @scale @UC-01 @INV-08 @JAVA-SCALE-01
  Scenario: Static stub indexing over a 500000-LOC multi-module Maven and Gradle monorepo stays within the 128 MiB Resource Floor
    Given a Java monorepo contains 500000 lines across 45 Maven/Gradle modules and 180 classpath JAR dependencies
    When cold static stub indexing runs on repository open
    Then index RAM usage stays at or below 128 MiB with 0 blocking of interactive input
    And editing a single method body incrementally re-indexes only that compilation unit without re-scanning unaffected JARs

  # ---------------------------------------------------------------------------
  # UC-02: Safe Lazy JVM Inspection, JUnit 5, JDWP & Disk-vs-Live-JVM Drift
  # ---------------------------------------------------------------------------

  @bad @scale @UC-02 @INV-03 @JAVA-LAZY-01
  Scenario: Inspecting an unbounded Java Stream and uninitialized Hibernate proxy halts at sample_size without lazy SQL triggers
    Given a live JDWP session holds an infinite "Stream.iterate(1, i -> i + 1)" and an "OrderEntity" with an uninitialized Hibernate "@OneToMany" proxy "lineItems"
    When the user inspects both values in read-only mode under default "sample_size = 50" and "trigger_hibernate_proxies = false"
    Then the Language Pack realizes at most 50 Stream elements, emits "unrealized_tail: true", and marks "lineItems" as "uninitialized_hibernate_proxy"
    And 0 implicit lazy Hibernate SQL queries are triggered and memory stays bounded to O(window)

  @bad @edge @UC-02 @INV-03 @JAVA-CYCLE-01
  Scenario: Bidirectional JPA entity cycle terminates cleanly at max_depth with cycle_ref markers
    Given a live JDWP frame references "OrderEntity" pointing to "OrderItemEntity" whose parent field points back to the same "OrderEntity"
    When the user inspects the object graph in the "tree" or "json" lens with "max_depth = 4"
    Then the Language Pack detects the reference cycle, emits "cycle_ref" on the back-edge, and sets "cycle_detected: true"
    And 0 stack-overflow exceptions or unbounded heap allocations occur

  @happy @UC-02 @INV-03 @INV-08 @JAVA-JUNIT-01
  Scenario: Targeted JUnit 5 test execution over a RAM fork streams exact BigDecimal and UUID assertions
    Given a trusted "local/dev" workspace holds modified "DiscountPolicy.java" inside "ram://fork:discount-v2"
    When the user runs targeted JUnit 5 test "DiscountPolicyTest#clampsNegativeTotalToZero"
    Then the test executes against the compiled RAM fork classes, streams structured "[json, yaml, table, stream]" results preserving exact "BigDecimal" and "UUID" values
    And 0 bytes are written to the git working tree

  @bad @recovery @UC-02 @INV-02 @JAVA-DRIFT-01
  Scenario: Disk-vs-Live-JVM HotSwap drift audit detects diverged bytecode and structural RedefineClasses limits
    Given "DiscountPolicy.java" has a method-body edit on disk and "OrderEntity.java" added a new field "grossAmount" since the live JDWP JVM started
    When the user runs Disk-vs-Live-JVM bytecode drift inspection
    Then the Language Pack reports mismatched SHA-256 hashes for both classes, tagging "DiscountPolicy" as "body_only_hotswap_ready" and "OrderEntity" as "redefine_requires_restart"
    And 0 silent class redefinitions or JVM restarts are performed until the user invokes an explicit Mutator action

  @bad @recovery @UC-02 @INV-03 @JAVA-JDWP-01
  Scenario: Dropped JDWP debug transport preserves cached stack frames and reports disconnected status
    Given an active local JDWP debug session holds inspected stack frames and locals in Supervisor RAM
    When the target JVM terminates abruptly and closes the JDWP socket mid-step
    Then the Language Pack reports "jdwp_session_disconnected" without freezing interactive input
    And all previously inspected stack frames and local snapshots in Supervisor RAM remain readable

  @bad @edge @recovery @UC-02 @INV-03 @JAVA-RUNTIME-FAULT-01
  Scenario Outline: Oversized stacktrace lines, zip-bomb JAR entries, and mid-stream JDWP EOF degrade with preserved RAM state
    Given an active Java session holds a valid cached snapshot in Supervisor RAM
    When the runtime or classpath scanner encounters fault "<runtime_fault>"
    Then the Java Language Pack reports explicit status "<expected_status>" without exceeding O(window) RAM or 16 MiB archive entry caps
    And all previously cached Supervisor RAM snapshots remain readable and uncorrupted

    Examples:
      | runtime_fault               | expected_status                |
      | single_line_10mib_stacktrace | stream_line_truncated_64k      |
      | zip_bomb_jar_entry_2gib     | archive_expansion_limit_exceeded |
      | jdwp_tcp_eof_mid_inspect    | jdwp_socket_eof                |

  # ---------------------------------------------------------------------------
  # UC-03: Transactional Multi-File Java/JPQL/YAML Refactoring & Scoped FIM
  # ---------------------------------------------------------------------------

  @happy @UC-03 @INV-04 @INV-08 @JAVA-REFACTOR-01
  Scenario: Renaming a JPA entity field merges dirty RAM forks and updates getters, JPQL, YAML, and tests atomically
    Given "OrderService.java" has unsaved edits in a "ram://" Lens fork calling "order.getTotalAmount()"
    And "OrderEntity.java", "OrderRepository.java" JPQL "@Query", and "application.yml" also reference "totalAmount"
    When the user executes a "dry_run" rename of "OrderEntity#totalAmount" to "grossAmount"
    Then the preview merges the dirty RAM fork, outputs unified hunks across Java, JPQL, YAML, and tests with valid "meta.lens_bindings.diff", and writes 0 bytes to disk
    And committing the plan updates all 11 affected files atomically and records a "compensatable" rollback step

  @bad @recovery @UC-03 @INV-04 @JAVA-CONFLICT-01
  Scenario: Concurrent external file edit aborts refactor commit and preserves the staged RAM fork
    Given staged refactor plan "plan-java-81" captured SHA-256 digests for 11 target files during "dry_run"
    And an external process modifies "OrderRepository.java" on disk before commit confirmation
    When the user confirms commit of "plan-java-81"
    Then the Mutator aborts with "optimistic_hash_conflict" naming "OrderRepository.java" and writes 0 bytes to disk
    And the staged RAM fork stays intact for re-preview and resolution

  @bad @UC-03 @INV-02 @INV-04 @JAVA-REFACTOR-UNRES-01
  Scenario: Safe Delete refuses automatic deletion when reflection or unresolved Spring bean references exist
    Given "LegacyPlugin#execute" has 0 direct static call sites but "PluginLoader.java#L41" contains an "unresolved_dynamic" "Class.forName" site
    When the user or AI agent invokes "safe_delete" on "LegacyPlugin#execute"
    Then the Mutator refuses automatic deletion with "unresolved_references_block_safe_delete" citing "PluginLoader.java#L41"
    And 0 bytes are written to disk

  @bad @UC-03 @INV-04 @JAVA-FIM-01
  Scenario Outline: Scoped FIM edit introducing Java syntax, type, or Spotless formatting defects is rejected in the RAM fork
    Given a scoped FIM target exists at "hole:DiscountPolicy#apply" inside "ram://fork:tdd-discount"
    When an AI agent submits a Java FIM body containing defect "<defect_kind>"
    Then RAM-fork verification rejects the patch with explicit error "<error_code>"
    And 0 bytes are written to disk and the previous valid fork state remains recoverable

    Examples:
      | defect_kind               | error_code                 |
      | missing_semicolon         | java_syntax_error          |
      | incompatible_return_type  | java_type_mismatch         |
      | unformatted_spotless_diff | spotless_format_violation  |

  # ---------------------------------------------------------------------------
  # UC-04: Ephemeral RAM Playground & Speculative Multi-Variant Forks
  # ---------------------------------------------------------------------------

  @happy @UC-04 @INV-07 @JAVA-PLAY-01
  Scenario: Ephemeral Java RAM playground evaluates over target/classes and Supervisor $var with zero git dirt
    Given Supervisor variable "$pg_orders" holds 100 sampled rows from PostgreSQL in RAM
    And a trusted "local/dev" workspace has compiled "target/classes"
    When the user or AI agent runs "OrderFilters.findNegativeTotals($pg_orders)" in the ephemeral in-memory JavaCompiler playground
    Then the snippet returns typed rows in the Supervisor DBMS with "disk_bytes_written: 0", "git_dirty: false", and "child_classloader_unloaded: true"
    And the user can either discard the playground or promote it into a JUnit 5 test via Mutator

  @bad @recovery @UC-04 @INV-07 @JAVA-PLAY-TIMEOUT-01
  Scenario: Runaway infinite loop in the ephemeral Java playground interrupts cleanly and unloads the child classloader
    Given a trusted "local/dev" ephemeral playground is configured with "eval_timeout_ms = 5000"
    When the user executes "while (true) { Math.sqrt(42.0); }" inside the playground
    Then the runtime interrupts the worker on timeout with "eval_interrupted_timeout" and unloads the throwaway child "URLClassLoader"
    And 0 repository files are modified and subsequent playground runs succeed

  @bad @isolation @UC-04 @INV-07 @INV-08 @JAVA-SPEC-01
  Scenario: Speculative A/B fork comparison isolates failing Variant A from passing Variant B with single-unit JMH charts
    Given two parallel RAM forks "fork:variant-a" and "fork:variant-b" refactor "DiscountPolicy#apply"
    And "fork:variant-a" fails 1 JUnit 5 boundary test while "fork:variant-b" passes all 12 tests with faster JMH latency
    When speculative verification executes JUnit 5 tests and JMH benchmarks on both forks
    Then both variants report isolated test counts and single-unit latency series ("unit_purity: ns") with "disk_bytes_written: 0"
    And Variant A's failure never contaminates Variant B's classloader or writes partial artifacts to disk

  # ---------------------------------------------------------------------------
  # UC-05: Live JVM Process X-Ray, Deadlocks & Safe Production Intrusion Policy
  # ---------------------------------------------------------------------------

  @bad @security @isolation @UC-05 @INV-05 @JAVA-PROD-BLOCK-01
  Scenario Outline: Production live JVM policy blocks STW dumps, thread suspension, live eval, and HotSwap
    Given the Java Language Pack is attached over "java-live-attach-tls" to production pod "k8s://prod/payments-pod-4c9a" under policy "prod_strict_ro"
    When a user or AI agent attempts invasive operation "<invasive_op>"
    Then the Language Pack refuses execution with "prod_policy_blocked" and reports 0 runtime mutations
    And active read-only JFR and async-profiler sessions continue uninterrupted

    Examples:
      | invasive_op          |
      | stw_jmap_heap_dump   |
      | jdwp_suspend_threads |
      | jdwp_arbitrary_eval  |
      | bytecode_hotswap     |

  @bad @edge @UC-05 @INV-05 @JAVA-COMMIT-MISMATCH-01
  Scenario: Live JVM attach detects JAR SHA-256 and commit mismatch and prevents misaligned source line mapping
    Given running pod "k8s://prod/payments-pod-4c9a" reports commit "7e2b91c" while local workspace HEAD is "c81a40f"
    When the operator attaches to inspect "com.acme.payments.OrderService#createOrder"
    Then the Language Pack emits "source_match: commit_mismatch" with both commit SHAs and refuses to map line numbers onto local "c81a40f" buffers
    And opens read-only source from exact commit "7e2b91c" or runtime Vineflower bytecode decompilation for exact line alignment

  @bad @scale @UC-05 @INV-05 @INV-08 @JAVA-DEADLOCK-01
  Scenario: Read-only HikariPool exhaustion and monitor deadlock snapshot reports blocked cycle without STW heap dump
    Given production pod "k8s://prod/payments-pod-4c9a" has 20/20 HikariPool connections active and a 2-thread monitor deadlock between "worker-11" and "worker-14"
    When the SRE runs read-only pool and lock diagnostics over "java-live-attach-tls"
    Then the Language Pack emits a valid "graph" of the deadlock cycle alongside "threads_awaiting_connection: 14" and "stw_jmap_blocked: true"
    And 0 Stop-The-World heap dumps or thread suspensions are executed against the production JVM

  @bad @security @recovery @UC-05 @INV-05 @INV-06 @JAVA-TRACE-01
  Scenario: Non-breaking Arthas-style production tracepoint enforces hit cap, 64 KiB cap, 64-hex secret redaction, and auto-TTL removal
    Given a non-breaking tracepoint is attached to "OrderService#createOrder" on "k8s://prod/payments-pod-4c9a" with "max_hits = 10", "max_bytes = 65536", and "ttl_sec = 30"
    And an incoming request carries a 72-byte "Authorization" bearer header and a 256 KiB JSON body
    When the tracepoint records a hit and either reaches 10 hits or the 30-second TTL expires
    Then the captured event truncates payload fields at 65536 bytes and replaces "Authorization" with a 64-char hex SHA-256 "redacted_secret" sentinel containing 0 plaintext bytes
    And bytecode instrumentation detaches automatically on cap, TTL expiry, or tunnel drop leaving 0 residual hooks

  @bad @security @UC-05 @INV-06 @JAVA-SECRET-SEC-01
  Scenario Outline: Secondary Java secret surfaces in Authorization headers, Spring Environment, and -D JVM props are redacted with 64-hex SHA-256
    Given a live Java tracepoint or diagnostic snapshot reads runtime metadata from "<secret_surface>"
    When the record is emitted into the Supervisor in-memory DBMS
    Then the secret value is replaced by a typed "redacted_secret" sentinel carrying a full 64-char hex SHA-256 fingerprint
    And 0 plaintext credential bytes appear in DBMS tables, tracepoint timelines, or error banners

    Examples:
      | secret_surface                       |
      | http_authorization_bearer_header     |
      | spring_environment_datasource_pwd    |
      | jvm_dash_d_api_secret_property       |

  @bad @security @UC-02 @INV-06 @JAVA-SECRET-SIDECHANNEL-01
  Scenario: Token search and find_refs completely exclude redacted secret value spans to prevent existence and offset side channels
    Given "src/main/resources/application.yml" contains secret keys "spring.datasource.password" and "jvm_opts" whose values include the token "password"
    When a user or blind AI agent invokes "find_refs" or token search for "password"
    Then 0 matches are returned inside redacted secret value spans and 0 column offsets within secret values are exposed
    And only non-secret identifier or config-key references appear in the response with 0 plaintext secret bytes

  # ---------------------------------------------------------------------------
  # UC-06: Deterministic Synthesis, Pipeline-to-Streams, AI DBMS QL & Pins
  # ---------------------------------------------------------------------------

  @bad @edge @UC-06 @INV-08 @JAVA-GEN-UNSAT-01
  Scenario: Contradictory Bean Validation annotations fail fast before generating synthetic fixtures
    Given a Java Record declares contradictory constraints "@Min(100)" and "@Max(10)" on field "quantity"
    When the user invokes deterministic boundary fixture generation with "seed = 42"
    Then the Generator fails fast before emitting fixture 1 with "unsatisfiable_validation_constraints" naming field "quantity"
    And 0 invalid fixtures or partial files are staged in the RAM fork

  @happy @UC-06 @INV-07 @INV-08 @JAVA-GEN-01
  Scenario: Deterministic Record/Bean-Validation synthesis, JUnit 5 Typed-Hole TDD, and Pipeline-to-Streams run offline with seed reproducibility
    Given a PostgreSQL schema "pg://dev/public/orders" and a declarative Supervisor DataLake pipeline are cached in Supervisor RAM
    When the user runs Java 21 Record synthesis, JUnit 5 Typed-Hole TDD generation, and pipeline-to-Java-Streams compilation with "seed = 7"
    Then repeated runs with "seed = 7" produce bit-for-bit identical Java code and failing "@bad" and "@happy" JUnit 5 tests in a RAM fork with 0 LLM calls and 0 disk writes
    And unsupported or cyclic pipeline graphs fail upfront with exact node IDs instead of emitting uncompilable Java source

  @bad @security @UC-03 @INV-04 @INV-06 @JAVA-DIFF-REDACT-01
  Scenario: Mutator dry-run refactor touching application.yml redacts sibling secrets and emits bounded hunks only
    Given "src/main/resources/application.yml" contains non-secret key "orders.total-field: total" alongside secret keys "orders.stripe.api-key" and "spring.datasource.password"
    When an AI agent or user runs a "dry_run" rename from "total" to "gross" touching "application.yml"
    Then the dry-run preview emits bounded redacted diff hunks only and replaces any adjacent secret line with a 64-char hex SHA-256 "redacted_secret" sentinel
    And 0 plaintext secret bytes from "application.yml" appear in the Mutator response and 0 bytes are written to disk

  @bad @UC-03 @INV-04 @JAVA-SQL-RENAME-GUARD-01
  Scenario: Renaming a JPA entity field flags external SQL column drift instead of silently mutating raw SQL queries
    Given "OrderEntity.total" maps to PostgreSQL column "orders.total" and "OrderRepository.saveOrder" contains raw SQL "INSERT INTO orders (id, total, status)"
    When the user or AI agent stages a rename of "OrderEntity.total" to "OrderEntity.gross" without explicit "allow_external_sql_column_rename" opt-in
    Then the dry-run plan flags "cross_schema_migration_required" for the raw SQL column literal "total" and refuses to mutate the SQL column silently
    And 0 bytes are written to disk while the Java field rename plan remains inspectable in the RAM fork

  @bad @UC-06 @INV-02 @INV-08 @JAVA-QL-01
  Scenario: AI DBMS QL cross-domain join runs in Supervisor and surfaces unresolved dynamic Criteria SQL without silent omission
    Given "java.io_ops" holds 1 exact JPA "@Query" against "public.orders" and 1 dynamic Criteria API query with runtime table selection
    And "pg://dev" publishes "pg.tables" in the Supervisor in-memory DBMS
    When an AI agent executes a QL join of "java.io_ops" with "pg.tables" without loading any visual Lens
    Then the Supervisor returns structured YAML/JSON rows for the exact match alongside "unresolved_count: 1" in response meta
    And the Java Language Pack executes 0 direct JDBC or network calls to PostgreSQL

  @recovery @edge @UC-06 @INV-08 @JAVA-PINS-01
  Scenario: Continuous Live Invariant Pins debounce rapid Java edits and cancel stale JUnit runs automatically
    Given Live Invariant Pins are configured with "debounce_ms = 450" for "junit5:affected == green" and "module_cycles == 0"
    When the developer saves 4 rapid edits within 300 ms inside "DiscountPolicy.java"
    Then stale in-flight pin evaluations are canceled automatically and only the latest edit triggers a final pin run
    And the previously published valid pin telemetry remains visible until the final run completes
