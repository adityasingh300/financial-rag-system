"""Optional Langfuse observability client wrapper."""

import logging
import os
from app.core.config import get_settings

logger = logging.getLogger(__name__)

try:
    from langfuse import Langfuse  # type: ignore
except ImportError:
    Langfuse = None

langfuse = None


def _init_langfuse():
    global langfuse
    settings = get_settings()
    secret_key = settings.LANGFUSE_SECRET_KEY or os.getenv("LANGFUSE_SECRET_KEY")
    public_key = settings.LANGFUSE_PUBLIC_KEY or os.getenv("LANGFUSE_PUBLIC_KEY")
    host = settings.LANGFUSE_HOST or os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    if Langfuse is not None and secret_key and public_key:
        try:
            langfuse = Langfuse(
                secret_key=secret_key,
                public_key=public_key,
                host=host,
            )
            logger.info("Langfuse initialized successfully (host=%s)", host)
        except Exception as exc:
            logger.warning("Failed to initialize Langfuse: %s", exc)
            langfuse = None
    return langfuse


_init_langfuse()


def get_langfuse():
    """Return initialized Langfuse client or None when unconfigured."""
    return langfuse
