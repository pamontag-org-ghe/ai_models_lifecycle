# AI Model Memory

Last updated: 2026-07-24

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Microsoft Azure AI Foundry (OpenAI) | deployment `gpt-4.1-gs` on `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model)`), `app/config.py` (`MODEL_NAME` default) | Microsoft Agent Framework `AzureOpenAIResponsesClient` (Responses API) | deprecated | 2026-10-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|

## Detection log

| timestamp (UTC) | phase | action | id | details |
|---|---|---|---|---|
| 2026-07-24T08:29:42Z | Phase 1 (Audit) | Added model from verified code call site and catalog retirement metadata | M1 | `app/extractor.py` uses `AzureOpenAIResponsesClient` with deployment `gpt-4.1-gs`; catalog model `gpt-4.1` version `2025-04-14` retires on `2026-10-14` (within 120 days). |
| 2026-07-24T08:48:46Z | Phase 1 (Audit) | Revalidated model usage from code call site and retirement window from catalog | M1 | Confirmed active invocation in `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model)` with default `MODEL_NAME=gpt-4.1-gs` from `app/config.py`); catalog still maps to `gpt-4.1` version `2025-04-14` retiring `2026-10-14` (within 120 days). |
