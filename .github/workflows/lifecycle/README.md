# AI Model Lifecycle — GitHub Agentic Workflows

The **generic**, reusable GenAIOps model-lifecycle pipeline: 7 gated phases orchestrated by
**GitHub Agentic Workflows (`gh-aw`)** on **GitHub Actions**. Every phase is **gated** and
phases **1–3** use the **GitHub Copilot coding agent** to analyse source code and docs.

> The pipeline does **not** know how any application is built — it only knows **where** to
> find things by convention: the app source tree (scanned), the Model Memory file, the
> golden set (`eval/golden_dataset.jsonl`), the KPI/rollout/cutover configs under
> `lifecycle/config/`, and a pluggable evaluation harness. Only Microsoft + GitHub services
> are used for the platform.

## Layout

```
.github/workflows/
  ai-model-lifecycle.md        # orchestrator: scheduled entry point, runs phases 1→7 with gates
  phase-1-audit.md             # detect models in docs/code, maintain Model Memory
  phase-2-target.md            # resolve replacement + deploy canary (STOP if not released)
  phase-3-compatibility.md     # compat check + refactor branch + PR (coding agent)
  phase-4-golden-set.md        # require/build Golden Set + KPI (STOP if missing)
  phase-5-evaluate.md          # parallel old vs new → dataset → evaluate → commit .md report
  phase-6-rollout.md           # shadow / pilot / gradual
  phase-7-cutover.md           # switch 100%, retire old model
  lifecycle/                   # supporting assets (NOT compiled as workflows)
    config/
      kpi.yml                  # KPI thresholds, GPT-5.x judge & KPI services (gate 5)
      rollout.yml              # rollout stages (%/duration) (phase 6)
      cutover.yml              # cutover schedule & rollback (phase 7)
    skills/
      model-memory/SKILL.md    # how to define & maintain Model Memory
      provider-catalog/SKILL.md # how to fetch provider model catalogs
.github/skills/                  # Copilot skills auto-discovered by the phase agents
  aoai-model-lifecycle/          # retirement timelines & lifecycle  → Phase 1, Phase 2
  aoai-model-migration/          # code-level API migration           → Phase 2 (analysis), Phase 3
  aoai-migration-evaluation/     # A/B eval, LLM-judge, regression     → Phase 5
  aoai-migration-plan/           # phased rollout / gates / rollback   → Phase 6
model-lifecycle/memory/         # Model Memory (written by Phase 1 via PR; outside .github/)
  ai-models.md                   # Model Memory (template, human-editable)
```

> **Skill discovery:** the Copilot coding agent auto-discovers skills under **`.github/skills/`**
> (invocable via `skill(<name>)`). The two pipeline-internal skills `model-memory` and
> `provider-catalog` live under `lifecycle/skills/` and are referenced by name in the phase prompts.

## Gating model

Each phase ends with a **gate**. A gate emits `pass` or `fail`:

- `pass` → the orchestrator advances to the next phase.
- `fail` → the run **stops**, an issue is opened via `safe-outputs`, and no further phase runs.

Hard STOP gates: **Gate 2** (target model not yet released) and **Gate 4** (no Golden Set / KPI config) halt the pipeline by design.

## KPI measurement services (Phase 5)

During parallel evaluation each KPI is measured with a dedicated Microsoft service, with the **LLM judge on GPT-5.x**:

| KPI | Measurement | Azure service |
|-----|-------------|---------------|
| Latency & Throughput | custom telemetry metrics | Azure Monitor |
| Load & Capacity | load testing, concurrency simulations | Azure Load Testing |
| Output Quality | automated evaluation frameworks (LLM-judge GPT-5.x) | Azure AI Foundry Evaluations |
| Cost per Token | financial analysis | Azure Cost Management |

## Prerequisites

1. `gh` CLI + `gh aw` extension: `gh extension install github/gh-aw`
2. Azure federated identity (OIDC) — set repo **variables** `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_FOUNDRY_ENDPOINT`. For the canary in a separate subscription also set `AZURE_CANARY_SUBSCRIPTION_ID`.
3. Compile any workflow before it runs on Actions:
   ```bash
   gh aw compile .github/workflows/ai-model-lifecycle.md
   git add .github/workflows/*.lock.yml && git commit -m "compile workflows"
   ```
4. Run a phase locally / on demand:
   ```bash
   gh workflow run "phase-1-audit"
   ```
