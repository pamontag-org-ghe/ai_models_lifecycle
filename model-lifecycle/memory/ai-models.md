# AI Model Memory

Last audit: 2026-07-27T13:24:04Z  
Retirement window (days): 365

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1-gs (maps to gpt-4.1) | 2025-04-14 | Azure AI Foundry | deployment: `gpt-4.1-gs`; endpoint from `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model)`), default deployment in `app/config.py` | Microsoft Agent Framework `agent_framework.azure.AzureOpenAIResponsesClient` (OpenAI v1 Responses API) | deprecated | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1-gs (maps to gpt-4.1) | 2025-04-14 |  |  |  |  |  | planned |  | To be resolved in Phase 2 |

## Detection log

| timestamp (UTC) | action | id | details |
|---|---|---|---|
| 2026-07-27T13:24:04Z | appended | M1 | Detected real code call site in `app/extractor.py` (`deployment_name=model or settings.model`) and resolved retirement from `model-catalog.json` (`model.name=gpt-4.1`, `model.version=2025-04-14`, `model.deprecation.inference=2027-04-14T00:00:00Z`). |
