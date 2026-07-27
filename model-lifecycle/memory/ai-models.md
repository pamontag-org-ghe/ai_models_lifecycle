# AI Model Memory

Last audit (UTC): 2026-07-27T09:17:33Z  
Retirement window (days): 365

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure AI Foundry | deployment `gpt-4.1-gs` / `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(... deployment_name=model or settings.model ...)`) | OpenAI v1 Responses API via `agent_framework.azure.AzureOpenAIResponsesClient` | GA | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 |  |  |  |  |  | planned |  | To be resolved in Phase 2. |

## Detection log

| utc timestamp | phase | action | details |
|---|---|---|---|
| 2026-07-27T09:17:33Z | phase-1-audit | added model row | Detected active code call site in `app/extractor.py` using deployment `gpt-4.1-gs`; mapped deployment to catalog model `gpt-4.1` (version `2025-04-14`, retirement `2027-04-14`, within 365-day window). |
