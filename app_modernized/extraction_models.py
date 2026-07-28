"""Typed schema for the landed-cost extraction task.

The agent must read a messy freight dossier (prose + tables, mixed units and
currencies) and return exactly this structure. Enums keep the graded fields
deterministic so the golden-set evaluation can compare them exactly.
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Incoterm(str, Enum):
    EXW = "EXW"
    FOB = "FOB"
    CIF = "CIF"
    DAP = "DAP"
    DDP = "DDP"


class Zone(str, Enum):
    A = "A"
    B = "B"
    C = "C"


class RiskTransferPoint(str, Enum):
    seller_premises = "seller_premises"
    on_board_vessel = "on_board_vessel"
    named_destination_unloading_pending = "named_destination_unloading_pending"
    named_destination_duties_paid = "named_destination_duties_paid"


# Incoterm -> where risk passes from seller to buyer (canonical, enum-constrained).
INCOTERM_RISK: dict[str, str] = {
    "EXW": RiskTransferPoint.seller_premises.value,
    "FOB": RiskTransferPoint.on_board_vessel.value,
    "CIF": RiskTransferPoint.on_board_vessel.value,
    "DAP": RiskTransferPoint.named_destination_unloading_pending.value,
    "DDP": RiskTransferPoint.named_destination_duties_paid.value,
}


class ShipmentExtraction(BaseModel):
    """Fundamental figures extracted and computed from one freight dossier."""

    shipment_ref: str = Field(description="Shipment reference code, e.g. SHP-2026-0142")
    destination_country: str = Field(description="Destination country name")
    destination_zone: Zone = Field(description="Freight zone A/B/C for the destination")
    incoterm: Incoterm = Field(description="Incoterm stated in the dossier")
    risk_transfer_point: RiskTransferPoint = Field(
        description="Where risk passes from seller to buyer, derived from the incoterm"
    )

    total_actual_gross_kg: float = Field(description="Sum of actual gross weight, normalised to kg")
    total_volumetric_kg: float = Field(description="Sum of volumetric weight, (LxWxH cm)/5000 per unit")
    chargeable_weight_kg: float = Field(
        description="max(actual, volumetric) rounded UP to the nearest 0.5 kg"
    )

    goods_value_eur: float = Field(description="Commercial value of goods in EUR (samples excluded)")
    freight_eur: float = Field(description="chargeable_weight_kg * zone rate")
    fuel_surcharge_eur: float = Field(description="18% of freight")
    security_surcharge_eur: float = Field(description="Flat security surcharge")
    dangerous_goods_handling_eur: float = Field(description="DG handling fee if hazmat, else 0")
    duty_rate_pct: float = Field(description="Customs duty rate for the commodity HS chapter")
    duty_eur: float = Field(description="Duty on goods value (0 under the de-minimis threshold)")
    total_landed_cost_eur: float = Field(
        description="goods + freight + fuel + security + DG handling + duty, in EUR"
    )

    requires_dangerous_goods_declaration: bool = Field(
        description="True if any line item carries a UN dangerous-goods number"
    )
