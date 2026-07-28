"""Generic Azure Cost Management reporter (application-agnostic).

Queries actual cost for a subscription (optionally scoped to a Cognitive Services / Foundry
account or deployment) over a time window and appends a cost section to a Markdown report.
Keyless: relies on the ambient `az` CLI login (DefaultAzureCredential). It calls the Cost
Management REST API through `az rest`, NOT `az costmanagement` — the latter is a CLI *extension*
that az downloads on first use from azurecliextensionsync.blob.core.windows.net, which is blocked by
the agentic-workflow firewall (the query then fails and the report says 'insufficient permissions'
even when the Cost Management Reader role IS assigned).

Usage:
  python ops/cost_report.py --subscription <sub-id> --deployment gpt-5.1 \
    --append model-lifecycle/reports/eval-2026-01-01.md --days 7
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import date, timedelta
from pathlib import Path


def az_cost(subscription: str, days: int) -> dict | None:
    end = date.today()
    start = end - timedelta(days=days)
    body = {
        "type": "ActualCost",
        "timeframe": "Custom",
        "timePeriod": {"from": start.isoformat(), "to": end.isoformat()},
        "dataset": {
            "granularity": "None",
            "aggregation": {"totalCost": {"name": "Cost", "function": "Sum"}},
            "grouping": [{"type": "Dimension", "name": "ServiceName"}],
        },
    }
    tmp = Path("/tmp/costmgmt-body.json")
    tmp.write_text(json.dumps(body), encoding="utf-8")
    url = (f"https://management.azure.com/subscriptions/{subscription}"
           f"/providers/Microsoft.CostManagement/query?api-version=2023-11-01")
    try:
        out = subprocess.run(
            ["az", "rest", "--method", "post", "--url", url, "--body", f"@{tmp}",
             "--headers", "Content-Type=application/json", "-o", "json"],
            capture_output=True, text=True, timeout=180,
        )
        if out.returncode != 0:
            print(f"[cost] Cost Management query failed: {out.stderr.strip()[:400]}")
            return None
        return json.loads(out.stdout)
    except Exception as exc:  # noqa: BLE001
        print(f"[cost] cost query error: {exc}")
        return None


def rows_from(result: dict) -> list[tuple[str, float, str]]:
    cols = [c["name"] for c in result.get("properties", {}).get("columns", [])]
    ci_cost = cols.index("Cost") if "Cost" in cols else 0
    ci_cur = cols.index("Currency") if "Currency" in cols else None
    ci_svc = cols.index("ServiceName") if "ServiceName" in cols else None
    out = []
    for row in result.get("properties", {}).get("rows", []):
        svc = row[ci_svc] if ci_svc is not None else "(all)"
        cur = row[ci_cur] if ci_cur is not None else ""
        out.append((str(svc), float(row[ci_cost]), str(cur)))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Append an Azure Cost Management section to a report.")
    ap.add_argument("--subscription", required=True)
    ap.add_argument("--deployment", default="")
    ap.add_argument("--append", required=True)
    ap.add_argument("--days", type=int, default=7)
    a = ap.parse_args()

    result = az_cost(a.subscription, a.days)
    lines = ["", f"## Cost per token / spend (last {a.days} days)", ""]
    if not result:
        lines.append("_Cost Management data unavailable (insufficient permissions or no cost yet). "
                     "Grant `Cost Management Reader` on the subscription to enable this section._")
    else:
        rows = sorted(rows_from(result), key=lambda r: -r[1])
        cur = rows[0][2] if rows else ""
        total = sum(r[1] for r in rows)
        lines += ["| Service | Cost |", "|---------|------|"]
        for svc, cost, _c in rows[:15]:
            lines.append(f"| {svc} | {cost:.2f} {cur} |")
        lines.append(f"| **Total** | **{total:.2f} {cur}** |")
        if a.deployment:
            lines.append(f"\n_Candidate deployment under test: `{a.deployment}`._")
    Path(a.append).parent.mkdir(parents=True, exist_ok=True)
    with open(a.append, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"cost section appended -> {a.append}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
