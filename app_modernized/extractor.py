"""The extraction client, modernized for GPT-5 on Azure OpenAI v1 Responses API."""
from __future__ import annotations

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
class ExtractionClient:
    client: OpenAI
    deployment: str


def build_agent(settings: Settings | None = None, *, model: str | None = None):
    """Create the extraction client. `model` overrides the deployment."""
    settings = settings or load_settings()
    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(),
        "https://cognitiveservices.azure.com/.default",
    )
    endpoint = settings.endpoint.rstrip("/")
    client = OpenAI(
        base_url=f"{endpoint}/openai/v1/",
        api_key=token_provider(),
    )
    return ExtractionClient(client=client, deployment=model or settings.model)


async def extract_document(agent, document_text: str) -> ShipmentExtraction:
    """Run one extraction against the target deployment and parse typed output."""
    response = agent.client.responses.parse(
        model=agent.deployment,
        input=[
            {"role": "developer", "content": INSTRUCTIONS},
            {"role": "user", "content": document_text},
        ],
        max_output_tokens=1600,
        reasoning={"effort": "minimal"},
        text_format=ShipmentExtraction,
    )
    if getattr(response, "output_parsed", None) is None:
        raise ValueError("model did not return structured output")
    return response.output_parsed
