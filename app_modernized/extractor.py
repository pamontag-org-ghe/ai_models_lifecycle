"""The extraction agent, built on Microsoft Agent Framework.

Modernized target model: **gpt-5** (see config). The agent reads one freight
dossier and returns a `ShipmentExtraction` via structured output.
"""
from __future__ import annotations

from agent_framework.azure import AzureOpenAIResponsesClient
from azure.identity import DefaultAzureCredential

from .config import Settings, load_settings
from .extraction_models import ShipmentExtraction

INSTRUCTIONS = (
    "You are a customs & freight landed-cost analyst. You receive ONE freight dossier "
    "containing prose and a line-items table with MIXED units and currencies, plus an "
    "embedded 'Tariff & Conversion Handbook'. Apply the handbook rules exactly:\n"
    "1. Normalise every weight to kg (g/1000, lb x0.45359237) and every dimension to cm "
    "(mm/10, in x2.54).\n"
    "2. Volumetric weight per unit = (L x W x H in cm)/5000, multiplied by quantity.\n"
    "3. Chargeable weight = max(total actual gross kg, total volumetric kg), rounded UP "
    "to the nearest 0.5 kg.\n"
    "4. Goods value in EUR: convert with the handbook FX rates and EXCLUDE lines marked "
    "SAMPLE (they still count towards weight).\n"
    "5. Freight = chargeable weight x zone rate; fuel = 18% of freight; security = flat 35; "
    "DG handling = 120 only if a UN number is present; duty by HS chapter with a 150 EUR "
    "de-minimis; total landed cost = goods + freight + fuel + security + DG + duty.\n"
    "Derive the risk transfer point from the incoterm. Return ONLY the structured result; "
    "round monetary values to 2 decimals."
)


def build_agent(settings: Settings | None = None, *, model: str | None = None):
    """Create the extraction agent. `model` overrides the deployment (eval harness)."""
    settings = settings or load_settings()
    credential = DefaultAzureCredential()
    client = AzureOpenAIResponsesClient(
        endpoint=settings.endpoint,
        deployment_name=model or settings.model,
        credential=credential,
    )
    make = getattr(client, "create_agent", None) or client.as_agent
    return make(name="LandedCostExtractor", instructions=INSTRUCTIONS)


async def extract_document(agent, document_text: str) -> ShipmentExtraction:
    """Run the agent over one dossier and return the parsed structured output."""
    result = await agent.run(
        document_text,
        options={
            "response_format": ShipmentExtraction,
            "max_output_tokens": 1600,
            "reasoning": {"effort": "minimal"},
        },
    )
    if result.value is None:
        raise ValueError(f"model did not return structured output: {result.text[:300]}")
    return result.value
