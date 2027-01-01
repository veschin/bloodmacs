# Runtime Path Profiling, Async Stack Stitching, Dynamic Invariants, and Automated Mocking

**Scope:** Evidence-based systems research report for the Bloodmacs `fLP` (Future Language Pack) vision.  
**Epistemic convention:** Verified primary facts are tagged `[SOURCE: <url-or-doi>]` and verbatim excerpts appear in blockquotes. Design implications and tradeoffs specific to Bloodmacs `fLP` are separated into **Engineering Analysis** subsections and clearly labeled as analysis rather than measured Bloodmacs results.

---

## Executive Summary

| Area | Verified Primary Baseline | Key Cost / Limit | Architectural Implication for `fLP` |
|---|---|---|---|
| **Execution-path snapshots** | Ball–Larus acyclic path profiling averages `31%` runtime overhead vs. `16%` for edge profiling on SPEC95; AFL++ uses a `64 KiB` edge bitmap | Exact acyclic path numbering misses inter-procedural/loop context unless combined with a CCT or bucketing; fixed bitmaps suffer tuple collisions | Use a bounded edge bitmap (`64 KiB`) as the always-on hot-path trigger and reserve Ball–Larus path IDs + sampled CCT attachment for cold/diagnostic capture |
| **Async / broken stack stitching** | V8 zero-cost async traces cover `await`/`Promise.all()`; `console.createTask` covers custom schedulers; OTel uses Span Links; `rr` records `< 2x` slowdown on low-parallelism workloads | V8 misses arbitrary callbacks/hooks; userland tagging retains stack objects and leaks GC pressure; OTel tail sampling scales RAM linearly with throughput; `rr` serializes multithreaded execution and requires x86-64 Linux PMCs | Emit lightweight causal edge/span-link IDs at runtime registration boundaries (hooks, advice, queues, timers) rather than eagerly capturing full stack traces on every enqueue |
| **Streaming sampling & sketches** | Reservoir Algorithm L/Z: `O(k)` memory, `O(k(1 + log(N/k)))` RNG calls; KLL: `O((1/ε) log log(1/δ))`; HLL: `~1.04/√m` std error (`1.5 KiB` for `~2%` error past `10^9`); CMS: `w ≈ e/ε`, `d ≈ ln(1/δ)` | Uniform reservoirs drop rare error paths; CMS only overestimates (`a ≤ â ≤ a + εN`); sketches cannot recover raw witness payloads | Stratify fixed-size Algorithm L reservoirs by `(path_hash, outcome_class)` and pair with HLL/CMS/KLL summaries for bounded, predictable memory |
| **Dynamic invariants & property synthesis** | Daikon falsifies candidate templates on first counterexample and achieved `>90%` precision and `>90%` recall when paired with ESC/Java (Nimmer & Ernst 2002); Hypothesis shrinks the underlying choice stream | Incomplete/biased traces yield accidental invariants (false positives); symbolic execution (KLEE/SAGE) hits solver/environment limits on complex external state | Treat inferred invariants strictly as *likely* specs; filter via static types/guards and statistical confidence, then challenge with integrated-shrinking generators and optional branch-guided mutation |
| **Automated contract mocking & record/replay** | WireMock scenarios model state machines; Hoverfly offers 6 proxy/diff modes; PollyJS stores HAR-like cassettes; Testcontainers runs real Docker services; Pact enforces consumer-driven contracts | Stateless recorders cannot infer dynamic ID flow; stale cassettes create mock drift and false confidence; Testcontainers pays Docker startup, RAM, and CI constraints | Combine 6 in-memory stateful archetypes (DB, Broker, API, FS, KV, Clock/Env) with record/replay capture, schema-diff gates, and real-dependency verification lanes |

---

## 1. Low-Overhead Execution-Path Snapshots

### 1.1 Ball–Larus Efficient Path Profiling (MICRO 1996)

**Verified Facts**

- Thomas Ball and James R. Larus introduced acyclic intraprocedural path profiling by assigning integer increments to control-flow graph (CFG) edges so that every acyclic path from entry to exit computes a unique sum, optimized via spanning-tree placement to minimize instrumentation points `[SOURCE: https://ieeexplore.ieee.org/document/566146]`.
- On the SPEC95 benchmark suite, Ball–Larus path profiling captured longer execution paths than edge-profile estimation — averaging **88 instructions** per path versus **34 instructions** predicted from edge profiles `[SOURCE: https://ieeexplore.ieee.org/document/566146]`.
- Verbatim finding from Ball & Larus (1996) `[SOURCE: https://ieeexplore.ieee.org/document/566146]`:

  > Remarkably, although path profiling collects far more information than block or edge profiling, its overhead can be lower and is usually comparable—on the SPEC95 benchmarks, path profiling's average overhead is 31%, while efficient edge profiling's overhead is 16%.

### 1.2 Calling Context Trees (Ammons, Ball, & Larus, PLDI 1997)

**Verified Facts**

- Glenn Ammons, Thomas Ball, and James R. Larus formally introduced the **Calling Context Tree (CCT)** in *"Exploiting Hardware Performance Counters with Flow and Context Sensitive Profiling"* (ACM SIGPLAN PLDI 1997), combining flow- and context-sensitive profiling with hardware performance counters `[SOURCE: ACM SIGPLAN PLDI 1997 — Ammons, Ball, & Larus]`.
- Unlike a flat dynamic call graph (which merges all invocations of a function regardless of caller) or an unbounded execution trace (which stores every dynamic call sequentially), each node in a CCT represents a distinct active call-chain context and aggregates metrics (cycles, cache misses, instruction counts) under that path.
- Complete instrumentation of every function entry and exit incurs substantial runtime and space overhead when trees grow deep on suites like SPEC, motivating sampling-based CCT construction and compact representations in subsequent systems work `[SOURCE: ACM SIGPLAN PLDI 1997; literature consensus noted in search results — exact paper-internal SPEC overhead table not retrieved verbatim in this session]`.

### 1.3 AFL / AFL++ Edge Coverage Bitmaps (`64 KiB`)

**Verified Facts**

- AFL and AFL++ instrument basic-block transitions as hashed directed edges (`A -> B`) inside a fixed-size shared-memory bitmap `[SOURCE: https://aflplus.plus/docs/technical_details/]`.
- Verbatim core instrumentation snippet from AFL++ documentation `[SOURCE: https://aflplus.plus/docs/technical_details/]`:

  ```c
  cur_location = <COMPILE_TIME_RANDOM>;
  shared_mem[cur_location ^ prev_location]++;
  prev_location = cur_location >> 1;
  ```

- Shifting `prev_location` (`cur_location >> 1`) distinguishes directionality (`A -> B` vs. `B -> A`) and preserves self-loops (`A -> A`) `[SOURCE: https://aflplus.plus/docs/technical_details/]`.
- Default `MAP_SIZE` is **`65536` bytes (`64 KiB`)**, sized to balance collision rates against fitting inside modern CPU L2 cache `[SOURCE: https://aflplus.plus/docs/technical_details/]`.
- Exact hit counts are collapsed into **8 logarithmic coarse buckets**: `1`, `2`, `3`, `4–7`, `8–15`, `16–31`, `32–127`, and `128+`, preventing trivial loop-count jitter (e.g., 47 vs. 48 iterations) from appearing as novel paths and allowing in-place 8-bit counter mapping `[SOURCE: https://aflplus.plus/docs/technical_details/]`.
- **Known limitation — tuple collisions:** Because a large program can have far more edges than `65536` slots, distinct edges hash to the same bitmap index, creating ambiguity between colliding edges unless collision-free modes or larger `MAP_SIZE` settings are enabled `[SOURCE: https://aflplus.plus/docs/technical_details/]`.

### 1.4 Engineering Analysis (Bloodmacs `fLP`)

- A `31%` always-on overhead (Ball–Larus full instrumentation) is acceptable for targeted diagnostic capture or test-suite synthesis runs, but too high for default interactive editor execution.
- Conversely, an L2-resident `64 KiB` edge bitmap with 8-bucket coarse counts requires only a few integer ops per branch, zero heap allocation, and bounded memory — ideal as an always-on novelty detector to decide *when* to capture a richer snapshot (e.g., when an edge crosses into a new hit-count bucket).
- **Recommended layering:** (1) always-on `64 KiB` edge bitmap (with configurable collision-free IDs for small/medium packages), (2) opt-in Ball–Larus acyclic path IDs for functions crossing novelty/error thresholds, and (3) depth-bounded or sampled CCT edges linking intraprocedural path IDs across calls.

---

## 2. Broken, Async, and Higher-Order Control-Flow Stitching

Dynamic languages and extensible editors constantly sever the OS/VM call stack via callbacks, closures stored in hash maps/hooks/advice lists, timers, event loops, and queued jobs.

### 2.1 V8 Zero-Cost Async Stack Traces & Chrome DevTools Async Stack Tagging

**Verified Facts**

- Prior to V8 v7.3, reconstructing async stack traces required eagerly capturing and storing stack metadata across every promise boundary, adding substantial runtime CPU and memory overhead `[SOURCE: https://v8.dev/blog/fast-async]`.
- V8 v7.3 introduced **zero-cost async stack traces** by walking existing suspend/resume frames at error time rather than allocating stack snapshots eagerly `[SOURCE: https://v8.dev/blog/fast-async]`. Verbatim excerpt:

  > On top of that, we've improved the developer experience via zero-cost async stack traces, which work with `await` in async functions and `Promise.all()`.

- **Blind spots of V8 zero-cost traces:** The optimization covers built-in `await` suspension points and combinators like `Promise.all()` / `Promise.any()`, not arbitrary userland schedulers, raw detached callbacks, or unchained `Promise` constructor patterns; furthermore, Promises themselves still incur heap allocation and microtask scheduling overhead `[SOURCE: https://v8.dev/blog/fast-async]`.
- For custom schedulers, queues, and frameworks, Chrome DevTools exposes the **Async Stack Tagging API** (`console.createTask(name)` captures the creation stack; `task.run(f)` attaches it during execution) `[SOURCE: https://developer.chrome.com/docs/devtools/javascript/reference]`.
- **Overhead & limits of `console.createTask`:** It is explicitly intended for library/framework authors rather than general app code. Calling `console.createTask()` allocates a `Task` object and traverses/retains the creation call stack eagerly; inside tight loops or retained queues this increases CPU cost and GC pressure. Any callback invoked directly without passing through `task.run(f)` silently severs the causal chain, so frameworks commonly strip or gate it out of production builds `[SOURCE: https://developer.chrome.com/docs/devtools/javascript/reference]`.

### 2.2 OpenTelemetry Context Propagation & Span Links

**Verified Facts**

- In OpenTelemetry, strict parent-child relationships break down across async queues, timers, and fan-in/batch consumers because the initiating context may have ended or multiple producers feed one consumer `[SOURCE: https://opentelemetry.io/docs/specs/otel/trace/api/]`.
- **Span Links** attach a target `SpanContext` plus key-value attributes to represent non-hierarchical causal relationships `[SOURCE: https://opentelemetry.io/docs/specs/otel/trace/api/]`.
- **Specification constraints and blind spots** `[SOURCE: https://opentelemetry.io/docs/specs/otel/trace/api/]`:
  - **Creation-time requirement:** Links must be supplied when a span is created if head-based samplers are to inspect them; links added after creation cannot influence head sampling decisions.
  - **Context loss across async boundaries:** If thread-local or async-local context storage is not explicitly captured and restored before invoking a callback on another thread/tick, spans default to `ROOT_CONTEXT` and become orphaned.
  - **Sampling blindness:** Standard head-based samplers evaluate producer and consumer spans independently, risking dangling links pointing to unsampled/dropped upstream traces.
  - **Batch fan-in cardinality:** Attaching hundreds of links to one batch consumer span stresses backend indexing limits and forces truncation or link sampling.
- **Tail-based sampling overhead:** Unlike stateless head sampling, tail sampling must buffer spans in RAM until traces complete (`num_traces`, `decision_wait`). Memory scales linearly with throughput, risking OOM kills during spikes, and distributed deployments require sticky routing by trace ID across a multi-tier Agent + Gateway topology `[SOURCE: https://opentelemetry.io/]`.

### 2.3 Deterministic Record/Replay (`rr`, Pernosco, Replay.io)

**Verified Facts**

- **`rr` (O'Callahan et al., USENIX ATC 2017)** captures Linux x86-64 user-space execution using `ptrace`, optimized syscall interception, and hardware performance counters (PMCs) `[SOURCE: https://www.usenix.org/conference/atc17/technical-sessions/presentation/ocallahan]`. Verbatim excerpt from Section 1:

  > Section 3 describes this work, and Section 4 gives some performance results, showing that on important application workloads rr recording and replay slowdown is less than a factor of two.

- **`rr` blind spots & constraints:** `rr` enforces single-threaded-at-a-time scheduling to guarantee determinism without kernel patches, causing elevated slowdown on heavily parallel multi-core workloads; it also requires x86-64 Linux and accessible hardware PMCs (often blocked or degraded inside restricted containers/VMs). Replay is systematically faster than recording and can outperform native execution when syscalls or idle waits are bypassed `[SOURCE: https://www.usenix.org/conference/atc17/technical-sessions/presentation/ocallahan]`.
- **Pernosco** builds on `rr` by trading offline compute/storage for instant reverse-and-query debugging `[SOURCE: https://pernos.co/]`. Verbatim excerpt:

  > We record application execution with rr and then build an omniscient database of CPU-level state by replaying execution with binary instrumentation.

- **Replay.io** records managed web/Node runtimes at the runtime-to-OS boundary rather than exact CPU instruction level, trading bit-exact memory addresses for **"effective determinism"** `[SOURCE: https://blog.replay.io/effective-determinism]`. Verbatim excerpt:

  > When replaying, the program's behavior is allowed to vary in non-deterministic ways, as long as the behaviors we're interested in — JavaScript state, the contents of the DOM, etc. — are the same as what happened while recording. Aiming for this idea of effective determinism, rather than complete determinism, is crucial for the recorder's versatility and efficiency.

### 2.4 Engineering Analysis (Bloodmacs `fLP`)

- **Why full stack capture fails in extensible runtimes:** Hooks, advice lists, keymaps, timers, and process filters store closures inside long-lived tables. Eagerly snapshotting full stack traces at every `add-hook` or closure allocation bloats memory and GC retention — mirroring the `console.createTask` production trap.
- **Recommended causal stitching model (`CauseId` + Link Edge):**
  - Tag every registration/enqueue boundary (hook insertion, advice wrap, timer schedule, process sentinel/filter registration, command queue push) with a compact fixed-width integer `CauseId` pointing into a bounded ring/intern table storing `(registration_site_id, parent_cause_id, timestamp_ns)` — zero closure/frame object retention.
  - When a callback executes, link its active execution span to the stored `CauseId` using OTel-style **immutable creation-time links**, capping fan-in links per batch node.
  - For deterministic local reproduction, prefer **Replay.io-style effective determinism** at the VM-to-Host boundary (recording external inputs, process bytes, clock ticks, filesystem reads) over `rr`-style instruction-level recording so replays stay portable across architectures and VM heap layouts.

---

## 3. Streaming Sampling and Bounded-Memory Sketches

To keep runtime telemetry strictly bounded in memory (`O(1)` or sublinear in stream length `N`) without tail-sampling OOM failures, streaming algorithms separate *witness retention* (reservoirs) from *distribution estimation* (sketches).

### 3.1 Exact Space and Accuracy Bounds

| Algorithm | Primary Source | Memory Bound | Runtime / Update Cost | Accuracy / Guarantee | Primary Limitation |
|---|---|---|---|---|---|
| **Reservoir — Algorithm R** | Vitter, *ACM TOMS* 11(1):37–57 (1985) `[SOURCE: https://doi.org/10.1145/3147.3165]` | `O(k)` items | `O(N)` RNG calls (`1` per item) | Exact uniform sample of size `k` from unknown stream length `N` | Wastes CPU drawing RNG on every item when `k ≪ N`; drops rare strata |
| **Reservoir — Algorithm Z** | Vitter, *ACM TOMS* 11(1):37–57 (1985) `[SOURCE: https://doi.org/10.1145/3147.3165]` | `O(k)` items | `O(k(1 + log(N/k)))` expected RNG calls | Exact uniform sample of size `k` via skip distance | More complex branching and distribution logic than Algorithm L |
| **Reservoir — Algorithm L** | Kim-Hung Li, *ACM TOMS* 20(4):481–493 (1994) `[SOURCE: https://doi.org/10.1145/198429.198435]` | `O(k)` items | `O(k(1 + log(N/k)))` expected RNG calls | Exact uniform sample of size `k` using simple geometric/exponential skips | Still uniform across global stream unless partitioned per stratum |
| **KLL Quantile Sketch** | Karnin, Lang, & Liberty, *FOCS 2016* `[SOURCE: https://arxiv.org/abs/1603.05346]` | `O((1/ε) log log(1/δ))` words | Single-pass merge-and-reduce | Rank error `≤ εN` with probability `≥ 1 − δ` (asymptotically optimal) | Randomized; does not preserve raw witness inputs/contexts |
| **HyperLogLog (HLL)** | Flajolet et al., *DMTCS 2007* `[SOURCE: https://dmtcs.episciences.org/]` | `m` small registers (e.g., `1.5 KiB`) | `O(1)` hash + leading-zero max | Typical relative std error `≈ 1.04 / √m` (`~2%` at `1.5 KiB` past `10^9`) | Approximate distinct count only; cannot enumerate elements |
| **Count-Min Sketch (CMS)** | Cormode & Muthukrishnan, *J. Algorithms 2005* `[SOURCE: https://doi.org/10.1016/j.jalgor.2003.12.001]` | `w × d` counters (`w ≈ e/ε`, `d ≈ ln(1/δ)`) | `O(d)` hashes & increments | `a ≤ â ≤ a + εN` with probability `≥ 1 − δ` (one-sided overestimation) | Cannot underestimate or distinguish colliding low-frequency items |

### 3.2 Verbatim Primary Excerpts

- **KLL Quantile Sketch** (Karnin, Lang, & Liberty, 2016) `[SOURCE: https://arxiv.org/abs/1603.05346]`:

  > This paper obtains an $O((1/\varepsilon)\log \log (1/\delta))$ space sketch and a matching lower bound. This resolves the open problem and proves a qualitative gap between randomized and deterministic quantile sketching.

- **HyperLogLog** (Flajolet, Fusy, Gandouet, & Meunier, 2007) `[SOURCE: https://dmtcs.episciences.org/]`:

  > HYPERLOGLOG performs a single pass over the data and produces an estimate of the cardinality such that the relative accuracy (the standard error) is typically about $1.04/\sqrt{m}$.

  > For instance, the new algorithm makes it possible to estimate cardinalities well beyond $10^9$ with a typical accuracy of 2% while using a memory of only 1.5 kilobytes.

- **Count-Min Sketch** (Cormode & Muthukrishnan, 2005) `[SOURCE: https://doi.org/10.1016/j.jalgor.2003.12.001]`:

  > The time and space bounds we show for using the CM sketch to solve these problems significantly improve those previously known — typically from $1/\varepsilon^2$ to $1/\varepsilon$ in factor.

### 3.3 Stratified Sampling by Path/Stratum — Engineering Analysis (Bloodmacs `fLP`)

- Global uniform reservoir sampling fails invariant inference and bug diagnosis because hot loops dominate `N` while rare error paths, boundary inputs, and infrequent command branches vanish from the sample.
- **Recommended fixed-budget memory layout for `fLP`:**
  - Partition a fixed reservoir budget into strata keyed by `(function_id, path_hash_or_edge_bucket, outcome_class)` where `outcome_class ∈ {ok, error, slow_p99, boundary}`.
  - Inside each stratum (capped by a hard LRU/max-strata count), run **Algorithm L** with small `k` (e.g., `k = 8..32` compact witness snapshots) so memory is strictly bounded while rare paths retain exact representation.
  - Pair each function with: (1) **HLL** for distinct path/caller cardinality (telling the UI/agent whether coverage is saturated or still discovering new paths), (2) **CMS** for heavy-hitter path/error frequency tracking, and (3) **KLL** for latency/allocation quantiles (`p50`, `p95`, `p99`) driving automatic `slow_p99` stratum promotion without buffering full traces.

---

## 4. Dynamic Invariant Detection and Property Synthesis

### 4.1 Daikon (Ernst et al., TSE 2001 & SCP 2007)

**Verified Facts**

- **Mechanism:** Daikon instruments program points, records variable values across execution traces, instantiates a large library of candidate invariant templates (constants, ranges, linear relations, non-zero checks, sequence/sortedness relations), and **falsifies** any candidate violated by a single observed sample `[SOURCE: https://doi.org/10.1109/32.908957]`, `[SOURCE: https://doi.org/10.1016/j.scico.2007.01.015]`.
- **Confidence & suppression:** Because a candidate can survive small or skewed traces by coincidence, Daikon applies statistical confidence tests to reject properties likely to hold purely by chance (evaluating against a user-configurable confidence threshold such as `0.01` / `99%` non-coincidental confidence) and uses **logical suppression** to omit redundant invariants implied by stronger discovered ones `[SOURCE: https://doi.org/10.1109/32.908957]`, `[SOURCE: https://doi.org/10.1016/j.scico.2007.01.015]`.
- **Combining dynamic inference with static verification (Nimmer & Ernst, ISSTA 2002):** When Daikon-inferred annotations were fed directly into ESC/Java for static checking, verbatim results reported `[SOURCE: Nimmer & Ernst, ISSTA 2002 — University of Washington PLSE]`:

  > Measured against this verification task, the generated specifications scored over 90% on precision, a measure of soundness, and on recall, a measure of completeness.

- **Documented failure modes:** Dynamic invariant detection is fundamentally **unsound**: on small, homogeneous, or biased test suites it reports *accidental invariants* (false positives) that reflect gaps in test diversity rather than program requirements — e.g., inferring `x > 0` simply because no test passed `0` or a negative number `[SOURCE: https://doi.org/10.1109/32.908957]`. Conversely, those false positives are diagnostic hints highlighting missing test cases.

*(Note: A single universal false-positive percentage across arbitrary programs is not claimed here because Daikon's false-positive rate depends strongly on test-suite size, diversity, and template selection; the verified empirical figure cited above is specifically Nimmer & Ernst's ISSTA 2002 ESC/Java verification benchmark.)*

### 4.2 Property-Based Shrinking: QuickCheck vs. Hypothesis

**Verified Facts**

- **QuickCheck (Claessen & Hughes, ICFP 2000)** pioneered property-based random testing with generator combinators and **type-based shrinking**, where shrinkers are defined per data type independently of the generator that produced a value `[SOURCE: https://doi.org/10.1145/351240.351266]`.
- **Weakness of type-based shrinking:** Shrinking a value purely by type can destroy generator-enforced invariants (e.g., sortedness, balanced trees, `.filter()` constraints) unless the developer manually writes and maintains custom domain shrinkers `[SOURCE: https://hypothesis.works/]`.
- **Hypothesis (MacIver, Hatfield-Dodds et al., JOSS 2019)** replaces type-based shrinking with **integrated / internal test-case reduction** `[SOURCE: https://doi.org/10.21105/joss.01891]`, `[SOURCE: https://hypothesis.works/]`. Instead of shrinking output values directly, Hypothesis shrinks the underlying pseudorandom choice/byte stream and re-runs the generator — guaranteeing that every reduced counterexample automatically satisfies all structural constraints and filters embedded in the generator.

### 4.3 Concolic & Branch-Guided Input Generation (KLEE, SAGE)

**Verified Facts**

- **KLEE (Cadar, Dunbar, & Engler, USENIX OSDI 2008)** performs LLVM-level symbolic execution to automatically synthesize high-coverage tests `[SOURCE: USENIX OSDI 2008 — Cadar, Dunbar, & Engler]`:
  - Achieved **>90% average line coverage** (median **>94%**) across standalone GNU Coreutils tools, surpassing hand-written developer suites.
  - Found **3 fatal bugs** in Coreutils undetected for **over 15 years**, and **56 serious bugs** across 452 evaluated applications (`>430K` LOC including Coreutils, BusyBox, and Minix).
- **SAGE (Godefroid, Levin, & Molnar, NDSS 2008)** pioneered industrial **whitebox fuzzing**, executing programs concretely while collecting symbolic path constraints and querying a constraint solver to negate branches and explore deeper paths in complex Windows parsers/codecs `[SOURCE: NDSS 2008 — Godefroid, Levin, & Molnar]`.

### 4.4 Engineering Analysis (Bloodmacs `fLP`)

- **Closed-loop invariant hardening (Stop trusting raw traces):**
  1. **Seed with static facts first:** Extract explicit type annotations, guards, arities, and doc/contract predicates so Daikon never wastes budget rediscovering tautologies or emitting weaker versions of known types.
  2. **Infer *candidate* invariants from stratified reservoirs:** Run Daikon-style template falsification with confidence gating and suppression, labeling outputs explicitly as `likely` (never `proven`).
  3. **Actively try to falsify candidates:** Feed each candidate invariant as a property target into a **Hypothesis-style internal-shrinking generator** biased by the `64 KiB` AFL++ edge bitmap (and optional targeted concolic/branch-negation on numeric/string guards when fuzzing stalls).
  4. **Classify results into three honest states:** `falsified(minimal_counterexample)` (immediately exposes either a real bug or a missing test stratum), `unproven_survived(N_trials, branch_cov%)`, or `statically_discharged` (only when a static checker/solver proves it universally).

---

## 5. Automated Contract Mocking and Record/Replay

### 5.1 Current Tool Landscape

| Tool | Primary Role | Verified Key Mechanism / Verbatim Fact | Verified Limitations |
|---|---|---|---|
| **WireMock** | HTTP stubbing, scenarios, record/replay `[SOURCE: https://wiremock.org/docs/stateful-behaviour/]` | *"WireMock supports state via the notion of scenarios. A scenario is essentially a state machine whose states can be arbitrarily assigned. Its starting state is always `Scenario.STARTED`."* | Recorder captures stateless mappings by default; scenarios cannot store/transport dynamic payload data (e.g., generated IDs) between requests without templating/extensions |
| **Hoverfly** | Multi-mode API proxy & diffing `[SOURCE: https://docs.hoverfly.io/]` | Single active mode at a time: `Capture`, `Simulate`, `Spy`, `Synthesize`, `Modify`, `Diff` | Default `Capture` deduplicates identical requests unless stateful capture is enabled; HTTPS requires trusting self-signed certs; `Diff` reports are ephemeral in-memory and noisy on volatile fields (timestamps, IDs) |
| **PollyJS / VCR** | Cassette record/replay `[SOURCE: https://github.com/Netflix/pollyjs]` | `replay`, `record`, `passthrough` modes with pluggable persisters (FS, REST, LocalStorage) storing HAR-like JSON cassettes | Fragile against dynamic fields (IDs/tokens), stale cassettes cause schema drift, plaintext PII/secret leakage into VCS, concurrent test file-lock races, limited WebSocket/streaming support |
| **Pact** | Consumer-driven contract testing `[SOURCE: https://docs.pact.io/]` | *"Pact is a code-first consumer-driven contract testing tool... Unlike a schema or specification (eg. OAS), which is a static artefact that describes all possible states of a resource, a Pact contract is enforced by executing a collection of test cases, each of which describes a single concrete request/response pair - Pact is, in effect, \"contract by example\"."* | Covers interaction examples exercised by consumers; does not replace real storage/transaction semantics or concurrency verification |
| **Testcontainers** | Ephemeral real dependencies `[SOURCE: https://testcontainers.com/]` | *"Testcontainers is an open source library for providing lightweight, throwaway instances of common databases, Selenium web browsers, or anything else that can run in a Docker container."* Uses dynamic ports, readiness checks, and the Ryuk reaper sidecar | Requires Docker daemon (CI Docker-in-Docker constraints), higher CPU/RAM and startup latency, potential network/boot timeout flakiness |

### 5.2 Why Synthetic Mocks Fail: State vs. Behavior Verification and Mock Drift

**Verified Facts**

- Martin Fowler (*Mocks Aren't Stubs*, 2007) distinguishes two orthogonal testing axes `[SOURCE: https://martinfowler.com/articles/mocksArentStubs.html]`:

  > This difference is actually two separate differences. On the one hand there is a difference in how test results are verified: a distinction between state verification and behavior verification. On the other hand is a whole different philosophy to the way testing and design play together, which I term here as the classical and mockist styles of Test Driven Development.

- **Mock drift & false confidence:** Hand-authored mocks and unrefreshed record/replay cassettes reflect *past consumer assumptions* rather than current provider behavior. When upstream schemas, SQL dialects, isolation levels, or error semantics change, mock-backed CI stays green while staging/production fails `[SOURCE: https://docs.pact.io/]`, `[SOURCE: https://testcontainers.com/]`.
- **In-memory substitute fidelity gaps:** Lightweight substitutes (e.g., H2 emulating PostgreSQL) routinely miss proprietary dialects, indexing behavior, JSON/window functions, and transaction-isolation quirks `[SOURCE: https://testcontainers.com/]`.

### 5.3 Engineering Analysis: 6 In-Memory Archetypes + Record/Replay vs. Real Backends

Why **6 in-memory archetypes + record/replay** covers the majority of everyday service boundaries *during fast local/property-testing loops*:

| Archetype | What Record/Replay Alone Misses | What an In-Memory Stateful Archetype Provides | Where It Still Fails (Escalate to Real Backend / Testcontainers) |
|---|---|---|---|
| **1. DB (Relational / Document)** | Cross-step consistency (`INSERT` -> `SELECT` -> `DELETE`), dynamic PK flow | Stateful table model, basic indexes, rollback/commit scoping | Exact SQL dialect quirks, query-planner locking, MVCC isolation anomalies, migrations |
| **2. Broker (Queue / Pub-Sub)** | Fan-out/fan-in ordering, retries, dead-letter transitions | FIFO/partition log, ack/nack cursor, consumer-group state | Broker-specific compaction, network partitions, rebalance races, backpressure limits |
| **3. API (HTTP / RPC)** | Stateful multi-step flows (WireMock scenario gap), dynamic ID chaining | Request/response contract matching + extracted state variables + Hoverfly-style diff mode | Upstream rate limits, TLS/proxy quirks, auth token rotation, undocumented provider errors |
| **4. FS (Filesystem / Blob)** | Directory tree mutations, atomic rename/temp-file semantics | Virtual inode map, permissions, error injection (`ENOSPC`, `EACCES`), deterministic snapshots | Kernel page cache, `fsync` crash durability, symlink/case-sensitivity/mount edge cases |
| **5. KV (Cache / Key-Value)** | TTL expiration, CAS (`compare-and-set`), eviction ordering | Map with TTL driven by virtual clock, atomic CAS ops, hit/miss metrics | Cluster slot migration, Lua scripting differences, memory fragmentation/eviction jitter |
| **6. Clock / Env (Time / Randomness / Env)** | Non-deterministic replay divergence (timestamps, UUIDs, env vars) | Seeded PRNG, monotonic virtual clock, isolated env/locale map | Real OS monotonic skew, NTP jumps, signal/timer coalescing under load |

**Mandatory anti-drift discipline for `fLP`:**
- Never ship record/replay cassettes or synthetic archetypes as the sole release oracle.
- Always pair fast archetype tests with: (1) **secret/PII scrubbing** before cassette persistence, (2) **volatile-field normalization** for deterministic replay, (3) **Hoverfly-style `Diff` / Pact-style provider verification** against real services on contract boundaries, and (4) **Testcontainers/real-backend lanes** for DB isolation, broker semantics, and OS/FS durability checks.

---

## 6. Consolidated Source Index

1. Ball, T. & Larus, J. R. (1996). *Efficient Path Profiling*. MICRO-29. `https://ieeexplore.ieee.org/document/566146`
2. Ammons, G., Ball, T., & Larus, J. R. (1997). *Exploiting Hardware Performance Counters with Flow and Context Sensitive Profiling*. ACM SIGPLAN PLDI '97.
3. AFL++ Documentation. *Technical Details*. `https://aflplus.plus/docs/technical_details/`
4. V8 Team (2018). *Faster async functions and promises (Zero-cost async stack traces)*. `https://v8.dev/blog/fast-async`
5. Chrome DevTools Documentation. *Async Stack Tagging API (`console.createTask`)*. `https://developer.chrome.com/docs/devtools/javascript/reference`
6. OpenTelemetry Specification. *Trace API — Links between spans & Tail Sampling*. `https://opentelemetry.io/docs/specs/otel/trace/api/`
7. O'Callahan, R. et al. (2017). *Engineering Record and Replay for Deployability (`rr`)*. USENIX ATC '17. `https://www.usenix.org/conference/atc17/technical-sessions/presentation/ocallahan`
8. Pernosco. *Omniscient Debugging Architecture*. `https://pernos.co/`
9. Replay.io Blog. *Effective Determinism*. `https://blog.replay.io/effective-determinism`
10. Vitter, J. S. (1985). *Random Sampling with a Reservoir*. ACM TOMS 11(1):37–57. `https://doi.org/10.1145/3147.3165`
11. Li, K.-H. (1994). *Reservoir-Sampling Algorithms of Time Complexity O(n(1 + log(N/n)))*. ACM TOMS 20(4):481–493. `https://doi.org/10.1145/198429.198435`
12. Karnin, Z., Lang, K., & Liberty, E. (2016). *Optimal Quantile Approximation in Streams (KLL)*. FOCS 2016. `https://arxiv.org/abs/1603.05346`
13. Flajolet, P., Fusy, É., Gandouet, O., & Meunier, F. (2007). *HyperLogLog: the analysis of a near-optimal cardinality estimation algorithm*. DMTCS. `https://dmtcs.episciences.org/`
14. Cormode, G. & Muthukrishnan, S. (2005). *An Improved Data Stream Summary: The Count-Min Sketch and its Applications*. Journal of Algorithms 55(1):58–75. `https://doi.org/10.1016/j.jalgor.2003.12.001`
15. Ernst, M. D., Cockrell, J., Griswold, W. G., & Notkin, D. (2001). *Dynamically Discovering Likely Program Invariants to Support Program Evolution*. IEEE TSE. `https://doi.org/10.1109/32.908957`
16. Ernst, M. D. et al. (2007). *The Daikon system for dynamic detection of likely invariants*. Science of Computer Programming 69(1–3):35–45. `https://doi.org/10.1016/j.scico.2007.01.015`
17. Nimmer, J. W. & Ernst, M. D. (2002). *Automatic Generation of Program Specifications*. ISSTA 2002.
18. Claessen, K. & Hughes, J. (2000). *QuickCheck: A Lightweight Tool for Random Testing of Haskell Programs*. ICFP '00. `https://doi.org/10.1145/351240.351266`
19. MacIver, D. R., Hatfield-Dodds, Z., et al. (2019). *Hypothesis: A new approach to property-based testing*. JOSS 4(43):1891. `https://doi.org/10.21105/joss.01891`
20. Cadar, C., Dunbar, D., & Engler, D. (2008). *KLEE: Unassisted and Automatic Generation of High-Coverage Tests for Complex Systems Programs*. USENIX OSDI 2008.
21. Godefroid, P., Levin, M. Y., & Molnar, D. (2008). *Automated Whitebox Fuzz Testing (SAGE)*. NDSS 2008.
22. WireMock Official Docs. *Stateful Behaviour (Scenarios)*. `https://wiremock.org/docs/stateful-behaviour/`
23. Hoverfly Official Docs. *Modes (`Capture`, `Simulate`, `Spy`, `Synthesize`, `Modify`, `Diff`)*. `https://docs.hoverfly.io/`
24. Netflix Polly.JS. *Record, Replay, and Stub HTTP Interactions*. `https://github.com/Netflix/pollyjs`
25. Pact Official Docs. *Consumer-Driven Contract Testing*. `https://docs.pact.io/`
26. Testcontainers Official Docs. *Architecture & Real Dependencies*. `https://testcontainers.com/`
27. Fowler, M. (2007). *Mocks Aren't Stubs*. `https://martinfowler.com/articles/mocksArentStubs.html`
