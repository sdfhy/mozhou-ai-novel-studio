from __future__ import annotations

from typing import Any


RELATIONSHIP_KEYWORDS = (
    "言情", "现言", "古言", "爱情", "恋爱", "婚恋", "先婚后爱", "甜宠",
    "女频", "女性成长", "感情线", "暧昧", "亲密", "夫妻", "情侣", "爱人",
    "发生关系", "共度一夜", "圆房", "洞房", "欲望", "身体关系",
)

FEMALE_FOCUS_KEYWORDS = (
    "女频", "女性成长", "大女主", "女强", "女主文", "女性群像",
)


def render_relationship_safety() -> str:
    return (
        "涉及亲密或性关系的角色必须明确为成年人，出于自愿，并具备判断与同意能力；"
        "同意必须可以持续撤回，醉酒、失去意识、胁迫、恐惧、权力强制或无法表达意愿不得视为同意。"
        "不符合这些条件的情节不得作为合意亲密内容处理。作品没有亲密情节时，本条不改变题材、剧情或正文尺度。"
    )


def _context_text(context: dict[str, Any]) -> str:
    novel = context["novel"]
    chapter = context.get("chapter", {})
    return " ".join(
        str(value)
        for value in (
            novel.get("genre", ""), novel.get("title", ""), novel.get("premise", ""),
            novel.get("story_outline", ""), chapter.get("goal", ""), chapter.get("outline", ""),
        )
    ).lower()


def render_relationship_guidance(context: dict[str, Any]) -> str:
    text = _context_text(context)
    if not any(keyword.lower() in text for keyword in RELATIONSHIP_KEYWORDS):
        return ""
    female_focus = any(keyword.lower() in text for keyword in FEMALE_FOCUS_KEYWORDS)
    agency_rule = (
        "- 女性角色拥有完整欲望、主动权、拒绝权和判断力。叙述贴近她如何感知、选择与改变，而不是把她当成供他人观看的身体。\n"
        if female_focus
        else "- 视角人物拥有完整欲望、主动权、拒绝权和判断力；不要把任何一方只当成供另一方观看或征服的身体。\n"
    )
    return (
        "以下是关系线的写作工具，不是每章必做清单。只有作者大纲、本章方向或人物关系确实需要时才启用。\n"
        "- 把亲密推进写成双方作出的关系决定，而不只是身体动作：明确谁先靠近、为什么此刻愿意、仍有哪些顾虑、对方如何理解并回应。\n"
        "- 张力不只来自亲吻。可使用视线停留、声音变化、呼吸与距离、衣物和空间、主动触碰、停顿、撤回与再次确认，让身体语言承载欲望和权力变化。\n"
        "- 成年角色之间的合意亲密可以明确写到关系已经进一步发生，不必一律在亲吻处仓促切断；重点写主体感受、互相回应、节奏变化、情绪暴露和关系后果，避免器官罗列与机械动作说明。\n"
        + agency_rule
        +
        "- 同意应当能从清醒状态、语言或持续回应中被理解；犹豫、沉默、醉酒、恐惧或权力压迫不能被自动解释为同意。涉及亲密情节的角色必须明确成年。\n"
        "- 作者大纲要求推进关系时，场景结束后应留下可观察变化；作者安排停滞、回避、维持表面正常或单纯相处时，可以不改变关系状态，不得为套规则强加变化。\n"
        "- 不要反复使用同一套脸红、抵墙、掐腰、咬唇、清晨醒来等动作模板；根据人物性格、关系阶段、场所和当时冲突重新组织。\n"
        "- 感情线与事业、悬疑、权谋或成长主线互相施加代价和选择，不把亲密场景写成可整段删除的独立福利。"
    )
