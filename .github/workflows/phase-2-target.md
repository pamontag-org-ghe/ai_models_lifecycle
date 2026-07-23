---
# Phase 2 — Target & Deploy
on:
  workflow_dispatch:
    inputs:
      prefer:
        type: choice
        options: [microsoft_recommended, latest]
        default: microsoft_recommended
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
tools:
  bash: [":*"]
---

# Phase 2 — Target & Deploy

**Goal:** resolve a concrete replacement for each flagged model, gather its technical contract using the `provider-catalog` skill, and **deploy it as a canary** ready for parallel evaluation.

## Steps
1. For each entry in `models_flagged.json`, resolve the target according to `prefer`
   (`microsoft_recommended` = designated successor; `latest` = newest GA in family).
2. Collect: endpoint, api-version, SDK/client, parameters (context window, tool schema),
   prompt format, quota/region availability.
3. Decide `refactor_required` (endpoint/API/SDK/params/prompt differ from current).
4. **Deploy the target as a canary** alongside the current model (see below).

## How the agent runs this phase
No bespoke scripts are required — the Copilot agent resolves the target via the
`provider-catalog` skill and deploys the canary with its `az` tool.

```bash
# 1) resolve the successor + its contract from the Azure OpenAI / Foundry catalog
az cognitiveservices model list --location "$AZURE_REGION" -o json
# The agent writes target.json =>
#   { model, version, endpoint, sdk, api_version, params, prompt_notes,
#     refactor_required, target_available }

# 2) deploy the resolved target as a CANARY (fresh regional quota in a separate subscription)
#    $TARGET_MODEL is the successor the agent resolved in step 1 (NOT pre-configured).
az account set --subscription "$AZURE_CANARY_SUBSCRIPTION_ID"
az cognitiveservices account deployment create \
  --name "$CANARY_FOUNDRY_ACCOUNT" --resource-group "$CANARY_RG" \
  --deployment-name "$TARGET_MODEL" \
  --model-name "$TARGET_MODEL" --model-version "latest" \
  --model-format OpenAI --sku-capacity 1 --sku-name "GlobalStandard"
# The agent records canary.json => { candidate_deployment: $TARGET_MODEL, endpoint, api_version }
```

> **Capacity tip:** deploying the canary in a **separate Azure subscription** gives a
> **fresh set of regional quotas**, improving the chance of successful provisioning of the
> new Azure OpenAI model.
- **fail (STOP)** if `target_available == false` (the intended replacement is **not yet released** / not GA / not in region). The model is "too new".
  → open issue `Phase 2: target model not yet released — pipeline stopped` and halt.
- **pass** if a released target is resolved **and** the canary is deployed. Pass `target.json`, `canary.json` (and `refactor_required`) to Phase 3.
