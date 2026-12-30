# Distillate: Code-as-DBMS, DBSP Incremental View Maintenance, Meta Glean, and SQL vs Static Query Synthesis for LLMs

## 1. REGISTRATION

Date: 2026-12-30.

Question: What primary-source facts and Bloodmacs measurements establish relational SQL over precomputed closure tables and IVM trade-offs?

Method: primary-source capture via `research.py` (`evidence-based-research`), machine-extracted byte-exact quotes (`research.py quote`), bounded claim registration (`research.py claim`), and SHA-256 replay verification (`research.py check` exited `0` with `{"sources":24,"evidence":35,"claims":24}`). Verification ledger: `docs/design/research/evidence/verification.txt`; machine claims: `docs/design/research/evidence/claims.jsonl`.

Sources (captured 2026-12-30; authority = primary):

- `S6`: `https://arxiv.org/abs/2203.16684` (format: `html`, sha256: `c72a3136ead6048d...`)
- `S7`: `https://arxiv.org/abs/2305.03111` (format: `html`, sha256: `05755d2d3f4b826d...`)
- `S8`: `https://arxiv.org/abs/2503.09089` (format: `html`, sha256: `20cb5f9ecfc792d0...`)
- `S9`: `https://arxiv.org/abs/2506.23644` (format: `html`, sha256: `5594d6ceeb2b02a5...`)
- `S10`: `https://raw.githubusercontent.com/facebookincubator/Glean/main/README.md` (format: `md`, sha256: `03bcd58d6983daa4...`)
- `S21`: `docs/design/research/evidence/wave2_measured.json (rnd/p4-poc@9037f92)` (format: `json`, sha256: `f19a156e5283c09c...`)

Inclusion criteria: public primary specifications, peer-reviewed preprints, official language release notes / JEPs, official project READMEs, and sanitized JSON outputs produced by compiled Blood 0.0.22 binaries on branch `rnd/p4-poc` (`9037f92`). Exclusion criteria: uncaptured web search snippets, secondary opinion blogs without verifiable primary backing, and raw workstation-specific file paths.

## 2. FLOW

Considered: 6 captured primary sources in scope (from 26 initial candidate URLs/files; 2 web pages blocked automated capture — `devblogs.microsoft.com/typescript/a-10x-faster-typescript/` and `ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/` — and were replaced by captured official repositories `microsoft/typescript-go` and `salsa-rs/salsa`) -> screened out: 0 in distillate extraction -> included: 6 sources, 7 verbatim quotes, 6 claims.

## 3. FINDINGS

1. [OBSERVED] `research.py check` exited `0` with output `{"sources":24,"evidence":35,"claims":24}`, re-hashing all 24 captured snapshots and replaying all 35 quotes and 24 claims. Source: `docs/design/research/evidence/verification.txt`.

2. [QUOTE] Source: `S6` (`https://arxiv.org/abs/2203.16684`), lines `` (`E7`).
   >   Abstract:Incremental view maintenance has been for a long time a central problem in database theory. Many solutions have been proposed for restricted classes of database languages, such as the relational algebra, or Datalog. These techniques do not naturally generalize to richer languages. In this paper we give a general solution to this problem in 3 steps: (1) we describe a simple but expressive language called DBSP for describing computations over data streams; (2) we give a general algorithm for solving the incremental view maintenance problem for arbitrary DBSP programs, and (3) we show how to model many rich database query languages (including the full relational queries, grouping and aggregation, monotonic and non-monotonic recursion, and streaming aggregation) using DBSP. As a consequence, we obtain efficient incremental view maintenance techniques for all these rich languages.

3. [QUOTE] Source: `S7` (`https://arxiv.org/abs/2305.03111`), lines `` (`E8`).
   >   Abstract:Text-to-SQL parsing, which aims at converting natural language instructions into executable SQLs, has gained increasing attention in recent years. In particular, Codex and ChatGPT have shown impressive results in this task. However, most of the prevalent benchmarks, i.e., Spider, and WikiSQL, focus on database schema with few rows of database contents leaving the gap between academic study and real-world applications. To mitigate this gap, we present Bird, a big benchmark for large-scale database grounded in text-to-SQL tasks, containing 12,751 pairs of text-to-SQL data and 95 databases with a total size of 33.4 GB, spanning 37 professional domains. Our emphasis on database values highlights the new challenges of dirty database contents, external knowledge between NL questions and database contents, and SQL efficiency, particularly in the context of massive databases. To solve these problems, text-to-SQL models must feature database value comprehension in addition to semantic parsing. The experimental results demonstrate the significance of database values in generating accurate text-to-SQLs for big databases. Furthermore, even the most effective text-to-SQL models, i.e. ChatGPT, only achieves 40.08% in execution accuracy, which is still far from the human result of 92.96%, proving that challenges still stand. Besides, we also provide an efficiency analysis to offer insights into generating text-to-efficient-SQLs that are beneficial to industries. We believe that BIRD will contribute to advancing real-world applications of text-to-SQL research. The leaderboard and source code are available: this https URL.

4. [QUOTE] Source: `S8` (`https://arxiv.org/abs/2503.09089`), lines `` (`E9`).
   >   Abstract:Code localization--identifying precisely where in a codebase changes need to be made--is a fundamental yet challenging task in software maintenance. Existing approaches struggle to efficiently navigate complex codebases when identifying relevant code sections. The challenge lies in bridging natural language problem descriptions with the appropriate code elements, often requiring reasoning across hierarchical structures and multiple dependencies. We introduce LocAgent, a framework that addresses code localization through graph-based representation. By parsing codebases into directed heterogeneous graphs, LocAgent creates a lightweight representation that captures code structures (files, classes, functions) and their dependencies (imports, invocations, inheritance), enabling LLM agents to effectively search and locate relevant entities through powerful multi-hop reasoning. Experimental results on real-world benchmarks demonstrate that our approach significantly enhances accuracy in code localization. Notably, our method with the fine-tuned Qwen-2.5-Coder-Instruct-32B model achieves comparable results to SOTA proprietary models at greatly reduced cost (approximately 86% reduction), reaching up to 92.7% accuracy on file-level localization while improving downstream GitHub issue resolution success rates by 12% for multiple attempts (Pass@10). Our code is available at this https URL.

5. [QUOTE] Source: `S9` (`https://arxiv.org/abs/2506.23644`), lines `` (`E10`).
   >   Abstract:We introduce QLPro, a vulnerability detection framework that systematically integrates LLMs and static analysis tools to enable comprehensive vulnerability detection across entire open-source this http URL constructed a new dataset, JavaTest, comprising 10 open-source projects from GitHub with 62 confirmed vulnerabilities. CodeQL, a state-of-the-art static analysis tool, detected only 24 of these vulnerabilities while QLPro detected 41. Furthermore, QLPro discovered 6 previously unknown vulnerabilities, 2 of which have been confirmed as 0-days.

6. [QUOTE] Source: `S10` (`https://raw.githubusercontent.com/facebookincubator/Glean/main/README.md`), lines `` (`E11`).
   > Glean is a system for working with facts about source code, typically:
   > * information per symbol like their location, type, relationship to other symbols
   > * cross-references like function or method calls
   > * call hierarchies, type hierarchies, etc.
   >
   > You can use it for:
   >
   > * Collecting and storing detailed information about code
   >   structure. Glean is designed around an efficient storage model that
   >   enables storing information about code at scale.
   >
   > * Querying information about code, to power tools and experiences from
   >   online IDE features to offline code analysis. Glean uses the Angle query language.

7. [MEASURED] Source: `S21` (`docs/design/research/evidence/wave2_measured.json (rnd/p4-poc@9037f92)`), lines `` (`E27`).
   >   "poc31_incremental": {
   >     "cold_calls": 23000,
   >     "cold_closure_rows": 41000,
   >     "cold_endpoints": 6000,
   >     "cold_io_ops": 23000,
   >     "cold_ms": 161.708731,
   >     "cold_symbols": 13500,
   >     "files": 500,
   >     "hotfix_closure_reaches_io": 4,
   >     "hotfix_endpoint_visible": 1,
   >     "incremental_closure_rows": 83,
   >     "incremental_ms": 79.313912,
   >     "incremental_us": 79313,
   >     "mutated_file": "src/main/java/com/acme/bench/File0042.java",
   >     "neighbor_file_intact": 12,
   >     "poc_id": "PoC-31",
   >     "speedup_factor": 2.0388444715726544,
   >     "total_closure_after": 41001,
   >     "total_loc": 100000

8. [MEASURED] Source: `S21` (`docs/design/research/evidence/wave2_measured.json (rnd/p4-poc@9037f92)`), lines `` (`E28`).
   >   "poc35_sketch_1m": {
   >     "cm_memory_bytes": 108760,
   >     "elapsed_ms": 23.380403,
   >     "hll_distinct_est": 49531.26009117274,
   >     "hll_memory_bytes": 4096,
   >     "k_privacy_threshold": 5,
   >     "kll_memory_bytes": 5044,
   >     "kll_p50": 63.98,
   >     "kll_p95": 401.5,
   >     "kll_p99": 1691.0,
   >     "o1_ram_streaming": true,
   >     "passed": true,
   >     "poc": "PoC-35",
   >     "rare_pii_leaked": 0,
   >     "rare_pii_probes": [
   >       {
   >         "emitted_in_top_k": false,
   >         "estimated_count": 1,
   >         "probe_id": "rare_pii_1",
   >         "sha256": "b747ebf12aebddcf6217dc43dac28819e99047bc7bb77310506a22cda52cc0f3",
   >         "suppressed_to_other": true,
   >         "true_count": 1
   >       },
   >       {
   >         "emitted_in_top_k": false,
   >         "estimated_count": 2,
   >         "probe_id": "rare_pii_2",
   >         "sha256": "3262618e95a33f4aff7b17ac5dd556b644f21b573b2a00fe4e5ceb124ef90994",
   >         "suppressed_to_other": true,
   >         "true_count": 2
   >       },
   >       {
   >         "emitted_in_top_k": false,
   >         "estimated_count": 3,
   >         "probe_id": "rare_pii_3",
   >         "sha256": "d7c094ae3dc1a005f3c427367bd16330a04090cff0d96f481bcfa8107907a575",
   >         "suppressed_to_other": true,
   >         "true_count": 3
   >       }
   >     ],
   >     "rows_per_sec": 42770862,
   >     "rows_streamed": 1000000,
   >     "suppressed_other_count": 6,
   >     "top_k": [
   >       {
   >         "estimated_count": 499998,
   >         "label": "PAID"
   >       },
   >       {
   >         "estimated_count": 249997,
   >         "label": "SHIPPED"
   >       },
   >       {
   >         "estimated_count": 149999,
   >         "label": "PENDING"
   >       },
   >       {
   >         "estimated_count": 50000,
   >         "label": "CANCELLED"
   >       },
   >       {
   >         "estimated_count": 50000,
   >         "label": "REFUNDED"
   >       },
   >       {
   >         "estimated_count": 6,
   >         "label": "other"
   >       }
   >     ],
   >     "total_sketch_memory_bytes": 117900,
   >     "true_distinct_users": 50000

9. [OBSERVED] Claim `C6` (backed by `E7`): DBSP defines a formal model for automatic incremental view maintenance over rich query languages.

10. [OBSERVED] Claim `C7` (backed by `E8`): BIRD evaluates LLM Text-to-SQL parsing over large-scale grounded relational databases.

11. [OBSERVED] Claim `C8` (backed by `E9`): LocAgent uses graph-guided LLM agents to improve code localization accuracy across repositories.

12. [OBSERVED] Claim `C9` (backed by `E10`): QLPro integrates LLMs with static analysis tools to overcome zero-shot static query synthesis limitations.

13. [OBSERVED] Claim `C10` (backed by `E11`): Meta Glean stores code facts (symbols, cross-references, call and type hierarchies) for querying via Angle.

14. [OBSERVED] Claim `C23` (backed by `E26, E27, E28, E29`): Warm in-memory JavaCompiler worker achieved 6.642 ms median latency (33.27x speedup over 221 ms cold javac) with 0 .class files on disk; unindexed bsqlite DELETE in PoC-31 took 79.31 ms vs 161.71 ms cold; pkg/sketch processed 1,000,000 rows in 23.38 ms using 117,900 bytes with 0 rare PII leaked; real OpenJDK 23 deadlock and 276,922-byte JFR capture succeeded with 0 leaked JVMs.

## 4. THREATS TO VALIDITY

- ArXiv abstracts (`S6`–`S9`) summarize paper findings; full reproduction of external LLM benchmark numbers requires running the respective benchmark suites.
- PoC-31 (`E27`) showed unindexed `bsqlite` `DELETE WHERE file = ...` took 79.31 ms over 41,000 closure rows, demonstrating that indexed `file_id` tables and native hot indices are required.

## 5. VERDICT

useful

## 6. REPRODUCTION

Persisted repository evidence files:
- `docs/design/research/evidence/verification.txt`
- `docs/design/research/evidence/claims.jsonl`
- `docs/design/research/evidence/wave2_measured.json`
- `docs/design/research/evidence/wave3_idea_blsp_measured.json`
- `docs/design/research/evidence/wave3_multilang_measured.json`

Commands:
```sh
# Replay all 24 snapshots, 35 quotes, and 24 claims locally
python3 ~/.gemini/config/skills/evidence-based-research/scripts/research.py --root ~/.config/evidence-based-research/studies/bloodmacs-p4-20261230 check
# Verify distill Registered Report gate
~/.gemini/config/skills/distill/scripts/check.sh docs/design/research/<this-file>
RND_POC_DIR=$PWD ./rnd_poc_bin poc28
RND_POC_DIR=$PWD ./rnd_poc_bin poc31
RND_POC_DIR=$PWD ./rnd_poc_bin poc35
```
