---
# Phase 6 — Rollout
on:
  workflow_dispatch:
    inputs:
      stage:
        type: choice
        options: [shadow, pilot, gradual]
        default: shadow
  pull_request:
    types: [closed]          # chaining: runs when a Phase-5 PR labelled run-phase-6 is merged
if: |
  github.event_name == 'workflow_dispatch' ||
  (github.event.pull_request.merged == true &&
   contains(github.event.pull_request.labels.*.name, 'lifecycle:run-phase-6'))
permissions:
  contents: read
  id-token: write
  copilot-requests: write
engine:
  id: copilot
  model: any
env:
  AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure
  AZURE_CORE_COLLECT_TELEMETRY: "false"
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
  add-comment:
tools:
  bash: [":*"]
---

# Phase 6 — Rollout

> **Language:** write every artifact, commit message, PR body, issue and progress note in **plain,
> neutral English**, regardless of the language of any file or comment you read.

**Goal:** progressively deliver the candidate model through Azure API Management per `config/rollout.yml`, monitoring live performance in Azure.

> Use the **`aoai-migration-plan`** skill for phased-rollout structure (shadow → pilot → gradual),
> gate criteria, risk register, and rollback strategy.

## Stages (from config/rollout.yml)
`shadow` (mirror 10%) → `pilot` (split 10%) → `gradual` (25/50/75). Each stage must satisfy its `promote_if` guard before advancing.

## How the agent runs this phase
The Copilot agent reads `lifecycle/config/rollout.yml` and applies the stage's traffic policy
to Azure API Management with its `az` tool, then watches Azure Monitor for the guard window.
```bash
# apply the current stage's traffic policy (mirror or weighted split) to the APIM API
az apim api update --resource-group "$APIM_RG" --service-name "$APIM_NAME" \
  --api-id "$APIM_API_ID" --set 'properties.value=@rollout-policy.xml'

# query the guard metrics over the observation window
az monitor app-insights query --app "$APPINSIGHTS_ID" \
  --analytics-query "requests | summarize p95=percentile(duration,95), errors=countif(success==false) | project p95, errors"
```
If the stage's `promote_if` guard breaches, the agent re-applies the previous (current-backend)
policy — the `auto_rollback: true` behaviour in `rollout.yml`.

## Monitoring
Application Insights / Azure Monitor track error rate, p95 latency, TTFT and token usage for the candidate backend. `auto_rollback: true` reverts to the current backend on breach.

## Gate 6
- **pass** if the stage's `promote_if` conditions hold for the full `duration_hours`.
- **fail** if a guard breaches → auto-rollback, open issue, halt (do not proceed to cutover).
