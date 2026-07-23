---
# Phase 1 — Audit model
on:
  workflow_dispatch:
permissions:
  contents: read             # persistence goes through safe-outputs (create-pull-request)
  id-token: write
  copilot-requests: write
engine:
  id: copilot
  model: any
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
  create-pull-request:
    draft: true
tools:
  bash: [":*"]
  github:
    allowed: [get_file_contents]
---

# Phase 1 — Audit model (Copilot coding agent)

**Goal:** know exactly which AI models the project uses and flag any nearing retirement. Maintain the **Model Memory** file.

## Coding-agent analysis
1. If `.github/workflows/lifecycle/memory/ai-models.md` exists, load it as the baseline.
2. Detect current usage **from application source code** (not configuration or docs alone):
   - Read project **documentation** first (`README*`, `docs/**`, ADRs) for declared models.
   - Then confirm each model is **actually invoked in code** — passed to an SDK/client call
     (e.g. `AzureOpenAIResponsesClient(deployment_name=...)`, `responses.create(model=...)`,
     `chat.completions.create(model=...)`). A model that appears only in a `.env`, a workflow
     file, a diagram or prose is a **dead-end reference** and must NOT be flagged.
   - **Exclude** non-application folders from the scan: `.github/`, `output/`, `assets/`,
     `data/`, `.git/`, `node_modules/`, `.venv/`.
3. Reconcile with the baseline per the `model-memory` skill (append new, update versions, never touch `pinned` rows; open an issue on conflict).
4. Query the Foundry model catalog for each model's **retirement date**.

## How the agent runs this phase
No bespoke scripts are required — the Copilot agent performs the discovery itself using its
`bash`/`az` tools:
```bash
# OIDC login (Entra ID → DefaultAzureCredential)
az login --identity 2>/dev/null || az account show

# static discovery of model usage in APPLICATION SOURCE only
# (exclude pipeline/docs/config dirs; match real SDK/client call sites, not dead-end config)
grep -rEn "deployment_name|responses\.create|chat\.completions\.create|AzureOpenAI|OpenAIResponsesClient|model[[:space:]]*=[[:space:]]*[\"']" \
  --include=*.py --include=*.cs --include=*.ts --include=*.js --include=*.java \
  --exclude-dir=.github --exclude-dir=output --exclude-dir=assets --exclude-dir=data \
  --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv . || true

# retirement dates from the Foundry / Azure OpenAI model catalog
az cognitiveservices model list --location "$AZURE_REGION" \
  --query "[].{model:model.name, version:model.version, retirement:model.deprecation.inference}" -o table
```
The agent then **writes/updates** `.github/workflows/lifecycle/memory/ai-models.md` per the
`model-memory` skill (append new, update versions, never touch `pinned` rows; open an issue on
conflict) and emits `models_flagged.json` = `{id, model, version, retirement_date}` for models
inside the window (default 120 days).

> **Persistence:** just edit the files in the workspace — do **not** run `git commit`/`git push`
> yourself (a sandbox commit is discarded). gh-aw captures your file changes and opens a
> **pull request** automatically via the `create-pull-request` safe-output.

## Gate 1
- **pass** if the Model Memory is present/updated **and** ≥1 model is resolved **from an actual code call site**.
- **fail** if no model is *used in application code* (docs/config-only mentions do not count) → open issue `Phase 1: no AI model detected`.

## Output
`models_flagged.json` → list of `{id, model, version, retirement_date}` inside the retirement window; consumed by Phase 2. The updated `ai-models.md` (+ `models_flagged.json`) is delivered as an automatically-opened **pull request** (via `create-pull-request`).
