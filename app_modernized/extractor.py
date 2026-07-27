"""The extraction agent, built on the Azure OpenAI v1 Responses API.

Modernized target model: **gpt-5** (see config). The agent reads one freight
dossier and returns a `ShipmentExtraction` via structured output.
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


@dataclass(frozen=True)
class ExtractionAgent:
    client: OpenAI
    model: str
    instructions: str


def build_agent(settings: Settings | None = None, *, model: str | None = None):
    """Create the extraction agent. `model` overrides the deployment (eval harness)."""
    settings = settings or load_settings()
    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(),
        "https://cognitiveservices.azure.com/.default",
    )
    client = OpenAI(
        api_key=token_provider(),
        base_url=f"{settings.endpoint.rstrip('/')}/openai/v1/",
    )
    return ExtractionAgent(
        client=client,
        model=model or settings.model,
        instructions=INSTRUCTIONS,
    )


def _response_text(response) -> str:
    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text

    parts: list[str] = []
    for item in getattr(response, "output", []) or []:
        for content in getattr(item, "content", []) or []:
            text = getattr(content, "text", None)
            if isinstance(text, str) and text.strip():
                parts.append(text)
    return "\n".join(parts).strip()


async def extract_document(agent, document_text: str) -> ShipmentExtraction:
    """Run the agent over one dossier and return the parsed structured output."""
    response = agent.client.responses.parse(
        model=agent.model,
        input=[
            {"role": "developer", "content": agent.instructions},
            {"role": "user", "content": document_text},
        ],
        reasoning={"effort": "minimal"},
        max_output_tokens=5000,
        text_format=ShipmentExtraction,
    )
    parsed = getattr(response, "output_parsed", None)
    if parsed is None:
        raw = _response_text(response)
        if not raw:
            raise ValueError("model did not return text output")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"model did not return valid JSON: {raw[:300]}") from exc
        return ShipmentExtraction.model_validate(data)
    return ShipmentExtraction.model_validate(parsed.model_dump(mode="json"))
