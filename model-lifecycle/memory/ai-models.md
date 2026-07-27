# AI Model Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure OpenAI (Azure AI Foundry) | deployment: `gpt-4.1-gs` via `MODEL_NAME`; endpoint: `MODEL_ENDPOINT` base URL | `app/extractor.py:48` (`AzureOpenAIResponsesClient(... deployment_name=model or settings.model)`), `app/run_extraction.py:24-25` | Microsoft Agent Framework `agent_framework.azure.AzureOpenAIResponsesClient` (OpenAI v1 Responses API) | deprecated | 2027-04-14 (within 365-day window from 2026-07-27) |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|

## Detection log

| timestamp (UTC) | action | details |
|---|---|---|
| 2026-07-27T11:49:04Z | create | Initialized Model Memory from source-code call-site detection. Resolved deployment `gpt-4.1-gs` to model family `gpt-4.1` and version `2025-04-14`; retirement date from `model-catalog.json` (`model.deprecation.inference=2027-04-14T00:00:00Z`). |
