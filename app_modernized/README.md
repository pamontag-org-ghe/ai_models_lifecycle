# Landed-Cost Extraction Agent (Azure OpenAI v1)

A repeatable, hard **reasoning** task used as the *application under test* for the
AI-model-lifecycle pipeline. Given a messy freight **dossier** (prose + a line-items
table with mixed units and currencies, plus an embedded rulebook), the agent must
**normalise, compute and extract** the fundamental landed-cost figures and return a
strict **JSON** result.

- **Framework:** OpenAI Python SDK (`openai`) with Azure OpenAI v1 endpoint.
- **Model:** **`gpt-5`** on Azure AI Foundry (OpenAI v1 Responses API), configured via
  `MODEL_NAME` + `MODEL_ENDPOINT`. The app knows only this one model.
- **Auth:** Entra ID via **`DefaultAzureCredential`** only (API keys disabled).
- **Migration target:** this modernized copy is aligned to the resolved substitute and
  uses GPT-5-compatible response options.

## What it extracts

Per dossier it returns a `ShipmentExtraction` (see [extraction_models.py](extraction_models.py)):
shipment ref, destination + freight zone, incoterm + risk-transfer point, total actual /
volumetric / **chargeable** weight, goods value (EUR, samples excluded), freight, fuel &
security surcharges, dangerous-goods handling, duty rate & amount, **total landed cost**,
and a dangerous-goods-declaration flag.

The task is hard on purpose: units mix kg/g/lb and cm/mm/in, values mix EUR/USD/GBP/CHF,
some lines are zero-value samples, and the chargeable-weight / de-minimis rules require
real computation — an ideal regression test when swapping models.

## Layout

```
app_modernized/
  extraction_models.py   # pydantic output schema (enum-constrained graded fields)
  config.py              # loads .env (MODEL_NAME, MODEL_ENDPOINT), Entra auth
  extractor.py           # the MAF agent (model gpt-5)
  generate_documents.py  # generates 50 dossiers + eval/golden_dataset.jsonl (ground truth)
  run_extraction.py      # CLI to run the agent over docs / golden set
../data/documents/       # 50 generated dossiers
../eval/golden_dataset.jsonl   # golden set (input, context, expected)
../eval/run_parallel_eval.py   # Phase 5 harness: current vs candidate → reports/*.md
```

## Run locally

```bash
python -m pip install -r app_modernized/requirements.txt
az login                                   # Entra ID for DefaultAzureCredential
python app_modernized/generate_documents.py           # (re)generate dossiers + golden set

# run the baseline app (gpt-5) over the golden set
python -m app_modernized.run_extraction --out out/predictions.jsonl

# parallel evaluation: current vs the candidate the pipeline resolved (Phase 5)
# (--candidate is the successor deployment name discovered/deployed by Phase 2)
python -m eval.run_parallel_eval --current gpt-4.1-gs --candidate <resolved-target> \
  --report reports/eval-$(date +%F).md
```
