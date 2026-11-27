"""Embeddings backend with OpenAI support and deterministic local fallback."""

import hashlib
import math
from typing import List

from app.core.config import get_settings


class LocalHashEmbeddings:
    """Deterministic signed feature-hashing embedder (zero external dependencies)."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def embed_query(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        tokens = [t.lower() for t in text.split() if t]
        if not tokens:
            return vec
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self.embed_query(t) for t in texts]


class OpenAIEmbedderWrapper:
    """Lightweight OpenAI embeddings wrapper using the official openai SDK."""

    def __init__(self, api_key: str, model: str = "text-embedding-3-small") -> None:
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        self.model = model

    def embed_query(self, text: str) -> List[float]:
        resp = self.client.embeddings.create(model=self.model, input=[text])
        return list(resp.data[0].embedding)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        resp = self.client.embeddings.create(model=self.model, input=texts)
        return [list(item.embedding) for item in resp.data]


def get_embeddings():
    """Return OpenAI embeddings when OPENAI_API_KEY is configured, else local embeddings."""
    settings = get_settings()
    if settings.OPENAI_API_KEY.strip():
        try:
            return OpenAIEmbedderWrapper(api_key=settings.OPENAI_API_KEY.strip())
        except Exception:
            pass
    return LocalHashEmbeddings()
