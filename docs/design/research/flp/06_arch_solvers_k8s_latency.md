# Architectural Decomposition Solvers, Evolutionary Coupling & I/O-Bound Latency Modeling

**Target Vision:** Bloodmacs `fLP` (Future Language Pack)  
**Document Type:** Evidence-based primary-source research memo  
**Language:** English only  
**Local Snapshot Referenced:** `/home/veschin/work/bloodmacs/emacs/` (`HEAD` = `6e3df2a4b3e`, read-only)

> **Evidence Convention:** Every factual claim from external literature is tagged inline with `[SOURCE: <URL>]`. Verbatim excerpts are blockquoted directly from the referenced papers or official documentation. Interpretation, synthesis, and mapping to Bloodmacs `fLP` are strictly segregated into explicitly labeled **Engineering Analysis** blocks.

---

## Executive Summary

Automated software modularization and distributed reliability modeling converge on a single architectural fact: **static call-graph clustering alone systematically produces broken boundaries**. Verified literature demonstrates that graph partitioning must combine multiple orthogonal signals — structural dependencies, dynamic execution traces, shared mutable state (hyperedges), and Git co-change history — while isolating omnipresent utility hubs and respecting hard consistency/latency constraints.

On the runtime side, I/O-bound architectures (both distributed microservices and single-threaded UI hosts calling subprocesses) are governed by non-linear tail amplification (`1 - (1 - p)^N`), queueing saturation (`1 / (1 - rho)` in `M/M/c`), critical-path dominance across call DAGs, and multiplicative retry storms (`r^d` across `d` layers).

For Bloodmacs `fLP`, these findings support **one unified intermediate representation (IR)** — a weighted, attributed directed hypergraph enriched with runtime trace DAGs and VCS co-change edges — driving both **Emacs Lisp package/hook analysis** and **polyglot microservice/Kubernetes architecture analysis** without separate domain engines.

---

## 1. Software Modularization & Decomposition Solvers

### 1.1 Comparative Overview

| Solver / Method | Primary Signal(s) | Objective / Algorithm | Output | Key Limitation |
|---|---|---|---|---|
| **Bunch** (Mitchell & Mancoridis, 2006) | Static Module Dependency Graph (MDG) | Maximize **TurboMQ** via hill-climbing / genetic search | Flat/hierarchical module clusters | Static-only; sensitive to omnipresent utility hubs unless stripped |
| **Mono2Micro** (Kalia et al., 2021) | Dynamic business-use-case traces + static class references | Hierarchical clustering evaluated via BCP/BCS, ICP, IFN, NED | Microservice candidates aligned to business flows | Requires representative runtime traces; Java-focused evaluation |
| **ServiceCutter** (Gysel et al., 2016) | 16 Coupling Criteria (CC) over nanoentities & system specs | Weighted graph cutting (Girvan-Newman / Epidemic Label Propagation) | Candidate service cuts | Requires manual/semi-automated annotation of non-code criteria |
| **FoSCI** (Jin et al., 2021) | Dynamic execution traces | Hierarchical clustering into **functional atoms** + **NSGA-II** multi-objective search | Pareto frontier of microservice candidates | Trace coverage bias; ignores evolutionary VCS coupling |
| **Lattix DSM** (Sangal et al., 2005) | Static dependency adjacency matrix | Matrix partitioning + explicit **design rules** | Hierarchical subsystem matrix + conformance violations | Enforces architect intent; does not automatically infer runtime cost |
| **Leiden** (Traag et al., 2019) | General weighted graphs | Local moving + **refinement** + aggregation (CPM / Modularity) | Guaranteed well-connected communities | Standard modularity still suffers resolution limits; pairwise edges only |
| **KaHyPar / hMetis** (Schlag et al., 2022; Karypis & Kumar) | **Hypergraphs** (n-ary nets) | Multilevel direct $k$-way partitioning minimizing cut-net or connectivity ($\lambda - 1$) | Balanced $k$-way partition minimizing multi-block cut volume | Single scalar cut objective unless paired with Pareto / constraint layer |
| **Git Co-Change** (Mazlami et al., 2017; Tornhill / CodeScene) | Version control commit history (temporal/logical coupling) | Co-change graph clustering / commit-window correlation | Co-evolving file/module clusters & hidden dependency alerts | Noisy on bulk reformats, merge commits, and cross-cutting renames |

### 1.2 Verified Primary Evidence by Solver

#### Bunch & TurboMQ (Mancoridis et al., 1999; Mitchell & Mancoridis, 2006)
- **Primary Sources:** `[SOURCE: https://doi.org/10.1109/TSE.2006.31]` (IEEE TSE, Vol. 32, No. 3, pp. 193–208, March 2006); earlier ICSM 1999 conference paper and Brian S. Mitchell's 2002 Drexel Ph.D. dissertation.
- **Verified Formulation:** TurboMQ evaluates a partition of a Module Dependency Graph into $k$ clusters by summing per-cluster **Cluster Factors ($CF_i$)** balancing intra-cluster edges ($\mu_i$) against inter-cluster edges ($\epsilon_{ij}, \epsilon_{ji}$):

$$CF_i = \frac{\mu_i}{\mu_i + 0.5 \times \sum_{j \neq i} (\epsilon_{ij} + \epsilon_{ji})}, \qquad \text{TurboMQ} = \sum_{i=1}^{k} CF_i$$

- **Omnipresent Module Handling:** Mitchell & Mancoridis explicitly document preprocessing to prevent utility/library hubs from collapsing cluster boundaries `[SOURCE: https://doi.org/10.1109/TSE.2006.31]` (mirror documentation):

> "Bunch can automatically detect and remove omnipresent modules, which are modules that have an unusually large number of connections to the other modules in the system."

#### IBM Mono2Micro (Kalia et al., 2021)
- **Primary Sources:** `[SOURCE: https://doi.org/10.1145/3468264.3473915]` (ESEC/FSE 2021), `[SOURCE: https://arxiv.org/abs/2107.09698]`, replication artifact `[SOURCE: https://github.com/kaliaanup/Mono2Micro-FSE-2021]`.
- **Verified Mechanism & Metrics:** Mono2Micro combines static analysis with runtime execution traces mapped to distinct business use cases rather than relying solely on static code coupling. Decomposition quality is evaluated across four complementary quantitative metrics `[SOURCE: https://arxiv.org/abs/2107.09698]`:
  - **BCP / BCS** (Business Context Purity / Business Context Score): alignment of partitions with distinct business contexts/use cases.
  - **ICP** (Inter-Call Percentage): fraction of calls crossing partition boundaries.
  - **IFN** (Interface Number): number of interfaces/interaction points exposed or required between partitions.
  - **NED** (Non-Extreme Distribution): size balance check preventing degenerate partitions (e.g., one mega-monolith plus singleton classes).

#### ServiceCutter (Gysel et al., 2016)
- **Primary Sources:** `[SOURCE: https://doi.org/10.1007/978-3-319-44482-6_12]` (ESOCC 2016), open-access copy `[SOURCE: https://inria.hal.science/hal-01677614]`.
- **Verified Taxonomy:** ServiceCutter defines **16 Coupling Criteria (CC)** over fine-grained artifacts ("nanoentities") organized into four categories `[SOURCE: https://inria.hal.science/hal-01677614]`:
  1. **Cohesiveness:** Identity & Lifecycle Commonality, Semantic Proximity, Shared Owner, Latency.
  2. **Compatibility:** Structural Volatility, Storage Similarity, Content Volatility, Availability Criticality, Security Criticality.
  3. **Constraints:** Consistency Constraint (joint atomic/ACID updates), Consistency Criticality, Security Contextuality.
  4. **Communication:** Local Performance, Integration Style, Data Format, Security Constraint.

#### FoSCI (Jin et al., 2021)
- **Primary Sources:** `[SOURCE: https://doi.org/10.1109/TSE.2019.2910531]` (IEEE TSE, Vol. 47, Issue 5, May 2021), repository `[SOURCE: https://github.com/wj86/FoSCI]`.
- **Verified Mechanism:** *"Service Candidate Identification from Monolithic Systems Based on Execution Traces"* groups execution traces via hierarchical clustering into minimal coherent units called **functional atoms**, then applies **NSGA-II** (Non-dominated Sorting Genetic Algorithm II) multi-objective optimization to search the Pareto trade-off frontier across competing structural/functionality objectives `[SOURCE: https://doi.org/10.1109/TSE.2019.2910531]`.

#### Lattix DSM (Sangal et al., 2005)
- **Primary Sources:** `[SOURCE: https://doi.org/10.1145/1094811.1094824]` (OOPSLA 2005), MIT CSAIL PDF `[SOURCE: https://people.csail.mit.edu/dnj/publications/oopsla05.pdf]`.
- **Verified Verbatim Quotes** `[SOURCE: https://people.csail.mit.edu/dnj/publications/oopsla05.pdf]`:

> "The system is decomposed into a hierarchy of subsystems with the dependencies between the subsystems presented in the form of an adjacency matrix. The hierarchic decomposition allows a succinct definition of design rules to specify allowable dependencies."

> "A hierarchical structure obtained in part by such algorithms, and in part by input from the user, then becomes the basis for 'design rules' that capture the architect's intent about which dependencies are acceptable. The design rules are applied repeatedly as the system evolves, to identify violations, and keep the code and its architecture in conformance with one another."

#### Leiden vs. Louvain Community Detection (Traag, Waltman & van Eck, 2019)
- **Primary Source:** `[SOURCE: https://www.nature.com/articles/s41598-019-41695-z]` (*Scientific Reports*, 2019).
- **Verified Failure of Louvain:** Traag et al. prove that Louvain can yield arbitrarily badly connected and even internally disconnected communities; Leiden introduces a local refinement phase guaranteeing connected communities. Verbatim experimental finding `[SOURCE: https://www.nature.com/articles/s41598-019-41695-z]`:

> "In our experimental analysis, we observe that up to 25% of the communities are badly connected and up to 16% are disconnected."

#### Weighted Hypergraph Partitioning: KaHyPar & hMetis
- **Primary Sources:** `[SOURCE: https://arxiv.org/abs/2106.08696]` (Schlag et al., ACM JEA Vol. 27, Article 1.9, 2022), `[SOURCE: https://github.com/SebastianSchlag/kahypar]`, `[SOURCE: https://www.cs.umn.edu/~karypis/metis/hmetis/]` (Karypis & Kumar).
- **Verified Objective Functions:** In pairwise graph partitioning, a shared resource accessed by $m$ modules decomposes into a clique of $\binom{m}{2}$ edges, distorting cut cost. Hypergraph partitioning represents the shared resource as a single **hyperedge (net)** connecting all $m$ vertices. Verbatim excerpts from Schlag et al. (2022) `[SOURCE: https://arxiv.org/abs/2106.08696]`:

> "This paper considers the fundamental and intensively studied problem of balanced hypergraph partitioning, which asks for partitioning the vertices into $k$ disjoint blocks of bounded size while minimizing an objective function over the hyperedges. Here, we consider the two most commonly used objectives: the cut-net metric and the connectivity metric."

> "The connectivity metric additionally takes into account the actual number $\lambda$ of blocks connected by a net. By summing the $(\lambda - 1)$-values of all nets, one accurately models the total communication volume of parallel sparse matrix-vector multiplication and once more gets a metric that reverts to edge-cut for plain graphs."

#### Evolutionary / Change Coupling (Mazlami et al., 2017; Tornhill / CodeScene)
- **Primary Sources:** `[SOURCE: https://doi.org/10.1109/ICWS.2017.61]` (Mazlami, Cito & Leitner, ICWS 2017, *"Extraction of Microservices from Monolithic Software Architectures"*); CodeScene documentation `[SOURCE: https://codescene.io/docs/guides/technical/change-coupling.html]`.
- **Verified Definitions:** CodeScene defines three temporal/change-coupling signals — co-modification in the same commit, by the same developer within a time window, or referencing the same ticket ID. Verbatim excerpts `[SOURCE: https://codescene.io/docs/guides/technical/change-coupling.html]`:

> "Change Coupling means that two (or more) modules change together over time. Exploring the change coupling in our codebases often gives us deep and unexpected insights into how well our designs stand the test of time."

> "Change coupling in itself is neither good nor bad; it all depends on what modules that are coupled and for what reason they co-evolve. Hence, we recommend using change coupling to visualize the actual, logical dependencies in your codebase and compared this information to your architectural principles. Any deviations might indicate real problems."

**Engineering Analysis — Why Multi-Objective Pareto Beats Single-Scalar Solvers:**
No single objective simultaneously optimizes call locality, data ownership, team autonomy, size balance, and runtime latency. Combining KaHyPar's $(\lambda - 1)$ connectivity metric (for shared tables, global `defvar`s, and message topics) with Leiden's connectivity guarantee and an NSGA-II / Pareto front (following FoSCI) avoids hiding structural trade-offs inside arbitrary hand-tuned scalar weights. Crucially, following Lattix DSM, solver output should **propose** hierarchical partitions that become **explicit, versioned design rules** checked continuously against drift — not blindly execute destructive rewrites.

---

## 2. Documented Failures of Naive Graph Partitioning

### 2.1 Verified Failure Classes

1. **Hub / Utility Collapse ("Omnipresent Modules" / `shared-common`):**
   - High-fan-in utilities, logging, serialization, or foundational libraries connect across nearly all subsystems `[SOURCE: https://doi.org/10.1109/TSE.2006.31]`.
   - Without preprocessing/isolation, graph partitioners either pull unrelated domain modules into one giant cluster around the hub or isolate the hub into an unstable `common` bottleneck whose changes trigger fleet-wide rebuilds/deployments.
   - *Verified fix in literature:* Automatic detection and separation of omnipresent suppliers/clients prior to clustering (Bunch) `[SOURCE: https://doi.org/10.1109/TSE.2006.31]`, paired with explicit size-balance checks such as NED (Mono2Micro) `[SOURCE: https://arxiv.org/abs/2107.09698]`.

2. **Shared Mutable Data & Distributed Monoliths ("Data Gravity"):**
   - Taxonomies and empirical microservice reversal studies document that splitting application code while retaining a **shared database** creates tight coupling, distributed transaction bottlenecks, and integrity risks — yielding a *distributed monolith* rather than independently scalable services `[SOURCE: https://doi.org/10.1016/j.jss.2020.110868]` (Abdellatif et al., JSS 2021); `[SOURCE: https://doi.org/10.48550/arXiv.2308.15281]` (Su, Li & Taibi, *"Back to the Future: From Microservice to Monolith"*, 2023).
   - ServiceCutter explicitly models this via its **Consistency Constraint** criterion (nanoentities requiring atomic ACID modification must not be split across a network boundary) `[SOURCE: https://inria.hal.science/hal-01677614]`.

3. **Ignoring Temporal / Evolutionary Coupling:**
   - Static call graphs cannot detect two modules that share zero direct imports yet co-change in nearly every feature commit (e.g., copy-paste clones, dual schema definitions, protocol producers/consumers, config + code pairs) `[SOURCE: https://codescene.io/docs/guides/technical/change-coupling.html]`, `[SOURCE: https://doi.org/10.1109/ICWS.2017.61]`.

4. **Dynamic / Hidden Edges Invisible to Static ASTs:**
   - Static dependency extraction misses reflection, dependency injection, event buses, message queues, hooks, and runtime advice — motivating trace-driven approaches like Mono2Micro `[SOURCE: https://arxiv.org/abs/2107.09698]` and FoSCI `[SOURCE: https://doi.org/10.1109/TSE.2019.2910531]`, alongside VCS co-change `[SOURCE: https://codescene.io/docs/guides/technical/change-coupling.html]`.

5. **Disconnected / Badly Connected Clusters (Louvain Bug):**
   - Naive modularity maximization with Louvain can place disconnected components into the same community (up to 16% disconnected, up to 25% badly connected in Traag et al.'s experiments) `[SOURCE: https://www.nature.com/articles/s41598-019-41695-z]`.

### 2.2 Engineering Analysis — Horizontal Layer Slicing & Degenerate Cuts

- **Horizontal Layer Slicing (All Controllers / Views / DAOs Together):** Because horizontal framework layers share dense syntactic edges (e.g., base classes, DTOs, ORM utilities, UI helpers), unweighted static clustering frequently cuts *horizontally* (producing a "Controller service", a "Repository service", and a "Model service") instead of *vertically* by business capability. Every user request then traverses all three layers over RPC, maximizing both **ICP** (inter-call percentage) and tail latency.
- **Detection Heuristic for `fLP`:** Flag any candidate partition whose nodes share a single framework stereotype/layer tag while a single business trace (`Mono2Micro` use case) repeatedly crosses ≥ 3 candidate partitions in sequence.

---

## 3. I/O-Bound & Tail-Latency Reliability Math

### 3.1 Fan-Out Tail Amplification (Dean & Barroso, 2013)

- **Primary Source:** Jeffrey Dean & Luiz André Barroso, *"The Tail at Scale"*, *Communications of the ACM*, Vol. 56, No. 2, pp. 74–80, February 2013 `[SOURCE: https://doi.org/10.1145/2408776.2408794]`.
- **Formula:** For $N$ independent parallel sub-requests where each completes within a latency threshold with probability $p$ (so tail exceedance probability is $1 - p$), the probability that **at least one** sub-request hits the tail is:

$$P(\text{overall slow}) = 1 - p^N$$

Writing $q = 1 - p$ for the per-call tail probability (e.g., $q = 0.01$ for p99), $P(\text{overall slow}) = 1 - (1 - q)^N$. For $q = 0.01$ and $N = 100$: $1 - 0.99^{100} \approx 0.634$ (63.4%).
- **Verbatim Quote** `[SOURCE: https://doi.org/10.1145/2408776.2408794]`:

> "...consider a system where each server typically responds in 10ms but with a 99th-percentile latency of one second. If a user request is handled on just one such server, one user request in 100 will be slow (one second). Maybe that's ok. But watch what happens when there is not just a single server involved in servicing a request, but 100. For example, a fan-out query, or a large number of microservices contributing to the result: If a user request must collect responses from 100 such servers in parallel, then 63% of user requests will take more than one second."

**Engineering Analysis:** Real-world fan-out sub-requests are rarely strictly independent (correlated GC pauses, shared DB locks, noisy neighbors, power states). Thus $1 - (1 - q)^N$ serves as an **optimistic analytic lower-bound / sensitivity estimator** for synchronous scatter-gather cuts, not an exact predictor under shared contention.

### 3.2 Critical Path Analysis (PERT/CPM) over Call & I/O DAGs

- **Primary Source:** Zhizhou Zhang et al., *"CRISP: Critical Path Analysis of Large-Scale Microservice Architectures"*, USENIX ATC '22 `[SOURCE: https://www.usenix.org/conference/atc22/presentation/zhang-zhizhou]`.
- **Verified Capabilities:** Over asynchronous, deeply nested RPC DAGs, **CRISP** computes the critical path (the longest chain of dependent operations dictating end-to-end latency) in three modes:
  1. **Top-down CPA:** isolating root-cause latency contributors for a target endpoint.
  2. **Bottom-up CPA:** aggregating across all endpoints to surface interior APIs with disproportionate global latency impact.
  3. **On-the-fly anomaly detection:** cutting alert false positives (reported by up to 50% in the abstract) `[SOURCE: https://www.usenix.org/conference/atc22/presentation/zhang-zhizhou]`.
- **Verbatim Scale Quote** `[SOURCE: https://www.usenix.org/conference/atc22/presentation/zhang-zhizhou]`:

> "We have applied CRISP’s capabilities on Uber’s entire backend system composed of ~40K endpoints that cater to real-time requests from more than 100 million active daily users worldwide."

**Engineering Analysis:** Standard PERT/CPM computes earliest-finish (`EF`) and slack (`LS - ES`) on a static DAG; optimizing a node with positive slack yields **zero** reduction in end-to-end latency. Combining static call-DAG extraction with trace durations gives `fLP` a unified criticality score telling engineers *which* synchronous boundary cut or subprocess call actually sits on the critical path.

### 3.3 Little's Law & `M/M/c` Erlang-C Queueing Saturation

- **Primary Source:** John D. C. Little, *"A Proof for the Queuing Formula: $L = \lambda W$"*, *Operations Research*, Vol. 9, No. 3, pp. 383–387, June 1961 `[SOURCE: https://doi.org/10.1287/opre.9.3.383]`.
- **Verified Conservation Law:** For any stationary queueing system, independent of arrival distribution, service distribution, server count, or scheduling discipline:

$$L = \lambda W$$

where $L$ is mean concurrency (work-in-progress), $\lambda$ is mean arrival rate (throughput), and $W$ is mean total latency (wait + service time).
- **Verified `M/M/c` & Erlang-C Relations:** With Poisson arrivals ($\lambda$), exponential service rate ($\mu$ per server), $c$ parallel servers, offered load $A = \lambda/\mu$, and utilization $\rho = \lambda / (c\mu) < 1$:

$$C(c, A) = P(W_q > 0) = \frac{\frac{A^c}{c!}\left(\frac{c}{c - A}\right)}{\sum_{n=0}^{c-1}\frac{A^n}{n!} + \frac{A^c}{c!}\left(\frac{c}{c - A}\right)}, \qquad W_q = \frac{C(c, A)}{c\mu(1 - \rho)}$$

For waiting-time tail quantile $p \in (0, 1)$ (e.g., $p = 0.99$):

$$P(W_q > t) = C(c, A)\,e^{-c\mu(1 - \rho)t} \implies t_p = \frac{\ln C(c, A) - \ln(1 - p)}{c\mu(1 - \rho)}$$

(Valid when $p > 1 - C(c, A)$; otherwise the $p$-th quantile wait is $0$.)

**Engineering Analysis:** Both average wait $W_q$ and tail wait $t_p$ diverge hyperbolically as $1/(1 - \rho)$ when $\rho \to 1$. This models *both* a Kubernetes DB connection pool / thread pool approaching saturation ($c = \text{pool size}$) *and* a single-threaded Emacs Lisp command loop ($c = 1$, $M/M/1$): when synchronous `call-process` or hook work drives main-loop utilization $\rho \to 1$, keystroke queueing latency explodes non-linearly.

### 3.4 Retry Storm Amplification & Deadline Propagation

- **Primary Sources:**
  - Marc Brooker, *"Timeouts, retries, and backoff with jitter"*, Amazon Builders' Library `[SOURCE: https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/]`.
  - Mike Ulrich, *"Addressing Cascading Failures"*, Google SRE Book, Chapter 22 `[SOURCE: https://sre.google/sre-book/addressing-cascading-failures/]`.
- **Verified Verbatim Quote — Multiplicative Multi-Layer Retries** `[SOURCE: https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/]`:

> "Distributed systems often have multiple layers. Consider a system where the customer's call causes a five-deep stack of service calls. It ends with a query to a database, and three retries at each layer. What happens when the database starts failing queries under load? If each layer retries independently, the load on the database will increase 243x, making it unlikely to ever recover. This is because the retries at each layer multiply — first three tries, then nine tries, and so on."

(Formula: $r^d$ worst-case amplification for $r$ attempts/retries multiplier per layer across $d$ layers — $3^5 = 243$.)
- **Verified Verbatim Quotes — Deadline Propagation & Backoff with Jitter** `[SOURCE: https://sre.google/sre-book/addressing-cascading-failures/]`:

> "Rather than inventing a deadline when sending RPCs to backends, servers should employ deadline propagation. With deadline propagation, a deadline is set high in the stack (e.g., in the frontend). The tree of RPCs emanating from an initial request will all have the same absolute deadline. For example, if server A selects a 30-second deadline, and processes the request for 7 seconds before sending an RPC to server B, the RPC from A to B will have a 23-second deadline."

> "Always use randomized exponential backoff when scheduling retries. See also 'Exponential Backoff and Jitter' in the AWS Architecture Blog [Bro15]. If retries aren't randomly distributed over the retry window, a small perturbation (e.g., a network blip) can cause retry ripples to schedule at the same time, which can then amplify themselves [Flo94]. Limit retries per request."

### 3.5 N+1 Queries & I/O Inside Locks / Transactions

- **Primary Source:** Junwen Yang, Pranav Subramaniam, Shan Lu, Cong Yan & Alvin Cheung, *"How Not to Structure Your Database-Backed Web Applications: A Study of Performance Bugs in the Wild"*, ICSE 2018, pp. 800–810 `[SOURCE: https://doi.org/10.1145/3180155.3180194]`.
- **Verified Failure Mechanism:**
  - **N+1 Queries:** Iterating over $N$ parent entities loaded by 1 query and issuing 1 lazy/nested query (or RPC/subprocess call) per element turns $O(1)$ round-trips into $O(N + 1)$ sequential round-trips, multiplying both network latency and lock-hold duration `[SOURCE: https://doi.org/10.1145/3180155.3180194]`.
  - **Transaction / Lock Amplification:** Holding a broad transaction or mutex across loop-issued I/O turns each item's round-trip + tail jitter into extended lock-hold time, reducing effective server concurrency $c_{\text{eff}}$ and pushing utilization $\rho$ toward saturation in the `M/M/c` regime.
- **Static & Dynamic Detection Pattern (Engineering Analysis):**
  - *Static (CodeQL / CFG + Interprocedural Dataflow):* Track `(source: collection/cursor/buffer-lines) -> (loop header) -> (sink: DB query | HTTP/RPC | call-process | file I/O)`, plus enclosing lexical/dynamic scope checks for `@Transactional` / `BEGIN..COMMIT` / `mutex.lock()` / UI hook bodies.
  - *Dynamic (Trace / Span Audit):* Flag any parent span containing $\ge K$ sequential child spans with identical normalized operation signatures (or subprocess `argv[0]` names), and compute the fraction of total lock/transaction hold time spent waiting on external I/O.

---

## 4. Unified Mapping to Bloodmacs `fLP`: Emacs Lisp & Polyglot Microservices

### 4.1 Grounded Local Baseline (`emacs/lisp/` Read-Only Measurement)

To ground the Emacs Lisp mapping in real corpus scale rather than synthetic examples, raw textual counts were measured on the local read-only GNU Emacs 32 checkout at `/home/veschin/work/bloodmacs/emacs/` (commit `6e3df2a4b3e`; note: regex counts include docstrings/comments and are **not** AST-filtered):

| Metric | Measured Value | Scope |
|---|---:|---|
| `.el` source files | `1,679` | `emacs/lisp/` |
| Git history commits | `184,450` | `emacs/` (`git rev-list --count HEAD`) |
| `call-process` textual occurrences | `589` across `198` files | `emacs/lisp/` |
| `(defvar ...)` textual occurrences | `13,489` across `1,229` files | `emacs/lisp/` |
| `(add-hook ...)` textual occurrences | `1,709` | `emacs/lisp/` |
| `(advice-add ...)` textual occurrences | `81` | `emacs/lisp/` |

This scale is already large enough for every solver failure mode documented above: dense utility hubs (`subr`, `cl-lib`, `seq`), widespread shared mutable globals (`defvar`), hidden control edges (`add-hook`, `advice-add`), blocking external I/O (`call-process`), and nearly two decades of Git co-change history.

### 4.2 Side-by-Side Conceptual Mapping (Engineering Analysis)

| `fLP` Unified Primitive | Emacs Lisp Domain | Polyglot Microservice / K8s Domain | Solver / Model Applied |
|---|---|---|---|
| **Vertex (Node)** | Function (`defun`), feature/file (`.el`), package | Endpoint, class/handler, service, K8s Deployment | Bunch / Leiden / KaHyPar / DSM |
| **Directed Call Edge** | Static call, `require`, `autoload` | HTTP/gRPC client call, import, SDK call | TurboMQ, Critical Path DAG, DSM rules |
| **Hidden / Dynamic Edge** | `add-hook`, `advice-add`, dynamic `funcall`, keymap dispatch | Kafka/NATS topic pub-sub, reflection, DI, Envoy/Istio route | Mono2Micro / FoSCI traces + CodeScene co-change |
| **Shared-State Hyperedge** | Shared mutable `defvar` / buffer-local / `customize` variable / process filter | Shared PostgreSQL table, Redis keyspace, shared S3 prefix, shared protobuf schema | KaHyPar $(\lambda - 1)$ connectivity metric + ACID constraint |
| **Omnipresent Hub (Isolate)** | `subr.el`, `cl-lib`, `seq`, `map`, `compat` | Logging, tracing SDK, auth middleware, shared DTO/proto lib | Bunch omnipresent stripping + NED check |
| **Co-Change Edge** | Two `.el` files / tests / manuals changed in same Emacs Git commit | Service + Helm chart + Terraform + consumer repo changed in same ticket/PR window | Mazlami 2017 / CodeScene temporal coupling |
| **I/O Sink / Blocking Edge** | `call-process`, `shell-command`, sync `url-retrieve-synchronously`, sync `tramp` | DB query, RPC call, DNS lookup, disk fsync | Critical path (CRISP) + N+1 loop/hook detection |
| **Concurrency Pool ($c$)** | Main command/redisplay loop ($c = 1$, strictly serialized) | Worker thread pool / K8s replicas × concurrency / DB connection pool | Little's Law ($L=\lambda W$) + Erlang-C `M/M/c` saturation |
| **Retry / Amplification Site** | Timer re-poll loops, sentinel restart loops without backoff, recursive hooks | SDK/mesh/gateway stacked retries without jitter or deadline propagation | Brooker $r^d$ amplification audit + Google SRE deadline check |
| **Design Rule (Conformance)** | "No `call-process` reachable from `post-command-hook` / `mode-line-format` / redisplay" | "No cross-domain direct table join; max sync RPC depth $\le 3$; single retry layer" | Lattix DSM continuous conformance check |

### 4.3 High-Value `fLP` Analysis Queries Enabled by This Unification

1. **Blocking-I/O-on-Critical-UI-Path (Emacs) ≡ Sync-RPC-on-Request-Critical-Path (K8s):**
   Same DAG reachability + critical-path query flags a `post-command-hook` reaching `call-process` in Emacs Lisp and a request handler reaching a synchronous 3rd-party HTTP call inside a `@Transactional` DB scope in Java/Go/Python.
2. **N+1 Subprocess/Query Detection:**
   Same loop-encloses-I/O-sink query catches `(dolist (f files) (call-process "git" ...))` in Emacs Lisp (`magit`/VC packages) and ORM lazy-load loops in web backends (`Yang et al., 2018`).
3. **Hypergraph Data-Gravity Audit:**
   Modeling every shared `defvar` or DB table as a hyperedge immediately reports $\lambda$ (number of packages/services mutating the same state) and prevents premature package/service splits that would create distributed monoliths.
4. **Co-Change vs. Declared-Boundary Drift:**
   Comparing Git co-change edges against Lattix-style DSM layer rules surfaces hidden coupling across both `emacs/lisp/` subtrees and multi-repo K8s manifests (Helm/Terraform/consumer code) that static parsers miss.
5. **Retry-Layer Stack Audit:**
   Counting independent retry loops along any call chain predicts worst-case load amplification $r^d$ and flags missing deadline propagation (e.g., RPC client creating a fresh timeout instead of subtracting elapsed budget).

---

## 5. Limitations & Open Verification Questions

- **Correlated Failures in Tail Math:** $1 - (1 - q)^N$ assumes independent sub-request latencies; under shared DBs, host noisy neighbors, or Emacs GC pauses, true tail exceedance can be worse (bursty) or partially correlated.
- **Stationarity Assumption in `M/M/c`:** Erlang-C assumes Poisson arrivals and exponential service times; heavy-tailed I/O or batch bursts (e.g., `bdoom sync` or traffic spikes) require empirical quantile histograms or `G/G/c` approximations rather than bare `M/M/c` predictions.
- **Trace Coverage Gap:** Both Mono2Micro and FoSCI depend on representative runtime traces; dead or rare error-recovery paths (like fallback retry storms) are invisible in happy-path traces and still require static reachability analysis.
- **Co-Change Noise:** Bulk formatting, tree-wide renames, and automated version bumps pollute Git co-change matrices unless filtered by commit size, author/bot heuristics, and AST-diff vs. whitespace checks.
- **Emacs Regex Baseline:** The local `emacs/lisp/` counts reported in Section 4.1 are raw textual matches; an `fLP` analyzer must replace them with AST-level symbol resolution (distinguishing `defvar` declarations, mutations via `setq`, comments, and macro expansions).

---

## 6. Verified Primary Sources Index (18 Works / 24 URLs)

1. Mitchell, B. S., & Mancoridis, S. (2006). *On the Automatic Modularization of Software Systems Using the Bunch Tool*. IEEE TSE, 32(3), 193–208. https://doi.org/10.1109/TSE.2006.31
2. Kalia, A. K., et al. (2021). *Mono2Micro: A Practical and Effective Tool for Decomposing Monolithic Java Applications to Microservices*. ESEC/FSE 2021. https://doi.org/10.1145/3468264.3473915
3. Kalia, A. K., et al. (2021). *Mono2Micro* (arXiv preprint). https://arxiv.org/abs/2107.09698
4. Kalia, A. K. (2021). *Mono2Micro-FSE-2021 Replication Package*. https://github.com/kaliaanup/Mono2Micro-FSE-2021
5. Gysel, M., Kölbener, L., Giersche, W., & Zimmermann, O. (2016). *Service Cutter: A Systematic Approach to Service Decomposition*. ESOCC 2016. https://doi.org/10.1007/978-3-319-44482-6_12
6. Gysel, M., et al. (2016). *Service Cutter* (HAL Open Access). https://inria.hal.science/hal-01677614
7. Jin, W., Liu, T., Cai, Y., Kazman, R., Mo, R., & Zheng, Q. (2021). *Service Candidate Identification from Monolithic Systems Based on Execution Traces* (FoSCI). IEEE TSE, 47(5). https://doi.org/10.1109/TSE.2019.2910531
8. Jin, W. *FoSCI Repository*. https://github.com/wj86/FoSCI
9. Sangal, N., Jordan, E., Sinha, V., & Jackson, D. (2005). *Using Dependency Models to Manage Complex Software Architecture*. OOPSLA 2005. https://doi.org/10.1145/1094811.1094824
10. Sangal, N., et al. (2005). *Using Dependency Models to Manage Complex Software Architecture* (MIT CSAIL PDF). https://people.csail.mit.edu/dnj/publications/oopsla05.pdf
11. Traag, V. A., Waltman, L., & van Eck, N. J. (2019). *From Louvain to Leiden: guaranteeing well-connected communities*. Scientific Reports, 9, 5233. https://www.nature.com/articles/s41598-019-41695-z
12. Schlag, S., Heuer, T., Gottesbüren, L., Akhremtsev, Y., Schulz, C., & Sanders, P. (2022). *High-Quality Hypergraph Partitioning* (KaHyPar). ACM JEA, 27, 1.9. https://arxiv.org/abs/2106.08696
13. KaHyPar Official Repository. https://github.com/SebastianSchlag/kahypar
14. Karypis, G., & Kumar, V. *hMetis — Hypergraph Partitioning Package*. https://www.cs.umn.edu/~karypis/metis/hmetis/
15. Mazlami, G., Cito, J., & Leitner, P. (2017). *Extraction of Microservices from Monolithic Software Architectures*. IEEE ICWS 2017. https://doi.org/10.1109/ICWS.2017.61
16. CodeScene Documentation. *Change Coupling: Visualize Logical Dependencies*. https://codescene.io/docs/guides/technical/change-coupling.html
17. Abdellatif, M., et al. (2021). *A taxonomy of service identification approaches for legacy software systems modernization*. JSS, 173, 110868. https://doi.org/10.1016/j.jss.2020.110868
18. Su, R., Li, X., & Taibi, D. (2023). *Back to the Future: From Microservice to Monolith*. arXiv:2308.15281. https://doi.org/10.48550/arXiv.2308.15281
19. Dean, J., & Barroso, L. A. (2013). *The Tail at Scale*. CACM, 56(2), 74–80. https://doi.org/10.1145/2408776.2408794
20. Zhang, Z., Ramanathan, M. K., Raj, P., Parwal, A., Sherwood, T., & Chabbi, M. (2022). *CRISP: Critical Path Analysis of Large-Scale Microservice Architectures*. USENIX ATC '22. https://www.usenix.org/conference/atc22/presentation/zhang-zhizhou
21. Little, J. D. C. (1961). *A Proof for the Queuing Formula: $L = \lambda W$*. Operations Research, 9(3), 383–387. https://doi.org/10.1287/opre.9.3.383
22. Brooker, M. *Timeouts, retries, and backoff with jitter*. Amazon Builders' Library. https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/
23. Ulrich, M. *Addressing Cascading Failures*. Google SRE Book, Chapter 22. https://sre.google/sre-book/addressing-cascading-failures/
24. Yang, J., Subramaniam, P., Lu, S., Yan, C., & Cheung, A. (2018). *How Not to Structure Your Database-Backed Web Applications: A Study of Performance Bugs in the Wild*. ICSE 2018, 800–810. https://doi.org/10.1145/3180155.3180194
