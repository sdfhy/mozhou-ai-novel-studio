from __future__ import annotations

import json
from typing import Any

import httpx

from .gemini import GeminiError


class OpenAICompatibleError(GeminiError):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def _normalize_schema(value: Any) -> Any:
    """把 Gemini 风格的大写 JSON Schema 类型转成 OpenAI 兼容格式。"""
    if isinstance(value, dict):
        normalized = {key: _normalize_schema(item) for key, item in value.items()}
        if isinstance(normalized.get("type"), str):
            normalized["type"] = normalized["type"].lower()
        if normalized.get("type") == "object" and "properties" in normalized:
            normalized.setdefault("additionalProperties", False)
        return normalized
    if isinstance(value, list):
        return [_normalize_schema(item) for item in value]
    return value


class OpenAICompatibleClient:
    """支持常见中转站的 OpenAI `/v1/chat/completions` 协议。"""

    provider_name = "openai_compatible"

    def __init__(self, api_key: str, base_url: str, default_model: str, timeout: float = 240.0):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.base_url)

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise OpenAICompatibleError("尚未配置 MODEL_API_KEY")
        if not self.base_url:
            raise OpenAICompatibleError("尚未配置 MODEL_BASE_URL")
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def _selected_model(self, model: str | None) -> str:
        selected = (model or self.default_model).strip()
        if not selected:
            raise OpenAICompatibleError("模型名称不能为空；请在 .env 的 MODEL_NAME 中填写中转站模型 ID")
        return selected

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=self.timeout,
            )
        except httpx.TimeoutException as exc:
            raise OpenAICompatibleError("中转 API 生成超时，请稍后重试或减少目标字数") from exc
        except httpx.HTTPError as exc:
            raise OpenAICompatibleError(f"无法连接中转 API：{exc}") from exc
        if response.is_error:
            try:
                body = response.json()
                error = body.get("error", body)
                detail = error.get("message", str(error)) if isinstance(error, dict) else str(error)
            except ValueError:
                detail = response.text
            raise OpenAICompatibleError(
                f"中转 API 返回 {response.status_code}：{detail[:600]}", response.status_code
            )
        try:
            return response.json()
        except ValueError as exc:
            raise OpenAICompatibleError("中转 API 返回的不是有效 JSON") from exc

    @staticmethod
    def _extract_text(data: dict[str, Any]) -> str:
        choices = data.get("choices") or []
        if not choices:
            error = data.get("error")
            if isinstance(error, dict):
                detail = error.get("message") or error.get("code") or error.get("type")
            else:
                detail = error or data.get("message") or data.get("detail")
            suffix = (
                f"；中转站信息：{str(detail)[:400]}"
                if detail
                else f"；实际响应字段：{', '.join(sorted(map(str, data.keys()))) or '无'}"
            )
            raise OpenAICompatibleError(
                "中转 API 没有返回 choices" + suffix
                + "。这不是正常的长度截断；通常是中转站把上游错误包装成了 HTTP 200。"
            )
        content = choices[0].get("message", {}).get("content", "")
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part) for part in content
            )
        text = str(content or "").strip()
        if not text:
            finish_reason = choices[0].get("finish_reason", "未知")
            raise OpenAICompatibleError(f"中转 API 返回空内容，结束原因：{finish_reason}")
        return text

    @staticmethod
    def _parse_json(text: str) -> dict[str, Any]:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        try:
            result = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise OpenAICompatibleError("中转 API 返回的结构化结果无法解析") from exc
        if not isinstance(result, dict):
            raise OpenAICompatibleError("中转 API 的结构化结果不是 JSON 对象")
        return result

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
            "model": self._selected_model(model),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_output_tokens,
            "stream": False,
        }
        return self._extract_text(self._post(payload))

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
        normalized_schema = _normalize_schema(schema)
        payload = {
            "model": self._selected_model(model),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_output_tokens,
            "stream": False,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "novel_agent_result",
                    "strict": True,
                    "schema": normalized_schema,
                },
            },
        }
        try:
            return self._parse_json(self._extract_text(self._post(payload)))
        except OpenAICompatibleError as exc:
            if exc.status_code not in {400, 404, 422}:
                raise
        # 一些中转站只实现 json_object；第二次请求用显式 schema 约束内容。
        fallback = dict(payload)
        fallback["response_format"] = {"type": "json_object"}
        fallback["messages"] = [
            payload["messages"][0],
            {
                "role": "user",
                "content": f"{prompt}\n\n只输出符合以下 JSON Schema 的对象，不要使用 Markdown：\n"
                f"{json.dumps(normalized_schema, ensure_ascii=False)}",
            },
        ]
        return self._parse_json(self._extract_text(self._post(fallback)))

    def list_models(self) -> list[str]:
        try:
            response = httpx.get(
                f"{self.base_url}/models", headers=self._headers(), timeout=30.0
            )
        except httpx.HTTPError as exc:
            raise OpenAICompatibleError(f"读取中转站模型列表失败：{exc}") from exc
        if response.is_error:
            try:
                body = response.json()
                error = body.get("error", body)
                detail = error.get("message", str(error)) if isinstance(error, dict) else str(error)
            except ValueError:
                detail = response.text
            raise OpenAICompatibleError(
                f"读取中转站模型列表失败：{response.status_code} {detail[:300]}",
                response.status_code,
            )
        try:
            data = response.json().get("data", [])
        except ValueError as exc:
            raise OpenAICompatibleError("中转站模型列表不是有效 JSON") from exc
        return sorted(
            item["id"] for item in data if isinstance(item, dict) and item.get("id")
        )
