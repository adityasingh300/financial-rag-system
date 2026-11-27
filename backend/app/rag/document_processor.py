"""Document extraction and overlapping chunk splitter (PDF, TXT, MD, CSV)."""

from dataclasses import dataclass, field
import io
from typing import Any, Dict, List

from pypdf import PdfReader


@dataclass
class TextChunk:
    """Lightweight document chunk compatible with LangChain's Document interface."""

    page_content: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class DocumentProcessor:
    """Extracts text from financial filings and splits into overlapping chunks."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and < chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def _split_text(self, text: str) -> List[str]:
        cleaned = "\n".join(line.rstrip() for line in text.splitlines()).strip()
        if not cleaned:
            return []
        if len(cleaned) <= self.chunk_size:
            return [cleaned]

        chunks: List[str] = []
        start = 0
        length = len(cleaned)
        while start < length:
            end = min(start + self.chunk_size, length)
            if end < length:
                # Prefer breaking at paragraph, sentence, or word boundary
                for sep in ("\n\n", "\n", ". ", " "):
                    idx = cleaned.rfind(sep, start + self.chunk_size // 2, end)
                    if idx != -1:
                        end = idx + len(sep)
                        break
            piece = cleaned[start:end].strip()
            if piece:
                chunks.append(piece)
            if end >= length:
                break
            start = max(end - self.chunk_overlap, start + 1)
        return chunks

    def process_pdf(self, file_content: bytes, filename: str) -> List[TextChunk]:
        """Extract text from a PDF byte payload and split into chunks."""
        pdf_file = io.BytesIO(file_content)
        pdf_reader = PdfReader(pdf_file)
        pages_text = [page.extract_text() or "" for page in pdf_reader.pages]
        full_text = "\n\n".join(t for t in pages_text if t.strip())
        return self._build_chunks(full_text, filename=filename, file_type="pdf")

    def process_text(
        self, text: str, source: str = "text", file_type: str = "text"
    ) -> List[TextChunk]:
        """Process plain text, Markdown, or CSV content into overlapping chunks."""
        return self._build_chunks(text, filename=source, file_type=file_type)

    def _build_chunks(
        self, text: str, filename: str, file_type: str
    ) -> List[TextChunk]:
        parts = self._split_text(text)
        return [
            TextChunk(
                page_content=part,
                metadata={
                    "source": filename,
                    "type": file_type,
                    "chunk_index": idx,
                },
            )
            for idx, part in enumerate(parts)
        ]
