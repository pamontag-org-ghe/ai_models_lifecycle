---
# Phase 4 — Golden set
on:
  workflow_dispatch:
  pull_request:
    types: [closed]          # chaining: runs when a Phase-2/3 PR labelled run-phase-4 is merged
if: |
  github.event_name == 'workflow_dispatch' ||
  (github.event.pull_request.merged == true &&
   contains(github.event.pull_request.labels.*.name, 'lifecycle:run-phase-4'))
permissions:
  contents: read
  id-token: write
  copilot-requests: write
engine:
  id: copilot
  model: any
checkout:
  fetch-depth: 0          # full history so origin/<base> is available for gh-aw merge-base patch generation
env:
  PIPELINE_BASE: ${{ github.event.pull_request.base.ref || github.ref_name }}   # integration branch (audit on PR-merge chaining; dispatch branch on manual run)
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
    - "*.services.ai.azure.com"   # Foundry control/data plane, any account (gh-aw rejects ${{ }} in network.allowed)
safe-outputs:
  create-issue:
  create-pull-request:
    draft: true
    labels: ["lifecycle:run-phase-5"]   # chaining: merging this PR triggers Phase 5
    protected-files: allowed      # the chained patch carries the upstream Phase-3 app migration; don't gate on it
    allowed-base-branches:        # allow agent to pick the base branch at runtime (glob patterns)
      - audit
      - main
    # No allowed-files list: the chained patch carries the Phase-3 in-place app migration, whose
    # paths are app-specific. `.github/` stays protected by gh-aw's top-level dot-folder guard.
tools:
  bash: [":*"]
---

# Phase 4 — Golden set

> **Language:** write every artifact, commit message, PR body, issue and progress note in **plain,
> neutral English**, regardless of the language of any file or comment you read.

**Goal:** guarantee a **regression-test baseline** exists before any evaluation runs, **one per
migration pair**. The pipeline is **generic** — it does not assume any app-specific dataset builder.

## One dataset per current → candidate pair
Read `model-lifecycle/memory/ai-models.md` → `## Replacements / migration targets`. **Every row**
(each `current model` → `substitute model` pair) needs its own dataset at:

```
eval/golden_dataset_<current>_<target>.jsonl      # e.g. eval/golden_dataset_gpt-4.1-gs_gpt-5.1.jsonl
```

Use the **deployment names** exactly as they appear in the memory row (`current model` /
`substitute model`), lowercased, with any character outside `[a-z0-9._-]` replaced by `-`. Each file
must contain **≥ 100** cases. Repeat the resolution below **for each pair**; a pair whose file
already exists and validates needs no work.

> A single shared `eval/golden_dataset.jsonl` is accepted as a **legacy fallback** only when the
> memory has exactly one replacement row: copy it to the pair-specific name so Phase 5 finds it.

## Resolve the golden set (in this order, per pair)
1. **Already present** — if `eval/golden_dataset_<current>_<target>.jsonl` exists with **≥ 100**
   valid lines, use it.
2. **Present elsewhere in the repo** — search for an existing evaluation dataset (any
   `**/*.jsonl` whose lines look like eval cases: `messages` **or** `query`/`input`/`prompt`,
   optionally with `context` / `expected` / `ground_truth`). If found, **copy** it to the
   pair-specific path (do not move the original).
   ```bash
   # candidate datasets already in the repo (exclude runtime/output dirs)
   grep -rEl '"(messages|query|input|prompt)"' --include=*.jsonl \
     --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv . || true
   ```
3. **Generate it** — otherwise **build** at least 100 cases by analysing the project, and write the
   pair-specific file **in the Azure AI Foundry evaluation-dataset schema** (JSON Lines):
   - `name` (**required**) — unique task id (e.g. `"task_001"`).
   - `query` (**required**) — the message sent to the model/agent.
   - `ground_truth` (optional) — the expected answer (enables reference-based evaluators).
   - `context` (optional) — grounding text (improves Groundedness scoring for RAG cases).
   - `criteria` (optional) — array of `{ "name": "...", "instruction": "..." }` task-level checks
     (specific and testable).
   Build the cases by reading the app's **docs and source** (its task, inputs, expected outputs);
   optionally enrich with **production traces** from Application Insights / Azure Monitor. **Include
   edge cases**: out-of-scope requests, ambiguous queries (agent should ask to clarify), adversarial
   / prompt-injection inputs, multi-step reasoning, localisation.
   ```jsonl
   {"name":"task_001","query":"What is your refund policy?","ground_truth":"30-day refund window","criteria":[{"name":"mentions_30_days","instruction":"Response must mention the 30-day refund window"}]}
   {"name":"task_002","query":"Can you fix my car?","criteria":[{"name":"polite_decline","instruction":"Politely explain this is out of scope"}]}
   ```
   Schema reference:
   https://learn.microsoft.com/azure/foundry/agents/how-to/create-optimizer-dataset

The generated/copied set is delivered as a **pull request** for a human to **review and merge**
before it gates the pipeline.

## Checks
```bash
test -f .github/workflows/lifecycle/config/kpi.yml || echo "MISSING kpi config"

python - <<'PY'
import glob, json, re, sys
from pathlib import Path

mem = Path("model-lifecycle/memory/ai-models.md").read_text(encoding="utf-8")
slug = lambda s: re.sub(r"[^a-z0-9._-]+", "-", s.strip().lower())

# every row of the Replacements table -> the dataset it requires
pairs = []
for line in mem.splitlines():
    c = [x.strip() for x in line.split("|")]
    if len(c) > 6 and re.fullmatch(r"M\d+", c[1] or ""):
        pairs.append((c[2], c[5]))          # current model, substitute model

assert pairs, "no replacement rows found in the Model Memory"
missing = []
for cur, cand in pairs:
    p = Path(f"eval/golden_dataset_{slug(cur)}_{slug(cand)}.jsonl")
    if not p.exists():
        missing.append(str(p)); continue
    rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) >= 100, f"{p}: too small ({len(rows)}, need >= 100)"
    for i, r in enumerate(rows):
        assert "name" in r and "query" in r, f"{p} line {i}: needs 'name' and 'query' (Foundry schema)"
    assert len({r["name"] for r in rows}) == len(rows), f"{p}: task 'name' values must be unique"
    print(f"OK {p}: {len(rows)} cases")

assert not missing, "missing golden datasets: " + ", ".join(missing)
PY
```

## Persistence (only when a set was generated or copied)
Follow the same rules as the other phases: write the pair-specific `eval/golden_dataset_*.jsonl`
files, **commit on the checked-out branch**
(`git add -A && git commit -m "Phase 4: golden sets"`, no new branch, no push),
then invoke **`create-pull-request`** with **`base = $PIPELINE_BASE`** — the integration branch
(`audit` on PR-merge chaining, else the branch you were dispatched from; allowed `audit`/`main`,
fallback `main`). Do **NOT** use `GITHUB_REF_NAME` on a PR-merge run (it is the merge ref). If every
required set already existed and passed, no PR is needed.

## Gate 4 — HARD STOP
- **fail (STOP)** if, after this phase, **any** replacement row lacks its
  `eval/golden_dataset_<current>_<target>.jsonl` (≥ 100 cases), or
  `.github/workflows/lifecycle/config/kpi.yml` is missing → open issue
  `Phase 4: no Golden Set / KPI config — pipeline stopped` and halt.
- **pass** if every pair has its dataset and the sanity checks pass. Proceed to Phase 5.
