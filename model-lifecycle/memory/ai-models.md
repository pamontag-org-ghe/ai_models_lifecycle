# AI Model Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure OpenAI (Azure AI Foundry) | deployment: `gpt-4.1-gs` (from `MODEL_NAME`), endpoint: `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model, ...)`) + `app/config.py` default `MODEL_NAME=gpt-4.1-gs` | Microsoft Agent Framework `agent_framework.azure.AzureOpenAIResponsesClient` (OpenAI v1 Responses API) | deprecated | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 |  |  |  |  |  | planned |  | To be resolved in Phase 2. |

## Detection log

| timestamp (UTC) | action | id | details | source |
|---|---|---|---|---|
| 2026-07-27T12:36:06Z | add | M1 | Detected runtime model invocation in application code (`deployment_name=model or settings.model`) with deployment default `gpt-4.1-gs`; resolved catalog model `gpt-4.1` version `2025-04-14`, retirement `2027-04-14T00:00:00Z`, flagged within retirement window (`365` days from `today-utc`). | `app/extractor.py`, `app/config.py`, `model-catalog.json`, `today-utc.txt`, `retirement-window-days.txt` |
