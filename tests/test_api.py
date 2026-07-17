from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path


_tempdir = tempfile.TemporaryDirectory()
os.environ["NOVEL_AGENT_DB"] = str(Path(_tempdir.name) / "api-test.db")

from fastapi.testclient import TestClient  # noqa: E402

import app.main as main_module  # noqa: E402
from app.main import app  # noqa: E402


class FakeGemini:
    configured = True
    default_model = "test-model"
    provider_name = "openai_compatible"

    def list_models(self) -> list[str]:
        return ["test-model"]

    def generate_text(self, **kwargs) -> str:
        return "雨水沿着窗缝渗进来。林野拆开了那封没有邮戳的信。"

    def generate_json(self, **kwargs) -> dict:
        properties = kwargs["schema"]["properties"]
        if "story_outline" in properties:
            return {
                "premise": "记者收到未来自己的来信并阻止灾难",
                "story_outline": "林野从调查未来来信，到发现寄信人正是未来的自己。",
                "volume_outline": "第一阶段验证来信；第二阶段追查寄信机制；第三阶段阻止灾难。",
                "planned_ending": "林野承担代价，切断来信循环。",
                "writing_rules": "第三人称限知；信息通过调查行动逐步释放。",
                "forbidden_patterns": "禁止用旁白一次性解释谜底；禁止重复心理总结。",
                "characters": [{
                    "name": "林野", "role": "主角", "profile": "调查未来来信的记者",
                    "voice": "短句，谨慎", "behavior_rules": "证据不足时不下结论", "arc": "从旁观到承担",
                }],
                "world_rules": [{
                    "category": "时间规则", "title": "未来来信", "content": "来信最多提前七天到达。",
                }],
            }
        if "title" in properties:
            return {
                "title": "无邮戳的信",
                "outline": "林野回家并发现信件",
                "beats": ["冒雨回家", "发现信封", "核对日期", "听见来电"],
                "ending_hook": "陌生电话响起",
                "opening_design": "从林野拆开信封的动作切入",
                "handoff_check": "这是第一章，无上一章时间需要承接",
                "evidence_chain": ["无邮戳是观察→内部投递是猜测→查门禁→只确认来源异常"],
                "revelation_boundary": "本章不确认寄信人",
                "technical_ledger": ["检查对象始终是信封和邮戳"],
                "continuity_checks": ["来信只提前七天"],
            }
        if "overall_score" in properties:
            return {
                "overall_score": 76,
                "verdict": "连续性成立，但结尾压力可以更强。",
                "strengths": ["雨夜氛围明确"],
                "issues": [{
                    "severity": "重要", "category": "钩子", "evidence": "陌生电话刚响起便结束",
                    "suggestion": "让电话暴露一个与未来来信相关的具体信息",
                }],
                "rewrite_brief": "保留拆信场景，强化陌生电话的具体威胁。",
            }
        return {
            "summary": "林野在雨夜拆开无邮戳的信。",
            "events": ["发现并拆开信件"],
            "state_changes": ["林野持有未来来信"],
            "relationship_changes": [],
            "foreshadowing": ["陌生来电"],
            "continuity_facts": [{
                "category": "时间", "subject": "陌生来电", "fact": "电话在林野拆信后当晚响起",
                "source_quote": "拆信后接到电话",
            }],
            "character_observations": [],
            "memories": [{
                "kind": "伏笔", "title": "陌生来电", "content": "林野拆信后接到来源未知的电话。",
                "entities": ["林野", "陌生电话"], "importance": 4, "status": "有效",
            }],
            "resolved_memory_ids": [],
            "new_characters": [{
                "name": "电话里的女人", "role": "线索人物", "profile": "身份未知的来电者",
                "voice": "语速平稳", "behavior_rules": "不直接透露身份", "arc": "待确认",
            }],
            "new_world_rules": [{
                "category": "通信规则", "title": "无邮戳来信", "content": "这封未来来信没有邮戳。",
                "source_quote": "林野拆开了那封没有邮戳的信。", "evidence_level": "正文已验证",
            }, {
                "category": "通信规则", "title": "拆信必有来电", "content": "每次拆信都必然触发陌生来电。",
                "source_quote": "林野拆开了那封没有邮戳的信。", "evidence_level": "角色假设",
            }],
        }


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.close()
        _tempdir.cleanup()

    def setUp(self) -> None:
        self.real_gemini = main_module.gemini
        main_module.gemini = FakeGemini()

    def tearDown(self) -> None:
        main_module.gemini = self.real_gemini

    def test_ai_plan_generate_and_automatic_memory(self) -> None:
        novel = self.client.post(
            "/api/novels",
            json={
                "title": "AI 流程测试", "genre": "悬疑", "premise": "未来来信",
                "story_outline": "作者原始大纲：林野调查未来来信，最后主动切断循环。",
                "style_guide": "克制", "adult_mode": True,
                "adult_prompt": "成熟关系必须影响后续人物选择", "status": "构思中",
            },
        ).json()
        outlined = self.client.post(
            f"/api/novels/{novel['id']}/ai/outline",
            json={"instruction": "三阶段悬疑结构", "model": "test-model"},
        )
        self.assertEqual(outlined.status_code, 200)
        self.assertEqual(outlined.json()["story_outline"], "作者原始大纲：林野调查未来来信，最后主动切断循环。")
        self.assertIn("第三人称限知", outlined.json()["writing_rules"])
        prepared = self.client.get(f"/api/novels/{novel['id']}").json()
        self.assertEqual(prepared["characters"][0]["name"], "林野")
        self.assertEqual(prepared["world_entries"][0]["title"], "未来来信")
        self.assertEqual(prepared["genre_guidance"]["modules"][0]["id"], "mystery_rules")
        self.assertEqual(len(prepared["craft_guidance"]["modules"]), 12)
        self.assertIn("story_diagnostics", prepared)
        self.assertTrue(prepared["adult_mode"])
        self.assertEqual(prepared["adult_prompt"], "成熟关系必须影响后续人物选择")
        planned = self.client.post(
            f"/api/novels/{novel['id']}/ai/plan",
            json={"goal": "收到第一封信", "target_words": 2000, "model": "test-model"},
        )
        self.assertEqual(planned.status_code, 201)
        self.assertEqual(planned.json()["title"], "无邮戳的信")
        self.assertIn("章末继续阅读动力", planned.json()["outline"])
        self.assertNotIn("检查对象始终是信封和邮戳", planned.json()["outline"])
        self.assertIn("检查对象始终是信封和邮戳", planned.json()["internal_plan"])

        generated = self.client.post(
            f"/api/chapters/{planned.json()['id']}/ai/generate",
            json={"target_words": 2000, "model": "test-model", "auto_summarize": True},
        )
        self.assertEqual(generated.status_code, 200)
        self.assertIn("林野拆开", generated.json()["content"])
        self.assertIn("【伏笔与未决事项】陌生来电", generated.json()["summary"])

        detail = self.client.get(f"/api/novels/{novel['id']}").json()
        self.assertTrue(any(item["title"] == "陌生来电" for item in detail["memory_items"]))
        self.assertTrue(any(item["kind"] == "时间" for item in detail["memory_items"]))
        self.assertTrue(any(item["entities"] == ["林野", "陌生电话"] for item in detail["memory_items"]))
        self.assertTrue(any(item["name"] == "电话里的女人" for item in detail["characters"]))
        self.assertTrue(any(item["title"] == "无邮戳来信" for item in detail["world_entries"]))
        self.assertFalse(any(item["title"] == "拆信必有来电" for item in detail["world_entries"]))

        edited = self.client.put(
            f"/api/chapters/{planned.json()['id']}",
            json={
                "number": 1, "title": "无邮戳的信", "goal": "收到第一封信",
                "outline": planned.json()["outline"], "content": generated.json()["content"] + "电话响了。",
                "summary": generated.json()["summary"], "status": "初稿",
            },
        )
        self.assertTrue(edited.json()["memory_stale"])
        self.assertEqual(edited.json()["summary"], "")
        self.assertEqual(self.client.get(f"/api/novels/{novel['id']}").json()["memory_items"], [])
        summarized = self.client.post(
            f"/api/chapters/{planned.json()['id']}/ai/summarize", json={"model": "test-model"}
        )
        self.assertEqual(summarized.status_code, 200)

        review = self.client.post(
            f"/api/chapters/{planned.json()['id']}/ai/review",
            json={"model": "test-model"},
        )
        self.assertEqual(review.status_code, 200)
        self.assertEqual(review.json()["overall_score"], 76)
        self.assertEqual(review.json()["issues"][0]["category"], "钩子")

        revised = self.client.post(
            f"/api/chapters/{planned.json()['id']}/ai/revise",
            json={"instruction": "保留雨夜", "model": "test-model", "auto_summarize": True},
        )
        self.assertEqual(revised.status_code, 200)
        self.assertEqual(revised.json()["status"], "返修稿")
        versions = self.client.get(f"/api/chapters/{planned.json()['id']}/versions").json()
        self.assertEqual(versions[0]["label"], "AI返修前自动备份")

        restored = self.client.post(
            f"/api/chapters/{planned.json()['id']}/versions/restore",
            json={"version_id": versions[0]["id"]},
        )
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/novels/{novel['id']}").json()["memory_items"], []
        )

    def test_health_frontend_and_crud_flow(self) -> None:
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertTrue(health.json()["ok"])

        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("AI 小说工作台", page.text)

        created = self.client.post(
            "/api/novels",
            json={
                "title": "雾港来信",
                "genre": "悬疑",
                "premise": "来自未来的信",
                "style_guide": "克制",
                "status": "构思中",
            },
        )
        self.assertEqual(created.status_code, 201)
        novel_id = created.json()["id"]

        character = self.client.post(
            f"/api/novels/{novel_id}/characters",
            json={
                "name": "林野", "role": "主角", "profile": "记者", "voice": "短句",
                "behavior_rules": "谨慎", "arc": "开始承担责任",
            },
        )
        self.assertEqual(character.status_code, 201)

        world = self.client.post(
            f"/api/novels/{novel_id}/world",
            json={"category": "时间", "title": "来信", "content": "只提前七天", "is_locked": True},
        )
        self.assertEqual(world.status_code, 201)

        chapter = self.client.post(
            f"/api/novels/{novel_id}/chapters",
            json={
                "number": 1, "title": "雨夜", "goal": "收到信", "outline": "发现信",
                "content": "信封没有邮戳。", "summary": "林野收到信。", "status": "初稿",
            },
        )
        self.assertEqual(chapter.status_code, 201)

        detail = self.client.get(f"/api/novels/{novel_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.json()["characters"]), 1)
        self.assertEqual(len(detail.json()["world_entries"]), 1)
        self.assertEqual(detail.json()["chapters"][0]["title"], "雨夜")

        duplicate = self.client.post(
            f"/api/novels/{novel_id}/chapters",
            json={
                "number": 1, "title": "重复", "goal": "", "outline": "", "content": "",
                "summary": "", "status": "草稿",
            },
        )
        self.assertEqual(duplicate.status_code, 409)


if __name__ == "__main__":
    unittest.main()
