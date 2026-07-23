# AI Models Memory

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|---|---|---|---|---|---|---|---|---|
| M1 | gpt-4.1-gs | deployment version not explicit in source | Microsoft (Azure AI Foundry / Azure OpenAI) | Deployment: `gpt-4.1-gs` via `MODEL_NAME`; endpoint base from `MODEL_ENDPOINT` | `app/extractor.py` (`AzureOpenAIResponsesClient(..., deployment_name=model or settings.model, ...)`), resolved from `app/config.py` (`MODEL_NAME` default `gpt-4.1-gs`) | `agent_framework.azure.AzureOpenAIResponsesClient` (OpenAI v1 Responses API) | GA | unknown (Azure model catalog query unavailable in this run) |

## Detection log

| timestamp (UTC) | action | details |
|---|---|---|
| 2026-07-23T15:21:10Z | append | Added M1 after confirming actual runtime call site in `app/extractor.py` plus model resolution in `app/config.py`. |
| 2026-07-23T15:21:10Z | catalog-check-failed | Could not query retirement date from Azure Foundry catalog because Azure CLI authentication was unavailable in this run. |
