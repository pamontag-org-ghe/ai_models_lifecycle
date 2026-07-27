---
name: model-memory
description: Define and maintain the repository "Model Memory" — a human-editable .md file that records which AI models and versions the project uses. Used by Phase 1 (Audit) to persist detected models and reconcile updates.
---

# Model Memory skill

## Purpose
Give the pipeline a durable, reviewable record of the AI models a repository uses, so Phase 1 does not have to re-derive everything from scratch on each run and so humans can correct or pin entries.

## Where it lives
`model-lifecycle/memory/ai-models.md`. One file per repository.

## Template rules
The file MUST contain a `## Models in use` table with these columns:

`id | model | version | provider | deployment / endpoint | where used | api / sdk | status | retirement date`

- `id` — stable local key (`M1`, `M2`, …); never reused.
- `status` — one of `GA`, `preview`, `legacy`, `deprecated`, `retired`, or `pinned`.
- `pinned` rows are **never** auto-modified by the pipeline.
- A `## Detection log` table records every automated action (append-only).

The file SHOULD ALSO contain a `## Replacements / migration targets` table (populated by
Phase 2 — Target & Deploy):

`id | current model | current version | substitute model | substitute version | canary deployment | canary endpoint | refactor required | status | resolved from | notes`

- `id` — matches the `id` of the current model row in `## Models in use`.
- `status` — one of `planned`, `canary-deployed`, `validated`, `rolled-out`, `retired`, or `pinned`.
- `refactor required` — `yes` or `no`, set by **Phase 2**'s code analysis (does the app need code
  changes to move to the substitute?). **Phase 3 reads this flag** to decide whether to migrate the
  application; put the one-line reason in `notes`.
- `resolved from` — where the substitute was determined (e.g. a Microsoft Learn doc URL / the catalog).
- Pointers (`canary deployment` + `canary endpoint`) are filled once Phase 2 provisions the canary.

Together the three tables form the model **history**: `## Models in use` (current state),
`## Replacements / migration targets` (planned/deployed successors with their pointers), and
`## Detection log` (append-only audit trail of every change).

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

## How Phase 2 uses it
1. Reads the `## Models in use` table and `models_flagged` for models near retirement.
2. Resolves each **substitute** from documentation and writes/updates the matching row in
   `## Replacements / migration targets` (status `planned`), and runs a **code analysis**
   (`aoai-model-migration` skill) to set the **`refactor required`** column (`yes`/`no`) that
   Phase 3 consumes.
3. After provisioning the canary, fills the `canary deployment` + `canary endpoint` pointers and
   sets status `canary-deployed`; appends a detection-log entry.
4. Later phases advance the `status` (`validated` → `rolled-out`), and when the old model is
   retired its `## Models in use` row is set to `retired`.

## Update triggers
- A new model appears in code/docs.
- A version bump of an in-use model.
- A retirement-date change from the Foundry model catalog.

## Output contract
Phase 1 emits `models_flagged` = list of `{id, model, version, retirement_date}` whose retirement date falls within the configured window (**default 120 days**, overridable per-repository via the `MODEL_RETIREMENT_WINDOW_DAYS` GitHub Actions variable). This list seeds Phase 2.
