# Compatibility report — 2026-07-27

## Decision from Model Memory

- **Flagged model id:** M1
- **Current model:** `gpt-4.1` (`gpt-4.1-gs` deployment in app config)
- **Substitute:** `gpt-5` (version `2025-08-07`)
- **Canary deployment:** `gpt-5`
- **Canary endpoint:** `https://msfoundryswctl.cognitiveservices.azure.com/`
- **Authoritative refactor decision:** **yes**

## Substitute contract and compatibility assessment

| Area | Current app behavior (`app/`) | `gpt-5` contract | Compatibility | Resolution |
|---|---|---|---|---|
| Endpoint/client | Uses `agent_framework.azure.AzureOpenAIResponsesClient` with base endpoint + deployment name | Same SDK path is valid for Azure OpenAI Responses API | Compatible | Keep client class; point env to canary endpoint/deployment |
| API surface | Responses API through MAF agent `.run(..., options=...)` | Responses API supported | Compatible | Keep `response_format` structured output flow |
| Token limit parameter | Uses `max_tokens` | Reasoning path requires reasoning-compatible output token parameter | **Not compatible** | Migrate to `max_output_tokens` |
| Sampling parameter | Uses `temperature=0.0` | Reasoning models reject `temperature` | **Not compatible** | Remove `temperature` |
| Reasoning controls | No reasoning setting | Reasoning model expects explicit/intentional reasoning profile | Gap | Add `reasoning: {"effort": "minimal"}` |
| Prompt schema / roles | Instructions passed to MAF `create_agent(...)`; no explicit chat-role array in app code | Reasoning families use `developer` role semantics | Compatible via framework abstraction | No app-level role rewrite needed at this call site |
| Structured output | `response_format=ShipmentExtraction` (Pydantic schema) | Structured output remains supported | Compatible | Keep as-is |

## Per call-site migration impact

1. `app/extractor.py`
   - Replace `options={"response_format": ..., "temperature": 0.0, "max_tokens": 1600}`
   - With `options={"response_format": ..., "max_output_tokens": 1600, "reasoning": {"effort": "minimal"}}`
2. `app/config.py`
   - Default deployment updated from `gpt-4.1-gs` to `gpt-5` in the migrated copy.

## Delivered migration artifact

- Created **`app_modernized/`** (copy of `app/`) and applied the compatibility changes above.
- Updated `app_modernized/README.md` and `app_modernized/run_extraction.py` usage text to reflect the migrated target.

## Validation status against canary

- Live canary execution was attempted with:
  - `MODEL_ENDPOINT=https://msfoundryswctl.cognitiveservices.azure.com/`
  - `MODEL_NAME=gpt-5`
- Runner limitation encountered while preparing/validating runtime dependencies:
  - `pip install -r app_modernized/requirements.txt` failed with resolver conflict around `agent-framework-core`.
- Canary credential limitation encountered:
  - `az account get-access-token --resource https://cognitiveservices.azure.com/.default` failed with `AADSTS500011` (resource principal not found for the current tenant context).

Given these environment/credential constraints, compatibility verification was completed through code-level migration and syntax checks on the migrated copy, with live canary run deferred to an environment with valid tenant/resource access.
