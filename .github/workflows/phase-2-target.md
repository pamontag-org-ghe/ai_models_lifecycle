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
env:
  # Share the az CLI session (written by azure/login) with the agent sandbox so the
  # agent can run management-plane `az` provisioning commands within the run.
  AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure
  AZURE_REGION: ${{ vars.AZURE_REGION }}
  AZURE_CANARY_SUBSCRIPTION_ID: ${{ vars.AZURE_CANARY_SUBSCRIPTION_ID }}
  CANARY_FOUNDRY_ACCOUNT: ${{ vars.CANARY_FOUNDRY_ACCOUNT }}
  CANARY_RG: ${{ vars.CANARY_RG }}
steps:
  - name: Azure login (OIDC → shared az session)
    uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
  - name: Fetch model catalog into the workspace
    shell: bash
    run: |
      az cognitiveservices model list --location "${{ vars.AZURE_REGION }}" -o json \
        > model-catalog.json 2>/dev/null || echo '[]' > model-catalog.json
network:
  allowed:
    - defaults
    - login.microsoftonline.com
    - login.microsoft.com
    - management.azure.com
    - msfoundryswctl.services.ai.azure.com
    - learn.microsoft.com          # Microsoft Learn model-retirement / replacement docs
safe-outputs:
  create-issue:
  create-pull-request:
    draft: true
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
tools:
  bash: [":*"]
---

# Phase 2 — Target & Deploy

**Goal:** for every model near retirement, resolve a **documented replacement**, record it in the
Model Memory, and provision a **canary** deployment of the replacement.

## Inputs (the Model Memory is the single durable hand-off between phases)
- `model-lifecycle/memory/ai-models.md` — the Model Memory, read from the **merged `main`**.
  **Recompute the flagged set from it**: the `## Models in use` rows whose **retirement date** is
  < 120 days away. There is no cross-run `models_flagged.json` dependency — the memory is the
  source of truth.
- `model-catalog.json` — available Azure models in the region (fetched by the setup step of this run).

## What the agent does
For **each model whose retirement date is < 120 days away** (from the `## Models in use` table of the Model Memory):

1. **Resolve the substitute — a flagged model MUST always get a replacement.** Work through this
   ordered fallback chain and stop at the first that yields a **GA model that exists in
   `model-catalog.json` for the region** (so it can actually be deployed):
   1. The catalog's `replacementConfig` for the retiring model (`microsoft_recommended`).
   2. The **"Suggested replacement"** column of the Microsoft Learn *model-retirement schedule*
      (`https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/model-retirement-schedule`
      and `.../concepts/model-retirements`).
   3. The newest GA model in the **same family** present in `model-catalog.json` (`latest`).
   4. **Your own knowledge** — if none of the above resolves, pick the closest GA model in the
      catalog by **capability and cost** (context window, modality, reasoning tier, price band).
      State the reasoning in the Model Memory note and in the PR body.
   > **Supportability guard (mandatory):** the chosen substitute **must have its own retirement
   > date at least 180 days in the future** (or no announced retirement). Reject any candidate
   > whose retirement is < 180 days away — replacing a retiring model with another short-lived one
   > is pointless — and move to the next option in the chain. Read each candidate's retirement from
   > `model-catalog.json` (`.model.deprecation.inference`) and/or the Microsoft Learn schedule.
   > A **missing / null `replacementConfig` is NOT a stop condition.** If the model is within the
   > retirement window you **must** carry a substitute forward — only fall to Gate 2 if the region
   > catalog contains **no deployable GA model at all** that also clears the 180-day window.
2. **Record the substitute in the Model Memory** — add/update a row in the
   `## Replacements / migration targets` table with `status: planned` (see the `model-memory` skill).
3. **Ensure the canary Foundry account exists** on the canary subscription (idempotent):
   ```bash
   az account set --subscription "$AZURE_CANARY_SUBSCRIPTION_ID"
   if ! az cognitiveservices account show -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" >/dev/null 2>&1; then
     az cognitiveservices account create -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
       --kind AIServices --sku S0 --location "$AZURE_REGION" --yes
   fi
   ```
4. **Ensure the substitute model is deployed** on the canary Foundry (idempotent). Use the
   substitute deployment name you resolved in step 1 as `$SUBSTITUTE`:
   ```bash
   if ! az cognitiveservices account deployment show -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
        --deployment-name "$SUBSTITUTE" >/dev/null 2>&1; then
     az cognitiveservices account deployment create -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
       --deployment-name "$SUBSTITUTE" --model-name "$SUBSTITUTE" --model-version "latest" \
       --model-format OpenAI --sku-name GlobalStandard --sku-capacity 1
   fi
   CANARY_ENDPOINT=$(az cognitiveservices account show -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
     --query "properties.endpoint" -o tsv)
   ```
   > **Capacity tip:** a separate canary subscription provides **fresh regional quotas**, improving
   > provisioning success for the new model.
5. **Update the Model Memory** with the substitute **deployment name + endpoint** pointers and set
   `status: canary-deployed` in the `## Replacements / migration targets` table.

## Output & persistence
- **Required final step:** after editing `model-lifecycle/memory/ai-models.md`, you **MUST**
  invoke the **`create-pull-request` safe-output** to persist it. Writing the file alone does
  **not** open a PR — the run reports `noop` and nothing is saved. Always finish by requesting the
  pull request, even if the memory looks already up to date.
- **Do NOT run any git command** — no `git checkout -b` / `git switch -c` / `git branch` /
  `git add` / `git commit` / `git push` / `git rm`. Just leave your edited file(s) in the working
  tree; gh-aw builds the branch, commit and PR from those changes. If you create a branch or commit
  yourself, gh-aw pins the base to your own `HEAD` and the PR fails with *"No commits were found"*.
- **PR base branch:** pass the value of the `GITHUB_REF_NAME` env var (e.g. `audit` or `main`) as
  the `base` (allowed: `audit`, `main`). Do **NOT** derive it from `git`. If `GITHUB_REF_NAME` is
  empty, fall back to `main`.
- The **durable hand-off to Phase 3 is the memory `## Replacements / migration targets` table**
  (substitute model + version + canary deployment + canary endpoint). Any `target.json` /
  `canary.json` you write are per-run conveniences only, not a cross-run dependency.

## Gate 2 — HARD STOP (last resort only)
- **fail (STOP)** only if a flagged model has **no deployable GA substitute of any kind** — i.e.
  the region `model-catalog.json` contains no GA model in the same capability class **whose own
  retirement is ≥ 180 days away** after the full fallback chain (including your own knowledge) →
  open issue `Phase 2: no deployable substitute found — pipeline stopped` and halt. A missing/null
  `replacementConfig` alone is **not** a stop.
- **pass** if every flagged model has a substitute resolved (from config, docs, family, or reasoned
  knowledge), the substitute clears the **180-day supportability window**, **and** its canary
  deployment exists.
