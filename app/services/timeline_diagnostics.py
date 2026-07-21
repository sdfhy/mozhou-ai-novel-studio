from __future__ import annotations

import re
from typing import Any

from .outline_context import parse_reveal_plan


_SECTION_BREAK = re.compile(r"\n\s*\*{3,}\s*\n")
_LUNAR_DATE = re.compile(
    r"(?P<month>正|冬|腊|[一二三四五六七八九十两\d]{1,3})月"
    r"(?P<day>初[一二三四五六七八九十]|廿[一二三四五六七八九]?|"
    r"三十|[一二三四五六七八九十两\d]{1,3})(?:日|夜)?"
)
_SOLAR_DATE = re.compile(
    r"(?P<year>\d{4})年(?P<month>\d{1,2})月(?P<day>\d{1,2})日"
)
_RELATIVE_NEXT_DAY = re.compile(r"次日|翌日|第二天|隔日|一夜(?:过去|过后)")
_TIMELINE_TAG = re.compile(
    r"【时间：(?P<start>[^→｜】]+)"
    r"(?:→(?P<end>[^｜】]+))?"
    r"(?:｜经过：(?P<elapsed>[^】]+))?】"
)
_NUMERIC_CLOCK = re.compile(
    r"(?P<period>凌晨|清晨|早晨|早上|上午|中午|下午|傍晚|晚上|深夜)?"
    r"(?P<hour>[零〇一二三四五六七八九十两\d]{1,3})(?:点|时)"
    r"(?P<minute>[零〇一二三四五六七八九十两\d]{1,3}分|半|一刻|三刻)?"
    r"(?![点儿])"
    r"|\b(?P<digital_hour>\d{1,2}):(?P<digital_minute>\d{2})\b"
)
_SHICHEN = re.compile(
    r"(?P<branch>子|丑|寅|卯|辰|巳|午|未|申|酉|戌|亥)时"
    r"(?P<quarter>初|正|一刻|二刻|三刻)?"
)

_DAY_PARTS: tuple[tuple[str, float], ...] = (
    ("天还没亮透", 4.5),
    ("天还没亮", 4.5),
    ("天未亮", 4.5),
    ("天色大亮前", 5.5),
    ("黎明", 5.5),
    ("凌晨", 3.0),
    ("清晨", 6.0),
    ("早晨", 7.0),
    ("早上", 7.5),
    ("上午", 9.5),
    ("临近午时", 11.5),
    ("午时", 12.0),
    ("中午", 12.0),
    ("正午", 12.0),
    ("午后", 14.0),
    ("下午", 15.0),
    ("未时", 14.0),
    ("申时", 16.0),
    ("日头已经偏西", 16.5),
    ("日头偏西", 16.5),
    ("天快黑", 17.5),
    ("城门关闭前", 17.5),
    ("黄昏", 18.0),
    ("傍晚", 18.0),
    ("夜幕降临", 18.5),
    ("入夜", 19.0),
    ("当夜", 20.0),
    ("夜里", 20.0),
    ("夜间", 20.0),
    ("晚上", 20.0),
    ("深夜", 23.0),
)

_BRANCH_HOURS = {
    "子": 0.0,
    "丑": 2.0,
    "寅": 4.0,
    "卯": 6.0,
    "辰": 8.0,
    "巳": 10.0,
    "午": 12.0,
    "未": 14.0,
    "申": 16.0,
    "酉": 18.0,
    "戌": 20.0,
    "亥": 22.0,
}

_REFERENCE_CUES = (
    "回忆",
    "回想",
    "记得",
    "曾经",
    "当年",
    "那年",
    "此前",
    "过去",
    "十六年前",
    "前天",
    "昨天",
    "昨夜",
    "前夜",
    "据说",
    "那夜开始",
    "的时候",
    "那会儿",
    "先前",
    "早些时候",
    "就该",
)
_FUTURE_CUES = (
    "明日",
    "明天",
    "明晚",
    "后日",
    "届时",
    "到时",
    "计划",
    "约定",
    "准备",
)
_PARALLEL_OR_FLASHBACK_CUES = (
    "与此同时",
    "同一时间",
    "同一时刻",
    "另一边",
    "早些时候",
    "回到",
    "回忆",
    "回想",
)
_REALITY_TERMS = (
    "史弟孵",
    "作家后台",
    "作者后台",
    "评论区",
    "文档",
    "电脑",
    "寝室",
    "责编",
)


def _chinese_number(value: str) -> int | None:
    text = str(value or "").strip().rstrip("分")
    if text.isdigit():
        return int(text)
    digits = {
        "零": 0,
        "〇": 0,
        "一": 1,
        "二": 2,
        "两": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
    }
    if text.startswith("初"):
        return _chinese_number(text[1:])
    if text.startswith("廿"):
        tail = text[1:]
        return 20 + (digits.get(tail, 0) if tail else 0)
    if text == "三十":
        return 30
    if text == "十":
        return 10
    if "十" in text:
        left, right = text.split("十", 1)
        tens = digits.get(left, 1) if left else 1
        ones = digits.get(right, 0) if right else 0
        return tens * 10 + ones
    if len(text) == 1:
        return digits.get(text)
    return None


def _lunar_date_value(match: re.Match[str]) -> tuple[int, int] | None:
    month_text = match.group("month")
    month = {
        "正": 1,
        "冬": 11,
        "腊": 12,
    }.get(month_text)
    if month is None:
        month = _chinese_number(month_text)
    day = _chinese_number(match.group("day"))
    if month is None or day is None:
        return None
    return month, day


def _date_sort_value(value: tuple[Any, ...] | None) -> tuple[int, ...] | None:
    if not value:
        return None
    if value[0] == "solar":
        return int(value[1]), int(value[2]), int(value[3])
    if value[0] == "lunar":
        return int(value[1]), int(value[2])
    return None


def _date_label(value: tuple[Any, ...] | None) -> str:
    if not value:
        return "日期未明确"
    if value[0] == "solar":
        return f"{value[1]}年{value[2]}月{value[3]}日"
    return f"农历{value[1]}月{value[2]}日"


def _increment_date(value: tuple[Any, ...] | None) -> tuple[Any, ...] | None:
    if not value:
        return None
    if value[0] == "solar":
        # The detector only needs monotonic ordering. Exact month rollover is
        # deliberately left to explicit prose instead of guessing a calendar.
        return value[0], value[1], value[2], value[3] + 1
    return value[0], value[1], value[2] + 1


def _context(text: str, start: int, end: int, radius: int = 48) -> str:
    left = max(
        text.rfind("。", 0, start),
        text.rfind("！", 0, start),
        text.rfind("？", 0, start),
        text.rfind("\n", 0, start),
    )
    candidates = [
        position
        for position in (
            text.find("。", end),
            text.find("！", end),
            text.find("？", end),
            text.find("\n", end),
        )
        if position >= 0
    ]
    right = min(candidates) + 1 if candidates else min(len(text), end + radius)
    return " ".join(text[max(left + 1, start - radius):right].split())[:180]


def _nearby_has(text: str, start: int, end: int, cues: tuple[str, ...]) -> bool:
    sample = text[max(0, start - 24):min(len(text), end + 24)]
    return any(cue in sample for cue in cues)


def _clock_rank(match: re.Match[str]) -> float | None:
    digital_hour = match.group("digital_hour")
    if digital_hour is not None:
        return int(digital_hour) + int(match.group("digital_minute") or 0) / 60
    hour = _chinese_number(match.group("hour") or "")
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
        minute = _chinese_number(minute_text) or 0
    else:
        minute = 0
    period = match.group("period") or ""
    if period in {"下午", "傍晚", "晚上", "深夜"} and hour < 12:
        hour += 12
    if period == "中午" and hour < 11:
        hour += 12
    return hour + minute / 60


def _layer_for_section(text: str) -> str:
    hits = sum(1 for term in _REALITY_TERMS if term in text)
    return "现实层" if hits >= 2 or ("史弟孵" in text and hits >= 1) else "书中层"


def _split_layer_sections(text: str) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    for raw_section in _SECTION_BREAK.split(str(text or "")):
        section = raw_section.strip()
        if not section:
            continue
        layer = _layer_for_section(section)
        if layer == "现实层" and any(
            cue in section
            for cue in ("第一行正文", "正文开头", "写下正文", "敲下正文")
        ):
            pivot = section.find("\n……")
            if pivot >= 0:
                reality = section[:pivot].strip()
                book = section[pivot:].lstrip("\n…… \t").strip()
                if reality:
                    result.append(("现实层", reality))
                if book:
                    result.append(("书中层", book))
                continue
        result.append((layer, section))
    return result


def _numeric_clock_is_explicit(match: re.Match[str], text: str) -> bool:
    if match.group("digital_hour") is not None:
        return True
    if match.group("period") or match.group("minute"):
        return True
    hour_text = match.group("hour") or ""
    nearby = text[max(0, match.start() - 12):min(len(text), match.end() + 12)]
    if hour_text.isdigit() and any(
        cue in nearby
        for cue in ("钟", "时辰", "发车", "出发", "抵达", "到达", "整", "左右", "前后")
    ):
        return True
    return False


def _raw_markers(text: str, layer: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    occupied_time_spans: list[tuple[int, int]] = []
    for match in _SOLAR_DATE.finditer(text):
        rows.append(
            {
                "kind": "date",
                "position": match.start(),
                "end": match.end(),
                "label": match.group(0),
                "date_value": (
                    "solar",
                    int(match.group("year")),
                    int(match.group("month")),
                    int(match.group("day")),
                ),
                "reference": _nearby_has(
                    text,
                    match.start(),
                    match.end(),
                    _REFERENCE_CUES + _FUTURE_CUES,
                ),
                "evidence": _context(text, match.start(), match.end()),
            }
        )
    for match in _LUNAR_DATE.finditer(text):
        parsed = _lunar_date_value(match)
        if parsed is None:
            continue
        rows.append(
            {
                "kind": "date",
                "position": match.start(),
                "end": match.end(),
                "label": match.group(0),
                "date_value": ("lunar", parsed[0], parsed[1]),
                "reference": layer == "现实层"
                or _nearby_has(
                    text,
                    match.start(),
                    match.end(),
                    _REFERENCE_CUES + _FUTURE_CUES,
                ),
                "evidence": _context(text, match.start(), match.end()),
            }
        )
    for match in _RELATIVE_NEXT_DAY.finditer(text):
        rows.append(
            {
                "kind": "next_day",
                "position": match.start(),
                "end": match.end(),
                "label": match.group(0),
                "reference": _nearby_has(
                    text,
                    match.start(),
                    match.end(),
                    _REFERENCE_CUES + _FUTURE_CUES,
                ),
                "evidence": _context(text, match.start(), match.end()),
            }
        )
    for match in _NUMERIC_CLOCK.finditer(text):
        if not _numeric_clock_is_explicit(match, text):
            continue
        rank = _clock_rank(match)
        if rank is None:
            continue
        occupied_time_spans.append((match.start(), match.end()))
        rows.append(
            {
                "kind": "time",
                "position": match.start(),
                "end": match.end(),
                "label": match.group(0),
                "time_rank": rank,
                "reference": _nearby_has(
                    text,
                    match.start(),
                    match.end(),
                    _REFERENCE_CUES + _FUTURE_CUES,
                ),
                "parallel": _nearby_has(
                    text,
                    match.start(),
                    match.end(),
                    _PARALLEL_OR_FLASHBACK_CUES,
                ),
                "evidence": _context(text, match.start(), match.end()),
            }
        )
    for match in _SHICHEN.finditer(text):
        if any(
            start <= match.start() < end or start < match.end() <= end
            for start, end in occupied_time_spans
        ):
            continue
        rank = _BRANCH_HOURS[match.group("branch")]
        rank += {
            "一刻": 0.25,
            "二刻": 0.5,
            "三刻": 0.75,
            "正": 1.0,
        }.get(match.group("quarter") or "", 0.0)
        occupied_time_spans.append((match.start(), match.end()))
        rows.append(
            {
                "kind": "time",
                "position": match.start(),
                "end": match.end(),
                "label": match.group(0),
                "time_rank": rank,
                "reference": _nearby_has(
                    text,
                    match.start(),
                    match.end(),
                    _REFERENCE_CUES + _FUTURE_CUES,
                ),
                "parallel": _nearby_has(
                    text,
                    match.start(),
                    match.end(),
                    _PARALLEL_OR_FLASHBACK_CUES,
                ),
                "evidence": _context(text, match.start(), match.end()),
            }
        )
    for phrase, rank in _DAY_PARTS:
        for match in re.finditer(re.escape(phrase), text):
            if any(
                start <= match.start() < end or start < match.end() <= end
                for start, end in occupied_time_spans
            ):
                continue
            occupied_time_spans.append((match.start(), match.end()))
            rows.append(
                {
                    "kind": "time",
                    "position": match.start(),
                    "end": match.end(),
                    "label": phrase,
                    "time_rank": rank,
                    "reference": _nearby_has(
                        text,
                        match.start(),
                        match.end(),
                        _REFERENCE_CUES + _FUTURE_CUES,
                    ),
                    "parallel": _nearby_has(
                        text,
                        match.start(),
                        match.end(),
                        _PARALLEL_OR_FLASHBACK_CUES,
                    ),
                    "evidence": _context(text, match.start(), match.end()),
                }
            )
    rows.sort(key=lambda item: (item["position"], item["end"]))
    return rows


def extract_timeline_tag(text: str) -> dict[str, str] | None:
    match = _TIMELINE_TAG.search(str(text or ""))
    if not match:
        return None
    start = (match.group("start") or "").strip()
    end = (match.group("end") or start).strip()
    return {
        "start": start,
        "end": end,
        "elapsed": (match.group("elapsed") or "未注明").strip(),
        "raw": match.group(0),
    }


def _label_value(text: str) -> tuple[tuple[Any, ...] | None, float | None]:
    sample = str(text or "")
    date_value: tuple[Any, ...] | None = None
    lunar = _LUNAR_DATE.search(sample)
    solar = _SOLAR_DATE.search(sample)
    if solar:
        date_value = (
            "solar",
            int(solar.group("year")),
            int(solar.group("month")),
            int(solar.group("day")),
        )
    elif lunar:
        parsed = _lunar_date_value(lunar)
        if parsed:
            date_value = ("lunar", parsed[0], parsed[1])
    rank: float | None = None
    clock = _NUMERIC_CLOCK.search(sample)
    if clock:
        rank = _clock_rank(clock)
    if rank is None:
        shichen = _SHICHEN.search(sample)
        if shichen:
            rank = _BRANCH_HOURS[shichen.group("branch")]
            rank += {
                "一刻": 0.25,
                "二刻": 0.5,
                "三刻": 0.75,
                "正": 1.0,
            }.get(shichen.group("quarter") or "", 0.0)
    if rank is None:
        for phrase, value in _DAY_PARTS:
            if phrase in sample:
                rank = value
                break
    return date_value, rank


def _outline_nodes(
    segments: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    nodes: list[dict[str, Any]] = []
    chapter_map: dict[int, dict[str, Any]] = {}
    for segment in segments:
        for item in parse_reveal_plan(str(segment.get("reveal_plan") or "")):
            tag = extract_timeline_tag(item["guidance"])
            row = {
                "segment_id": segment.get("id"),
                "segment_title": str(segment.get("title") or "未命名细纲"),
                "start_chapter": item["start_chapter"],
                "end_chapter": item["end_chapter"],
                "guidance": item["guidance"],
                "time": tag,
                "priority": int(segment.get("priority") or 0),
                "segment_span": int(segment.get("end_chapter") or 0)
                - int(segment.get("start_chapter") or 0),
            }
            nodes.append(row)
            for chapter_number in range(
                item["start_chapter"], item["end_chapter"] + 1
            ):
                current = chapter_map.get(chapter_number)
                candidate_key = (
                    row["priority"],
                    -row["segment_span"],
                    int(row["segment_id"] or 0),
                )
                current_key = (
                    (
                        current["priority"],
                        -current["segment_span"],
                        int(current["segment_id"] or 0),
                    )
                    if current
                    else None
                )
                if current_key is None or candidate_key > current_key:
                    chapter_map[chapter_number] = row
    nodes.sort(
        key=lambda item: (
            item["start_chapter"],
            item["end_chapter"],
            -item["priority"],
        )
    )
    return nodes, chapter_map


def diagnose_timeline(
    chapters: list[dict[str, Any]],
    outline_segments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    segments = outline_segments or []
    nodes, outline_by_chapter = _outline_nodes(segments)
    chapter_rows: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    inherited_dates: dict[str, tuple[Any, ...] | None] = {
        "现实层": None,
        "书中层": None,
    }
    previous_marker: dict[str, dict[str, Any] | None] = {
        "现实层": None,
        "书中层": None,
    }

    for chapter in sorted(
        chapters, key=lambda item: int(item.get("number") or 0)
    ):
        chapter_number = int(chapter.get("number") or 0)
        content = str(chapter.get("content") or "")
        layer_rows: list[dict[str, Any]] = []
        sections = _split_layer_sections(content) or [("书中层", content)]
        for layer, section in sections:
            current_date = inherited_dates.get(layer)
            markers = _raw_markers(section, layer)
            comparable: list[dict[str, Any]] = []
            for marker in markers:
                if marker["kind"] == "date":
                    if not marker.get("reference"):
                        current_date = marker["date_value"]
                    marker["active_date"] = current_date
                    continue
                if marker["kind"] == "next_day":
                    if not marker.get("reference"):
                        current_date = _increment_date(current_date)
                    marker["active_date"] = current_date
                    continue
                marker["active_date"] = current_date
                if marker.get("reference"):
                    continue
                comparable.append(marker)

            if current_date:
                inherited_dates[layer] = current_date

            for marker in comparable:
                previous = previous_marker.get(layer)
                if previous:
                    previous_date = _date_sort_value(
                        previous.get("active_date")
                    )
                    current_sort_date = _date_sort_value(
                        marker.get("active_date")
                    )
                    date_regressed = (
                        previous_date is not None
                        and current_sort_date is not None
                        and current_sort_date < previous_date
                    )
                    same_date = (
                        previous_date is not None
                        and current_sort_date is not None
                        and current_sort_date == previous_date
                    )
                    time_regressed = (
                        same_date
                        and float(marker.get("time_rank") or 0)
                        < float(previous.get("time_rank") or 0) - 1.0
                        and not marker.get("parallel")
                    )
                    if date_regressed or time_regressed:
                        same_chapter = (
                            int(previous.get("chapter_number") or 0)
                            == chapter_number
                        )
                        issues.append(
                            {
                                "severity": (
                                    "冲突"
                                    if date_regressed or same_chapter
                                    else "需核对"
                                ),
                                "category": (
                                    "章内时间倒退"
                                    if same_chapter
                                    else "跨章时间倒退"
                                ),
                                "between": (
                                    f"第{chapter_number}章"
                                    if same_chapter
                                    else (
                                        f"第{previous.get('chapter_number')}章"
                                        f" → 第{chapter_number}章"
                                    )
                                ),
                                "layer": layer,
                                "message": (
                                    f"{layer}在没有次日、并行场景或回溯标记的情况下，"
                                    f"从“{previous.get('label')}”退回到"
                                    f"“{marker.get('label')}”。"
                                ),
                                "evidence": [
                                    str(previous.get("evidence") or ""),
                                    str(marker.get("evidence") or ""),
                                ],
                                "suggestion": (
                                    "统一为顺序递进的日期/时辰；若确实是并行场景或回忆，"
                                    "在正文中明确标注。"
                                ),
                            }
                        )
                marker["chapter_number"] = chapter_number
                if previous is None:
                    previous_marker[layer] = marker
                else:
                    previous_date = _date_sort_value(
                        previous.get("active_date")
                    )
                    current_sort_date = _date_sort_value(
                        marker.get("active_date")
                    )
                    if (
                        previous_date is None
                        or current_sort_date is None
                        or current_sort_date > previous_date
                        or (
                            current_sort_date == previous_date
                            and float(marker.get("time_rank") or 0)
                            >= float(previous.get("time_rank") or 0)
                        )
                    ):
                        previous_marker[layer] = marker

            if markers:
                visible = [
                    marker
                    for marker in markers
                    if not marker.get("reference")
                    and marker["kind"] in {"date", "time", "next_day"}
                ]
                time_rows = [
                    marker for marker in comparable if marker["kind"] == "time"
                ]
                layer_rows.append(
                    {
                        "layer": layer,
                        "start": (
                            time_rows[0]["label"]
                            if time_rows
                            else (
                                visible[0]["label"]
                                if visible
                                else "未提取到场景时间"
                            )
                        ),
                        "end": (
                            time_rows[-1]["label"]
                            if time_rows
                            else (
                                visible[-1]["label"]
                                if visible
                                else "未提取到场景时间"
                            )
                        ),
                        "date": _date_label(current_date),
                        "markers": [
                            {
                                "kind": marker["kind"],
                                "label": marker["label"],
                                "evidence": marker["evidence"],
                                "reference": bool(marker.get("reference")),
                            }
                            for marker in markers[:16]
                        ],
                    }
                )

        outline_row = outline_by_chapter.get(chapter_number)
        outline_time = outline_row.get("time") if outline_row else None
        book_layer = next(
            (item for item in layer_rows if item["layer"] == "书中层"),
            None,
        )
        if outline_time and book_layer and content.strip():
            outline_start_date, outline_start_rank = _label_value(
                outline_time["start"]
            )
            actual_markers = [
                marker
                for item in layer_rows
                if item["layer"] == "书中层"
                for marker in item["markers"]
                if marker["kind"] == "time" and not marker["reference"]
            ]
            if actual_markers and outline_start_rank is not None:
                _, actual_rank = _label_value(actual_markers[0]["label"])
                if (
                    actual_rank is not None
                    and abs(actual_rank - outline_start_rank) >= 3.5
                ):
                    issues.append(
                        {
                            "severity": "需核对",
                            "category": "正文偏离细纲时间",
                            "between": f"第{chapter_number}章",
                            "layer": "书中层",
                            "message": (
                                f"细纲从“{outline_time['start']}”开始，"
                                f"正文最早的场景时间却是"
                                f"“{actual_markers[0]['label']}”。"
                            ),
                            "evidence": [
                                outline_time["raw"],
                                actual_markers[0]["evidence"],
                            ],
                            "suggestion": (
                                "以已经确认的连续性为准，统一正文或细纲；"
                                "不要同时保留两个互斥时段。"
                            ),
                        }
                    )
            if outline_start_date:
                # The parsed date is intentionally retained in the public row
                # even when no mismatch can be proven from the prose.
                outline_time = {
                    **outline_time,
                    "normalized_start_date": _date_label(
                        outline_start_date
                    ),
                }

        chapter_rows.append(
            {
                "chapter_number": chapter_number,
                "title": str(chapter.get("title") or ""),
                "has_content": bool(content.strip()),
                "layers": layer_rows,
                "outline_time": outline_time,
            }
        )

    missing_outline_chapters = sorted(
        chapter_number
        for chapter_number, row in outline_by_chapter.items()
        if not row.get("time")
    )
    tagged_nodes = sum(1 for item in nodes if item.get("time"))
    outline_issues: list[dict[str, Any]] = []
    previous_outline: dict[str, Any] | None = None
    for chapter_number in sorted(outline_by_chapter):
        row = outline_by_chapter[chapter_number]
        tag = row.get("time")
        if not tag:
            continue
        start_date, start_rank = _label_value(tag["start"])
        end_date, end_rank = _label_value(tag["end"])
        if (
            start_date
            and end_date
            and _date_sort_value(end_date) < _date_sort_value(start_date)
        ):
            outline_issues.append(
                {
                    "severity": "冲突",
                    "category": "细纲时间倒退",
                    "between": f"第{chapter_number}章",
                    "message": (
                        f"本章细纲结束时间“{tag['end']}”早于"
                        f"开始时间“{tag['start']}”。"
                    ),
                    "evidence": [tag["raw"]],
                    "suggestion": "重新标注本章起止时间与经过时长。",
                }
            )
        elif (
            start_date
            and end_date
            and _date_sort_value(end_date) == _date_sort_value(start_date)
            and start_rank is not None
            and end_rank is not None
            and end_rank < start_rank
        ):
            outline_issues.append(
                {
                    "severity": "冲突",
                    "category": "细纲时辰倒退",
                    "between": f"第{chapter_number}章",
                    "message": (
                        f"同一天内，细纲从“{tag['start']}”推进到"
                        f"更早的“{tag['end']}”。"
                    ),
                    "evidence": [tag["raw"]],
                    "suggestion": "调整为顺序递进时段，或明确跨日。",
                }
            )
        if previous_outline:
            previous_tag = previous_outline["tag"]
            previous_end_date, previous_end_rank = _label_value(
                previous_tag["end"]
            )
            if (
                start_date
                and previous_end_date
                and _date_sort_value(start_date)
                < _date_sort_value(previous_end_date)
            ):
                outline_issues.append(
                    {
                        "severity": "冲突",
                        "category": "跨章细纲时间倒退",
                        "between": (
                            f"第{previous_outline['chapter_number']}章"
                            f" → 第{chapter_number}章"
                        ),
                        "message": (
                            f"下一章从“{tag['start']}”开始，早于上一章"
                            f"结束时间“{previous_tag['end']}”。"
                        ),
                        "evidence": [
                            previous_tag["raw"],
                            tag["raw"],
                        ],
                        "suggestion": "统一相邻章节的交接日期与时辰。",
                    }
                )
            elif (
                start_date
                and previous_end_date
                and _date_sort_value(start_date)
                == _date_sort_value(previous_end_date)
                and start_rank is not None
                and previous_end_rank is not None
                and start_rank < previous_end_rank - 1.0
                and not any(
                    cue in row["guidance"]
                    for cue in _PARALLEL_OR_FLASHBACK_CUES
                )
            ):
                outline_issues.append(
                    {
                        "severity": "需核对",
                        "category": "相邻细纲时辰倒退",
                        "between": (
                            f"第{previous_outline['chapter_number']}章"
                            f" → 第{chapter_number}章"
                        ),
                        "message": (
                            f"上一章结束于“{previous_tag['end']}”，"
                            f"下一章却从更早的“{tag['start']}”开始。"
                        ),
                        "evidence": [
                            previous_tag["raw"],
                            tag["raw"],
                        ],
                        "suggestion": (
                            "若不是并行视角或回溯，就把下一章起始时间"
                            "顺延到上一章之后。"
                        ),
                    }
                )
        previous_outline = {
            "chapter_number": chapter_number,
            "tag": tag,
        }

    issues.extend(outline_issues)
    severity_order = {"冲突": 0, "需核对": 1, "提示": 2}
    issues.sort(
        key=lambda item: (
            severity_order.get(str(item.get("severity")), 9),
            str(item.get("between") or ""),
        )
    )
    hard_issue_count = sum(
        1 for item in issues if item.get("severity") == "冲突"
    )
    return {
        "chapter_count": len(chapters),
        "issues": issues,
        "issue_count": len(issues),
        "hard_issue_count": hard_issue_count,
        "chapters": chapter_rows,
        "outline": {
            "node_count": len(nodes),
            "tagged_node_count": tagged_nodes,
            "missing_time_chapters": missing_outline_chapters,
            "nodes": nodes,
        },
        "status": (
            "存在明确时间冲突"
            if hard_issue_count
            else (
                "存在需要人工确认的时间点"
                if issues
                else "时间线暂未发现冲突"
            )
        ),
        "note": (
            "本地检测只依据正文和细纲中的明确日期、时辰、昼夜与跨日词。"
            "并行视角、回忆或时间跳跃必须在文本中明确标注，避免被当成倒退。"
        ),
    }
