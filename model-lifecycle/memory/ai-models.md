# AI Model Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure OpenAI (Azure AI Foundry) | deployment: `gpt-4.1-gs`; endpoint from `MODEL_ENDPOINT` | `app/config.py` (`MODEL_NAME` default), `app/extractor.py` (`AzureOpenAIResponsesClient(... deployment_name=...)`), `app/run_extraction.py` (`build_agent(..., model=...)`) | OpenAI v1 Responses API via `agent_framework.azure.AzureOpenAIResponsesClient` | GA | 2027-04-14T00:00:00Z |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | gpt-5.6-luna | 2026-07-09 | `gpt-5.6-luna` | `https://msfoundryswctl.cognitiveservices.azure.com/` | yes | canary-deployed | researched | substitute: gpt-5.6-luna 2026-07-09 (publisher same: Azure OpenAI). resolved from: researched (replacementConfig null; sibling signal observed: gpt-4o -> gpt-5.1). supportability: retires 2027-07-09 (344 days out; clears 180-day guard). cost (Azure retail API, Sweden Central Global): gpt-4.1 $2 in / $8 out per 1M vs gpt-5.6-luna ShortCo $1 in / $6 out per 1M, about 44% lower at app token mix (8k input / 600 output). speed: selected ShortCo tier; no material slowdown expected for the current extraction workload. capability: responses and chatCompletion parity retained for the existing structured-output Responses flow. api surface: same Azure OpenAI Responses family; refactor required for reasoning-model parameters (`temperature` removal, `max_tokens` migration, explicit reasoning setting). rejected: gpt-5.1 (shorter support window, 289 days), gpt-5.5 (higher blended cost and latency risk), gpt-chat-latest (Preview and below 180-day supportability). canary capacity: 100 (=100000 TPM). |

## Detection log

| timestamp (UTC) | phase | action | details |
|---|---|---|---|
| 2026-07-29T09:39:37Z | phase-1-audit | initialize | Created Model Memory from application call-site audit. Detected `gpt-4.1-gs` deployment in runtime SDK calls and resolved backing model `gpt-4.1` version `2025-04-14` from `model-catalog.json` with retirement date `2027-04-14T00:00:00Z` (flagged: within 365-day window, 258 days remaining). |
| 2026-07-29T10:01:28Z | phase-2-target-deploy | replacement+canary | Recomputed flagged set from memory with `today-utc.txt` and `retirement-window-days.txt`: `gpt-4.1` remains in-scope (258 days to retirement within 365-day window). Resolved substitute to `gpt-5.6-luna` (same publisher, supportability 344 days). Canary account `msfoundryswctl` confirmed in `RG_AI`; deployment `gpt-5.6-luna` confirmed and resized to capacity 100 (100000 TPM). Recorded `refactor required = yes` from call-site/API delta (`temperature` + `max_tokens` usage vs reasoning-model contract). |
