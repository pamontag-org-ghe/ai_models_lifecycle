# AI Model Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure OpenAI (Azure AI Foundry) | deployment: `gpt-4.1-gs` · endpoint: `/openai/v1/responses` | `app/extractor.py:48`, `app/config.py:32`, `eval/run_parallel_eval.py:162` | Microsoft Agent Framework `AzureOpenAIResponsesClient` (Responses API v1) | deprecated | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 |  |  |  |  | no | monitoring | n/a | Current model retirement is 2027-04-14 (261 days from 2026-07-27), so it is outside the <180-day Phase 2 replacement window. |

## Detection log

| timestamp (UTC) | phase | action | details |
|---|---|---|---|
| 2026-07-27T07:45:08Z | Phase 1 (Audit) | initialized model memory | Read repository docs (`README.md`, `app/README.md`), confirmed real runtime call site in `app/extractor.py` (`AzureOpenAIResponsesClient(... deployment_name=model or settings.model)`), resolved deployment `gpt-4.1-gs` to catalog model `gpt-4.1` version `2025-04-14` with retirement `2027-04-14` from `model-catalog.json`. |
| 2026-07-27T07:57:00Z | Phase 2 (Target & Deploy) | recomputed retirement window from memory | Using `today-utc.txt` (2026-07-27T07:54:41Z), recalculated `## Models in use`: `gpt-4.1` retires on 2027-04-14 (261 days remaining), so no models are in the <180-day window; no substitute resolution or canary provisioning action is required in this run. |
