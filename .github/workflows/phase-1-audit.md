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
  - name: Fetch Azure model catalog (retirement dates) into the workspace
    shell: bash
    run: |
      # Runs on the authenticated host runner (not the agent sandbox); the agent
      # then reads model-catalog.json from the mounted workspace.
      az cognitiveservices model list --location "${{ vars.AZURE_REGION }}" -o json \
        > model-catalog.json 2>/dev/null || echo '[]' > model-catalog.json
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
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
tools:
  bash: [":*"]
  github:
    allowed: [get_file_contents]
---

# Phase 1 — Audit model (Copilot coding agent)

**Goal:** know exactly which AI models the project uses and flag any nearing retirement. Maintain the **Model Memory** file.

## Coding-agent analysis
1. If `model-lifecycle/memory/ai-models.md` exists, load it as the baseline.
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
The Copilot agent performs the discovery with its `bash` tools. Azure is queried by an
**authenticated host setup step** (the agent sandbox cannot reuse the host `az` session), which
writes `model-catalog.json` into the workspace for the agent to read.
```bash
# static discovery of model usage in APPLICATION SOURCE only
# (exclude pipeline/docs/config dirs; match real SDK/client call sites, not dead-end config)
grep -rEn "deployment_name|responses\.create|chat\.completions\.create|AzureOpenAI|OpenAIResponsesClient|model[[:space:]]*=[[:space:]]*[\"']" \
  --include=*.py --include=*.cs --include=*.ts --include=*.js --include=*.java \
  --exclude-dir=.github --exclude-dir=output --exclude-dir=assets --exclude-dir=data \
  --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv . || true

# retirement dates: read the pre-fetched catalog (produced by the setup step)
cat model-catalog.json   # [].model.name / .model.version / .model.deprecation.inference
```
The agent then **writes/updates** `model-lifecycle/memory/ai-models.md` per the
`model-memory` skill (append new, update versions, never touch `pinned` rows; open an issue on
conflict). Models within the retirement window are simply the rows whose **retirement date**
is < 120 days away — the memory table itself carries that, so **no cross-run `models_flagged.json`
file is needed**. (A run-local `models_flagged.json` summary may be written for the logs only.)

> **Persistence — required final step:** after editing `model-lifecycle/memory/ai-models.md`
> in the workspace, you **MUST** invoke the **`create-pull-request` safe-output** to persist it.
> Do **not** end the task with only file edits, and do **not** run `git commit`/`git push`
> yourself (a sandbox commit is discarded). Writing the file alone does **not** open a PR — the
> run will report `noop` and nothing is saved. Always finish by requesting the pull request
> (title `Phase 1: update AI Model Memory`, targeting the branch you were dispatched from). Even
> if the memory looks already up to date, still emit the `create-pull-request` output so the run
> produces a reviewable artifact.
>
> **PR base branch:** set the pull request **base** to the branch this workflow was **dispatched
> from** — this is the value of the `GITHUB_REF_NAME` environment variable (e.g. `audit` or
> `main`). Pass that exact value as the `base` of the `create-pull-request` output (allowed:
> `audit`, `main`). Do **NOT** use `git rev-parse --abbrev-ref HEAD`: if you created a feature
> branch for your edits, `HEAD` points to *that* branch, and using it as `base` makes base == head
> (the PR fails with *"No commits were found"*). If `GITHUB_REF_NAME` is empty, fall back to `main`.

## Gate 1
- **pass** if the Model Memory is present/updated **and** ≥1 model is resolved **from an actual code call site**.
- **fail** if no model is *used in application code* (docs/config-only mentions do not count) → open issue `Phase 1: no AI model detected`.

## Output
The durable output is the updated **Model Memory** (`model-lifecycle/memory/ai-models.md`),
delivered as an automatically-opened **pull request** (via `create-pull-request`). It is the
single source of truth handed to Phase 2 once a human **reviews and merges** it into `main`.
