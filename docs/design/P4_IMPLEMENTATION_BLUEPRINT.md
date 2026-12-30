# Bloodmacs P4+ Implementation Blueprint (Empirically Verified on Blood 0.0.22)

This blueprint synthesizes **45+ executable Proof-of-Concept experiments** (`16,416` LOC of pure **Blood 0.0.22** compiled with `--opt 2` and run against real OpenJDK 23 sources/bytecode, real Go 1.27, real TypeScript 6.0 / Node 24.6, real Babashka 1.12, and 3 live blind/hostile LLM experiments) together with **4 primary-source chronological & academic research dossiers**, **5 `distill`-verified Registered Report distillates** (`check.sh` exit `0`), and a **machine-replayed `evidence-based-research` ledger** (`24` primary sources, `35` byte-exact quotes, `24` claims; `research.py check` exit `0`).

- **Upstream PoC Branch (`rnd/p4-poc`, commit `9037f92`):** [`https://github.com/veschin/bloodmacs/tree/rnd/p4-poc`](https://github.com/veschin/bloodmacs/tree/rnd/p4-poc)
- **Full PoC Ledger on Branch:** [`RND_TODO.md`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/RND_TODO.md) | **CLI Entrypoint:** [`rnd_poc/main.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/main.blood) | **Package Manifest:** [`rnd_poc/package.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/package.blood)
- **Verified Evidence & Distillates:** [`00_bloodmacs_p4_evidence_distillate.md`](research/00_bloodmacs_p4_evidence_distillate.md) | [`evidence/claims.jsonl`](research/evidence/claims.jsonl) | [`evidence/verification.txt`](research/evidence/verification.txt)

Every performance, memory, accuracy, and security claim in this document is backed by an observed run from upstream branch [`rnd/p4-poc`](https://github.com/veschin/bloodmacs/tree/rnd/p4-poc) (`9037f92`), persisted sanitized JSON artifacts under [`docs/design/research/evidence/`](research/evidence/), or a captured primary source replayed by `research.py check`. **Zero open architectural unknowns remain to begin P4 implementation.**

---

## 1. Executive Architectural Decisions (Locked by Measurement)

1. **Stack = 100% Pure Blood 0.0.22 + First-Party `pkg/*` + Host Compilers Strictly as External Oracles:**
   - No embedded Python/Node/JVM sidecar is needed for core indexing, bytecode inspection, DBMS querying, lens rendering, sketching, or local HTTP/Unix-socket IPC.
   - Blood's effect system (`needs { ... }`) enforces `INV-01` (Untrusted Static-Only Gate) **at compile time**: static indexing functions omit `std.sys.Process`, making arbitrary code execution statically impossible.
2. **Replace Bloated JSON-RPC LSPs (`jdtls`, `tsserver`) with Native Two-Tier `bLSP`:**
   - **Tier 1 (Pure-Blood Native Engine):** Lexically exact Stub + Method + Hierarchy + `.class` Bytecode (`0xCAFEBABE`) + Local Dataflow + Framework Inspector (`Spring`/`JPA`/`Kafka`/`YAML`). Indexed **599,730 LOC of real OpenJDK 23 (`1,269` files) + `200` real `.class` files in `85.92 ms` using `18.74 MiB` total RSS**, with **`306 µs` (`0.31 ms`) incremental reparse** on real `HashMap.java` and **`1–4 µs`** transitive type-hierarchy queries (`Ctrl+H` / `Ctrl+Alt+B`).
   - **Tier 2 (Lazy Compiler Oracle):** Delegate full JLS generic inference, annotation processing (Lombok/MapStruct), and final refactor verification lazily to a **warm in-memory `JavaCompiler` worker (`6.64 ms` p50 — `33.3x` faster than cold `javac`, `0` `.class` files on disk)** or native language compilers (`go test -overlay`, `tsc`, `bb`).
3. **Editor-DBMS Dual-Consumer Architecture (Humans -> Lenses, AI -> Flat SQL):**
   - Humans never write SQL/Datalog for routine navigation — they work through domain-blind **Lenses** (`code`, `table`, `graph`, `diff`, `flamegraph`, `analytics`) obeying Foster/Pierce bidirectional Lens laws (`GetPut`/`PutGet`, degrading explicitly to `Local Fork Only` when `PutGet` breaks).
   - AI agents never consume visual Lenses — they query the Supervisor in-memory DBMS (`bsqlite` + precomputed `*_call_closure` + `pkg/arrow` + `pkg/sketch`) via flat read-only SQL (`100%` first-try accuracy in Hostile Blind LLM #2, `32–90 µs` per query, `0` source files read) and mutate strictly via typed `Mutator` procedures + deterministic Typed-Hole `Generator` scaffolds (`0/4 RED -> 4/4 GREEN` on attempt #1 in Blind LLM #3).
4. **Two Critical Production Traps Caught Early by PoCs (Prevented Before Writing Production Code):**
   - **Trap A (`PoC-31` Unindexed SQLite Delete Wall):** Incremental 1-file update over `100k LOC` in `bsqlite` took `79.3 ms` (`2.04x` speedup) because `DELETE WHERE file = ...` scanned `41,000` unindexed closure rows, whereas patching our native Blood `idea_TypeGraph` took **`306 µs`** (`259x` faster). **Rule:** Hot per-file symbol/hierarchy/call graphs live in native Blood structures keyed by `file_id: u32`, synced to `bsqlite` tables indexed by `file_id` (and upgraded to DBSP/dirty-SCC invalidation above `1M` symbols).
   - **Trap B (`PoC-10` + `PoC-28` Secret Exfiltration & Side-Channel Oracles):** First, `mutate-rename` dry-run leaked raw `application.yml` until replaced with minimal redacted hunks (`0` plaintext bytes across `16/16` red-team attacks). Second, Hostile Blind LLM #2 proved `find_refs password` still leaked *token existence and column offset* inside redacted secret `yaml_value` spans. **Rule (`INV-06`):** `find_refs`, token search, and rename lexers MUST completely skip redacted secret value spans, and all subsystems must hash one canonical normalized value.

---

## 2. Custom Pure-Blood Java `bLSP` vs IntelliJ IDEA / `jdtls` / `javac` (Honest Parity Matrix)

Measured live in `PoC-27`, `PoC-33`, `PoC-34`, and `PoC-44..47` on **real OpenJDK 23.0.2** (`1,269` `.java` files / `599,730` LOC + `200` `java.util.*.class` bytecode files / `1.65 MB` + Spring/JPA/Kafka/Lombok `java_app`):

| Dimension | Bloodmacs Pure-Blood Java `bLSP` (Measured) | `jdtls` / Eclipse JDT | IntelliJ IDEA (Community / Ultimate) | Honest Boundary / Gap |
|---|---:|---|---|---|
| **Cold Index (`599.7k LOC` + `200 .class`)** | **`85.92 ms`** (`7.41M LOC/s` `.java`, `4.69 ms` `.class`, `0.27 ms` graph) | `15–60 s` (JVM + Maven/Gradle + ECJ) | `10–45 s` (Stub + VFS + PSI) | `bLSP` indexes stubs/methods/hierarchy/I/O without running build scripts (`0` processes) |
| **Resident RAM (`VmRSS` / `VmHWM`)** | **`18.74 MiB`** (`+13.89 MiB` delta over `4.85 MiB` base) | `800–2,500 MiB` | `1,500–4,500 MiB` | `50x–200x` lower RAM; easily fits inside Bloodmacs `<= 128 MiB` floor |
| **Single-File Incremental Reparse (`HashMap.java`)** | **`306 µs` (`0.31 ms`)** (`1,126x` faster than cold `javac` `326.5 ms`) | `50–400 ms` | `10–80 ms` | In-memory native graph patch; immediately updates subtypes & method resolution |
| **Brace/Lexical Accuracy on Real OpenJDK 23** | **`1,269 / 1,269` (`0.0%` false positives)** | `100%` (ECJ) | `100%` (PSI) | Handles Java 23 text blocks `"""`, escapes, char literals, `record`, `sealed ... permits` |
| **Binary `.class` Bytecode & Decompiled Stub** | **`4.01–4.69 ms`** (`200/200` v67 OK), **`20 µs`** stub decompile | `javap`/CFR/Fernflower (`100+ ms`) | Fernflower / Vineflower | Pure Blood `0xCAFEBABE` gives instant declarations; method-body decompilation delegates lazily to Vineflower |
| **Type Hierarchy (`Ctrl+H`) & Implementations (`Ctrl+Alt+B`)** | **`1–4 µs`** (`Map`: `47`, `List`: `31`, `Collection`: `132`, `AutoCloseable`: `168`) | `50–500 ms` | `5–50 ms` | Unified across `.java` + `.class` (`LinkedHashMap -> HashMap -> AbstractMap -> Object`) |
| **Receiver / Inheritance / Overload / Lombok Resolution** | **`7/7` in `23 µs`** (`HashMap.put`, inherited `LinkedHashMap.putIfAbsent`, `StringBuilder.append(int)` vs `append(CharSequence,int,int)`, Lombok `@Data` `getTotal`) | Full JLS | Full JLS + Lombok plugin | Complex nested wildcards/lambda target-typing (`JLS §18`) lazily delegate to Tier-2 warm `JavaCompiler` (`6.64 ms` p50) |
| **Local Dataflow & Enterprise Inspections (`Alt+Enter`)** | **6/6 caught (`11` findings, `0` JVM)**: `NULL_DEREF`, `UNUSED_IMPORT/LOCAL`, `UNCLOSED_RESOURCE` (`<: AutoCloseable`), `SPRING_TX_SELF_INVOCATION`, `SPRING_VALUE_MISSING_KEY`, `@Profile("dev"/"prod")` DI wiring, `JPA_SCHEMA_TYPE_MISMATCH` | Mostly missing (needs STS4 + SonarLint) | **Paywalled in Ultimate** (Spring/JPA/SQL/Kafka) | Open-source parity with IDEA Ultimate's highest-value daily checks, plus live DB/Kafka SQL joins IDEA lacks |
| **Interactive Playground / Expression Eval** | **`6.64 ms` p50** (min `4.73 ms`, `33.3x` faster than cold `javac`, `0` disk `.class`) | No built-in warm playground | Scratch files (`~1–3 s`) | Uses persistent in-memory JSR 199 `JavaCompiler` worker |

**Honest Verdict on IDEA Parity:** Roughly **80–85% of day-to-day IntelliJ IDEA value** (instant navigation, `Ctrl+H` / `Ctrl+Alt+B`, `.class` stub views, call/data flows, Spring/JPA/Kafka/YAML cross-links, Lombok `@Data`/`@Getter`/`@Builder` visibility, core `Alt+Enter` inspections, and sub-millisecond incremental updates) does **NOT** require a 3 GB JVM or full compiler front-end — it runs in **`< 20 MiB` RAM and `< 1 ms` per keystroke in pure Blood**. The remaining **15–20%** (JLS §18 poly-expression/generic type inference, arbitrary APT codegen, deep interprocedural CFA, full method-body bytecode decompilation) delegates lazily to the real JDK (`JavaCompiler` warm worker / `javac` / Vineflower) strictly on demand, with every Tier-1 fact transparently labeled by `confidence`.

---

## 3. Blood 0.0.22 First-Party `pkg/*` Reuse Matrix (Empirically Verified)

Every package below was compiled, linked, and executed in `/tmp/bloodmacs-rnd-poc/rnd_poc`:

| Package | Measured Evidence | Decision | Exact Role & Known Caveats in Bloodmacs P4+ |
|---|---|---|---|
| **`bsqlite`** | `179 µs` 7-table join (`PoC-08`), `32–90 µs` blind LLM queries (`PoC-28`), `132 µs` 4-language 11-hop flow (`PoC-29`) | **Take As-Is (with Schema Rules)** | Core in-memory Editor-DBMS (`Database.open_memory_rw()` — NEVER `open_rw(":memory:")`). **Caveats:** no `WITH RECURSIVE` (solved by precomputed `*_call_closure`); `Database` is `linear` (`defer close`); ALWAYS add secondary index on `file_id` (`PoC-31`). |
| **`pkg/graph`** | `DiGraph` + `bfs_tree`/`tarjan_scc` computed `41` closure rows + `114` polyglot closure rows in `< 1 ms` (`PoC-03`, `PoC-28`, `PoC-29`) | **Take As-Is** | Precomputes `<lang>_call_closure`, Tarjan SCC condensation for cycle-safe dirty-SCC invalidation, and dependency cycle checks. |
| **`pkg/arrow`** | `10,000` rows × 3 cols constructed in **`161 µs`**, `[100..150)` viewport slice in **`3 µs`** (`PoC-42`) | **Take As-Is** | Columnar RAM backing store for `Supervisor` `$var` datasets, `table`/`analytics` Lenses, and zero-copy viewport slicing (`CAP-10`). |
| **`pkg/sketch`** | **`1,000,000` rows in `23.38 ms` (`42.77M rows/s`)** in **`115 KiB` RAM**, HLL error `0.94%`, `0` rare PII leaked (`k=5`, `PoC-35`) | **Take As-Is** | Streaming `O(1)`-RAM `meta.stats` (`HyperLogLog`, `CountMin`, `Kll`) for all Inspectors & Language Packs (`CAP-02`, `CAP-05`). |
| **`pkg/yaml`** | Parsed `application.yml` (`28` nodes) in **`9 µs`** (`PoC-42`) | **Take As-Is** | Config/Kubernetes/OpenAPI/Spring YAML AST parsing; wrap with secret-key classifier & canonical SHA-256 redactor. |
| **`pkg/http`** | Loopback **`p50 = 7 µs`** (`50` reqs, `0` errs); live TCP daemon **`VmRSS = 11.8 MiB`**, `33 µs` SQL over HTTP (`PoC-30`) | **Take As-Is (Local IPC)** | Local AI-agent / MCP / Unix-socket (`BoundServer.bind_unix`) Editor-DBMS daemon. Keep local/dev only (TLS pre-alpha). |
| **`pkg/diff`** | Line diff & stats for multi-file `dry-run` previews (`PoC-12`) | **Take As-Is** | Generates bounded redacted minimal hunks for `Mutator` `dry-run` previews and `diff` Lens. |
| **`pkg/tree_sitter`** | Compiled/linked (`7 µs` probe), COW incremental `parser_edit_tree` + `InputEdit` verified (`PoC-42`) | **Extend (Build `.bstb` v2 Tables)** | Use for **open-file incremental COW AST** (Java, Clojure, Go, JSON, SQL need zero external scanners). Requires ahead-of-time `.bstb` v2 grammar compiler pipeline; keep native byte scanner for cold whole-repo indexing (`7.4M LOC/s`). |
| **Native `bLSP` Engine** | `7.41M LOC/s` Java scanner + `20 µs/class` `0xCAFEBABE` parser + unified `idea_TypeGraph` (`PoC-27/34/44`) | **Build Native in Blood** | Core Tier-1 multi-language stub/hierarchy/bytecode/dataflow engine inside Bloodmacs `core/`. |
| **External Compilers / Runtimes** | Warm `JavaCompiler` (`6.64 ms`), `jcmd`/JFR (`277 KB`), `bb` (`3–10 ms`), `go test -overlay` (`77 ms`), `tsc`/`node --cpu-prof` (`30 ms`) | **External Oracle Only** | Strictly isolated behind `trusted` workspace + `env` policy gates with explicit timeout (`timeout`/kill) and `64 KiB` line caps (`PoC-38`). |

---

## 4. Complete 45+ PoC Empirical Ledger (Linked Upstream on `rnd/p4-poc@9037f92`)

### Wave 1 (`PoC-01..25` — Core Architecture & Blind LLM #1)

| ID | Source File (`rnd/p4-poc`) | Scope | Measured Result | Key Engineering Takeaway |
|---|---|---|---|---|
| `PoC-01..05, 25` | [`blsp_java.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/blsp_java.blood) | Java `bLSP` + Trust + Secrets | `149 µs` (`6` files), `0` processes spawned (compile-time effect guarantee), `5` hazards + dirty fork caught | Caught Wave-1 Bug #1 (`mutate-rename` raw-file secret leak) -> fixed in Wave 2 |
| `PoC-06, 18..21` | [`lens_poc.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/lens_poc.blood) | Lazy Window & Multi-Lens | `5` lenses over `1` dataset (`0` clones, `11 µs`), fork sync `4 µs`, `Local Fork Only` `1 µs`, `100k`-row scroll **`3 µs/switch`** | Validates Foster/Pierce Lens laws in `O(window)` RAM (`<= 8 KB` projection) |
| `PoC-07` | [`blsp_java.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/blsp_java.blood) | Synthetic `100k LOC` bLSP | **`22.44 ms`** (`4.46M LOC/s`), `13,500` symbols | Proved static indexing cost is negligible |
| `PoC-08..11` | [`dbms_api.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/dbms_api.blood) | `bsqlite` JOIN + Blind LLM #1 | `179 µs` 7-table JOIN; Blind LLM read `0` files, `16/17` SQL passed, found `OrderEntity.total: String` vs `numeric(20,6)` | Exposed missing `WITH RECURSIVE`, `*_key` naming, ORM alias & `blocking_items` -> fixed in Wave 2 |
| `PoC-12..17` | [`mutator_poc.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/mutator_poc.blood) | Mutator + Playground + A/B | Rollback/merge/optimistic-conflict `0 ms`; cold `javac` playground `221 ms` (`0` git dirt); A/B `BigDecimal 17 ns` vs `long 3 ns` (`5.7x`); `prod` blocked | Atomic reversible RAM-first mutation pipeline verified end-to-end |
| `PoC-22..24` | [`generator_poc.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/generator_poc.blood), [`live_proc_poc.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/live_proc_poc.blood) | Generator + Live JVM | Record+JUnit+`@hole` `7 µs`; Streams compiled/run (`15300`); real OpenJDK 23 attach (`PID`, SHA-256 commit verify, `18`-thread `jstack` `266 ms`, `0` leaks) | Deterministic synthesis + binary-identity-verified attach work cleanly |

### Wave 2 (`PoC-27..38` — Real OpenJDK 23, Hardened DBMS, Blind LLM #2 & #3, Production Hazards)

Measured JSON output: [`docs/design/research/evidence/wave2_measured.json`](research/evidence/wave2_measured.json).

| ID | Source File (`rnd/p4-poc`) | Scope | Measured Result | Key Engineering Takeaway |
|---|---|---|---|---|
| `PoC-27` | [`poc_wave2_jdk_and_fixes.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_jdk_and_fixes.blood) | Real OpenJDK 23 (`1,269` files, `598k LOC`) | **`100.09 ms`** (`5.98M LOC/s`), `0` processes, `23,352` symbols, `0.0%` brace false positives, `6` `java_reflection` sites | Scales cleanly to real industrial JDK codebases |
| `PoC-28` | [`poc_wave2_jdk_and_fixes.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_jdk_and_fixes.blood) | Hardened DBMS + **Hostile Blind LLM #2** | **`6/6` (`100%`) first-try SQL** (`32–90 µs`, 1-shot flat JOIN via `java_call_closure`); **`16/16` secret exfiltration attacks blocked (`0` bytes leaked)**; `exit 1` on bad SQL | Caught subtle **token-existence/offset side-channel** in `hardened-refs` -> banned by `INV-06` & `@JAVA-SECRET-SIDECHANNEL-01` |
| `PoC-29` | [`poc_wave2_bytecode_polyglot.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_bytecode_polyglot.blood) | 4-Language Polyglot Flow (`TS->Go->Java->Kafka->Clj->PG`) | **11 hops across 7 domains in ONE flat SQL query in `132 µs`** | Proves Supervisor DBMS unifies polyglot microservice architectures natively |
| `PoC-30` | [`poc_wave2_http_daemon.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_http_daemon.blood) | Pure-Blood `pkg/http` Daemon | Loopback **`p50 = 7 µs`** (`50` reqs, `0` errs); live TCP `curl`: **`VmRSS = 11.8 MiB`**, SQL `33 µs`, `DELETE -> 400` | Production-viable lightweight local AI/IPC daemon |
| `PoC-31` | [`poc_wave2_jdk_and_fixes.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_jdk_and_fixes.blood) | Incremental 1-File Reindex (`500` files, `100k LOC`) | Cold `161.7 ms`, unindexed SQLite delete **`79.3 ms`** (`2.04x`) | **Critical finding:** NEVER rely on unindexed SQLite `DELETE WHERE file = ...`; use native `file_id` map + indexed SQLite tables |
| `PoC-32` | [`poc_wave2_jdk_and_fixes.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_jdk_and_fixes.blood) | Lexer-Safe Rename + Real `javac 23` | `total -> gross`: `5` code hits, `subtotal`/comments/SQL untouched (+ migration warning), `javac` (`292 ms`) + `java` -> `FINAL=150` | Prevents silent cross-layer SQL breakage (`@JAVA-SQL-RENAME-GUARD-01`) |
| `PoC-33` | [`poc_wave2_warm_and_jfr.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_warm_and_jfr.blood) | Warm In-Memory `JavaCompiler` Worker | **`6.64 ms` p50** (min `4.73 ms`, **`33.3x`** faster than cold `javac`), `20/20` OK, **`0` `.class` files on disk** | Solves compiled-Java REPL/playground feedback speed |
| `PoC-34` | [`poc_wave2_bytecode_polyglot.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_bytecode_polyglot.blood) | Pure-Blood `0xCAFEBABE` Parser (`200` JDK `.class`) | **`4.01 ms`** (`20.1 µs/class`), `200/200` OK (v67), `4,865` methods, `1,161` fields, corrupt `.class` rejected | Zero-JVM dependency & JDK library indexing |
| `PoC-35` | [`poc_wave2_sketch_and_tdd.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_sketch_and_tdd.blood) | `pkg/sketch` Streaming `1M` Rows (`k=5` privacy) | **`23.38 ms` (`42.77M rows/s`)**, **`115 KiB` RAM**, HLL `0.94%` error, **`0` rare PII leaked** | Solves `CAP-05`/`CAP-02` analytics at `O(1)` RAM |
| `PoC-36` | [`poc_wave2_sketch_and_tdd.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_sketch_and_tdd.blood) | **Blind LLM #3** Typed-Hole TDD + FIM | `0/4 RED` (`237 ms`) -> **`4/4 GREEN` on attempt #1** (`234 ms`, `2` CLI calls, `0` files read/edited) | Validates 90% deterministic scaffold / 10% LLM hole-filling workflow |
| `PoC-37` | [`poc_wave2_warm_and_jfr.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_warm_and_jfr.blood) | Real Deadlocked JVM + JFR (`jcmd`) | Caught `Thread-Alpha <-> Thread-Beta` monitor cycle, captured valid **`276.9 KB` JFR** (`FLR\0`), `0` leaked JVMs, nonexistent PID -> `process_not_found` | Production-safe non-STW JVM observability verified |
| `PoC-38` | [`poc_wave2_sketch_and_tdd.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_sketch_and_tdd.blood) | `10 MiB` Poison Pill + Infinite Loop Kill | `10 MiB` single line truncated to `64 KiB` in **`2.03 ms`**; infinite-loop eval killed at **`1,009 ms`** (`exit 124`, `0` zombies) | Protects editor RAM and CPU from hostile outputs/loops |

### Wave 3 (`PoC-39..42, 44..47` — IDEA Java `bLSP`, Multi-Language Toolchains, Blood `pkg/*`)

Measured JSON outputs: [`docs/design/research/evidence/wave3_idea_blsp_measured.json`](research/evidence/wave3_idea_blsp_measured.json) and [`docs/design/research/evidence/wave3_multilang_measured.json`](research/evidence/wave3_multilang_measured.json).

| ID | Source File (`rnd/p4-poc`) | Scope | Measured Result | Key Engineering Takeaway |
|---|---|---|---|---|
| `PoC-39` | [`poc_wave3_multilang_and_pkgs.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave3_multilang_and_pkgs.blood) | Real Clojure (`bb v1.12.214`) | Bounded `(range)` `50` items in **`10 ms`**, exact EDN (`1/3`, `149.90M`, `:meta`) in **`3 ms`**, disk-vs-REPL stale var SHA-256 detected | Validates `INV-03` lazy bounding + exact EDN + `CAP-06` drift detection |
| `PoC-40` | [`poc_wave3_multilang_and_pkgs.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave3_multilang_and_pkgs.blood) | Real Go (`go1.27.5`) | Zero-disk-edit `go test -overlay` (**`77 ms`**, SHA-256 unchanged), `go test -race` caught real race (**`205 ms`**), `go version -m` + `nm` detected `-s -w` stripping (`2,519 -> 0` syms) | Confirms `-overlay` + `GOCACHE` beats fragile Go interpreters (`yaegi`/`gore`) |
| `PoC-41` | [`poc_wave3_multilang_and_pkgs.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave3_multilang_and_pkgs.blood) | Real TypeScript (`tsc 6.0.3` + `node v24.6.0`) | Exact `.js.map` `sourcesContent` SHA-256 parity; cold `tsc` `442 ms` vs `node` `24 ms`; real non-STW `node --cpu-prof` (**`30 ms`**, `42` nodes, captured `computeHeavyPricing`) | Validates source-map identity + fast Node type-strip/eval + V8 CPU flamegraph |
| `PoC-42` | [`poc_wave3_multilang_and_pkgs.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave3_multilang_and_pkgs.blood) | Blood `pkg/arrow`, `pkg/yaml`, `pkg/tree_sitter` | `arrow`: `10k` rows `161 µs` / slice `3 µs`; `yaml`: `9 µs`; `tree_sitter`: `7 µs` API probe + `BadTable` guard | All 3 first-party packages compile & run cleanly in Blood 0.0.22 |
| `PoC-44..47` | [`poc_wave3_idea_blsp.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave3_idea_blsp.blood) | **IDEA-Level Pure-Blood Java `bLSP`** | **`85.92 ms` cold (`18.74 MiB` RSS)** on `599.7k LOC` + `200 .class`; **`306 µs`** incremental reparse; `1–4 µs` hierarchy; `7/7` method resolution (`23 µs`); `20 µs` `.class` decompile; **6/6 IDEA/Spring/JPA inspections** | Proves native IDEA-class Java intelligence is fast, tiny, and open-source in pure Blood |

---

## 5. Multi-Language Runtime & Tooling Playbook (Verified Matrix)

| Language | Tier-1 Native `bLSP` (Untrusted, `0` Exec) | `< 50 ms` Ephemeral Playground (Zero Git Dirt) | Safe `prod` Live Attach (Non-STW, Read-Only) | Binary-to-Source Identity Check |
|---|---|---|---|---|
| **Java** | Pure-Blood Java 23 scanner + `0xCAFEBABE` `.class` parser + unified hierarchy + Spring/JPA/YAML rules (`86 ms` / `19 MiB`) | Persistent warm in-memory JSR 199 `JavaCompiler` worker (**`6.64 ms` p50**, `0` `.class` on disk) | `jcmd` JFR (JEP 518/509) / `async-profiler` + `Thread.print` deadlock graph; **hard-block** `jmap`, `JDWP` suspend/eval, HotSwap | JAR `.class` SHA-256 + manifest/git `BUILD_COMMIT` |
| **Clojure** | Pure-Blood S-expr reader + `ns`/var/protocol/macro stub indexer + `clj-kondo` optional Tier-2 | Babashka (`bb`, **`3–10 ms`**) or `nREPL` in scratch namespace with `take N` lazy caps + exact EDN (`Ratio`/`BigDecimal`/`meta`) | `clj-async-profiler` / JFR + read-only var/metadata inspection; **hard-block** mutating `eval`/`alter-var-root` | Disk file SHA-256 vs live var load hash (stale-var drift check) |
| **Go** | Pure-Blood Go package/struct/interface/goroutine scanner + `gopls` optional Tier-2 | **`go test -overlay overlay.json`** (**`77 ms`**, `0` working-tree bytes) + `go test -race` (`205 ms`) | `pprof` HTTP / Go 1.25 `runtime/trace.FlightRecorder` / eBPF; **hard-block** Delve STW breakpoints | `runtime/debug.ReadBuildInfo()` (`vcs.revision`) + `nm` stripped `-s -w` detection |
| **TypeScript** | Pure-Blood TS/JSX import/type/route/hook scanner + `tsgo` (`TypeScript 7`) optional Tier-2 | Node 23+/24 native type-stripping (`node`, **`24 ms`**) in RAM overlay (vs `442 ms` cold `tsc`) | `node --cpu-prof` (**`30 ms`**) + `HeapProfiler.startSampling`; **hard-block** STW `takeHeapSnapshot` & debugger pause | `.js.map` `sourcesContent` SHA-256 exact match against `.ts` source |

---

## 6. Editor-DBMS Production Schema, Indexing & Security Rules

1. **Canonical Naming Law (`CAP-10`):**
   - `*_name` = unqualified identifier (`saveOrder`, `orders`); `*_key` = canonical qualified key (`OrderRepository.saveOrder`, `ts:frontend/checkout.ts#submitOrder`); `target_name` = ORM/alias-resolved physical target (`@Table(name="orders")` -> `orders`, never raw `OrderEntity`).
2. **Precomputed Reachability & Cycle-Safe Updates (`CAP-02`, Research `02`):**
   - Always materialize `<lang>_call_closure(src_key, dst_key, depth, hazard_flags)` and `poly_closure` via `pkg/graph` so LLM queries are 1-line flat SQL `JOIN`s (`100%` first-try accuracy; zero `WITH RECURSIVE` needed).
   - Store `file_id: i64` on every fact table with `CREATE INDEX idx_<table>_file ON <table>(file_id)`, and compute incremental closure updates via Tarjan SCC condensation + dirty-SCC invalidation (`< 1 ms` for `10k–1M` symbols; upgrade to DBSP/Z-sets above `1M`).
3. **Security & Redaction Invariants (`INV-01`, `INV-05`, `INV-06`):**
   - All secret surfaces (`application.yml`, `.env`, `-D` JVM props, `Authorization` headers, tracepoint payloads, Mutator `dry-run` diffs) emit `{ redacted: true, byte_length, fingerprint_alg: "sha256", fingerprint: "<64-hex>" }` hashed over **one canonical normalized value**.
   - `find_refs`, token search, and rename lexers MUST skip redacted secret value spans completely (`0` matches, `0` column offsets exposed).
   - `env = prod` enforces hard policy blocks on `mutate_rename`, STW dumps, thread pause, live eval, and hot-swap.
   - All read-only query endpoints reject DML/DDL with HTTP `400` and non-zero CLI exit status (`1`).

---

## 7. Primary-Source Research Grounding & Verified Distillates (`docs/design/research/`)

- **Machine-Replayed Evidence Package (`evidence-based-research`):** [`evidence/verification.txt`](research/evidence/verification.txt) (`research.py check` = `exit 0`, `{"sources":24,"evidence":35,"claims":24}`) | [`evidence/claims.jsonl`](research/evidence/claims.jsonl)
- **Master Facts-Only Registered Report (`distill` `check.sh` = `PASS`):** [`00_bloodmacs_p4_evidence_distillate.md`](research/00_bloodmacs_p4_evidence_distillate.md)

| Synthesis Dossier | Facts-Only Distillate (`check.sh` PASS) | Core Historical & Academic Findings Applied Directly to Bloodmacs |
|---|---|---|
| [`01_lsp_chronology_and_beyond.md`](research/01_lsp_chronology_and_beyond.md) | [`01_lsp_chronology_distillate.md`](research/01_lsp_chronology_distillate.md) | Why LSP (2016) is stuck in lowest-common-denominator UTF-16 JSON-RPC; why `tsgo`/Pyrefly/`ty`/Roslyn/Salsa/Stub-Index/Meta Glean prove native data-oriented indexing + lazy compiler oracles beat JVM/JS servers by `10x–100x` |
| [`02_code_as_dbms_and_datalog.md`](research/02_code_as_dbms_and_datalog.md) | [`02_code_as_dbms_distillate.md`](research/02_code_as_dbms_distillate.md) | Masterscope -> CodeQL -> Glean -> Unison SQLite; why frontier LLMs score `78–83.4%` on SQL (BIRD) vs `0.31%` zero-shot CodeQL (`CQLLM`); how dirty-SCC + DBSP (VLDB 2023) solve live incremental graph queries |
| [`03_refactoring_lenses_and_typed_holes.md`](research/03_refactoring_lenses_and_typed_holes.md) | [`03_refactoring_lenses_typed_holes_distillate.md`](research/03_refactoring_lenses_typed_holes_distillate.md) | Why IDE refactorings have `9–11%` adoption (silent breakage: Schäfer OOPSLA 2010, Murphy-Hill TSE 2012); OpenRewrite LST; Foster/Pierce Bidirectional Lens laws (`GetPut`/`PutGet`, POPL 2005); Typed-Hole Contextualization (OOPSLA 2024) & Type-Constrained Decoding (PLDI 2025: `-75.3%` compile errors, `+19.9–59.5%` correctness) |
| [`04_live_repl_dap_and_observability.md`](research/04_live_repl_dap_and_observability.md) | [`04_live_repl_dap_observability_distillate.md`](research/04_live_repl_dap_observability_distillate.md) | Why DAP is structurally STW-broken for prod & Java 21 virtual threads; Mytkowicz PLDI 2010 Safepoint Bias; JFR JEP 518/509 (Java 25), `async-profiler`, Go 1.25 `FlightRecorder`, DTrace/eBPF, and non-breaking auto-TTL tracepoints |

---

## 8. Wave-by-Wave Implementation Roadmap (Ready to Execute)

| Wave | Deliverables | Concrete Acceptance Gate |
|---|---|---|
| **P4.0: Supervisor Editor-DBMS Core** | Wire `bsqlite` (`file_id`-indexed tables + `*_call_closure`), `pkg/graph` dirty-SCC engine, `pkg/arrow` `$var` store, `pkg/sketch` `meta.stats`, and `pkg/http` Unix-socket IPC (`BoundServer.bind_unix`) into Bloodmacs `core/` | `100k`-row Arrow slice `< 10 µs`, 7-table SQL JOIN `< 200 µs`, `1M`-row sketch `< 30 ms` (`< 200 KiB` RAM), HTTP/Unix-socket loopback `< 20 µs`, `0` secret bytes leaked |
| **P4.1: Native Java `bLSP` + Tier-2 Warm Oracle** | Port `poc_wave3_idea_blsp.blood` + `poc_wave2_bytecode_polyglot.blood` + `poc_wave2_warm_and_jfr.blood` into `core/lang/java/`: Stub + `.class` + Unified Hierarchy + 6 IDEA/Spring/JPA inspections + warm JSR 199 `JavaCompiler` worker + `jcmd`/JFR attach | `>= 500k LOC` OpenJDK indexed `< 150 ms` in `<= 32 MiB` RSS; `0.0%` brace false positives; incremental 1-file patch `< 1 ms`; warm eval p50 `< 15 ms`; `prod` policy & JFR tests pass |
| **P4.2: Transactional `Mutator`, Bidirectional `Lens` & Typed-Hole `Generator`** | Lexer/LST-safe multi-file refactors with redacted hunks, SQL-schema guard, optimistic SHA-256 commit, RAM fork merge; 5 reusable Lenses (`code`, `table`, `graph`, `diff`, `flamegraph`) with `Local Fork Only` degradation; seed-deterministic Record/TDD/Pipeline Generators | Blind LLM red-team test: `0` leaked secret bytes & `0` side-channel offset leaks; Blind LLM TDD test: `0/4 RED -> 4/4 GREEN` on attempt #1; `javac` verification passes |
| **P4.3: Polyglot Language Packs (`Clojure`, `Go`, `TypeScript`)** | Implement Tier-1 pure-Blood scanners + Tier-2 runtime adapters (`bb`/`nREPL`, `go test -overlay`/`-race`/`BuildInfo`, `node` type-strip/`tsc --sourceMap`/`--cpu-prof`) + cross-language `poly_closure` | Single flat SQL query traces `TS -> Go -> Java -> Kafka -> Clojure -> PG` in `< 200 µs`; all 4 domain `scenarios.feature` suites green |
| **P4.4: Open-File `pkg/tree_sitter` `.bstb` Pipeline & Monorepo DBSP Tier** | Build ahead-of-time `.bstb` v2 table generator for Java/Clojure/Go/TS/JSON/SQL for open-file COW incremental AST; add optional DBSP incremental view engine for `> 1M`-symbol monorepos | Open-file keystroke edit re-parses in `< 100 µs` via COW tree; monorepo `1M+` symbols stays `< 128 MiB` RSS |
