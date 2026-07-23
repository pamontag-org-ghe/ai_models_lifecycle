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
    model: str             # deployment this app runs on (e.g. gpt-4.1-gs)


def load_settings() -> Settings:
    return Settings(
        endpoint=_base_endpoint(os.environ["MODEL_ENDPOINT"]),
        model=os.environ.get("MODEL_NAME", "gpt-4.1-gs"),
    )
