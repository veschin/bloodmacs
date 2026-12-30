# Contributing to Bloodmacs

Bloodmacs runs **two independent contribution tracks**. You do **not** need to know Emacs internals or the Blood programming language to make high-impact contributions today.

| Track | Who It Is For | Required Knowledge | Primary Output |
|---|---|---|---|
| **Track A: Analytical Technology & Domain Design** | Developers, analysts, DevOps/SREs, DBAs, architects, QA engineers, and contributors working with AI agents | **Zero Emacs or Blood required** — deep expertise in your chosen technology or format | Machine-validated YAML + Markdown + Gherkin 3 design bundle under `docs/design/domains/<technology>/` |
| **Track B: Core Engine Engineering** | Systems & language engineers | Blood 0.0.22 + GNU Emacs 32 C semantics | Native C-primitive implementations passing Frozen Judge (`AGENTS.md`) |

Before participating in either track, read [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

---

## Track A: Analytical Technology & Domain Design (Start Here!)

### Why Your Design Matters Directly

Bloodmacs's P4+ workspace architecture is built on **four clean abstractions** coordinated by a **Supervisor**, with strict separation of responsibilities:

1. **`inspector` (Wave 1 — Active):** Strictly Read-Only (`RO`) access + 100% native technology coverage + multi-role QoL superpowers + safe parallel `meta.stats` + explicit `meta.lens_bindings`.
2. **`mutator` (Wave 1 — Active):** Inspector-specific write sidecar with `dry-run` blast-radius preview, ordered per-connection history, chained rollback, and honest 3-tier reversibility.
3. **`generator` (Wave 1 — Active):** Streaming, `seed`-deterministic non-AI data synthesis from schemas + sanitized `meta.stats` + domain rules.
4. **`lens` (Wave 1 — Active):** The **only** standalone, domain-blind reusable abstraction — streaming visual projections with Clojure-style persistent forks in RAM, driven strictly by `required_input_contract` in [`docs/design/lenses.yaml`](docs/design/lenses.yaml).
5. **`ai-native` (Wave 2 — Preview):** Opens after Wave 1 contracts converge.

Your analytical design directly drives future implementation quality. Treat it as **serious engineering specification work**, not a surface-level wishlist.

---

### Quick Start with Your AI Agent (5 Minutes to Start)

#### Step 1 — Pick an Open Slot from the Explicit Backlog

Every **empty 0-byte file** in [`docs/design/backlog/`](docs/design/backlog/README.md) is an open design slot across `31` technologies/formats and `19` reusable lenses:

```sh
find docs/design/backlog -type f -empty | sort
```

Pick a technology you actually use in production (for example: `kafka`, `docker-kubernetes`, `os-linux-macos-windows`, `clickhouse`, `sqlite`, `openapi-rest`, `redis`, `rabbitmq`, `json`, `parquet-arrow`, `figma`, or `postgresql/base_mutator.yaml`).

*(Optional: open a `Design Proposal` issue using `.github/ISSUE_TEMPLATE/design-proposal.yml` to claim your slot so nobody duplicates your work.)*

#### Step 2 — Read the Platform Foundations (Before Writing a Single Line)

Read these four files (your AI agent should load them automatically):

1. **Target Vector Base Contract:** [`docs/design/vectors/<vector>/CONTRACT.md`](docs/design/README.md) (`CAP-NN`, `INV-NN`, `Resource Floor`)
2. **General Base & QoL Specs:** `docs/design/common/general_<vector>_base.yaml` and `general_<vector>_qol.yaml` (what every Inspector/Mutator/Generator/Lens inherits automatically via `extends:`)
3. **Reusable Lens Registry:** [`docs/design/lenses.yaml`](docs/design/lenses.yaml) (all valid lens IDs + `required_input_contract`; every structured Inspector capability MUST support at least `[json, yaml]`)
4. **Shared Generic Failure Library:** [`docs/design/common/generic-failures.feature`](docs/design/common/generic-failures.feature) (reusable `@GEN-*` scenarios so you never copy-paste boilerplate network/auth/timeout failures)

Study the reference bundle at [`docs/design/domains/postgresql/`](docs/design/domains/postgresql/) to see the target structure and rigor.

#### Step 3 — Hand This Prompt to Your AI Agent

Load [`.agents/skills/bloodmacs-design-contribute/SKILL.md`](.agents/skills/bloodmacs-design-contribute/SKILL.md) into your agent (Claude Code, Codex, Cursor, Windsurf, OMP, Antigravity, Gemini CLI) and start with:

```text
Read CONTRIBUTING.md, .agents/skills/bloodmacs-design-contribute/SKILL.md,
docs/design/vectors/<vector>/CONTRACT.md,
docs/design/common/general_<vector>_base.yaml,
docs/design/common/general_<vector>_qol.yaml,
docs/design/lenses.yaml,
docs/design/common/generic-failures.feature,
and reference bundle docs/design/domains/postgresql/.

Let's design `<technology>` for vector `<vector>` under `docs/design/domains/<technology>/`.
Start by auditing >= 3 real competitors and their concrete production failures,
then build atomic 100% coverage in `base_<vector>.yaml` and multi-role QoL in `qol_<vector>.yaml`
(prioritizing daily Developer and Data Analyst workflows alongside DevOps/DBA/Architect/ETL),
then write strict `use-cases.md` (binary DoD, ZERO unresolved domain [GAP-NN])
and exhaustive `scenarios.feature` (@bad >= 2 * @happy).
Verify with `python3 .agents/skills/bloodmacs-design-contribute/scripts/check_design_spec.py docs/design/domains/<technology>` until EXIT 0.
```

---

### Required Bundle & Non-Negotiable Quality Standards

Every Track A PR creates `docs/design/domains/<technology>/` containing **5 English artifacts** (and deletes the closed empty file(s) from `docs/design/backlog/`):

| File | Required Content | Hard Machine-Checked Rules |
|---|---|---|
| `base_<vector>.yaml` | Atomic **100% native technology coverage** (`1.1`, `1.2`, `2.1`, `2.2`, ...) with `extends: common/general_<vector>_base.yaml`, real queries/commands (`native_example`), concrete `output_example` + `meta.lens_bindings`, `safety_limits`, and `gherkin_refs` | Valid YAML; `extends` resolves; every lens exists in `lenses.yaml`; `[json, yaml]` mandatory on every structured Inspector item; zero prose `corner_cases:` (use `gherkin_refs`); every ref (`common/generic-failures.feature#...`, `scenarios.feature#...`, `self#...`, `common/general_*.yaml#...`) resolves |
| `qol_<vector>.yaml` | Multi-role QoL superpowers (`Q1.1`, `Q2.1`, ...) solving painful workflows for **Developers, Analysts, DevOps/SREs, DBAs, Architects, and ETL engineers** with real examples, outputs, `lens_bindings`, and `gherkin_refs` | Same strict YAML, `extends`, `lenses.yaml`, `[json, yaml]`, and reference checks as `base_<vector>.yaml` |
| `competitors.md` | Real-world competitor failure audit (`>= 3` real tools, verified strengths, `>= 2` concrete reproducible failure modes per tool, evidence tags, comparative matrix, Bloodmacs QoL delta) | `>= 3` named tools; `>= 2` failures (`>= 25` chars each) per tool; evidence tags (`[OBSERVED]`, `[DOCS]`, `[COMMUNITY]`, `[ASSUMPTION]`); comparison table |
| `use-cases.md` | Scope, Non-Goals, Actors, **100% `CAP-NN` & `INV-NN` Contract Mapping**, `UC-01..UC-NN` with binary DoD, `[ASM-NN]` and `[CONTRACT-GAP-NN]` | `>= 3` UCs; `>= 3` measurable binary DoD items per UC; zero subjective words (`fast`, `intuitive`, `seamless`, `properly`); **ZERO unresolved domain `[GAP-NN]` questions** (resolve domain decisions via expertise; escalate ONLY true platform-level `[CONTRACT-GAP-NN]` clashes); zero Emacs/Blood jargon |
| `scenarios.feature` | Exhaustive Gherkin 3 suite covering every atomic capability, invariant, and production corner case | `>= 25` expanded test cases (`>= 15` distinct scenarios); **`@bad >= 2 * @happy`** (bad paths must be at least **2x** happy paths); all 6 dimensions (`@happy >= 3`, `@bad >= 6`, `@edge >= 4`, `@recovery >= 3`, `@scale >= 2`, `@security`/`@isolation >= 2`); every `@bad` asserts BOTH refusal AND preserved state (`>= 2` `Then`/`And` lines); 100% `@UC-NN` (`>= 2`/UC) and 100% `@INV-NN` coverage |

#### Expertise Expectations (What Gets Accepted vs Returned)

1. **Cover primary daily users deeply:** Do not over-index on rare admin dashboards while neglecting what **Developers** and **Data Analysts** do 90% of the time (searching values/UUIDs across objects, inspecting queries/errors/casts, slicing samples, profiling distributions, exporting `$var` for cross-source joins, navigating FKs/links).
2. **Zero offloaded domain homework:** Do not leave unresolved `[GAP-NN]` domain questions for the maintainer. Research the protocol/technology and make the right technical call yourself. Only escalate genuine platform-level conflicts with `CONTRACT.md` as `[CONTRACT-GAP-NN]`.
3. **100% native technology depth:** Incomplete toy specs that skip real protocol traps (e.g., PgBouncer transaction pooling, Kafka poison pills & Schema Registry wire headers, RabbitMQ `redelivered`/DLQ traps, Kubernetes RBAC/Watch reconnects, API `429 Retry-After` & pagination cursors) will be returned.
4. **Stay strictly tech-agnostic on Bloodmacs internals:** Include real queries/commands of the **target technology** (SQL, Kafka/HTTP/K8s/CLI calls), but zero Emacs C internals, Elisp, or Blood syntax.

---

### Step 4 — Validate Locally & Open Your Pull Request

Run the deterministic validator from the repository root until it exits `0`:

```sh
python3 .agents/skills/bloodmacs-design-contribute/scripts/check_design_spec.py \
  docs/design/domains/<technology>
```

Before opening your PR:
1. Confirm `check_design_spec.py` exits `0` with zero violations.
2. Delete the closed empty file(s) from `docs/design/backlog/` in the same commit.
3. Paste the exact checker output and any platform-level `[CONTRACT-GAP-NN]` findings into the PR description (see `.github/pull_request_template.md`).
4. Maintainers review every passing PR using [`docs/design/TRIAGE_RUBRIC.md`](docs/design/TRIAGE_RUBRIC.md).

---

## Track B: Core Engine Engineering (GNU Emacs 32 Parity)

Core implementation work follows strict Zero-Trust rules against the frozen GNU Emacs 32.0.50 oracle.

1. Read [`AGENTS.md`](AGENTS.md) completely before editing any `.blood` file.
2. Read the project engineering skills in [`.agents/skills/`](.agents/skills/) (`bloodmacs-integrity`, `bloodmacs-debug`, `bloodmacs-profile`, `emacs-parity`, `bloodmacs-bench`).
3. Verify Frozen Judge and honest benchmarks before opening a PR:
   ```sh
   python3 scripts/judge.py verify-freeze
   python3 scripts/judge.py run --task <NN> --strict
   ./scripts/parity_report.sh ./artifacts/tools/bloodmacs
   ```
4. Never introduce `compat/` Elisp clones, unwired modules, hand-edited parity numbers in `README.md`, or non-English repository documentation.
