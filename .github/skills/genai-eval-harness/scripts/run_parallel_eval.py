"""Generic, application-agnostic evaluation harness (CURRENT vs CANDIDATE) — two stages.

Stage A (collect):  invoke each model over the golden set and write a Foundry-shaped results
                    JSONL ({id, query, context, ground_truth, response}). Per-model invocation is
                    PLUGGABLE so two models with *breaking-change* APIs can be called differently:
                      * `--current-cmd` / `--candidate-cmd` — a runner the pipeline can generate on
                        the fly (e.g. the ORIGINAL app for current + the Phase-3 *_modernized* app
                        for candidate). Contract: the command reads env GOLDEN, MODEL, ENDPOINT and
                        writes JSONL rows {"id":..,"response":..} to env OUT.
                      * otherwise a built-in v1-API REST caller with per-family param adaptation
                        (reasoning models use the `developer` role) — keyless via
                        DefaultAzureCredential.
Stage B (evaluate): send the results JSONL to **Azure AI Foundry Evaluation** (`evaluate(data=)`)
                    with the GPT-5.x judge; or, when Foundry is off/unavailable, a built-in
                    LLM-as-judge over the same rubric. Then write a Markdown report and set the
                    regression-gate exit code from kpi.yml.

No app imports. Auth is keyless (DefaultAzureCredential, scope cognitiveservices.azure.com).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

TOKEN_SCOPE = "https://cognitiveservices.azure.com/.default"
REASONING_FAMILIES = ("gpt-5", "o1", "o3", "o4")
FOUNDRY_METRICS = ("groundedness", "relevance", "coherence", "fluency")
# Calls are I/O-bound; run them concurrently or a 100+ case golden set blows the workflow timeout.
# Size this against the CANDIDATE deployment's quota: a GlobalStandard deployment with 200k TPM /
# 2000 RPM comfortably takes 20+ in flight. Lower it only if you see 429s in the results JSONL.
CONCURRENCY = int(os.environ.get("EVAL_CONCURRENCY", "20"))
MAX_RETRIES = int(os.environ.get("EVAL_MAX_RETRIES", "5"))
# Hard wall-clock budget: stop collecting and still emit a report rather than being killed by the
# workflow timeout with nothing to show. 0 disables it.
DEADLINE_MIN = float(os.environ.get("EVAL_DEADLINE_MINUTES", "40"))
# Per-model cap on the Foundry batch: it retries internally and can hang on auth failures.
FOUNDRY_TIMEOUT_MIN = float(os.environ.get("EVAL_FOUNDRY_TIMEOUT_MINUTES", "12"))
_STARTED = time.monotonic()


def _out_of_time() -> bool:
    return DEADLINE_MIN > 0 and (time.monotonic() - _STARTED) / 60.0 > DEADLINE_MIN


def _log(msg: str) -> None:
    """Timestamped, flushed logging — without it the phase looks hung for tens of minutes."""
    el = time.monotonic() - _STARTED
    print(f"[{datetime.now(timezone.utc):%H:%M:%S}Z +{el/60:5.1f}m] {msg}", flush=True)


class _Progress:
    """Emits '.. n/total (x%) elapsed=.. eta=..' so a long stage is observable from the job log."""

    def __init__(self, label: str, total: int, every: int = 10):
        self.label, self.total, self.every, self.done = label, total, max(1, every), 0
        self.t0 = time.monotonic()
        _log(f"{label}: starting {total} items (concurrency={CONCURRENCY})")

    def tick(self) -> None:
        self.done += 1
        if self.done % self.every and self.done != self.total:
            return
        el = time.monotonic() - self.t0
        rate = self.done / el if el > 0 else 0
        eta = (self.total - self.done) / rate if rate > 0 else 0
        _log(f"{self.label}: {self.done}/{self.total} "
             f"({100*self.done/self.total:.0f}%) elapsed={el/60:.1f}m eta={eta/60:.1f}m")


def _call_with_retry(fn):
    """Retry transient failures (429 throttling, 5xx, timeouts) with exponential backoff + jitter.

    Without this, a low-TPM candidate deployment returns 429 for most of the golden set and the
    report shows ~100% 'errors' with empty responses, which looks like a quality collapse but is
    pure rate limiting.
    """
    delay = 2.0
    last = None
    for attempt in range(MAX_RETRIES):
        try:
            return fn(), None
        except Exception as exc:  # noqa: BLE001
            last = exc
            msg = str(exc)
            transient = any(t in msg for t in ("429", "rate limit", "Rate limit", "timeout",
                                               "Timeout", "500", "502", "503", "504"))
            if not transient or attempt == MAX_RETRIES - 1:
                break
            time.sleep(delay + random.uniform(0, 1.0))
            delay = min(delay * 2, 60.0)
    return None, last


# --------------------------------------------------------------------------- auth / client
_TOKEN_PROVIDER = None


def _token_provider():
    """One cached credential for the whole run.

    Creating a fresh DefaultAzureCredential per client re-authenticates through the `az` CLI every
    time; on a long run the OIDC client assertion behind the CLI session expires and EVERY later
    stage fails with 'expired Azure CLI assertion'. A single instance caches the access token and
    refreshes it internally instead.
    """
    global _TOKEN_PROVIDER
    if _TOKEN_PROVIDER is None:
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider

        _TOKEN_PROVIDER = get_bearer_token_provider(DefaultAzureCredential(), TOKEN_SCOPE)
    return _TOKEN_PROVIDER


def _client(endpoint: str):
    from openai import AzureOpenAI

    # NOTE: with `azure_endpoint` the SDK builds the classic path
    # `/openai/deployments/{deployment}/chat/completions?api-version=<ver>`, so api-version MUST be a
    # real dated Azure OpenAI version (the literal "preview" 404s here). gpt-5/o-series need a recent
    # one. Override with AZURE_OPENAI_API_VERSION if needed.
    api_version = os.environ.get("AZURE_OPENAI_API_VERSION", "2025-01-01-preview")
    return AzureOpenAI(azure_endpoint=endpoint.rstrip("/"),
                       azure_ad_token_provider=_token_provider(), api_version=api_version)


# --------------------------------------------------------------------------- golden set helpers
def load_golden(path: str, limit: int = 0) -> list[dict]:
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    for i, r in enumerate(rows):
        if not r.get("id"):
            r["id"] = r.get("name") or f"C{i:04d}"   # Foundry schema uses `name`
    return rows[:limit] if limit else rows


def _query(row: dict) -> str:
    if isinstance(row.get("messages"), list) and row["messages"]:
        return row["messages"][-1].get("content", "")
    return row.get("query") or row.get("input") or row.get("prompt") or json.dumps(row)


def _context(row: dict) -> str:
    return row.get("context") or row.get("documents") or ""


def _ground_truth(row: dict) -> str:
    for k in ("expected", "ground_truth", "answer", "expected_answer"):
        if row.get(k):
            v = row[k]
            return v if isinstance(v, str) else json.dumps(v)
    return ""


def _messages(row: dict, deployment: str) -> list[dict]:
    if isinstance(row.get("messages"), list):
        msgs = [dict(m) for m in row["messages"]]
    else:
        ctx, q = _context(row), _query(row)
        msgs = [{"role": "user", "content": (f"{ctx}\n\n{q}" if ctx else q)}]
    # breaking-change adaptation: reasoning models use the `developer` role, not `system`
    if any(f in deployment.lower() for f in REASONING_FAMILIES):
        for m in msgs:
            if m.get("role") == "system":
                m["role"] = "developer"
    return msgs


# --------------------------------------------------------------------------- Stage A: collect
def collect_via_cmd(cmd: str, golden: str, model: str, endpoint: str, raw_out: str) -> dict[str, str]:
    env = {**os.environ, "GOLDEN": golden, "MODEL": model, "ENDPOINT": endpoint, "OUT": raw_out}
    print(f"[collect] runner for {model}: {cmd}")
    subprocess.run(cmd, shell=True, env=env, check=True, timeout=3600)
    ans = {}
    for line in Path(raw_out).read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            ans[str(o.get("id"))] = o.get("response", "")
    return ans


def collect_via_rest(model: str, endpoint: str, rows: list[dict]) -> dict[str, dict]:
    client = _client(endpoint)

    def _one(r: dict) -> tuple[str, dict]:
        if _out_of_time():
            return str(r["id"]), {"response": "", "error": "skipped: evaluation time budget exhausted",
                                  "latency_ms": 0.0, "output_tokens": 0, "skipped": True}
        t0 = time.perf_counter()
        resp, err = _call_with_retry(
            lambda: client.chat.completions.create(model=model, messages=_messages(r, model)))
        lat = (time.perf_counter() - t0) * 1000
        if err is not None:
            return str(r["id"]), {"response": "", "error": str(err), "latency_ms": lat,
                                  "output_tokens": 0}
        ans = (resp.choices[0].message.content or "").strip()
        usage = getattr(resp, "usage", None)
        out = {"response": ans, "latency_ms": lat,
               "output_tokens": getattr(usage, "completion_tokens", 0) if usage else 0}
        if not ans:
            # reasoning models can burn the whole budget on reasoning tokens and return no content
            out["error"] = f"empty content (finish_reason={getattr(resp.choices[0], 'finish_reason', '?')})"
        return str(r["id"]), out

    print(f"[collect] {model}: {len(rows)} cases with concurrency={CONCURRENCY}")
    prog = _Progress(f"collect[{model}]", len(rows))
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
        out = {}
        for rid, rec in pool.map(_one, rows):
            out[rid] = rec
            prog.tick()
        return out


def collect(golden, model, endpoint, rows, cmd, out_path):
    """Write a Foundry-shaped results JSONL; return per-id timing/error map (empty when using a runner)."""
    timing = {}
    if cmd:
        answers = collect_via_cmd(cmd, golden, model, endpoint, out_path + ".raw")
    else:
        rest = collect_via_rest(model, endpoint, rows)
        answers = {rid: v["response"] for rid, v in rest.items()}
        timing = rest
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        for r in rows:
            rid = str(r["id"])
            rec = {
                "id": rid, "query": _query(r), "context": _context(r) or _query(r),
                "ground_truth": _ground_truth(r) or _query(r), "response": answers.get(rid, ""),
            }
            # keep the failure reason IN the committed evidence: an empty `response` alone is
            # indistinguishable between throttling, a 400 on call shape and a real bad answer.
            err = (timing.get(rid) or {}).get("error")
            if err:
                rec["error"] = err
            fh.write(json.dumps(rec) + "\n")
    return timing


# --------------------------------------------------------------------------- Stage B: evaluate
def evaluate_foundry(results_jsonl: str, judge_endpoint: str, judge_deployment: str):
    """Run azure-ai-evaluation evaluate(data=...) with the GPT-5.x judge. Returns {metric: mean} or None.

    NOTE: this fans out to len(rows) x len(evaluators) judge calls (e.g. 120 x 4 = 480 PER MODEL), so
    it MUST be parallelised and time-boxed, otherwise it alone overruns the workflow timeout.
    """
    if _out_of_time():
        print("[eval] time budget exhausted before Foundry evaluation; using LLM-judge fallback")
        return None
    try:
        from azure.ai.evaluation import (
            CoherenceEvaluator, FluencyEvaluator, GroundednessEvaluator, RelevanceEvaluator, evaluate,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[eval] azure-ai-evaluation unavailable ({exc}); falling back to LLM-judge")
        return None
    # promptflow (the batch engine behind evaluate()) defaults to a low worker count -> serial-ish runs
    os.environ.setdefault("PF_WORKER_COUNT", str(CONCURRENCY))
    os.environ.setdefault("PF_EVALS_BATCH_USE_ASYNC", "true")
    os.environ.setdefault("PF_DISABLE_TRACING", "true")
    model_config = {"azure_endpoint": judge_endpoint.rstrip("/"),
                    "azure_deployment": judge_deployment, "api_version": "2024-12-01-preview"}
    evaluators = {
        "groundedness": GroundednessEvaluator(model_config),
        "relevance": RelevanceEvaluator(model_config),
        "coherence": CoherenceEvaluator(model_config),
        "fluency": FluencyEvaluator(model_config),
    }
    kwargs = {"data": results_jsonl, "evaluators": evaluators}
    project = os.environ.get("AZURE_AI_PROJECT") or None  # optional cloud upload to a Foundry project
    if project:
        kwargs["azure_ai_project"] = project
    print(f"[eval] Foundry evaluation on {results_jsonl} (workers={os.environ['PF_WORKER_COUNT']})")
    # Hard wall-clock bound: promptflow retries internally, so a credential/auth failure inside the
    # evaluator workers makes evaluate() spin forever and eat the whole phase budget. Run it in a
    # daemon thread and abandon it on timeout -> LLM-judge fallback still produces a report.
    budget_s = max(60.0, min(FOUNDRY_TIMEOUT_MIN, max(1.0, DEADLINE_MIN - (time.monotonic() - _STARTED) / 60.0)) * 60.0)
    box: dict = {}

    def _run():
        try:
            box["result"] = evaluate(**kwargs)
        except Exception as exc:  # noqa: BLE001
            box["error"] = exc

    th = threading.Thread(target=_run, daemon=True)
    th.start()
    th.join(budget_s)
    if th.is_alive():
        _log(f"[eval] Foundry evaluation exceeded {budget_s/60:.0f}m (likely auth/credential "
             f"failures retrying inside the workers); abandoning it and using LLM-judge")
        return None
    if "error" in box:
        _log(f"[eval] Foundry evaluation failed ({box['error']}); falling back to LLM-judge")
        return None
    result = box.get("result")
    metrics = result.get("metrics", {}) if isinstance(result, dict) else {}
    rows_out = result.get("rows", []) if isinstance(result, dict) else []
    # The aggregate keys vary across azure-ai-evaluation versions ("groundedness.groundedness",
    # "groundedness.gpt_groundedness", ...) and can be NaN when individual rows fail, which silently
    # produced an all-zero report. Log what came back, then extract defensively.
    _log(f"[eval] Foundry aggregate metrics: {json.dumps(metrics, default=str)[:600]}")

    def _num(v):
        try:
            f = float(v)
        except (TypeError, ValueError):
            return None
        return None if f != f else f          # drop NaN

    out = {}
    for m in FOUNDRY_METRICS:
        cands = [_num(v) for k, v in metrics.items() if m in k.lower()]
        val = next((c for c in cands if c is not None), None)
        if val is None and rows_out:
            # fall back to averaging the per-row scores (outputs.<evaluator>.<metric>)
            per_row = [_num(rv) for r in rows_out for rk, rv in r.items() if m in rk.lower()]
            per_row = [c for c in per_row if c is not None]
            if per_row:
                val = statistics.mean(per_row)
                _log(f"[eval] {m}: aggregate missing, averaged {len(per_row)} per-row scores")
        if val is not None:
            out[m] = val
    if not out:
        _log("[eval] Foundry returned no usable metric values; falling back to LLM-judge")
        return None
    return out


def evaluate_llm_judge(results_jsonl: str, judge_endpoint: str, judge_deployment: str):
    client = _client(judge_endpoint)
    rows = [json.loads(l) for l in Path(results_jsonl).read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if r.get("response")]

    def _judge(row: dict) -> dict | None:
        if _out_of_time():
            return None
        prompt = ("Rate the ANSWER to the QUESTION 1-5 (integers) for relevance, coherence, fluency. "
                  "Reply ONLY JSON: {\"relevance\":n,\"coherence\":n,\"fluency\":n}.\n\n"
                  f"QUESTION:\n{row['query']}\n\nANSWER:\n{row['response']}")
        resp, err = _call_with_retry(
            lambda: client.chat.completions.create(model=judge_deployment,
                                                   messages=[{"role": "user", "content": prompt}]))
        if err is not None:
            return None
        try:
            txt = (resp.choices[0].message.content or "").strip()
            return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
        except Exception:  # noqa: BLE001
            return None

    print(f"[judge] scoring {len(rows)} responses with concurrency={CONCURRENCY}")
    prog = _Progress(f"judge[{judge_deployment}]", len(rows))
    acc = {m: [] for m in ("relevance", "coherence", "fluency")}
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
        for j in pool.map(_judge, rows):
            prog.tick()
            if not j:
                continue
            for m in acc:
                if isinstance(j.get(m), (int, float)):
                    acc[m].append(float(j[m]))
    return {m: (statistics.mean(v) if v else 0.0) for m, v in acc.items()}


def latency_stats(timing: dict):
    vals = [v for v in timing.values() if not v.get("skipped")] if timing else []
    lat = [v["latency_ms"] for v in vals]
    toks = [v.get("output_tokens", 0) for v in vals]
    p95 = statistics.quantiles(lat, n=20)[-1] if len(lat) > 1 else (lat[0] if lat else 0.0)
    errs = [v["error"] for v in timing.values() if v.get("error")] if timing else []
    skipped = sum(1 for v in timing.values() if v.get("skipped")) if timing else 0
    return {"p50_latency_ms": statistics.median(lat) if lat else 0.0, "p95_latency_ms": p95,
            "avg_output_tokens": statistics.mean(toks) if toks else 0.0,
            "errors": len(errs), "sample_error": errs[0] if errs else "", "skipped": skipped}


# --------------------------------------------------------------------------- report / gate
def write_report(path, current, candidate, cur_q, cand_q, cur_l, cand_l, n, use_foundry, outdir):
    metrics = sorted(set(cur_q) | set(cand_q))
    lines = [
        f"# Model evaluation report — {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}", "",
        f"Golden set: **{n}** cases · evaluator: "
        f"**{'Azure AI Foundry Evaluation' if use_foundry else 'LLM-as-judge (fallback)'}**.", "",
        f"Response datasets: `{outdir}/current-results.jsonl`, `{outdir}/candidate-results.jsonl`.", "",
        f"| Metric | Current `{current}` | Candidate `{candidate}` | Δ |",
        "|--------|------|------|---|",
    ]
    for m in metrics:
        a, b = cur_q.get(m, 0.0), cand_q.get(m, 0.0)
        lines.append(f"| {m} | {a:.2f} | {b:.2f} | {b - a:+.2f} |")
    lines += [
        f"| p50 latency (ms) | {cur_l['p50_latency_ms']:.0f} | {cand_l['p50_latency_ms']:.0f} | {cand_l['p50_latency_ms']-cur_l['p50_latency_ms']:+.0f} |",
        f"| p95 latency (ms) | {cur_l['p95_latency_ms']:.0f} | {cand_l['p95_latency_ms']:.0f} | {cand_l['p95_latency_ms']-cur_l['p95_latency_ms']:+.0f} |",
        f"| avg output tokens | {cur_l['avg_output_tokens']:.0f} | {cand_l['avg_output_tokens']:.0f} | {cand_l['avg_output_tokens']-cur_l['avg_output_tokens']:+.0f} |",
        f"| errors | {cur_l['errors']} | {cand_l['errors']} | {cand_l['errors']-cur_l['errors']:+d} |", "",
    ]
    for label, stats in (("current", cur_l), ("candidate", cand_l)):
        if stats.get("errors") and stats.get("sample_error"):
            lines += [f"> ⚠️ **{label}**: {stats['errors']} failed call(s). Example error: "
                      f"`{stats['sample_error'][:300]}`", ""]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_regressions(cur_q, cand_q, cand_l, kpi_path, allowed):
    breaches, notes = 0, []
    try:
        import yaml  # type: ignore
        kpi = yaml.safe_load(Path(kpi_path).read_text(encoding="utf-8"))
        thr, op = kpi.get("metrics", {}), kpi.get("operational", {})
    except Exception:  # noqa: BLE001
        thr, op = {}, {}
    for m, cfg in thr.items():
        if m not in cand_q:
            continue
        if "min" in cfg and cand_q[m] < cfg["min"]:
            breaches += 1
            notes.append(f"{m} {cand_q[m]:.2f} < min {cfg['min']}")
        if "max_regression" in cfg and (cur_q.get(m, 0) - cand_q[m]) > cfg["max_regression"]:
            breaches += 1
            notes.append(f"{m} regressed {cur_q.get(m,0):.2f}->{cand_q[m]:.2f}")
    if op.get("p95_latency_ms", {}).get("max") and cand_l["p95_latency_ms"] > op["p95_latency_ms"]["max"]:
        breaches += 1
        notes.append(f"p95 {cand_l['p95_latency_ms']:.0f}ms > max {op['p95_latency_ms']['max']}")
    return breaches, notes


def main() -> int:
    global CONCURRENCY
    ap = argparse.ArgumentParser(description="Generic two-stage current-vs-candidate evaluation.")
    ap.add_argument("--golden", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--current-endpoint", required=True)
    ap.add_argument("--candidate-endpoint", required=True)
    ap.add_argument("--current-cmd", default="", help="optional runner for current (honours breaking-change APIs)")
    ap.add_argument("--candidate-cmd", default="", help="optional runner for candidate (e.g. the *_modernized app)")
    ap.add_argument("--judge", default=os.environ.get("JUDGE_DEPLOYMENT", ""))
    ap.add_argument("--judge-endpoint", default="")
    ap.add_argument("--kpi", default=".github/workflows/lifecycle/config/kpi.yml")
    ap.add_argument("--use-foundry", default="true")
    ap.add_argument("--report", required=True)
    ap.add_argument("--outdir", default="eval/out")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--concurrency", type=int, default=CONCURRENCY,
                    help="parallel in-flight calls (default 20, or EVAL_CONCURRENCY)")
    ap.add_argument("--allowed-regressions", type=int, default=0)
    a = ap.parse_args()

    CONCURRENCY = max(1, a.concurrency)
    use_foundry = str(a.use_foundry).lower() in ("1", "true", "yes", "on")
    judge_ep = a.judge_endpoint or a.candidate_endpoint
    judge = a.judge or a.candidate
    rows = load_golden(a.golden, a.limit)
    _log(f"grading {len(rows)} cases: current={a.current} vs candidate={a.candidate} "
         f"(foundry={use_foundry}, concurrency={CONCURRENCY}, deadline={DEADLINE_MIN:.0f}m)")

    cur_jsonl = f"{a.outdir}/current-results.jsonl"
    cand_jsonl = f"{a.outdir}/candidate-results.jsonl"
    _log("STAGE 1/2 collect — invoking both models over the golden set")
    cur_t = collect(a.golden, a.current, a.current_endpoint, rows, a.current_cmd, cur_jsonl)
    cand_t = collect(a.golden, a.candidate, a.candidate_endpoint, rows, a.candidate_cmd, cand_jsonl)
    _log("STAGE 1/2 collect — done")

    _log(f"STAGE 2/2 evaluate — {'Azure AI Foundry' if use_foundry else 'LLM-judge'} "
         f"(~{4*len(rows)} judge calls per model with Foundry)")
    if use_foundry:
        cur_q = evaluate_foundry(cur_jsonl, judge_ep, judge)
        if cur_q is None:
            use_foundry = False
        else:
            _log("evaluate — current model scored")
    if use_foundry:
        cand_q = evaluate_foundry(cand_jsonl, judge_ep, judge) or {}
        _log("evaluate — candidate model scored")
    else:
        cur_q = evaluate_llm_judge(cur_jsonl, judge_ep, judge)
        cand_q = evaluate_llm_judge(cand_jsonl, judge_ep, judge)
    _log("STAGE 2/2 evaluate — done")

    cur_l, cand_l = latency_stats(cur_t), latency_stats(cand_t)
    write_report(a.report, a.current, a.candidate, cur_q, cand_q, cur_l, cand_l, len(rows), use_foundry, a.outdir)
    breaches, notes = check_regressions(cur_q, cand_q, cand_l, a.kpi, a.allowed_regressions)
    with open(a.report, "a", encoding="utf-8") as fh:
        fh.write(f"\n**Regression gate:** {'PASS' if breaches <= a.allowed_regressions else 'FAIL'} "
                 f"({breaches} breach(es)){' - ' + '; '.join(notes) if notes else ''}\n")
    print(f"report -> {a.report}; breaches={breaches}")
    return 1 if breaches > a.allowed_regressions else 0


if __name__ == "__main__":
    raise SystemExit(main())
