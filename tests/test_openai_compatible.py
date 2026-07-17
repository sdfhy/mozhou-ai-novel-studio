from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from app.services.openai_compatible import OpenAICompatibleClient, OpenAICompatibleError
from app.config import Settings
from app.services.model_settings import ModelSettingsStore


def response(status: int, payload: dict) -> httpx.Response:
    return httpx.Response(
        status,
        json=payload,
        request=httpx.Request("POST", "https://relay.example/v1/chat/completions"),
    )


class OpenAICompatibleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = OpenAICompatibleClient(
            "secret-key", "https://relay.example/v1/", "gemini-relay-model"
        )

    @patch("app.services.openai_compatible.httpx.post")
    def test_generate_text_uses_chat_completions(self, post) -> None:
        post.return_value = response(
            200,
            {"choices": [{"message": {"content": "正文内容"}, "finish_reason": "stop"}]},
        )
        result = self.client.generate_text(system="系统", prompt="写一章", max_output_tokens=3000)
        self.assertEqual(result, "正文内容")
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://relay.example/v1/chat/completions")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer secret-key")
        self.assertEqual(kwargs["json"]["model"], "gemini-relay-model")
        self.assertEqual(kwargs["json"]["max_tokens"], 3000)

    def test_missing_choices_shows_relay_detail(self) -> None:
        with self.assertRaises(OpenAICompatibleError) as caught:
            self.client._extract_text({"error": {"message": "upstream overloaded"}})
        self.assertIn("upstream overloaded", str(caught.exception))
        self.assertIn("不是正常的长度截断", str(caught.exception))

    @patch("app.services.openai_compatible.httpx.post")
    def test_generate_json_normalizes_schema(self, post) -> None:
        post.return_value = response(
            200,
            {"choices": [{"message": {"content": '{"title":"第一章"}'}}]},
        )
        result = self.client.generate_json(
            system="系统",
            prompt="规划",
            schema={
                "type": "OBJECT",
                "properties": {"title": {"type": "STRING"}},
                "required": ["title"],
            },
        )
        self.assertEqual(result["title"], "第一章")
        schema = post.call_args.kwargs["json"]["response_format"]["json_schema"]["schema"]
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["properties"]["title"]["type"], "string")
        self.assertFalse(schema["additionalProperties"])

    @patch("app.services.openai_compatible.httpx.post")
    def test_json_schema_rejection_falls_back_to_json_object(self, post) -> None:
        post.side_effect = [
            response(400, {"error": {"message": "response_format json_schema unsupported"}}),
            response(200, {"choices": [{"message": {"content": "```json\n{\"ok\": true}\n```"}}]}),
        ]
        result = self.client.generate_json(
            system="系统",
            prompt="返回结果",
            schema={"type": "OBJECT", "properties": {"ok": {"type": "BOOLEAN"}}, "required": ["ok"]},
        )
        self.assertTrue(result["ok"])
        self.assertEqual(post.call_count, 2)
        fallback_payload = post.call_args_list[1].kwargs["json"]
        self.assertEqual(fallback_payload["response_format"], {"type": "json_object"})
        self.assertIn("JSON Schema", fallback_payload["messages"][1]["content"])

    @patch("app.services.openai_compatible.httpx.get")
    def test_list_models(self, get) -> None:
        get.return_value = httpx.Response(
            200,
            json={"data": [{"id": "gemini-2.5-pro"}, {"id": "gemini-2.5-flash"}]},
            request=httpx.Request("GET", "https://relay.example/v1/models"),
        )
        self.assertEqual(
            self.client.list_models(), ["gemini-2.5-flash", "gemini-2.5-pro"]
        )


class ModelSettingsStoreTests(unittest.TestCase):
    def test_saved_key_is_not_returned_to_browser(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            environment = Settings(
                database_path=Path(directory) / "novel.db",
                model_provider="gemini",
                model_api_key="",
                model_base_url="",
                model_name="gemini-default",
                host="127.0.0.1",
                port=8765,
            )
            store = ModelSettingsStore(Path(directory) / "model_settings.json", environment)
            saved = store.save({
                "provider": "openai_compatible",
                "base_url": "https://relay.example/v1/",
                "api_key": "sk-private-value",
                "default_model": "writer-model",
                "feature_models": {"memory": "cheap-model", "writer": "writer-model"},
            })
            self.assertEqual(saved["base_url"], "https://relay.example/v1")
            self.assertEqual(saved["feature_models"]["memory"], "cheap-model")
            self.assertEqual(saved["feature_models"]["planner"], "writer-model")
            public = store.public(store.load())
            self.assertNotIn("api_key", public)
            self.assertEqual(public["api_key_hint"], "••••alue")
            self.assertTrue(public["configured"])


if __name__ == "__main__":
    unittest.main()
