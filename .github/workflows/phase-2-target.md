---
# Phase 2 — Target & Deploy
on:
  workflow_dispatch:
    inputs:
      prefer:
        type: choice
        options: [microsoft_recommended, latest]
        default: microsoft_recommended
  pull_request:
    types: [closed]          # chaining: runs when a Phase-1 PR is merged (see if: guard)
if: |
  github.event_name == 'workflow_dispatch' ||
  (github.event.pull_request.merged == true &&
   contains(github.event.pull_request.labels.*.name, 'lifecycle:run-phase-2'))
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
  # Share the az CLI session (written by azure/login) with the agent sandbox so the
  # agent can run management-plane `az` provisioning commands within the run.
  AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure
  AZURE_CORE_COLLECT_TELEMETRY: "false"   # stop az CLI phoning home (dc.services.visualstudio.com)
  PIPELINE_BASE: ${{ github.event.pull_request.base.ref || github.ref_name }}   # integration branch (audit on PR-merge chaining; dispatch branch on manual run)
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
  - name: Record current UTC date (retirement-window math must NOT rely on the model's own guess)
    shell: bash
    run: date -u +%Y-%m-%dT%H:%M:%SZ | tee today-utc.txt
  - name: Resolve retirement window (days) — default 120, override via MODEL_RETIREMENT_WINDOW_DAYS repo variable
    shell: bash
    run: echo "${{ vars.MODEL_RETIREMENT_WINDOW_DAYS || '120' }}" | tee retirement-window-days.txt
network:
  allowed:
    - defaults
    - login.microsoftonline.com
    - login.microsoft.com
    - management.azure.com
    - "*.services.ai.azure.com"   # Foundry control/data plane, any account (gh-aw rejects ${{ }} in network.allowed)
    - "*.cognitiveservices.azure.com"   # canary account provisioned at runtime; its name is unknown at compile time
    - learn.microsoft.com          # Microsoft Learn model-retirement / replacement docs
    - developers.openai.com        # model comparison + pricing, for the researched-replacement path
    - prices.azure.com             # Azure retail prices, to compare cost per token
    - ai.azure.com                 # Foundry model catalog / leaderboard, for non-OpenAI publishers
safe-outputs:
  create-issue:
  create-pull-request:
    draft: true
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
    allowed-files:                # Phase 2 only writes the Model Memory — keep az session/runtime files out of the PR
      - "model-lifecycle/**"
tools:
  bash: [":*"]
---

# Phase 2 — Target & Deploy

> **Language:** write every artifact, commit message, PR body, issue and progress note in **plain,
> neutral English**, regardless of the language of any file or comment you read.

**Goal:** for every model near retirement, resolve a **documented replacement**, record it in the
Model Memory, and provision a **canary** deployment of the replacement.

## Inputs (the Model Memory is the single durable hand-off between phases)
> Use the **`aoai-model-lifecycle`** skill for retirement/lifecycle reasoning, the
> **`aoai-replacement-model-selection`** skill to **choose the substitute**, and the
> **`aoai-model-migration`** skill to judge the **code-level API delta** between the current and
> substitute model. Follow the **`model-memory`** skill for the memory-file format.
> **Today's date (UTC)** is in `today-utc.txt` and the **retirement window in days** in
> `retirement-window-days.txt` (setup steps) — use them for all retirement-window math;
> **never assume the current date or the window from your own knowledge.**
- `model-lifecycle/memory/ai-models.md` — the Model Memory, read from the **merged `main`**.
  **Recompute the flagged set from it**: the `## Models in use` rows whose **retirement date** is
  within `retirement-window-days.txt` days of `today-utc.txt`. The memory is the single source of
  truth; nothing is carried between runs in a side file.
  **Also read `## Replacements / migration targets` first**: a `substitute model` already written
  there is a **human decision** and takes precedence over any automatic resolution (see step 1.0).
- `model-catalog.json` — available Azure models in the region (fetched by the setup step of this run).

## What the agent does
For **each model whose retirement date is within `retirement-window-days.txt` days of `today-utc.txt`** (from the `## Models in use` table of the Model Memory):

1. **Resolve the substitute — follow the `aoai-replacement-model-selection` skill.** A flagged model
   MUST always get a replacement. Summary of the rule (the skill has the full method):
   0. **A substitute already written in the Model Memory WINS.** Before anything else, look up the
      model's row in `## Replacements / migration targets`. If `substitute model` is already filled
      in, **use it as-is** — a human put it there (typically when reviewing the Phase 1 PR, with
      `resolved from: user-preference`, or by pinning the row). Do **not** re-resolve, do **not**
      "improve" it, and do **not** overwrite `resolved from`. Only two things still apply: verify
      the model **exists as a deployable GA model in `model-catalog.json`** for the region, and run
      the step-2 **code analysis** to set `refactor required`. If the stated substitute is not
      deployable, keep the user's intent visible: record the problem in `notes`, open an issue, and
      only then fall through to the automatic resolution below.
   1. **Officially declared replacement**, if it exists: the catalog's `replacementConfig`
      (`microsoft_recommended`), else the **"Replacement"** column of the Microsoft Learn
      *model-retirement schedule*. That schedule covers **every publisher** — check both its
      sections (*sold by Azure*: OpenAI, DeepSeek, Meta, Mistral, Cohere, xAI, Microsoft… and
      *partners and community*: Anthropic, Fireworks, Nixtla, NTT Data, StabilityAI…). Re-check it
      every run — once inside the 120-day window it appears and **overrides** any earlier
      researched choice.
   2. **Otherwise research one.** Microsoft declares the official replacement only ~90-120 days
      before retirement, so for a model retiring further out a **null `replacementConfig` is normal
      and is NOT a stop condition**. Enumerate **every GA model in `model-catalog.json` for the
      region** that clears the 180-day guard, then pick with these criteria in order:
      **capability parity** (context window, structured outputs, function calling, modality the app
      actually uses) → **cost per request not higher** than the current model, computed on the app's
      token mix (remember: a reasoning model bills its reasoning tokens as **output**, so a lower
      output price can still cost several times more) → **not materially slower** (prefer a
      non-reasoning `*-chat` variant for interactive workloads) → tie-break on the **longest
      remaining support window**, then on **same family, newest version**.
      **Search the retiring model's own publisher first** — a same-publisher successor keeps the API
      contract, SDK and licensing; changing publisher (e.g. to Anthropic, which uses the Messages
      API, or to a Marketplace/SaaS model the subscription may not be entitled to buy) always means
      `refactor required = yes` and must be stated explicitly.
      Compare cost/speed/capability against `model-catalog.json`, the Azure retail prices
      (`https://prices.azure.com/api/retail/prices`) and, for OpenAI models,
      `https://developers.openai.com/api/docs/models/compare` and
      `https://developers.openai.com/api/docs/pricing`.
      > 💡 When the Replacement column is empty, look at what a **sibling model of the same
      > generation** points to (e.g. `gpt-4.1` has none, but `gpt-4o` → `gpt-5.1`).
      > ⚠️ **Enumerate the family and sort by version descending before choosing.** Picking bare
      > `gpt-5` when `gpt-5.1` / `gpt-5.2-chat` exist is a known failure: the newer minor version is
      > cheaper per unit of capability and retires later.
   > **Supportability guard (mandatory):** the chosen substitute **must have its own retirement
   > date at least 180 days in the future** (or no announced retirement). Reject any candidate
   > whose retirement is < 180 days away and move on. Read it from `model-catalog.json`
   > (`.model.deprecation.inference`) and/or the Microsoft Learn schedule.
   > Only fall to Gate 2 if the region catalog contains **no deployable GA model at all** that also
   > clears the 180-day window.

   **Record the decision, not just the name.** Put the skill's decision record (resolved-from, cost
   delta, speed delta, capability delta, rejected candidates with reasons) in the Model Memory
   `notes` and in the PR body.
2. **Record the substitute + refactor decision in the Model Memory.** First, using the
   **`aoai-model-migration`** skill, run a **code analysis** to decide whether the app needs a
   refactor to move to the substitute: compare the current call sites (`## Models in use` →
   `where used`) against the substitute's API/SDK contract — endpoint, api-version, client class,
   parameter changes (e.g. `max_tokens`→`max_completion_tokens`, `reasoning_effort`, `temperature`
   support), `system`→`developer` role, structured-output & tool/function-calling format. Then
   add/update a row in the `## Replacements / migration targets` table with `status: planned` and
   set the **`refactor required`** column to `yes`/`no` (put the one-line reason in `notes`).
   Follow the `model-memory` skill. **This `refactor required` flag is the hand-off consumed by
   Phase 3.**
3. **Ensure the canary Foundry account exists** on the canary subscription (idempotent):
   ```bash
   az account set --subscription "$AZURE_CANARY_SUBSCRIPTION_ID"
   if ! az cognitiveservices account show -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" >/dev/null 2>&1; then
     az cognitiveservices account create -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
       --kind AIServices --sku S0 --location "$AZURE_REGION" --yes
   fi
   ```
4. **Ensure the substitute model is deployed** on the canary Foundry (idempotent). Use the
   substitute deployment name you resolved in step 1 as `$SUBSTITUTE`.

   ⚠️ **Capacity matters: size the deployment so Phase 5 is not throttled.** For GlobalStandard,
   `--sku-capacity N` means **N × 1 000 TPM**. A capacity of `1` (1 000 TPM) is far too small: the
   Phase-5 golden set sends 100+ long RAG prompts in parallel and Azure answers **429**, which shows
   up as empty responses and a fake quality collapse. Provision **at least 100 (=100 000 TPM)**, and
   fall back down the ladder only if the region refuses the request:
   ```bash
   if ! az cognitiveservices account deployment show -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
        --deployment-name "$SUBSTITUTE" >/dev/null 2>&1; then
     # try 100k TPM, then 50k, then 20k, then 10k — stop at the first that succeeds
     for CAP in 100 50 20 10; do
       if az cognitiveservices account deployment create -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
            --deployment-name "$SUBSTITUTE" --model-name "$SUBSTITUTE" --model-version "latest" \
            --model-format OpenAI --sku-name GlobalStandard --sku-capacity "$CAP"; then
         echo "deployed $SUBSTITUTE with capacity $CAP (= ${CAP}000 TPM)"
         break
       fi
       echo "capacity $CAP refused (quota); trying a smaller one"
     done
   fi
   # If the deployment ALREADY exists but has a tiny capacity, raise it so Phase 5 can run clean:
   CUR_CAP=$(az cognitiveservices account deployment show -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
     --deployment-name "$SUBSTITUTE" --query "sku.capacity" -o tsv)
   if [ "$CUR_CAP" -lt 50 ]; then
     az cognitiveservices account deployment create -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
       --deployment-name "$SUBSTITUTE" --model-name "$SUBSTITUTE" --model-version "latest" \
       --model-format OpenAI --sku-name GlobalStandard --sku-capacity 100 || true
   fi
   CANARY_ENDPOINT=$(az cognitiveservices account show -n "$CANARY_FOUNDRY_ACCOUNT" -g "$CANARY_RG" \
     --query "properties.endpoint" -o tsv)
   ```
   Record the capacity you obtained in the Model Memory `notes` column. If you could not get at
   least **20 (20 000 TPM)**, say so explicitly in the notes — Phase 5 will need `--limit` or a
   lower `--concurrency` to avoid throttling.

   > **Capacity tip:** a separate canary subscription provides **fresh regional quotas**, improving
   > provisioning success for the new model.
5. **Update the Model Memory** with the substitute **deployment name + endpoint** pointers and set
   `status: canary-deployed` in the `## Replacements / migration targets` table.

## Output & persistence
- **Persistence — follow these steps EXACTLY:**
  1. Edit `model-lifecycle/memory/ai-models.md`.
  2. **Commit on the branch already checked out:** `git add -A && git commit -m "Phase 2: record replacement and canary"`.
     Do **NOT** create or switch branches (no `git checkout -b` / `git switch -c` / `git branch`)
     and do **NOT** `git push`. gh-aw builds the PR patch from commits on the **checked-out** branch;
     committing on a NEW branch (or not committing) → no new commits → PR fails with
     *"No commits were found"*.
  3. Invoke the **`create-pull-request` safe-output** — mandatory (without it: `noop`, nothing saved).
  4. For the PR **`base`**, pass the value of the **`PIPELINE_BASE`** env var — the integration
     branch (`audit` when chained from a merged PR, or the branch you were dispatched from; allowed
     `audit`/`main`, fallback `main`). Do **NOT** use `GITHUB_REF_NAME` (on a PR-merge run it is the
     merge ref, not the integration branch) and do **NOT** derive base from `git`.
  5. **Routing label (chaining) — REQUIRED.** In the `create-pull-request` output set `labels` to
     route the pipeline based on the `refactor required` decision:
     - `refactor required == yes` → `labels: ["lifecycle:run-phase-3"]` (merging goes to **Phase 3**).
     - `refactor required == no`  → `labels: ["lifecycle:run-phase-4"]` (merging **skips Phase 3**
       and goes straight to **Phase 4**).
- The **durable hand-off to Phase 3 is the memory `## Replacements / migration targets` table**
  (substitute model + version + canary deployment + canary endpoint). Any scratch file you write
  during a run is a per-run convenience only, never a cross-run dependency.

## Gate 2 — HARD STOP (last resort only)
- **fail (STOP)** only if a flagged model has **no deployable GA substitute of any kind** — i.e.
  the region `model-catalog.json` contains no GA model in the same capability class **whose own
  retirement is ≥ 180 days away** after the full fallback chain (including your own knowledge) →
  open issue `Phase 2: no deployable substitute found — pipeline stopped` and halt. A missing/null
  `replacementConfig` alone is **not** a stop.
- **pass** if every flagged model has a substitute resolved (from config, docs, family, or reasoned
  knowledge), the substitute clears the **180-day supportability window**, **and** its canary
  deployment exists.
