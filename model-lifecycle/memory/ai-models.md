# AI Model Memory

Last updated: 2026-07-24

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Microsoft Azure AI Foundry (OpenAI) | deployment `gpt-4.1-gs` on `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model)`), `app/config.py` (`MODEL_NAME` default) | Microsoft Agent Framework `AzureOpenAIResponsesClient` (Responses API) | deprecated | 2026-10-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | gpt-5.1 | 2025-11-13 | `gpt-5.1` | `https://msfoundryswctl.cognitiveservices.azure.com/` | canary-deployed | fallback-4 (reasoned choice) | Catalog `replacementConfig` is null and Learn schedule lists no suggested replacement for `gpt-4.1`; selected GA `gpt-5.1` as the closest general-purpose Azure OpenAI successor with broader support window. Substitute retirement `2027-05-15` clears the 180-day guard. |

## Detection log

| timestamp (UTC) | phase | action | id | details |
|---|---|---|---|---|
| 2026-07-24T08:29:42Z | Phase 1 (Audit) | Added model from verified code call site and catalog retirement metadata | M1 | `app/extractor.py` uses `AzureOpenAIResponsesClient` with deployment `gpt-4.1-gs`; catalog model `gpt-4.1` version `2025-04-14` retires on `2026-10-14` (within 120 days). |
| 2026-07-24T09:05:59Z | Phase 1 (Audit) | Re-verified model usage from application code and retirement window | M1 | `app/extractor.py` still invokes `AzureOpenAIResponsesClient(..., deployment_name=model or settings.model)` with baseline `gpt-4.1-gs`; catalog still reports `gpt-4.1` `2025-04-14` retirement at `2026-10-14T00:00:00Z` (within 120 days). |
| 2026-07-24T10:41:35Z | Phase 2 (Target & Deploy) | Resolved substitute for retiring model | M1 | Flag recomputed from memory (`gpt-4.1` retires `2026-10-14`, <120 days). Fallback chain evaluation: catalog `replacementConfig` null; Learn schedule replacement column is `—`; selected `gpt-5.1` (GA) by capability/cost proximity. |
| 2026-07-24T10:41:35Z | Phase 2 (Target & Deploy) | Ensured canary deployment exists and recorded endpoint | M1 | Verified/created canary Foundry account and deployment `gpt-5.1` on canary subscription; endpoint `https://msfoundryswctl.cognitiveservices.azure.com/`; substitute retirement `2027-05-15` satisfies ≥180-day supportability guard. |
