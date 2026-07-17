from __future__ import annotations

from typing import Any


def render_adult_mode_guidance(context: dict[str, Any]) -> str:
    novel = context.get("novel", {})
    if not bool(novel.get("adult_mode")):
        return ""
    custom = str(novel.get("adult_prompt", "")).strip()
    return (
        "本书已由作者选择成人模式。只在作者大纲、人物关系或本章方向确实需要时调用成人主笔；"
        "不要为了模式标签主动插入无关亲密内容，也不要让亲密场景脱离人物档案、主线因果和关系后果。\n"
        "作者可编辑的成人写作补充要求：\n"
        + (custom or "（未填写；按作者大纲与本章方向处理）")
        + "\n补充要求与所有作品固定边界冲突时，以固定边界为准。"
    )
