---
name: provider-catalog
description: Fetch available models, versions and their characteristics (parameters, prompt format, SDK/client, endpoint, quotas) from AI model providers, and decide whether an API refactor is required to adopt a target model. Used by Phase 2 (Target model).
---

# Provider Catalog skill

## Purpose
Resolve a concrete **target (replacement) model** for a retiring model, and gather the technical facts needed to judge whether adopting it requires source-code changes.

## Inputs
- `models_flagged` from Phase 1 (the retiring models).
- Optional policy: `prefer = microsoft_recommended | latest`.
  - `microsoft_recommended` → the provider's designated successor (widest support overlap, lowest risk).
  - `latest` → newest released model in the same family (tighter window, higher risk).

## What it collects (per candidate)
| field | example |
|-------|---------|
| model id / version | `gpt-4.1` / `2025-04-14` |
| status & dates | GA; retirement `2027-xx-xx` |
| endpoint / api surface | `/openai/deployments/{d}/chat/completions?api-version=…` |
| sdk / client | `azure-openai` chat vs `responses` API |
| parameters | context window, max output, tool-calling schema, temperature support |
| prompt format | system-prompt handling, message roles, structured-output mode |
| quota | TPM / RPM defaults, region availability |

## Sources (Microsoft-first)
- **Foundry model catalog** (retirement schedule, GA/preview status, regions).
- Azure OpenAI / Foundry Models API-version notes.
- The catalog query runs from the pipeline with the run's OIDC identity (read-only).

## Hard STOP (Gate 2)
If **no released target model exists** for a flagged model (e.g. the intended successor is announced but not GA / not in your region), the skill returns `target_available: false`. Phase 2's gate then **stops** the pipeline and opens an issue — the model is "too new".

## Output contract
`target = { model, version, endpoint, sdk, api_version, params, prompt_notes, refactor_required: bool }`.
`refactor_required` is `true` when the endpoint, API version, client SDK, parameter schema, or prompt contract differs from the current model — this signals Phase 3 to produce a refactor branch + PR.
