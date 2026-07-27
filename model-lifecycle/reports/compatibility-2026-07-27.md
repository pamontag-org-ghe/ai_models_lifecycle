# Compatibility report — Phase 3 (2026-07-27)

## Scope and decision source
- **Model Memory file used:** `model-lifecycle/memory/ai-models.md`
- **Flagged model id:** `M1`
- **Current model:** `gpt-4.1-gs` (maps to `gpt-4.1`)
- **Substitute model:** `gpt-5` (`2025-08-07`)
- **Canary deployment / endpoint:** `gpt-5` on `https://msfoundryswctl.cognitiveservices.azure.com/`
- **Authoritative decision (`refactor required`):** **yes**

## Compatibility assessment (current app vs substitute)

| Call site | Current contract | GPT-5 compatibility | Required action |
|---|---|---|---|
| `app/extractor.py` → `extract_document(...).agent.run(..., options=...)` | `temperature=0.0`, `max_tokens=1600`, no explicit reasoning settings, framework-specific client flow | **Not compatible as-is** for GPT-5 reasoning behavior and output-token budgeting in this workload | Replace request contract with GPT-5-compatible call: reasoning controls + larger `max_output_tokens`, strict structured output parsing |
| `app/config.py` default deployment | Default `MODEL_NAME=gpt-4.1-gs` | **Not compatible** with substitute target by default | Set default to substitute deployment in migrated copy |

## Migration implemented in `app_modernized/`

1. Created **`app_modernized/`** as a copy of `app/` (original app untouched).
2. Updated model defaults in `app_modernized/config.py`:
   - `MODEL_NAME` default: `gpt-4.1-gs` → `gpt-5`
3. Refactored `app_modernized/extractor.py` to use Azure OpenAI v1-compatible client flow with Entra auth:
   - `OpenAI(base_url=<endpoint>/openai/v1/, api_key=<AAD token>)`
   - `responses.parse(...)` with `text_format=ShipmentExtraction`
   - GPT-5 reasoning-compatible options:
     - `reasoning={"effort": "minimal"}`
     - `max_output_tokens=5000`
     - `developer` role instruction message
4. Updated `app_modernized/requirements.txt` to a resolvable runtime set for this migration path:
   - `openai>=2.0.0`
   - `azure-identity>=1.17.1`
   - `pydantic>=2`
   - `python-dotenv`
5. Updated `app_modernized/README.md` and `app_modernized/run_extraction.py` examples to match the migrated copy.

## Validation against live canary
- Project stack detected: **Python** (`app/requirements.txt`).
- No dedicated test suite is present for the app; executed **smoke validation** against live canary.
- Smoke command (migrated copy):  
  `MODEL_ENDPOINT=https://msfoundryswctl.cognitiveservices.azure.com/ MODEL_NAME=gpt-5 python -m app_modernized.run_extraction --doc data/documents/DOC-001.md --model gpt-5 --out /tmp/gh-aw/agent/predictions-canary.jsonl`
- Outcome: successful extraction (`DOC-001: ok`) with structured result persisted.

## Residual gaps and resolution
- **Gap:** Original app uses framework-specific invocation pattern and GPT-4.1-oriented options.
  - **Resolution:** Kept original app unchanged; delivered migrated, runnable substitute-compatible copy in `app_modernized/`.
- **Gap:** Existing dependency graph for the framework bundle is not reliably resolvable in this runner.
  - **Resolution:** Adopted direct Azure OpenAI v1 client path in migrated copy while preserving app behavior and output schema.
