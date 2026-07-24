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

**Goal:** determine whether swapping to the **substitute** recorded in the Model Memory
`## Replacements / migration targets` table is compatible with the existing code; if not, refactor
the API calls on a branch and open a PR with a compatibility report.

## Coding-agent analysis
1. Read the substitute model + version + canary endpoint from the Model Memory
   `## Replacements / migration targets` table (read from the **merged `main`**), and the source
   paths where the current model is used (from `## Models in use` → `where used`).
2. Compare the current call sites against the substitute's contract (endpoint, api-version, SDK
   method, parameter/prompt schema, structured-output mode, tool-calling format).
3. Produce `reports/compatibility-<date>.md`: what is incompatible and how to resolve it.

## If `refactor_required`
```bash
# the coding agent edits client calls, params, prompts, api-version, config IN PLACE
python -m pytest -q            # run the project's tests
```
- Update code + docs; regenerate the compatibility report.
- **Persistence — follow these steps EXACTLY:**
  1. Make all your edits (code, docs, report) in the workspace.
  2. **Commit on the branch already checked out:** `git add -A && git commit -m "Phase 3: migrate to substitute model"`.
     Do **NOT** create or switch branches (no `git checkout -b` / `git switch -c` / `git branch`)
     and do **NOT** `git push`. gh-aw builds the PR patch from commits on the **checked-out** branch;
     committing on a NEW branch (or not committing) → no new commits → PR fails with
     *"No commits were found"*.
  3. Invoke the **`create-pull-request` safe-output** to open a **draft PR** — mandatory (without it:
     `noop`, nothing saved).
  4. For the PR **`base`**, pass the value of `GITHUB_REF_NAME` (allowed: `audit`, `main`; fall back
     to `main` if empty). Do **NOT** derive base from `git`.
  If `GITHUB_REF_NAME` is empty, fall back to `main`.

## Gate 3
- **pass** if: (a) `refactor_required == false` and code is confirmed compatible, **or**
  (b) a refactor branch + PR is opened **and** the test suite passes.
- **fail** if tests fail or the refactor cannot be produced → open issue with the compatibility report attached.

## Output
`compatibility report` + (optionally) a migration **PR**. Both are committed / linked in the repo (feeds "Reports, branches & PRs").
