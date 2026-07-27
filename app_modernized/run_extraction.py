"""CLI: run the extraction agent over the dossiers / golden set.

Examples:
  # run the app on its baseline model (gpt-5) over all golden cases
  python -m app_modernized.run_extraction --golden eval/golden_dataset.jsonl --out out/predictions.jsonl

  # run a single document
  python -m app_modernized.run_extraction --doc data/documents/DOC-001.md
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path

from .config import ROOT, load_settings
from .extractor import build_agent, extract_document


async def _run(args: argparse.Namespace) -> int:
    settings = load_settings()
    model = args.model or settings.model
    agent = build_agent(settings, model=model)
    print(f"model={model}  endpoint={settings.endpoint}")

    rows: list[dict] = []
    if args.doc:
        text = Path(args.doc).read_text(encoding="utf-8")
        rows.append({"id": Path(args.doc).stem, "context": text})
    else:
        golden = Path(args.golden)
        with golden.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    rows.append({"id": r["id"], "context": r["context"]})
                if args.limit and len(rows) >= args.limit:
                    break

    preds: list[dict] = []
    for r in rows:
        t0 = time.perf_counter()
        try:
            value = await extract_document(agent, r["context"])
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            preds.append({"id": r["id"], "model": model, "latency_ms": latency_ms,
                          "prediction": value.model_dump(mode="json")})
            print(f"  {r['id']}: ok ({latency_ms} ms)")
        except Exception as exc:  # noqa: BLE001 — record and continue
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            preds.append({"id": r["id"], "model": model, "latency_ms": latency_ms, "error": str(exc)})
            print(f"  {r['id']}: ERROR {exc}")

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8") as f:
            for p in preds:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
        print(f"wrote {len(preds)} predictions -> {out}")
    else:
        print(json.dumps(preds, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the landed-cost extraction agent.")
    ap.add_argument("--golden", default=str(ROOT / "eval" / "golden_dataset.jsonl"))
    ap.add_argument("--doc", help="run a single document instead of the golden set")
    ap.add_argument("--model", help="override the deployment name (default: app baseline)")
    ap.add_argument("--out", help="write predictions to this JSONL file")
    ap.add_argument("--limit", type=int, default=0, help="limit number of cases")
    return asyncio.run(_run(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
