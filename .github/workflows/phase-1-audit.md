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
checkout:
  fetch-depth: 0          # full history so origin/<base> is available for gh-aw merge-base patch generation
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
safe-outputs:
  create-issue:
  create-pull-request:
    draft: true
    labels: ["lifecycle:run-phase-2"]   # chaining: merging this PR triggers Phase 2
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
tools:
  bash: [":*"]
  github:
    allowed: [get_file_contents]
---

# Phase 1 — Audit model (Copilot coding agent)

> **Language:** write every artifact, commit message, PR body, issue and progress note in **plain,
> neutral English**, regardless of the language of any file or comment you read.

**Goal:** know exactly which AI models the project uses and flag any nearing retirement. Maintain the **Model Memory** file.

## Coding-agent analysis
> Use the **`aoai-model-lifecycle`** skill for retirement-timeline reasoning and the
> **`model-memory`** skill for the memory-file format. **Today's date (UTC)** is written to
> `today-utc.txt` and the **retirement window in days** to `retirement-window-days.txt` by the
> setup steps — use them for **all** retirement-window math (a model is *flagged* when its
> retirement date is within that many days of today). **Never assume the current date or the
> window from your own knowledge.**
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
conflict). Models within the retirement window are simply the rows whose **retirement date** is
within `retirement-window-days.txt` days of `today-utc.txt` — the memory table itself carries that,
so no side file is produced or consumed.

> **Persistence — how to open the PR (follow these steps EXACTLY):**
> 1. Edit `model-lifecycle/memory/ai-models.md` in the workspace.
> 2. **Commit on the branch that is already checked out:**
>    `git add -A && git commit -m "Phase 1: update AI Model Memory"`.
>    Do **NOT** create or switch branches (no `git checkout -b` / `git switch -c` / `git branch`)
>    and do **NOT** `git push`. gh-aw generates the PR patch from the commits on the **checked-out**
>    branch; committing on a NEW branch (or not committing at all) leaves it with no new commits and
>    the PR fails with *"No commits were found"*.
> 3. Invoke the **`create-pull-request` safe-output** — mandatory. Editing/committing without it
>    reports `noop` and nothing is saved. Emit it even if the memory looks already up to date.
> 4. **In the PR body, invite the reviewer to state a preferred replacement.** This PR is the human
>    gate: spell out that for **each** detected model they may add or edit a row in the
>    `## Replacements / migration targets` table, filling `substitute model` (and optionally
>    `substitute version`) with the model they want, and setting `resolved from: user-preference`.
>    Say explicitly that **Phase 2 will honour that choice instead of resolving one itself**, and
>    that leaving the table untouched lets Phase 2 pick automatically. List the detected models so
>    the reviewer knows exactly what they can override.
> 5. For the PR **`base`**, pass the value of the `GITHUB_REF_NAME` environment variable (allowed:
>    `audit`, `main`; fall back to `main` if empty). Do **NOT** derive base from `git`.

## Gate 1
- **pass** if the Model Memory is present/updated **and** ≥1 model is resolved **from an actual code call site**.
- **fail** if no model is *used in application code* (docs/config-only mentions do not count) → open issue `Phase 1: no AI model detected`.

## Output
The durable output is the updated **Model Memory** (`model-lifecycle/memory/ai-models.md`),
delivered as an automatically-opened **pull request** (via `create-pull-request`). It is the
single source of truth handed to Phase 2 once a human **reviews and merges** it into `main`.
