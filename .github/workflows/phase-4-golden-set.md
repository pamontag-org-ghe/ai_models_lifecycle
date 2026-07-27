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
checkout:
  fetch-depth: 0          # full history so origin/<base> is available for gh-aw merge-base patch generation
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
  create-pull-request:
    draft: true
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
    allowed-files:                # Phase 4 only writes the golden set
      - "eval/**"
tools:
  bash: [":*"]
---

# Phase 4 — Golden set

**Goal:** guarantee a **regression-test baseline** exists before any evaluation runs. The pipeline
is **generic** — it does not assume any app-specific dataset builder. The golden set lives at
**`eval/golden_dataset.jsonl`** and must contain **≥ 100** cases.

## Resolve the golden set (in this order)
1. **Already present** — if `eval/golden_dataset.jsonl` exists with **≥ 100** valid lines, use it.
2. **Present elsewhere in the repo** — search for an existing evaluation dataset (any
   `**/*.jsonl` whose lines look like eval cases: `messages` **or** `query`/`input`/`prompt`,
   optionally with `context` / `expected` / `ground_truth`). If found, **copy** it to
   `eval/golden_dataset.jsonl` (do not move the original).
   ```bash
   # candidate datasets already in the repo (exclude runtime/output dirs)
   grep -rEl '"(messages|query|input|prompt)"' --include=*.jsonl \
     --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv . || true
   ```
3. **Generate it** — otherwise **build** at least 100 cases by analysing the project, and write
   `eval/golden_dataset.jsonl`:
   - Read the app's **docs and source** to understand its task, inputs, and expected outputs.
   - Draft realistic `[input, context, expected]` cases covering **real edge cases** (boundary
     values, ambiguous inputs, structured-output/tool-calling paths, localisation, refusals).
   - Optionally enrich with **production traces** mined from Application Insights / Azure Monitor
     (representative live requests + validated responses).
   - Each line is a JSON object, e.g.
     `{"id":"C001","query":"...","context":"...","expected":"..."}` (the eval harness also accepts
     a `messages` array). Aim for coverage, not volume padding.

The generated/copied set is delivered as a **pull request** for a human to **review and merge**
before it gates the pipeline.

## Checks
```bash
test -f eval/golden_dataset.jsonl || { echo "MISSING golden dataset"; exit 1; }
test -f .github/workflows/lifecycle/config/kpi.yml || echo "MISSING kpi config"

python - <<'PY'
import json
rows = [json.loads(l) for l in open("eval/golden_dataset.jsonl", encoding="utf-8") if l.strip()]
assert len(rows) >= 100, f"golden set too small: {len(rows)} (need >= 100)"
for r in rows[:5]:
    assert any(k in r for k in ("messages", "query", "input", "prompt")), "each case needs an input"
print("golden set OK:", len(rows), "cases")
PY
```

## Persistence (only when the set was generated or copied)
Follow the same rules as the other phases: edit `eval/golden_dataset.jsonl`, **commit on the
checked-out branch** (`git add -A && git commit -m "Phase 4: golden set"`, no new branch, no push),
then invoke **`create-pull-request`** with `base = GITHUB_REF_NAME` (allowed `audit`/`main`, fallback
`main`). If the set already existed and passed, no PR is needed.

## Gate 4 — HARD STOP
- **fail (STOP)** if `eval/golden_dataset.jsonl` (≥ 100 cases) **or**
  `.github/workflows/lifecycle/config/kpi.yml` is still missing after this phase → open issue
  `Phase 4: no Golden Set / KPI config — pipeline stopped` and halt.
- **pass** if both exist and pass the sanity checks. Proceed to Phase 5.
