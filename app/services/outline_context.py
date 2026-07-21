from __future__ import annotations

import re
from typing import Any


OUTLINE_MODES = {"blueprint", "hybrid", "exploratory"}

_RANGE_LINE = re.compile(
    r"""^\s*(?:[-*•]\s*)?
    (?:第\s*)?
    (?P<start>\d+)
    \s*
    (?:
        (?:章\s*)?
        (?:-|—|–|~|～|至|到)
        \s*(?:第\s*)?
        (?P<end>\d+)
    )?
    \s*章?
    \s*(?:[:：|｜]\s*)
    (?P<guidance>.+?)\s*$""",
    re.VERBOSE,
)
_TIME_TAG = re.compile(r"^\s*【时间：[^】]+】\s*")


def normalize_outline_mode(value: Any) -> str:
    mode = str(value or "").strip().lower()
    return mode if mode in OUTLINE_MODES else "hybrid"


def parse_reveal_plan(text: str) -> list[dict[str, Any]]:
    """Parse author-authored chapter/range disclosure lines.

    Accepted examples:
    - 第1章｜只让沈观看见数据重复
    - 2-4：排查设备，不确认宇宙投影
    - 第5至第8章: 找到父亲旧记录
    """

    result: list[dict[str, Any]] = []
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _RANGE_LINE.match(line)
        if not match:
            continue
        start = int(match.group("start"))
        end = int(match.group("end") or start)
        if start < 1 or end < start:
            continue
        result.append(
            {
                "start_chapter": start,
                "end_chapter": end,
                "guidance": match.group("guidance").strip(),
            }
        )
    return result


def format_reveal_nodes(
    nodes: list[dict[str, Any]],
    start_chapter: int,
    end_chapter: int,
    *,
    require_time: bool = False,
    require_per_chapter: bool = False,
) -> str:
    """Validate an AI-authored schedule and format it for persistent storage."""

    normalized: list[dict[str, Any]] = []
    for item in nodes:
        if not isinstance(item, dict):
            raise ValueError("AI 细纲中的逐章节点格式无效")
        try:
            start = int(item.get("start_chapter"))
            end = int(item.get("end_chapter"))
        except (TypeError, ValueError) as exc:
            raise ValueError("AI 细纲中的逐章节点缺少有效章号") from exc
        guidance = str(item.get("guidance") or "").strip()
        if start < start_chapter or end > end_chapter or end < start:
            raise ValueError(
                f"逐章节点第{start}-{end}章超出请求的"
                f"第{start_chapter}-{end_chapter}章范围"
            )
        if not guidance:
            raise ValueError(f"逐章节点第{start}-{end}章没有执行指令")
        if require_per_chapter and start != end:
            raise ValueError(
                f"第{start}-{end}章被合并为一个节点；启用时间标注后必须每章单列"
            )
        time_start = str(item.get("time_start") or "").strip()
        time_end = str(item.get("time_end") or "").strip()
        elapsed = str(item.get("elapsed") or "").strip()
        if require_time and not (time_start and time_end and elapsed):
            raise ValueError(
                f"第{start}章缺少起始时间、结束时间或本章经过时长"
            )
        if time_start or time_end or elapsed:
            if not time_start:
                time_start = "承接上一章结尾"
            if not time_end:
                time_end = time_start
            if not elapsed:
                elapsed = "未明确"
            guidance = _TIME_TAG.sub("", guidance).strip()
        normalized.append(
            {
                "start_chapter": start,
                "end_chapter": end,
                "guidance": guidance,
                "time_start": time_start,
                "time_end": time_end,
                "elapsed": elapsed,
            }
        )

    normalized.sort(
        key=lambda item: (item["start_chapter"], item["end_chapter"])
    )
    cursor = start_chapter
    for item in normalized:
        if item["start_chapter"] != cursor:
            if item["start_chapter"] < cursor:
                raise ValueError(
                    f"逐章节点在第{item['start_chapter']}章发生重叠"
                )
            raise ValueError(
                f"逐章节点缺少第{cursor}至第{item['start_chapter'] - 1}章"
            )
        cursor = item["end_chapter"] + 1
    if cursor <= end_chapter:
        raise ValueError(f"逐章节点缺少第{cursor}至第{end_chapter}章")
    if not normalized:
        raise ValueError("AI 没有返回任何逐章揭露节点")

    lines: list[str] = []
    for item in normalized:
        time_tag = ""
        if item["time_start"] or item["time_end"] or item["elapsed"]:
            time_tag = (
                f"【时间：{item['time_start']}→{item['time_end']}"
                f"｜经过：{item['elapsed']}】"
            )
        chapter_label = (
            f"第{item['start_chapter']}章"
            if item["start_chapter"] == item["end_chapter"]
            else f"{item['start_chapter']}-{item['end_chapter']}"
        )
        lines.append(f"{chapter_label}｜{time_tag}{item['guidance']}")
    return "\n".join(lines)


def _relative_position(start: int, end: int, chapter_number: int) -> str:
    span = end - start + 1
    if span == 1:
        return "本细纲唯一章节"
    return f"本区间第{chapter_number - start + 1}/{span}章"


def compile_outline_context(
    novel: dict[str, Any],
    segments: list[dict[str, Any]],
    chapter_number: int,
) -> dict[str, Any]:
    """Compile the author layer into a chapter-scoped planning envelope.

    The returned object is consumed by the planner prompt. The prose writer
    never receives the raw segment blueprint or the master outline.
    """

    mode = normalize_outline_mode(novel.get("outline_mode"))
    matching_segments = [
        item
        for item in segments
        if int(item.get("start_chapter") or 0)
        <= chapter_number
        <= int(item.get("end_chapter") or 0)
    ]
    matching_segments.sort(
        key=lambda item: (
            -int(item.get("priority") or 0),
            int(item.get("end_chapter") or 0)
            - int(item.get("start_chapter") or 0),
            -int(item.get("id") or 0),
        )
    )

    # An outline segment is an authorial instruction layer, not additive
    # background material.  Mixing every overlapping segment can reintroduce
    # superseded beats or prohibitions into the current chapter.  Priority is
    # authoritative; among equal priorities the narrowest range is the more
    # specific instruction, and the newest id remains the final tie-breaker.
    active = matching_segments[:1]

    compiled_segments: list[dict[str, Any]] = []
    warnings: list[str] = []
    if len(matching_segments) > 1:
        selected = matching_segments[0]
        selected_start = int(selected.get("start_chapter") or 0)
        selected_end = int(selected.get("end_chapter") or 0)
        selected_title = str(
            selected.get("title")
            or f"第{selected_start}-{selected_end}章细纲"
        )
        warnings.append(
            f"第{chapter_number}章同时命中{len(matching_segments)}份细纲；"
            f"本章仅采用优先级最高且区间最具体的“{selected_title}”，"
            "其余重叠细纲不进入本章指令。"
        )

    for item in active:
        start = int(item["start_chapter"])
        end = int(item["end_chapter"])
        schedule = parse_reveal_plan(str(item.get("reveal_plan") or ""))
        current_directives = [
            entry["guidance"]
            for entry in schedule
            if entry["start_chapter"] <= chapter_number <= entry["end_chapter"]
        ]
        missing_disclosure_node = not current_directives
        if missing_disclosure_node:
            current_directives = [
                "本章没有匹配的逐章揭露节点。只能依据作者本章目标、"
                "已经发生的正文和区间入场状态做最低限度、可逆的推进；"
                "不得读取区间完整蓝图，也不得跳到下一揭露节点。"
            ]
            warnings.append(
                f"“{item.get('title') or f'第{start}-{end}章'}”未命中第"
                f"{chapter_number}章揭露节点；区间完整蓝图仍保持隔离。"
            )

        compiled_segments.append(
            {
                "id": item.get("id"),
                "title": str(item.get("title") or f"第{start}-{end}章细纲"),
                "start_chapter": start,
                "end_chapter": end,
                "position": _relative_position(start, end, chapter_number),
                "entry_state": str(item.get("entry_state") or "").strip(),
                "current_directives": current_directives,
                "missing_disclosure_node": missing_disclosure_node,
                # Kept for older clients. Raw author blueprints are never
                # returned to any chapter model, even as a fallback.
                "uses_full_blueprint": False,
            }
        )

    missing_required_segment = mode == "blueprint" and not compiled_segments
    missing_required_disclosure = mode == "blueprint" and any(
        item["missing_disclosure_node"] for item in compiled_segments
    )
    planning_blocked = missing_required_segment or missing_required_disclosure
    if missing_required_segment:
        warnings.append(
            f"蓝图模式下，第{chapter_number}章没有对应细化大纲，自动规划已被设为应当阻止。"
        )
    if missing_required_disclosure:
        warnings.append(
            f"蓝图模式下，第{chapter_number}章虽然命中细纲区间，但没有逐章揭露节点；"
            "自动规划已被设为应当阻止。"
        )

    if missing_required_disclosure:
        master_policy = "blocked_missing_disclosure"
        master_outline = ""
    elif compiled_segments:
        master_policy = "withheld_due_to_active_segment"
        master_outline = ""
    elif mode == "hybrid":
        master_policy = "planner_fallback"
        master_outline = "\n\n".join(
            part
            for part in (
                str(novel.get("story_outline") or "").strip(),
                str(novel.get("volume_outline") or "").strip(),
                str(novel.get("planned_ending") or "").strip(),
            )
            if part
        )
        if master_outline:
            warnings.append(
                "当前章节没有细纲，混合模式将仅向规划器提供总纲作为回退方向；"
                "主笔仍不会读取总纲。"
            )
    else:
        master_policy = (
            "blocked_missing_segment"
            if missing_required_segment
            else "exploratory_recent_context_only"
        )
        master_outline = ""

    return {
        "mode": mode,
        "chapter_number": chapter_number,
        "active_segments": compiled_segments,
        "has_active_segment": bool(compiled_segments),
        "missing_required_segment": missing_required_segment,
        "missing_required_disclosure": missing_required_disclosure,
        "planning_blocked": planning_blocked,
        "master_policy": master_policy,
        "master_outline": master_outline,
        "writer_receives_master_outline": False,
        "warnings": warnings,
    }


def public_outline_context(compiled: dict[str, Any]) -> dict[str, Any]:
    """Return an author-facing preview without copying hidden master text."""

    return {
        "mode": compiled.get("mode", "hybrid"),
        "chapter_number": compiled.get("chapter_number"),
        "has_active_segment": bool(compiled.get("has_active_segment")),
        "missing_required_segment": bool(
            compiled.get("missing_required_segment")
        ),
        "missing_required_disclosure": bool(
            compiled.get("missing_required_disclosure")
        ),
        "planning_blocked": bool(compiled.get("planning_blocked")),
        "master_policy": compiled.get("master_policy"),
        "writer_receives_master_outline": False,
        "active_segments": [
            {
                key: item.get(key)
                for key in (
                    "id",
                    "title",
                    "start_chapter",
                    "end_chapter",
                    "position",
                    "entry_state",
                    "current_directives",
                    "missing_disclosure_node",
                    "uses_full_blueprint",
                )
            }
            for item in compiled.get("active_segments", [])
        ],
        "warnings": list(compiled.get("warnings", [])),
    }
