---
# Phase 4 — Golden set
on:
  workflow_dispatch:
permissions:
  contents: read
  id-token: write
  copilot-requests: write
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
tools:
  bash: [":*"]
---

# Phase 4 — Golden set

**Goal:** guarantee that a regression test baseline exists before any evaluation runs.

## Testing strategy — build the Golden Set
If a Golden Set is not present, **generate one** rather than only failing. The dataset is an
evaluation set of `[user input, context, expected native answer]` cases that cover the real
edge cases seen in production:

- **Production traces** — mine Application Insights / Azure Monitor for representative live
  requests and their (validated) responses.
- **Synthetic generation** — expand coverage with the **GitHub Copilot coding agent**, which
  drafts edge cases from the app's docs/code and proposes expected answers for human review.

```bash
# build the Golden Set using the repository's own dataset builder
# (this repo ships app/generate_documents.py, which emits eval/golden_dataset.jsonl
#  with deterministic ground truth; production traces can be added from App Insights).
python app/generate_documents.py
```
The generated set must be **reviewed and committed** by a human before it gates the pipeline.

## Checks
```bash
test -f eval/golden_dataset.jsonl || echo "MISSING golden dataset"
test -f .github/workflows/lifecycle/config/kpi.yml   || echo "MISSING kpi config"

# minimum size & schema sanity
python - <<'PY'
import json, sys
rows = [json.loads(l) for l in open("eval/golden_dataset.jsonl", encoding="utf-8")]
assert len(rows) >= 100, f"golden set too small: {len(rows)}"
for r in rows[:5]:
    assert "query" in r, "each case needs a 'query'"
print("golden set OK:", len(rows), "cases")
PY
```

## Gate 4 — HARD STOP
- **fail (STOP)** if `eval/golden_dataset.jsonl` **or** `.github/workflows/lifecycle/config/kpi.yml` is still missing after the
  build step (or the set is below the minimum size / not yet approved).
  → open issue `Phase 4: no Golden Set / KPI config — pipeline stopped` and halt.
- **pass** if both exist and pass the sanity checks. Proceed to Phase 5.
