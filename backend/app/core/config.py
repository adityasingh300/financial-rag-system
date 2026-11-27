"""Application settings with automatic .env loading and zero-crash defaults."""

from functools import lru_cache
from pathlib import Path
import os
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _load_dotenv(env_path: Path) -> None:
    """Populate os.environ from a .env file without overriding existing vars."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


class Settings(BaseModel):
    # API Keys (empty defaults allow offline heuristic / local RAG mode)
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    ANTHROPIC_API_KEY: str = ""

    # Database
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'financial_rag.db').as_posix()}"

    # Vector DB
    CHROMA_PERSIST_DIR: str = str(BASE_DIR / "chroma_db")

    # Observability
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"

    # Application
    SECRET_KEY: str = "dev-secret-key"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"


@lru_cache()
def get_settings() -> Settings:
    """Load settings from environment variables and backend/.env."""
    _load_dotenv(BASE_DIR / ".env")
    _load_dotenv(BASE_DIR.parent / ".env")
    fields = {
        name: os.environ[name]
        for name in Settings.model_fields
        if name in os.environ
    }
    return Settings(**fields)
