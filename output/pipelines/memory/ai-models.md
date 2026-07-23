<!--
Model Memory — human-editable, auto-maintained by Phase 1 (Audit).
This is the single source of truth for which AI models the project uses.
Edit it freely; the pipeline will reconcile and append, never silently overwrite
a human-authored row (it adds a note and opens an issue on conflict).
See ../skills/model-memory/SKILL.md for the template rules.
-->
# AI Model Memory

- **Repository:** `ORG/REPO`
- **Last reconciled:** `2026-07-22` (by Phase 1)
- **Source of detection:** documentation → source code fallback

## Models in use

| id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date |
|----|-------|---------|----------|-----------------------|------------|-----------|--------|-----------------|
| M1 | gpt-4o | 2024-11-20 | Azure OpenAI | `chat-prod` @ `AZURE_FOUNDRY_ENDPOINT` | `src/chat/*.py` | azure-openai (chat.completions) | GA | 2026-11-15 |
| M2 | text-embedding-3-large | 1 | Azure OpenAI | `emb-prod` | `src/rag/index.py` | azure-openai (embeddings) | GA | n/a |

## Detection log

| date | action | detail |
|------|--------|--------|
| 2026-07-22 | detected | M1 found in `src/chat/client.py` (deployment `chat-prod`) |
| 2026-07-22 | flagged | M1 retirement 2026-11-15 within 120-day window → candidate migration |

## Notes / overrides
- Add manual overrides here. Rows marked `status: pinned` are never auto-changed.
