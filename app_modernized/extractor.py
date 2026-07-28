"""GPT-5-compatible extractor using Azure OpenAI v1 + structured output parsing."""
from __future__ import annotations

import asyncio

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


def build_agent(settings: Settings | None = None, *, model: str | None = None):
    """Create a GPT-5-ready Azure OpenAI v1 client wrapper."""
    settings = settings or load_settings()
    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(),
        "https://cognitiveservices.azure.com/.default",
    )
    client = OpenAI(
        api_key=token_provider(),
        base_url=f"{settings.endpoint.rstrip('/')}/openai/v1/",
    )
    return {"client": client, "model": model or settings.model}


async def extract_document(agent, document_text: str) -> ShipmentExtraction:
    """Run the agent over one dossier and return the parsed structured output."""
    def _invoke() -> ShipmentExtraction:
        response = agent["client"].beta.chat.completions.parse(
            model=agent["model"],
            messages=[
                {"role": "developer", "content": INSTRUCTIONS},
                {"role": "user", "content": document_text},
            ],
            response_format=ShipmentExtraction,
            max_completion_tokens=1600,
            reasoning_effort="minimal",
        )
        parsed = response.choices[0].message.parsed
        if parsed is None:
            text = response.choices[0].message.content or ""
            raise ValueError(f"model did not return structured output: {text[:300]}")
        return parsed

    return await asyncio.to_thread(_invoke)
