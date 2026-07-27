"""Generate 50 mock freight "landed-cost" dossiers + a golden evaluation set.

Each dossier is deliberately messy: prose with the incoterm buried in it, a
line-items table with MIXED units (kg/g/lb, cm/mm/in) and MIXED currencies, some
zero-value sample lines, and an embedded rulebook ("handbook") so the task is
pure in-context reasoning (fair for any model). The ground-truth answer is
computed here in Python with the exact same rules, so the golden set has known
correct values for regression testing.

Run:  python app/generate_documents.py
Outputs:
  data/documents/DOC-XXX.md      (50 dossiers)
  eval/golden_dataset.jsonl      (50 rows: id, document_path, query, context, expected)
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "data" / "documents"
GOLDEN = ROOT / "eval" / "golden_dataset.jsonl"

SEED = 42
N_DOCS = 50

# --- reference tables (embedded in every dossier so it is self-contained) ---
FX_TO_EUR = {"EUR": 1.00, "USD": 0.92, "GBP": 1.17, "CHF": 1.03}
ZONE_RATE = {"A": 4.20, "B": 5.75, "C": 7.10}  # EUR per chargeable kg
ZONE_OF_COUNTRY = {
    "France": "A", "Germany": "A", "Netherlands": "A", "Belgium": "A",
    "United States": "B", "United Kingdom": "B", "Switzerland": "B",
    "Japan": "C", "Singapore": "C", "Brazil": "C", "India": "C",
}
FUEL_PCT = 0.18
SECURITY_FLAT = 35.0
DG_HANDLING = 120.0
DE_MINIMIS_EUR = 150.0
VOLUMETRIC_DIVISOR = 5000.0

COMMODITIES = [
    # (name, hs_chapter, duty_rate_pct)
    ("men's cotton jackets", "62", 12.0),
    ("industrial servo motors", "85", 2.5),
    ("laboratory spectrometers", "90", 3.7),
    ("oak office desks", "94", 5.6),
    ("skincare serum sets", "33", 6.5),
]

INCOTERMS = ["EXW", "FOB", "CIF", "DAP", "DDP"]
INCOTERM_RISK = {
    "EXW": "seller_premises",
    "FOB": "on_board_vessel",
    "CIF": "on_board_vessel",
    "DAP": "named_destination_unloading_pending",
    "DDP": "named_destination_duties_paid",
}
INCOTERM_PHRASE = {
    "EXW": "Ex Works — collection from our warehouse dock; the buyer assumes all onward transit risk.",
    "FOB": "Free On Board — risk passes once the goods are loaded on board the vessel at the port of loading.",
    "CIF": "Cost, Insurance and Freight — we cover carriage and insurance to destination, but risk passes on board at loading.",
    "DAP": "Delivered At Place — we carry the goods to the named destination, ready for unloading by the consignee.",
    "DDP": "Delivered Duty Paid — we deliver to the named destination with all import duties settled by us.",
}

WEIGHT_UNITS = ["kg", "g", "lb"]
DIM_UNITS = ["cm", "mm", "in"]

SHIPPERS = ["Aurora Logistics S.p.A.", "Meridian Freight Srl", "Corso Export Partners", "Lombardia Cargo Group"]
CONSIGNEES = ["Northwind Trading", "BlueHarbor Retail", "Kestrel Distribution", "Vantage Imports Ltd"]


def to_kg(value: float, unit: str) -> float:
    return {"kg": value, "g": value / 1000.0, "lb": value * 0.45359237}[unit]


def to_cm(value: float, unit: str) -> float:
    return {"cm": value, "mm": value / 10.0, "in": value * 2.54}[unit]


def round2(x: float) -> float:
    return round(x + 1e-9, 2)


def ceil_half(x: float) -> float:
    return math.ceil(x * 2 - 1e-9) / 2.0


def build_doc(i: int, rng: random.Random) -> tuple[str, dict]:
    ref = f"SHP-2026-{1000 + i:04d}"
    dest = rng.choice(list(ZONE_OF_COUNTRY))
    zone = ZONE_OF_COUNTRY[dest]
    incoterm = rng.choice(INCOTERMS)
    commodity, hs, duty_rate = rng.choice(COMMODITIES)
    hazmat = rng.random() < 0.28  # ~28% carry a dangerous good
    shipper = rng.choice(SHIPPERS)
    consignee = rng.choice(CONSIGNEES)

    n_lines = rng.randint(2, 5)
    lines = []
    total_actual = 0.0
    total_vol = 0.0
    goods_eur = 0.0
    for ln in range(n_lines):
        qty = rng.randint(1, 40)
        w_unit = rng.choice(WEIGHT_UNITS)
        d_unit = rng.choice(DIM_UNITS)
        # raw unit weight in its own unit
        base_kg = round(rng.uniform(0.4, 14.0), 2)
        if w_unit == "g":
            raw_w = round(base_kg * 1000, 0)
        elif w_unit == "lb":
            raw_w = round(base_kg / 0.45359237, 2)
        else:
            raw_w = base_kg
        # raw dims in their own unit
        l_cm, w_cm, h_cm = (round(rng.uniform(8, 70), 1) for _ in range(3))
        if d_unit == "mm":
            rl, rw, rh = l_cm * 10, w_cm * 10, h_cm * 10
        elif d_unit == "in":
            rl, rw, rh = round(l_cm / 2.54, 1), round(w_cm / 2.54, 1), round(h_cm / 2.54, 1)
        else:
            rl, rw, rh = l_cm, w_cm, h_cm
        cur = rng.choice(list(FX_TO_EUR))
        unit_value = round(rng.uniform(5, 320), 2)
        is_sample = rng.random() < 0.18

        # normalised contributions
        actual_kg = qty * to_kg(raw_w, w_unit)
        vol_kg = qty * (to_cm(rl, d_unit) * to_cm(rw, d_unit) * to_cm(rh, d_unit)) / VOLUMETRIC_DIVISOR
        total_actual += actual_kg
        total_vol += vol_kg
        if not is_sample:
            goods_eur += qty * unit_value * FX_TO_EUR[cur]

        desc = f"{commodity} (batch {ln + 1})" + (" — SAMPLE, no commercial value" if is_sample else "")
        lines.append(
            {
                "desc": desc,
                "qty": qty,
                "raw_w": raw_w,
                "w_unit": w_unit,
                "dims": (rl, rw, rh),
                "d_unit": d_unit,
                "unit_value": unit_value,
                "cur": cur,
                "sample": is_sample,
            }
        )

    total_actual = round2(total_actual)
    total_vol = round2(total_vol)
    chargeable = ceil_half(max(total_actual, total_vol))
    goods_eur = round2(goods_eur)
    freight = round2(chargeable * ZONE_RATE[zone])
    fuel = round2(FUEL_PCT * freight)
    security = SECURITY_FLAT
    dg = DG_HANDLING if hazmat else 0.0
    duty = 0.0 if goods_eur < DE_MINIMIS_EUR else round2(duty_rate / 100.0 * goods_eur)
    total = round2(goods_eur + freight + fuel + security + dg + duty)

    expected = {
        "shipment_ref": ref,
        "destination_country": dest,
        "destination_zone": zone,
        "incoterm": incoterm,
        "risk_transfer_point": INCOTERM_RISK[incoterm],
        "total_actual_gross_kg": total_actual,
        "total_volumetric_kg": total_vol,
        "chargeable_weight_kg": chargeable,
        "goods_value_eur": goods_eur,
        "freight_eur": freight,
        "fuel_surcharge_eur": fuel,
        "security_surcharge_eur": security,
        "dangerous_goods_handling_eur": dg,
        "duty_rate_pct": duty_rate,
        "duty_eur": duty,
        "total_landed_cost_eur": total,
        "requires_dangerous_goods_declaration": hazmat,
    }

    # ---- render the messy dossier ----
    un_number = f"UN{rng.randint(1000, 3500)}" if hazmat else None
    rows = ["| # | description | qty | unit weight | dimensions (LxWxH) | unit value |",
            "|---|-------------|-----|-------------|--------------------|------------|"]
    for k, l in enumerate(lines, 1):
        rl, rw, rh = l["dims"]
        rows.append(
            f"| {k} | {l['desc']} | {l['qty']} | {l['raw_w']} {l['w_unit']} | "
            f"{rl}x{rw}x{rh} {l['d_unit']} | {l['unit_value']} {l['cur']} |"
        )
    table = "\n".join(rows)

    hazmat_note = (
        f"\n> **Handling note:** consignment includes a regulated dangerous good ({un_number}). "
        "Follow ADR/IATA packing and declaration requirements.\n"
        if hazmat
        else "\n> **Handling note:** no dangerous goods declared for this consignment.\n"
    )

    doc = f"""# Freight Landed-Cost Dossier — {ref}

**Shipper:** {shipper}  ·  **Consignee:** {consignee}
**Origin:** Italy  →  **Destination:** {dest}
**Commodity family:** {commodity} (HS chapter {hs})

## Commercial terms
{INCOTERM_PHRASE[incoterm]}
{hazmat_note}
## Line items
{table}

> Note: units are recorded exactly as provided by the origin desk and are **not** normalised.
> Lines flagged *SAMPLE* have no commercial value and must be excluded from the goods value,
> but they still count towards weight.

## Tariff & Conversion Handbook (applies to this dossier)
- **Volumetric weight** per unit = (L × W × H in **cm**) ÷ 5000. Convert mm→cm (÷10) and in→cm (×2.54) first.
- **Weight normalisation**: g→kg (÷1000), lb→kg (×0.45359237).
- **Chargeable weight** = max(total actual gross kg, total volumetric kg), **rounded up to the nearest 0.5 kg**.
- **FX to EUR**: USD ×0.92 · GBP ×1.17 · CHF ×1.03 · EUR ×1.00.
- **Freight** = chargeable weight × zone rate. Zone rates (EUR/kg): A 4.20 · B 5.75 · C 7.10.
  Zones: A = France, Germany, Netherlands, Belgium; B = United States, United Kingdom, Switzerland;
  C = Japan, Singapore, Brazil, India.
- **Fuel surcharge** = 18% of freight. **Security surcharge** = flat €35 per shipment.
- **Dangerous goods handling** = €120 if any line carries a UN number, else €0.
- **Customs duty**: rate by HS chapter — 62 apparel 12.0% · 85 machinery 2.5% · 90 instruments 3.7% ·
  94 furniture 5.6% · 33 cosmetics 6.5%. **De-minimis**: if goods value < €150, duty = €0.
- **Total landed cost** = goods value + freight + fuel + security + DG handling + duty.

## Task
Extract and compute the fundamental landed-cost figures for **{ref}** and return them as JSON.
"""
    return doc, expected


def main() -> None:
    rng = random.Random(SEED)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)

    query = (
        "Read the freight dossier and return the extracted, computed landed-cost figures as JSON, "
        "strictly following the Tariff & Conversion Handbook in the document. Normalise all units and "
        "currencies. Exclude SAMPLE lines from the goods value but include them in weight."
    )

    with GOLDEN.open("w", encoding="utf-8") as gf:
        for i in range(1, N_DOCS + 1):
            doc, expected = build_doc(i, rng)
            doc_path = DOCS_DIR / f"DOC-{i:03d}.md"
            doc_path.write_text(doc, encoding="utf-8")
            row = {
                "id": f"DOC-{i:03d}",
                "document_path": str(doc_path.relative_to(ROOT)).replace("\\", "/"),
                "query": query,
                "context": doc,
                "expected": expected,
            }
            gf.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"generated {N_DOCS} dossiers in {DOCS_DIR.relative_to(ROOT)}")
    print(f"wrote golden set -> {GOLDEN.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
