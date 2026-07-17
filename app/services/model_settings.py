from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ..config import Settings


FEATURE_KEYS = ("planner", "writer", "adult_writer", "memory", "reviewer", "reviser")


class ModelSettingsStore:
    def __init__(self, path: Path, environment: Settings):
        self.path = path
        self.environment = environment

    def _environment_config(self) -> dict[str, Any]:
        default_model = self.environment.model_name
        return {
            "provider": self.environment.model_provider,
            "base_url": self.environment.model_base_url,
            "api_key": self.environment.model_api_key,
            "default_model": default_model,
            "feature_models": {key: default_model for key in FEATURE_KEYS},
        }

    def load(self) -> dict[str, Any]:
        config = self._environment_config()
        if not self.path.exists():
            return config
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return config
        for key in ("provider", "base_url", "api_key", "default_model"):
            if key in saved:
                config[key] = str(saved[key]).strip()
        feature_models = saved.get("feature_models") or {}
        for key in FEATURE_KEYS:
            if feature_models.get(key):
                config["feature_models"][key] = str(feature_models[key]).strip()
        return config

    @staticmethod
    def validate(config: dict[str, Any]) -> dict[str, Any]:
        provider = str(config.get("provider", "")).strip().lower().replace("-", "_")
        if provider in {"openai", "relay", "proxy"}:
            provider = "openai_compatible"
        if provider not in {"gemini", "openai_compatible"}:
            raise ValueError("接口类型只能是 Gemini 官方或 OpenAI 兼容中转")
        base_url = str(config.get("base_url", "")).strip().rstrip("/")
        if provider == "openai_compatible":
            parsed = urlparse(base_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("中转 API 地址必须是完整的 http:// 或 https:// 地址")
        default_model = str(config.get("default_model", "")).strip()
        if not default_model:
            raise ValueError("请至少选择一个默认模型")
        features = config.get("feature_models") or {}
        normalized_features = {
            key: str(features.get(key) or default_model).strip() for key in FEATURE_KEYS
        }
        return {
            "provider": provider,
            "base_url": base_url,
            "api_key": str(config.get("api_key", "")).strip(),
            "default_model": default_model,
            "feature_models": normalized_features,
        }

    def save(self, incoming: dict[str, Any]) -> dict[str, Any]:
        current = self.load()
        merged = {
            "provider": incoming.get("provider", current["provider"]),
            "base_url": incoming.get("base_url", current["base_url"]),
            "api_key": incoming.get("api_key") or current.get("api_key", ""),
            "default_model": incoming.get("default_model", current["default_model"]),
            "feature_models": incoming.get("feature_models", current["feature_models"]),
        }
        config = self.validate(merged)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporary.replace(self.path)
        return config

    @staticmethod
    def public(config: dict[str, Any]) -> dict[str, Any]:
        key = config.get("api_key", "")
        configured = bool(key) and (
            config.get("provider") == "gemini" or bool(config.get("base_url"))
        )
        return {
            "provider": config.get("provider", "gemini"),
            "base_url": config.get("base_url", ""),
            "api_key_configured": bool(key),
            "api_key_hint": f"••••{key[-4:]}" if len(key) >= 4 else ("••••" if key else ""),
            "default_model": config.get("default_model", ""),
            "feature_models": config.get("feature_models", {}),
            "configured": configured,
        }
