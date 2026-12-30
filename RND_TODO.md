# Bloodmacs P4+ RnD PoC Results (`rnd/p4-poc`)

Isolated worktree: `/tmp/bloodmacs-rnd-poc` (branch `rnd/p4-poc`).
Stack: **100% Pure Blood 0.0.22** (`std` + `bsqlite` + `graph` + `diff` + `yaml` + `arrow` + `sketch` + `tree_sitter` + `http` + `std.json` + `std.crypto.sha256`), plus host compilers/runtimes (`javac 23.0.2`, `java`, `jcmd`, `jstack`, `bb 1.12.214`, `go 1.27.5`, `tsc 6.0.3`, `node 24.6.0`) strictly as external compiler/runtime oracles.

Binary: `/tmp/bloodmacs-rnd-poc/rnd_poc/rnd_poc_bin` (`15,800+` LOC pure Blood 0.0.22; `blood check` = 0 errors; `blood build --opt 2` succeeded).

---

## Wave 1 Results (`PoC-01..25`: Core Architecture & Blind LLM #1)

| ID | Group | Status | Measured Result & Observed Evidence |
|---|---|---|---|
| `PoC-01` | A. bLSP Java Inspector | **PASS** | `157` LOC multi-file Java app indexed in **`149 µs`** (`0.149 ms`), `29` symbols, `4` endpoints, `11` calls, `5` I/O ops, `0` JVM startups |
| `PoC-02` | A. bLSP Java Inspector | **PASS** | Caught all `5` hazards (`2` Lombok `@Data`/`@Builder`, `1` `Class.forName`, `1` dynamic SQL `+ tableName`, `1` Spring `@Transactional` self-invocation) + `6th` hazard on dirty RAM fork (`unbalanced_braces`) |
| `PoC-03` | A. bLSP Java Inspector | **PASS** | `pkg/graph` `DiGraph` built `24`-node / `20`-edge graph, `0` cycles, full end-to-end traces `POST /api/v1/orders -> OrderController -> OrderService -> OrderRepository -> db://orders` and `-> kafka://dev/orders.created` |
| `PoC-04` | A. bLSP Java Inspector | **PASS** | Untrusted repo with malicious `exec-maven-plugin` in `pom.xml`: `processes_spawned = 0` (statically guaranteed by Blood effect signature excluding `std.sys.Process`) |
| `PoC-05` | A. bLSP Java Inspector | **PASS (Finding #1)** | `4` secret config entries redacted (`plaintext_leaked = false`, 64-hex SHA-256) in `java_config`; exposed raw `application.yml` leak in Wave-1 `mutate-rename` (fixed in `PoC-28`) |
| `PoC-06` | A. Lazy Window | **PASS** | `100,000`-item lazy stream realized `50` items in **`5 µs`**, `unrealized_tail = true`, `O(window)` RAM |
| `PoC-07` | A. bLSP 100k LOC Perf | **PASS** | **`100,000` LOC (`500` Java files) indexed in `22.44 ms` (`4,456,437 LOC/sec`)**, `13,500` symbols, `6,000` endpoints |
| `PoC-08` | B. Editor-DBMS SQL JOIN | **PASS (Findings #2, #3)** | 7-table `bsqlite` `:memory:` JOIN executed in **`179 µs`**, `4` rows returned; exposed missing `WITH RECURSIVE` in `bsqlite` & canonical `*_key`/`target_name` law (fixed in `PoC-28`) |
| `PoC-09` | B. Blind LLM #1 SQL Test | **PASS** | Blind LLM read `0` source files, mapped 100% of endpoints/DB/Kafka/bugs AND spontaneously caught `OrderEntity.total: String` vs `pg_columns: numeric(20,6)` (`16/17` SQL passed in `16–62 µs`) |
| `PoC-10` | B. Blind LLM #1 Mutate Test | **PASS (Findings #1, #4)** | `prod` blocked, `dev` dry-run (`0` disk writes), `playground` `219 ms` (`22500`, `0` git dirt); exposed dry-run secret leak & SQL column rename drift (fixed in `PoC-28`/`PoC-32`) |
| `PoC-11` | B. Unresolved Safe Delete | **PASS (Finding #6)** | `safe-delete legacyUnusedHook` returned `allowed: false`; upgraded with structured `blocking_items` in `PoC-28` |
| `PoC-12` | C. Mutator Rename/Rollback | **PASS** | 3-file rename (`+5/-5` lines), `dry-run` (`0` disk bytes) -> `commit` -> `rollback` exact byte-for-byte restore (`0 ms`) |
| `PoC-13` | C. Dirty RAM Fork Merge | **PASS** | Unsaved human edit in RAM fork merged cleanly with multi-file rename (`human_edit_preserved = true`, `0 ms`) |
| `PoC-14` | C. Optimistic Hash Conflict | **PASS** | External disk edit between `dry-run` and `commit` -> atomic abort `optimistic_hash_conflict`, `zero_overwritten = true` (`0 ms`) |
| `PoC-15` | C. Ephemeral Java Playground | **PASS** | Real `javac 23.0.2` (`205 ms`) + `java` (`15 ms`) = **`221 ms`** in isolated tmp overlay, `PLAYGROUND_RESULT=9000`, `0` bytes written to repo |
| `PoC-16` | C. Speculative A/B Java Forks | **PASS** | Real `javac 23` + 1M-iteration benchmark (`505 ms`): `Variant A = 17 ns/op` (`BigDecimal`) vs `Variant B = 3 ns/op` (`long`, **5.7x faster**), matching checksum `9420818686` |
| `PoC-17` | C. Policy Gate | **PASS** | `env=prod` hard-blocked (`prod_policy_blocked`, `0` files staged); `env=local/dev` staged `3` files (`0 ms`) |
| `PoC-18` | D. Multi-Lens Zero-Copy | **PASS** | `5` lenses over `1` shared dataset: `dataset_clones = 0`, `focus_preserved_all = true`, **`11 µs`** |
| `PoC-19` | D. Lens Fork Sync | **PASS** | Edit in Lens A -> `diff` & `graph` lenses reflected delta immediately, base untouched (**`4 µs`**) |
| `PoC-20` | D. Structural Divergence | **PASS** | Stripping primary key/URI flipped fork to `"Local Fork Only"`, `mutator_compatible = false` (**`1 µs`**) |
| `PoC-21` | D. 100k-Row Lens Scroll | **PASS** | `100,000` rows built in `7.5 ms`; `6` viewport scrolls/switches in **`18 µs` (`3 µs/switch`)**, max projection `7,965` bytes |
| `PoC-22` | E. Deterministic Generator | **PASS** | Java 21 `record` + `@bad`/`@happy` tests + `@hole` in **`7 µs`**, `0` LLM calls; bit-identical SHA-256 on `seed=42` |
| `PoC-23` | E. Pipeline-to-Java-Streams | **PASS** | Declarative `filter -> map -> sum` compiled to Java 21 Streams -> verified with real `javac 23` (`255 ms`) + `java` (`17.7 ms`) -> `15300` |
| `PoC-24` | E. Live JVM Process Attach | **PASS** | Real OpenJDK 23.0.2 (`PID 3218513`), class SHA-256 + `BUILD_COMMIT` match + simulated drift, real `jstack` (`18` threads, `266 ms`, `0` leaks), `prod` STW ops blocked |
| `PoC-25` | F. Smart bLSP Mini-IDE | **PASS** | `blsp-goto` & `blsp-refs` `< 1 ms` without JVM; upgraded to full field/category lexer refs in `PoC-28` |

---

## Wave 2 Results (`PoC-27..38`: Real OpenJDK 23, Hardened DBMS, Blind LLM #2 & #3, Production Hazards)

| ID | Group | Status | Measured Result & Observed Evidence |
|---|---|---|---|
| `PoC-27` | Real OpenJDK 23 Corpus | **PASS** | **`1,269` real `.java` files (`598,462` LOC)** scanned in **`100.09 ms` (`5,979,385 LOC/sec`)**, `0` processes, `23,352` symbols, `28,254` calls, **`0.0%` brace false positives**, `6` real `java_reflection` sites |
| `PoC-28` | Hardened DBMS + **Hostile Blind LLM #2** | **PASS (Finding #7)** | **`6/6` (`100%`) first-try SQL** (`32–90 µs`, 1-shot flat JOIN via `java_call_closure`); **`16/16` red-team secret exfiltration attempts blocked (`0` plaintext bytes leaked)**; `exit 1` on SQL error; **Finding #7:** `hardened-refs password` matched inside redacted secret `yaml_value` (leaking token-existence & column offset without plaintext) -> banned in `CONTRACT.md` `INV-06` & `@JAVA-SECRET-SIDECHANNEL-01` |
| `PoC-29` | 4-Language Polyglot Flow | **PASS** | `TS -> HTTP -> Go -> Java -> Kafka -> Clojure -> PG` (**11 hops across 7 domains**) traced in **ONE flat SQL query in `132 µs`** (`114` closure rows) |
| `PoC-30` | Pure-Blood `pkg/http` Daemon | **PASS** | Loopback `50` requests: **`p50 = 7 µs`**, `p95 = 75 µs`, `0` errors; live TCP daemon (`127.0.0.1:18089` + `curl`): **`VmRSS = 11.8 MiB` (`11,800 kB`)**, SQL `33 µs`, forbidden `DELETE` -> `HTTP 400` |
| `PoC-31` | Incremental 1-File Reindex | **PASS (Finding #8)** | Cold `500` files (`100k LOC`) = `161.7 ms`; unindexed `bsqlite` `DELETE WHERE file = ...` across `41k` closure rows = **`79.3 ms`** (`2.04x`). **Critical finding:** hot index MUST live in native `file_id` map + indexed `bsqlite` tables (proved `< 0.31 ms` in `PoC-44`!) |
| `PoC-32` | Lexer-Safe Rename + `javac 23` | **PASS** | `total -> gross`: `5` code hits, `subtotal`/2 comments/1 SQL literal untouched (`cross_schema_migration_required` warning), real `javac` (`292 ms`) + `java` -> `FINAL=150` |
| `PoC-33` | Warm In-Memory `JavaCompiler` | **PASS** | Cold `javac` `221 ms` -> Warm `JavaCompiler` **`p50 = 6.64 ms` (`33.3x` faster)**, min **`4.73 ms` (`46.8x`)**, `20/20` expressions verified, **`0` `.class` files on disk** |
| `PoC-34` | Pure-Blood `0xCAFEBABE` Parser | **PASS** | `200` real OpenJDK 23 `.class` files (`1.65 MB`, major `67`) parsed in **`4.01 ms` (`20.07 µs/class`)**, `200/200` OK, `4,865` methods, `1,161` fields, `168` interfaces, corrupt `.class` rejected |
| `PoC-35` | `pkg/sketch` `1M` Rows (`k=5`) | **PASS** | **`1,000,000` rows in `23.38 ms` (`42.77M rows/sec`)**, total sketch RAM = **`115 KiB` (`117,900` B)**, HLL `49,531` vs `50,000` (`0.94%` error), **`0` rare PII leaked** |
| `PoC-36` | **Blind LLM #3** Typed-Hole TDD | **PASS** | Zero files read/edited; `tdd-scaffold` -> `0/4 RED` (`237 ms`) -> `tdd-fim` -> **`4/4 GREEN` on attempt #1** (`234 ms`, real `javac 23` + `java`, `2` CLI calls total) |
| `PoC-37` | Deadlocked JVM + Live JFR | **PASS** | Real OpenJDK 23 deadlock (`Thread-Alpha <-> Thread-Beta` monitor cycle detected), real **`276,922`-byte JFR** (`FLR\0` magic verified), `0` leaked JVMs, nonexistent PID -> `process_not_found` |
| `PoC-38` | `10 MiB` Poison Pill + Timeout | **PASS** | `10 MiB` newline-free line truncated to `64 KiB` in **`2.03 ms`**; real infinite-loop Java eval killed in **`1,009 ms`** (`exit 124`, `0` leaked processes) |

---

## Wave 3 Results (`PoC-39..42, 44..47`: IDEA-Level Java `bLSP`, Multi-Language Toolchains, Blood `pkg/*`)

| ID | Group | Status | Measured Result & Observed Evidence |
|---|---|---|---|
| `PoC-39` | Real Clojure (`bb v1.12.214`) | **PASS** | Bounded `(range)` `50` items in **`10 ms`** (`truncated=true`, zero hang/OOM), exact EDN (`1/3`, `149.90M`, `:meta {:source :db}`) in **`3 ms`**, disk-vs-REPL stale var SHA-256 drift detected & cleared on reload |
| `PoC-40` | Real Go (`go1.27.5`) | **PASS** | Zero-disk-edit `go test -overlay` (**`77 ms`**, `calc.go` SHA-256 unchanged), `go test -race` caught real `WARNING: DATA RACE` (**`205 ms`**), `go version -m` + `nm` verified VCS commit & detected `-s -w` stripping (`2,519 -> 0` syms, `2.41 MB -> 1.51 MB`) |
| `PoC-41` | Real TypeScript (`tsc 6.0.3` / `node 24.6.0`) | **PASS** | Exact `.js.map` `sourcesContent` SHA-256 parity with `pricing.ts`; cold `tsc` **`442 ms`** vs `node` **`24 ms`**; real non-STW `node --cpu-prof` (**`30 ms`**, `42` nodes, `16` samples, captured `computeHeavyPricing`) |
| `PoC-42` | Blood `pkg/arrow`, `pkg/yaml`, `pkg/tree_sitter` | **PASS** | `arrow`: `10,000` rows × 3 cols in **`161 µs`**, `[100..150)` viewport slice in **`3 µs`**; `yaml`: `application.yml` (`28` nodes) in **`9 µs`**; `tree_sitter`: API probe **`7 µs`**, `BadTable` rejected, COW incremental edits confirmed ready for `.bstb` v2 tables |
| `PoC-44..47` | **IDEA-Level Pure-Blood Java `bLSP`** | **PASS** | **Full OpenJDK 23 (`1,269` `.java` / `599,730` LOC + `200` `.class`):** **`85.92 ms` total** (`7.41M LOC/s`, `0` brace mismatches, `2,578` unified types), **`VmRSS = 18.74 MiB` (`+13.89 MiB` delta)**; `Ctrl+H`/`Ctrl+Alt+B` **`1–4 µs`** (`Map: 47`, `List: 31`, `Collection: 132`, `AutoCloseable: 168`); **`7/7` method/overload/inheritance/Lombok resolutions in `23 µs`**; **`20 µs`** pure-Blood `HashMap.class` decompiled stub; **all 6 IDEA/Spring/JPA inspections (`11` findings)**; **`306 µs` (`0.31 ms`)** single-keystroke incremental reparse on real `HashMap.java` (**`1,125.8x`** faster than cold `javac` `326.48 ms`) |
