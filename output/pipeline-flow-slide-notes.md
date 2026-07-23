# AI Model Lifecycle — GenAIOps Pipeline (Slide Notes)

> Speaker notes for two diagrams: `ai-model-lifecycle-executive.png` (executive summary) and `ai-model-lifecycle-detailed.png` (all phases + technologies). Platform: **Microsoft + GitHub**.

**The problem.** A Foundry model's lifecycle is continuous, not a single event: `Preview → GA → Legacy → Deprecated → Retired` (retirement is set ~18 months at GA; a retired model returns `410 Gone`). Model change must be treated as a **managed, gated release** — governed from day one, not a fire drill at month 18.

**The idea.** A repeatable, scheduled GenAIOps pipeline that detects models nearing retirement, evaluates the retiring model against its replacement **in parallel** on a Golden Set, and drives a governed, monitored migration. **Every phase is gated**; a gate failure halts the run and opens an issue.

## Executive summary (diagram 1)
`Model nearing retirement` → **Detect & Assess** → **Prepare & Adapt** → **Evaluate** → **Roll out & Cut over** → *zero-surprise migration*. A **governance gate** sits between every phase. Powered by GitHub Enterprise (Agentic Workflows, Copilot coding agent, Actions) and Azure (AI Foundry, Foundry Models/Azure OpenAI, API Management, Monitor/App Insights, Entra ID).

## Detailed flow (diagram 2) — three lanes

**GitHub Enterprise (orchestration).** A **GitHub Agentic Workflow (`gh-aw`)** compiled to a hardened `.lock.yml` runs on **GitHub Actions** on a `cron` schedule, authenticating to Azure via **federated OIDC** (no secrets). The **Copilot coding agent** powers **Phases 1–3** (deep code + documentation analysis). A repo-resident **Model Memory (.md)** — governed by a dedicated skill/template, human-editable, auto-updated — records the models in use. The **Golden Set + KPI config** and all **reports/PRs** live in the repo.

**Seven gated phases.**
1. **Audit** — detect models from **docs first, source code as fallback**; read/refresh Model Memory; flag models inside the retirement window. *(coding agent)*
2. **Target** — resolve the replacement and its contract via a **provider-catalog skill**. **Gate 2 = hard STOP** if the target model is not yet released (too new). *(coding agent)*
3. **Compatibility** — check the code against the new contract; if incompatible, the coding agent **refactors on a branch**, generates a **compatibility report**, and opens a **PR**. *(coding agent)*
4. **Golden set** — require a Golden Set **and** KPI config for regression testing. **Gate 4 = hard STOP** if missing.
5. **Evaluate** — run **current vs candidate in parallel** on the Golden Set; commit a Markdown **evaluation report**. Gate 5 fails on regression beyond tolerance.
6. **Rollout** — **shadow → pilot → gradual** with configurable traffic % and duration, via API Management, monitored in Azure.
7. **Cutover** — switch 100% on a scheduled date/time, verify, then **retire the old model** (with instant rollback).

**Azure AI Foundry (evaluation & serving).** The **Foundry Model Catalog** supplies retirement dates (Stage 1). The **Evaluation Harness** is deliberately **pluggable** — *Azure AI Foundry Evaluation SDK, Promptflow, DeepEval, Ragas, OpenAI Evals, LangSmith* — scoring quality, RAG groundedness, agent tool-use, safety, latency and token-cost, old vs new. **Azure API Management** is the single AI gateway that mirrors/splits traffic for shadow, pilot and gradual rollout.

**Monitoring & Security.** **Application Insights** (latency, TTFT, tokens, tracing) and **Azure Monitor/Workbooks** feed the reports; **Microsoft Entra ID** provides federated OIDC; **Azure Key Vault** holds endpoint keys.

**Outcome:** model retirement becomes a controlled, gated, evidence-based, low-risk release.
