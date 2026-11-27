"""Financial analysis agent for numerical extraction, margins, and ratios."""

import re
from typing import Dict, List, Optional

from app.core.config import get_settings
from app.rag.vector_store import LocalVectorStore, get_vector_store


class FinancialAgent:
    """Agent specialized in financial metrics, ratios, and numerical computations."""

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
                "You are a financial analyst specializing in calculations and financial metrics.\n"
                "Extract numbers from the context, show calculation steps, and provide units.\n\n"
                f"Context:\n{context}\n\nTask: {question}\n\nAnswer:"
            )
            resp = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                temperature=0,
                messages=[{"role": "user", "content": prompt}],
            )
            return resp.choices[0].message.content or None
        except Exception:
            return None

    @staticmethod
    def _extract_metrics(text: str) -> Dict[str, List[str]]:
        currency = re.findall(
            r"\$\s?\d+(?:,\d{3})*(?:\.\d+)?(?:\s?(?:billion|million|thousand|B|M|K))?",
            text,
            flags=re.IGNORECASE,
        )
        percentages = re.findall(r"\d+(?:\.\d+)?%", text)
        return {"currency": currency, "percentages": percentages}

    def _offline_analyze(self, question: str, context: str) -> str:
        if not context.strip():
            return (
                "No financial data found in the knowledge base to run calculations. "
                "Upload a financial report or statement first."
            )

        extracted = self._extract_metrics(context)
        lines = ["Financial Analysis (Offline Computation):"]

        # Attempt direct profit margin computation if revenue and net/operating income appear
        rev_match = re.search(
            r"revenue[^.\n$]*\$\s?(\d+(?:\.\d+)?)\s*(billion|million)?",
            context,
            flags=re.IGNORECASE,
        )
        inc_match = re.search(
            r"(?:operating income|net income|profit)[^.\n$]*\$\s?(\d+(?:\.\d+)?)\s*(billion|million)?",
            context,
            flags=re.IGNORECASE,
        )
        if rev_match and inc_match:
            rev_val = float(rev_match.group(1))
            inc_val = float(inc_match.group(1))
            if rev_match.group(2) and rev_match.group(2).lower() == "billion":
                rev_val *= 1000.0
            if inc_match.group(2) and inc_match.group(2).lower() == "billion":
                inc_val *= 1000.0
            if rev_val > 0:
                margin = (inc_val / rev_val) * 100.0
                lines.append(
                    f"- Computed margin from extracted figures: "
                    f"{inc_val:.2f} / {rev_val:.2f} = {margin:.2f}%"
                )

        if extracted["currency"]:
            lines.append("- Monetary figures detected: " + ", ".join(extracted["currency"][:6]))
        if extracted["percentages"]:
            lines.append("- Percentages/ratios detected: " + ", ".join(extracted["percentages"][:6]))

        relevant = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+|\n+", context)
            if any(ch.isdigit() for ch in s)
        ]
        if relevant:
            lines.append("- Supporting lines: " + " | ".join(relevant[:3]))

        return "\n".join(lines)

    def analyze(self, question: str, context: str = "") -> str:
        """Perform financial analysis based on retrieved context."""
        resolved_context = context or self._get_context(question)
        llm_reply = self._call_llm(question, resolved_context) if resolved_context else None
        if llm_reply:
            return llm_reply
        return self._offline_analyze(question, resolved_context)


def financial_agent(query: str, context: str = "") -> str:
    return FinancialAgent().analyze(query, context=context)
