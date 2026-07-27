"""Generic, application-agnostic parallel evaluation harness (CURRENT vs CANDIDATE).

No app imports. Talks to Azure OpenAI / Foundry over the v1 API using DefaultAzureCredential
(keyless). Prefers the Azure AI Foundry Evaluation system (azure-ai-evaluation) and falls back
to a built-in LLM-as-judge. Writes a Markdown report and exits non-zero if the candidate
regresses beyond the kpi.yml tolerance (feeds the phase gate).

Usage:
  python eval/run_parallel_eval.py \
    --golden eval/golden_dataset.jsonl \
    --current  gpt-4.1-gs   --current-endpoint  https://<acct>.cognitiveservices.azure.com/ \
    --candidate gpt-5.1     --candidate-endpoint https://<canary>.cognitiveservices.azure.com/ \
    --judge gpt-5.1 --kpi .github/workflows/lifecycle/config/kpi.yml \
    --use-foundry true --report model-lifecycle/reports/eval-2026-01-01.md
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from datetime import date, datetime, timezone
from pathlib import Path

TOKEN_SCOPE = "https://cognitiveservices.azure.com/.default"


# --------------------------------------------------------------------------- auth / client
def _token_provider():
    from azure.identity import DefaultAzureCredential, get_bearer_token_provider

    cred = DefaultAzureCredential()
    return get_bearer_token_provider(cred, TOKEN_SCOPE)


def _client(endpoint: str):
    """OpenAI v1 client against an Azure Foundry endpoint, keyless (Azure AD)."""
    from openai import AzureOpenAI

    return AzureOpenAI(
        azure_endpoint=endpoint.rstrip("/"),
        azure_ad_token_provider=_token_provider(),
        api_version="preview",
    )


# --------------------------------------------------------------------------- golden set
def load_golden(path: str, limit: int = 0) -> list[dict]:
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows[:limit] if limit else rows


def to_messages(row: dict) -> list[dict]:
    if isinstance(row.get("messages"), list):
        return row["messages"]
    ctx = row.get("context") or row.get("documents") or ""
    q = row.get("query") or row.get("input") or row.get("prompt") or ""
    content = (f"{ctx}\n\n{q}" if ctx else q) or json.dumps(row)
    return [{"role": "user", "content": content}]


def ground_truth(row: dict) -> str:
    for k in ("expected", "ground_truth", "answer", "expected_answer"):
        if row.get(k):
            v = row[k]
            return v if isinstance(v, str) else json.dumps(v)
    return ""


# --------------------------------------------------------------------------- run a model
def run_model(endpoint: str, deployment: str, rows: list[dict]) -> list[dict]:
    client = _client(endpoint)
    out = []
    for i, r in enumerate(rows):
        msgs = to_messages(r)
        t0 = time.perf_counter()
        try:
            resp = client.chat.completions.create(model=deployment, messages=msgs)
            answer = (resp.choices[0].message.content or "").strip()
            usage = getattr(resp, "usage", None)
            out.append({
                "i": i,
                "answer": answer,
                "latency_ms": (time.perf_counter() - t0) * 1000,
                "output_tokens": getattr(usage, "completion_tokens", 0) if usage else 0,
            })
        except Exception as exc:  # noqa: BLE001
            out.append({"i": i, "answer": "", "error": str(exc),
                        "latency_ms": (time.perf_counter() - t0) * 1000, "output_tokens": 0})
    return out


# --------------------------------------------------------------------------- scoring
FOUNDRY_METRICS = ("groundedness", "relevance", "coherence", "fluency")


def score_foundry(rows, preds, judge_endpoint, judge_deployment):
    """Score with Azure AI Foundry evaluators. Returns {metric: mean} or None if unavailable."""
    try:
        from azure.ai.evaluation import (
            CoherenceEvaluator, FluencyEvaluator, GroundednessEvaluator, RelevanceEvaluator,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[eval] azure-ai-evaluation not available ({exc}); using LLM-judge fallback")
        return None

    model_config = {
        "azure_endpoint": judge_endpoint.rstrip("/"),
        "azure_deployment": judge_deployment,
        "api_version": "2024-12-01-preview",
    }
    evals = {
        "groundedness": GroundednessEvaluator(model_config),
        "relevance": RelevanceEvaluator(model_config),
        "coherence": CoherenceEvaluator(model_config),
        "fluency": FluencyEvaluator(model_config),
    }
    acc = {m: [] for m in FOUNDRY_METRICS}
    for r, p in zip(rows, preds):
        if p.get("error") or not p.get("answer"):
            continue
        q = r.get("query") or r.get("input") or r.get("prompt") or (to_messages(r)[-1]["content"])
        ctx = r.get("context") or ground_truth(r) or ""
        payload = {"query": q, "response": p["answer"], "context": ctx or q, "ground_truth": ground_truth(r) or q}
        for name, ev in evals.items():
            try:
                res = ev(**{k: v for k, v in payload.items() if v})
                val = next((res[k] for k in res if k.endswith(name) or k == name), None)
                if isinstance(val, (int, float)):
                    acc[name].append(float(val))
            except Exception:  # noqa: BLE001
                pass
    return {m: (statistics.mean(v) if v else 0.0) for m, v in acc.items()}


def score_llm_judge(rows, preds, judge_endpoint, judge_deployment):
    """Fallback: ask the judge model to rate relevance/coherence/fluency 1-5."""
    client = _client(judge_endpoint)
    acc = {m: [] for m in ("relevance", "coherence", "fluency")}
    for r, p in zip(rows, preds):
        if p.get("error") or not p.get("answer"):
            continue
        q = r.get("query") or r.get("input") or (to_messages(r)[-1]["content"])
        prompt = (
            "Rate the ANSWER to the QUESTION on a 1-5 integer scale for relevance, coherence and "
            "fluency. Reply ONLY as compact JSON like {\"relevance\":4,\"coherence\":5,\"fluency\":5}.\n\n"
            f"QUESTION:\n{q}\n\nANSWER:\n{p['answer']}"
        )
        try:
            resp = client.chat.completions.create(
                model=judge_deployment, messages=[{"role": "user", "content": prompt}])
            txt = (resp.choices[0].message.content or "").strip()
            txt = txt[txt.find("{"): txt.rfind("}") + 1]
            j = json.loads(txt)
            for m in acc:
                if isinstance(j.get(m), (int, float)):
                    acc[m].append(float(j[m]))
        except Exception:  # noqa: BLE001
            pass
    return {m: (statistics.mean(v) if v else 0.0) for m, v in acc.items()}


def latency_stats(preds):
    lat = [p["latency_ms"] for p in preds]
    toks = [p.get("output_tokens", 0) for p in preds]
    p95 = statistics.quantiles(lat, n=20)[-1] if len(lat) > 1 else (lat[0] if lat else 0.0)
    return {
        "p50_latency_ms": statistics.median(lat) if lat else 0.0,
        "p95_latency_ms": p95,
        "avg_output_tokens": statistics.mean(toks) if toks else 0.0,
        "errors": sum(1 for p in preds if p.get("error")),
    }


# --------------------------------------------------------------------------- report
def write_report(path, current, candidate, cur_q, cand_q, cur_l, cand_l, n, use_foundry):
    def delta(a, b):
        return f"{b - a:+.2f}"

    metrics = list(cand_q.keys())
    lines = [
        f"# Model evaluation report — {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}",
        "",
        f"Golden set: **{n}** cases · evaluator: "
        f"**{'Azure AI Foundry Evaluation' if use_foundry else 'LLM-as-judge (fallback)'}**.",
        "",
        f"| Metric | Current `{current}` | Candidate `{candidate}` | Δ |",
        "|--------|------|------|---|",
    ]
    for m in metrics:
        lines.append(f"| {m} | {cur_q.get(m,0):.2f} | {cand_q.get(m,0):.2f} | {delta(cur_q.get(m,0), cand_q.get(m,0))} |")
    lines += [
        f"| p50 latency (ms) | {cur_l['p50_latency_ms']:.0f} | {cand_l['p50_latency_ms']:.0f} | {cand_l['p50_latency_ms']-cur_l['p50_latency_ms']:+.0f} |",
        f"| p95 latency (ms) | {cur_l['p95_latency_ms']:.0f} | {cand_l['p95_latency_ms']:.0f} | {cand_l['p95_latency_ms']-cur_l['p95_latency_ms']:+.0f} |",
        f"| avg output tokens | {cur_l['avg_output_tokens']:.0f} | {cand_l['avg_output_tokens']:.0f} | {cand_l['avg_output_tokens']-cur_l['avg_output_tokens']:+.0f} |",
        f"| errors | {cur_l['errors']} | {cand_l['errors']} | {cand_l['errors']-cur_l['errors']:+d} |",
        "",
    ]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_regressions(cur_q, cand_q, cur_l, cand_l, kpi_path):
    """Return (n_breaches, notes) using kpi.yml thresholds when present."""
    notes, breaches = [], 0
    thresholds = {}
    try:
        import yaml  # type: ignore

        kpi = yaml.safe_load(Path(kpi_path).read_text(encoding="utf-8"))
        thresholds = kpi.get("metrics", {})
        op = kpi.get("operational", {})
    except Exception:  # noqa: BLE001
        op = {}
    for m, cfg in thresholds.items():
        if m not in cand_q:
            continue
        if "min" in cfg and cand_q[m] < cfg["min"]:
            breaches += 1
            notes.append(f"{m} {cand_q[m]:.2f} < min {cfg['min']}")
        if "max_regression" in cfg and (cur_q.get(m, 0) - cand_q[m]) > cfg["max_regression"]:
            breaches += 1
            notes.append(f"{m} regressed {cur_q.get(m,0):.2f}→{cand_q[m]:.2f}")
    if "p95_latency_ms" in op and op["p95_latency_ms"].get("max") and cand_l["p95_latency_ms"] > op["p95_latency_ms"]["max"]:
        breaches += 1
        notes.append(f"p95 {cand_l['p95_latency_ms']:.0f}ms > max {op['p95_latency_ms']['max']}")
    return breaches, notes


def main() -> int:
    ap = argparse.ArgumentParser(description="Generic parallel current-vs-candidate evaluation.")
    ap.add_argument("--golden", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--current-endpoint", required=True)
    ap.add_argument("--candidate-endpoint", required=True)
    ap.add_argument("--judge", default=os.environ.get("JUDGE_DEPLOYMENT", ""))
    ap.add_argument("--judge-endpoint", default="")
    ap.add_argument("--kpi", default=".github/workflows/lifecycle/config/kpi.yml")
    ap.add_argument("--use-foundry", default="true")
    ap.add_argument("--report", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--allowed-regressions", type=int, default=0)
    a = ap.parse_args()

    use_foundry = str(a.use_foundry).lower() in ("1", "true", "yes", "on")
    judge_endpoint = a.judge_endpoint or a.candidate_endpoint
    judge = a.judge or a.candidate

    rows = load_golden(a.golden, a.limit)
    print(f"grading {len(rows)} cases: current={a.current} vs candidate={a.candidate} (foundry={use_foundry})")

    cur_preds = run_model(a.current_endpoint, a.current, rows)
    cand_preds = run_model(a.candidate_endpoint, a.candidate, rows)

    scorer = score_foundry if use_foundry else score_llm_judge
    cur_q = scorer(rows, cur_preds, judge_endpoint, judge)
    if cur_q is None:  # foundry unavailable → fallback for both
        use_foundry = False
        cur_q = score_llm_judge(rows, cur_preds, judge_endpoint, judge)
        cand_q = score_llm_judge(rows, cand_preds, judge_endpoint, judge)
    else:
        cand_q = score_foundry(rows, cand_preds, judge_endpoint, judge) or {}

    cur_l, cand_l = latency_stats(cur_preds), latency_stats(cand_preds)
    write_report(a.report, a.current, a.candidate, cur_q, cand_q, cur_l, cand_l, len(rows), use_foundry)

    breaches, notes = check_regressions(cur_q, cand_q, cur_l, cand_l, a.kpi)
    with open(a.report, "a", encoding="utf-8") as fh:
        fh.write(f"\n**Regression gate:** {'PASS' if breaches <= a.allowed_regressions else 'FAIL'} "
                 f"({breaches} breach(es)){' — ' + '; '.join(notes) if notes else ''}\n")
    print(f"report -> {a.report}; breaches={breaches}")
    return 1 if breaches > a.allowed_regressions else 0


if __name__ == "__main__":
    raise SystemExit(main())
