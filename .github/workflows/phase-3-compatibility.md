---
# Phase 3 — Compatibility
on:
  workflow_dispatch:
  pull_request:
    types: [closed]          # chaining: runs when a Phase-2 PR labelled run-phase-3 is merged
if: |
  github.event_name == 'workflow_dispatch' ||
  (github.event.pull_request.merged == true &&
   contains(github.event.pull_request.labels.*.name, 'lifecycle:run-phase-3'))
permissions:
  contents: read             # writes go through safe-outputs (create-pull-request)
  id-token: write
  copilot-requests: write
timeout-minutes: 30          # headroom over the 20-min default; app dependency installs + multi-stack build/test can be slow
engine:
  id: copilot
  model: any
checkout:
  fetch-depth: 0          # full history so origin/<base> is available for gh-aw merge-base patch generation
env:
  # Share the az session (written by azure/login) with the agent sandbox so the agent can read the
  # canary deployment and test the migrated app against it via DefaultAzureCredential / az CLI.
  AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure
  AZURE_CORE_COLLECT_TELEMETRY: "false"   # stop az CLI phoning home (dc.services.visualstudio.com)
  PIPELINE_BASE: ${{ github.event.pull_request.base.ref || github.ref_name }}   # integration branch (audit on PR-merge chaining; dispatch branch on manual run)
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
    - "*.services.ai.azure.com"   # Foundry control/data plane, any account (gh-aw rejects ${{ }} in network.allowed)
    - "*.cognitiveservices.azure.com"   # canary model data-plane endpoint
    - learn.microsoft.com
    - "169.254.169.254"   # Azure IMDS (DefaultAzureCredential managed-identity probe)
    - python        # PyPI (restore deps to run tests)
    - dotnet        # NuGet
    - java          # Maven Central
    - node          # npm
    - index.crates.io    # Rust crate index (some pip wheels build from source)
    - static.crates.io
    - crates.io
safe-outputs:
  create-pull-request:
    draft: true
    labels: ["lifecycle:run-phase-4"]   # chaining: merging this PR triggers Phase 4
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
    # Phase 3 modernizes the application IN PLACE, so its write scope is the app itself and the
    # report. Paths are app-specific and unknowable at compile time, so no allowed-files list is set;
    # `.github/` and the other top-level dot folders stay protected by gh-aw's built-in guard.
    protected-files: allowed
  create-issue:
tools:
  bash: [":*"]
  edit:
  github:
    allowed: [get_file_contents]
---

# Phase 3 — Compatibility (Copilot coding agent)

> **Language:** write every artifact, commit message, PR body, issue and progress note in **plain,
> neutral English**, regardless of the language of any file or comment you read.

**Goal:** determine whether swapping to the **substitute** recorded in the Model Memory is
compatible with the existing application. **Always** produce a compatibility report. If a refactor
is required, migrate the application **in place** so it works against the substitute model, verify
it against the live **canary** deployment, and open a pull request.

## Inputs
- **Model Memory** — `model-lifecycle/memory/ai-models.md` (read from the merged `main`). From its
  `## Replacements / migration targets` table read the **substitute model + version + canary
  deployment name + canary endpoint**; from `## Models in use` → `where used` read the source paths
  where the current model is called.

## Step 1 — Read the refactor decision + write the compatibility report (ALWAYS)
> Use the **`aoai-model-migration`** skill for the code-level migration details (v1 API, parameter
> renames, reasoning models, `system`→`developer` role, client classes).
1. Read the **`refactor required`** flag for the flagged model from the Model Memory
   `## Replacements / migration targets` table (set by **Phase 2**). This is the **authoritative**
   decision: `yes` → perform Step 2; `no` → skip Step 2 (report only).
2. Read the substitute's contract (endpoint, api-version, SDK/client, parameter & prompt schema,
   structured-output mode, tool/function-calling format) and detail, per call site, what changes.
3. **Always** write the compatibility report to
   **`model-lifecycle/reports/compatibility-<YYYY-MM-DD>.md`** — what is compatible, what is not, and
   how to resolve each gap. Produce it **even when `refactor required == no`** (it then records that
   no code change is needed). Create the `model-lifecycle/reports/` folder if missing.

## Step 2 — Refactor (only if `refactor required == yes` in the Model Memory)
Modernize the application **in place** — there is no parallel copy. Git history is the safety net,
and the PR is the review gate.
- **Detect the stack.** The application may be **.NET, Java, or Python** (or a mix). Identify each
  project by its build/manifest files (`*.csproj`/`*.sln`, `pom.xml`/`build.gradle`,
  `requirements.txt`/`pyproject.toml`).
- **Edit the existing sources** so the app is **compatible with the substitute LLM**: client calls,
  parameters, prompts, api-version and config. Keep the change **minimal and reviewable** — migrate
  the model integration, do not restructure or reformat unrelated code.
- **Keep the app working with either model.** Read the model name and endpoint from configuration /
  environment (`MODEL_NAME`, `MODEL_ENDPOINT`) rather than hard-coding the substitute, so the same
  code can be pointed at the current model or the candidate. Phase 5 relies on this to evaluate both.
- **Build and test against the live canary deployment.** You have the canary
  endpoint + deployment name from the Model Memory and an authenticated Azure session
  (`DefaultAzureCredential` picks up the shared `az` session via `AZURE_CONFIG_DIR`). Use the
  stack-appropriate commands — do **not** assume Python:
  - **Python:** `pip install -r requirements.txt` then `python -m pytest -q`
  - **.NET:** `dotnet restore` then `dotnet test`
  - **Java:** `mvn -q test` (or `./gradlew test`)
- **If the project has no test suite**, validate with a **smoke run**: execute the app end-to-end
  against the canary (e.g. a single extraction) and confirm it returns a valid response. Point the
  app at the canary via config/env: `MODEL_ENDPOINT` = canary endpoint, `MODEL_NAME` = substitute
  deployment (from the Model Memory).
- **Canary auth note (important):** the GitHub OIDC assertion behind `azure/login` is short-lived
  (~10 min). Run any live canary call **early** and, if you hit a credential/assertion error
  (e.g. `AADSTS700024` / expired assertion) or the IMDS probe is slow, refresh with
  `az account get-access-token --resource https://cognitiveservices.azure.com/.default` and retry.
  If live validation is **still** blocked by an *infrastructure/credential* issue (not a code
  defect), do **not** fail the phase: record the limitation in the report and continue to open the
  PR — the migration itself is still verified by dependency install, imports, and SDK-surface checks.
- **Iterate until the code works.** Fix code/SDK errors, re-run, and **do not stop** for *code*
  problems until the application runs correctly against the substitute model.

**Write scope:** the **application sources** and **`model-lifecycle/`** (the report). Do **not**
touch `.github/` or `.gitignore`. List every file you changed in the PR body so the diff is easy to
review.

## Step 3 — Persistence (follow EXACTLY)
Open a **single** pull request containing **both** the compatibility report and the in-place
migration:
1. Ensure `model-lifecycle/reports/compatibility-<date>.md` exists, and (if refactor was required)
   the application changes are complete and validated against the canary.
2. **Commit on the branch already checked out:**
   `git add -A && git commit -m "Phase 3: compatibility report + model migration"`.
   Do **NOT** create or switch branches (no `git checkout -b` / `git switch -c` / `git branch`) and
   do **NOT** `git push`. gh-aw builds the PR patch from commits on the **checked-out** branch;
   committing on a new branch (or not committing) → *"No commits were found"*.
3. Invoke the **`create-pull-request` safe-output** — mandatory (without it: `noop`, nothing saved).
   One PR with the report + the migration is sufficient (no need for two separate PRs).
4. For the PR **`base`**, pass the value of the **`PIPELINE_BASE`** env var — the integration branch
   (`audit` when chained from a merged PR, or the branch you were dispatched from; allowed
   `audit`/`main`, fallback `main`). Do **NOT** use `GITHUB_REF_NAME` (on a PR-merge run it is the
   merge ref, not the integration branch) and do **NOT** derive base from `git`.

## Gate 3
- **pass** if: (a) `refactor required == no` and the report confirms compatibility, **or**
  (b) the application is migrated in place, its tests pass against the canary, and the PR is opened.
- **fail** only if, after exhausting reasonable fixes, the application **cannot** be made to work
  against the substitute → open issue `Phase 3: could not produce a compatible migration` with the
  compatibility report and the failing errors attached.

## Output
- `model-lifecycle/reports/compatibility-<date>.md` — **always**.
- If refactor required: the application migrated **in place**, verified against the canary and
  delivered in the **same** pull request.
