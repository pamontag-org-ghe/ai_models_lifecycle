"""Phase 5 harness — parallel evaluation of CURRENT vs CANDIDATE model.

Runs both deployments over the golden set, grades each field against the known
ground truth (numbers within tolerance, enums/booleans exact), and writes a
Markdown regression report. Exit code is non-zero if the candidate regresses
beyond `config/kpi.yml` tolerance (feeds Gate 5).

Usage:
  python -m eval.run_parallel_eval \
    --golden eval/golden_dataset.jsonl \
    --current gpt-4.1-gs --candidate gpt-5.1 \
    --report reports/eval-$(date +%F).md
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from datetime import date
from pathlib import Path

from app.config import ROOT, load_settings
from app.extractor import build_agent, extract_document

MONEY_FIELDS = {
    "total_actual_gross_kg", "total_volumetric_kg", "chargeable_weight_kg",
    "goods_value_eur", "freight_eur", "fuel_surcharge_eur", "security_surcharge_eur",
    "dangerous_goods_handling_eur", "duty_rate_pct", "duty_eur", "total_landed_cost_eur",
}
EXACT_FIELDS = {
    "shipment_ref", "destination_country", "destination_zone", "incoterm",
    "risk_transfer_point", "requires_dangerous_goods_declaration",
}
ABS_TOL = 0.5   # EUR / kg
REL_TOL = 0.01  # 1%


def _num_ok(exp: float, got) -> bool:
    try:
        got = float(got)
    except (TypeError, ValueError):
        return False
    return abs(exp - got) <= max(ABS_TOL, abs(exp) * REL_TOL)


def grade(expected: dict, pred: dict | None) -> tuple[int, int, list[str]]:
    """Return (passed_fields, total_fields, failed_field_names)."""
    total = len(MONEY_FIELDS) + len(EXACT_FIELDS)
    if not pred:
        return 0, total, ["<no prediction>"]
    passed, failed = 0, []
    for f in EXACT_FIELDS:
        if str(pred.get(f)).lower() == str(expected[f]).lower():
            passed += 1
        else:
            failed.append(f)
    for f in MONEY_FIELDS:
        if _num_ok(float(expected[f]), pred.get(f)):
            passed += 1
        else:
            failed.append(f)
    return passed, total, failed


async def run_model(model: str, rows: list[dict]) -> list[dict]:
    settings = load_settings()
    agent = build_agent(settings, model=model)
    results = []
    for r in rows:
        t0 = time.perf_counter()
        try:
            value = await extract_document(agent, r["context"])
            results.append({"id": r["id"], "latency_ms": (time.perf_counter() - t0) * 1000,
                            "prediction": value.model_dump(mode="json")})
        except Exception as exc:  # noqa: BLE001
            results.append({"id": r["id"], "latency_ms": (time.perf_counter() - t0) * 1000,
                            "error": str(exc)})
    return results


def summarise(rows: list[dict], results: list[dict]) -> dict:
    by_id = {x["id"]: x for x in results}
    per_case, exact_pass, latencies = [], 0, []
    for r in rows:
        res = by_id.get(r["id"], {})
        pred = res.get("prediction")
        passed, total, failed = grade(r["expected"], pred)
        case_ok = passed == total
        exact_pass += int(case_ok)
        latencies.append(res.get("latency_ms", 0.0))
        per_case.append({"id": r["id"], "passed": passed, "total": total,
                         "ok": case_ok, "failed": failed, "error": res.get("error")})
    n = len(rows)
    return {
        "n": n,
        "case_accuracy": exact_pass / n if n else 0.0,
        "field_accuracy": sum(c["passed"] for c in per_case) / sum(c["total"] for c in per_case),
        "p50_latency_ms": statistics.median(latencies) if latencies else 0.0,
        "p95_latency_ms": (statistics.quantiles(latencies, n=20)[-1] if len(latencies) > 1 else (latencies[0] if latencies else 0.0)),
        "per_case": per_case,
    }


def write_report(path: Path, current: str, candidate: str, cur: dict, cand: dict) -> None:
    regressions = [c["id"] for cur_c, c in zip(cur["per_case"], cand["per_case"]) if cur_c["ok"] and not c["ok"]]
    improvements = [c["id"] for cur_c, c in zip(cur["per_case"], cand["per_case"]) if not cur_c["ok"] and c["ok"]]
    lines = [
        f"# Model evaluation report — {date.today().isoformat()}",
        "",
        f"Golden set: **{cur['n']}** cases · task: freight landed-cost extraction (structured JSON).",
        "",
        "| Metric | Current `%s` | Candidate `%s` | Δ |" % (current, candidate),
        "|--------|---------------|-----------------|---|",
        f"| Case accuracy | {cur['case_accuracy']:.1%} | {cand['case_accuracy']:.1%} | {cand['case_accuracy']-cur['case_accuracy']:+.1%} |",
        f"| Field accuracy | {cur['field_accuracy']:.1%} | {cand['field_accuracy']:.1%} | {cand['field_accuracy']-cur['field_accuracy']:+.1%} |",
        f"| p50 latency (ms) | {cur['p50_latency_ms']:.0f} | {cand['p50_latency_ms']:.0f} | {cand['p50_latency_ms']-cur['p50_latency_ms']:+.0f} |",
        f"| p95 latency (ms) | {cur['p95_latency_ms']:.0f} | {cand['p95_latency_ms']:.0f} | {cand['p95_latency_ms']-cur['p95_latency_ms']:+.0f} |",
        "",
        f"**Regressions (current ok → candidate fail):** {len(regressions)} {regressions if regressions else ''}",
        f"**Improvements (current fail → candidate ok):** {len(improvements)} {improvements if improvements else ''}",
        "",
        "## Per-case failures (candidate)",
        "",
        "| case | passed/total | failed fields |",
        "|------|--------------|---------------|",
    ]
    for c in cand["per_case"]:
        if not c["ok"]:
            failed = ", ".join(c["failed"]) if not c["error"] else f"ERROR: {c['error']}"
            lines.append(f"| {c['id']} | {c['passed']}/{c['total']} | {failed} |")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


async def _main(args: argparse.Namespace) -> int:
    rows = [json.loads(l) for l in Path(args.golden).read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.limit:
        rows = rows[: args.limit]
    print(f"grading {len(rows)} cases: current={args.current} vs candidate={args.candidate}")

    cur_results, cand_results = await asyncio.gather(
        run_model(args.current, rows), run_model(args.candidate, rows)
    )
    cur, cand = summarise(rows, cur_results), summarise(rows, cand_results)

    report = Path(args.report or ROOT / "reports" / f"eval-{date.today().isoformat()}.md")
    write_report(report, args.current, args.candidate, cur, cand)
    print(f"current  : case={cur['case_accuracy']:.1%} field={cur['field_accuracy']:.1%}")
    print(f"candidate: case={cand['case_accuracy']:.1%} field={cand['field_accuracy']:.1%}")
    print(f"report -> {report}")

    regressions = sum(1 for a, b in zip(cur["per_case"], cand["per_case"]) if a["ok"] and not b["ok"])
    return 1 if regressions > args.allowed_regressions else 0


def main() -> int:
    settings = load_settings()
    ap = argparse.ArgumentParser(description="Parallel current-vs-candidate evaluation.")
    ap.add_argument("--golden", default=str(ROOT / "eval" / "golden_dataset.jsonl"))
    ap.add_argument("--current", default=settings.model)
    ap.add_argument("--candidate", required=True,
                    help="target deployment resolved & deployed by the pipeline (Phase 2)")
    ap.add_argument("--report")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--allowed-regressions", type=int, default=0)
    return asyncio.run(_main(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
