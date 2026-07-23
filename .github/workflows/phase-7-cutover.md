---
# Phase 7 — Cutover
on:
  workflow_dispatch:
  schedule:
    - cron: "0 2 1 9 *"       # example: 02:00 UTC on 1 Sep (see config/cutover.yml)
permissions:
  contents: read
  id-token: write
engine: copilot
safe-outputs:
  create-issue:
  add-comment:
tools:
  bash: [":*"]
---

# Phase 7 — Cutover

**Goal:** switch 100% of traffic to the candidate model and retire the current one, on the schedule in `config/cutover.yml`, with monitored verification and instant rollback.

## Commands
```bash
az login --service-principal --federated-token "$ACTIONS_ID_TOKEN" \
  --username "$AZURE_CLIENT_ID" --tenant "$AZURE_TENANT_ID"

# 1) promote candidate to 100% on the APIM backend
python ops/cutover.py switch --config .github/workflows/lifecycle/config/cutover.yml

# 2) post-switch smoke run + observation window
python ops/cutover.py verify --config .github/workflows/lifecycle/config/cutover.yml \
  --dataset eval/golden_dataset.jsonl

# 3) decommission the old deployment after the grace period (only if verify passed)
python ops/cutover.py decommission --config .github/workflows/lifecycle/config/cutover.yml
```

## Monitoring & rollback
Azure Monitor / App Insights are watched for `observation_window_min`. If `error_rate` or `p95_latency` breach the thresholds, `ops/cutover.py` repoints APIM back to the retiring backend instantly.

## Gate 7
- **pass** if the smoke run + regression gate pass and the observation window is clean → the old model is retired after `grace_period_hours` and the Model Memory row is updated to `retired`.
- **fail** → rollback, open issue, keep the current model live.
