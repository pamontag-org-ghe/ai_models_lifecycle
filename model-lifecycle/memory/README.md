# Model Memory location

Phase 1 (Audit) writes/updates `ai-models.md` here — the single source of truth for the AI
models the project uses. It is delivered via a pull request (the pipeline never pushes to
`main` directly). Kept **outside** `.github/` so the agent's `create-pull-request` safe-output
is allowed to write it.
