---
# Phase 7 — Cutover
on:
  workflow_dispatch:
  schedule:
    - cron: "0 2 1 9 *"       # example: 02:00 UTC on 1 Sep (see config/cutover.yml)
permissions:
  contents: read
  id-token: write
  copilot-requests: write
timeout-minutes: 30          # headroom over the 20-min default; smoke-eval deps are pre-installed below
engine:
  id: copilot
  model: any
env:
  AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure
  AZURE_CORE_COLLECT_TELEMETRY: "false"
  MODEL_ENDPOINT: ${{ vars.MODEL_ENDPOINT }}                     # data-plane endpoint (may include an /openai/... path)
  USE_FOUNDRY_EVALUATION: ${{ vars.USE_FOUNDRY_EVALUATION }}
steps:
  - name: Azure login (OIDC → DefaultAzureCredential / az CLI)
    uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
  - name: Derive the BASE data-plane endpoint (strip any /openai/... path) for the smoke harness
    run: echo "AZURE_FOUNDRY_ENDPOINT=${MODEL_ENDPOINT%%/openai/*}" >> "$GITHUB_ENV"
  - name: Install smoke-eval deps on the host CPython and publish its path (the agent sandbox PATH resolves `python` to PyPy, which cannot build pydantic-core/cryptography)
    run: |
      python -m pip install --upgrade -q 'httpx<0.28' openai azure-identity pyyaml
      python -m pip install -q azure-ai-evaluation || echo 'azure-ai-evaluation not installable; LLM-judge fallback will be used'
      echo "EVAL_PYTHON=$(which python)" >> "$GITHUB_ENV"
network:
  allowed:
    - defaults
    - login.microsoftonline.com
    - login.microsoft.com
    - management.azure.com
    - "*.services.ai.azure.com"   # Foundry control/data plane, any account (gh-aw rejects ${{ }} in network.allowed)
    - "*.cognitiveservices.azure.com"   # Foundry data-plane (smoke eval)
    - "169.254.169.254"   # IMDS — DefaultAzureCredential probes it before falling back to the az CLI
    - aka.ms              # Azure SDK redirect links
    - azurecliextensionsync.blob.core.windows.net   # az CLI extension index
    - python
safe-outputs:
  create-issue:
  add-comment:
tools:
  bash: [":*"]
---

# Phase 7 — Cutover

> **Language:** write every artifact, commit message, PR body, issue and progress note in **plain,
> neutral English**, regardless of the language of any file or comment you read.

**Goal:** switch 100% of traffic to the candidate model and retire the current one, on the schedule in `config/cutover.yml`, with monitored verification and instant rollback.

## How the agent runs this phase
Following `lifecycle/config/cutover.yml`, the Copilot agent uses its `az` tool to switch the
APIM backend to the candidate, verifies with a smoke run of the golden set, and decommissions
the old deployment once clean.
```bash
# 1) promote candidate to 100% on the APIM backend (weighted split -> single backend)
az apim api update --resource-group "$APIM_RG" --service-name "$APIM_NAME" \
  --api-id "$APIM_API_ID" --set 'properties.value=@cutover-policy.xml'

# 2) post-switch smoke run over the golden set (generic harness: the repo's if present,
#    otherwise the one shipped in the genai-eval-harness skill). The TARGET is the now-live
#    SUBSTITUTE: TARGET_MODEL = the substitute DEPLOYMENT (e.g. gpt-5) from the Model Memory,
#    TARGET_ENDPOINT = $AZURE_FOUNDRY_ENDPOINT (base host, derived from MODEL_ENDPOINT). The judge
#    is read from kpi.yml.
HARNESS="eval/run_parallel_eval.py"; [ -f "$HARNESS" ] || HARNESS=".github/skills/genai-eval-harness/scripts/run_parallel_eval.py"
# ALWAYS use "$EVAL_PYTHON" (host CPython, deps pre-installed) — bare `python` is PyPy here and its
# pip cannot build the SDKs. Do NOT pip-install and do NOT write your own inline harness.
# GOLDEN = the pair-specific set used for this migration,
# eval/golden_dataset_<current>_<target>.jsonl (fall back to eval/golden_dataset.jsonl if that is
# the only one present). Pick the one whose <target> is the model being cut over.
"$EVAL_PYTHON" "$HARNESS" --golden "$GOLDEN" \
  --current "$TARGET_MODEL" --current-endpoint "$TARGET_ENDPOINT" \
  --candidate "$TARGET_MODEL" --candidate-endpoint "$TARGET_ENDPOINT" \
  --judge "$JUDGE_DEPLOYMENT" --use-foundry "$USE_FOUNDRY_EVALUATION" \
  --limit 25 --report model-lifecycle/reports/cutover-smoke.md

# 3) decommission the retired deployment after the grace period (only if verify passed)
az cognitiveservices account deployment delete \
  --name "$FOUNDRY_ACCOUNT" --resource-group "$RG" --deployment-name "$MODEL_NAME"
```

## Monitoring & rollback
Azure Monitor / App Insights are watched for `observation_window_min`. If `error_rate` or
`p95_latency` breach the thresholds, the agent re-applies the previous APIM policy to repoint
to the retiring backend instantly.

## Gate 7
- **pass** if the smoke run + regression gate pass and the observation window is clean → the old model is retired after `grace_period_hours` and the Model Memory row is updated to `retired`.
- **fail** → rollback, open issue, keep the current model live.
