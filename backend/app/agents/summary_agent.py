"""Executive summary agent for condensing financial filings into bullet briefs."""

import re
from typing import Optional

from app.core.config import get_settings
from app.rag.vector_store import LocalVectorStore, get_vector_store


class SummaryAgent:
    """Agent specialized in structured executive summaries."""

    def __init__(self, vector_store: Optional[LocalVectorStore] = None) -> None:
        self.vector_store = vector_store or get_vector_store()

    def _get_context(self, question: str, k: int = 5) -> str:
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
                "You are an executive summary specialist. Summarize the content below "
                "using clear bullet points highlighting key metrics and takeaways.\n\n"
                f"Content:\n{context}\n\nTask: {question}\n\nSummary:"
            )
            resp = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                temperature=0.3,
                messages=[{"role": "user", "content": prompt}],
            )
            return resp.choices[0].message.content or None
        except Exception:
            return None

    @staticmethod
    def _offline_summarize(context: str) -> str:
        if not context.strip():
            return (
                "No uploaded content is available to summarize yet. "
                "Please upload a financial document first."
            )
        sentences = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+|\n+", context)
            if len(s.strip()) > 12
        ]
        # Prefer sentences containing quantitative figures first while preserving readability
        bullets = sorted(
            sentences,
            key=lambda s: (bool(re.search(r"\d", s)), len(s)),
            reverse=True,
        )[:5]
        return "Executive Summary:\n" + "\n".join(f"• {b}" for b in bullets)

    def summarize(self, question: str, context: str = "") -> str:
        """Create a concise summary based on retrieved financial content."""
        resolved_context = context or self._get_context(question)
        llm_reply = self._call_llm(question, resolved_context) if resolved_context else None
        if llm_reply:
            return llm_reply
        return self._offline_summarize(resolved_context)


def summary_agent(query: str, context: str = "") -> str:
    return SummaryAgent().summarize(query, context=context)
