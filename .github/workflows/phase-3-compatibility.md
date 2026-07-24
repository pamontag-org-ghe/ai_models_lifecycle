---
# Phase 3 — Compatibility
on:
  workflow_dispatch:
permissions:
  contents: read             # writes go through safe-outputs (create-pull-request)
  id-token: write
  copilot-requests: write
engine:
  id: copilot
  model: any
checkout:
  fetch-depth: 0          # full history so origin/<base> is available for gh-aw merge-base patch generation
env:
  # Share the az session (written by azure/login) with the agent sandbox so the agent can read the
  # canary deployment and test the migrated app against it via DefaultAzureCredential / az CLI.
  AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure
  AZURE_REGION: ${{ vars.AZURE_REGION }}
  AZURE_CANARY_SUBSCRIPTION_ID: ${{ vars.AZURE_CANARY_SUBSCRIPTION_ID }}
  CANARY_FOUNDRY_ACCOUNT: ${{ vars.CANARY_FOUNDRY_ACCOUNT }}
  CANARY_RG: ${{ vars.CANARY_RG }}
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
    - msfoundryswctl.cognitiveservices.azure.com   # canary model data-plane endpoint
    - learn.microsoft.com
    - python        # PyPI (restore deps to run tests)
    - dotnet        # NuGet
    - java          # Maven Central
    - node          # npm
safe-outputs:
  create-pull-request:
    draft: true
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
  create-issue:
tools:
  bash: [":*"]
  edit:
  github:
    allowed: [get_file_contents]
---

# Phase 3 — Compatibility (Copilot coding agent)

**Goal:** determine whether swapping to the **substitute** recorded in the Model Memory is
compatible with the existing application. **Always** produce a compatibility report. If a refactor
is required, migrate a **copy** of the application so it works against the substitute model, verify
it against the live **canary** deployment, and open a pull request.

## Inputs
- **Model Memory** — `model-lifecycle/memory/ai-models.md` (read from the merged `main`). From its
  `## Replacements / migration targets` table read the **substitute model + version + canary
  deployment name + canary endpoint**; from `## Models in use` → `where used` read the source paths
  where the current model is called.

## Step 1 — Compatibility analysis (ALWAYS run, refactor or not)
1. Read the substitute's contract (endpoint, api-version, SDK/client, parameter & prompt schema,
   structured-output mode, tool/function-calling format) and compare it against every current call site.
2. Decide `refactor_required` (true/false).
3. **Always** write the compatibility report to
   **`model-lifecycle/reports/compatibility-<YYYY-MM-DD>.md`** — what is compatible, what is not, and
   how to resolve each gap. Produce it **even when `refactor_required == false`** (in that case it
   records that no code change is needed). Create the `model-lifecycle/reports/` folder if missing.

## Step 2 — Refactor (only if `refactor_required == true`)
Do **not** edit the original application in place — migrate a **copy**:
- **Detect the stack.** The application may be **.NET, Java, or Python** (or a mix). Identify each
  project by its build/manifest files (`*.csproj`/`*.sln`, `pom.xml`/`build.gradle`,
  `requirements.txt`/`pyproject.toml`).
- **Create a modernized copy** of each application:
  - `app/` → `app_modernized/`
  - `src/` → `src_modernized/`
  - if the projects are **scattered** or there is no single root, create a new folder
    **`src_modernized/`** yourself and place the migrated project(s) inside it.
- In the **copy**, update client calls, parameters, prompts, api-version and config so the app is
  **compatible with the substitute LLM**.
- **Build and test the migrated copy against the live canary deployment.** You have the canary
  endpoint + deployment name from the Model Memory and an authenticated Azure session
  (`DefaultAzureCredential` picks up the shared `az` session via `AZURE_CONFIG_DIR`). Use the
  stack-appropriate commands — do **not** assume Python:
  - **Python:** `pip install -r requirements.txt` then `python -m pytest -q`
  - **.NET:** `dotnet restore` then `dotnet test`
  - **Java:** `mvn -q test` (or `./gradlew test`)
- **Iterate until it works.** Fix errors, re-run the tests, and **do not stop** until the migrated
  copy runs correctly against the substitute model **and** its tests pass. Point the app at the
  canary via its config/env (e.g. `MODEL_ENDPOINT` = canary endpoint, `MODEL_NAME` = substitute
  deployment).

## Step 3 — Persistence (follow EXACTLY)
Open a **single** pull request containing **both** the compatibility report and (if produced) the
migrated `*_modernized/` copy:
1. Ensure `model-lifecycle/reports/compatibility-<date>.md` exists, and (if refactor was required)
   the `*_modernized/` copy exists and its tests passed against the canary.
2. **Commit on the branch already checked out:**
   `git add -A && git commit -m "Phase 3: compatibility report + migrated app"`.
   Do **NOT** create or switch branches (no `git checkout -b` / `git switch -c` / `git branch`) and
   do **NOT** `git push`. gh-aw builds the PR patch from commits on the **checked-out** branch;
   committing on a new branch (or not committing) → *"No commits were found"*.
3. Invoke the **`create-pull-request` safe-output** — mandatory (without it: `noop`, nothing saved).
   One PR with the report + the migrated copy is sufficient (no need for two separate PRs).
4. For the PR **`base`**, pass the value of `GITHUB_REF_NAME` (allowed: `audit`, `main`; fall back to
   `main` if empty). Do **NOT** derive base from `git`.

## Gate 3
- **pass** if: (a) `refactor_required == false` and the report confirms compatibility, **or**
  (b) a migrated `*_modernized/` copy is produced, its tests pass against the canary, and the PR is opened.
- **fail** only if, after exhausting reasonable fixes, the migrated copy **cannot** be made to work
  against the substitute → open issue `Phase 3: could not produce a compatible migration` with the
  compatibility report and the failing errors attached.

## Output
- `model-lifecycle/reports/compatibility-<date>.md` — **always**.
- If refactor required: a `*_modernized/` copy of the app, verified against the canary, delivered in
  the **same** pull request.
