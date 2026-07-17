from __future__ import annotations

from pydantic import BaseModel, Field


class NovelInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    genre: str = Field(default="", max_length=120)
    premise: str = ""
    story_outline: str = ""
    volume_outline: str = ""
    planned_ending: str = ""
    style_guide: str = ""
    writing_rules: str = ""
    forbidden_patterns: str = ""
    adult_mode: bool = False
    adult_prompt: str = ""
    status: str = Field(default="构思中", max_length=30)


class CharacterInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    role: str = Field(default="", max_length=80)
    profile: str = ""
    voice: str = ""
    behavior_rules: str = ""
    arc: str = ""


class WorldEntryInput(BaseModel):
    category: str = Field(default="世界规则", max_length=40)
    title: str = Field(min_length=1, max_length=120)
    content: str = ""
    is_locked: bool = True


class ChapterInput(BaseModel):
    number: int = Field(ge=1)
    title: str = Field(default="", max_length=120)
    goal: str = ""
    outline: str = ""
    internal_plan: str = ""
    content: str = ""
    summary: str = ""
    status: str = Field(default="草稿", max_length=30)


class PlanRequest(BaseModel):
    goal: str = Field(min_length=1)
    target_words: int = Field(default=3000, ge=500, le=10000)
    model: str | None = None


class GenerateRequest(BaseModel):
    target_words: int = Field(default=3000, ge=500, le=10000)
    model: str | None = None
    auto_summarize: bool = True


class ModelRequest(BaseModel):
    model: str | None = None


class NovelOutlineRequest(BaseModel):
    instruction: str = ""
    model: str | None = None


class MemoryItemInput(BaseModel):
    kind: str = Field(default="事件", max_length=30)
    title: str = Field(min_length=1, max_length=160)
    content: str = ""
    entities: list[str] = Field(default_factory=list)
    importance: int = Field(default=3, ge=1, le=5)
    status: str = Field(default="有效", max_length=20)


class ReviewRequest(BaseModel):
    model: str | None = None


class ReviseRequest(BaseModel):
    instruction: str = ""
    model: str | None = None
    auto_summarize: bool = True


class VersionRestoreRequest(BaseModel):
    version_id: int = Field(ge=1)


class FeatureModelSettings(BaseModel):
    planner: str = ""
    writer: str = ""
    adult_writer: str = ""
    memory: str = ""
    reviewer: str = ""
    reviser: str = ""


class ModelSettingsInput(BaseModel):
    provider: str = "openai_compatible"
    base_url: str = ""
    api_key: str = ""
    default_model: str = Field(min_length=1)
    feature_models: FeatureModelSettings = Field(default_factory=FeatureModelSettings)
