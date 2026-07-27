# Compatibility report — 2026-07-27

## Decision from Model Memory
- **Flagged model:** `gpt-4.1` (`2025-04-14`)  
- **Substitute:** `gpt-5` (`2025-08-07`)  
- **Canary:** deployment `gpt-5` at `https://msfoundryswctl.cognitiveservices.azure.com/`  
- **Refactor required:** **yes** (authoritative flag in Model Memory)

## Source call sites reviewed
1. `app/config.py` (`MODEL_NAME` default `gpt-4.1-gs`)
2. `app/extractor.py` (`AzureOpenAIResponsesClient`, options with `temperature` + `max_tokens`)

## Compatibility analysis (gpt-4.1 -> gpt-5)
| Area | Current state | gpt-5 requirement | Result |
| --- | --- | --- | --- |
| Endpoint/API surface | Azure endpoint + OpenAI-compatible usage | v1 API (`/openai/v1/`) with reasoning-capable params | **Compatible after refactor** |
| Model/deployment default | `gpt-4.1-gs` | `gpt-5` canary deployment | **Changed in migrated copy** |
| Output token parameter | `max_tokens` | `max_completion_tokens` (Chat Completions) | **Changed in migrated copy** |
| Sampling controls | `temperature=0.0` | reasoning models do not support `temperature/top_p` | **Removed in migrated copy** |
| Prompt role | implicit system-style agent instructions | reasoning models require developer-role semantics | **Changed in migrated copy** (`developer` role message) |
| Structured output | Pydantic schema (`ShipmentExtraction`) | schema-constrained structured output supported | **Compatible** |
| SDK/client | `agent_framework.azure.AzureOpenAIResponsesClient` | OpenAI v1 client is recommended for gpt-5 | **Changed in migrated copy** to `openai.OpenAI` |

## Implemented migration in `app_modernized/`
1. Created `app_modernized/` as a copy of `app/`.
2. Updated `app_modernized/config.py` default model to `gpt-5`.
3. Replaced the extractor runtime with Azure OpenAI v1 client flow:
   - token provider via `DefaultAzureCredential` + `get_bearer_token_provider`
   - OpenAI client with `base_url=<endpoint>/openai/v1/`
   - `beta.chat.completions.parse(...)` with `response_format=ShipmentExtraction`
   - GPT-5-safe parameters: `max_completion_tokens`, `reasoning_effort="minimal"`, no `temperature`.
4. Updated dependency set in `app_modernized/requirements.txt` to use `openai` instead of `agent-framework`.

## Validation outcome against canary
- **Dependency validation:** passed for the migrated copy (`openai`, `azure-identity`, `python-dotenv`, `pydantic` installed successfully in isolated venv).
- **Live canary smoke run:** blocked by infrastructure credential expiry (`AADSTS700024` from `AzureCliCredential`, OIDC assertion out of valid time range).  
- **Interpretation:** migration code is internally consistent with the substitute model contract; live canary execution could not complete due to short-lived identity assertion, not a code defect.

## Gap resolution summary
- **API/parameter incompatibilities:** resolved in `app_modernized/extractor.py`.
- **Deployment mismatch:** resolved by defaulting the migrated app to `gpt-5` and supporting `MODEL_NAME` override.
- **Operational blocker for live run:** rerun Phase 3 with fresh Azure OIDC session (or re-dispatch workflow) so `DefaultAzureCredential` can obtain a valid token during smoke execution.
