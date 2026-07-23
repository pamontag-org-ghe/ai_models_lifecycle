---
# Phase 6 — Rollout
on:
  workflow_dispatch:
    inputs:
      stage:
        type: choice
        options: [shadow, pilot, gradual]
        default: shadow
permissions:
  contents: read
  id-token: write
engine: copilot
safe-outputs:
  create-issue:
  add-comment:
tools:
  bash: [":*"]
---

# Phase 6 — Rollout

**Goal:** progressively deliver the candidate model through Azure API Management per `config/rollout.yml`, monitoring live performance in Azure.

## Stages (from config/rollout.yml)
`shadow` (mirror 10%) → `pilot` (split 10%) → `gradual` (25/50/75). Each stage must satisfy its `promote_if` guard before advancing.

## Commands
```bash
az login --service-principal --federated-token "$ACTIONS_ID_TOKEN" \
  --username "$AZURE_CLIENT_ID" --tenant "$AZURE_TENANT_ID"

# apply the current stage's traffic policy to APIM (mirror or weighted split)
python ops/rollout.py apply --config .github/workflows/lifecycle/config/rollout.yml \
  --stage "${{ inputs.stage }}"

# watch Azure Monitor / App Insights for the guard window
python ops/rollout.py watch --config .github/workflows/lifecycle/config/rollout.yml \
  --stage "${{ inputs.stage }}" --app-insights "$APPINSIGHTS_ID"
```

## Monitoring
Application Insights / Azure Monitor track error rate, p95 latency, TTFT and token usage for the candidate backend. `auto_rollback: true` reverts to the current backend on breach.

## Gate 6
- **pass** if the stage's `promote_if` conditions hold for the full `duration_hours`.
- **fail** if a guard breaches → auto-rollback, open issue, halt (do not proceed to cutover).
