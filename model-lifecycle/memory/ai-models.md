# AI Model Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | Azure OpenAI (Azure AI Foundry) | deployment: `gpt-4.1-gs` (from `MODEL_NAME`), endpoint: `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model, ...)`) + `app/config.py` default `MODEL_NAME=gpt-4.1-gs` | Microsoft Agent Framework `agent_framework.azure.AzureOpenAIResponsesClient` (OpenAI v1 Responses API) | deprecated | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1 | 2025-04-14 | gpt-5 | 2025-08-07 | gpt-5 | https://msfoundryswctl.cognitiveservices.azure.com/ | yes | canary-deployed | Microsoft Learn retirement schedule (fallback #2) | Refactor required: current call options use `temperature` + `max_tokens`; `gpt-5` reasoning path requires removing temperature and switching to reasoning-compatible token/role settings. |

## Detection log

| timestamp (UTC) | action | id | details | source |
|---|---|---|---|---|
| 2026-07-27T12:55:08Z | update | M1 | Phase 2 target resolved to `gpt-5` (GA in regional catalog; supportability check passed with retirement `2027-02-06`, >=180 days from `today-utc`), canary deployment `gpt-5` ensured on `msfoundryswctl` with endpoint `https://msfoundryswctl.cognitiveservices.azure.com/`; refactor marked required for reasoning-model API deltas. | `model-catalog.json`, Microsoft Learn retirement schedule, `app/extractor.py`, Azure CLI |
| 2026-07-27T12:36:06Z | add | M1 | Detected runtime model invocation in application code (`deployment_name=model or settings.model`) with deployment default `gpt-4.1-gs`; resolved catalog model `gpt-4.1` version `2025-04-14`, retirement `2027-04-14T00:00:00Z`, flagged within retirement window (`365` days from `today-utc`). | `app/extractor.py`, `app/config.py`, `model-catalog.json`, `today-utc.txt`, `retirement-window-days.txt` |
