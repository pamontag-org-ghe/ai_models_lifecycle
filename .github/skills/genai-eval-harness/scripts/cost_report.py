"""Token-cost comparison between the CURRENT and the CANDIDATE model (application-agnostic).

The question this section must answer is **"how much more (or less) does one request cost after the
migration?"** — not "what did the whole subscription spend". Subscription-level Cost Management
totals mix in every unrelated service (Defender, App Service, networking, ...) and are useless for a
model-migration decision, so this script works from the ACTUAL token usage measured during the
evaluation run (`eval/out/usage.json`, written by run_parallel_eval.py) and multiplies it by the
per-1K-token unit prices of the two models.

Unit prices are resolved in this order:
  1. `--prices` JSON file or the `pricing:` block of kpi.yml (explicit, auditable, offline);
  2. the public Azure Retail Prices API (no auth) when reachable;
  3. otherwise the section reports token usage only and states that prices were unavailable.

Usage:
  python cost_report.py --usage eval/out/usage.json \
    --kpi .github/workflows/lifecycle/config/kpi.yml \
    --append model-lifecycle/reports/eval-2026-01-01.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

RETAIL_API = "https://prices.azure.com/api/retail/prices"


def _load_prices_from_kpi(kpi_path: str) -> dict:
    try:
        import yaml  # type: ignore

        kpi = yaml.safe_load(Path(kpi_path).read_text(encoding="utf-8")) or {}
        return kpi.get("pricing", {}) or {}
    except Exception:  # noqa: BLE001
        return {}


def _retail_price(model: str, region: str) -> dict | None:
    """Best-effort lookup of input/output USD per 1K tokens from the public retail price list."""
    try:
        import urllib.parse
        import urllib.request

        flt = (f"serviceName eq 'Cognitive Services' and armRegionName eq '{region}' "
               f"and contains(meterName, '{model}')")
        url = f"{RETAIL_API}?$filter={urllib.parse.quote(flt)}"
        with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"[cost] retail price lookup failed for {model}: {exc}")
        return None
    inp = out = None
    for item in data.get("Items", []):
        meter = (item.get("meterName") or "").lower()
        price = item.get("retailPrice")
        if not isinstance(price, (int, float)):
            continue
        if inp is None and ("inp" in meter or "prompt" in meter):
            inp = float(price)
        if out is None and ("outp" in meter or "compl" in meter):
            out = float(price)
    return {"input_per_1k": inp or 0.0, "output_per_1k": out or 0.0} if (inp or out) else None


def _prices_for(model: str, overrides: dict, region: str) -> dict | None:
    if model in overrides:
        return overrides[model]
    return _retail_price(model, region)


def _cost(usage: dict, price: dict | None) -> float | None:
    if not price:
        return None
    i = price.get("input_per_1k") or 0.0
    o = price.get("output_per_1k") or 0.0
    return usage.get("avg_input_tokens", 0) / 1000 * i + usage.get("avg_output_tokens", 0) / 1000 * o


def _pct(cur, cand) -> str:
    return f"{(cand - cur) / cur * 100:+.0f}%" if cur else "n/a"


def main() -> int:
    ap = argparse.ArgumentParser(description="Append a per-token cost comparison to a report.")
    ap.add_argument("--usage", default="eval/out/usage.json")
    ap.add_argument("--kpi", default=".github/workflows/lifecycle/config/kpi.yml")
    ap.add_argument("--prices", default="",
                    help="optional JSON: {model: {input_per_1k, output_per_1k}}")
    ap.add_argument("--region", default="swedencentral")
    ap.add_argument("--append", required=True)
    a = ap.parse_args()

    try:
        usage = json.loads(Path(a.usage).read_text(encoding="utf-8"))
        cur_u, cand_u = usage["current"], usage["candidate"]
    except Exception as exc:  # noqa: BLE001
        print(f"[cost] usage file unreadable ({exc}); nothing to append")
        return 0

    overrides = _load_prices_from_kpi(a.kpi)
    if a.prices:
        try:
            overrides = {**overrides, **json.loads(Path(a.prices).read_text(encoding="utf-8"))}
        except Exception as exc:  # noqa: BLE001
            print(f"[cost] price override file unreadable: {exc}")

    cur_p = _prices_for(cur_u["model"], overrides, a.region)
    cand_p = _prices_for(cand_u["model"], overrides, a.region)

    lines = [
        "", "## Cost per request (token-based)", "",
        f"Measured over {cur_u.get('calls', 0)} evaluation calls per model.", "",
        f"| | Current `{cur_u['model']}` | Candidate `{cand_u['model']}` | Δ |",
        "|---|---|---|---|",
        f"| avg input tokens / request | {cur_u['avg_input_tokens']:.0f} | "
        f"{cand_u['avg_input_tokens']:.0f} | "
        f"{_pct(cur_u['avg_input_tokens'], cand_u['avg_input_tokens'])} |",
        f"| avg output tokens / request | {cur_u['avg_output_tokens']:.0f} | "
        f"{cand_u['avg_output_tokens']:.0f} | "
        f"{_pct(cur_u['avg_output_tokens'], cand_u['avg_output_tokens'])} |",
    ]

    cur_c, cand_c = _cost(cur_u, cur_p), _cost(cand_u, cand_p)
    if cur_c is not None and cand_c is not None:
        lines += [
            f"| USD / 1K input tokens | {cur_p.get('input_per_1k', 0):.5f} | "
            f"{cand_p.get('input_per_1k', 0):.5f} | "
            f"{_pct(cur_p.get('input_per_1k', 0), cand_p.get('input_per_1k', 0))} |",
            f"| USD / 1K output tokens | {cur_p.get('output_per_1k', 0):.5f} | "
            f"{cand_p.get('output_per_1k', 0):.5f} | "
            f"{_pct(cur_p.get('output_per_1k', 0), cand_p.get('output_per_1k', 0))} |",
            f"| **USD / request** | **{cur_c:.5f}** | **{cand_c:.5f}** | **{_pct(cur_c, cand_c)}** |",
            f"| USD / 1000 requests | {cur_c * 1000:.2f} | {cand_c * 1000:.2f} | "
            f"{_pct(cur_c, cand_c)} |",
            "",
            f"**Cost impact of the migration: {_pct(cur_c, cand_c)} per request.**",
        ]
    else:
        lines += [
            "",
            "_Unit prices unavailable (retail price API unreachable and no `pricing:` overrides in "
            "kpi.yml), so only token usage is reported. Add a `pricing:` block to kpi.yml with "
            "`input_per_1k` / `output_per_1k` per model to get USD figures._",
        ]

    Path(a.append).parent.mkdir(parents=True, exist_ok=True)
    with open(a.append, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"cost section appended -> {a.append}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
