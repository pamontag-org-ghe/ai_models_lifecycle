---
# Phase 1 — Audit model
on:
  workflow_dispatch:
permissions:
  contents: read             # writes go through safe-outputs (push-to-pull-request-branch)
  id-token: write
  copilot-requests: write
engine:
  id: copilot
  model: opus?effort=high
safe-outputs:
  create-issue:
  push-to-pull-request-branch:
tools:
  bash: [":*"]
  github:
    allowed: [get_file_contents]
---

# Phase 1 — Audit model (Copilot coding agent)

**Goal:** know exactly which AI models the project uses and flag any nearing retirement. Maintain the **Model Memory** file.

## Coding-agent analysis
1. If `.github/workflows/lifecycle/memory/ai-models.md` exists, load it as the baseline.
2. Detect current usage:
   - Read project **documentation** first (`README*`, `docs/**`, ADRs). If it names the models, extract them.
   - Otherwise scan **source code** for model usage (client constructors, deployment names, config, IaC).
3. Reconcile with the baseline per the `model-memory` skill (append new, update versions, never touch `pinned` rows; open an issue on conflict).
4. Query the Foundry model catalog for each model's **retirement date**.

## How the agent runs this phase
No bespoke scripts are required — the Copilot agent performs the discovery itself using its
`bash`/`az` tools:
```bash
# OIDC login (Entra ID → DefaultAzureCredential)
az login --identity 2>/dev/null || az account show

# static discovery of model usage across the repo (docs first, then code)
grep -rEni "deployment|model=|gpt-|o[0-9]|text-embedding|azure_openai|AzureOpenAI|Foundry" \
  --include=*.md --include=*.py --include=*.cs --include=*.ts --include=*.bicep . || true

# retirement dates from the Foundry / Azure OpenAI model catalog
az cognitiveservices model list --location "$AZURE_REGION" \
  --query "[].{model:model.name, version:model.version, retirement:model.deprecation.inference}" -o table
```
The agent then **writes/updates** `.github/workflows/lifecycle/memory/ai-models.md` per the
`model-memory` skill (append new, update versions, never touch `pinned` rows; open an issue on
conflict) and emits `models_flagged.json` = `{id, model, version, retirement_date}` for models
inside the window (default 120 days).

## Gate 1
- **pass** if the Model Memory is present/updated **and** ≥1 model resolved.
- **fail** if no model can be determined from docs or code → open issue `Phase 1: no AI model detected`.

## Output
`models_flagged.json` → list of `{id, model, version, retirement_date}` inside the retirement window; consumed by Phase 2. Commit the updated `ai-models.md`.
