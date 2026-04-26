import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


def _to_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_api_base: str = os.getenv("OPENAI_API_BASE", "https://api.deepseek.com")
    openai_model: str = os.getenv("OPENAI_MODEL", "deepseek-chat")
    openai_reasoner_model: str = os.getenv("OPENAI_REASONER_MODEL", "deepseek-reasoner")
    enable_reasoner: bool = _to_bool(os.getenv("ENABLE_REASONER"), default=True)
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./resume_qa.db")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    promotion_trigger_resume_count: int = int(os.getenv("PROMOTION_TRIGGER_RESUME_COUNT", "10"))
    promotion_fallback_hours: int = int(os.getenv("PROMOTION_FALLBACK_HOURS", "24"))


settings = Settings()
