from __future__ import annotations

import re
from collections import Counter
from typing import Any


# These are review signals, not forbidden words. A single occurrence can be
# completely natural; density and repeated sentence shapes are what matter.
STYLE_MARKERS = (
    "极其", "极为", "极度", "近乎", "几乎", "瞬间", "突然", "猛地", "骤然",
    "死死", "微微", "缓缓", "悄然", "陡然", "不由得", "下意识", "无意识",
    "本能地", "似乎", "仿佛", "宛如", "如同", "某种", "难以言喻", "无法形容",
    "显而易见", "值得注意的是", "与此同时", "由此可见", "不难发现",
    "总的来说", "不容置疑", "毋庸置疑",
)

NEGATIVE_CONTRAST = re.compile(
    r"(?:没有|并未|并没有|不曾)[^。！？\n]{0,45}(?:而是|只是|却|反而)[^。！？\n]{0,55}[。！？]?"
)
SAME_SENTENCE_CONTRAST = re.compile(
    r"(?:不是|并非|并不是|并非是|不只是|不仅是)"
    r"[^。！？\n]{1,50}[，,；;]\s*(?:而是|却是|反倒是|反而是|只是)"
    r"[^。！？\n]{1,55}[。！？]?"
)
PAIRED_ASSERTION = re.compile(
    r"(?:那|这|它|他|她)?(?:并)?(?:不是|非是|并非)[^。！？\n]{1,45}[。！？]\s*"
    r"(?:那|这|它|他|她)?(?:就)?是[^。！？\n]{1,55}[。！？]?"
)
PARALLEL_CATEGORY_EXCLUSION = re.compile(
    r"(?:(?:那|这|它|声音|气味|光线|动作)\s*)?"
    r"(?:并)?(?:不是|并非|不像)\s*"
    r"(?P<first>[^，,、。！？；;\n]{1,18})"
    r"[，,、]\s*(?:也)?(?:不是|并非|不像)\s*"
    r"(?P<second>[^，,、。！？；;\n]{1,18})"
    r"(?P<separator>[，,。！？；;])"
)
DIRECT_OBSERVATION_AFTER_EXCLUSION = re.compile(
    r"\s*(?:听起来|听上去|看起来|看上去|闻起来|摸起来|"
    r"更像|像是|像|实际(?:上)?|其实|只(?:剩|有|能)|"
    r"声音|节奏|余音|回声|撞击|脚步|震动)"
)
EXPLANATION_TAIL = re.compile(
    r"(?:这是(?:他|她|它|沈观|[\u4e00-\u9fff]{2,4})[^。！？\n]{0,35}(?:习惯|惯常动作)|"
    r"这(?:就)?(?:意味|说明|证明)着?[^。！？\n]{1,55}|"
    r"(?:仿佛|似乎)(?:在|是在)[^。！？\n]{0,25}(?:诉说|提醒|证明|宣告))"
)
GENERIC_BODY_REACTION = re.compile(
    r"(?:瞳孔(?:骤然|猛地|微微)?(?:一缩|缩紧|收缩)|"
    r"呼吸(?:一滞|骤停|急促起来)|"
    r"指节(?:泛白|发白)|"
    r"心脏(?:漏跳一拍|猛地一沉|狠狠一跳)|"
    r"喉结(?:滚动|上下滚了滚)|"
    r"嘴角(?:勾起|扬起)(?:一抹|一丝)?(?:弧度|笑意)?|"
    r"冷汗(?:浸透|渗出|冒出)|"
    r"后背(?:一凉|发冷)|"
    r"脊背(?:发凉|一寒))"
)
EXPLICIT_SIMILE = re.compile(
    r"(?:仿佛|宛如|如同|就好像|就像|好像|像是)"
    r"[^。！？\n]{1,45}[。！？]?"
    r"|像[^。！？\n，,]{1,32}(?:一样|一般|似的)"
)

NUMBER_UNIT = re.compile(
    r"(?<![A-Za-z0-9])"
    r"\d+(?:\.\d+)?"
    r"(?:\s*(?:至|到|[-~—–])\s*\d+(?:\.\d+)?)?"
    r"\s*(?:"
    r"Hz|kHz|MHz|GHz|dB|ms|μs|ns|kbps|Mbps|Gbps|fps|"
    r"赫兹|千赫兹|兆赫兹|吉赫兹|分贝|毫秒|微秒|纳秒|"
    r"摄氏度|度|伏特|伏|安培|安|瓦特|瓦|帕斯卡|帕|"
    r"厘米|毫米|千米|公里|米|秒|分钟|小时|%"
    r")"
    r"(?![A-Za-z0-9])",
    re.IGNORECASE,
)
ENGLISH_ACRONYM = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?:[A-Z]{2,}[A-Z0-9]*|[A-Z]{1,5}\d+[A-Za-z0-9]*|[A-Z]{1,5}-\d+[A-Za-z0-9-]*)"
    r"(?![A-Za-z0-9])"
)

# This is deliberately a small, cross-domain signal vocabulary rather than a
# dictionary that pretends every specialist word is bad. It only contributes
# to a paragraph-level load estimate.
TECHNICAL_TERMS = (
    "采样率", "频谱图", "声谱仪", "波形图", "波形", "频段", "频率",
    "振幅", "相位抵消", "相位反转", "相位", "带通滤波", "高通滤波",
    "低通滤波", "滤波", "白噪声", "混响时间", "混响", "共振", "增益",
    "脉冲", "声学反馈", "压缩算法", "算法", "参数", "协议", "编码", "解码",
    "文件系统", "文件分配表", "二进制", "扇区", "数据库", "数据结构",
    "电压", "电流", "功率", "带宽", "坐标系", "轨道参数",
)
TECHNICAL_TERM_PATTERN = re.compile(
    "|".join(re.escape(item) for item in sorted(TECHNICAL_TERMS, key=len, reverse=True))
)


def _compact(value: str, limit: int = 150) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[:limit] + "…"


def _context_excerpt(text: str, start: int, end: int, window: int = 70) -> str:
    left = max(0, start - window)
    right = min(len(text), end + window)
    prefix = "…" if left else ""
    suffix = "…" if right < len(text) else ""
    return prefix + _compact(text[left:right], window * 2 + 30) + suffix


def _pattern_examples(
    pattern: re.Pattern[str], text: str, category: str, question: str, limit: int
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in pattern.finditer(str(text or "")):
        evidence = _compact(match.group(0))
        if not evidence or evidence in seen:
            continue
        rows.append({
            "category": category,
            "evidence": evidence,
            "context": _context_excerpt(text, match.start(), match.end()),
            "question": question,
        })
        seen.add(evidence)
        if len(rows) >= limit:
            break
    return rows


def _excluded_terms(match: re.Match[str]) -> tuple[str, str]:
    return (
        _compact(match.group("first"), 30).strip("“”‘’\"' "),
        _compact(match.group("second"), 30).strip("“”‘’\"' "),
    )


def _unmotivated_category_exclusion_matches(text: str) -> list[re.Match[str]]:
    """Find list-style exclusions whose rejected categories were never established."""

    rows: list[re.Match[str]] = []
    for match in PARALLEL_CATEGORY_EXCLUSION.finditer(str(text or "")):
        first, second = _excluded_terms(match)
        prior = text[max(0, match.start() - 180):match.start()]
        # A genuine correction is allowed when both alternatives were actually
        # raised in the immediately preceding discourse.
        if first and second and first in prior and second in prior:
            continue
        rows.append(match)
    return rows


def _category_exclusion_examples(
    text: str, limit: int
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for match in _unmotivated_category_exclusion_matches(text)[:limit]:
        first, second = _excluded_terms(match)
        rows.append({
            "category": "凭空分类排除（高置信冗余）",
            "evidence": _compact(match.group(0)),
            "context": _context_excerpt(text, match.start(), match.end()),
            "question": (
                f"前文没有让读者或人物把对象判断为“{first}”或“{second}”。"
                "这两个排除项不传递新信息，直接删除并从可观察特征、动作或后果起句。"
            ),
        })
    return rows


def remove_unmotivated_category_exclusions(text: str) -> str:
    """Delete only high-confidence exclusion scaffolding before a direct description."""

    original = str(text or "")
    removable = [
        match for match in _unmotivated_category_exclusion_matches(original)
        if match.group("separator") in {"，", ",", "；", ";"}
        and DIRECT_OBSERVATION_AFTER_EXCLUSION.match(original[match.end():])
    ]
    result = original
    for match in reversed(removable):
        result = result[:match.start()] + result[match.end():]
    return result


def _technical_load(paragraphs: list[str]) -> dict[str, Any]:
    number_units: list[str] = []
    acronyms: list[str] = []
    term_counts: Counter[str] = Counter()
    dense_paragraphs: list[dict[str, Any]] = []

    for paragraph in paragraphs:
        paragraph_number_units = [match.group(0) for match in NUMBER_UNIT.finditer(paragraph)]
        paragraph_acronyms = [match.group(0) for match in ENGLISH_ACRONYM.finditer(paragraph)]
        paragraph_terms = [match.group(0) for match in TECHNICAL_TERM_PATTERN.finditer(paragraph)]
        number_units.extend(paragraph_number_units)
        acronyms.extend(paragraph_acronyms)
        term_counts.update(paragraph_terms)

        distinct_signals = list(dict.fromkeys(
            paragraph_terms + paragraph_acronyms + paragraph_number_units
        ))
        signal_count = (
            len(paragraph_terms) + len(paragraph_acronyms) + len(paragraph_number_units)
        )
        if len(distinct_signals) >= 3 or signal_count >= 4:
            dense_paragraphs.append({
                "evidence": _compact(paragraph, 220),
                "signals": distinct_signals[:10],
                "signal_count": signal_count,
            })

    return {
        "number_unit_count": len(number_units),
        "number_unit_examples": list(dict.fromkeys(number_units))[:10],
        "english_acronym_count": len(acronyms),
        "english_acronym_examples": list(dict.fromkeys(acronyms))[:10],
        "term_counts": dict(term_counts.most_common()),
        "dense_paragraph_count": len(dense_paragraphs),
        "dense_paragraphs": dense_paragraphs[:6],
    }


def analyze_prose(text: str, max_examples: int = 8) -> dict[str, Any]:
    """Return cheap local signals without pretending regex can judge literature."""

    text = str(text or "")
    chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    marker_counts = Counter({marker: text.count(marker) for marker in STYLE_MARKERS})
    marker_counts = Counter({key: value for key, value in marker_counts.items() if value})
    paragraphs = [" ".join(item.split()) for item in re.split(r"\n\s*\n|\n", text) if item.strip()]
    short_paragraphs = [item for item in paragraphs if len(item) <= 14]
    simile_matches = list(EXPLICIT_SIMILE.finditer(text))
    simile_count = len(simile_matches)
    technical_load = _technical_load(paragraphs)
    category_exclusions = _unmotivated_category_exclusion_matches(text)
    syntax_shape_counts = {
        "无前因否定转折": len(list(NEGATIVE_CONTRAST.finditer(text))),
        "同句否定对照": len(list(SAME_SENTENCE_CONTRAST.finditer(text))),
        "跨句否定定性": len(list(PAIRED_ASSERTION.finditer(text))),
        "凭空并列分类排除": len(category_exclusions),
        "解释性尾巴": len(list(EXPLANATION_TAIL.finditer(text))),
        "通用身体反应": len(list(GENERIC_BODY_REACTION.finditer(text))),
        "显性比喻": simile_count,
    }
    syntax_shape_counts = {
        key: value for key, value in syntax_shape_counts.items() if value
    }

    candidates: list[dict[str, str]] = []
    per_category_limit = max(1, (max_examples + 6) // 7)
    candidates.extend(_category_exclusion_examples(text, per_category_limit))
    candidates.extend(_pattern_examples(
        NEGATIVE_CONTRAST,
        text,
        "否定式伪细节候选",
        "被否定的动作或预期是否已由前文、场景或真实纠错建立？若没有，直接写后半句。",
        per_category_limit,
    ))
    candidates.extend(_pattern_examples(
        SAME_SENTENCE_CONTRAST,
        text,
        "对照句式候选",
        "这组对照是否在纠正前文已建立的判断？若只是换一种句式强调后半句，应只保留新增信息。",
        per_category_limit,
    ))
    candidates.extend(_pattern_examples(
        PAIRED_ASSERTION,
        text,
        "事实越级候选",
        "前句排除旧解释、后句确认新结论分别有什么验证证据？比喻不能自动升级为事实。",
        per_category_limit,
    ))
    candidates.extend(_pattern_examples(
        EXPLANATION_TAIL,
        text,
        "解释性尾巴候选",
        "删掉解释后，动作是否已经表达同一信息？若它是稳定习惯，应交给人物记忆保存。",
        per_category_limit,
    ))
    candidates.extend(_pattern_examples(
        GENERIC_BODY_REACTION,
        text,
        "通用身体反应候选",
        "这处身体反应是否属于此人物和当前刺激，并改变了行动或关系？若可替换到任何角色身上且没有后果，应删除或改成此人特有的应对。",
        per_category_limit,
    ))
    for item in technical_load["dense_paragraphs"][:per_category_limit]:
        candidates.append({
            "category": "术语展示候选",
            "evidence": item["evidence"],
            "context": item["evidence"],
            "question": (
                "不了解这些缩写、参数或术语的读者，是否仍能看懂人物发现了什么、因此做了什么？"
                "若不能，应保留可观察结果和行动后果。"
            ),
        })
    candidates.extend(_pattern_examples(
        EXPLICIT_SIMILE,
        text,
        "显性比喻候选",
        "这个比喻是否提供了动作、形状或感受中原本没有的信息？同段已有类比时是否仍有必要？",
        per_category_limit,
    ))

    # Keep the report compact and deterministic. Repeated shapes rank before
    # one-off candidates, but the model reviewer still decides whether they are valid.
    unique_candidates: list[dict[str, str]] = []
    seen = set()
    for item in candidates:
        key = (item["category"], item["evidence"])
        if key in seen:
            continue
        unique_candidates.append(item)
        seen.add(key)
        if len(unique_candidates) >= max_examples:
            break

    per_thousand = 0.0
    if chinese_chars:
        per_thousand = round(sum(marker_counts.values()) * 1000 / chinese_chars, 2)
    return {
        "chinese_chars": chinese_chars,
        "paragraph_count": len(paragraphs),
        "short_paragraph_count": len(short_paragraphs),
        "short_paragraph_ratio": round(len(short_paragraphs) / len(paragraphs), 3) if paragraphs else 0.0,
        "simile_count": simile_count,
        "marker_counts": dict(marker_counts.most_common()),
        "marker_density_per_1000": per_thousand,
        "syntax_shape_counts": syntax_shape_counts,
        "technical_load": technical_load,
        "high_confidence_redundancy_count": len(category_exclusions),
        "candidates": unique_candidates,
    }


def render_prose_diagnostic_ledger(text: str) -> str:
    scan = analyze_prose(text)
    marker_rows = "、".join(
        f"{word}×{count}" for word, count in list(scan["marker_counts"].items())[:12]
    ) or "未发现预设高频标记"
    candidate_rows = "\n".join(
        f"- [{item['category']}] {item['evidence']}"
        + (
            f"\n  前后文：{item['context']}"
            if item.get("context") and item["context"] != item["evidence"]
            else ""
        )
        + f"\n  核对：{item['question']}"
        for item in scan["candidates"]
    ) or "- 未圈出结构候选。"
    syntax_rows = "、".join(
        f"{name}×{count}" for name, count in scan["syntax_shape_counts"].items()
    ) or "未圈出预设句法族"
    technical = scan["technical_load"]
    technical_rows = (
        f"数字+单位{technical['number_unit_count']}处"
        f"（{('、'.join(technical['number_unit_examples'][:6]) or '无')}）；"
        f"英文缩写{technical['english_acronym_count']}处"
        f"（{('、'.join(technical['english_acronym_examples'][:6]) or '无')}）；"
        f"术语密集段{technical['dense_paragraph_count']}段"
    )
    return (
        "这是本地结构扫描，不是禁词表。除下述高置信冗余外，其余命中只是核对线索，不是自动判错。"
        "单个‘没有、近乎、仿佛’可以完全合理；"
        "单个术语、数字或对照句也可以完全合理；只有缺少前因、造成事实越级、重复同一结构，"
        "或要求读者先懂专业知识才能理解剧情时，才可列为返修项。"
        "其中“并列排除两个以上、前文从未建立的类别”属于高置信冗余，单次命中也应直接返修。\n"
        f"中文字符约{scan['chinese_chars']}；短段（≤14字）{scan['short_paragraph_count']}/{scan['paragraph_count']}；"
        f"显性比喻标记{scan['simile_count']}次；风格标记密度约{scan['marker_density_per_1000']}/千字。\n"
        f"高置信冗余：{scan['high_confidence_redundancy_count']}处；"
        f"词形计数：{marker_rows}\n句法族计数：{syntax_rows}\n术语负担：{technical_rows}\n\n"
        f"候选句：\n{candidate_rows}"
    )
