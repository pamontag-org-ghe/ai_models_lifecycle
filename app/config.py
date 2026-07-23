"""Configuration loaded from the repo `.env`.

Authentication is Entra ID via `DefaultAzureCredential` only — API keys are
disabled on the Foundry resource, so no key is ever read here.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _base_endpoint(url: str) -> str:
    """Return scheme+host from a full Foundry URL (drop the /openai/... path)."""
    return url.split("/openai/", 1)[0].rstrip("/")


@dataclass(frozen=True)
class Settings:
    endpoint: str          # base Foundry endpoint (Entra-authenticated)
    model: str             # deployment this app runs on (gpt-4.1-gs)
    candidate_model: str   # migration target; used ONLY by the eval harness
    token_scope: str


def load_settings() -> Settings:
    assistant_ep = os.environ.get("ASSISTANT_MODEL_ENDPOINT") or os.environ["RESPONSE_MODEL_ENDPOINT"]
    return Settings(
        endpoint=_base_endpoint(assistant_ep),
        model=os.environ.get("ASSISTANT_MODEL_NAME", "gpt-4.1-gs"),
        candidate_model=os.environ.get("RESPONSE_MODEL_NAME", "gpt-5.1"),
        token_scope=os.environ.get("AZURE_TOKEN_SCOPE", "https://cognitiveservices.azure.com/.default"),
    )
