"""Load model configuration without exposing credentials to the UI or state."""

from __future__ import annotations

import os
from dataclasses import dataclass


class ConfigurationError(RuntimeError):
    """Raised when required model configuration is missing."""


@dataclass(frozen=True)
class ModelSettings:
    api_key: str
    model_name: str = "gpt-4o-mini"


def load_model_settings() -> ModelSettings:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ConfigurationError(
            "OPENAI_API_KEY is not configured. Add it to your local .env file."
        )
    model_name = os.getenv("MODEL_NAME", "gpt-4o-mini").strip()
    if not model_name:
        raise ConfigurationError("MODEL_NAME must not be empty.")
    return ModelSettings(api_key=api_key, model_name=model_name)

