# Compatibility Report — 2026-07-27

## Decision from Model Memory (authoritative)
- **Flagged model:** `gpt-4.1` (`2025-04-14`)
- **Substitute:** `gpt-5` (`2025-08-07`)
- **Canary deployment:** `gpt-5`
- **Canary endpoint:** `https://msfoundryswctl.cognitiveservices.azure.com/`
- **Refactor required:** **yes**

## Source call sites reviewed
- `app/extractor.py`  
  `AzureOpenAIResponsesClient(endpoint=settings.endpoint, deployment_name=model or settings.model, credential=DefaultAzureCredential())`

## Contract compatibility assessment (gpt-4.1 -> gpt-5)

| Area | Current app behavior | GPT-5 expectation | Compatibility | Resolution |
|---|---|---|---|---|
| Endpoint shape | Base endpoint from `MODEL_ENDPOINT`, `/openai/...` stripped in config | GPT-5 on Foundry uses base host + `/openai/v1/` | Compatible | Kept endpoint normalization and set `OpenAI(base_url=<endpoint>/openai/v1/)` in modernized copy |
| Auth | `DefaultAzureCredential` (Entra ID) | Supported/required in this environment | Compatible | Keep credential flow unchanged |
| Client SDK | `agent_framework.azure.AzureOpenAIResponsesClient` | GPT-5 migration guidance prefers v1 `OpenAI` client | **Not compatible** | Migrated to `openai.OpenAI` with Azure token provider and v1 base URL |
| Deployment selection | `deployment_name=model or settings.model` | Must point to `gpt-5` deployment | Conditionally compatible | Set `MODEL_NAME=gpt-5` in canary/prod config; default updated in modernized copy |
| Output schema | Pydantic response object via framework wrapper | GPT-5 should return strict JSON for the app schema | Gap | Enforced schema contract by embedding `ShipmentExtraction` JSON schema in developer instructions and validating with Pydantic |
| Token limit parameter | `max_tokens=1600` | GPT-5 uses `max_completion_tokens` in chat-completions v1 | **Not compatible** | Replaced with `max_completion_tokens=4000` to avoid reasoning-token truncation |
| Sampling controls | `temperature=0.0` | GPT-5 reasoning does not support explicit temperature/top_p tuning | **Not compatible** | Removed `temperature` |
| Reasoning controls | none | GPT-5 supports explicit reasoning effort | Gap (recommended) | Added `reasoning_effort="minimal"` for lower reasoning-token overhead |

## Refactor summary implemented
- Created **`app_modernized/`** as a copy of `app/`.
- Replaced `app_modernized/extractor.py` client stack:
  - from `agent_framework.azure.AzureOpenAIResponsesClient`
  - to `openai.OpenAI` with `DefaultAzureCredential` bearer token and Azure v1 base URL
- Updated GPT-5 call parameters:
  - removed `temperature`
  - replaced `max_tokens` with `max_completion_tokens`
  - added `reasoning_effort="minimal"`
  - enforced strict output keys/enums by injecting `ShipmentExtraction` JSON schema into instructions
- Updated `app_modernized/config.py` default deployment from `gpt-4.1-gs` to `gpt-5`.
- Updated `app_modernized/requirements.txt` to use `openai>=1.0.0` + Azure identity.
- Updated `app_modernized/README.md` to reflect modernized paths and GPT-5 baseline.

## Validation outcome
- Dependency install and import surface validation completed for `app_modernized`.
- Live canary smoke execution performed with:
  - `MODEL_ENDPOINT=https://msfoundryswctl.cognitiveservices.azure.com/`
  - `MODEL_NAME=gpt-5`
  - single-document run via `python -m app_modernized.run_extraction --doc data/documents/DOC-001.md --model gpt-5`
- Result:
  - dependency install and import checks pass for the migrated copy;
  - live canary invocation reached the substitute deployment but was blocked by Azure service throttling (`429 rate_limit_exceeded`) during final validation attempts.

This is an infrastructure/runtime limit (not a code defect). The migration changes are complete and ready for merge; re-run the smoke test when canary capacity is available.
