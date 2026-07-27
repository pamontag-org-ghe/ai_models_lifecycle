# AI Model Memory

Last audit (UTC): 2026-07-27T09:25:21Z  
Retirement window (days): 365

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure AI Foundry | deployment `gpt-4.1-gs` / `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(... deployment_name=model or settings.model ...)`) | OpenAI v1 Responses API via `agent_framework.azure.AzureOpenAIResponsesClient` | GA | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | gpt-5 | 2025-08-07 | `gpt-5` | `https://msfoundryswctl.cognitiveservices.azure.com/` | yes | canary-deployed | ms-learn-schedule | `replacementConfig` is null; selected GA `gpt-5` from retirement schedule suggestion. Supportability guard passed (`2027-02-06`, >180 days from 2026-07-27). Refactor required because call options use `temperature` + `max_tokens`, incompatible with GPT-5 reasoning API expectations. |

## Detection log

| utc timestamp | phase | action | details |
|---|---|---|---|
| 2026-07-27T09:17:33Z | phase-1-audit | added model row | Detected active code call site in `app/extractor.py` using deployment `gpt-4.1-gs`; mapped deployment to catalog model `gpt-4.1` (version `2025-04-14`, retirement `2027-04-14`, within 365-day window). |
| 2026-07-27T09:25:21Z | phase-2-target-deploy | resolved substitute | Recomputed flagged set from memory + `today-utc.txt`/`retirement-window-days.txt`: `gpt-4.1` is within 365-day window. `replacementConfig` missing in regional catalog; selected `gpt-5` from Microsoft Learn retirement schedule suggested replacement. |
| 2026-07-27T09:25:21Z | phase-2-target-deploy | migration delta assessed | Code analysis of `app/extractor.py` indicates GPT-5 migration requires refactor: replace `max_tokens` with reasoning-compatible output token parameter and remove explicit `temperature` for reasoning models; keep v1 Responses client path. |
| 2026-07-27T09:25:21Z | phase-2-target-deploy | canary deployed | Verified canary Foundry account `msfoundryswctl` in `RG_AI` (`swedencentral`) and ensured deployment `gpt-5` exists; recorded endpoint `https://msfoundryswctl.cognitiveservices.azure.com/`. |
