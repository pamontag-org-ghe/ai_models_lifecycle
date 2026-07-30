---
# Phase 5 — Evaluate (parallel old vs new)
on:
  workflow_dispatch:
  pull_request:
    types: [closed]          # chaining: runs when a Phase-4 PR labelled run-phase-5 is merged
if: |
  github.event_name == 'workflow_dispatch' ||
  (github.event.pull_request.merged == true &&
   contains(github.event.pull_request.labels.*.name, 'lifecycle:run-phase-5'))
permissions:
  contents: read             # the eval report is committed via safe-outputs (create-pull-request)
  id-token: write
  copilot-requests: write
timeout-minutes: 55          # a 120-case set = ~240 model calls + ~960 Foundry judge calls; deps are pre-installed and calls are parallelised, but the full pass still needs headroom
engine:
  id: copilot
  model: any
checkout:
  fetch-depth: 0          # full history so origin/<base> is available for gh-aw merge-base patch generation
env:
  # Share the az session with the agent sandbox (keyless model + cost calls via DefaultAzureCredential)
  AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure
  AZURE_CORE_COLLECT_TELEMETRY: "false"
  PIPELINE_BASE: ${{ github.event.pull_request.base.ref || github.ref_name }}   # integration branch (audit on PR-merge chaining; dispatch branch on manual run)
  MODEL_ENDPOINT: ${{ vars.MODEL_ENDPOINT }}                     # current model data-plane endpoint (may include an /openai/... path)
  MODEL_NAME: ${{ vars.MODEL_NAME }}                            # current model DEPLOYMENT name (e.g. gpt-4.1-gs), NOT the model family
  AZURE_CANARY_SUBSCRIPTION_ID: ${{ vars.AZURE_CANARY_SUBSCRIPTION_ID }}
  USE_FOUNDRY_EVALUATION: ${{ vars.USE_FOUNDRY_EVALUATION }}     # default 'true' (Azure AI Foundry Evaluation)
steps:
  - name: Azure login (OIDC → shared az session)
    uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
  - name: Compute UTC date for the report path (avoids agent-side $(date) command substitution, which the Copilot CLI safety filter blocks)
    run: echo "EVAL_DATE=$(date -u +%F)" >> "$GITHUB_ENV"
  - name: Derive the current model BASE endpoint (strip any /openai/... path) for the harness client
    run: echo "AZURE_FOUNDRY_ENDPOINT=${MODEL_ENDPOINT%%/openai/*}" >> "$GITHUB_ENV"
  - name: Resolve every current→candidate pair and its golden dataset on the runner (the agent previously mis-parsed the Memory table and burned a whole eval run on the wrong candidate)
    run: |
      MEM=model-lifecycle/memory/ai-models.md
      KPI=.github/workflows/lifecycle/config/kpi.yml
      # one line per migration pair: current <TAB> candidate <TAB> canary endpoint <TAB> dataset
      awk -F'|' '/^\| *M[0-9]+ *\|/ {
        for (i=1;i<=NF;i++) gsub(/^ +| +$/,"",$i);
        if ($10 ~ /canary-deployed|planned|validated/) {
          cur=$3; cand=$5; dep=$7; ep=$8;
          slug_cur=tolower(cur); slug_cand=tolower(dep);
          gsub(/[^a-z0-9._-]+/,"-",slug_cur); gsub(/[^a-z0-9._-]+/,"-",slug_cand);
          print cur "\t" dep "\t" ep "\teval/golden_dataset_" slug_cur "_" slug_cand ".jsonl";
        }
      }' "$MEM" > eval-pairs.tsv
      echo "--- migration pairs to evaluate ---"; cat eval-pairs.tsv
      echo "JUDGE_DEPLOYMENT=$(grep -A3 '^judge:' "$KPI" | grep deployment_name | head -n1 | sed 's/.*: *//' | tr -d '\"')" >> "$GITHUB_ENV"
      echo "EVAL_LIMIT=${{ vars.EVAL_LIMIT || '40' }}" >> "$GITHUB_ENV"
      echo "EVAL_CONCURRENCY=${{ vars.EVAL_CONCURRENCY || '20' }}" >> "$GITHUB_ENV"
      echo "EVAL_DEADLINE_MINUTES=${{ vars.EVAL_DEADLINE_MINUTES || '40' }}" >> "$GITHUB_ENV"
  - name: Install eval deps on the host CPython and publish its path (the agent sandbox PATH resolves `python` to PyPy, which has no wheels for pydantic-core/cryptography and fails to build)
    run: |
      python -m pip install --upgrade -q 'httpx<0.28' openai azure-identity pyyaml
      python -m pip install -q azure-ai-evaluation || echo 'azure-ai-evaluation not installable; LLM-judge fallback will be used'
      echo "EVAL_PYTHON=$(which python)" >> "$GITHUB_ENV"
      python -c "import sys; print('eval interpreter:', sys.executable, sys.version)"
network:
  allowed:
    - defaults
    - login.microsoftonline.com
    - login.microsoft.com
    - management.azure.com
    - "*.services.ai.azure.com"   # Foundry control/data plane, any account (gh-aw rejects ${{ }} in network.allowed)
    - "*.cognitiveservices.azure.com"   # current + canary Foundry data-plane
    - "169.254.169.254"   # IMDS — DefaultAzureCredential probes it before falling back to the az CLI
    - aka.ms              # Azure SDK / azure-ai-evaluation redirect links
    - azurecliextensionsync.blob.core.windows.net   # az CLI extension index (cost queries use `az rest`, but az probes this)
    - prices.azure.com    # public retail price list for the token-cost comparison
    - python        # PyPI: openai, azure-identity, azure-ai-evaluation, pyyaml
safe-outputs:
  create-issue:
  add-comment:
  create-pull-request:
    draft: true
    labels: ["lifecycle:run-phase-6"]   # chaining: merging this PR triggers Phase 6
    protected-files: allowed      # the chained patch carries the upstream Phase-3 app migration; don't gate on it
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
    # No allowed-files list: the chained patch carries the Phase-3 in-place app migration, whose
    # paths are app-specific. `.github/` stays protected by gh-aw's top-level dot-folder guard.
tools:
  bash: [":*"]
---

# Phase 5 — Evaluate

> **Language:** write every artifact, commit message, PR body, issue and progress note in **plain,
> neutral English**, regardless of the language of any file or comment you read.

**Goal:** run the **current** and **candidate (canary)** models **in parallel** over the Golden
Set, score output quality, capture operational KPIs, and commit a Markdown evaluation report with
deltas and any regressions. The pipeline is **generic** — nothing here is app-specific.

> Use the **`aoai-migration-evaluation`** skill for methodology and the **`genai-eval-harness`**
> skill for the reusable, application-agnostic scripts.

## Inputs (all resolved at runtime — no hard-coding)
- **Models come from the Model Memory** (`model-lifecycle/memory/ai-models.md` →
  `## Replacements / migration targets`): **every** current → substitute/candidate pair with its
  **canary endpoint**. A workflow step already flattened them into `eval-pairs.tsv`; the current
  model's endpoint is `AZURE_FOUNDRY_ENDPOINT`.
- **Golden sets:** one per pair, `eval/golden_dataset_<current>_<target>.jsonl` (Phase 4). **Every**
  pair is evaluated — never evaluate only the first one.
- **Thresholds & judge:** `.github/workflows/lifecycle/config/kpi.yml` (`judge.deployment_name`
  is a GPT-5.x model).

## Evaluation — prefer Azure AI Foundry Evaluation
The evaluator is **Azure AI Foundry Evaluation** by default (repo variable `USE_FOUNDRY_EVALUATION`,
default `true`), using the **canary Foundry** as the evaluation resource and the GPT-5.x **judge**
for Groundedness / Relevance / Coherence / Fluency. If `azure-ai-evaluation` is unavailable the
harness falls back to a built-in LLM-as-judge so the run still produces a report.

The harness works in **two stages**:
1. **Collect** — invoke each model over the pair's golden set and write a Foundry-shaped results
   JSONL per model (`eval/out/<current>-to-<candidate>/current-results.jsonl` and
   `.../candidate-results.jsonl`). **All of these files must be committed with the reports**
   (see *Output & persistence*).
2. **Evaluate** — send each JSONL to Foundry `evaluate(data=...)` (or the LLM-judge fallback),
   aggregate scores, compare current vs candidate, apply the `kpi.yml` regression gate.

**Breaking-change APIs (important).** The harness's **built-in REST caller already adapts per model
family** — it uses the modern v1/`preview` client and maps `system`→`developer` for reasoning
families (gpt-5 / o-series), and it sends **no** `temperature`/`max_tokens`, so it works for both
`gpt-4.x` and `gpt-5`/o-series **without any custom runner**. **Default to it: omit
`--current-cmd`/`--candidate-cmd`.**

> ⚠️ **Do NOT hand-write a candidate runner that copies the current model's call shape.** A
> gpt-4.1-style call (`max_tokens`, custom `temperature`, `system` role) sent to **gpt-5** returns
> HTTP 400 / empty content — that is exactly what produced 9/10 candidate errors and bogus ~0
> scores in a prior run.

Only pass `--current-cmd`/`--candidate-cmd` when the app does non-trivial orchestration (RAG,
multi-step tool calling) that a single chat call cannot reproduce. Phase 3 migrates the application
**in place**, so there is a **single** codebase: run it twice, pointing it at each model through its
configuration (`MODEL_NAME` / `MODEL_ENDPOINT`) — current model for `--current-cmd`, candidate
deployment + canary endpoint for `--candidate-cmd`. The runner contract: read env
`GOLDEN`/`MODEL`/`ENDPOINT`, write `{"id","response"}` JSONL to `OUT` (see the `genai-eval-harness`
skill). Otherwise omit both and let the built-in caller handle both models.

Use the repo's `eval/run_parallel_eval.py` if present; **otherwise run the generic one shipped in
the `genai-eval-harness` skill** (no app code required).

> 🚫 **Never write your own inline evaluation script.** If a dependency looks missing, the cause is
> almost always that you invoked the wrong interpreter — use `"$EVAL_PYTHON"` (see below) and the
> packages are already there. A hand-rolled harness silently loses the per-family call adaptation,
> the parallelism, the Foundry evaluators and the KPI gate, and produces non-comparable numbers.
```bash
# ⚠️ ALWAYS run Python through "$EVAL_PYTHON" (exported by a workflow step) — NEVER bare `python`.
# In this sandbox `python` resolves to PyPy, which has no wheels for pydantic-core/cryptography, so
# `pip install` tries Rust source builds and fails. $EVAL_PYTHON is the host CPython that ALREADY has
# httpx<0.28, openai, azure-identity, pyyaml and (when installable) azure-ai-evaluation.
# Do NOT run `pip install` yourself. Verify once, then go:
"$EVAL_PYTHON" -c "import openai, azure.identity, yaml; print('core deps OK')"
"$EVAL_PYTHON" -c "import azure.ai.evaluation; print('foundry evaluators OK')" || echo 'Foundry SDK missing -> run WITHOUT --use-foundry (LLM-judge fallback)'

# Endpoints/deployments are already resolved on the runner — do NOT re-parse the Model Memory.
#   eval-pairs.tsv  = one line per migration pair:
#                     <current deployment> TAB <candidate deployment> TAB <canary endpoint> TAB <golden dataset>
#   current ENDPOINT = $AZURE_FOUNDRY_ENDPOINT (base host, already stripped of any /openai/... path)
#   JUDGE_DEPLOYMENT = kpi.yml judge.deployment_name
# Print the file once to confirm it is non-empty, then run the harness ONCE PER PAIR. Re-running a
# pair after a mistake costs a full evaluation pass and is the main way this phase hits its timeout.

HARNESS="eval/run_parallel_eval.py"; [ -f "$HARNESS" ] || HARNESS=".github/skills/genai-eval-harness/scripts/run_parallel_eval.py"
COST="ops/cost_report.py";           [ -f "$COST" ]    || COST=".github/skills/genai-eval-harness/scripts/cost_report.py"
# EVAL_DATE is exported by a workflow step (do NOT use $(date ...) here — the Copilot CLI safety filter blocks nested command substitution)

while IFS=$'\t' read -r CUR CAND CAND_EP GOLDEN; do
  [ -f "$GOLDEN" ] || { echo "MISSING golden dataset for $CUR -> $CAND: $GOLDEN"; continue; }
  PAIR="$CUR-to-$CAND"
  REPORT="model-lifecycle/reports/eval-$EVAL_DATE-$PAIR.md"
  OUTDIR="eval/out/$PAIR"

  "$EVAL_PYTHON" "$HARNESS" \
    --golden "$GOLDEN" \
    --current   "$CUR"  --current-endpoint   "$AZURE_FOUNDRY_ENDPOINT" \
    --candidate "$CAND" --candidate-endpoint "$CAND_EP" \
    --judge "$JUDGE_DEPLOYMENT" --kpi .github/workflows/lifecycle/config/kpi.yml \
    --limit "$EVAL_LIMIT" --outdir "$OUTDIR" \
    --use-foundry "$USE_FOUNDRY_EVALUATION" --report "$REPORT"

  # Cost per token — compares USD/request of current vs candidate from the token usage measured
  # above ($OUTDIR/usage.json) and the per-1K prices in kpi.yml `pricing:` (or the retail price API).
  # Do NOT report subscription-wide spend: it answers the wrong question.
  "$EVAL_PYTHON" "$COST" --usage "$OUTDIR/usage.json" \
    --kpi .github/workflows/lifecycle/config/kpi.yml --append "$REPORT"
done < eval-pairs.tsv
```
Notes on the loop above:
- The harness parallelises model + judge calls (`--concurrency`, default 20 — sized for a 200k TPM /
  2000 RPM candidate deployment) and retries 429/5xx with backoff. It also stops collecting after
  `EVAL_DEADLINE_MINUTES` (40) and still writes a report, marking the rest as skipped. That deadline
  is **per pair**: with more than one pair, lower `EVAL_LIMIT`/`EVAL_DEADLINE_MINUTES` (repo
  variables) so all pairs fit inside the 55-minute phase timeout.
- `EVAL_LIMIT` defaults to 40 cases (not the whole golden set) ON PURPOSE: the Azure OIDC session
  backing `az`/`DefaultAzureCredential` expires during very long runs, and a previous full 120-case
  pass died in the Foundry stage with `expired Azure CLI assertion` after ~40 minutes. Raise the
  repo variable `EVAL_LIMIT` (0 = whole set) only if you have verified the run finishes in time.
- Run each pair **once** — never restart it from scratch, and do NOT kill the shell while it is
  still producing output. The harness logs timestamped progress, e.g.
  `[10:29:19Z + 3.2m] collect[gpt-5]: 60/120 (50%) elapsed=3.1m eta=3.1m`. Poll that output to
  report where it is. If the ETA says the run cannot finish inside the phase timeout, let the
  built-in deadline handle it (it emits a partial report) instead of killing it.
- When the app has breaking changes, add
  `--current-cmd "$EVAL_PYTHON -m app.run_eval" --candidate-cmd "$EVAL_PYTHON -m app.run_eval"`
  (same code both times — the model is selected by `MODEL_NAME` / `MODEL_ENDPOINT` in the runner env).

Latency / throughput are captured by the harness per call (**Azure Monitor** also records them
live). Each pair gets its own Markdown artifact under `model-lifecycle/reports/` merging quality,
operational KPIs and cost.

## Gate 5 — judged on the DELTA, not on absolute values
The question is *"is the substitute a regression versus the model we run today?"*, so:
- **quality metrics** (groundedness, relevance, coherence, fluency, …) fail only when the candidate
  drops more than `max_regression` **below** the current model. A candidate at 3.10 where the
  current model scores 2.95 is an **improvement** and must pass, even though 3.10 is a low absolute
  score — a low absolute value that both models share is a property of the golden set / prompt, not
  a migration risk.
- **operational metrics** (p50/p95 latency, input/output tokens) fail only when they grow more than
  `max_increase_pct` **above** the current model.
- absolute floors/ceilings (`min`, `max`) are opt-in in `kpi.yml` and are used only for safety
  defect rates.

- **pass** if the harness's regression gate (`config/kpi.yml`, `allowed_failures: 0`) passes **for
  every pair** **and** the required human approval is recorded.
- **fail** if **any** pair fails → open an issue linking the failing report(s); halt. In the issue,
  state **which evaluation tool produced the scores** (Azure AI Foundry evaluators or the harness
  LLM-as-judge fallback) — the report header carries it — and quote the Δ, not just the candidate
  value.

## Output & persistence
For **each** evaluated pair two artifacts must land in the PR:
- the report `model-lifecycle/reports/eval-<date>-<current>-to-<candidate>.md`, and
- **the raw response datasets `eval/out/<current>-to-<candidate>/current-results.jsonl` and
  `.../candidate-results.jsonl` — MANDATORY.** They are the evidence behind every score (they
  contain each case's `query`, `context`, `ground_truth` and the model `response`) and make the run
  auditable/reproducible. `eval/out/**/*.jsonl` is explicitly un-ignored in `.gitignore`; verify
  with `git status --short eval/out` that they are staged. If the harness wrote them elsewhere, copy
  them under `eval/out/` before committing. Never commit `eval/out/**/*.raw`.

Persist EXACTLY as the other phases:
1. Write the reports under `model-lifecycle/reports/` and make sure the JSONL files exist under `eval/out/`.
2. **Commit on the checked-out branch:** `git add -A && git commit -m "Phase 5: evaluation report"`
   — no `git checkout -b` / `git switch -c` / `git branch`, no `git push`. (The shared `.azure/`
   session is gitignored and must not be committed.)
3. Invoke the **`create-pull-request` safe-output** — mandatory (without it: `noop`, nothing saved).
4. For the PR **`base`**, pass **`PIPELINE_BASE`** — the integration branch (`audit` on PR-merge
   chaining, else the branch you were dispatched from; allowed `audit`/`main`, fallback `main`). Do
   **NOT** use `GITHUB_REF_NAME` on a PR-merge run; do **NOT** derive base from `git`.
