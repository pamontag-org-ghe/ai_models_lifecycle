# AI Model Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure AI Foundry (OpenAI) | deployment `gpt-4.1-gs` via `MODEL_NAME`; endpoint from `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model)`), `app/config.py` (`MODEL_NAME` default `gpt-4.1-gs`) | Microsoft Agent Framework `agent_framework.azure.AzureOpenAIResponsesClient` (OpenAI v1 Responses) | GA | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|

## Detection log

| timestamp (UTC) | actor | action | details |
|---|---|---|---|
| 2026-07-27T07:17:07Z | phase-1-audit agent | created-memory | Initialized memory from source-confirmed usage (`app/extractor.py`, `app/config.py`) and mapped deployment `gpt-4.1-gs` to catalog model `gpt-4.1` version `2025-04-14` with retirement `2027-04-14`. |
| 2026-07-27T07:24:48Z | phase-2-target-deploy agent | gate-pass-no-flagged-models | Recomputed flagged set from `## Models in use` (<120 days to retirement): none. No replacement resolution or canary provisioning required in this run. |
