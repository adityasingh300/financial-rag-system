"""Research agent for factual retrieval and QA over financial documents."""

import re
from typing import List, Optional

from app.core.config import get_settings
from app.rag.vector_store import LocalVectorStore, get_vector_store


class ResearchAgent:
    """Retrieves relevant document chunks and synthesizes factual answers."""

    def __init__(self, vector_store: Optional[LocalVectorStore] = None) -> None:
        self.vector_store = vector_store or get_vector_store()

    def _get_context(self, question: str, k: int = 3) -> str:
        docs = self.vector_store.similarity_search(question, k=k)
        return "\n\n".join(doc.page_content for doc in docs)

    def _call_llm(self, question: str, context: str) -> Optional[str]:
        settings = get_settings()
        if not settings.OPENAI_API_KEY.strip():
            return None
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.OPENAI_API_KEY.strip())
            prompt = (
                "You are a financial research assistant. Use the context below to "
                "answer concisely. If the context lacks the answer, say so.\n\n"
                f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"
            )
            resp = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                temperature=0,
                messages=[{"role": "user", "content": prompt}],
            )
            return resp.choices[0].message.content or None
        except Exception:
            return None

    def _offline_answer(self, question: str, context: str) -> str:
        if not context.strip():
            return (
                "No financial documents are currently indexed. "
                "Please upload a PDF or TXT filing first so I can answer your question."
            )
        q_terms = set(re.findall(r"[a-z0-9]+", question.lower()))
        sentences = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+|\n+", context)
            if s.strip()
        ]
        ranked: List[tuple[int, str]] = []
        for sent in sentences:
            s_terms = set(re.findall(r"[a-z0-9]+", sent.lower()))
            overlap = len(q_terms & s_terms)
            ranked.append((overlap, sent))
        ranked.sort(key=lambda item: item[0], reverse=True)
        top = [item[1] for item in ranked[:3] if item[0] > 0] or [s for _, s in ranked[:2]]
        return "Based on the uploaded documents:\n" + " ".join(top)

    def ask(self, question: str, context: str = "") -> str:
        """Answer a factual question using RAG retrieval."""
        resolved_context = context or self._get_context(question)
        llm_reply = self._call_llm(question, resolved_context) if resolved_context else None
        if llm_reply:
            return llm_reply
        return self._offline_answer(question, resolved_context)


def research_agent(query: str, context: str = "") -> str:
    return ResearchAgent().ask(query, context=context)
