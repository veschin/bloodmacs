# Distillate: Lossless Semantic Trees, Typed-Hole Contextualization, Fill-in-the-Middle, and Type-Constrained Code Generation

## 1. REGISTRATION

Date: 2026-12-30.

Question: What primary-source facts establish lossless AST rewriting, typed-hole synthesis, and type-constrained LLM decoding?

Method: primary-source capture via `research.py` (`evidence-based-research`), machine-extracted byte-exact quotes (`research.py quote`), bounded claim registration (`research.py claim`), and SHA-256 replay verification (`research.py check` exited `0` with `{"sources":24,"evidence":35,"claims":24}`). Verification ledger: `docs/design/research/evidence/verification.txt`; machine claims: `docs/design/research/evidence/claims.jsonl`.

Sources (captured 2026-12-30; authority = primary):

- `S11`: `https://arxiv.org/abs/2504.09246` (format: `html`, sha256: `c0710734a70e7416...`)
- `S12`: `https://arxiv.org/abs/2409.00921` (format: `html`, sha256: `508f63cdccb5c680...`)
- `S13`: `https://arxiv.org/abs/2207.14255` (format: `html`, sha256: `e8d79e41827edf92...`)
- `S14`: `https://docs.openrewrite.org/concepts-and-explanations/lossless-semantic-trees` (format: `html`, sha256: `3b78d2fe8abda9f1...`)
- `S21`: `docs/design/research/evidence/wave2_measured.json (rnd/p4-poc@9037f92)` (format: `json`, sha256: `f19a156e5283c09c...`)

Inclusion criteria: public primary specifications, peer-reviewed preprints, official language release notes / JEPs, official project READMEs, and sanitized JSON outputs produced by compiled Blood 0.0.22 binaries on branch `rnd/p4-poc` (`9037f92`). Exclusion criteria: uncaptured web search snippets, secondary opinion blogs without verifiable primary backing, and raw workstation-specific file paths.

## 2. FLOW

Considered: 5 captured primary sources in scope (from 26 initial candidate URLs/files; 2 web pages blocked automated capture — `devblogs.microsoft.com/typescript/a-10x-faster-typescript/` and `ericlippert.com/2012/06/08/persistence-facades-and-roslyns-red-green-trees/` — and were replaced by captured official repositories `microsoft/typescript-go` and `salsa-rs/salsa`) -> screened out: 0 in distillate extraction -> included: 5 sources, 5 verbatim quotes, 5 claims.

## 3. FINDINGS

1. [OBSERVED] `research.py check` exited `0` with output `{"sources":24,"evidence":35,"claims":24}`, re-hashing all 24 captured snapshots and replaying all 35 quotes and 24 claims. Source: `docs/design/research/evidence/verification.txt`.

2. [QUOTE] Source: `S11` (`https://arxiv.org/abs/2504.09246`), lines `` (`E12`).
   >   Abstract:Large language models (LLMs) have achieved notable success in code generation. However, they still frequently produce uncompilable output because their next-token inference procedure does not model formal aspects of code. Although constrained decoding is a promising approach to alleviate this issue, it has only been applied to handle either domain-specific languages or syntactic features of general-purpose programming languages. However, LLMs frequently generate code with typing errors, which are beyond the domain of syntax and generally hard to adequately constrain. To address this challenge, we introduce a type-constrained decoding approach that leverages type systems to guide code generation. For this purpose, we develop novel prefix automata and a search over inhabitable types, forming a sound approach to enforce well-typedness on LLM-generated code. We formalize our approach on a foundational simply-typed language and extend it to TypeScript to demonstrate practicality. Our evaluation on the HumanEval and MBPP datasets shows that our approach reduces compilation errors by more than half and significantly increases functional correctness in code synthesis, translation, and repair tasks across LLMs of various sizes and model families, including state-of-the-art open-weight models with more than 30B parameters. The results demonstrate the generality and effectiveness of our approach in constraining LLM code generation with formal rules of type systems.

3. [QUOTE] Source: `S12` (`https://arxiv.org/abs/2409.00921`), lines `` (`E13`).
   >   Abstract:Large language models (LLMs) have reshaped the landscape of program synthesis. However, contemporary LLM-based code completion systems often hallucinate broken code because they lack appropriate context, particularly when working with definitions not in the training data nor near the cursor. This paper demonstrates that tight integration with the type and binding structure of a language, as exposed by its language server, can address this contextualization problem in a token-efficient manner. In short, we contend that AIs need IDEs, too! In particular, we integrate LLM code generation into the Hazel live program sketching environment. The Hazel Language Server identifies the type and typing context of the hole being filled, even in the presence of errors, ensuring that a meaningful program sketch is always available. This allows prompting with codebase-wide contextual information not lexically local to the cursor, nor necessarily in the same file, but that is likely to be semantically local to the developer's goal. Completions synthesized by the LLM are then iteratively refined via further dialog with the language server. To evaluate these techniques, we introduce MVUBench, a dataset of model-view-update (MVU) web applications. These applications serve as challenge problems due to their reliance on application-specific data structures. We find that contextualization with type definitions is particularly impactful. After introducing our ideas in the context of Hazel we duplicate our techniques and port MVUBench to TypeScript in order to validate the applicability of these methods to higher-resource languages. Finally, we outline ChatLSP, a conservative extension to the Language Server Protocol (LSP) that language servers can implement to expose capabilities that AI code completion systems of various designs can use to incorporate static context when generating prompts for an LLM.

4. [QUOTE] Source: `S13` (`https://arxiv.org/abs/2207.14255`), lines `` (`E35`).
   > Title:Efficient Training of Language Models to Fill in the Middle
   >
   > Authors:Mohammad Bavarian, Heewoo Jun, Nikolas Tezak, John Schulman, Christine McLeavey, Jerry Tworek, Mark Chen

5. [QUOTE] Source: `S14` (`https://docs.openrewrite.org/concepts-and-explanations/lossless-semantic-trees`), lines `` (`E15`).
   > A Lossless Semantic Tree (LST) is a tree representation of code. Unlike the traditional Abstract Syntax Tree (AST), OpenRewrite's LST offers a unique set of characteristics that make it possible to perform accurate transformations and searches across a repository:

6. [MEASURED] Source: `S21` (`docs/design/research/evidence/wave2_measured.json (rnd/p4-poc@9037f92)`), lines `` (`E26`).
   >   "poc33_warm_eval": {
   >     "all_results_verified": true,
   >     "class_files_after_eval": 6,
   >     "class_files_before_eval": 6,
   >     "cleaned_up": true,
   >     "cold_javac_baseline_ms": 221.0,
   >     "compile_ok": true,
   >     "eval_1_ms": 125.572,
   >     "eval_class_files_on_disk": 0,
   >     "eval_count": 20,
   >     "eval_expected_count": 20,
   >     "eval_timings_us": [
   >       125572,
   >       17179,
   >       11065,
   >       9619,
   >       9645,
   >       7972,
   >       7578,
   >       7351,
   >       7078,
   >       6636,
   >       6642,
   >       6421,
   >       6378,
   >       5987,
   >       6646,
   >       5459,
   >       5483,
   >       5135,
   >       4725,
   >       6369
   >     ],
   >     "initial_compile_ms": 260,
   >     "passed": true,
   >     "poc": "PoC-33",
   >     "run_ok": true,
   >     "sample_results": [
   >       "9000",
   >       "21500",
   >       "45000",
   >       "1000",
   >       "9000",
   >       "0",
   >       "0",
   >       "79200",
   >       "14000",
   >       "29997",
   >       "0",
   >       "67500",
   >       "17991",
   >       "60000",
   >       "90000",
   >       "2500",
   >       "111105",
   >       "7000",
   >       "44550",
   >       "30500"
   >     ],
   >     "speedup_vs_cold_javac_min": 46.77248677248678,
   >     "speedup_vs_cold_javac_p50": 33.273110508882866,
   >     "stderr": "",
   >     "total_elapsed_ms": 589,
   >     "under_30ms_p50": true,
   >     "warm_count": 19,
   >     "warm_max_ms": 17.179,
   >     "warm_min_ms": 4.725,
   >     "warm_p50_ms": 6.642,

7. [OBSERVED] Claim `C11` (backed by `E12`): Type-constrained decoding with prefix automata reduces LLM compilation errors by more than half on HumanEval and MBPP.

8. [OBSERVED] Claim `C12` (backed by `E13`): Statically contextualizing LLMs with typed holes anchors code completion in formal surrounding program context.

9. [OBSERVED] Claim `C13` (backed by `E14`): Autoregressive language models learn fill-in-the-middle (FIM) code infilling via straightforward dataset transformations.

10. [OBSERVED] Claim `C14` (backed by `E15`): OpenRewrite Lossless Semantic Trees (LST) preserve formatting and type attribution beyond traditional ASTs.

11. [OBSERVED] Claim `C23` (backed by `E26, E27, E28, E29`): Warm in-memory JavaCompiler worker achieved 6.642 ms median latency (33.27x speedup over 221 ms cold javac) with 0 .class files on disk; unindexed bsqlite DELETE in PoC-31 took 79.31 ms vs 161.71 ms cold; pkg/sketch processed 1,000,000 rows in 23.38 ms using 117,900 bytes with 0 rare PII leaked; real OpenJDK 23 deadlock and 276,922-byte JFR capture succeeded with 0 leaked JVMs.

## 4. THREATS TO VALIDITY

- External decoding results (`S11`) were evaluated on HumanEval and MBPP with TypeScript and a simply-typed calculus rather than Java enterprise repositories.
- Warm in-memory `JavaCompiler` timings (`E26`) measure single-expression recompilation after JVM warmup, excluding initial 260 ms worker startup.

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
RND_POC_DIR=$PWD ./rnd_poc_bin poc32
RND_POC_DIR=$PWD ./rnd_poc_bin poc33
```
