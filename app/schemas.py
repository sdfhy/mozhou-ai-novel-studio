from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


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
    outline_mode: str = Field(
        default="hybrid", pattern="^(blueprint|hybrid|exploratory)$"
    )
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
    visibility: str = Field(default="all", pattern="^(all|planner|author)$")
    reveal_from_chapter: int = Field(default=1, ge=1)


class OutlineSegmentInput(BaseModel):
    start_chapter: int = Field(ge=1)
    end_chapter: int = Field(ge=1)
    title: str = Field(default="", max_length=160)
    entry_state: str = ""
    exit_state: str = ""
    alignment_notes: str = ""
    outline: str = ""
    reveal_plan: str = ""
    forbidden_reveals: str = ""
    priority: int = Field(default=0, ge=-100, le=100)

    @model_validator(mode="after")
    def validate_range(self) -> "OutlineSegmentInput":
        if self.end_chapter < self.start_chapter:
            raise ValueError("结束章节不能早于开始章节")
        return self


class DetailOutlineRequest(BaseModel):
    start_chapter: int = Field(ge=1)
    end_chapter: int = Field(ge=1)
    instruction: str = ""
    model: str | None = None

    @model_validator(mode="after")
    def validate_range(self) -> "DetailOutlineRequest":
        if self.end_chapter < self.start_chapter:
            raise ValueError("结束章节不能早于开始章节")
        if self.end_chapter - self.start_chapter > 199:
            raise ValueError("一次最多细化200章，请拆成多个阶段")
        return self


class OutlineModeInput(BaseModel):
    outline_mode: str = Field(pattern="^(blueprint|hybrid|exploratory)$")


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
    mode: str = Field(default="review", pattern="^(review|author)$")
    model: str | None = None
    auto_summarize: bool = True

    @model_validator(mode="after")
    def validate_instruction(self) -> "ReviseRequest":
        if self.mode == "author" and not self.instruction.strip():
            raise ValueError("按作者意见改稿时，请先填写具体修改要求")
        return self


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
