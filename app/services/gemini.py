from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import httpx


class GeminiError(RuntimeError):
    pass


class GeminiClient:
    """Gemini generateContent 的轻量适配层，避免业务代码绑定具体 SDK。"""

    base_url = "https://generativelanguage.googleapis.com/v1beta"
    provider_name = "gemini"

    def __init__(self, api_key: str, default_model: str, timeout: float = 240.0):
        self.api_key = api_key
        self.default_model = default_model
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise GeminiError("尚未配置 MODEL_API_KEY，请先在 .env 中填入密钥")
        return {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}

    def _request(self, model: str | None, payload: dict[str, Any]) -> dict[str, Any]:
        selected_model = (model or self.default_model).strip()
        if not selected_model:
            raise GeminiError("模型名称不能为空")
        model_path = quote(selected_model.removeprefix("models/"), safe=".-_")
        url = f"{self.base_url}/models/{model_path}:generateContent"
        try:
            response = httpx.post(url, headers=self._headers(), json=payload, timeout=self.timeout)
        except httpx.TimeoutException as exc:
            raise GeminiError("Gemini 生成超时，请稍后重试或减少目标字数") from exc
        except httpx.HTTPError as exc:
            raise GeminiError(f"无法连接 Gemini：{exc}") from exc

        if response.is_error:
            try:
                detail = response.json().get("error", {}).get("message", response.text)
            except ValueError:
                detail = response.text
            raise GeminiError(f"Gemini API 返回 {response.status_code}：{detail[:600]}")
        return response.json()

    @staticmethod
    def _extract_text(data: dict[str, Any]) -> str:
        candidates = data.get("candidates") or []
        if not candidates:
            block = data.get("promptFeedback", {}).get("blockReason")
            message = f"内容被安全策略拦截（{block}）" if block else "Gemini 没有返回候选内容"
            raise GeminiError(message)
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts).strip()
        if not text:
            finish_reason = candidates[0].get("finishReason", "未知")
            raise GeminiError(f"Gemini 返回了空内容，结束原因：{finish_reason}")
        return text

    def generate_text(
        self,
        *,
        system: str,
        prompt: str,
        model: str | None = None,
        temperature: float = 0.8,
        max_output_tokens: int = 8192,
    ) -> str:
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_output_tokens,
            },
        }
        return self._extract_text(self._request(model, payload))

    def generate_json(
        self,
        *,
        system: str,
        prompt: str,
        schema: dict[str, Any],
        model: str | None = None,
        temperature: float = 0.4,
        max_output_tokens: int = 4096,
    ) -> dict[str, Any]:
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_output_tokens,
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        }
        text = self._extract_text(self._request(model, payload))
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise GeminiError("Gemini 返回的结构化结果无法解析") from exc

    def list_models(self) -> list[str]:
        try:
            response = httpx.get(
                f"{self.base_url}/models", headers=self._headers(), timeout=30.0
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise GeminiError(f"读取模型列表失败：{exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            raise GeminiError(f"读取模型列表失败：{exc}") from exc
        models = []
        for item in response.json().get("models", []):
            methods = item.get("supportedGenerationMethods", [])
            if "generateContent" in methods:
                models.append(item.get("name", "").removeprefix("models/"))
        return sorted(filter(None, models))
