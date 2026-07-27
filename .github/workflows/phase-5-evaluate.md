---
# Phase 5 — Evaluate (parallel old vs new)
on:
  workflow_dispatch:
permissions:
  contents: read             # the eval report is committed via safe-outputs (create-pull-request)
  id-token: write
  copilot-requests: write
engine:
  id: copilot
  model: any
checkout:
  fetch-depth: 0          # full history so origin/<base> is available for gh-aw merge-base patch generation
steps:
  - name: Azure login (OIDC → DefaultAzureCredential / az CLI)
    uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
network:
  allowed:
    - defaults
    - login.microsoftonline.com
    - login.microsoft.com
    - management.azure.com
    - msfoundryswctl.services.ai.azure.com
safe-outputs:
  create-issue:
  add-comment:
  create-pull-request:
    draft: true
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
tools:
  bash: [":*"]
---

# Phase 5 — Evaluate

**Goal:** **parallel old vs new → generate dataset → evaluate → commit reports.** Run the
**current** and **candidate (canary)** models in parallel over the Golden Set, score them with an
LLM-as-a-judge, capture the operational KPIs, and commit a Markdown report with deltas and any
regressions.

> Use the **`aoai-migration-evaluation`** skill for the evaluation methodology (A/B comparison,
> LLM-as-Judge, RAG/tool-calling/classification metrics, regression thresholds, go/no-go).

## Evaluation harness (pluggable)
Use any of these interchangeably — the pipeline is harness-agnostic:
**Azure AI Foundry Evaluation SDK · Promptflow · DeepEval · Ragas · OpenAI Evals · LangSmith**.
The example below uses the Foundry Evaluation SDK. The **LLM judge** is a **GPT-5.x** deployment
(`config/kpi.yml → judge.deployment_name`).

## KPI measurement services (Microsoft)
Each KPI is measured with a dedicated Azure service and folded into the report:

| KPI | Measurement | Azure service |
|-----|-------------|---------------|
| Latency & Throughput | custom telemetry metrics | **Azure Monitor** |
| Load & Capacity | load testing, concurrency simulations | **Azure Load Testing** |
| Output Quality | automated evaluation frameworks (LLM-judge GPT-5.x) | **Azure AI Foundry Evaluations** |
| Cost per Token | financial analysis | **Azure Cost Management** |

## Commands
```bash
az login --service-principal --federated-token "$ACTIONS_ID_TOKEN" \
  --username "$AZURE_CLIENT_ID" --tenant "$AZURE_TENANT_ID"

# 1) run current ($MODEL_NAME) vs candidate ($TARGET_MODEL, resolved in Phase 2) over the
#    same golden set (quality) with the GPT-5.x LLM-judge; thresholds in config/kpi.yml
python -m eval.run_parallel_eval \
  --golden eval/golden_dataset.jsonl \
  --current  "$MODEL_NAME" \
  --candidate "$TARGET_MODEL" \
  --report reports/eval-$(date +%F).md

# 2) Load & Capacity — concurrency simulation via Azure Load Testing
az load test-run create --test-id model-canary-load \
  --load-test-resource "$LOAD_TEST_RESOURCE" --description "candidate capacity check"

# 3) Cost per Token — pull candidate spend via Azure Cost Management
python ops/cost_report.py --scope "$AZURE_CANARY_SUBSCRIPTION_ID" \
  --deployment "$CANDIDATE_DEPLOYMENT" --append reports/eval-$(date +%F).md

# NOTE: do NOT git commit/push from the sandbox (it is discarded). Just write the report
# file(s) under reports/ — the create-pull-request safe-output persists them (see below).
```

Latency/throughput come from **Azure Monitor** custom metrics emitted during the run; the report
merges quality scores, operational KPIs and cost into one artifact.

## Gate 5
- **pass** if the regression gate in `config/kpi.yml` passes (`allowed_failures: 0`) **and** the required human approval is recorded.
- **fail** if any metric breaches its threshold or regresses beyond tolerance → open issue linking the report; halt.

## Output & persistence
`reports/eval-<date>.md`, accessible to stakeholders. **Follow these steps EXACTLY:**
1. Write the report file(s) under `reports/`.
2. **Commit on the branch already checked out:** `git add -A && git commit -m "Phase 5: evaluation report"`.
   Do **NOT** create or switch branches (no `git checkout -b` / `git switch -c` / `git branch`) and
   do **NOT** `git push`. gh-aw builds the PR patch from commits on the **checked-out** branch;
   committing on a NEW branch (or not committing) → no new commits → PR fails with
   *"No commits were found"*.
3. Invoke the **`create-pull-request` safe-output** — mandatory (without it: `noop`, nothing saved).
4. For the PR **`base`**, pass the value of `GITHUB_REF_NAME` (allowed: `audit`, `main`; fall back to
   `main` if empty). Do **NOT** derive base from `git`.
