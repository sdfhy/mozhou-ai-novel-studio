from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .prose_diagnostics import analyze_prose


ENVIRONMENT_TERMS = (
    "阳光", "月光", "灯光", "光影", "夜色", "晨光", "暮色", "雨", "雪", "风",
    "空气", "冷气", "温度", "气味", "雾", "天空", "窗外", "天边", "室内",
    "办公室", "会议室", "厂区", "街道", "车站", "会展中心", "咖啡厅", "茶室",
)
TIME_OR_PLACE_START = re.compile(
    r"^(?:二?[〇零一二三四五六七八九十百千\d]{2,4}年(?:初春|盛春|春末|初夏|盛夏|夏末|初秋|深秋|初冬|隆冬)?|"
    r"凌晨|清晨|早晨|早上|上午|中午|下午|傍晚|晚上|深夜|次日|翌日|"
    r"[^，。！？]{1,24}(?:里|内|外|门口|路口|车站|会场|厂区|办公室|会议室))[，,]"
)
EXACT_TIME = re.compile(
    r"(?:凌晨|清晨|早晨|早上|上午|中午|下午|傍晚|晚上|深夜)?"
    r"(?:[零〇一二三四五六七八九十两\d]{1,3})"
    r"(?:点|时)(?:[零〇一二三四五六七八九十两\d]{1,3}分|半|一刻|三刻)?"
    r"(?![点儿])"
    r"|\b\d{1,2}:\d{2}\b"
)
DATE_OR_DEADLINE = re.compile(
    r"(?:\d{4}年\d{1,2}月\d{1,2}日|"
    r"[零〇一二三四五六七八九十两\d]+(?:分钟|小时|天|日|周|个月|月|年)"
    r"(?:前|后|内|之内|以后|以前|倒计时|期限|截止))"
)
SCHEDULE_WORDS = ("发车", "出发", "启程", "抵达", "到达", "开车", "班车", "航班", "列车", "车票")
DEPARTURE_WORDS = ("发车", "出发", "启程", "最早一班", "最早的一班", "车票", "航班", "列车")
ARRIVAL_WORDS = ("抵达", "到达", "停在", "下车")
CLOCK_PARTS = re.compile(
    r"(?P<period>凌晨|清晨|早晨|早上|上午|中午|下午|傍晚|晚上|深夜)?"
    r"(?P<hour>[零〇一二三四五六七八九十两\d]{1,3})(?:点|时)"
    r"(?P<minute>[零〇一二三四五六七八九十两\d]{1,3}分|半|一刻|三刻)?"
    r"(?![点儿])"
)
EXPLICIT_HABIT_TAIL = re.compile(
    r"(?P<action>[^。！？\n]{2,90}?)[，,]?这是(?:他|她|其)"
    r"(?P<trigger>[^。！？\n]{1,50}?)时的(?:习惯动作|习惯)[。！？]?"
)


def _nonempty_lines(text: str) -> list[str]:
    return [line.strip() for line in str(text or "").splitlines() if line.strip()]


def _factual_summary_head(text: str) -> str:
    return str(text or "").split("【", 1)[0].strip()


def classify_opening(text: str) -> str:
    lines = _nonempty_lines(text)
    if not lines:
        return "无正文"
    first = lines[0]
    sample = " ".join(lines[:2])[:260]
    if first.startswith(("“", "‘", '"', "'")):
        return "对话切入"
    if TIME_OR_PLACE_START.search(first) or any(term in first for term in ENVIRONMENT_TERMS):
        return "环境 / 时空交代"
    if any(word in sample for word in ("电话响", "门被", "警报", "撞开", "冲进", "砸在", "递到", "推到")):
        return "事件切入"
    if any(word in first for word in ("合同", "协议", "账单", "信封", "照片", "报告", "手机", "屏幕")):
        return "物件 / 信息切入"
    if re.search(r"[\u4e00-\u9fff]{2,4}(?:抬手|起身|停下|推开|按下|拿起|放下|转身|走|跑|看|问|说)", sample):
        return "人物行动切入"
    return "叙述切入"


def render_opening_ledger(chapters: list[dict[str, Any]]) -> str:
    recent = chapters[-6:]
    if not recent:
        return "这是全书开篇，没有历史开篇类型。根据第一章真正的戏剧任务选择切入点。"
    rows = []
    types = []
    for chapter in recent:
        opening_type = classify_opening(str(chapter.get("content", "")))
        types.append(opening_type)
        first_line = (_nonempty_lines(str(chapter.get("content", ""))) or ["（无正文）"])[0]
        rows.append(
            f"- 第{chapter.get('number', '?')}章：{opening_type}｜{first_line[:90]}"
        )
    counts = Counter(types)
    latest_environment_run = 0
    for item in reversed(types):
        if item != "环境 / 时空交代":
            break
        latest_environment_run += 1
    warning = ""
    if latest_environment_run >= 2:
        warning = (
            "\n默认变体建议：最近连续两章以上都是“环境 / 时空交代”。若作者本章大纲没有明确指定"
            "环境、时空或仪式性重复开篇，可改从人物动作、话语、尚未处理的后果或具体物件进入；"
            "若作者已经指定开篇，则本建议自动失效。"
        )
    dominant = counts.most_common(1)[0]
    return (
        "最近开篇已被结构化分类；差异必须服务本章，不要求机械轮换。\n"
        + "\n".join(rows)
        + f"\n近六章最高频：{dominant[0]}（{dominant[1]}次）。"
        + warning
    )


def extract_continuity_sentences(chapters: list[dict[str, Any]], limit: int = 14) -> list[str]:
    found: list[str] = []
    for chapter in chapters[-3:]:
        content = str(chapter.get("content", ""))
        sentences = re.split(r"(?<=[。！？!?])\s*|\n+", content)
        for sentence in sentences:
            compact = " ".join(sentence.split())
            if not compact or len(compact) > 220:
                continue
            has_time = bool(EXACT_TIME.search(compact) or DATE_OR_DEADLINE.search(compact))
            has_schedule = any(word in compact for word in SCHEDULE_WORDS)
            if has_time or (has_schedule and any(char.isdigit() for char in compact)):
                entry = f"第{chapter.get('number', '?')}章原文：{compact}"
                if entry not in found:
                    found.append(entry)
    return found[-limit:]


def render_continuity_ledger(context: dict[str, Any]) -> str:
    previous = context.get("previous_chapters", [])
    if not previous:
        return "这是第一章，没有上一章可衔接。仍须保持作者总纲、人物和世界规则一致。"
    last = previous[-1]
    ending = (
        str(last.get("content", ""))[-650:].strip()
        or _factual_summary_head(last.get("summary", ""))
    )
    exact_facts = extract_continuity_sentences(previous)
    memory_rows = []
    for item in context.get("hard_continuity_memories", []):
        source = f"第{item.get('source_chapter_number')}章" if item.get("source_chapter_number") else "作者记录"
        memory_rows.append(f"- [{source}｜{item.get('kind', '事实')}] {item.get('title')}：{item.get('content')}")
    return (
        f"上一章是第{last.get('number', '?')}章。以下结尾原文是直接衔接的最高优先依据：\n{ending or '（无正文）'}\n\n"
        "自动提取的精确时间与期限：\n"
        + ("\n".join(f"- {item}" for item in exact_facts) if exact_facts else "- 未发现明确时间表达；不应自行补出精确钟点。")
        + "\n\n长期硬事实：\n"
        + ("\n".join(memory_rows) if memory_rows else "- 暂无独立硬事实卡；以上一章原文和摘要为准。")
        + "\n\n连续性规则：先核对上一章最后动作、时间、地点、人物状态与未完成意图，再设计本章第一拍。"
        "“六点十五分发车”不能在同一行程中变成“五点半已经抵达”；如果路程用时未给出，使用相对时间或补充合理经过，"
        "不得擅自改旧数字。发现资料互相矛盾时，保留较早正文中的明确事实，并在方案中标出冲突。"
    )


def character_observation_memories(
    result: dict[str, Any], source_text: str | None = None
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in result.get("character_observations", []):
        if not isinstance(item, dict):
            continue
        character = str(item.get("character", "")).strip()
        trait_type = str(item.get("trait_type", "习惯动作")).strip() or "习惯动作"
        trait_key = str(item.get("trait_key", "")).strip()
        trigger = str(item.get("trigger", "")).strip()
        trait = str(item.get("trait", "")).strip()
        quote = str(item.get("evidence_quote", "")).strip()
        basis = str(item.get("basis", "单次观察")).strip() or "单次观察"
        if not character or not trait_key or not trait or not quote:
            continue
        if source_text is not None and quote not in source_text:
            continue
        content = f"{character}{'在' + trigger + '时' if trigger and trigger != '未明确' else ''}，{trait}"
        rows.append({
            "kind": "人物习惯",
            "title": f"{character}｜{trait_type}｜{trait_key}",
            "content": content,
            "entities": [character],
            "importance": 4,
            # A repeated candidate is confirmed dynamically only when the same
            # key exists in another source chapter. This avoids trusting a model
            # label without the underlying evidence rows.
            "status": "有效" if "明确稳定" in basis else "候选",
        })
    return rows


def extract_explicit_habit_memories(
    source_text: str, known_characters: list[str]
) -> list[dict[str, Any]]:
    """Deterministic fallback for an explicit narrator-declared habit.

    It deliberately handles only high-confidence wording. One-off actions such
    as “下意识按了按太阳穴” are left to the cross-chapter candidate mechanism.
    """

    text = str(source_text or "")
    names = [str(name).strip() for name in known_characters if str(name).strip()]
    rows: list[dict[str, Any]] = []
    for match in EXPLICIT_HABIT_TAIL.finditer(text):
        before = text[:match.start()]
        mentioned = [
            (before.rfind(name), name) for name in names if before.rfind(name) >= 0
        ]
        if not mentioned:
            continue
        _, character = max(mentioned)
        action = " ".join(match.group("action").split()).strip("，,；; ")
        if "而是" in action:
            action = action.rsplit("而是", 1)[-1].strip()
        action = re.sub(r"^(?:他|她|其|却|只|会|总会|总是)+", "", action).strip()
        trigger = " ".join(match.group("trigger").split()).strip("，,；; ")
        if not action or not trigger:
            continue
        if trigger.startswith("试图在"):
            trigger = trigger[2:]
        condition = trigger if trigger.startswith(("在", "当", "面对", "遇到")) else f"在{trigger}"
        trait_key = re.sub(r"[，。！？、；：:\s]", "", f"{condition}时{action}")[:42]
        rows.append({
            "kind": "人物习惯",
            "title": f"{character}｜习惯动作｜{trait_key}",
            "content": f"{character}{condition}时，{action}",
            "entities": [character],
            "importance": 4,
            "status": "有效",
        })
    return rows


def merge_continuity_memories(
    result: dict[str, Any], source_text: str | None = None,
    known_characters: list[str] | None = None,
) -> list[dict[str, Any]]:
    memories = [
        dict(item) for item in result.get("memories", [])
        if isinstance(item, dict) and str(item.get("kind", "")).strip() != "人物习惯"
    ]
    existing = {str(item.get("content", "")).strip() for item in memories}
    for fact in result.get("continuity_facts", []):
        if not isinstance(fact, dict):
            continue
        subject = str(fact.get("subject", "本章")).strip() or "本章"
        value = str(fact.get("fact", "")).strip()
        quote = str(fact.get("source_quote", "")).strip()
        if not value:
            continue
        content = value if not quote or quote in value else f"{value}（原文：{quote}）"
        if content in existing:
            continue
        category = str(fact.get("category", "状态")).strip() or "状态"
        memories.append({
            "kind": category,
            "title": f"{subject}｜{category}",
            "content": content,
            "entities": [subject],
            "importance": 5 if category in {"时间", "期限", "行程"} else 4,
            "status": "有效",
        })
        existing.add(content)
    for observation in character_observation_memories(result, source_text):
        content = str(observation.get("content", "")).strip()
        if not content or content in existing:
            continue
        memories.append(observation)
        existing.add(content)
    if source_text is not None and known_characters:
        existing_titles = {str(item.get("title", "")).strip() for item in memories}
        for observation in extract_explicit_habit_memories(source_text, known_characters):
            content = str(observation.get("content", "")).strip()
            title = str(observation.get("title", "")).strip()
            if not content or content in existing or title in existing_titles:
                continue
            memories.append(observation)
            existing.add(content)
            existing_titles.add(title)
    return memories


def _chinese_number(value: str) -> int | None:
    value = value.strip().rstrip("分")
    if value.isdigit():
        return int(value)
    digits = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if value == "十":
        return 10
    if "十" in value:
        left, right = value.split("十", 1)
        tens = digits.get(left, 1) if left else 1
        ones = digits.get(right, 0) if right else 0
        return tens * 10 + ones
    if len(value) == 1:
        return digits.get(value)
    return None


def _clock_minutes(sentence: str) -> tuple[int, str] | None:
    match = CLOCK_PARTS.search(sentence)
    if not match:
        return None
    hour = _chinese_number(match.group("hour"))
    if hour is None:
        return None
    minute_text = match.group("minute") or ""
    if minute_text == "半":
        minute = 30
    elif minute_text == "一刻":
        minute = 15
    elif minute_text == "三刻":
        minute = 45
    elif minute_text:
        parsed = _chinese_number(minute_text)
        minute = parsed if parsed is not None else 0
    else:
        minute = 0
    period = match.group("period") or ""
    if period in {"下午", "傍晚", "晚上"} and hour < 12:
        hour += 12
    if period == "中午" and hour < 11:
        hour += 12
    return hour * 60 + minute, period


def _sentences(text: str) -> list[str]:
    return [
        " ".join(item.split())
        for item in re.split(r"(?<=[。！？!?])\s*|\n+", str(text or ""))
        if " ".join(item.split())
    ]


def diagnose_novel(chapters: list[dict[str, Any]]) -> dict[str, Any]:
    opening_rows = []
    marker_counts: Counter[str] = Counter()
    syntax_shape_counts: Counter[str] = Counter()
    prose_candidates: list[dict[str, Any]] = []
    total_similes = 0
    total_short_paragraphs = 0
    total_paragraphs = 0
    total_number_units = 0
    total_english_acronyms = 0
    total_dense_technical_paragraphs = 0
    total_high_confidence_redundancy = 0
    for chapter in chapters:
        content = str(chapter.get("content", ""))
        opening_rows.append({
            "chapter_number": chapter.get("number"),
            "title": chapter.get("title", ""),
            "type": classify_opening(content),
            "first_line": (_nonempty_lines(content) or [""])[0][:120],
        })
        scan = analyze_prose(content, max_examples=4)
        marker_counts.update(scan["marker_counts"])
        syntax_shape_counts.update(scan.get("syntax_shape_counts", {}))
        technical_load = scan.get("technical_load", {})
        total_similes += int(scan["simile_count"])
        total_short_paragraphs += int(scan["short_paragraph_count"])
        total_paragraphs += int(scan["paragraph_count"])
        total_number_units += int(technical_load.get("number_unit_count", 0))
        total_english_acronyms += int(technical_load.get("english_acronym_count", 0))
        total_dense_technical_paragraphs += int(
            technical_load.get("dense_paragraph_count", 0)
        )
        total_high_confidence_redundancy += int(
            scan.get("high_confidence_redundancy_count", 0)
        )
        for item in scan["candidates"]:
            prose_candidates.append({
                "chapter_number": chapter.get("number"),
                "category": item["category"],
                "evidence": item["evidence"],
                "question": item["question"],
            })
    opening_counts = Counter(item["type"] for item in opening_rows)
    issues = []
    for previous, current in zip(chapters, chapters[1:]):
        departure = None
        for sentence in _sentences(str(previous.get("content", ""))):
            if any(word in sentence for word in DEPARTURE_WORDS) and _clock_minutes(sentence):
                departure = sentence
        arrival = None
        for sentence in _sentences(str(current.get("content", ""))[:1200]):
            if any(word in sentence for word in ARRIVAL_WORDS) and _clock_minutes(sentence):
                arrival = sentence
                break
        if not departure or not arrival:
            continue
        departure_clock = _clock_minutes(departure)
        arrival_clock = _clock_minutes(arrival)
        if not departure_clock or not arrival_clock:
            continue
        depart_minutes, depart_period = departure_clock
        arrive_minutes, arrive_period = arrival_clock
        same_morning = depart_period in {"凌晨", "清晨", "早晨", "早上", "上午"} and arrive_period in {
            "凌晨", "清晨", "早晨", "早上", "上午"
        }
        if same_morning and arrive_minutes < depart_minutes:
            issues.append({
                "category": "时间线冲突",
                "between": f"第{previous.get('number')}章 → 第{current.get('number')}章",
                "message": "同一行程的抵达时间早于上一章明确的发车时间。",
                "evidence": [departure[:140], arrival[:140]],
            })
    environment_count = opening_counts.get("环境 / 时空交代", 0)
    return {
        "chapter_count": len(chapters),
        "environment_opening_count": environment_count,
        "opening_counts": dict(opening_counts),
        "openings": opening_rows,
        "issues": issues,
        "prose_signals": {
            "note": "本地扫描只圈出需要结合上下文核对的信号，不是禁词表或自动判错。",
            "marker_counts": dict(marker_counts.most_common(12)),
            "syntax_shape_counts": dict(syntax_shape_counts.most_common()),
            "simile_count": total_similes,
            "short_paragraph_count": total_short_paragraphs,
            "paragraph_count": total_paragraphs,
            "high_confidence_redundancy_count": total_high_confidence_redundancy,
            "technical_load": {
                "number_unit_count": total_number_units,
                "english_acronym_count": total_english_acronyms,
                "dense_paragraph_count": total_dense_technical_paragraphs,
            },
            "candidates": prose_candidates[:12],
        },
    }
