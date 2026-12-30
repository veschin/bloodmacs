# Bloodmacs Open Design System (Two-Level Behavioral Architecture)

Bloodmacs separates platform architecture from domain research into **two explicit levels** so external contributors and AI agents can design technologies, audit competitors, and build exhaustive Gherkin 3 contracts **without touching Emacs internals or the Blood programming language**.

```text
docs/design/
├── lenses.yaml                           # Single source of truth for reusable Lenses (required_input_contract; base: json, yaml)
├── common/
│   ├── generic-failures.feature              # Shared @GEN-* Gherkin failure scenarios referenced across all specs
│   ├── general_inspector_{base,qol}.yaml     # Universal Inspector base & QoL primitives (zero UI/editor leakage)
│   ├── general_mutator_{base,qol}.yaml       # Universal Mutator base & QoL primitives
│   ├── general_generator_{base,qol}.yaml     # Universal Generator base & QoL primitives
│   ├── general_lens_{base,qol}.yaml          # Universal domain-blind Lens base & QoL primitives
│   └── general_language-pack_{base,qol}.yaml # Universal Language Pack Editor-DBMS base & QoL primitives
├── vectors/<vector>/CONTRACT.md              # Maintainer-authored Base Contracts (CAP-NN, INV-NN, Resource Floor)
├── backlog/                                  # Explicit empty 0-byte slot files (find docs/design/backlog -empty)
│   ├── <technology>/{base,qol}_{inspector,mutator,generator}.yaml
│   ├── <language>/{base,qol}_language-pack.yaml
│   └── lenses/<lens-id>.yaml
└── domains/<technology>/                     # Completed/PR analytical design bundles (golden: postgresql, clojure, java, typescript, go)
    ├── base_<vector>.yaml                # extends common/general_<vector>_base.yaml; atomic 100% native ops + gherkin_refs
    ├── qol_<vector>.yaml                 # extends common/general_<vector>_qol.yaml; multi-role QoL + lens_bindings + gherkin_refs
    ├── competitors.md                    # >= 3 real competitors + >= 2 reproducible failure modes each + matrix
    ├── use-cases.md                      # 100% CAP-NN & INV-NN mapping + UC-NN + binary DoD + [CONTRACT-GAP-NN]
    └── scenarios.feature                 # Exhaustive Gherkin 3 suite (>= 25 cases, >= 15 scenarios, 100% @UC & @INV)
```

---

## 1. Core Architectural System (Four Abstractions + Supervisor)

| Component | Single Responsibility | Scope / Reusability |
|---|---|---|
| **Supervisor** | Platform orchestrator: DataLake variables (`$var`), cross-source joins, ephemeral RAM storage (optional disk snapshots), background tasks, cancellation, global host RAM/disk ceiling | Single shared platform layer |
| **Inspector** | Strictly read-only access to one technology: 100% native data coverage (`base_inspector.yaml`) + multi-role QoL (`qol_inspector.yaml`), secrets/tunnels, technology limits, pushdown + `explain`, cheap sampling, parallel `meta.stats`, mandatory `[json, yaml]` lenses | Technology-specific (business-agnostic) |
| **Mutator** | Dangerous write sidecar bound to a specific Inspector connection: `dry-run` blast-radius preview, ordered per-connection history, chained rollback, honest 3-tier reversibility | Inspector-specific |
| **Generator** | Streaming, `seed`-deterministic synthetic data generation from Inspector schemas + sanitized `meta.stats` plus domain constraints | Domain- and format-aware |
| **Lens** | Streaming data renderer and transformer with Clojure-style persistent forks in RAM, lineage trees, and explicit apply via Mutator when compatible | **The only standalone, broadly reusable abstraction (`lenses.yaml`)** |
| **AI-Native** *(Wave 2)* | 90% deterministic automation / 10% AI co-authoring over Vectors 1–4 and 6: outcome-first forks, visual overlay diffs, source mapping, visible cursor, background action timelapse | Cross-cutting co-author layer |
| **Language Pack** | First-class programming-language citizen over the Editor-DBMS: cheap static indexing & Project X-Ray, lazy semantic refinement with honest unresolved reporting, cross-domain links, transactional refactors + FIM, policy-gated build/test/REPL, ephemeral playground, non-STW live process X-Ray, and deterministic synthesis | Language-specific (`base_language-pack.yaml`, `qol_language-pack.yaml`) |

---

## 2. Vector Rollout Order & Wave Status

| Order | Vector | Wave | Status | Base Contract |
|---:|---|---|---|---|
| 1 | `inspector` | Wave 1 | **Active** | [`vectors/inspector/CONTRACT.md`](vectors/inspector/CONTRACT.md) |
| 2 | `mutator` | Wave 1 | **Active** | [`vectors/mutator/CONTRACT.md`](vectors/mutator/CONTRACT.md) |
| 3 | `generator` | Wave 1 | **Active** | [`vectors/generator/CONTRACT.md`](vectors/generator/CONTRACT.md) |
| 4 | `lens` | Wave 1 | **Active** | [`vectors/lens/CONTRACT.md`](vectors/lens/CONTRACT.md) |
| 5 | `ai-native` | Wave 2 | **Preview** | [`vectors/ai-native/CONTRACT.md`](vectors/ai-native/CONTRACT.md) |
| 6 | `language-pack` | Wave 1 | **Active** | [`vectors/language-pack/CONTRACT.md`](vectors/language-pack/CONTRACT.md) |

---

## 3. Shared Cross-Reference Syntax (Zero Duplication)

Every capability in `base_*.yaml` and `qol_*.yaml` links directly to reusable registries and real Gherkin scenarios (no prose `corner_cases` duplication):

- **Lenses:** `lenses: [json, yaml, table, graph]` — every ID is machine-checked against [`lenses.yaml`](lenses.yaml); every non-binary/non-raw-stream Inspector and Language Pack item MUST include `json` and `yaml`.
- **Shared generic failures:** `"common/generic-failures.feature#GEN-NET-02"` — verified against [`common/generic-failures.feature`](common/generic-failures.feature).
- **Domain Gherkin scenarios:** `"scenarios.feature#PG-TOPO-01"` — verified against local `scenarios.feature`.
- **Self & sibling YAML references:** `"self#1.1"` or `"base_inspector.yaml#4.1"` — verified against declared `id:` entries inside the target YAML file.

---

## 4. Tooling & Quality Gates

- **Owner Skill (Authoring Vector Contracts):** [`.agents/skills/bloodmacs-vector-author/SKILL.md`](../../.agents/skills/bloodmacs-vector-author/SKILL.md)
  ```sh
  python3 .agents/skills/bloodmacs-vector-author/scripts/check_vector_contract.py --all
  ```
- **Contributor Skill (Analytical Domain Design):** [`.agents/skills/bloodmacs-design-contribute/SKILL.md`](../../.agents/skills/bloodmacs-design-contribute/SKILL.md)
  ```sh
  python3 .agents/skills/bloodmacs-design-contribute/scripts/check_design_spec.py \
    docs/design/domains/<technology>
  ```
- **Open Backlog:** [`backlog/README.md`](backlog/README.md) (`find docs/design/backlog -type f -empty | sort`)
- **Golden Reference Bundles:** [`domains/postgresql/`](domains/postgresql/) (`inspector`) and [`domains/clojure/`](domains/clojure/), [`domains/java/`](domains/java/), [`domains/typescript/`](domains/typescript/), [`domains/go/`](domains/go/) (`language-pack`)
- **Maintainer Triage Rules:** [`TRIAGE_RUBRIC.md`](TRIAGE_RUBRIC.md)
- **Implementation Blueprint (45+ Pure-Blood PoCs):** [`P4_IMPLEMENTATION_BLUEPRINT.md`](P4_IMPLEMENTATION_BLUEPRINT.md)
- **Upstream Executable PoC Branch (`rnd/p4-poc@9037f92`):** [`https://github.com/veschin/bloodmacs/tree/rnd/p4-poc`](https://github.com/veschin/bloodmacs/tree/rnd/p4-poc) ([`RND_TODO.md`](https://github.com/veschin/bloodmacs/blob/rnd/p4-poc/RND_TODO.md))
- **Verified Evidence Package & Facts-Only Distillates (`evidence-based-research` + `distill`):**
  - [`research/00_bloodmacs_p4_evidence_distillate.md`](research/00_bloodmacs_p4_evidence_distillate.md) — Master Registered Report (`24` captured sources, `35` verbatim quotes, `24` claims; `check.sh` PASS)
  - [`research/evidence/claims.jsonl`](research/evidence/claims.jsonl) & [`research/evidence/verification.txt`](research/evidence/verification.txt) (`research.py check` exit `0`)
- **Primary-Source Research Dossiers & Per-Axis Distillates (`1960s–2026`):**
  - [`research/01_lsp_chronology_and_beyond.md`](research/01_lsp_chronology_and_beyond.md) | [`research/01_lsp_chronology_distillate.md`](research/01_lsp_chronology_distillate.md) — LSP chronology, barriers to replacement, academic incremental compilers & `bLSP`
  - [`research/02_code_as_dbms_and_datalog.md`](research/02_code_as_dbms_and_datalog.md) | [`research/02_code_as_dbms_distillate.md`](research/02_code_as_dbms_distillate.md) — Code-as-DBMS, Datalog/IVM (DBSP), and SQL vs MCP/CodeQL for AI agents
  - [`research/03_refactoring_lenses_and_typed_holes.md`](research/03_refactoring_lenses_and_typed_holes.md) | [`research/03_refactoring_lenses_typed_holes_distillate.md`](research/03_refactoring_lenses_typed_holes_distillate.md) — Refactoring engines, OpenRewrite LST, Bidirectional Lenses, and Typed-Hole synthesis
  - [`research/04_live_repl_dap_and_observability.md`](research/04_live_repl_dap_and_observability.md) | [`research/04_live_repl_dap_observability_distillate.md`](research/04_live_repl_dap_observability_distillate.md) — Live REPL/hot-reload, DAP limitations, Safepoint Bias, JFR/eBPF, and non-STW snapshots
