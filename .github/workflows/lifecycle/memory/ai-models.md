<!--
Model Memory — human-editable, auto-maintained by Phase 1 (Audit).
This is the single source of truth for which AI models the project uses.
Edit it freely; the pipeline will reconcile and append, never silently overwrite
a human-authored row (it adds a note and opens an issue on conflict).
See ../skills/model-memory/SKILL.md for the template rules.
-->
# AI Model Memory

- **Repository:** `pamontag-org-ghe/ai_models_lifecycle`
- **Last reconciled:** `2026-07-23` (by Phase 1)
- **Source of detection:** documentation → source code fallback

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|----|-------|---------|----------|-----------------------|------------|-----------|--------|-----------------|
| M1 | gpt-4.1 | gpt-4.1-gs | Azure OpenAI (Foundry) | `gpt-4.1-gs` @ `ASSISTANT_MODEL_ENDPOINT` (v1 Responses API) | `app/extractor.py` | agent-framework · AzureOpenAIResponsesClient | GA | 2026-12-01 |

## Migration candidate

| from | to | reason | contract change |
|------|----|--------|-----------------|
| gpt-4.1-gs | gpt-5.1 (`RESPONSE_MODEL_NAME`) | 4.1 nearing retirement | reasoning model: drop `temperature`, `max_tokens`→`max_output_tokens`, add `reasoning.effort` |

## Detection log

| date | action | detail |
|------|--------|--------|
| 2026-07-23 | detected | M1 (`gpt-4.1-gs`) found in `app/extractor.py` via `AzureOpenAIResponsesClient(deployment_name=...)` |
| 2026-07-23 | flagged | M1 replacement `gpt-5.1` resolved from `.env` `RESPONSE_MODEL_NAME` → candidate migration |

## Notes / overrides
- Add manual overrides here. Rows marked `status: pinned` are never auto-changed.
