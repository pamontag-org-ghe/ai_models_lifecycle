# AI Model Memory

Last audit (UTC): 2026-07-27T08:09:05Z  
Retirement window (days): 365

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure OpenAI (Azure AI Foundry) | deployment: `gpt-4.1-gs`; endpoint from `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model, ...)`), `app/config.py` (`MODEL_NAME` default `gpt-4.1-gs`) | OpenAI v1 Responses API via `agent_framework.azure.AzureOpenAIResponsesClient` | deprecated | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 |  |  |  |  |  | planned |  | Phase 2 resolves target model and canary pointers. |

## Detection log

| utc timestamp | action | details |
|---|---|---|
| 2026-07-27T08:09:05Z | create | Created Model Memory file from baseline scan. |
| 2026-07-27T08:09:05Z | detect | Confirmed active model call site in application code at `app/extractor.py` with `AzureOpenAIResponsesClient` using deployment `gpt-4.1-gs` (from `settings.model`). |
| 2026-07-27T08:09:05Z | resolve | Mapped deployment `gpt-4.1-gs` to catalog model `gpt-4.1` version `2025-04-14`; retirement date from `model-catalog.json` model.deprecation.inference = `2027-04-14T00:00:00Z`. |
| 2026-07-27T08:09:05Z | flag | Retirement date 2027-04-14 is within 365 days of today (2026-07-27): model marked in-window for Phase 2 targeting. |
