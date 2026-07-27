"""The extraction agent using Azure OpenAI v1 client.

Modernized for GPT-5 reasoning deployments on Azure AI Foundry.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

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

SCHEMA_INSTRUCTIONS = (
    "Return one JSON object that strictly matches this JSON schema. "
    "Use exactly these field names and enum values:\n"
    f"{json.dumps(ShipmentExtraction.model_json_schema(), ensure_ascii=True)}"
)


@dataclass
class ExtractionAgent:
    client: OpenAI
    model: str


def build_agent(settings: Settings | None = None, *, model: str | None = None):
    """Create the extraction agent. `model` overrides the deployment."""
    settings = settings or load_settings()
    deployment = model or settings.model
    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(),
        "https://cognitiveservices.azure.com/.default",
    )
    client = OpenAI(
        api_key=token_provider(),
        base_url=f"{settings.endpoint.rstrip('/')}/openai/v1/",
    )
    return ExtractionAgent(client=client, model=deployment)


async def extract_document(agent: ExtractionAgent, document_text: str) -> ShipmentExtraction:
    """Run the agent over one dossier and return the parsed structured output."""
    result = agent.client.chat.completions.create(
        model=agent.model,
        messages=[
            {"role": "developer", "content": f"{INSTRUCTIONS}\n\n{SCHEMA_INSTRUCTIONS}"},
            {"role": "user", "content": document_text},
        ],
        response_format={"type": "json_object"},
        max_completion_tokens=4000,
        reasoning_effort="minimal",
    )
    content = result.choices[0].message.content or ""
    if not content.strip():
        raise ValueError("model did not return content")
    return ShipmentExtraction.model_validate_json(content)
