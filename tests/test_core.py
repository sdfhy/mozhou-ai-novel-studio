from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.database import Database
from app.repository import NotFoundError, Repository
from app.services.craft_guidance import public_craft_guidance, render_craft_guidance
from app.services.adult_mode import render_adult_mode_guidance
from app.services.author_priority import (
    OUTLINE_COVERAGE_EXPLICIT,
    OUTLINE_COVERAGE_OPEN,
    OUTLINE_COVERAGE_PARTIAL,
    apply_author_contract_to_plan,
    determine_outline_coverage,
    render_author_priority_contract,
)
from app.services.genre_prompts import public_genre_guidance, render_genre_guidance, select_genre_modules
from app.services.relationship_guidance import render_relationship_guidance, render_relationship_safety
from app.services.prose_diagnostics import (
    analyze_prose,
    remove_unmotivated_category_exclusions,
    render_prose_diagnostic_ledger,
)
from app.services.prompts import (
    MEMORY_SYSTEM,
    PLANNER_SYSTEM,
    REVIEWER_SYSTEM,
    WRITER_SYSTEM,
    build_plan_prompt,
    build_writer_prompt,
    format_internal_plan,
    format_memory,
    format_plan,
    render_context,
)
from app.services.outline_context import (
    compile_outline_context,
    format_reveal_nodes,
    parse_reveal_plan,
)
from app.services.story_diagnostics import (
    character_observation_memories,
    classify_opening,
    diagnose_novel,
    extract_explicit_habit_memories,
    merge_continuity_memories,
    render_continuity_ledger,
    render_opening_ledger,
)
from app.services.timeline_diagnostics import diagnose_timeline


class RepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        database = Database(Path(self.tempdir.name) / "test.db")
        database.initialize()
        self.repository = Repository(database)
        self.novel = self.repository.create(
            "novels",
            {
                "title": "试写",
                "genre": "悬疑",
                "premise": "一封来自未来的信",
                "style_guide": "克制，第三人称限知",
                "status": "连载中",
            },
        )

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_crud_and_chapter_context(self) -> None:
        character = self.repository.create(
            "characters",
            {
                "name": "林野",
                "role": "主角",
                "profile": "二十二岁记者",
                "voice": "短句",
                "behavior_rules": "不轻信陌生人",
                "arc": "从旁观到承担",
            },
            self.novel["id"],
        )
        self.repository.create(
            "world_entries",
            {"category": "时间规则", "title": "来信", "content": "只提前七天", "is_locked": True},
            self.novel["id"],
        )
        first = self.repository.create(
            "chapters",
            {
                "number": 1,
                "title": "雨夜",
                "goal": "收到信",
                "outline": "回家后发现信",
                "content": "信封没有邮戳。",
                "summary": "林野在雨夜收到无邮戳的信。",
                "status": "初稿",
            },
            self.novel["id"],
        )
        second = self.repository.create(
            "chapters",
            {
                "number": 2,
                "title": "",
                "goal": "验证信件",
                "outline": "",
                "content": "",
                "summary": "",
                "status": "草稿",
            },
            self.novel["id"],
        )

        context = self.repository.context_for_chapter(second["id"])
        self.assertEqual(context["novel"]["title"], "试写")
        self.assertEqual(context["characters"][0]["name"], "林野")
        self.assertEqual([item["id"] for item in context["previous_chapters"]], [first["id"]])

        memory = self.repository.create_memory(
            self.novel["id"],
            {
                "kind": "伏笔", "title": "未来来信", "content": "林野持有一封提前七天寄来的信",
                "entities": ["林野", "来信"], "importance": 5, "status": "有效",
            },
            source_chapter_id=first["id"],
            source_chapter_number=1,
        )
        relevant = self.repository.search_memories(self.novel["id"], "林野验证来信", limit=5)
        self.assertEqual(relevant[0]["id"], memory["id"])
        self.assertGreater(relevant[0]["relevance_score"], 0)
        self.repository.resolve_memories(self.novel["id"], [memory["id"]])
        self.assertEqual(self.repository.list_memories(self.novel["id"])[0]["status"], "已解决")

        updated = self.repository.patch("characters", character["id"], voice="几乎不用反问句")
        self.assertEqual(updated["voice"], "几乎不用反问句")

    def test_outline_segments_compile_by_chapter_and_gate_world_rules(self) -> None:
        self.repository.patch(
            "novels",
            self.novel["id"],
            outline_mode="blueprint",
            story_outline="终局秘密：父亲位于月背天门。",
        )
        segment = self.repository.create(
            "outline_segments",
            {
                "start_chapter": 1,
                "end_chapter": 10,
                "title": "星空重影",
                "entry_state": "沈观尚不相信修仙。",
                "outline": "第十章才确认父亲旧记录与重影有关。",
                "reveal_plan": (
                    "1-3｜只发现两组原始数据异常重复，不确认原因\n"
                    "4-6｜排查缓存和设备链路，只确认异常来自原始信号\n"
                    "7-10｜开始检索旧档案"
                ),
                "forbidden_reveals": "第十章前不得确认父亲与月背天门有关。",
                "priority": 0,
            },
            self.novel["id"],
        )
        chapter = self.repository.create(
            "chapters",
            {
                "number": 2,
                "title": "",
                "goal": "复核重复数据",
                "outline": "",
                "content": "",
                "summary": "",
                "status": "草稿",
            },
            self.novel["id"],
        )
        self.repository.create(
            "world_entries",
            {
                "category": "当前规则",
                "title": "原始数据",
                "content": "原始数据不可擅删。",
                "is_locked": True,
                "visibility": "all",
                "reveal_from_chapter": 1,
                "source_type": "author",
                "source_chapter_id": None,
            },
            self.novel["id"],
        )
        self.repository.create(
            "world_entries",
            {
                "category": "后台规则",
                "title": "规划器校验",
                "content": "只供规划器核对。",
                "is_locked": True,
                "visibility": "planner",
                "reveal_from_chapter": 1,
                "source_type": "author",
                "source_chapter_id": None,
            },
            self.novel["id"],
        )
        self.repository.create(
            "world_entries",
            {
                "category": "未来规则",
                "title": "月背天门",
                "content": "第八章后才允许使用。",
                "is_locked": True,
                "visibility": "all",
                "reveal_from_chapter": 8,
                "source_type": "author",
                "source_chapter_id": None,
            },
            self.novel["id"],
        )

        context = self.repository.context_for_chapter(chapter["id"])
        compiled = context["outline_context"]
        self.assertEqual(compiled["active_segments"][0]["id"], segment["id"])
        self.assertEqual(
            compiled["active_segments"][0]["current_directives"],
            ["只发现两组原始数据异常重复，不确认原因"],
        )
        self.assertFalse(compiled["active_segments"][0]["uses_full_blueprint"])
        self.assertNotIn("父亲位于月背天门", str(compiled["active_segments"]))
        self.assertEqual(
            [item["title"] for item in context["world_entries"]], ["原始数据"]
        )
        self.assertEqual(
            [item["title"] for item in context["planner_world_entries"]],
            ["原始数据", "规划器校验"],
        )

        missing = self.repository.outline_context_preview(self.novel["id"], 11)
        self.assertTrue(missing["missing_required_segment"])
        self.assertFalse(missing["writer_receives_master_outline"])

    def test_chapter_derived_world_rules_are_source_bound(self) -> None:
        chapter = self.repository.create(
            "chapters",
            {
                "number": 1,
                "title": "",
                "goal": "",
                "outline": "",
                "content": "样品在低温下分层。",
                "summary": "",
                "status": "初稿",
            },
            self.novel["id"],
        )
        self.repository.ensure_world_rule(
            self.novel["id"],
            {
                "category": "材料",
                "title": "低温分层",
                "content": "该批次样品会在低温下分层。",
            },
            visibility="all",
            reveal_from_chapter=2,
            source_type="chapter_ai",
            source_chapter_id=chapter["id"],
        )
        self.assertEqual(
            self.repository.list_for_novel("world_entries", self.novel["id"])[0][
                "source_chapter_id"
            ],
            chapter["id"],
        )
        self.repository.delete_derived_world_entries(chapter["id"])
        self.assertEqual(
            self.repository.list_for_novel("world_entries", self.novel["id"]), []
        )

    def test_delete_novel_cascades(self) -> None:
        chapter = self.repository.create(
            "chapters",
            {
                "number": 1, "title": "", "goal": "", "outline": "", "content": "",
                "summary": "", "status": "草稿",
            },
            self.novel["id"],
        )
        self.repository.delete("novels", self.novel["id"])
        with self.assertRaises(NotFoundError):
            self.repository.get("chapters", chapter["id"])

    def test_character_observations_are_source_bound_and_need_real_stability(self) -> None:
        self.repository.create(
            "characters",
            {
                "name": "沈观", "role": "主角", "profile": "工程师", "voice": "克制",
                "behavior_rules": "先核对证据", "arc": "从观测到承担",
            },
            self.novel["id"],
        )
        chapters = [
            self.repository.create(
                "chapters",
                {"number": number, "title": "", "goal": "", "outline": "", "content": content,
                 "summary": "", "status": "草稿"},
                self.novel["id"],
            )
            for number, content in [
                (1, "沈观核对复杂数据时，食指按了按太阳穴。"),
                (2, "模型再次失稳。沈观核对复杂数据时，食指又按了按太阳穴。"),
                (3, "他继续复核。"),
            ]
        ]
        first_result = {
            "memories": [], "continuity_facts": [],
            "character_observations": [{
                "character": "沈观", "trait_type": "习惯动作", "trait_key": "复杂数据建模时按太阳穴",
                "trigger": "核对复杂数据", "trait": "食指按太阳穴",
                "evidence_quote": "沈观核对复杂数据时，食指按了按太阳穴。", "basis": "单次观察",
            }],
        }
        first_memories = merge_continuity_memories(first_result, chapters[0]["content"])
        self.repository.replace_chapter_memories(chapters[0]["id"], first_memories)
        self.assertEqual(self.repository.stable_character_traits(self.novel["id"]), [])
        self.assertEqual(len(self.repository.pending_character_observations(self.novel["id"])), 1)

        second_result = {
            "memories": [], "continuity_facts": [],
            "character_observations": [{
                "character": "沈观", "trait_type": "习惯动作", "trait_key": "复杂数据建模时按太阳穴",
                "trigger": "核对复杂数据", "trait": "食指按太阳穴",
                "evidence_quote": "沈观核对复杂数据时，食指又按了按太阳穴。", "basis": "复现已有候选",
            }],
        }
        self.repository.replace_chapter_memories(
            chapters[1]["id"], merge_continuity_memories(second_result, chapters[1]["content"])
        )
        stable = self.repository.stable_character_traits(
            self.novel["id"], before_chapter_number=3
        )
        self.assertEqual(stable[0]["character"], "沈观")
        self.assertEqual(stable[0]["evidence_count"], 2)
        context = self.repository.context_for_chapter(chapters[2]["id"])
        self.assertIn("可追溯的稳定观察", render_context(context))

        # Replacing one source chapter removes its evidence and automatically
        # downgrades the trait instead of leaving a ghost in the character card.
        self.repository.replace_chapter_memories(chapters[1]["id"], [])
        self.assertEqual(self.repository.stable_character_traits(self.novel["id"]), [])
        self.assertEqual(len(self.repository.pending_character_observations(self.novel["id"])), 1)

    def test_explicit_habit_is_immediately_stable_but_fake_quote_is_dropped(self) -> None:
        chapter = self.repository.create(
            "chapters",
            {"number": 1, "title": "", "goal": "", "outline": "",
             "content": "每当数据互相矛盾，林野总会先把原始记录另存一份。", "summary": "", "status": "草稿"},
            self.novel["id"],
        )
        observation = {
            "character": "林野", "trait_type": "习惯动作", "trait_key": "矛盾数据先备份",
            "trigger": "数据互相矛盾", "trait": "先把原始记录另存一份",
            "evidence_quote": "每当数据互相矛盾，林野总会先把原始记录另存一份。", "basis": "明确稳定陈述",
        }
        rows = character_observation_memories(
            {"character_observations": [observation]}, chapter["content"]
        )
        self.assertEqual(rows[0]["status"], "有效")
        self.assertEqual(character_observation_memories(
            {"character_observations": [{**observation, "evidence_quote": "正文里并不存在"}]},
            chapter["content"],
        ), [])
        fallback_text = (
            "“这不可能。”沈观低语。他没有抬头看窗外，而是将右手食指按在太阳穴上，"
            "这是他试图在庞杂数据中建立逻辑模型时的习惯动作。"
        )
        fallback = extract_explicit_habit_memories(fallback_text, ["沈观", "林野"])
        self.assertEqual(fallback[0]["status"], "有效")
        self.assertEqual(fallback[0]["entities"], ["沈观"])
        self.assertIn("将右手食指按在太阳穴上", fallback[0]["content"])
        self.assertEqual(extract_explicit_habit_memories(
            "沈观下意识按了按太阳穴。", ["沈观"]
        ), [])


class PromptTests(unittest.TestCase):
    def test_logic_and_ai_style_rules_are_systemic_not_a_word_blacklist(self) -> None:
        self.assertIn("可观察事实→人物假设→验证动作→当前允许结论", PLANNER_SYSTEM)
        self.assertIn("对照和纠正只发生在正文已经建立了旧判断", WRITER_SYSTEM)
        self.assertIn("两个条件同时成立时允许", WRITER_SYSTEM)
        self.assertIn("排除结果会改变当前判断或下一步行动", WRITER_SYSTEM)
        self.assertNotIn("不是A，而是B", WRITER_SYSTEM)
        self.assertIn("不是禁词表", REVIEWER_SYSTEM)
        self.assertIn("character_observations", MEMORY_SYSTEM)
        text = (
            "他没有抬头看窗外，而是把食指按在太阳穴上。这是他建立逻辑模型时的习惯动作。\n\n"
            "那不是仪器的故障。那是深空中一颗心脏的声音。"
        )
        scan = analyze_prose(text)
        categories = {item["category"] for item in scan["candidates"]}
        self.assertIn("否定式伪细节候选", categories)
        self.assertIn("解释性尾巴候选", categories)
        self.assertIn("事实越级候选", categories)
        ledger = render_prose_diagnostic_ledger(text)
        self.assertIn("不是自动判错", ledger)
        self.assertIn("那不是仪器的故障", ledger)

    def test_prose_scan_tracks_contrast_families_and_explicit_similes(self) -> None:
        text = (
            "这不是杂音，而是雨刷器刮过玻璃的声音。\n\n"
            "它并非自然噪声，而是有人反复剪接的片段。\n\n"
            "那并非设备故障。那是走廊另一头传来的回声。\n\n"
            "声音像是隔着一层湿布。尾音像水纹一样散开。"
        )
        scan = analyze_prose(text)
        self.assertEqual(scan["syntax_shape_counts"]["同句否定对照"], 2)
        self.assertEqual(scan["syntax_shape_counts"]["跨句否定定性"], 1)
        self.assertEqual(scan["syntax_shape_counts"]["显性比喻"], 2)
        categories = {item["category"] for item in scan["candidates"]}
        self.assertIn("对照句式候选", categories)
        self.assertIn("事实越级候选", categories)
        self.assertIn("显性比喻候选", categories)
        ledger = render_prose_diagnostic_ledger(text)
        self.assertIn("单个术语、数字或对照句也可以完全合理", ledger)
        self.assertIn("句法族计数", ledger)

    def test_unmotivated_parallel_category_exclusion_is_a_hard_rewrite(self) -> None:
        text = (
            "“哒、哒哒、哒——”\n\n"
            "那不是人声，也不是乐器声，听起来像是某种机械结构在有节奏地撞击。"
        )
        scan = analyze_prose(text)
        self.assertEqual(scan["high_confidence_redundancy_count"], 1)
        self.assertEqual(scan["syntax_shape_counts"]["凭空并列分类排除"], 1)
        self.assertTrue(any(
            item["category"] == "凭空分类排除（高置信冗余）"
            for item in scan["candidates"]
        ))
        self.assertEqual(
            remove_unmotivated_category_exclusions(text),
            "“哒、哒哒、哒——”\n\n听起来像是某种机械结构在有节奏地撞击。",
        )
        ledger = render_prose_diagnostic_ledger(text)
        self.assertIn("单次命中也应直接返修", ledger)

        genuine_correction = (
            "苏琳说像人声，调音师却坚持那是乐器声。"
            "沈弈重放原始文件：那不是人声，也不是乐器声，"
            "听起来像是某种机械结构在撞击。"
        )
        genuine_scan = analyze_prose(genuine_correction)
        self.assertEqual(genuine_scan["high_confidence_redundancy_count"], 0)
        self.assertEqual(
            remove_unmotivated_category_exclusions(genuine_correction),
            genuine_correction,
        )

    def test_prose_scan_reports_technical_load_without_declaring_an_error(self) -> None:
        technical = (
            "他把采样率设为44.1kHz，查看RT60（混响时间）和频谱图，"
            "再将相位反转180度，用带通滤波处理200-500Hz的频段。"
        )
        scan = analyze_prose(technical)
        load = scan["technical_load"]
        self.assertGreaterEqual(load["number_unit_count"], 3)
        self.assertIn("RT60", load["english_acronym_examples"])
        self.assertEqual(load["dense_paragraph_count"], 1)
        self.assertTrue(any(
            item["category"] == "术语展示候选" for item in scan["candidates"]
        ))
        ledger = render_prose_diagnostic_ledger(technical)
        self.assertIn("术语负担", ledger)
        self.assertIn("不是自动判错", ledger)

        plain = analyze_prose("他重放录音。雨刷声隔几秒重复一次，苏琳也听出了求救节奏。")
        self.assertEqual(plain["technical_load"]["dense_paragraph_count"], 0)
        self.assertFalse(any(
            item["category"] == "术语展示候选" for item in plain["candidates"]
        ))

    def test_prose_scan_groups_generic_body_reactions_as_candidates(self) -> None:
        text = "听见门后那声响动，她瞳孔骤然缩紧，呼吸一滞，指节泛白。"
        scan = analyze_prose(text)
        self.assertGreaterEqual(scan["syntax_shape_counts"]["通用身体反应"], 3)
        self.assertTrue(any(
            item["category"] == "通用身体反应候选"
            for item in scan["candidates"]
        ))

    def test_relationship_guidance_follows_story_and_chapter_direction(self) -> None:
        context = {
            "novel": {"title": "春夜", "genre": "现代言情", "story_outline": "两位成年人从同事成为恋人"},
            "chapter": {"goal": "两人确认关系后第一次真正越过朋友边界", "outline": ""},
        }
        guidance = render_relationship_guidance(context)
        self.assertIn("不必一律在亲吻处仓促切断", guidance)
        self.assertIn("视角人物拥有完整欲望", guidance)
        self.assertNotIn("女性角色拥有完整欲望", guidance)
        self.assertIn("关系后果", guidance)
        female_guidance = render_relationship_guidance({
            "novel": {"title": "春夜", "genre": "女频现代言情", "story_outline": "女性成长与爱情"},
            "chapter": {"goal": "确认关系", "outline": ""},
        })
        self.assertIn("女性角色拥有完整欲望", female_guidance)
        unrelated = render_relationship_guidance({
            "novel": {"title": "矿山", "genre": "工业", "story_outline": "修复机器"},
            "chapter": {"goal": "更换轴承", "outline": ""},
        })
        self.assertEqual(unrelated, "")
        fixed = render_relationship_safety()
        self.assertIn("明确为成年人", fixed)
        self.assertIn("具备判断与同意能力", fixed)
        self.assertIn("没有亲密情节时", fixed)

    def test_adult_mode_only_adds_separate_model_guidance_and_keeps_fixed_boundary(self) -> None:
        context = {
            "novel": {"adult_mode": True, "adult_prompt": "关系推进必须改变人物之后的相处方式"},
        }
        guidance = render_adult_mode_guidance(context)
        self.assertIn("已由作者选择成人模式", guidance)
        self.assertIn("关系推进必须改变", guidance)
        self.assertIn("以固定边界为准", guidance)
        self.assertEqual(render_adult_mode_guidance({"novel": {"adult_mode": False}}), "")

    def test_genre_modules_are_combined_and_do_not_request_style_imitation(self) -> None:
        novel = {
            "title": "废土列车",
            "genre": "末日无限流",
            "premise": "幸存者乘列车进入不同副本寻找灾变真相",
            "story_outline": "每站完成生存任务，最终决定是否重启文明。",
        }
        modules = select_genre_modules(novel)
        self.assertEqual([item.id for item in modules], ["infinite_instance", "scifi_apocalypse"])
        guidance = render_genre_guidance(novel)
        self.assertIn("规则只写角色能接触到的部分", guidance)
        self.assertIn("核心技术、灾难或社会机制", guidance)
        self.assertIn("不得复制原文、专有设定", guidance)
        public = public_genre_guidance(novel)
        self.assertTrue(public["matched"])
        self.assertEqual(len(public["modules"]), 2)

    def test_genre_fallback_uses_common_quality_rules(self) -> None:
        guidance = render_genre_guidance({"title": "未命名", "genre": "", "story_outline": "一段旅途"})
        self.assertIn("通用质量基线", guidance)
        self.assertIn("不擅自套用热门类型模板", guidance)

    def test_fanfiction_gets_canon_style_and_innovation_guidance(self) -> None:
        novel = {
            "title": "忍界回声",
            "genre": "火影同人重生",
            "premise": "一个普通医疗忍者改变原作中的一次救援结果",
            "story_outline": "从一次偏离点推演新的队伍关系与战争后果",
        }
        modules = select_genre_modules(novel)
        self.assertEqual(modules[0].id, "fanfiction_derivative")
        self.assertTrue(any(item.id == "transmigration_rebirth" for item in modules))
        public = public_genre_guidance(novel)
        self.assertTrue(public["modules"][0]["style_profile"])
        self.assertTrue(public["modules"][0]["innovation_patterns"])
        guidance = render_genre_guidance(novel)
        self.assertIn("原作事实账本", guidance)
        self.assertIn("匹配文风", guidance)
        self.assertIn("融合创新方向", guidance)
        self.assertIn("不得复制", guidance)

    def test_character_craft_is_routed_by_task_instead_of_one_large_template(self) -> None:
        context = {"novel": {"genre": "悬疑"}}
        outline = render_craft_guidance(context, "outline")
        plan = render_craft_guidance(context, "plan")
        write = render_craft_guidance(context, "write")
        review = render_craft_guidance(context, "review")
        self.assertIn("核心欲望", outline)
        self.assertIn("关键选择", plan)
        self.assertIn("外貌", write)
        self.assertIn("证据门槛", review)
        self.assertNotIn("外貌", outline)
        public = public_craft_guidance()
        self.assertEqual(len(public["modules"]), 12)
        self.assertIn("不会把全部技巧", public["strategy"])

    def test_opening_ledger_treats_variation_as_author_overridable_default(self) -> None:
        chapters = [
            {"number": 1, "content": "雨水敲在玻璃窗上。\n\n林野抬起头。"},
            {"number": 2, "content": "办公室里，冷气开得很足。\n\n电话响了。"},
        ]
        self.assertEqual(classify_opening(chapters[0]["content"]), "环境 / 时空交代")
        ledger = render_opening_ledger(chapters)
        self.assertIn("默认变体建议", ledger)
        self.assertIn("若作者已经指定开篇，则本建议自动失效", ledger)
        self.assertNotIn("硬约束", ledger)
        self.assertNotIn("不得再从天气、光线", ledger)

    def test_author_priority_classifies_explicit_partial_and_open_outlines(self) -> None:
        context = {
            "novel": {"style_guide": "克制写实"},
            "chapter": {"goal": "", "outline": ""},
            "outline_context": {"active_segments": []},
        }
        explicit_goal = (
            "本章只写沈观整理桌上资料，确认一份名单；"
            "禁止制造其他冲突；不得新增章末悬念、陌生来电或威胁。"
        )
        coverage, _ = determine_outline_coverage(context, explicit_goal)
        self.assertEqual(coverage, OUTLINE_COVERAGE_EXPLICIT)
        contract = render_author_priority_contract(context, explicit_goal)
        self.assertIn("明确执行", contract)
        self.assertIn(explicit_goal, contract)
        self.assertIn("作者明确禁止新增冲突", contract)
        self.assertIn("作者明确取消或限制钩子", contract)
        self.assertIn("不得新增大纲外冲突", contract)

        coverage, _ = determine_outline_coverage(context, "沈观复核数据")
        self.assertEqual(coverage, OUTLINE_COVERAGE_PARTIAL)
        coverage, _ = determine_outline_coverage(context, "继续写")
        self.assertEqual(coverage, OUTLINE_COVERAGE_OPEN)

    def test_author_contract_postprocessing_persists_exact_prohibitions(self) -> None:
        context = {
            "novel": {"style_guide": "克制写实"},
            "chapter": {"goal": "", "outline": ""},
            "outline_context": {"active_segments": []},
        }
        goal = (
            "本章只写沈观整理桌上资料，确认一份名单；"
            "禁止制造其他冲突；不得新增章末悬念。"
        )
        result = apply_author_contract_to_plan(
            {
                "author_contract": [],
                "author_override_notes": [],
                "must_avoid": [],
                "outline": "整理资料并确认名单。",
                "beats": ["整理资料", "确认名单"],
                "ending_hook": "按作者要求自然收束",
                "continuity_checks": [],
            },
            context,
            goal,
        )
        self.assertEqual(result["outline_coverage"], OUTLINE_COVERAGE_EXPLICIT)
        self.assertIn(f"本次作者直接要求原文：{goal}", result["author_contract"])
        self.assertTrue(
            any("禁止制造其他冲突" in item for item in result["must_avoid"])
        )
        self.assertTrue(
            any("不得新增章末悬念" in item for item in result["must_avoid"])
        )
        self.assertTrue(
            any("取消通用“必须设置冲突" in item for item in result["author_override_notes"])
        )
        self.assertTrue(
            any("取消通用章末钩子" in item for item in result["author_override_notes"])
        )
        rendered = format_plan(result)
        self.assertIn("【大纲执行模式】\n明确执行", rendered)
        self.assertIn("【作者优先级裁决】", rendered)
        self.assertIn(goal, rendered)

    def test_continuity_ledger_preserves_exact_departure_time(self) -> None:
        context = {
            "previous_chapters": [{
                "number": 2,
                "content": "她买下车票。清晨六点十五分，临江发往青县的最早一班大巴。",
                "summary": "她准备去青县。",
            }],
            "hard_continuity_memories": [],
        }
        ledger = render_continuity_ledger(context)
        self.assertIn("六点十五分", ledger)
        self.assertIn("不能在同一行程中变成“五点半已经抵达”", ledger)
        merged = merge_continuity_memories({
            "memories": [],
            "continuity_facts": [{
                "category": "行程", "subject": "临江至青县大巴",
                "fact": "大巴清晨六点十五分从临江发车",
                "source_quote": "清晨六点十五分",
            }],
        })
        self.assertEqual(merged[0]["kind"], "行程")
        self.assertEqual(merged[0]["importance"], 5)
        diagnostic = diagnose_novel([
            {"number": 2, "title": "买票", "content": "清晨六点十五分，临江前往青县的长途大巴，最早的一班。"},
            {"number": 3, "title": "抵达", "content": "清晨五点半，长途大巴停在青县车站。"},
        ])
        self.assertEqual(diagnostic["issues"][0]["between"], "第2章 → 第3章")
        self.assertEqual(diagnostic["issues"][0]["category"], "时间线冲突")

    def test_outline_information_firewall_separates_planner_and_writer(self) -> None:
        novel = {
            "title": "人间铸天",
            "genre": "现代修仙科幻",
            "premise": "秘密核心设想：沈观跨越六百年解放盘古域",
            "story_outline": "终局秘密：人类所在宇宙是高维试验田。",
            "volume_outline": "数百年后文明共同飞升。",
            "planned_ending": "沈观拒绝成为新盘古。",
            "style_guide": "现代现实感与宇宙苍茫感",
            "writing_rules": "后期使用文明金丹意象",
            "forbidden_patterns": "玄都君登场前不得暴露身份",
            "outline_mode": "blueprint",
        }
        segments = [{
            "id": 1,
            "start_chapter": 1,
            "end_chapter": 10,
            "title": "星空重影",
            "entry_state": "沈观只相信可重复观测。",
            "outline": "第十章揭示父亲早已见过同一现象。",
            "reveal_plan": "1-3｜只发现不同坐标的数据重复，不确认原因\n4-6｜确认异常来自原始信号",
            "forbidden_reveals": "不得出现高维试验田，也不得暗示父亲结局。",
            "priority": 0,
        }]
        compiled = compile_outline_context(novel, segments, 2)
        context = {
            "novel": novel,
            "characters": [{
                "name": "沈观",
                "role": "主角",
                "profile": "深空阵列数据工程师，终局成为文明奠基者",
                "voice": "克制",
                "behavior_rules": "先保留原始数据",
                "arc": "六百年后主动拆分自身神权",
            }],
            "world_entries": [],
            "planner_world_entries": [],
            "outline_context": compiled,
            "chapter": {
                "number": 2,
                "title": "复核",
                "goal": "复查两组重复数据",
                "outline": "只确认重复来自不同坐标，暂不解释原因。",
                "internal_plan": "",
            },
            "previous_chapters": [{
                "number": 1,
                "title": "误差",
                "goal": "保存异常数据",
                "outline": "只确认噪声重复",
                "content": "沈观保存了两份不同坐标的原始数据。",
                "summary": (
                    "沈观保存两份不同坐标的异常数据。"
                    "【伏笔与未决事项】这预示盘古域是高维试验田。"
                ),
            }],
            "relevant_memories": [],
        }

        planner_prompt = build_plan_prompt(context, "复查两组重复数据", 3000)
        self.assertIn("只发现不同坐标的数据重复", planner_prompt)
        self.assertIn("沈观保存两份不同坐标的异常数据", planner_prompt)
        self.assertNotIn("高维试验田", planner_prompt)
        self.assertNotIn("盘古域", planner_prompt)
        self.assertNotIn("文明金丹", planner_prompt)
        self.assertNotIn("玄都君", planner_prompt)
        self.assertNotIn("六百年", planner_prompt)
        self.assertNotIn("文明奠基者", planner_prompt)
        self.assertNotIn("父亲早已见过", planner_prompt)
        self.assertNotIn("沈观拒绝成为新盘古", planner_prompt)

        writer_prompt = build_writer_prompt(context, 3000)
        self.assertIn("章节信息防火墙", writer_prompt)
        self.assertNotIn("高维试验田", writer_prompt)
        self.assertNotIn("父亲早已见过", writer_prompt)
        self.assertNotIn("六百年后主动拆分", writer_prompt)
        self.assertNotIn("沈观拒绝成为新盘古", writer_prompt)
        self.assertNotIn("盘古域", writer_prompt)
        self.assertNotIn("文明金丹", writer_prompt)
        self.assertNotIn("玄都君", writer_prompt)
        self.assertNotIn("当前细化大纲", writer_prompt)

        parsed = parse_reveal_plan("第1章｜发现误差\n第2-4章：排查设备\n无章号说明")
        self.assertEqual(
            [(item["start_chapter"], item["end_chapter"]) for item in parsed],
            [(1, 1), (2, 4)],
        )
        formatted = format_reveal_nodes(
            [
                {"start_chapter": 1, "end_chapter": 2, "guidance": "排查数据"},
                {"start_chapter": 3, "end_chapter": 4, "guidance": "完成交叉验证"},
            ],
            1,
            4,
        )
        self.assertIn("1-2｜排查数据", formatted)
        with self.assertRaisesRegex(ValueError, "缺少第3"):
            format_reveal_nodes(
                [{"start_chapter": 1, "end_chapter": 2, "guidance": "排查数据"}],
                1,
                4,
            )
        timed = format_reveal_nodes(
            [
                {
                    "start_chapter": 5,
                    "end_chapter": 5,
                    "time_start": "腊月初九午时",
                    "time_end": "腊月初九午后",
                    "elapsed": "约两个时辰",
                    "guidance": "迁送受伤妖兽。",
                }
            ],
            5,
            5,
            require_time=True,
            require_per_chapter=True,
        )
        self.assertIn(
            "第5章｜【时间：腊月初九午时→腊月初九午后｜经过：约两个时辰】",
            timed,
        )
        with self.assertRaisesRegex(ValueError, "缺少起始时间"):
            format_reveal_nodes(
                [
                    {
                        "start_chapter": 5,
                        "end_chapter": 5,
                        "guidance": "迁送受伤妖兽。",
                    }
                ],
                5,
                5,
                require_time=True,
                require_per_chapter=True,
            )

        disclosure_gap = compile_outline_context(novel, segments, 8)
        self.assertTrue(disclosure_gap["missing_required_disclosure"])
        self.assertTrue(disclosure_gap["planning_blocked"])
        self.assertFalse(
            disclosure_gap["active_segments"][0]["uses_full_blueprint"]
        )
        self.assertNotIn(
            "父亲早已见过",
            "\n".join(
                disclosure_gap["active_segments"][0]["current_directives"]
            ),
        )

    def test_timeline_diagnostics_separates_layers_and_detects_regression(self) -> None:
        report = diagnose_timeline(
            [
                {
                    "number": 1,
                    "title": "开书",
                    "content": (
                        "史弟孵在寝室看着电脑。凌晨两点半，他写下第一行正文。\n"
                        "……\n腊月初九午后，许照野出了门。"
                    ),
                },
                {
                    "number": 2,
                    "title": "倒退",
                    "content": "腊月初九辰时，许照野已经站在城门前。",
                },
            ],
            [
                {
                    "id": 1,
                    "start_chapter": 1,
                    "end_chapter": 2,
                    "title": "试写",
                    "priority": 0,
                    "reveal_plan": (
                        "第1章｜【时间：书中层腊月初九午后→书中层腊月初九傍晚"
                        "｜经过：约半日】开书并切入书中。\n"
                        "第2章｜【时间：书中层腊月初九辰时→书中层腊月初九上午"
                        "｜经过：约两个时辰】继续行动。"
                    ),
                }
            ],
        )
        self.assertTrue(
            any(item["category"] == "跨章时间倒退" for item in report["issues"])
        )
        self.assertTrue(
            any(
                item["category"]
                in {"跨章细纲时间倒退", "相邻细纲时辰倒退"}
                for item in report["issues"]
            )
        )
        chapter_one_layers = {
            item["layer"] for item in report["chapters"][0]["layers"]
        }
        self.assertEqual(chapter_one_layers, {"现实层", "书中层"})

    def test_overlapping_outline_segments_use_one_highest_precedence_layer(self) -> None:
        novel = {"outline_mode": "blueprint"}
        segments = [
            {
                "id": 1,
                "start_chapter": 1,
                "end_chapter": 10,
                "title": "宽范围旧细纲",
                "reveal_plan": "1-10｜沿用宽范围安排",
                "priority": 5,
            },
            {
                "id": 2,
                "start_chapter": 4,
                "end_chapter": 6,
                "title": "同优先级局部细纲",
                "reveal_plan": "4-6｜只执行局部安排",
                "priority": 5,
            },
            {
                "id": 3,
                "start_chapter": 5,
                "end_chapter": 5,
                "title": "低优先级单章细纲",
                "reveal_plan": "第5章｜制造不应出现的新冲突",
                "priority": 4,
            },
        ]

        compiled = compile_outline_context(novel, segments, 5)
        self.assertEqual(len(compiled["active_segments"]), 1)
        self.assertEqual(compiled["active_segments"][0]["id"], 2)
        self.assertEqual(
            compiled["active_segments"][0]["current_directives"],
            ["只执行局部安排"],
        )
        self.assertNotIn("沿用宽范围安排", str(compiled["active_segments"]))
        self.assertNotIn("制造不应出现的新冲突", str(compiled["active_segments"]))
        self.assertIn("同时命中3份细纲", "\n".join(compiled["warnings"]))

        priority_wins = compile_outline_context(
            novel,
            [
                {
                    "id": 4,
                    "start_chapter": 1,
                    "end_chapter": 10,
                    "title": "高优先级宽范围",
                    "reveal_plan": "1-10｜服从高优先级安排",
                    "priority": 8,
                },
                {
                    "id": 5,
                    "start_chapter": 5,
                    "end_chapter": 5,
                    "title": "低优先级单章",
                    "reveal_plan": "第5章｜服从低优先级安排",
                    "priority": 7,
                },
            ],
            5,
        )
        self.assertEqual(
            priority_wins["active_segments"][0]["current_directives"],
            ["服从高优先级安排"],
        )

    def test_context_and_structured_formatters(self) -> None:
        context = {
            "novel": {
                "title": "试写", "genre": "悬疑", "premise": "未来来信", "style_guide": "克制",
                "story_outline": "追查来信来源", "volume_outline": "第一阶段验证来信",
                "planned_ending": "切断来信循环", "writing_rules": "第三人称限知",
                "forbidden_patterns": "禁止一次性解释谜底",
            },
            "characters": [{
                "name": "林野", "role": "主角", "profile": "记者", "voice": "短句",
                "behavior_rules": "谨慎", "arc": "承担责任",
            }],
            "world_entries": [{"category": "时间", "title": "来信", "content": "提前七天", "is_locked": 1}],
            "previous_chapters": [{"number": 1, "title": "雨夜", "summary": "收到信"}],
        }
        rendered = render_context(context)
        self.assertIn("锁定规则", rendered)
        self.assertIn("第1章 雨夜：收到信", rendered)
        self.assertNotIn("第一阶段验证来信", rendered)
        self.assertNotIn("切断来信循环", rendered)
        self.assertNotIn("人物弧线", rendered)
        self.assertIn("章节信息防火墙", rendered)
        self.assertNotIn("禁止一次性解释谜底", rendered)
        self.assertIn("自动题材写作策略", rendered)
        self.assertIn("悬疑 / 推理 / 规则怪谈", rendered)
        self.assertIn("最近章节差异化账本", rendered)
        self.assertIn("所有作品固定的亲密关系边界", rendered)
        self.assertIn("明确为成年人", rendered)

        plan = format_plan({
            "author_contract": ["开篇先让林野面对一封会改变调查方向的信"],
            "reader_hook": "信上的日期来自七天后，第一屏即建立问题",
            "chapter_payoff": "林野查到信件由报社内部送入，调查范围被实际缩小",
            "outline": "验证信件", "beats": ["查邮戳", "发现日期"], "ending_hook": "电话响起",
            "character_focus": "林野必须在公开线索与保护消息源之间作出选择",
            "handoff_check": "承接上一章收到来信后的调查决定",
            "opening_design": "从林野把信封放到鉴定台上的动作切入",
            "variation_strategy": "不用雨夜异常开场，改从白天的职业调查进入",
            "evidence_chain": ["无邮戳是观察→可能来自内部投递→查门禁→本章只能确认投递路径异常"],
            "revelation_boundary": "只确认投递路径异常，不确认寄信人",
            "reader_access_plan": ["只需看懂邮戳缺失会改变调查方向，不讲鉴定教材"],
            "internal_fact_check": ["RT60 与 FAT32 只供后台核对，不进入作者章纲"],
            "continuity_checks": ["来信只提前七天"],
        })
        self.assertIn("2. 发现日期", plan)
        self.assertIn("与最近章节的差异", plan)
        self.assertIn("人物行动与弧光", plan)
        self.assertIn("与上一章直接衔接", plan)
        self.assertIn("开篇设计", plan)
        self.assertIn("证据链与结论上限", plan)
        self.assertIn("读者如何看懂本章", plan)
        self.assertNotIn("专业对象与流程账本", plan)
        self.assertIn("第一屏为什么能抓住读者", plan)
        self.assertIn("本章给读者的实际回报", plan)
        self.assertNotIn("RT60", plan)
        self.assertIn("RT60", format_internal_plan({
            "internal_fact_check": ["RT60 与 FAT32 只供后台核对，不进入作者章纲"]
        }))
        memory = format_memory({
            "summary": "林野确认信件异常。", "events": ["查验邮戳"], "state_changes": [],
            "relationship_changes": [], "foreshadowing": ["未知来电"], "memories": [],
            "continuity_facts": [{"subject": "林野", "fact": "当晚仍在报社", "category": "地点", "source_quote": "报社"}],
            "character_observations": [{
                "character": "林野", "trigger": "核对来源", "trait": "先保存原件",
                "basis": "明确稳定陈述",
            }],
            "resolved_memory_ids": [],
        })
        self.assertIn("【伏笔与未决事项】未知来电", memory)
        self.assertIn("【硬连续性事实】林野：当晚仍在报社", memory)
        self.assertIn("【人物行为观察】林野：核对来源时，先保存原件", memory)


if __name__ == "__main__":
    unittest.main()
