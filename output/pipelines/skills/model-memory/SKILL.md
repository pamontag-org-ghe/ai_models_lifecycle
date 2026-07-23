---
name: model-memory
description: Define and maintain the repository "Model Memory" — a human-editable .md file that records which AI models and versions the project uses. Used by Phase 1 (Audit) to persist detected models and reconcile updates.
---

# Model Memory skill

## Purpose
Give the pipeline a durable, reviewable record of the AI models a repository uses, so Phase 1 does not have to re-derive everything from scratch on each run and so humans can correct or pin entries.

## Where it lives
`pipelines/memory/ai-models.md` (or `.github/ai-models.md` in a real repo). One file per repository.

## Template rules
The file MUST contain a `## Models in use` table with these columns:

`id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date`

- `id` — stable local key (`M1`, `M2`, …); never reused.
- `status` — one of `GA`, `preview`, `legacy`, `deprecated`, `retired`, or `pinned`.
- `pinned` rows are **never** auto-modified by the pipeline.
- A `## Detection log` table records every automated action (append-only).

## How Phase 1 uses it
1. **If the memory file exists** → load it as the baseline.
2. **Detect current usage**:
   - First read project **documentation** (`README`, `/docs`, ADRs) — if it states the models in use, extract them.
   - Otherwise the **Copilot coding agent** scans **source code** (client constructors, deployment names, config, IaC) to infer models.
3. **Reconcile**:
   - New model/version detected → append a row + detection-log entry.
   - Existing row changed (new version) → update the row, log the change.
   - Conflict with a human `pinned` row → do **not** overwrite; open an issue.
4. **Commit** the updated memory file back to the repo (governed via `safe-outputs`).

## Update triggers
- A new model appears in code/docs.
- A version bump of an in-use model.
- A retirement-date change from the Foundry model catalog.

## Output contract
Phase 1 emits `models_flagged` = list of `{id, model, version, retirement_date}` whose retirement date falls within the configured window (default 120 days). This list seeds Phase 2.
