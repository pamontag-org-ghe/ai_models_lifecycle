---
# Phase 7 — Cutover
on:
  workflow_dispatch:
  schedule:
    - cron: "0 2 1 9 *"       # example: 02:00 UTC on 1 Sep (see config/cutover.yml)
permissions:
  contents: read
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
  add-comment:
tools:
  bash: [":*"]
---

# Phase 7 — Cutover

**Goal:** switch 100% of traffic to the candidate model and retire the current one, on the schedule in `config/cutover.yml`, with monitored verification and instant rollback.

## How the agent runs this phase
Following `lifecycle/config/cutover.yml`, the Copilot agent uses its `az` tool to switch the
APIM backend to the candidate, verifies with a smoke run of the golden set, and decommissions
the old deployment once clean.
```bash
# 1) promote candidate to 100% on the APIM backend (weighted split -> single backend)
az apim api update --resource-group "$APIM_RG" --service-name "$APIM_NAME" \
  --api-id "$APIM_API_ID" --set 'properties.value=@cutover-policy.xml'

# 2) post-switch smoke run over the golden set (reuses the real eval harness)
python -m eval.run_parallel_eval --current "$TARGET_MODEL" \
  --candidate "$TARGET_MODEL" --limit 25 --report reports/cutover-smoke.md

# 3) decommission the retired deployment after the grace period (only if verify passed)
az cognitiveservices account deployment delete \
  --name "$FOUNDRY_ACCOUNT" --resource-group "$RG" --deployment-name "$MODEL_NAME"
```

## Monitoring & rollback
Azure Monitor / App Insights are watched for `observation_window_min`. If `error_rate` or
`p95_latency` breach the thresholds, the agent re-applies the previous APIM policy to repoint
to the retiring backend instantly.

## Gate 7
- **pass** if the smoke run + regression gate pass and the observation window is clean → the old model is retired after `grace_period_hours` and the Model Memory row is updated to `retired`.
- **fail** → rollback, open issue, keep the current model live.
