# AI Model Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure OpenAI (Azure AI Foundry) | deployment: `gpt-4.1-gs` via `MODEL_NAME`; endpoint: `MODEL_ENDPOINT` base URL | `app/extractor.py:48` (`AzureOpenAIResponsesClient(... deployment_name=model or settings.model)`), `app/run_extraction.py:24-25` | Microsoft Agent Framework `agent_framework.azure.AzureOpenAIResponsesClient` (OpenAI v1 Responses API) | deprecated | 2027-04-14 (within 365-day window from 2026-07-27) |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | gpt-5 | 2025-08-07 | `gpt-5` | `https://msfoundryswctl.cognitiveservices.azure.com/` | yes | canary-deployed | microsoft-learn-suggested-replacement | `replacementConfig` missing in catalog for `gpt-4.1`; selected Learn schedule successor `gpt-5` present as GA in `model-catalog.json` and passing supportability guard (`model.deprecation.inference=2027-02-06T00:00:00Z`, 194 days from `today-utc.txt`). Refactor required: current call uses reasoning-incompatible options (`temperature`, `max_tokens`) and needs GPT-5 reasoning settings (`max_output_tokens`, reasoning config, developer-role alignment). |

## Detection log

| timestamp (UTC) | action | details |
|---|---|---|
| 2026-07-27T11:49:04Z | create | Initialized Model Memory from source-code call-site detection. Resolved deployment `gpt-4.1-gs` to model family `gpt-4.1` and version `2025-04-14`; retirement date from `model-catalog.json` (`model.deprecation.inference=2027-04-14T00:00:00Z`). |
| 2026-07-27T11:57:35Z | phase2-target | Recomputed retirement window using `today-utc.txt=2026-07-27T11:56:25Z` and `retirement-window-days.txt=365`; flagged `M1` (`gpt-4.1`, retirement 2027-04-14) as within window. |
| 2026-07-27T12:01:00Z | phase2-resolve | Resolved substitute for `M1` via fallback chain: `replacementConfig` absent, then Microsoft Learn schedule suggested replacement `gpt-5`; verified as GA and region-available in `model-catalog.json`, with supportability guard satisfied (`deprecation.inference=2027-02-06T00:00:00Z`, >=180 days away). |
| 2026-07-27T12:02:00Z | phase2-canary | Ensured canary account `msfoundryswctl` in `RG_AI` (`swedencentral`) and canary deployment `gpt-5`; endpoint recorded as `https://msfoundryswctl.cognitiveservices.azure.com/`. |
