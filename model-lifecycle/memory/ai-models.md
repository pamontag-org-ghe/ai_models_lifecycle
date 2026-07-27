# AI Model Memory

Last updated (UTC): 2026-07-27T15:06:35Z
Retirement window (days): 365

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | gpt-4.1 | 2025-04-14 | Azure AI Foundry (Azure OpenAI) | deployment `gpt-4.1-gs` on endpoint from `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model, ...)`) with default deployment from `app/config.py` (`MODEL_NAME`, default `gpt-4.1-gs`) | OpenAI v1 Responses API via `agent_framework.azure.AzureOpenAIResponsesClient` | deprecated | 2027-04-14 (flagged: yes, within 365 days) |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | gpt-4.1 | 2025-04-14 | gpt-5 | 2025-08-07 | gpt-5 | https://msfoundryswctl.cognitiveservices.azure.com/ | yes | canary-deployed | microsoft_learn_schedule | `replacementConfig` was null; used Learn suggested replacement `gpt-5`, present as GA in regional catalog; supportability check passed (`2027-02-06` > 180 days). Refactor required: code uses `temperature` + `max_tokens` in `app/extractor.py`, incompatible with GPT-5 reasoning defaults/params. |

## Detection log

| timestamp (UTC) | action | id | details | source |
| --- | --- | --- | --- | --- |
| 2026-07-27T14:56:27Z | added | M1 | Added model from application call site; mapped deployment `gpt-4.1-gs` to catalog model `gpt-4.1` version `2025-04-14`; retirement `2027-04-14`; flagged within 365-day window. | `app/extractor.py`, `app/config.py`, `model-catalog.json` |
| 2026-07-27T15:06:35Z | updated | M1 | Recomputed flagged set from memory + window (`2027-04-14` within 365 days from `2026-07-27`). Resolved substitute via fallback chain: `replacementConfig=null` then Learn schedule suggestion `gpt-5`; validated in regional catalog as GA and supportable (`deprecation.inference=2027-02-06` ≥ 180 days). Canary account/deployment ensured (`msfoundryswctl` / `gpt-5`) and endpoint recorded. Marked `refactor required=yes` after API-delta analysis (`temperature` and `max_tokens` usage in `app/extractor.py`). | `model-catalog.json`, Learn retirements schedule, `app/extractor.py`, Azure CLI |
