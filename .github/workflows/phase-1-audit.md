---
# Phase 1 — Audit model
on:
  workflow_dispatch:
permissions:
  contents: write            # commit the updated Model Memory
  id-token: write
engine: copilot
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

## Commands
```bash
# OIDC login
az login --service-principal --federated-token "$ACTIONS_ID_TOKEN" \
  --username "$AZURE_CLIENT_ID" --tenant "$AZURE_TENANT_ID"

# static discovery fallback (examples)
grep -rEni "deployment|model=|gpt-|text-embedding|azure_openai" src/ || true

# refresh retirement dates from the model catalog + update memory
python eval/inventory.py --memory .github/workflows/lifecycle/memory/ai-models.md \
  --window-days 120 --out models_flagged.json
```

## Gate 1
- **pass** if the Model Memory is present/updated **and** ≥1 model resolved.
- **fail** if no model can be determined from docs or code → open issue `Phase 1: no AI model detected`.

## Output
`models_flagged.json` → list of `{id, model, version, retirement_date}` inside the retirement window; consumed by Phase 2. Commit the updated `ai-models.md`.
