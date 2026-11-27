"""Hybrid local vector store with JSON persistence and keyword+cosine scoring."""

import json
import math
from pathlib import Path
import re
from threading import Lock
from typing import Dict, List, Optional

from app.core.config import get_settings
from app.rag.document_processor import TextChunk
from app.rag.embeddings import get_embeddings

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "what", "when", "where", "which", "how", "who", "did", "does", "can", "will",
    "have", "has", "had", "not", "but", "about", "into", "their", "our", "your",
}


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9$%.+-]+", text.lower())
        if len(tok) > 1 and tok not in _STOPWORDS
    }


def _cosine(a: List[float], b: List[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class LocalVectorStore:
    """File-backed vector store using dense embeddings + lexical overlap reranking."""

    def __init__(self, persist_dir: str, collection_name: str = "financial_docs") -> None:
        self.persist_path = Path(persist_dir) / f"{collection_name}.json"
        self.persist_path.parent.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self.embedder = get_embeddings()
        self._lock = Lock()
        self._entries: List[Dict] = []
        self._load()

    def _load(self) -> None:
        if self.persist_path.is_file():
            try:
                data = json.loads(self.persist_path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    self._entries = data
            except Exception:
                self._entries = []

    def _save(self) -> None:
        self.persist_path.write_text(
            json.dumps(self._entries, ensure_ascii=False),
            encoding="utf-8",
        )

    def add_documents(self, chunks: List[TextChunk]) -> int:
        if not chunks:
            return 0
        texts = [c.page_content for c in chunks]
        vectors = self.embedder.embed_documents(texts)
        with self._lock:
            for chunk, vec in zip(chunks, vectors):
                self._entries.append(
                    {
                        "page_content": chunk.page_content,
                        "metadata": dict(chunk.metadata or {}),
                        "embedding": vec,
                    }
                )
            self._save()
        return len(chunks)

    def delete_by_source(self, source: str) -> int:
        with self._lock:
            before = len(self._entries)
            self._entries = [
                e for e in self._entries if e.get("metadata", {}).get("source") != source
            ]
            removed = before - len(self._entries)
            if removed:
                self._save()
            return removed

    def clear(self) -> None:
        with self._lock:
            self._entries = []
            self._save()

    def count(self) -> int:
        with self._lock:
            return len(self._entries)

    def similarity_search(self, query: str, k: int = 3) -> List[TextChunk]:
        with self._lock:
            entries = list(self._entries)
        if not entries or k <= 0:
            return []

        q_vec = self.embedder.embed_query(query)
        q_tokens = _tokenize(query)

        scored = []
        for idx, entry in enumerate(entries):
            content = entry.get("page_content", "")
            cos = _cosine(q_vec, entry.get("embedding", []))
            c_tokens = _tokenize(content)
            lexical = (
                len(q_tokens & c_tokens) / max(len(q_tokens), 1)
                if q_tokens
                else 0.0
            )
            score = 0.65 * cos + 0.35 * lexical
            scored.append((score, -idx, entry))

        scored.sort(reverse=True)
        return [
            TextChunk(
                page_content=item[2]["page_content"],
                metadata=dict(item[2].get("metadata", {})),
            )
            for item in scored[:k]
        ]


_stores: Dict[str, LocalVectorStore] = {}


def get_vector_store(
    collection_name: str = "financial_docs",
    persist_dir: Optional[str] = None,
) -> LocalVectorStore:
    """Return a cached or newly created vector store for a collection."""
    base_dir = persist_dir or get_settings().CHROMA_PERSIST_DIR
    cache_key = f"{base_dir}::{collection_name}"
    if cache_key not in _stores:
        _stores[cache_key] = LocalVectorStore(
            persist_dir=base_dir,
            collection_name=collection_name,
        )
    return _stores[cache_key]


def reset_vector_stores() -> None:
    """Clear in-memory vector store registry (useful in tests)."""
    _stores.clear()
