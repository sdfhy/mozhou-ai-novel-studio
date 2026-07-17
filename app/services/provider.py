from __future__ import annotations

from ..config import Settings
from .gemini import GeminiClient
from .openai_compatible import OpenAICompatibleClient


def build_model_client(settings: Settings) -> GeminiClient | OpenAICompatibleClient:
    return build_model_client_from_config(
        {
            "provider": settings.model_provider,
            "api_key": settings.model_api_key,
            "base_url": settings.model_base_url,
            "default_model": settings.model_name,
        }
    )


def build_model_client_from_config(
    config: dict,
) -> GeminiClient | OpenAICompatibleClient:
    provider = str(config["provider"]).replace("-", "_")
    if provider in {"openai", "openai_compatible", "relay", "proxy"}:
        return OpenAICompatibleClient(
            str(config.get("api_key", "")),
            str(config.get("base_url", "")),
            str(config.get("default_model", "")),
        )
    if provider == "gemini":
        return GeminiClient(
            str(config.get("api_key", "")), str(config.get("default_model", ""))
        )
    raise ValueError(
        f"不支持的 MODEL_PROVIDER={provider}；可用值为 gemini 或 openai_compatible"
    )
