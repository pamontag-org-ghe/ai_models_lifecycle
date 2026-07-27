# AI Model Lifecycle — GenAIOps Pipeline

An end-to-end **GenAIOps pipeline** that manages the *retirement lifecycle* of the LLMs an
application depends on. It detects which AI models a project uses, discovers when they approach
**retirement**, resolves and deploys a replacement, migrates the code, **evaluates the old vs.
new model in parallel** against a golden dataset, and rolls the new model out to production with
monitoring — all orchestrated by **GitHub Agentic Workflows** on **GitHub Actions**, using only
**Microsoft + GitHub** technologies.

> Problem it solves: LLMs have a *support/retirement window*. If you don't plan the migration
> from day 1, a model deprecation becomes an emergency. This pipeline makes the migration
> **continuous, gated and automated**.

---

## Table of contents

1. [Architecture & diagrams](#1-architecture--diagrams)
2. [The 7-phase gated strategy](#2-the-7-phase-gated-strategy)
3. [How it runs (gh-aw + Copilot engine)](#3-how-it-runs-gh-aw--copilot-engine)
4. [Evaluation strategy & KPIs](#4-evaluation-strategy--kpis)
5. [The demo application under test](#5-the-demo-application-under-test)
6. [Repository layout](#6-repository-layout)
7. [Azure configuration (required)](#7-azure-configuration-required)
8. [GitHub configuration (required)](#8-github-configuration-required)
9. [Running the pipeline](#9-running-the-pipeline)
10. [Local development](#10-local-development)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. Architecture & diagrams

Two slide-ready diagrams live in [`output/`](output/):

| Diagram | File | Purpose |
|---------|------|---------|
| Executive summary | [`output/ai-model-lifecycle-executive.png`](output/ai-model-lifecycle-executive.png) | 4-block high-level story for stakeholders |
| Detailed (v2) | [`output/ai-model-lifecycle-detailed-v2.png`](output/ai-model-lifecycle-detailed-v2.png) | Full 7-phase flow, gates, KPIs, technologies |

Supporting write-ups:
- [`output/pipeline-flow-slide-notes.md`](output/pipeline-flow-slide-notes.md) — one-page slide notes.
- [`output/pipeline-implementation-guide.md`](output/pipeline-implementation-guide.md) — deeper implementation guide.

**Technologies used (Microsoft + GitHub only):**

| Layer | Technology |
|-------|------------|
| Orchestration | **GitHub Agentic Workflows (`gh-aw`)** on **GitHub Actions** |
| Agent engine | **GitHub Copilot** (coding agent that executes each phase) |
| AI platform | **Azure AI Foundry** (model deployments + evaluations) |
| Evaluation | **Azure AI Foundry Evaluation SDK** · Promptflow · DeepEval · Ragas · OpenAI Evals · LangSmith (pluggable) |
| API gateway | **Azure API Management** (shadow / canary / weighted routing) |
| Observability | **Azure Monitor** + **Application Insights** |
| KPIs | Azure Monitor · **Azure Load Testing** · Azure AI Foundry Evaluations · **Azure Cost Management** |
| Identity | **Microsoft Entra ID** federated credentials (OIDC, keyless) |
| App framework | **Microsoft Agent Framework** (Python) |

---

## 2. The 7-phase gated strategy

The pipeline runs **1 → 7**; every phase ends in a **gate** (`pass`/`fail`). A `fail` — including
the hard **STOP** gates — halts the run and opens a GitHub **issue**. Phases **1–3** use the
**Copilot coding agent** to analyse code and docs.

| # | Phase | What it does | Gate |
|---|-------|--------------|------|
| 1 | **Audit** | Detect models *actually used in application code* (not config/docs), maintain the **Model Memory**, look up retirement dates. | ≥1 model resolved from a real call site |
| 2 | **Target & Deploy** | Resolve the successor from the provider catalog; **deploy it as a canary** (ideally in a *separate subscription* for fresh regional quota). | **STOP** if target not yet released |
| 3 | **Compatibility** | Copilot agent refactors the code to the new model's contract on a **branch + PR**; runs tests; writes a compatibility report. | compatible, or PR opened with passing tests |
| 4 | **Golden set** | Ensure (or **build**) `eval/golden_dataset.jsonl` + KPI config. Dataset = production traces + synthetic cases via Copilot agents. | **STOP** if no golden set / KPI |
| 5 | **Evaluate** | **Parallel old vs new** over the golden set → generate dataset → evaluate (LLM-judge) → **commit reports**; capture KPIs. | **STOP** if regression beyond tolerance |
| 6 | **Rollout** | Progressive delivery via APIM: **shadow → pilot → gradual**, monitored in Azure. | each stage's `promote_if` holds |
| 7 | **Cutover** | Switch 100% to the new model, retire the old one, verify + observation window, instant rollback on breach. | post-switch checks clean |

A model **only reaches production if every gate passes**; otherwise the run stops with an issue
explaining why (fail-safe by design).

---

## 3. How it runs (gh-aw + Copilot engine)

- Each phase is a **`gh-aw` workflow** (`.github/workflows/*.md`) compiled to a locked GitHub
  Actions workflow (`*.lock.yml`) with `gh aw compile`.
- The **orchestrator** ([`.github/workflows/ai-model-lifecycle.md`](.github/workflows/ai-model-lifecycle.md))
  runs the 7 phases in order; each phase also runs standalone (`workflow_dispatch`).
- The **agent engine** is GitHub Copilot (`engine.id: copilot`, `model: any`) — it interprets the
  natural-language phase instructions and performs the work with `bash` / `az` / `gh` tools.
- **Security model (gh-aw strict mode):** workflows run with `contents: read`; all writes go
  through **`safe-outputs`** (`create-issue`, `create-pull-request`, `add-comment`). The agent
  must **not** `git push` directly — gh-aw captures its file changes and opens a PR.
- The pipeline is **generic**: it knows only *where* files live by convention (the app source it
  scans, the Model Memory file, `eval/golden_dataset.jsonl`, `lifecycle/config/*.yml`) — never
  how the application is built.

### Phase hand-off & flow (how phases connect)

**The Model Memory (`model-lifecycle/memory/ai-models.md`) is the single durable hand-off between
phases.** Every phase reads it from `main` and writes its updates back as a pull request. There is
**no** cross-run `models_flagged.json` / `target.json` / `canary.json` dependency — those are, at
most, per-run log artifacts. Each phase recomputes what it needs from the memory tables:
`## Models in use` (current), `## Replacements / migration targets` (substitute + canary pointers),
`## Detection log` (audit trail).

**The canonical loop (human-in-the-loop):**

1. **Dispatch the phase on `main`** (`gh workflow run "phase-N-…"`). It checks out `main`, so it
   sees everything the previous phases already merged.
2. The phase makes its changes in the workspace and opens a **pull request targeting `main`**
   (via the `create-pull-request` safe-output — the agent never `git push`es directly).
3. A human **reviews and merges** that PR into `main`. **This merge is the approval gate.**
4. **Dispatch the next phase on `main`.** It now reads the merged memory and continues.

The `ai-model-lifecycle` coordinator workflow doesn't run phases; it reports status and tells you
which PR to merge and which phase to dispatch next.

**Answers to the common questions:**

- **Where does `models_flagged.json` come from?** It is **not** a committed cross-run file. Phase 2
  recomputes the flagged set directly from the merged Model Memory (rows whose retirement date is
  < 120 days). Nothing extra needs to be committed.
- **Do I merge the Phase 1 PR before running Phase 2?** **Yes.** Merge the Phase 1 Model-Memory PR
  into `main`, then dispatch Phase 2 **on `main`**. Don't run Phase 2 on the PR branch, and don't
  auto-trigger it on merge — manual dispatch keeps a human at each gate.
- **If I run a phase on a branch, do I get a branch-of-a-branch?** Yes — that's the messy case to
  avoid. `create-pull-request` bases the new PR on whatever ref you dispatched from. **Always
  dispatch on `main`** (after merging the previous PR) so every phase produces a clean, independent
  PR to `main`.

```mermaid
flowchart LR
  A[Dispatch phase N on main] --> B[Phase opens PR to main]
  B --> C{Human review}
  C -- merge --> D[main updated -> Model Memory advanced]
  D --> E[Dispatch phase N+1 on main]
  C -- reject --> A
```

### Working on a dedicated pipeline branch (e.g. `audit`)

You are **not tied to `main`**. You can make a dedicated branch (e.g. `audit`) the pipeline's
working line — every phase then reads from and opens PRs against that branch instead of `main`.

**How it works:** for a `workflow_dispatch`, gh-aw bases each `create-pull-request` on the ref you
dispatched from (`github.ref_name`). So dispatching a phase from `audit` produces a PR **targeting
`audit`**; you merge phase PRs into `audit`, and the Model Memory + all artifacts live on `audit`.

**Setup:**

1. Create the branch from `main` so it already contains the compiled `.lock.yml` workflows:
   ```powershell
   git switch -c audit main
   git push -u origin audit
   ```
2. **Dispatch every phase (and the coordinator) with `--ref audit`:**
   ```powershell
   gh workflow run "phase-1-audit" --ref audit
   # review & merge the PR into audit, then:
   gh workflow run "phase-2-target" --ref audit -f prefer=microsoft_recommended
   ```
3. Merge each phase PR into **`audit`** (not `main`) — that merge is the approval gate, exactly as
   before, just on the `audit` line.
4. **Cover the branch in OIDC.** The presented subject changes with the branch, e.g.
   `repo:pamontag-org-ghe@244688864/ai_models_lifecycle@1309945646:ref:refs/heads/audit`. Add a
   matching federated credential — easiest is the **one flexible credential covering all branches**
   in [§7.2](#72-entra-app-registration--federated-credentials-oidc); otherwise Azure login fails
   with `AADSTS700213`.

**Notes:**
- Keep the compiled `.lock.yml` files present on `audit` (branching from `main` ensures this). If
  you edit a workflow, recompile and commit the `.lock.yml` **on `audit`**.
- Optional: to pin the PR base regardless of the dispatch ref, set `base-branch: audit` under each
  phase's `create-pull-request:` in the workflow frontmatter. The default (dispatch ref) already
  does the right thing.
- When the whole lifecycle is validated on `audit`, merge `audit` → `main` (or open a final PR) to
  promote it in one go.

---

## 4. Evaluation strategy & KPIs

**Phase 5** runs the **current** and **candidate** models in parallel over a static **Golden
Dataset** of `[input, context, expected answer]` cases covering real edge cases, then grades them
with an **LLM-as-a-judge** and hard metrics. It surfaces **regressions** (cases the old model got
right that the new one gets wrong).

KPIs and the Azure service that measures each:

| KPI | Measurement | Azure service |
|-----|-------------|---------------|
| Latency & Throughput | custom telemetry metrics | **Azure Monitor** |
| Load & Capacity | load testing, concurrency simulations | **Azure Load Testing** |
| Output Quality | automated evaluation frameworks (LLM-judge) | **Azure AI Foundry Evaluations** |
| Cost per Token | financial analysis | **Azure Cost Management** |

Evaluation classification by application type (choose evaluators accordingly):
- **Chatbots** — Coherence, Fluency, custom style graders, Risk & Safety (hate/violence/jailbreak).
- **RAG** — Groundedness / GroundednessPro, Relevance, Retrieval/Document-retrieval quality.
- **Agents / automation** — ToolCallAccuracy, TaskAdherence, IntentResolution.
- **Structured output** — deterministic string / JSON-schema graders (regex, schema validity).
- **Cross-cutting** — latency/TTFT, token consumption/cost, safety over-refusal, localisation.

Thresholds and the regression gate are in
[`.github/workflows/lifecycle/config/kpi.yml`](.github/workflows/lifecycle/config/kpi.yml).

---

## 5. The demo application under test

A repeatable **hard-reasoning** task used to exercise the pipeline:
**freight landed-cost extraction**. Given a messy dossier (prose + a line-items table with mixed
units and currencies, plus an embedded rulebook), the agent must **normalise, compute and
extract** the landed-cost figures and return strict **JSON**.

- Built with **Microsoft Agent Framework** (Python) — [`app/`](app/).
- **Model:** `gpt-4.1-gs` (configured via `MODEL_NAME` + `MODEL_ENDPOINT`). The app knows only
  this one model; the **migration target is discovered by the pipeline** (Phase 2).
- **Auth:** Entra ID via **`DefaultAzureCredential`** only (API keys disabled).
- Deliberately carries "gpt-4.1-isms" (`temperature`, `max_tokens`) that a reasoning model
  rejects — giving **Phase 3** a real migration to perform.
- **50 mock dossiers** in [`data/documents/`](data/documents/) and a ground-truth golden set in
  [`eval/golden_dataset.jsonl`](eval/golden_dataset.jsonl) are produced by
  [`app/generate_documents.py`](app/generate_documents.py). The parallel evaluator is
  [`eval/run_parallel_eval.py`](eval/run_parallel_eval.py).

See [`app/README.md`](app/README.md) for details.

---

## 6. Repository layout

```
.github/
  workflows/
    ai-model-lifecycle.md        # orchestrator (runs phases 1→7)
    phase-1-audit.md … phase-7-cutover.md
    *.lock.yml                   # compiled workflows (gh aw compile)
    lifecycle/                   # supporting assets (not compiled as workflows)
      config/{kpi,rollout,cutover}.yml
      skills/{model-memory,provider-catalog}/SKILL.md
  aw/actions-lock.json           # approved actions pin-list (gh-aw)
model-lifecycle/memory/          # Model Memory (written by Phase 1 via PR; outside .github/)
app/                             # Microsoft Agent Framework extractor (gpt-4.1-gs)
data/documents/                  # 50 generated mock dossiers
eval/                            # golden_dataset.jsonl + run_parallel_eval.py
output/                          # diagrams + guides
.env.example                     # config template (copy to .env for local runs)
```

---

## 7. Azure configuration (required)

Everything is **keyless** (Entra OIDC). No API keys, no client secrets.

### 7.1 Azure AI Foundry + model deployment
- An **Azure AI Foundry** resource (referenced below as `<foundry-account>` in resource group `<resource-group>`).
- The current model deployed: **`gpt-4.1-gs`** (OpenAI **v1 Responses API**).
- Endpoint form: `https://<resource>.services.ai.azure.com/openai/v1/responses`.

### 7.2 Entra app registration + federated credentials (OIDC)
```powershell
az ad app create --display-name "ai-models-lifecycle-oidc"
$APP_ID    = az ad app list --display-name "ai-models-lifecycle-oidc" --query "[0].appId" -o tsv
az ad sp create --id $APP_ID
$TENANT_ID = az account show --query tenantId -o tsv
$SUB_ID    = az account show --query id -o tsv
```

Add a **federated identity credential** whose `subject` matches **exactly** the OIDC subject your
Actions runs present. On **GitHub Enterprise Cloud with data residency** the subject includes
numeric org/repo IDs, e.g.:

```
repo:pamontag-org-ghe@244688864/ai_models_lifecycle@1309945646:ref:refs/heads/main
```

> **Where do the numeric IDs (`@244688864` / `@1309945646`) come from?** They are the GitHub
> **org** and **repository** database IDs. You do **not** need a failed run — fetch them anytime
> from the REST API:
>
> ```powershell
> gh api orgs/pamontag-org-ghe --jq .id                        # org id  -> 244688864
> gh api repos/pamontag-org-ghe/ai_models_lifecycle --jq .id   # repo id -> 1309945646
> ```
>
> They are **also** visible in any run under **`Azure login (OIDC …)` → "Federated token details"
> → `subject claim`**, and in the `AADSTS700213` error as *"presented assertion subject"* — but the
> API is the reliable way to get them without triggering a run. Only the trailing
> `:ref:refs/heads/<branch>` part changes per branch.

Create one standard credential **per branch** you run the pipeline from — loop over the set:

```powershell
$APP_ID  = az ad app list --display-name "ai-models-lifecycle-oidc" --query "[0].appId" -o tsv
$ORG     = "pamontag-org-ghe"; $REPO = "ai_models_lifecycle"
$ORG_ID  = gh api "orgs/$ORG"        --jq ".id"     # e.g. 244688864
$REPO_ID = gh api "repos/$ORG/$REPO" --jq ".id"     # e.g. 1309945646

# the branches the pipeline is dispatched from
$BRANCHES = @("main", "audit")

foreach ($b in $BRANCHES) {
  # NB: wrap the IDs in ${ } before ':' — avoids PowerShell drive-scope mangling
  $sub = "repo:${ORG}@${ORG_ID}/${REPO}@${REPO_ID}:ref:refs/heads/$b"
  @{ name = "gh-$b"; issuer = "https://token.actions.githubusercontent.com"
     subject = $sub; audiences = @("api://AzureADTokenExchange") } |
    ConvertTo-Json | Set-Content -Encoding utf8 fic.json
  az ad app federated-credential create --id $APP_ID --parameters "@fic.json"
}
Remove-Item fic.json

# verify — each subject must be COMPLETE (…@<repoId>:ref:refs/heads/<branch>)
az ad app federated-credential list --id $APP_ID --query "[].{name:name,subject:subject}" -o table
```
> Add one credential per subject you use (branches, `pull_request`, environments), **or** create
> a single *flexible* federated credential with a claims-matching expression (below). If login
> fails with **`AADSTS700213`**, the presented subject doesn't match any credential — copy the
> exact subject from the failing run's log and add it.

#### Also required for **phase chaining**: a `pull_request` credential

The phases chain on **PR merge** (see §… phase hand-off): each phase runs `on: pull_request:
[closed]`. For a **`pull_request` event** GitHub issues a **fixed** OIDC subject that ends in
`:pull_request` (never `:ref:refs/heads/<branch>`), so the branch credentials above do **not**
match — chained runs fail `azure/login` with `AADSTS700213` until you add this one credential
(it covers **every** chained phase, 2→6):

```powershell
$APP_ID  = az ad app list --display-name "ai-models-lifecycle-oidc" --query "[0].appId" -o tsv
$ORG     = "pamontag-org-ghe"; $REPO = "ai_models_lifecycle"
$ORG_ID  = gh api "orgs/$ORG"        --jq ".id"     # 244688864
$REPO_ID = gh api "repos/$ORG/$REPO" --jq ".id"     # 1309945646

$sub = "repo:${ORG}@${ORG_ID}/${REPO}@${REPO_ID}:pull_request"   # NB: ends in :pull_request
@{ name = "gh-pull-request"; issuer = "https://token.actions.githubusercontent.com"
   subject = $sub; audiences = @("api://AzureADTokenExchange") } |
  ConvertTo-Json | Set-Content -Encoding utf8 fic-pr.json
az ad app federated-credential create --id $APP_ID --parameters "@fic-pr.json"
Remove-Item fic-pr.json
```
> Creating/updating federated credentials needs directory write rights on the app registration.
> If you get **`Insufficient privileges to complete the operation`** (or a stale-token
> `TokenCreatedWithOutdatedPolicies`), refresh first: `az account clear; az login --use-device-code`,
> then retry — or add the credential from the **Portal** (App registration → *Certificates &
> secrets* → *Federated credentials* → *Add* → **Other issuer**, Issuer
> `https://token.actions.githubusercontent.com`, **Explicit subject identifier** =
> `repo:pamontag-org-ghe@244688864/ai_models_lifecycle@1309945646:pull_request`, Audience
> `api://AzureADTokenExchange`).

#### Cover **all branches** with one *flexible* federated credential

Instead of one credential per branch, use a single **flexible federated identity credential**
(claims-matching). Entra does **not** allow standard (subject-based) and flexible credentials to
coexist on the same app, so remove the subject-based ones first. Note: the Azure CLI
`federated-credential create` still **requires `subject`**, so the flexible credential is created
through **Microsoft Graph** (`az rest`):

```powershell
$APP_ID  = az ad app list --display-name "ai-models-lifecycle-oidc" --query "[0].appId" -o tsv
$OBJ_ID  = az ad app show --id $APP_ID --query id -o tsv          # object id (not appId)
$ORG     = "pamontag-org-ghe"; $REPO = "ai_models_lifecycle"

# fetch the org/repo database IDs from the GitHub API (no failed run needed)
$ORG_ID  = gh api "orgs/$ORG"        --jq ".id"
$REPO_ID = gh api "repos/$ORG/$REPO" --jq ".id"

# 1) remove any existing credentials via Graph (the CLI can't delete flexible ones)
$existing = (az rest --method GET `
  --url "https://graph.microsoft.com/beta/applications/$OBJ_ID/federatedIdentityCredentials" | ConvertFrom-Json).value
foreach ($c in $existing) {
  az rest --method DELETE --url "https://graph.microsoft.com/beta/applications/$OBJ_ID/federatedIdentityCredentials/$($c.id)"
}

# 2) create ONE flexible credential (matches EVERY branch) via Microsoft Graph.
#    NB: wrap vars in ${ } — PowerShell would otherwise read "$REPO_ID:ref" as a drive-scoped
#    variable and MANGLE the expression (producing a credential that never matches).
$expr = "claims['sub'] matches 'repo:${ORG}@${ORG_ID}/${REPO}@${REPO_ID}:ref:refs/heads/*'"
@{
  name = "gh-all-branches"
  issuer = "https://token.actions.githubusercontent.com"
  audiences = @("api://AzureADTokenExchange")
  claimsMatchingExpression = @{ value = $expr; languageVersion = 1 }
} | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 fic-flex.json

az rest --method POST `
  --url "https://graph.microsoft.com/beta/applications/$OBJ_ID/federatedIdentityCredentials" `
  --headers "Content-Type=application/json" --body "@fic-flex.json"
Remove-Item fic-flex.json
```

> Use the **`beta`** Graph endpoint: flexible credentials (`claimsMatchingExpression`) are not on
> `v1.0` yet — `v1.0` returns *"Property 'subject' cannot be empty."*

- The `*` in the pattern matches any branch name (including `feature/x`).
- To **also** cover pull-request and environment runs, broaden the pattern to
  `repo:pamontag-org-ghe@244688864/ai_models_lifecycle@1309945646:*` (more permissive), or add
  extra expressions joined with `||`.
- `languageVersion` must be `1`; a recent Azure CLI is required. Verify with
  `az ad app federated-credential list --id $APP_ID -o table`.
- **Flexible FICs are in preview** (Graph/Portal only) and can take a few minutes to propagate. If
  a run fails with **`AADSTS7002131` ("no federated identity credential expression matched")**,
  confirm the credential exists and the expression is right
  (`az rest --method GET --url "https://graph.microsoft.com/beta/applications/$OBJ_ID/federatedIdentityCredentials"`),
  wait a couple of minutes, or fall back to **one standard subject credential per branch** — the
  most reliable option: reuse the §7.2 block, changing only the trailing `:ref:refs/heads/<branch>`.
- **PowerShell gotcha:** always wrap the ID variables in `${ }` before a `:` (e.g. `${REPO_ID}:ref`).
  Otherwise PowerShell parses `$REPO_ID:ref` as a drive-scoped variable and silently produces a
  broken subject/expression like `…ai_models_lifecycle@/heads/*` — the #1 cause of `AADSTS7002131`.
- **The Azure CLI can't list or delete flexible FICs** (`az ad app federated-credential list/delete`
  fails with *"Property 'subject' cannot be empty."* because they have no `subject`). Manage them
  through Graph: `GET`/`DELETE` `https://graph.microsoft.com/beta/applications/$OBJ_ID/federatedIdentityCredentials[/{id}]`.
- **Repairing an already-mangled subject (`…@/heads/<branch>`)** — patch it in place via Graph
  instead of recreating. **On Windows the inline `--body` gets corrupted** (`az rest` returns
  *"Unable to read JSON request payload"*); write the JSON to a file and pass `--body "@file"`:

  ```powershell
  $OBJ_ID  = az ad app show --id $APP_ID --query id -o tsv
  $creds   = (az rest --method GET --url "https://graph.microsoft.com/beta/applications/$OBJ_ID/federatedIdentityCredentials" | ConvertFrom-Json).value
  foreach ($b in @("main","audit")) {
    $c   = $creds | Where-Object { $_.name -eq "gh-$b" }
    $sub = "repo:${ORG}@${ORG_ID}/${REPO}@${REPO_ID}:ref:refs/heads/$b"
    @{ subject = $sub } | ConvertTo-Json -Compress | Set-Content -Encoding utf8 -NoNewline fic-patch.json
    az rest --method PATCH `
      --url "https://graph.microsoft.com/beta/applications/$OBJ_ID/federatedIdentityCredentials/$($c.id)" `
      --headers "Content-Type=application/json" --body "@fic-patch.json"
  }
  Remove-Item fic-patch.json
  # verify each subject is COMPLETE (…@<repoId>:ref:refs/heads/<branch>)
  (az rest --method GET --url "https://graph.microsoft.com/beta/applications/$OBJ_ID/federatedIdentityCredentials" | ConvertFrom-Json).value |
    Select-Object name, subject | Format-Table -AutoSize -Wrap
  ```

### 7.3 RBAC on the Foundry resource
```powershell
$FOUNDRY = "<foundry-account>"; $RG = "<resource-group>"
$FOUNDRY_ID = az cognitiveservices account show -n $FOUNDRY -g $RG --query id -o tsv
# call the models (data plane, scope cognitiveservices.azure.com/.default)
az role assignment create --assignee $APP_ID --role "Cognitive Services User"        --scope $FOUNDRY_ID
# catalog reads + deployment management (management plane)
az role assignment create --assignee $APP_ID --role "Cognitive Services Contributor" --scope $FOUNDRY_ID
```

**Canary provisioning permissions (Phase 2).** Phase 2 may **create** a new Foundry account and a
model deployment in the **canary subscription**. A resource that doesn't exist yet can't be scoped
to — so grant the app permission at a **parent** scope, and register the resource provider:
```powershell
az account set --subscription "<canary-sub-id>"
az provider register --namespace Microsoft.CognitiveServices
# Contributor at the canary RG (create the RG first) is enough to create the account + deployment:
az role assignment create --assignee $APP_ID --role "Cognitive Services Contributor" `
  --scope "/subscriptions/<canary-sub-id>/resourceGroups/<canary-rg>"
# ...or grant "Contributor" at the subscription scope if Phase 2 must also create the resource group.
```
> Without a role at the RG/subscription scope the canary **create** will fail with
> `AuthorizationFailed`. Assigning a role only on the (not-yet-existing) account is not possible.

### 7.4 (Downstream phases) additional Azure resources
- **Azure API Management** — the AI gateway for rollout/cutover (Phase 6/7).
- **Application Insights / Azure Monitor** — telemetry for latency, errors, tokens.
- **Azure Load Testing** — capacity KPI (Phase 5).
- **Azure Cost Management** — cost-per-token KPI (Phase 5).

---

## 8. GitHub configuration (required)

### 8.1 Repository variables (not secrets — all keyless)
```powershell
$REPO = "pamontag-org-ghe/ai_models_lifecycle"
gh variable set AZURE_CLIENT_ID       -b $APP_ID     -R $REPO
gh variable set AZURE_TENANT_ID       -b $TENANT_ID  -R $REPO
gh variable set AZURE_SUBSCRIPTION_ID -b $SUB_ID     -R $REPO
gh variable set MODEL_ENDPOINT -b "https://<foundry-account>.services.ai.azure.com/openai/v1/responses" -R $REPO
gh variable set MODEL_NAME     -b "gpt-4.1-gs" -R $REPO
```
Phase-specific (add when you reach them): `AZURE_CANARY_SUBSCRIPTION_ID`, `AZURE_REGION`,
`CANARY_FOUNDRY_ACCOUNT`, `CANARY_RG`, `APIM_RG`, `APIM_NAME`, `APIM_API_ID`, `APPINSIGHTS_ID`,
`LOAD_TEST_RESOURCE`, `FOUNDRY_ACCOUNT`, `RG`.

### 8.2 Copilot engine (keyless)
- The workflows use `permissions: copilot-requests: write` so the **built-in `GITHUB_TOKEN`**
  authenticates the Copilot engine — no `COPILOT_GITHUB_TOKEN` PAT needed.
- The org must have the **Copilot in Actions / agentic** entitlement enabled for the repo.
- The engine model is set with a **model alias** (`model: any`) so the runner's Copilot catalog
  picks a supported model (avoids `400 model not supported`).

### 8.3 Azure login available to the agent
Each workflow injects a pre-agent step:
```yaml
steps:
  - uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
```
and opens the Azure endpoints through the sandbox firewall via `network.allowed`
(`login.microsoftonline.com`, `management.azure.com`, `<resource>.services.ai.azure.com`, …).
New actions like `azure/login` must be **approved** into `.github/aw/actions-lock.json`
(`gh aw compile --approve`).

### 8.4 Compile & publish workflows
```powershell
gh extension install github/gh-aw          # first time
gh aw compile                              # compiles all *.md → *.lock.yml
git add .github; git commit -m "compile workflows"; git push
```

---

## 9. Running the pipeline

```powershell
# whole lifecycle
gh workflow run "ai-model-lifecycle" -R pamontag-org-ghe/ai_models_lifecycle

# a single phase (smoke test)
gh workflow run "phase-1-audit" -R pamontag-org-ghe/ai_models_lifecycle
gh run watch -R pamontag-org-ghe/ai_models_lifecycle
```
Outputs appear as **pull requests** (Model Memory, eval reports) and **issues** (gate failures).
The orchestrator also runs on a **weekly schedule** for continuous validation.

---

## 10. Local development

```powershell
python -m pip install -r app/requirements.txt
Copy-Item .env.example .env        # then edit MODEL_ENDPOINT / MODEL_NAME
az login                           # Entra ID for DefaultAzureCredential

python app/generate_documents.py                       # (re)build dossiers + golden set
python -m app.run_extraction --out out/predictions.jsonl
python -m eval.run_parallel_eval --current gpt-4.1-gs --candidate <resolved-target> `
  --report reports/eval.md
```

---

## 11. Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `strict mode: write permission 'contents: write' is not allowed` | gh-aw forbids direct writes | Use `contents: read` + `safe-outputs` |
| `None of the following secrets are set: COPILOT_GITHUB_TOKEN` | Copilot engine not authenticated | Add `copilot-requests: write` (keyless) or set the PAT secret |
| `400 The requested model is not supported` | engine model not in the tier/catalog | Use a supported id or the `any` model alias |
| `model 'auto' is unsupported by this AWF version` | AWF alias not recognised | Use the model-alias format (e.g. `any`, `opus?effort=high`) |
| `AADSTS700213: No matching federated identity record` | FIC subject ≠ presented subject — e.g. a mangled `…@/heads/<branch>`, or a **`pull_request`-triggered (chained) run** whose subject ends in `:pull_request` (no branch FIC matches) | Add/repair the FIC with the exact subject from the run log. For chained (PR-merge) runs add the **`:pull_request`** credential — see §7.2 "Also required for phase chaining" |
| `Continuous access evaluation … TokenCreatedWithOutdatedPolicies` / `argument --id: expected one argument` | stale az token → `$APP_ID` came back empty | Re-auth: `az login --scope https://graph.microsoft.com/.default` (or `az account clear; az login`), verify `$APP_ID`, then re-run |
| Files "committed" in the run but not in the repo | agent ran `git commit` in the sandbox (discarded) | Rely on `create-pull-request` safe-output; don't `git push` manually |
| `GitHub Actions is not permitted to create or approve pull requests` (branch pushed, no PR) | repo/org setting disabled | Enable **Settings → Actions → General → Workflow permissions → "Allow GitHub Actions to create and approve pull requests"** (repo, and org if enforced). Meanwhile open the PR manually from the pushed branch |
| Agent `az` says login unavailable | no Azure session in the sandbox | `azure/login` pre-step + Azure hosts in `network.allowed` (§8.3) |

---

*All content is in English. The platform uses exclusively Microsoft + GitHub services; the only
third-party names appear as interchangeable options in the pluggable evaluation harness.*
