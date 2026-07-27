# AI Model Memory

Last updated (UTC): 2026-07-27T14:56:27Z
Retirement window (days): 365

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | gpt-4.1 | 2025-04-14 | Azure AI Foundry (Azure OpenAI) | deployment `gpt-4.1-gs` on endpoint from `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model, ...)`) with default deployment from `app/config.py` (`MODEL_NAME`, default `gpt-4.1-gs`) | OpenAI v1 Responses API via `agent_framework.azure.AzureOpenAIResponsesClient` | deprecated | 2027-04-14 (flagged: yes, within 365 days) |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | gpt-4.1 | 2025-04-14 |  |  |  |  | yes | planned |  | To be resolved in Phase 2. |

## Detection log

| timestamp (UTC) | action | id | details | source |
| --- | --- | --- | --- | --- |
| 2026-07-27T14:56:27Z | added | M1 | Added model from application call site; mapped deployment `gpt-4.1-gs` to catalog model `gpt-4.1` version `2025-04-14`; retirement `2027-04-14`; flagged within 365-day window. | `app/extractor.py`, `app/config.py`, `model-catalog.json` |
