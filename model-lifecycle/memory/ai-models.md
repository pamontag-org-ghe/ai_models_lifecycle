# AI Model Memory

Last audit: 2026-07-27T13:31:25Z  
Retirement window (days): 365

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1-gs (maps to gpt-4.1) | 2025-04-14 | Azure AI Foundry | deployment: `gpt-4.1-gs`; endpoint from `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model)`), default deployment in `app/config.py` | Microsoft Agent Framework `agent_framework.azure.AzureOpenAIResponsesClient` (OpenAI v1 Responses API) | deprecated | 2027-04-14 |

## Replacements / migration targets

| id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1-gs (maps to gpt-4.1) | 2025-04-14 | gpt-5 | 2025-08-07 | `gpt-5` | `https://msfoundryswctl.cognitiveservices.azure.com/` | yes | canary-deployed | learn-suggested-replacement | `app/extractor.py` uses gpt-4.1-style options (`temperature`, `max_tokens`) that must be adapted for GPT-5 reasoning (`reasoning` settings + `max_output_tokens`). |

## Detection log

| timestamp (UTC) | action | id | details |
|---|---|---|---|
| 2026-07-27T13:24:04Z | appended | M1 | Detected real code call site in `app/extractor.py` (`deployment_name=model or settings.model`) and resolved retirement from `model-catalog.json` (`model.name=gpt-4.1`, `model.version=2025-04-14`, `model.deprecation.inference=2027-04-14T00:00:00Z`). |
| 2026-07-27T13:31:25Z | replacement-planned | M1 | Recomputed flagged set from memory (`retirement-window-days=365`, `today=2026-07-27`): M1 is within window (2027-04-14). `replacementConfig` was null, so fallback resolved via Microsoft Learn suggested replacement to `gpt-5`; validated deployable GA in `model-catalog.json` and supportability guard passed (`gpt-5` inference retirement `2027-02-06`, >180 days). |
| 2026-07-27T13:31:25Z | canary-deployed | M1 | Ensured canary account/deployment idempotently in subscription `$AZURE_CANARY_SUBSCRIPTION_ID`: deployment `gpt-5` exists on `$CANARY_FOUNDRY_ACCOUNT` (`$CANARY_RG`, `$AZURE_REGION`), endpoint `https://msfoundryswctl.cognitiveservices.azure.com/`. |
