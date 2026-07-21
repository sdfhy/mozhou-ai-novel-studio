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

    def __init__(self) -> None:
        self.json_calls: list[dict] = []
        self.text_calls: list[dict] = []
        self.review_override: dict | None = None
        self.resolved_memory_ids: list[int] = []

    def list_models(self) -> list[str]:
        return ["test-model"]

    def generate_text(self, **kwargs) -> str:
        self.text_calls.append(kwargs)
        return "雨水沿着窗缝渗进来。林野拆开了那封没有邮戳的信。"

    def generate_json(self, **kwargs) -> dict:
        self.json_calls.append(kwargs)
        properties = kwargs["schema"]["properties"]
        if "reveal_nodes" in properties:
            return {
                "title": "误差与复核",
                "entry_state": "沈观只把异常当作设备问题。",
                "exit_state": "两组数据被保留，并锁定下一步硬件复核。",
                "alignment_notes": "承接总纲的异常发现阶段，不提前解释投影。",
                "outline": "先发现重复，再通过独立链路复核，区间末保留问题。",
                "reveal_nodes": [{
                    "start_chapter": 1,
                    "end_chapter": 1,
                    "time_start": "第一日清晨",
                    "time_end": "第一日上午",
                    "elapsed": "约两个时辰",
                    "guidance": "发现两组数据重复，只确认值得保留。",
                }, {
                    "start_chapter": 2,
                    "end_chapter": 2,
                    "time_start": "第一日上午",
                    "time_end": "第一日午后",
                    "elapsed": "约半日",
                    "guidance": "承接备份结果，复核接收链路，结束时确定下一检查对象。",
                }],
                "forbidden_reveals": "不出现高维投影和寄信人真相。",
            }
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
            if self.review_override is not None:
                return self.review_override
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
            "resolved_memory_ids": self.resolved_memory_ids,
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
        self.fake_gemini = FakeGemini()
        main_module.gemini = self.fake_gemini

    def tearDown(self) -> None:
        main_module.gemini = self.real_gemini

    def test_explicit_author_outline_controls_plan_system_and_saved_contract(self) -> None:
        novel = self.client.post(
            "/api/novels",
            json={
                "title": "作者优先级测试",
                "genre": "现代科幻",
                "premise": "沈观复核异常资料",
                "style_guide": "克制，不为刺激强造事件",
                "status": "构思中",
            },
        ).json()
        goal = (
            "本章只写沈观整理桌上资料，确认一份名单；"
            "禁止制造其他冲突；不得新增章末悬念。"
        )
        planned = self.client.post(
            f"/api/novels/{novel['id']}/ai/plan",
            json={"goal": goal, "target_words": 1800, "model": "test-model"},
        )
        self.assertEqual(planned.status_code, 201)
        planner_call = self.fake_gemini.json_calls[-1]
        self.assertIn("本章大纲执行模式", planner_call["system"])
        self.assertIn("明确执行", planner_call["system"])
        self.assertIn(goal, planner_call["system"])
        self.assertIn("作者明确禁止新增冲突", planner_call["system"])
        self.assertIn("作者明确取消或限制钩子", planner_call["system"])

        chapter = planned.json()
        self.assertIn("【大纲执行模式】\n明确执行", chapter["outline"])
        self.assertIn(goal, chapter["outline"])
        self.assertIn("禁止制造其他冲突", chapter["outline"])
        self.assertIn("不得新增章末悬念", chapter["outline"])

    def test_manual_goal_or_outline_edit_clears_stale_internal_plan(self) -> None:
        novel = self.client.post(
            "/api/novels",
            json={
                "title": "手改章纲测试",
                "genre": "现实题材",
                "premise": "按作者章纲推进",
                "style_guide": "克制",
                "status": "构思中",
            },
        ).json()
        chapter = self.client.post(
            f"/api/novels/{novel['id']}/chapters",
            json={
                "number": 1,
                "title": "旧标题",
                "goal": "旧目标",
                "outline": "旧大纲",
                "internal_plan": "旧机器计划：必须加入陌生来电。",
                "content": "",
                "summary": "",
                "status": "草稿",
            },
        ).json()
        edited = self.client.put(
            f"/api/chapters/{chapter['id']}",
            json={
                "number": 1,
                "title": "旧标题",
                "goal": "新目标：只整理资料",
                "outline": "新大纲：确认名单后自然结束，不制造其他冲突。",
                "content": "",
                "summary": "",
                "status": "草稿",
            },
        )
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json()["internal_plan"], "")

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
        edited_detail = self.client.get(f"/api/novels/{novel['id']}").json()
        self.assertEqual(edited_detail["memory_items"], [])
        self.assertFalse(
            any(
                item["title"] == "无邮戳来信"
                for item in edited_detail["world_entries"]
            )
        )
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

    def test_author_can_revise_without_ai_review(self) -> None:
        novel = self.client.post(
            "/api/novels",
            json={
                "title": "作者改稿测试",
                "genre": "玄幻",
                "premise": "边城小事",
                "status": "构思中",
            },
        ).json()
        chapter = self.client.post(
            f"/api/novels/{novel['id']}/chapters",
            json={
                "number": 1,
                "title": "归家",
                "goal": "妹妹主动询问哥哥伤势",
                "outline": "许照野回家，许小满发现伤口并追问。",
                "content": "许照野推门回家。",
                "summary": "",
                "status": "初稿",
            },
        ).json()

        missing_instruction = self.client.post(
            f"/api/chapters/{chapter['id']}/ai/revise",
            json={"mode": "author", "instruction": "", "auto_summarize": False},
        )
        self.assertEqual(missing_instruction.status_code, 422)

        revised = self.client.post(
            f"/api/chapters/{chapter['id']}/ai/revise",
            json={
                "mode": "author",
                "instruction": "保留开头，让许小满先发现伤口并主动追问；不要新增夜间外出。",
                "auto_summarize": False,
            },
        )
        self.assertEqual(revised.status_code, 200)
        self.assertEqual(revised.json()["status"], "返修稿")
        self.assertIn(
            "许小满先发现伤口",
            self.fake_gemini.text_calls[-1]["system"],
        )
        versions = self.client.get(
            f"/api/chapters/{chapter['id']}/versions"
        ).json()
        self.assertEqual(versions[0]["label"], "作者意见改稿前自动备份")

    def test_review_can_revise_repeatedly_and_issues_override_passed_flag(self) -> None:
        novel = self.client.post(
            "/api/novels",
            json={
                "title": "重复审稿测试",
                "genre": "玄幻",
                "premise": "检查连续性",
                "status": "构思中",
            },
        ).json()
        chapter = self.client.post(
            f"/api/novels/{novel['id']}/chapters",
            json={
                "number": 1,
                "title": "伤痕",
                "goal": "交代伤势来源",
                "outline": "先检查旧伤，再决定行动。",
                "content": "他摸了摸没有来源的伤痂。",
                "summary": "",
                "status": "初稿",
            },
        ).json()
        self.fake_gemini.review_override = {
            "overall_score": 82,
            "passed": True,
            "verdict": "仍有一处连续性硬伤。",
            "strengths": [],
            "issues": [{
                "severity": "重要",
                "basis": "连续性",
                "category": "伤势来源",
                "evidence": "伤痂此前没有建立来源",
                "suggestion": "补回受伤动作或改成已出现的伤口",
            }],
            "rewrite_brief": "只修复伤势来源。",
        }

        first_review = self.client.post(
            f"/api/chapters/{chapter['id']}/ai/review", json={}
        )
        self.assertEqual(first_review.status_code, 200)
        self.assertFalse(first_review.json()["passed"])
        first_revision = self.client.post(
            f"/api/chapters/{chapter['id']}/ai/revise",
            json={"mode": "review", "instruction": "", "auto_summarize": False},
        )
        self.assertEqual(first_revision.status_code, 200)
        self.assertIsNone(
            self.client.get(f"/api/chapters/{chapter['id']}/review").json()
        )

        second_review = self.client.post(
            f"/api/chapters/{chapter['id']}/ai/review", json={}
        )
        self.assertEqual(second_review.status_code, 200)
        self.assertFalse(second_review.json()["passed"])
        second_revision = self.client.post(
            f"/api/chapters/{chapter['id']}/ai/revise",
            json={"mode": "review", "instruction": "", "auto_summarize": False},
        )
        self.assertEqual(second_revision.status_code, 200)
        versions = self.client.get(
            f"/api/chapters/{chapter['id']}/versions"
        ).json()
        self.assertEqual(
            [item["label"] for item in versions[:2]],
            ["AI返修前自动备份", "AI返修前自动备份"],
        )

    def test_delete_latest_chapter_rolls_back_derived_stage(self) -> None:
        novel = self.client.post(
            "/api/novels",
            json={
                "title": "章节回退测试",
                "genre": "悬疑",
                "premise": "未来来信",
                "status": "构思中",
            },
        ).json()
        old_memory = self.client.post(
            f"/api/novels/{novel['id']}/memories",
            json={
                "kind": "任务",
                "title": "查明来信来源",
                "content": "林野尚未查明寄信人。",
                "entities": ["林野"],
                "importance": 4,
                "status": "有效",
            },
        ).json()
        self.fake_gemini.resolved_memory_ids = [old_memory["id"]]
        chapter = self.client.post(
            f"/api/novels/{novel['id']}/chapters",
            json={
                "number": 1,
                "title": "无邮戳的信",
                "goal": "拆开来信",
                "outline": "林野拆开没有邮戳的信。",
                "content": "林野拆开了那封没有邮戳的信。",
                "summary": "",
                "status": "初稿",
            },
        ).json()
        summarized = self.client.post(
            f"/api/chapters/{chapter['id']}/ai/summarize", json={}
        )
        self.assertEqual(summarized.status_code, 200)
        detail = self.client.get(f"/api/novels/{novel['id']}").json()
        resolved = next(
            item for item in detail["memory_items"] if item["id"] == old_memory["id"]
        )
        self.assertEqual(resolved["status"], "已解决")
        self.assertEqual(resolved["resolved_by_chapter_id"], chapter["id"])
        self.assertTrue(
            any(
                item["name"] == "电话里的女人"
                and item["source_chapter_id"] == chapter["id"]
                for item in detail["characters"]
            )
        )

        preview = self.client.get(
            f"/api/chapters/{chapter['id']}/rollback-preview"
        ).json()
        self.assertTrue(preview["can_rollback"])
        self.assertGreaterEqual(len(preview["effects"]["memories"]), 1)
        self.assertEqual(len(preview["effects"]["characters"]), 1)
        self.assertEqual(len(preview["effects"]["world_entries"]), 1)
        self.assertEqual(len(preview["effects"]["reopened_memories"]), 1)

        chapter_two = self.client.post(
            f"/api/novels/{novel['id']}/chapters",
            json={
                "number": 2,
                "title": "下一步",
                "goal": "",
                "outline": "",
                "content": "",
                "summary": "",
                "status": "草稿",
            },
        ).json()
        blocked = self.client.delete(f"/api/chapters/{chapter['id']}")
        self.assertEqual(blocked.status_code, 409)
        self.assertIn("只能从最新章节向前回退", blocked.json()["detail"])

        self.assertEqual(
            self.client.delete(f"/api/chapters/{chapter_two['id']}").status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(f"/api/chapters/{chapter['id']}").status_code,
            204,
        )
        rolled_back = self.client.get(f"/api/novels/{novel['id']}").json()
        self.assertEqual(rolled_back["chapters"], [])
        self.assertFalse(
            any(item["name"] == "电话里的女人" for item in rolled_back["characters"])
        )
        self.assertFalse(
            any(item["title"] == "无邮戳来信" for item in rolled_back["world_entries"])
        )
        self.assertEqual(len(rolled_back["memory_items"]), 1)
        self.assertEqual(rolled_back["memory_items"][0]["id"], old_memory["id"])
        self.assertEqual(rolled_back["memory_items"][0]["status"], "有效")
        self.assertIsNone(
            rolled_back["memory_items"][0]["resolved_by_chapter_id"]
        )

    def test_detailed_outline_crud_preview_and_blueprint_gap(self) -> None:
        novel = self.client.post(
            "/api/novels",
            json={
                "title": "细纲测试",
                "genre": "科幻修仙",
                "premise": "从异常数据开始",
                "story_outline": "最终揭示宇宙是高维试验田。",
                "outline_mode": "blueprint",
                "status": "构思中",
            },
        ).json()
        created = self.client.post(
            f"/api/novels/{novel['id']}/outline-segments",
            json={
                "start_chapter": 1,
                "end_chapter": 1,
                "title": "误差",
                "entry_state": "沈观只把异常当作设备问题。",
                "outline": "后续才确认星空投影。",
                "reveal_plan": "第1章｜只发现两组数据异常重复",
                "forbidden_reveals": "本章不得确认投影。",
                "priority": 0,
            },
        )
        self.assertEqual(created.status_code, 201)
        segment_id = created.json()["id"]

        detail = self.client.get(f"/api/novels/{novel['id']}").json()
        self.assertEqual(detail["outline_mode"], "blueprint")
        self.assertEqual(detail["outline_segments"][0]["title"], "误差")

        preview = self.client.get(
            f"/api/novels/{novel['id']}/outline-context",
            params={"chapter_number": 1},
        ).json()
        self.assertFalse(preview["writer_receives_master_outline"])
        self.assertEqual(
            preview["active_segments"][0]["current_directives"],
            ["只发现两组数据异常重复"],
        )

        draft = self.client.post(
            f"/api/novels/{novel['id']}/ai/outline-segment-draft",
            json={
                "start_chapter": 1,
                "end_chapter": 2,
                "instruction": "只做排错",
            },
        )
        self.assertEqual(draft.status_code, 200)
        self.assertIn(
            "第1章｜【时间：第一日清晨→第一日上午｜经过：约两个时辰】"
            "发现两组数据重复",
            draft.json()["reveal_plan"],
        )
        self.assertEqual(
            draft.json()["exit_state"],
            "两组数据被保留，并锁定下一步硬件复核。",
        )
        timeline = self.client.get(
            f"/api/novels/{novel['id']}/timeline-diagnostics"
        )
        self.assertEqual(timeline.status_code, 200)
        self.assertIn("outline", timeline.json())
        self.assertIn("issues", timeline.json())

        planned = self.client.post(
            f"/api/novels/{novel['id']}/ai/plan",
            json={"goal": "复核异常数据", "target_words": 1800},
        )
        self.assertEqual(planned.status_code, 201)
        blocked = self.client.post(
            f"/api/novels/{novel['id']}/ai/plan",
            json={"goal": "继续排查", "target_words": 1800},
        )
        self.assertEqual(blocked.status_code, 400)
        self.assertIn("第2章没有对应细化大纲", blocked.json()["detail"])

        gapped = self.client.put(
            f"/api/outline-segments/{segment_id}",
            json={
                "start_chapter": 1,
                "end_chapter": 2,
                "title": "误差与复核",
                "entry_state": "沈观只把异常当作设备问题。",
                "outline": "后续才确认星空投影。",
                "reveal_plan": "1｜发现重复",
                "forbidden_reveals": "第二章仍不确认投影。",
                "priority": 0,
            },
        )
        self.assertEqual(gapped.status_code, 200)
        gap_preview = self.client.get(
            f"/api/novels/{novel['id']}/outline-context",
            params={"chapter_number": 2},
        ).json()
        self.assertTrue(gap_preview["planning_blocked"])
        self.assertTrue(gap_preview["missing_required_disclosure"])
        gap_blocked = self.client.post(
            f"/api/novels/{novel['id']}/ai/plan",
            json={"goal": "继续排查", "target_words": 1800},
        )
        self.assertEqual(gap_blocked.status_code, 400)
        self.assertIn("没有逐章揭露节点", gap_blocked.json()["detail"])

        updated = self.client.put(
            f"/api/outline-segments/{segment_id}",
            json={
                "start_chapter": 1,
                "end_chapter": 2,
                "title": "误差与复核",
                "entry_state": "沈观只把异常当作设备问题。",
                "outline": "后续才确认星空投影。",
                "reveal_plan": "1｜发现重复\n2｜确认来自不同接收单元",
                "forbidden_reveals": "第二章仍不确认投影。",
                "priority": 0,
            },
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["end_chapter"], 2)

        mode = self.client.patch(
            f"/api/novels/{novel['id']}/outline-mode",
            json={"outline_mode": "exploratory"},
        )
        self.assertEqual(mode.status_code, 200)
        self.assertEqual(mode.json()["outline_mode"], "exploratory")

        deleted = self.client.delete(f"/api/outline-segments/{segment_id}")
        self.assertEqual(deleted.status_code, 204)


if __name__ == "__main__":
    unittest.main()
