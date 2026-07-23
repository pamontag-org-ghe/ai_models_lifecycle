# AI Model Lifecycle — GenAIOps Pipeline: Implementation Guide

End-to-end guide to implement the pipeline shown in `ai-model-lifecycle-executive.png` (executive view) and `ai-model-lifecycle-detailed.png` (all phases + technologies). It automates **retirement detection**, **parallel (old vs new) evaluation**, **governed code migration**, and **monitored rollout** for AI models.

**Platform:** Microsoft + GitHub. The **evaluation step is a pluggable harness** — you may use the Azure AI Foundry Evaluation SDK, Promptflow, DeepEval, Ragas, OpenAI Evals or LangSmith interchangeably.

**Gating:** the pipeline runs as **7 gated phases**; each phase ends with a gate that must return `pass` to advance. A `fail` (including the hard-STOP gates 2 and 4) halts the run and opens an issue. **Phases 1–3 use the GitHub Copilot coding agent** for source-code and documentation analysis.

> Ready-to-run gh-aw workflows and configs for every phase live in [`.github/workflows/`](../.github/workflows/lifecycle/README.md).

---

## 1. Requirements & prerequisites

| Area | Requirement |
|---|---|
| Source control | **GitHub Enterprise** repository (application code + pipeline + Golden Dataset) |
| CI runtime | **GitHub Actions** (Enterprise runners) |
| Orchestration | **GitHub Agentic Workflows** (`gh-aw`) — install the `gh aw` CLI extension |
| Coding agent | **GitHub Copilot coding agent** (for automated API migration PRs) |
| AI platform | **Azure AI Foundry** project (evaluation + model deployments) |
| Judge model | An Azure OpenAI / Foundry reasoning model (e.g. `gpt-5-mini`) deployed for LLM-as-a-judge |
| Gateway | **Azure API Management** (single AI gateway, shadow/canary routing) |
| Observability | **Azure Monitor** + **Application Insights** (workspace-based) |
| Identity | **Microsoft Entra ID** app registration with **federated credentials** (OIDC) for GitHub → Azure |
| Secrets | **Azure Key Vault** (endpoint keys/config); no secrets stored in GitHub |
| Runtime | Python 3.11+ (`azure-ai-projects`, `azure-ai-evaluation`, `azure-identity`) |

**Permissions:** the Entra app needs `Cognitive Services User` on the Foundry resource, `Reader` on the subscription for the model-catalog/retirement query, and `Monitoring Metrics Publisher` / Log Analytics read for reporting.

---

## 2. Repository layout

```
.github/
  workflows/
    ai-model-lifecycle.md           # orchestrator: scheduled entry point; runs phases 1→7 with gates
    phase-1-audit.md … phase-7-cutover.md
    *.lock.yml                      # compiled output of gh aw compile (committed)
    lifecycle/                      # supporting assets (not compiled as workflows)
      config/ { kpi.yml, rollout.yml, cutover.yml }
      memory/ai-models.md           # Model Memory (human-editable, auto-updated)
      skills/ { model-memory, provider-catalog }
eval/
  golden_dataset.jsonl              # 100–500 versioned cases
  run_parallel_eval.py              # old vs new evaluation driver (real, shipped)
app/
  generate_documents.py             # repo's golden-set builder (real, shipped)
# Phases 1/2/6/7 are agent-driven: the Copilot engine performs discovery, canary
# deploy, APIM rollout & cutover with its az/gh CLI tools — no bespoke scripts needed.
reports/                            # generated scorecards (committed by the pipeline)
```

---

## 3. Identity & security (configure first)

1. Create an Entra app registration; add a **federated credential** scoped to the repo/branch (subject `repo:ORG/REPO:ref:refs/heads/main`).
2. Store Azure coordinates as GitHub **Actions variables** (not secrets): `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_FOUNDRY_ENDPOINT`.
3. The workflow requests an OIDC token; no client secret is ever stored. Model endpoint keys stay in **Key Vault** and are read at runtime via managed identity.

```yaml
permissions:
  id-token: write   # OIDC
  contents: write   # commit reports / branches
- uses: azure/login@v2
  with:
    client-id: ${{ vars.AZURE_CLIENT_ID }}
    tenant-id: ${{ vars.AZURE_TENANT_ID }}
    subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
```

---

## 4. Phases 1–3 — audit, target, compatibility (Copilot coding agent)

Phases 1–3 use the **Copilot coding agent** to analyse project documentation and source code.

**Phase 1 — Audit + Model Memory.** Detect which models the project uses, **reading documentation first and falling back to source code**, and persist the result in a repo-resident **Model Memory** (`.github/workflows/lifecycle/memory/ai-models.md`) governed by the [`model-memory`](../.github/workflows/lifecycle/skills/model-memory/SKILL.md) skill (human-editable template; `pinned` rows never auto-changed). Cross-check each model against the **Foundry model catalog / retirement schedule**; flag any within the window (default 120 days). **Gate 1:** ≥1 model resolved.

**Phase 2 — Target model.** Resolve the replacement and its full contract (endpoint, api-version, SDK, parameters, prompt format, quota) via the [`provider-catalog`](../.github/workflows/lifecycle/skills/provider-catalog/SKILL.md) skill; set `refactor_required`. **Gate 2 = hard STOP:** if the target model is **not yet released** (too new / not GA / not in region), halt and open an issue.

**Phase 3 — Compatibility.** Compare the code against the new contract. If incompatible, the coding agent **refactors on a dedicated branch**, runs tests, writes a **compatibility report**, and opens a **PR** for review. **Gate 3:** compatible (or PR opened with passing tests).

---

## 5. Phases 4–5 — Golden Set gate & parallel evaluation

### Phase 4 — Golden Set (hard STOP gate)
A regression baseline is mandatory. **Gate 4 = hard STOP** if `eval/golden_dataset.jsonl` **or** `.github/workflows/lifecycle/config/kpi.yml` is missing (or the set is below the minimum size). Maintain a **static** `golden_dataset.jsonl` of 100–500 historical `[input, context, expected_output]` triples covering **all real production edge cases**, versioned in Git for reproducibility.

### Phase 5 — Parallel A/B (offline) evaluation
Send the **same** dataset to both the **retiring** and **candidate** deployments, score both, diff per-metric, and commit a Markdown report (`reports/eval-<date>.md`). **Gate 5** fails on any regression beyond the tolerances in `config/kpi.yml`, and requires human approval.

The evaluation harness is **pluggable** — pick one:

| Harness | Notes |
|---|---|
| **Azure AI Foundry Evaluation SDK** | native Azure built-in evaluators + graders (default) |
| **Promptflow** | flow-based eval, integrates with Foundry |
| **DeepEval** | pytest-style LLM assertions |
| **Ragas** | RAG-focused metrics |
| **OpenAI Evals** | eval registry / graders |
| **LangSmith** | dataset + evaluator runs |

```python
# example: Azure AI Foundry Evaluation SDK
from azure.ai.evaluation import (
    GroundednessEvaluator, RelevanceEvaluator, CoherenceEvaluator,
    ToolCallAccuracyEvaluator, ContentSafetyEvaluator, AzureOpenAIStringCheckGrader,
)
# run each evaluator for old and new deployment, then diff the aggregate scores vs config/kpi.yml
```

---

## 6. Evaluation classification by application type (choose the right evaluators)

| Application type | Primary evaluators (Azure AI Foundry) | What it protects against |
|---|---|---|
| **Chatbot / assistant** | Coherence, Fluency, Relevance; Model Labeler grader (style/guidelines); Risk & Safety (Hate/Unfairness, Violence, Self-Harm, Indirect Attack/XPIA) | Style drift, over-refusal, tone, jailbreak |
| **RAG system** | Groundedness / Groundedness Pro, Relevance, Retrieval / Document Retrieval | Hallucination, "lost in the middle", poor retrieval |
| **Agent / business automation** | Tool Call Accuracy, Tool Selection, Tool Input Accuracy, Task Adherence, Intent Resolution, Task Navigation Efficiency | Wrong tool/params, instruction drift, inefficient paths |
| **Structured output** | **String Checker** grader (regex/JSON schema), F1/Similarity | Schema breakage, missing keys, malformed JSON/XML |
| **All (cross-cutting)** | Application Insights: **latency, TTFT, target tokens, tracing** | Perf regressions, token/cost inflation, quota erosion |

> Deterministic **graders** (String Checker) validate syntax/schema without an LLM judge — cheaper and 100% reproducible for structural tests.

---

## 7. Validation test-case matrix (what to test on every model swap)

| # | Macro-area | Test cases |
|---|---|---|
| 1 | **Semantic quality / accuracy (regression)** | Groundedness & hallucination (RAG), answer relevance, reasoning/classification stability |
| 2 | **Structural robustness (syntax)** | JSON/XML schema adherence, function-calling correctness, prompt drift vs old system prompt |
| 3 | **Operational performance** | Latency & TTFT, token count/consumption (tokenizer differences), long-context "lost in the middle" recall |
| 4 | **Safety, alignment, localization** | Over-refusal / false positives, jailbreak/prompt-injection resistance, language stability (e.g. Italian grammar & nuance, no literal "americanisms") |

**Workflow:** `Golden Dataset → parallel run (old vs new) → automatic evaluation (LLM-as-a-judge + hard metrics) → deviation analysis → approval / shadow deployment`.

---

## 8. Stage 3 & governed migration — Copilot coding agent

If the replacement requires **new endpoints or protocols**, the agentic workflow assigns the change to the **Copilot coding agent**, which must:

1. Create a **branch** and update the source to call the new model's API.
2. Run **automated tests** to validate the new API calls.
3. Confirm the new model **responds correctly** and answers stay consistent with expectations (re-run the Golden Dataset subset).
4. **Document** the changes (`docs/migration-notes.md`) and open a **PR** (governed `safe-outputs`) for human approval.

---

## 9. Stage 6 — Shadow deployment & rollout (Azure API Management)

Configure APIM as a single AI gateway in front of both deployments:

- **Shadow:** mirror ~10% of live traffic to the candidate; the user still receives the current model's response, but the candidate's response is logged and scored on live data.
- **Pilot → gradual:** progressively shift real traffic once shadow metrics pass.
- **Cutover:** switch 100%, retire the old deployment, keep monitoring active.

APIM also enforces token/rate limits and centralizes endpoint versioning, so a model swap is a gateway config change rather than a client rewrite.

---

## 10. Monitoring & reporting

- **Application Insights** captures per-run **latency, TTFT, target tokens, and traces** for both models (native Foundry integration).
- **Azure Monitor / Workbooks** dashboards visualize deltas and feed the report.
- The pipeline generates a **scorecard** (per-metric old vs new, pass/fail, regressions, cost/latency deltas) and **commits it to `reports/`** so stakeholders can access it in GitHub; optionally it opens an issue/PR summarizing the run.

---

## 11. Stage 0 — The agentic workflow (`gh-aw`)

Author the workflow in markdown, then `gh aw compile` to produce the hardened `.lock.yml`. Run it on a schedule so production and candidate models are validated regularly.

```markdown
---
on:
  schedule:
    - cron: "0 6 * * 1"     # every Monday 06:00 — regular validation
  workflow_dispatch:
permissions: read-all
safe-outputs:
  create-pull-request:
  create-issue:
engine: copilot
---
# AI Model Lifecycle Guardian
1. Run `eval/inventory.py` to detect in-use models and flag any within the retirement window.
2. For each retiring model, run `eval/run_parallel_eval.py` (old vs new) over the Golden Dataset.
3. Write the scorecard to `reports/` and summarize regressions.
4. If the swap needs API changes, hand off to the Copilot coding agent to open a migration PR.
```

Key `gh-aw` properties leveraged: read-only by default, **`safe-outputs`** for governed writes (issues/PRs), `cron` scheduling, OIDC to Azure, and MCP tools for Azure/GitHub access.

The orchestrator ([`.github/workflows/ai-model-lifecycle.md`](../.github/workflows/ai-model-lifecycle.md)) runs the 7 phases in order and enforces the gates; each phase also exists as a standalone workflow ([`phase-1-audit.md`](../.github/workflows/phase-1-audit.md) … [`phase-7-cutover.md`](../.github/workflows/phase-7-cutover.md)) so it can be run on demand. Rollout and cutover parameters (traffic %, durations, schedule, rollback) are configured in [`lifecycle/config/rollout.yml`](../.github/workflows/lifecycle/config/rollout.yml) and [`lifecycle/config/cutover.yml`](../.github/workflows/lifecycle/config/cutover.yml).

---

## 12. Rollout checklist

- [ ] Entra OIDC federated credential + Key Vault configured (no secrets in GitHub)
- [ ] Model Memory (`.github/workflows/lifecycle/memory/ai-models.md`) initialized from the template
- [ ] `golden_dataset.jsonl` seeded with real production edge cases
- [ ] Evaluators selected per application type (Section 6); harness chosen (Section 5)
- [ ] Retirement-detection window set (e.g. 120 days)
- [ ] KPI/regression thresholds defined in `config/kpi.yml` (Gate 5)
- [ ] `config/rollout.yml` and `config/cutover.yml` reviewed (traffic %, schedule, rollback)
- [ ] Every phase gate verified; hard-STOP behaviour tested for gates 2 and 4
- [ ] APIM shadow routing at 10% before pilot
- [ ] Application Insights dashboards for latency/TTFT/tokens
- [ ] `gh aw compile` run and `.lock.yml` committed
- [ ] Scheduled orchestrator run verified; scorecard committed to `reports/`
