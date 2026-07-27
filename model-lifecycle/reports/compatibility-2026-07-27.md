# Compatibility Report — Phase 3 (2026-07-27)

## Decision from Model Memory

- **Flagged model:** `gpt-4.1` (`M1`)
- **Substitute target:** `gpt-5` (`2025-08-07`)
- **Canary deployment:** `gpt-5`
- **Canary endpoint:** `https://msfoundryswctl.cognitiveservices.azure.com/`
- **Refactor required:** **yes** (authoritative value from `model-lifecycle/memory/ai-models.md`)

## Substitute contract and impact

| Contract area | Current app (`app/`) | Required by substitute | Compatibility result | Resolution in migrated copy |
|---|---|---|---|---|
| Endpoint/API surface | Foundry endpoint base URL + Responses flow | Azure OpenAI **v1** path (`/openai/v1/`) and GPT-5 deployment routing | Partial | `app_modernized/extractor.py` now uses `OpenAI(base_url=<endpoint>/openai/v1/)` and deployment `gpt-5`. |
| Client/SDK | `agent_framework.azure.AzureOpenAIResponsesClient` | GPT-5-compatible v1 client behavior | Not compatible in this runtime | Migrated to `openai.OpenAI` + `responses.parse` with Entra ID token provider. |
| Prompt role schema | Implicit framework instructions | Reasoning models should use **developer** role | Not explicit | Request now sends `{"role":"developer", ...}` + user message explicitly. |
| Token parameter | `max_tokens` | Reasoning-compatible output token limit | Not compatible | Replaced with `max_output_tokens`. |
| Sampling params | `temperature=0.0` | GPT-5 reasoning path should avoid unsupported sampling fields | Not compatible | Removed temperature/top-p controls from migrated calls. |
| Reasoning config | None | Explicit effort control for GPT-5 | Gap | Added `reasoning={"effort":"minimal"}`. |
| Structured output | Framework `response_format=ShipmentExtraction` | Deterministic typed output across v1 Responses | Partial | Migrated to `responses.parse(..., text_format=ShipmentExtraction)` to keep strict typed extraction. |
| Tool/function calling format | Not used | No change required | Compatible | No tool-call migration needed for current extraction flow. |

## Call-site analysis

1. `app/extractor.py:46-61` had GPT-4.1-specific invocation options and framework client assumptions; this is the primary incompatible surface.
2. `app/run_extraction.py:24-25` model selection flow is already portable (`args.model or settings.model`) and remains compatible after migrating defaults in the copied app.

## Migrated copy produced

- Created **`app_modernized/`** from `app/` (original app unchanged).
- Updated the migrated implementation to run against the canary substitute deployment:
  - `app_modernized/extractor.py`
  - `app_modernized/config.py`
  - `app_modernized/requirements.txt`
  - `app_modernized/run_extraction.py`
  - `app_modernized/README.md`
  - `app_modernized/__init__.py`

## Canary verification result

- Smoke run executed against live canary:
  - `MODEL_ENDPOINT=https://msfoundryswctl.cognitiveservices.azure.com/`
  - `MODEL_NAME=gpt-5`
  - Command: `python -m app_modernized.run_extraction --doc data/documents/DOC-001.md`
  - Result: successful structured extraction (`DOC-001: ok`).

## Conclusion

The original `app/` is **not directly compatible** with the substitute without refactor.  
The migrated `app_modernized/` is **compatible** with `gpt-5` on the canary endpoint and preserves typed extraction behavior.
