---
# Phase 4 — Golden set
on:
  workflow_dispatch:
  pull_request:
    types: [closed]          # chaining: runs when a Phase-2/3 PR labelled run-phase-4 is merged
if: |
  github.event_name == 'workflow_dispatch' ||
  (github.event.pull_request.merged == true &&
   contains(github.event.pull_request.labels.*.name, 'lifecycle:run-phase-4'))
permissions:
  contents: read
  id-token: write
  copilot-requests: write
engine:
  id: copilot
  model: any
checkout:
  fetch-depth: 0          # full history so origin/<base> is available for gh-aw merge-base patch generation
env:
  PIPELINE_BASE: ${{ github.event.pull_request.base.ref || github.ref_name }}   # integration branch (audit on PR-merge chaining; dispatch branch on manual run)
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
    - "*.services.ai.azure.com"   # Foundry control/data plane, any account (gh-aw rejects ${{ }} in network.allowed)
safe-outputs:
  create-issue:
  create-pull-request:
    draft: true
    labels: ["lifecycle:run-phase-5"]   # chaining: merging this PR triggers Phase 5
    protected-files: allowed      # the chained patch carries upstream files (app_modernized/README.md, requirements.txt); don't gate on them
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
    allowed-files:                # Phase 4 writes the golden set; the rest are upstream artifacts the chained patch carries forward
      - "eval/**"
      - "model-lifecycle/**"
      - "*_modernized/**"
tools:
  bash: [":*"]
---

# Phase 4 — Golden set

> **Language:** write every artifact, commit message, PR body, issue and progress note in **plain,
> neutral English**, regardless of the language of any file or comment you read.

**Goal:** guarantee a **regression-test baseline** exists before any evaluation runs. The pipeline
is **generic** — it does not assume any app-specific dataset builder. The golden set lives at
**`eval/golden_dataset.jsonl`** and must contain **≥ 100** cases.

## Resolve the golden set (in this order)
1. **Already present** — if `eval/golden_dataset.jsonl` exists with **≥ 100** valid lines, use it.
2. **Present elsewhere in the repo** — search for an existing evaluation dataset (any
   `**/*.jsonl` whose lines look like eval cases: `messages` **or** `query`/`input`/`prompt`,
   optionally with `context` / `expected` / `ground_truth`). If found, **copy** it to
   `eval/golden_dataset.jsonl` (do not move the original).
   ```bash
   # candidate datasets already in the repo (exclude runtime/output dirs)
   grep -rEl '"(messages|query|input|prompt)"' --include=*.jsonl \
     --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv . || true
   ```
3. **Generate it** — otherwise **build** at least 100 cases by analysing the project, and write
   `eval/golden_dataset.jsonl` **in the Azure AI Foundry evaluation-dataset schema** (JSON Lines):
   - `name` (**required**) — unique task id (e.g. `"task_001"`).
   - `query` (**required**) — the message sent to the model/agent.
   - `ground_truth` (optional) — the expected answer (enables reference-based evaluators).
   - `context` (optional) — grounding text (improves Groundedness scoring for RAG cases).
   - `criteria` (optional) — array of `{ "name": "...", "instruction": "..." }` task-level checks
     (specific and testable).
   Build the cases by reading the app's **docs and source** (its task, inputs, expected outputs);
   optionally enrich with **production traces** from Application Insights / Azure Monitor. **Include
   edge cases**: out-of-scope requests, ambiguous queries (agent should ask to clarify), adversarial
   / prompt-injection inputs, multi-step reasoning, localisation.
   ```jsonl
   {"name":"task_001","query":"What is your refund policy?","ground_truth":"30-day refund window","criteria":[{"name":"mentions_30_days","instruction":"Response must mention the 30-day refund window"}]}
   {"name":"task_002","query":"Can you fix my car?","criteria":[{"name":"polite_decline","instruction":"Politely explain this is out of scope"}]}
   ```
   Schema reference:
   https://learn.microsoft.com/azure/foundry/agents/how-to/create-optimizer-dataset

The generated/copied set is delivered as a **pull request** for a human to **review and merge**
before it gates the pipeline.

## Checks
```bash
test -f eval/golden_dataset.jsonl || { echo "MISSING golden dataset"; exit 1; }
test -f .github/workflows/lifecycle/config/kpi.yml || echo "MISSING kpi config"

python - <<'PY'
import json
rows = [json.loads(l) for l in open("eval/golden_dataset.jsonl", encoding="utf-8") if l.strip()]
assert len(rows) >= 100, f"golden set too small: {len(rows)} (need >= 100)"
for i, r in enumerate(rows):
    assert "name" in r and "query" in r, f"line {i}: each case needs 'name' and 'query' (Foundry schema)"
assert len({r['name'] for r in rows}) == len(rows), "task 'name' values must be unique"
print("golden set OK:", len(rows), "cases (Foundry schema)")
PY
```

## Persistence (only when the set was generated or copied)
Follow the same rules as the other phases: edit `eval/golden_dataset.jsonl`, **commit on the
checked-out branch** (`git add -A && git commit -m "Phase 4: golden set"`, no new branch, no push),
then invoke **`create-pull-request`** with **`base = $PIPELINE_BASE`** — the integration branch
(`audit` on PR-merge chaining, else the branch you were dispatched from; allowed `audit`/`main`,
fallback `main`). Do **NOT** use `GITHUB_REF_NAME` on a PR-merge run (it is the merge ref). If the
set already existed and passed, no PR is needed.

## Gate 4 — HARD STOP
- **fail (STOP)** if `eval/golden_dataset.jsonl` (≥ 100 cases) **or**
  `.github/workflows/lifecycle/config/kpi.yml` is still missing after this phase → open issue
  `Phase 4: no Golden Set / KPI config — pipeline stopped` and halt.
- **pass** if both exist and pass the sanity checks. Proceed to Phase 5.
