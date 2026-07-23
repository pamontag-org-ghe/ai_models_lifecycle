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
engine: copilot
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

## Deploy the candidate as a canary
> **Capacity tip:** to mitigate quota constraints, deploy the canary in a **separate Azure
> subscription**. A distinct subscription gets a **fresh set of regional quotas**, improving
> the chance of successful provisioning of the new Azure OpenAI model.

```bash
az login --service-principal --federated-token "$ACTIONS_ID_TOKEN" \
  --username "$AZURE_CLIENT_ID" --tenant "$AZURE_TENANT_ID"

# deploy the resolved target as a CANARY in the canary subscription (fresh regional quota)
az account set --subscription "$AZURE_CANARY_SUBSCRIPTION_ID"
python ops/deploy_canary.py --target target.json \
  --resource-group "$CANARY_RG" --region "$CANARY_REGION" \
  --out canary.json   # => { candidate_deployment, endpoint, api_version }
```

## Commands
```bash
python eval/target.py --flagged models_flagged.json \
  --prefer "${{ inputs.prefer }}" --out target.json
# target.json => { model, version, endpoint, sdk, api_version, params,
#                  prompt_notes, refactor_required, target_available }
```

## Gate 2 — HARD STOP
- **fail (STOP)** if `target_available == false` (the intended replacement is **not yet released** / not GA / not in region). The model is "too new".
  → open issue `Phase 2: target model not yet released — pipeline stopped` and halt.
- **pass** if a released target is resolved **and** the canary is deployed. Pass `target.json`, `canary.json` (and `refactor_required`) to Phase 3.
