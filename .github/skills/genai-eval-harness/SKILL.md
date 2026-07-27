---
name: genai-eval-harness
description: >
  Reusable, application-agnostic evaluation harness for comparing a CURRENT vs a CANDIDATE
  Azure OpenAI / Foundry model over a golden dataset, and for reporting token cost.
  Ships two generic scripts (no app imports): a parallel A/B evaluator that prefers the
  Azure AI Foundry Evaluation system (azure-ai-evaluation) with an LLM-as-judge fallback,
  and an Azure Cost Management cost reporter. Produces a Markdown evaluation report.
  USE FOR: Phase 5 (evaluate), Phase 7 (cutover smoke), any generic model A/B evaluation,
  run_parallel_eval, cost_report, Foundry evaluators, golden dataset scoring.
---

# GenAI Evaluation Harness skill

## Purpose
Give **any** repository a working, generic evaluation harness so the pipeline never has to
assume an app-specific `eval/run_parallel_eval.py` or `ops/cost_report.py` exists. The scripts
here are **application-agnostic**: they talk to the model over the **Azure OpenAI v1 API** using
`DefaultAzureCredential` (no API keys) and read a golden `.jsonl` with a flexible schema.

## What it ships
- `scripts/run_parallel_eval.py` — runs the **current** and **candidate** deployments in parallel
  over the golden set, scores output quality, captures latency, compares against `kpi.yml`
  thresholds, and writes a Markdown report. **Prefers Azure AI Foundry Evaluation**
  (`azure-ai-evaluation`) when available/enabled; otherwise falls back to a built-in LLM-as-judge.
- `scripts/cost_report.py` — generic **Azure Cost Management** query that appends a token/cost
  section to the same Markdown report.

## How the pipeline uses it
1. If the target repo already has `eval/run_parallel_eval.py`, use it. **Otherwise copy** this
   skill's `scripts/run_parallel_eval.py` into the repo's `eval/` folder (and
   `scripts/cost_report.py` into `ops/`). They are self-contained and need no app code.
2. Resolve `--current` and `--candidate` from the **Model Memory**
   (`model-lifecycle/memory/ai-models.md` → `## Replacements / migration targets`): current model
   and the substitute deployment + canary endpoint.
3. Run:
   ```bash
   python eval/run_parallel_eval.py \
     --golden eval/golden_dataset.jsonl \
     --current  "<current-deployment>"  --current-endpoint  "<current Foundry endpoint>" \
     --candidate "<substitute-deployment>" --candidate-endpoint "<canary endpoint>" \
     --judge "<gpt-5.x judge deployment>" --kpi .github/workflows/lifecycle/config/kpi.yml \
     --use-foundry "${USE_FOUNDRY_EVALUATION:-true}" \
     --report model-lifecycle/reports/eval-$(date -u +%F).md
   python ops/cost_report.py --subscription "$AZURE_CANARY_SUBSCRIPTION_ID" \
     --deployment "<substitute-deployment>" --append model-lifecycle/reports/eval-$(date -u +%F).md
   ```

## Foundry evaluation (preferred)
When `--use-foundry true` (repo variable `USE_FOUNDRY_EVALUATION`, default `true`) and the
`azure-ai-evaluation` package is importable, the harness scores each answer with Foundry's
built-in evaluators — **Groundedness, Relevance, Coherence, Fluency** — using the **judge**
deployment (`kpi.yml → judge.deployment_name`, a GPT-5.x model) hosted on the **canary Foundry**
resource just created by Phase 2. The judge `model_config` points at the canary endpoint via
`DefaultAzureCredential` (keyless). If the package is missing, the harness prints a notice and
uses its internal LLM-as-judge over the same rubric so the run still produces a report.

## Golden dataset schema (flexible)
Each line is a JSON object. The harness accepts any of:
- `{"messages": [{"role":"user","content":"..."}]}`
- `{"query": "...", "context": "..."}`
- `{"input": "..."}` (or `prompt`)
Optional `expected` / `ground_truth` / `context` improve Groundedness scoring.

## Dependencies
`pip install openai azure-identity` (always) and `pip install azure-ai-evaluation` (for Foundry
evaluators). All auth is keyless via `DefaultAzureCredential` (scope
`https://cognitiveservices.azure.com/.default`).
