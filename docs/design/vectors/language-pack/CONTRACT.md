# Vector 6 Base Contract: Language Pack (`language-pack`)

- **Vector:** `language-pack`
- **Wave:** `Wave 1`
- **Status:** `Active`
- **Reusability:** `Language-Specific`

---

## 1. Purpose and Abstraction Boundary

A **Language Pack** makes a programming language a **first-class citizen source** inside Bloodmacs's unified **Editor-DBMS** architecture. Rather than gluing a fragmented zoo of sluggish, paywalled, or disconnected external plugins, each Language Pack unifies a language's three simultaneous worlds — **(1) static disk sources & dependencies**, **(2) unsaved in-memory `Lens` forks**, and **(3) live/executing runtime processes** (tests, REPL, debug targets, production services) — on top of Bloodmacs's four orthogonal layers (`Inspector`, `Mutator`, `Generator`, `Lens`) and the `Supervisor`'s local in-memory DBMS.

- **Dual-Consumer Design (Human vs AI Agent):**
  - **Human users** inspect, navigate, debug, profile, and sculpt code and live data through domain-blind reusable **Lenses** (`code`, `edn`, `table`, `graph`, `diff`, `flamegraph`, `analytics`).
  - **AI agents** do not consume visual Lenses. Every Language Pack Inspector publishes its typed, structured facts directly into the `Supervisor`'s local **in-memory DBMS**, turning the editor into a **deterministic live RAG over code, databases, brokers, containers, and running processes** queryable via structured QL (`SELECT` / `JOIN`), while all mutations execute explicitly through typed `Mutator` procedures, `Generator` scaffolds, and scoped `FIM` (Fill-In-the-Middle) or module-in-fork edits.
- **What a Language Pack owns:** project/toolchain discovery, cheap static indexing and Project X-Ray, lazy/background semantic and macro refinement, explicit parse/resolution uncertainty reporting, cross-domain external reference hints, structural and semantic refactoring procedures, policy-gated execution (build/test/REPL/debugger), ephemeral in-project playgrounds, speculative multi-variant forks, non-breaking live process attach, and deterministic code/test/fixture synthesis.
- **What a Language Pack NEVER owns:** visual UI themes/chrome, direct coupling to sibling Inspectors (cross-domain joins run in the `Supervisor`), autonomous AI production rollouts, or mandatory LLM runtime dependencies for core indexing/generation.

---

## 2. Canonical Lifecycle

```text
  Discover Project Root, Dialects & Toolchains (zero-config markers; Workspace Trust gate)
     │
     ▼
  Cheap Static Indexing & Project X-Ray (0 arbitrary code exec; disk + ram:// Lens forks)
     │   - Emit typed facts into Supervisor in-memory DBMS (symbols, refs, flows, I/O, config)
     │   - Flag unparsed files, unexpanded macros, and unresolved dynamic links honestly
     ▼
  Lazy / Background Semantic & Macro Refinement (trusted only; bounded RAM/CPU ceiling)
     │
     ├──► Read / Query (Human -> Lenses; AI -> QL SELECT/JOIN across code + DB + broker + infra)
     ├──► Synthesize via Generator (schemas, boundary fixtures, TDD harnesses, pipeline-to-code)
     ├──► Mutate via Mutator (typed refactors, FIM/module-in-fork, build/test/REPL, speculative A/B)
     └──► Live Process X-Ray (verify binary/commit match -> non-STW RO trace/flamegraph | dev RW)
     │
     ▼
  Clean Teardown (auto-remove tracepoints, cancel background workers, release runtime sessions)
```

---

## 3. Capability Slots (`CAP-01`..`CAP-10`)

Every language domain bundle under `language-pack` MUST map 100% of these slots (`Supported`, `Partial`, or `Not Applicable` with domain justification):

- **CAP-01: Zero-Config Discovery, Multi-Target Context & Workspace Trust** — Auto-detect project roots, build manifests, dependency graphs, SDK/runtime versions, polyglot boundaries, and active target dialects/profiles (e.g., `.cljc` `:clj`/`:cljs`/`:bb`, conditional compilation flags, framework profiles). Untrusted repositories MUST open strictly in read-only static mode with zero build-script, macro, or plugin execution until explicit trust elevation.
- **CAP-02: Cheap Static Indexing, Precomputed Call Closure & Deterministic Project X-Ray** — Build a fast, low-memory static symbol, reference, import, call, and dependency index over both disk files and unsaved `ram://` Lens forks. Maintain hot per-file symbol/type/hierarchy indices in native memory for sub-millisecond incremental single-file reparsing (`< 1 ms`), syncing into indexed (`file_id`) Supervisor DBMS tables so incremental edits never degrade to full-table scans. Emit a deterministic **Project X-Ray** (entrypoints, static call/I/O flows, precomputed transitive reachability table `<lang>_call_closure(src_key, dst_key, depth, hazard_flags)` so arbitrary-depth graph queries need no recursive SQL, config/secret surface distinguishing `definition` vs `reference`, dependency cycles, dead symbols, and `meta.stats`) into the Supervisor in-memory DBMS with zero LLM dependency.
- **CAP-03: Lazy/Background Semantic Refinement & Honest Unresolved Transparency (Mandatory NFR)** — Refine heavy semantics (macros, annotation processors, complex generics, bytecode decompilation, compiler diagnostics) lazily or in the background without blocking navigation. Every emitted record MUST carry an explicit `confidence` level (`exact`, `structural`, `runtime_observed`, `unresolved_dynamic`), and any unparsed file, unexpanded macro, reflection site, `cgo`/unsafe boundary, or dynamic query MUST be surfaced explicitly with both **what failed to parse/resolve** and **the exact downstream risk/impact** so neither human nor AI acts on silent false zeroes.
- **CAP-04: Cross-Domain Reference Hints (Supervisor-Orchestrated Joins)** — Emit typed external reference hints (`sql`/`table`, `broker_topic`, `http_route`, `config_key`, `service_endpoint`) containing `raw_expr`, `target_uri_hint`, normalized `target_name` (resolving ORM entity aliases such as `@Table(name="...")` into physical table names), and `resolution_status` so the Supervisor can join language facts with sibling Inspectors (`postgresql`, `kafka`, `docker-kubernetes`, `openapi-rest`) with zero direct Inspector-to-Inspector coupling.
- **CAP-05: Transactional Structural Refactoring & Dual Code-Write Model (`Procedures` + `FIM` / Module-in-Fork)** — Provide typed multi-file refactoring procedures (renaming symbols and language-native identifiers, moving declarations, changing signatures, safe delete returning exact `blocking_items` URIs on refusal, CI-exact formatting) that merge unsaved `Lens` RAM forks, preview bounded redacted `dry-run` diff hunks (never raw unredacted config files), guard external SQL column / API / config literal renames with explicit `cross_schema_migration_required` warnings rather than silently breaking upstream DB/API contracts, verify optimistic file hashes, and record chained rollback history. Support scoped `FIM` (Fill-In-the-Middle) and full module-in-fork writes verified in RAM before disk commit.
- **CAP-06: Policy-Gated Execution, Live REPL & Disk-vs-Runtime Drift Detection** — Execute builds, targeted/full test suites, interactive debugger controls, and live REPL evaluations (including first-class live-eval workflows for compiled languages) under environment-scoped policies (`local/dev` fast streaming execution with zero modal friction vs `staging/prod` hard confirmation/block gates). Maintain an ordered per-session evaluation journal and detect **Disk-vs-Live-Runtime Drift** (stale or orphaned in-memory definitions that diverge from disk sources).
- **CAP-07: Ephemeral In-Project Playground & Speculative Multi-Variant Forks** — Run rapid PoC experiments inside RAM `Lens` forks with full access to project types, libraries, and Supervisor `$var` data samples while writing `0` bytes to the repository working tree (`discard` cleanly or `promote` to real code/tests via `Mutator`). Support parallel speculative variants (`Variant A` vs `Variant B`) evaluated against tests, benchmarks, allocations, and static health before atomic commit of the winner.
- **CAP-08: Live Process X-Ray & Safe Production Intrusion** — Attach to running local, container, or remote processes with mandatory **binary-to-source identity verification** (VCS commit / `BuildInfo` / JAR class hash / `.js.map` source-map hash / ELF Build-ID) against the workspace, degrading explicitly on stripped binaries (`-s -w` / distroless containers). Expose strictly non-blocking `RO` observability (non-STW CPU/allocation/lock/goroutine `flamegraph`, event-loop/thread/pool state, live object snapshots, and rate-limited auto-TTL non-breaking tracepoints with secret redaction), while gating invasive controls (thread pause/step, live REPL eval, hot-swap) strictly behind `Mutator` environment policies.
- **CAP-09: Deterministic Synthesis (Schemas, Boundary Fixtures, TDD Scaffolds & Pipeline-to-Code)** — Synthesize seed-deterministic valid and adversarial boundary fixtures from language types/schemas, generate runnable TDD test suites with reused project helpers and explicit typed holes, and compile declarative data/service pipelines sculpted in the Supervisor DataLake into clean, idiomatic target-language code with zero mandatory LLM dependency.
- **CAP-10: Unified DBMS Catalog Projection & Live Invariant Pins** — Publish all structured outputs into the Supervisor in-memory DBMS under a strict canonical column convention (`*_name` = unqualified identifier, `*_key` = canonical qualified key across `symbols`, `endpoints`, `calls`, `call_closure`, and `io_ops`) supporting mandatory `[json, yaml]` lenses plus schema-valid `meta.lens_bindings` for visual Lenses (`code`, `diff`, `graph`, `flamegraph`, `table`, `tree`, `analytics`) while remaining directly queryable via QL for AI agents (returning non-zero error exit status on unsupported or rejected SQL). Support continuous background `Live Invariant Pins` (tests, cycles, allocations, latency, drift) with debounce and automatic stale-run cancellation.

---

## 4. Hard Invariants (`INV-01`..`INV-08`)

Every language domain spec's `scenarios.feature` MUST prove 100% of these invariants with `@INV-NN` tags:

- **INV-01: Untrusted Static-Only Gate (Zero Arbitrary Execution on Open)** — Opening an untrusted repository MUST execute `0` build scripts, macros, plugins, tests, or runtime hooks; only static read-only indexing runs until explicit Workspace Trust elevation.
- **INV-02: Honest Uncertainty & Zero Silent False Zeroes** — Unparsed files, syntax errors, unexpanded macros, reflection, or dynamic external target expressions MUST NEVER be silently omitted as `0` references or `0` issues; they MUST emit explicit `confidence` / `unresolved_dynamic` records and aggregate counts in `meta` stating the concrete impact.
- **INV-03: Safe Lazy & Bounded Value Inspection (`RO` Zero Side Effects)** — Inspecting live runtime values (lazy sequences, generators, streams, massive collections, or cyclic object graphs) in `RO` mode MUST bound realization to the active sample window, detect cycles, mark unrealized tails explicitly, and NEVER trigger unbounded or side-effecting evaluation silently.
- **INV-04: Zero Unconfirmed Disk/Prod Writes, Cross-Schema Rename Guard & Dirty-Fork Preservation** — Refactoring `dry-run` previews, speculative evaluations, and failed/conflicted commits MUST write `0` bytes to disk and `0` mutations to staging/production; multi-file refactors MUST merge or explicitly surface unsaved RAM `Lens` forks rather than silently overwriting user edits, and MUST NOT silently rewrite external SQL column or API contract literals without explicit cross-schema migration opt-in.
- **INV-05: Non-Breaking Production Process Safety & Binary-Identity Verification** — Live process attachment MUST verify running binary/commit identity against the workspace before mapping source locations (falling back to exact matching commit or decompiled source on mismatch); production profiles MUST block Stop-The-World dumps, thread suspension, live eval, and hot-swap by default, and enforce strict hit, byte, and auto-TTL ceilings on non-breaking tracepoints.
- **INV-06: Zero Secret Leakage (Including Mutator Previews & Token-Search Side Channels) & Full 64-Hex Redacted Fingerprints** — Credentials, tokens, auth headers, and secret config values captured from code configs, REPL frames, live tracepoints, **or Mutator `dry-run` / `diff` previews** MUST emit typed `redacted_secret` sentinels (`{ redacted: true, byte_length: uint64, fingerprint_alg: "sha256" | "hmac-sha256", fingerprint: "<64-hex>" }`) computed over one canonical normalized value with zero plaintext leakage, zero raw unredacted config-file dumps in diff responses, and zero truncated hashes. Token search / `find_refs` MUST completely exclude redacted secret value spans so neither token existence nor column offsets inside secrets can be probed via side-channel queries. Config rows MUST distinguish `definition` (value-carrying) from `reference` (placeholder key lookup).
- **INV-07: Zero Repository Pollution in Ephemeral Playgrounds & Speculative Forks** — Running ephemeral playground evaluations or speculative A/B variant comparisons MUST leave the repository working tree untouched (`0` untracked files, `0` modified tracked files) until an explicit `promote` or `commit` action is confirmed.
- **INV-08: Mandatory `[json, yaml]` Output, Valid Lens Bindings & Zero Cross-Inspector Coupling** — Every structured Language Pack capability MUST support `[json, yaml]` lenses with schema-valid `meta.lens_bindings` (never mixing incommensurable units on one chart or flamegraph) and MUST NEVER directly import or call another Inspector (all cross-domain joins flow through the `Supervisor`).

---

## 5. Resource Floor

- **Cheap static startup:** Static indexing and Project X-Ray over a `500k`-LOC repository MUST run incrementally on skeletons/signatures in bounded RAM (`<= 128 MiB` baseline target) without blocking interactive input or requiring a full compiler warmup.
- **Bounded semantic daemons:** Any external language compiler, analyzer, or REPL runtime MUST run under explicit memory and CPU ceilings with immediate cancellation and clean fallback to static mode (`degraded: static_only`) on crash or OOM.
- **Bounded live inspection & tracing:** Live collection inspection operates in `O(window)` memory with cycle protection; non-breaking production tracepoints enforce strict per-hit byte caps (`<= 64 KiB`), total hit caps, and mandatory auto-expiry TTLs (`<= 60 s` default) with automatic cleanup on disconnect.
- **Shared RAM/disk responsibility:** Temporary forks, fact stores, and delta rings live in Supervisor-managed RAM under the global host ceiling with optional disk snapshots.

---

## 6. Out of Scope / Deferred

- Visual editor shell chrome, color themes, typography, and keybinding onboarding profiles.
- Autonomous AI execution of production deployments, irreversible external mutations, or untrusted code without policy approval (governed by `ai-native` Wave 2 and `mutator`).
- Proprietary vendor-locked or paywalled language server protocols that prevent open-source standalone execution.
- Host editor internals and target implementation language syntax.

---

## 7. Domain Bounty Queue

Pick an open language slot in [`docs/design/backlog/`](../../backlog/README.md) (`<language>/{base,qol}_language-pack.yaml`) and submit the complete analytical bundle under `docs/design/domains/<language>/`:

| Domain Slug | Language & Ecosystem Scope (100% Coverage Target) | Real Competitors to Audit |
|---|---|---|
| `clojure` | Completed reference: JVM Clojure, ClojureScript, Babashka (`.clj`/`.cljs`/`.cljc`), `deps.edn`/`lein`/`shadow-cljs`, `clj-kondo`/LSP, `nREPL`/Socket REPL, `Malli`/`spec`, `Kaocha`, `clj-async-profiler`/JFR, Java interop | CIDER, Cursive, Calva, Portal / Reveal |
| `java` | Completed reference: Open-source enterprise Java pack: Maven/Gradle, JDK/bytecode decompiler, Spring/JPA/SQL/HTTP/Kafka cross-links, Lombok/APT lazy handling, JUnit/TestNG, JDWP, JFR/`async-profiler`, transactional refactorings | IntelliJ IDEA (Ultimate vs Community), VS Code + `jdtls` + STS4, `nvim-jdtls` / `lsp-java`, Eclipse / NetBeans |
| `go` | Completed reference: Go modules, workspaces, `go` toolchain, `gopls`, Delve DAP, `pprof` CPU/heap/goroutine flamegraphs, hybrid live REPL (`yaegi` + `-overlay`), table-driven test & interface synthesis, `-race` Live Invariant Pins | GoLand, VS Code Go, Neovim (`gopls` + `nvim-dap-go`), `yaegi` / `gore` |
| `typescript` | Completed reference: TypeScript/JavaScript monorepos (`pnpm`/`npm`/`bun`/`deno`), incremental type-checking, JSX/TSX, Vitest/Playwright, V8 CPU/heap profiling, fast playground eval, OpenAPI/GraphQL schema-to-code synthesis | WebStorm, VS Code (`tsserver`), Zed, Neovim (`vtsls` + `biome`) |
| `rust` | Cargo workspaces, `cfg` targets, `proc-macro` lazy background expansion, borrow/lifetime diagnostics, `cargo test`/`clippy`, `perf`/flamegraphs, warm shadow playground, speculative allocation A/B forks | RustRover, VS Code (`rust-analyzer`), Neovim, Helix |
| `python` | `uv`/`poetry`/`venv` auto-discovery, `ruff`/`pyright`/`ty`, `pytest`, interactive cells + Arrow/Parquet DataFrame inspection, `py-spy`/`sys.monitoring` live process X-Ray, Pydantic/dataclass synthesis | PyCharm, VS Code (`Pylance` + Jupyter), Marimo, Neovim |

> Complete golden reference examples: [`docs/design/domains/clojure/`](../../domains/clojure/), [`docs/design/domains/java/`](../../domains/java/), [`docs/design/domains/typescript/`](../../domains/typescript/), and [`docs/design/domains/go/`](../../domains/go/) (`base_language-pack.yaml`, `qol_language-pack.yaml`, `competitors.md`, `use-cases.md`, `scenarios.feature`). Open empty-file slots: [`docs/design/backlog/`](../../backlog/README.md).

---

## 8. Open Contract Questions

- `[GAP-01]` **Polyglot embedded-language injection ownership:** Define exact precedence when a host language file embeds another language (e.g., SQL inside Java/Clojure strings or GraphQL inside TypeScript) so both the host Language Pack and the embedded Inspector expose unified cross-domain links without duplicate diagnostics.
- `[GAP-02]` **Canonical declarative pipeline IR for multi-language code synthesis:** Define the minimal portable subset of Supervisor DataLake pipeline operations guaranteed to compile cleanly across all Tier-1 Language Packs (`clojure`, `java`, `go`, `typescript`, `rust`, `python`) without leaking host-runtime idioms.

---

## 9. Empirical Verification & Primary-Source Research Basis

- **Implementation Blueprint (45+ Blood 0.0.22 PoCs & Reuse Matrix):** [`docs/design/P4_IMPLEMENTATION_BLUEPRINT.md`](../../P4_IMPLEMENTATION_BLUEPRINT.md)
- **Upstream Executable PoC Suite (`rnd/p4-poc`, commit `9037f92`):** [`https://github.com/veschin/bloodmacs/tree/rnd/p4-poc`](https://github.com/veschin/bloodmacs/tree/rnd/p4-poc) ([`RND_TODO.md`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/RND_TODO.md), [`poc_wave3_idea_blsp.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave3_idea_blsp.blood), [`poc_wave2_jdk_and_fixes.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_jdk_and_fixes.blood), [`poc_wave2_bytecode_polyglot.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_bytecode_polyglot.blood), [`poc_wave2_warm_and_jfr.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_warm_and_jfr.blood), [`poc_wave2_http_daemon.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_http_daemon.blood), [`poc_wave2_sketch_and_tdd.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave2_sketch_and_tdd.blood), [`poc_wave3_multilang_and_pkgs.blood`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/rnd_poc/poc_wave3_multilang_and_pkgs.blood))
- **Machine-Replayed Evidence Ledger (`evidence-based-research` + `distill`):**
  - [`00_bloodmacs_p4_evidence_distillate.md`](../../research/00_bloodmacs_p4_evidence_distillate.md) — Master facts-only Registered Report (`24` primary sources, `35` verbatim quotes, `24` claims; `check.sh` PASS).
  - [`evidence/claims.jsonl`](../../research/evidence/claims.jsonl) & [`evidence/verification.txt`](../../research/evidence/verification.txt) — `research.py check` exit `0` verification & persisted measured JSON outputs.
- **Primary-Source Research Dossiers & Per-Axis Distillates:**
  - [`01_lsp_chronology_and_beyond.md`](../../research/01_lsp_chronology_and_beyond.md) / [`01_lsp_chronology_distillate.md`](../../research/01_lsp_chronology_distillate.md) — Chronology of LSP (1978–2026), barriers to replacement, Salsa/Red-Green/Scope & Stack Graphs, and `bLSP` synthesis.
  - [`02_code_as_dbms_and_datalog.md`](../../research/02_code_as_dbms_and_datalog.md) / [`02_code_as_dbms_distillate.md`](../../research/02_code_as_dbms_distillate.md) — Code-as-DBMS (Masterscope to CodeQL/Glean), IVM/DBSP, and SQL vs MCP/CodeQL for AI agents.
  - [`03_refactoring_lenses_and_typed_holes.md`](../../research/03_refactoring_lenses_and_typed_holes.md) / [`03_refactoring_lenses_typed_holes_distillate.md`](../../research/03_refactoring_lenses_typed_holes_distillate.md) — Refactoring failure rates, OpenRewrite LST, Bidirectional Lens laws, Hazel, and Type-Constrained FIM.
  - [`04_live_repl_dap_and_observability.md`](../../research/04_live_repl_dap_and_observability.md) / [`04_live_repl_dap_observability_distillate.md`](../../research/04_live_repl_dap_observability_distillate.md) — Live REPL/hot-reload, DAP limitations, Safepoint Bias, JFR/eBPF, and non-breaking snapshots.
