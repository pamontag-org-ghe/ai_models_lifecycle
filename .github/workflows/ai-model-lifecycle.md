---
# 00 — Orchestrator: scheduled entry point that runs the 7 gated phases in order.
on:
  schedule:
    - cron: "0 6 * * 1"      # every Monday 06:00 UTC — regular validation
  workflow_dispatch:
    inputs:
      prefer:
        description: "Target selection policy"
        type: choice
        options: [microsoft_recommended, latest]
        default: microsoft_recommended
permissions:
  contents: read
  id-token: write             # OIDC federation to Azure
  copilot-requests: write     # keyless auth for the Copilot engine (no PAT needed)
engine:
  id: copilot
  model: any
steps:
  - name: Azure login (OIDC → DefaultAzureCredential / az CLI)
    uses: azure/login@v2
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
network:
  allowed:
    - defaults
    - login.microsoftonline.com
    - login.microsoft.com
    - management.azure.com
    - msfoundryswctl.services.ai.azure.com
safe-outputs:
  create-issue:
  add-comment:
tools:
  bash: [":*"]
  github:
    allowed: [get_file_contents, list_commits]
---

# AI Model Lifecycle — Orchestrator

You coordinate the model-lifecycle pipeline. Run the phases **in order** and honour every gate.

## Rules
1. Execute phases sequentially: **1 → 2 → 3 → 4 → 5 → 6 → 7**.
2. After each phase, read its **gate** result (`pass` / `fail`).
3. On **`fail`** (including the hard STOP gates 2 and 4): **stop immediately**, open an issue titled `Model lifecycle halted at Phase <n>: <reason>`, and do not run further phases.
4. On **`pass`**, continue to the next phase.
5. Phases **1–3** must use the **Copilot coding agent** to analyse project documentation and source code.
6. Always leave an audit trail: add a comment summarising each phase's outcome.

## Steps
- **Phase 1 – Audit:** run `.github/workflows/phase-1-audit.md` logic; produce/refresh `.github/workflows/lifecycle/memory/ai-models.md`; emit `models_flagged`. Gate 1: at least one model resolved.
- **Phase 2 – Target & Deploy:** resolve replacement via the `provider-catalog` skill and **deploy the target as a canary** (prefer a separate Azure subscription for fresh regional quota). Gate 2 (**STOP**): `target_available` must be true.
- **Phase 3 – Compatibility:** analyse code; if `refactor_required`, open a branch + PR with the refactor and a compatibility report. Gate 3: compat report generated and PR opened (or "no change needed").
- **Phase 4 – Golden set:** verify (or **build** — synthetic + production traces, or via the Copilot agent) `eval/golden_dataset.jsonl` + `config/kpi.yml`. Gate 4 (**STOP**): both present.
- **Phase 5 – Evaluate:** parallel current vs candidate → generate dataset → evaluate (LLM-judge **GPT-5.x**) → capture KPIs (Azure Monitor, Azure Load Testing, Azure AI Foundry Evaluations, Azure Cost Management) → commit `reports/eval-<date>.md`. Gate 5: regression gate passes (see `config/kpi.yml`) and human approval recorded.
- **Phase 6 – Rollout:** drive `config/rollout.yml` stages via APIM. Gate 6: each stage's `promote_if` holds.
- **Phase 7 – Cutover:** execute `config/cutover.yml`; retire the old model. Gate 7: post-switch smoke + observation window pass.

## Compile & run
```bash
gh aw compile .github/workflows/ai-model-lifecycle.md
gh workflow run "ai-model-lifecycle" -f prefer=microsoft_recommended
```
