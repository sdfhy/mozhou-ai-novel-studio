from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | None = None) -> None:
    """加载一个最小的 .env 文件，不覆盖已经存在的环境变量。"""
    env_path = path or ROOT_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_path: Path
    model_provider: str
    model_api_key: str
    model_base_url: str
    model_name: str
    host: str
    port: int


def get_settings() -> Settings:
    database_value = os.getenv("NOVEL_AGENT_DB", "data/novel_agent.db")
    database_path = Path(database_value)
    if not database_path.is_absolute():
        database_path = ROOT_DIR / database_path
    base_url = (
        os.getenv("MODEL_BASE_URL", "").strip()
        or os.getenv("OPENAI_BASE_URL", "").strip()
    )
    provider = os.getenv("MODEL_PROVIDER", "").strip().lower()
    if not provider:
        provider = "openai_compatible" if base_url else "gemini"
    api_key = (
        os.getenv("MODEL_API_KEY", "").strip()
        or os.getenv("OPENAI_API_KEY", "").strip()
        or os.getenv("GEMINI_API_KEY", "").strip()
    )
    if api_key.lower() in {"your_api_key_here", "your_google_ai_studio_key"}:
        api_key = ""
    return Settings(
        database_path=database_path,
        model_provider=provider,
        model_api_key=api_key,
        model_base_url=base_url,
        model_name=(
            os.getenv("MODEL_NAME", "").strip()
            or os.getenv("OPENAI_MODEL", "").strip()
            or os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        ),
        host=os.getenv("NOVEL_AGENT_HOST", "127.0.0.1"),
        port=int(os.getenv("NOVEL_AGENT_PORT", "8765")),
    )
