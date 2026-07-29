# AI Model Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure OpenAI (Azure AI Foundry) | deployment: `gpt-4.1-gs`; endpoint from `MODEL_ENDPOINT` | `app/config.py` (`MODEL_NAME` default), `app/extractor.py` (`AzureOpenAIResponsesClient(... deployment_name=...)`), `app/run_extraction.py` (`build_agent(..., model=...)`) | OpenAI v1 Responses API via `agent_framework.azure.AzureOpenAIResponsesClient` | GA | 2027-04-14T00:00:00Z |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|

## Detection log

| timestamp (UTC) | phase | action | details |
|---|---|---|---|
| 2026-07-29T09:39:37Z | phase-1-audit | initialize | Created Model Memory from application call-site audit. Detected `gpt-4.1-gs` deployment in runtime SDK calls and resolved backing model `gpt-4.1` version `2025-04-14` from `model-catalog.json` with retirement date `2027-04-14T00:00:00Z` (flagged: within 365-day window, 258 days remaining). |
