from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import ROOT_DIR, get_settings
from .database import Database
from .repository import ChapterRollbackError, NotFoundError, Repository
from .schemas import (
    ChapterInput,
    CharacterInput,
    DetailOutlineRequest,
    GenerateRequest,
    MemoryItemInput,
    ModelRequest,
    ModelSettingsInput,
    NovelInput,
    NovelOutlineRequest,
    OutlineModeInput,
    OutlineSegmentInput,
    PlanRequest,
    ReviewRequest,
    ReviseRequest,
    VersionRestoreRequest,
    WorldEntryInput,
)
from .services.gemini import GeminiError
from .services.author_priority import (
    apply_author_contract_to_plan,
    build_author_aware_system,
    sanitize_review_report,
)
from .services.craft_guidance import public_craft_guidance
from .services.genre_prompts import public_genre_guidance
from .services.model_settings import ModelSettingsStore
from .services.provider import build_model_client_from_config
from .services.story_diagnostics import diagnose_novel, merge_continuity_memories
from .services.timeline_diagnostics import diagnose_timeline
from .services.outline_context import format_reveal_nodes
from .services.prompts import (
    DETAIL_OUTLINE_SCHEMA,
    MEMORY_SCHEMA,
    OUTLINE_SCHEMA,
    PLAN_SCHEMA,
    REVIEW_SCHEMA,
    DETAIL_OUTLINE_SYSTEM,
    MEMORY_SYSTEM,
    OUTLINE_SYSTEM,
    PLANNER_SYSTEM,
    REVIEWER_SYSTEM,
    REVISER_SYSTEM,
    WRITER_SYSTEM,
    build_detail_outline_prompt,
    build_memory_prompt,
    build_outline_prompt,
    build_plan_prompt,
    build_review_prompt,
    build_revise_prompt,
    build_writer_prompt,
    format_internal_plan,
    format_memory,
    format_plan,
)


settings = get_settings()
database = Database(settings.database_path)
database.initialize()
repository = Repository(database)
model_settings_store = ModelSettingsStore(
    settings.database_path.parent / "model_settings.json", settings
)
model_config = model_settings_store.load()
gemini = build_model_client_from_config(model_config)

app = FastAPI(title="墨舟 AI 小说工作台", version="0.18.0")


def model_for(feature: str, requested: str | None = None) -> str:
    return (
        (requested or "").strip()
        or str(model_config.get("feature_models", {}).get(feature, "")).strip()
        or gemini.default_model
    )


def fail(exc: Exception) -> None:
    if isinstance(exc, NotFoundError):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, ChapterRollbackError):
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if isinstance(exc, GeminiError):
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if isinstance(exc, sqlite3.IntegrityError):
        raise HTTPException(status_code=409, detail="记录冲突，请检查章节编号是否重复") from exc
    raise exc


def apply_ai_reference_updates(
    novel_id: int,
    result: dict,
    source_text: str | None = None,
    *,
    source_chapter_id: int | None = None,
    source_chapter_number: int | None = None,
) -> None:
    character_source_type = "chapter_ai" if source_chapter_id else "outline_ai"
    for character in result.get("new_characters", result.get("characters", [])):
        repository.ensure_character(
            novel_id,
            character,
            source_type=character_source_type,
            source_chapter_id=source_chapter_id,
        )
    if "new_world_rules" not in result:
        for rule in result.get("world_rules", []):
            repository.ensure_world_rule(
                novel_id,
                rule,
                visibility="author",
                reveal_from_chapter=1,
                source_type="outline_ai",
            )
        return
    for rule in result.get("new_world_rules", []):
        if not isinstance(rule, dict):
            continue
        level = str(rule.get("evidence_level", "")).strip()
        quote = str(rule.get("source_quote", "")).strip()
        # Chapter prose often contains guesses and metaphors. Only a rule that
        # the memory pass labels as verified, with an actual source quote, may
        # enter the persistent world-rule table.
        if level != "正文已验证" or not quote:
            continue
        if source_text is not None and quote not in source_text:
            continue
        repository.ensure_world_rule(
            novel_id,
            rule,
            visibility="all",
            reveal_from_chapter=max(1, int(source_chapter_number or 0) + 1),
            source_type="chapter_ai",
            source_chapter_id=source_chapter_id,
        )


def summarize_and_index_chapter(chapter_id: int, requested_model: str | None = None) -> dict:
    context = repository.context_for_chapter(chapter_id)
    result = gemini.generate_json(
        system=MEMORY_SYSTEM,
        prompt=build_memory_prompt(context),
        schema=MEMORY_SCHEMA,
        model=model_for("memory", requested_model),
        temperature=0.2,
    )
    # A chapter is one reversible story stage. Re-running memory extraction
    # first removes everything previously derived from this chapter, including
    # new character cards, world facts and earlier memories it marked resolved.
    repository.clear_chapter_effects(chapter_id)
    updated = repository.patch("chapters", chapter_id, summary=format_memory(result))
    repository.replace_chapter_memories(
        chapter_id,
        merge_continuity_memories(
            result,
            context["chapter"]["content"],
            [item.get("name", "") for item in context.get("characters", [])],
        ),
    )
    repository.resolve_memories(
        context["chapter"]["novel_id"],
        result.get("resolved_memory_ids", []),
        resolved_by_chapter_id=chapter_id,
    )
    apply_ai_reference_updates(
        context["chapter"]["novel_id"],
        result,
        context["chapter"]["content"],
        source_chapter_id=chapter_id,
        source_chapter_number=context["chapter"]["number"],
    )
    return updated


@app.get("/api/health")
def health() -> dict:
    public = model_settings_store.public(model_config)
    return {
        "ok": True,
        "model_configured": public["configured"],
        "provider": gemini.provider_name,
        "default_model": gemini.default_model,
        "feature_models": public["feature_models"],
    }


@app.get("/api/settings/model")
def get_model_settings() -> dict:
    return model_settings_store.public(model_config)


@app.put("/api/settings/model")
def update_model_settings(payload: ModelSettingsInput) -> dict:
    global model_config, gemini
    try:
        model_config = model_settings_store.save(payload.model_dump())
        gemini = build_model_client_from_config(model_config)
        return model_settings_store.public(model_config)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/models")
def models() -> dict:
    try:
        return {"models": gemini.list_models(), "default_model": gemini.default_model}
    except Exception as exc:
        fail(exc)


@app.get("/api/novels")
def list_novels() -> list[dict]:
    return repository.list_novels()


@app.post("/api/novels", status_code=201)
def create_novel(payload: NovelInput) -> dict:
    return repository.create("novels", payload.model_dump())


@app.get("/api/novels/{novel_id}")
def get_novel(novel_id: int) -> dict:
    try:
        novel = repository.get_novel(novel_id)
        novel["characters"] = repository.list_for_novel("characters", novel_id)
        novel["world_entries"] = repository.list_for_novel("world_entries", novel_id)
        novel["outline_segments"] = repository.list_for_novel(
            "outline_segments", novel_id
        )
        novel["chapters"] = repository.list_for_novel("chapters", novel_id)
        novel["memory_items"] = repository.list_memories(novel_id)
        novel["genre_guidance"] = public_genre_guidance(novel)
        novel["craft_guidance"] = public_craft_guidance()
        novel["story_diagnostics"] = diagnose_novel(novel["chapters"])
        return novel
    except Exception as exc:
        fail(exc)


@app.post("/api/novels/{novel_id}/ai/outline")
def generate_novel_outline(novel_id: int, payload: NovelOutlineRequest) -> dict:
    try:
        context = repository.context_for_novel(novel_id)
        if not (context["novel"].get("story_outline", "").strip() or context["novel"]["premise"].strip()):
            raise HTTPException(status_code=400, detail="请先填写作者全书大纲，再让 AI 整理作品资料")
        result = gemini.generate_json(
            system=OUTLINE_SYSTEM,
            prompt=build_outline_prompt(context, payload.instruction),
            schema=OUTLINE_SCHEMA,
            model=model_for("planner", payload.model),
            temperature=0.55,
            max_output_tokens=8192,
        )
        updated = repository.patch(
            "novels",
            novel_id,
            premise=str(result.get("premise", context["novel"].get("premise", ""))).strip(),
            story_outline=(
                context["novel"].get("story_outline", "").strip()
                or str(result.get("story_outline", "")).strip()
            ),
            volume_outline=str(result.get("volume_outline", "")).strip(),
            planned_ending=str(result.get("planned_ending", "")).strip(),
            writing_rules=str(result.get("writing_rules", "")).strip(),
            forbidden_patterns=str(result.get("forbidden_patterns", "")).strip(),
        )
        apply_ai_reference_updates(novel_id, result)
        return updated
    except HTTPException:
        raise
    except Exception as exc:
        fail(exc)


@app.put("/api/novels/{novel_id}")
def update_novel(novel_id: int, payload: NovelInput) -> dict:
    try:
        return repository.update("novels", novel_id, payload.model_dump())
    except Exception as exc:
        fail(exc)


@app.patch("/api/novels/{novel_id}/outline-mode")
def update_outline_mode(novel_id: int, payload: OutlineModeInput) -> dict:
    try:
        return repository.patch(
            "novels", novel_id, outline_mode=payload.outline_mode
        )
    except Exception as exc:
        fail(exc)


@app.delete("/api/novels/{novel_id}", status_code=204)
def delete_novel(novel_id: int) -> None:
    try:
        repository.delete("novels", novel_id)
    except Exception as exc:
        fail(exc)


@app.post("/api/novels/{novel_id}/outline-segments", status_code=201)
def create_outline_segment(
    novel_id: int, payload: OutlineSegmentInput
) -> dict:
    try:
        repository.get_novel(novel_id)
        return repository.create(
            "outline_segments", payload.model_dump(), novel_id
        )
    except Exception as exc:
        fail(exc)


@app.post("/api/novels/{novel_id}/ai/outline-segment-draft")
def generate_outline_segment_draft(
    novel_id: int, payload: DetailOutlineRequest
) -> dict:
    """Compile the master outline into an author-reviewable range draft."""

    try:
        context = repository.context_for_detail_outline(novel_id)
        novel = context["novel"]
        if not (
            str(novel.get("story_outline") or "").strip()
            or str(novel.get("premise") or "").strip()
        ):
            raise HTTPException(
                status_code=400,
                detail="请先填写作者总纲，再让 AI 编译章节区间",
            )
        result = gemini.generate_json(
            system=DETAIL_OUTLINE_SYSTEM,
            prompt=build_detail_outline_prompt(
                context,
                payload.start_chapter,
                payload.end_chapter,
                payload.instruction,
            ),
            schema=DETAIL_OUTLINE_SCHEMA,
            model=model_for("planner", payload.model),
            temperature=0.35,
            max_output_tokens=8192,
        )
        try:
            reveal_plan = format_reveal_nodes(
                result.get("reveal_nodes", []),
                payload.start_chapter,
                payload.end_chapter,
                require_time=True,
                require_per_chapter=True,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"AI 返回的逐章计划不完整：{exc}",
            ) from exc
        return {
            "start_chapter": payload.start_chapter,
            "end_chapter": payload.end_chapter,
            "title": str(result.get("title") or "").strip(),
            "entry_state": str(result.get("entry_state") or "").strip(),
            "exit_state": str(result.get("exit_state") or "").strip(),
            "alignment_notes": str(
                result.get("alignment_notes") or ""
            ).strip(),
            "outline": str(result.get("outline") or "").strip(),
            "reveal_plan": reveal_plan,
            "forbidden_reveals": str(
                result.get("forbidden_reveals") or ""
            ).strip(),
            "priority": 0,
        }
    except HTTPException:
        raise
    except Exception as exc:
        fail(exc)


@app.get("/api/novels/{novel_id}/timeline-diagnostics")
def get_timeline_diagnostics(novel_id: int) -> dict:
    """Check prose and outline chronology without calling a language model."""

    try:
        repository.get_novel(novel_id)
        chapters = repository.list_for_novel("chapters", novel_id)
        outline_segments = repository.list_for_novel(
            "outline_segments", novel_id
        )
        return diagnose_timeline(chapters, outline_segments)
    except Exception as exc:
        fail(exc)


@app.put("/api/outline-segments/{item_id}")
def update_outline_segment(
    item_id: int, payload: OutlineSegmentInput
) -> dict:
    try:
        return repository.update(
            "outline_segments", item_id, payload.model_dump()
        )
    except Exception as exc:
        fail(exc)


@app.delete("/api/outline-segments/{item_id}", status_code=204)
def delete_outline_segment(item_id: int) -> None:
    try:
        repository.delete("outline_segments", item_id)
    except Exception as exc:
        fail(exc)


@app.get("/api/novels/{novel_id}/outline-context")
def preview_outline_context(novel_id: int, chapter_number: int) -> dict:
    if chapter_number < 1:
        raise HTTPException(status_code=422, detail="章节编号必须大于等于1")
    try:
        return repository.outline_context_preview(novel_id, chapter_number)
    except Exception as exc:
        fail(exc)


@app.post("/api/novels/{novel_id}/characters", status_code=201)
def create_character(novel_id: int, payload: CharacterInput) -> dict:
    try:
        repository.get_novel(novel_id)
        return repository.create("characters", payload.model_dump(), novel_id)
    except Exception as exc:
        fail(exc)


@app.put("/api/characters/{item_id}")
def update_character(item_id: int, payload: CharacterInput) -> dict:
    try:
        data = payload.model_dump()
        # Once the author edits an AI-created card, it becomes author-owned and
        # must survive deletion of the chapter that first suggested it.
        data.update({"source_type": "author", "source_chapter_id": None})
        return repository.update("characters", item_id, data)
    except Exception as exc:
        fail(exc)


@app.delete("/api/characters/{item_id}", status_code=204)
def delete_character(item_id: int) -> None:
    try:
        repository.delete("characters", item_id)
    except Exception as exc:
        fail(exc)


@app.post("/api/novels/{novel_id}/world", status_code=201)
def create_world_entry(novel_id: int, payload: WorldEntryInput) -> dict:
    try:
        repository.get_novel(novel_id)
        return repository.create("world_entries", payload.model_dump(), novel_id)
    except Exception as exc:
        fail(exc)


@app.put("/api/world/{item_id}")
def update_world_entry(item_id: int, payload: WorldEntryInput) -> dict:
    try:
        data = payload.model_dump()
        # Once the author edits an AI suggestion, it becomes an explicit
        # author-owned rule and is no longer invalidated with a source chapter.
        data.update({"source_type": "author", "source_chapter_id": None})
        return repository.update("world_entries", item_id, data)
    except Exception as exc:
        fail(exc)


@app.delete("/api/world/{item_id}", status_code=204)
def delete_world_entry(item_id: int) -> None:
    try:
        repository.delete("world_entries", item_id)
    except Exception as exc:
        fail(exc)


@app.post("/api/novels/{novel_id}/memories", status_code=201)
def create_memory(novel_id: int, payload: MemoryItemInput) -> dict:
    try:
        repository.get_novel(novel_id)
        return repository.create_memory(novel_id, payload.model_dump())
    except Exception as exc:
        fail(exc)


@app.put("/api/memories/{item_id}")
def update_memory(item_id: int, payload: MemoryItemInput) -> dict:
    try:
        return repository.update_memory(item_id, payload.model_dump())
    except Exception as exc:
        fail(exc)


@app.delete("/api/memories/{item_id}", status_code=204)
def delete_memory(item_id: int) -> None:
    try:
        repository.delete("memory_items", item_id)
    except Exception as exc:
        fail(exc)


@app.post("/api/novels/{novel_id}/chapters", status_code=201)
def create_chapter(novel_id: int, payload: ChapterInput) -> dict:
    try:
        repository.get_novel(novel_id)
        return repository.create("chapters", payload.model_dump(), novel_id)
    except Exception as exc:
        fail(exc)


@app.put("/api/chapters/{item_id}")
def update_chapter(item_id: int, payload: ChapterInput) -> dict:
    try:
        before = repository.get("chapters", item_id)
        data = payload.model_dump()
        planning_fields_changed = any(
            str(before.get(field) or "") != str(data.get(field) or "")
            for field in ("title", "goal", "outline")
        )
        if "internal_plan" not in payload.model_fields_set:
            # A machine plan only belongs to the exact author-visible plan it
            # was generated with.  Once the author edits that plan, stale
            # hidden instructions must not survive and overrule the edit.
            data["internal_plan"] = (
                "" if planning_fields_changed else before.get("internal_plan", "")
            )
        updated = repository.update("chapters", item_id, data)
        if before["content"] != updated["content"] or planning_fields_changed:
            repository.clear_reviews(item_id)
        if before["content"] != updated["content"]:
            repository.clear_chapter_effects(item_id)
            updated = repository.patch("chapters", item_id, summary="")
            updated["memory_stale"] = True
        return updated
    except Exception as exc:
        fail(exc)


@app.delete("/api/chapters/{item_id}", status_code=204)
def delete_chapter(item_id: int) -> None:
    try:
        repository.delete_chapter_stage(item_id)
    except Exception as exc:
        fail(exc)


@app.get("/api/chapters/{item_id}/rollback-preview")
def chapter_rollback_preview(item_id: int) -> dict:
    try:
        return repository.chapter_rollback_preview(item_id)
    except Exception as exc:
        fail(exc)


@app.post("/api/novels/{novel_id}/ai/plan", status_code=201)
def plan_next_chapter(novel_id: int, payload: PlanRequest) -> dict:
    try:
        chapters = repository.list_for_novel("chapters", novel_id)
        next_number = max((item["number"] for item in chapters), default=0) + 1
        context = repository.context_for_next_chapter(
            novel_id, next_number, payload.goal
        )
        if context["outline_context"]["planning_blocked"]:
            reason = (
                f"第{next_number}章没有逐章揭露节点"
                if context["outline_context"]["missing_required_disclosure"]
                else f"第{next_number}章没有对应细化大纲"
            )
            raise HTTPException(
                status_code=400,
                detail=(
                    f"当前为蓝图模式，但{reason}。"
                    "请先在“细化大纲”中补全该章的揭露节点，"
                    "或切换为混合/探索模式。"
                ),
            )
        result = gemini.generate_json(
            system=build_author_aware_system(
                PLANNER_SYSTEM, context, payload.goal
            ),
            prompt=build_plan_prompt(context, payload.goal, payload.target_words),
            schema=PLAN_SCHEMA,
            model=model_for("planner", payload.model),
        )
        result = apply_author_contract_to_plan(result, context, payload.goal)
        return repository.create(
            "chapters",
            ChapterInput(
                number=next_number,
                title=result["title"],
                goal=payload.goal,
                outline=format_plan(result),
                internal_plan=format_internal_plan(result),
            ).model_dump(),
            novel_id,
        )
    except Exception as exc:
        fail(exc)


@app.post("/api/chapters/{chapter_id}/ai/generate")
def generate_chapter(chapter_id: int, payload: GenerateRequest) -> dict:
    try:
        chapter = repository.get("chapters", chapter_id)
        if not chapter["outline"].strip():
            raise HTTPException(status_code=400, detail="请先填写或生成章节方案")
        if chapter["content"].strip():
            repository.save_version(chapter_id, "重新生成前自动备份")
        context = repository.context_for_chapter(chapter_id)
        content = gemini.generate_text(
            system=build_author_aware_system(
                WRITER_SYSTEM, context, include_chapter_outline=True
            ),
            prompt=build_writer_prompt(context, payload.target_words),
            model=model_for(
                "adult_writer" if bool(context["novel"].get("adult_mode")) else "writer",
                payload.model,
            ),
            temperature=0.85,
            max_output_tokens=30000,
        )
        repository.clear_chapter_effects(chapter_id)
        repository.clear_reviews(chapter_id)
        updated = repository.patch(
            "chapters",
            chapter_id,
            content=content,
            summary="",
            status="初稿",
        )
        if payload.auto_summarize:
            try:
                updated = summarize_and_index_chapter(chapter_id)
            except Exception as summary_error:
                # 正文已经安全落盘；摘要失败不应让作者误以为正文也丢失。
                updated["summary_warning"] = str(summary_error)
        return updated
    except HTTPException:
        raise
    except Exception as exc:
        fail(exc)


@app.post("/api/chapters/{chapter_id}/ai/summarize")
def summarize_chapter(chapter_id: int, payload: ModelRequest) -> dict:
    try:
        context = repository.context_for_chapter(chapter_id)
        if not context["chapter"]["content"].strip():
            raise HTTPException(status_code=400, detail="章节正文为空，无法整理记忆")
        return summarize_and_index_chapter(chapter_id, payload.model)
    except HTTPException:
        raise
    except Exception as exc:
        fail(exc)


@app.post("/api/chapters/{chapter_id}/ai/review")
def review_chapter(chapter_id: int, payload: ReviewRequest) -> dict:
    try:
        context = repository.context_for_chapter(chapter_id)
        if not context["chapter"]["content"].strip():
            raise HTTPException(status_code=400, detail="章节正文为空，无法审稿")
        result = gemini.generate_json(
            system=build_author_aware_system(
                REVIEWER_SYSTEM, context, include_chapter_outline=True
            ),
            prompt=build_review_prompt(context),
            schema=REVIEW_SCHEMA,
            model=model_for("reviewer", payload.model),
            temperature=0.25,
            max_output_tokens=6144,
        )
        result = sanitize_review_report(result)
        return repository.save_review(
            chapter_id, model_for("reviewer", payload.model), result
        )
    except HTTPException:
        raise
    except Exception as exc:
        fail(exc)


@app.get("/api/chapters/{chapter_id}/review")
def latest_review(chapter_id: int) -> dict | None:
    try:
        repository.get("chapters", chapter_id)
        return repository.latest_review(chapter_id)
    except Exception as exc:
        fail(exc)


@app.post("/api/chapters/{chapter_id}/ai/revise")
def revise_chapter(chapter_id: int, payload: ReviseRequest) -> dict:
    try:
        chapter = repository.get("chapters", chapter_id)
        if not chapter["content"].strip():
            raise HTTPException(status_code=400, detail="章节正文为空，无法返修")
        review = (
            repository.latest_review(chapter_id)
            if payload.mode == "review"
            else None
        )
        if payload.mode == "review" and not review:
            raise HTTPException(status_code=400, detail="请先运行 AI 审稿，再按报告返修")
        repository.save_version(
            chapter_id,
            (
                "AI返修前自动备份"
                if payload.mode == "review"
                else "作者意见改稿前自动备份"
            ),
        )
        context = repository.context_for_chapter(chapter_id)
        revised = gemini.generate_text(
            system=build_author_aware_system(
                REVISER_SYSTEM,
                context,
                payload.instruction,
                include_chapter_outline=True,
            ),
            prompt=build_revise_prompt(context, review or {}, payload.instruction),
            model=model_for(
                "adult_writer" if bool(context["novel"].get("adult_mode")) else "reviser",
                payload.model,
            ),
            temperature=0.65,
            max_output_tokens=30000,
        )
        repository.clear_chapter_effects(chapter_id)
        repository.clear_reviews(chapter_id)
        updated = repository.patch(
            "chapters",
            chapter_id,
            content=revised,
            summary="",
            status="返修稿",
        )
        if payload.auto_summarize:
            try:
                updated = summarize_and_index_chapter(chapter_id)
            except Exception as summary_error:
                updated["summary_warning"] = str(summary_error)
        return updated
    except HTTPException:
        raise
    except Exception as exc:
        fail(exc)


@app.get("/api/chapters/{chapter_id}/versions")
def list_versions(chapter_id: int) -> list[dict]:
    try:
        return repository.list_versions(chapter_id)
    except Exception as exc:
        fail(exc)


@app.post("/api/chapters/{chapter_id}/versions/restore")
def restore_version(chapter_id: int, payload: VersionRestoreRequest) -> dict:
    try:
        restored = repository.restore_version(chapter_id, payload.version_id)
        repository.clear_chapter_effects(chapter_id)
        repository.clear_reviews(chapter_id)
        restored = repository.patch("chapters", chapter_id, summary="")
        restored["memory_stale"] = True
        return restored
    except Exception as exc:
        fail(exc)


STATIC_DIR = ROOT_DIR / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/{full_path:path}", include_in_schema=False)
def frontend(full_path: str) -> FileResponse:
    requested = STATIC_DIR / full_path
    if full_path and requested.is_file() and requested.resolve().is_relative_to(STATIC_DIR.resolve()):
        return FileResponse(requested)
    return FileResponse(STATIC_DIR / "index.html")
    DETAIL_OUTLINE_SYSTEM,
    build_detail_outline_prompt,
