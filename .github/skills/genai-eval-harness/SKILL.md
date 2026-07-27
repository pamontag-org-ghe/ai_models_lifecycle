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
- `scripts/run_parallel_eval.py` — a **two-stage** harness:
  - **Stage A — collect:** invokes the **current** and **candidate** models over the golden set and
    writes a Foundry-shaped results JSONL per model
    (`eval/out/current-results.jsonl`, `eval/out/candidate-results.jsonl`,
    rows `{id, query, context, ground_truth, response}`). Invocation is **pluggable** so two models
    with **breaking-change APIs** can be called differently (see below).
  - **Stage B — evaluate:** sends each results JSONL to **Azure AI Foundry Evaluation**
    (`azure-ai-evaluation.evaluate(data=...)`) with the GPT-5.x judge (Groundedness, Relevance,
    Coherence, Fluency); or a built-in **LLM-as-judge** fallback. Then writes the Markdown report
    and sets the regression-gate exit code from `kpi.yml`.
- `scripts/cost_report.py` — generic **Azure Cost Management** query appended to the report.

## Handling two models with DIFFERENT (breaking-change) APIs
If the current and candidate models are called differently (v1 API, `max_completion_tokens`,
`reasoning_effort`, `system`→`developer`, structured output, tool calling), pass a **runner** per
model instead of the built-in REST caller:

- `--current-cmd`  — run the **original** app to answer the golden set with the current model.
- `--candidate-cmd` — run the **Phase-3 `*_modernized/`** app (already migrated to the substitute).

Runner contract (so the pipeline can **generate one on the fly** if missing): the command reads
env `GOLDEN` (golden jsonl path), `MODEL`, `ENDPOINT`, and writes to env `OUT` a JSONL of
`{"id": <case id>, "response": <model answer>}`. Example a workflow can synthesize:
```bash
# a tiny generic runner the agent can create if the app has no batch entrypoint
python - "$GOLDEN" "$OUT" <<'PY'
import json,os,sys
# ... call the app's own client for os.environ["MODEL"]/["ENDPOINT"], write {id,response} to OUT ...
PY
```
When **no runner** is given, the built-in REST caller is used (keyless, with per-family param
adaptation — reasoning models get the `developer` role) — sufficient for plain Q&A quality checks.

## How the pipeline uses it
1. If the target repo already has `eval/run_parallel_eval.py`, use it. **Otherwise run** this
   skill's `scripts/run_parallel_eval.py` directly (it is self-contained — no need to copy/commit).
2. Resolve `--current` / `--candidate` and endpoints from the **Model Memory**
   (`model-lifecycle/memory/ai-models.md` → `## Replacements / migration targets`).
3. Run (example):
   ```bash
   python .github/skills/genai-eval-harness/scripts/run_parallel_eval.py \
     --golden eval/golden_dataset.jsonl \
     --current  "<current-deployment>"  --current-endpoint  "<current Foundry endpoint>" \
     --candidate "<substitute-deployment>" --candidate-endpoint "<canary endpoint>" \
     --judge "<gpt-5.x judge>" --kpi .github/workflows/lifecycle/config/kpi.yml \
     --use-foundry "${USE_FOUNDRY_EVALUATION:-true}" \
     --report model-lifecycle/reports/eval-$(date -u +%F).md
   # If the app has breaking-change APIs, add runners so each model is called correctly:
   #   --current-cmd "python -m app.run_eval"  --candidate-cmd "python -m app_modernized.run_eval"
   python .github/skills/genai-eval-harness/scripts/cost_report.py \
     --subscription "$AZURE_CANARY_SUBSCRIPTION_ID" --deployment "<substitute-deployment>" \
     --append model-lifecycle/reports/eval-$(date -u +%F).md
   ```

## Foundry evaluation (preferred)
When `--use-foundry true` (repo variable `USE_FOUNDRY_EVALUATION`, default `true`) and the
`azure-ai-evaluation` package is importable, the harness scores each answer with Foundry's
built-in evaluators — **Groundedness, Relevance, Coherence, Fluency** — using the **judge**
deployment (`kpi.yml → judge.deployment_name`, a GPT-5.x model) hosted on the **canary Foundry**
resource just created by Phase 2. The judge `model_config` points at the canary endpoint via
`DefaultAzureCredential` (keyless). If the package is missing, the harness prints a notice and
uses its internal LLM-as-judge over the same rubric so the run still produces a report.

## Golden dataset schema (Azure AI Foundry)
The golden set follows the **Azure AI Foundry evaluation-dataset schema** (JSON Lines), one task
per line:
- `name` (**required**) — unique task id.
- `query` (**required**) — the message sent to the model/agent.
- `ground_truth` (optional) — expected answer (reference-based evaluators).
- `context` (optional) — grounding text (Groundedness for RAG).
- `criteria` (optional) — array of `{name, instruction}` task-level checks.
```jsonl
{"name":"task_001","query":"What is your refund policy?","ground_truth":"30-day refund window"}
```
Ref: https://learn.microsoft.com/azure/foundry/agents/how-to/create-optimizer-dataset
The harness also accepts legacy aliases (`messages` / `input` / `prompt`, `expected`) for backward
compatibility, and maps `name`→case id when present.

## Dependencies
`pip install openai azure-identity` (always) and `pip install azure-ai-evaluation` (for Foundry
evaluators). All auth is keyless via `DefaultAzureCredential` (scope
`https://cognitiveservices.azure.com/.default`).
