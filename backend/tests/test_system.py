"""Comprehensive pytest suite for the Multi-Agent Financial RAG System."""

from pathlib import Path
import sys

import pytest
from starlette.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.graph import run_agent_graph
from app.agents.orchestrator import OrchestratorAgent
from app.api.routes.chat import reset_orchestrator
from app.core.config import get_settings
from app.models.database import DatabaseStore, set_store
from app.rag.document_processor import DocumentProcessor
from app.rag.embeddings import LocalHashEmbeddings
from app.rag.vector_store import LocalVectorStore, reset_vector_stores
from app.main import app


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolate SQLite DB, vector store dir, and disable OpenAI calls for deterministic tests."""
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "")
    monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path / "chroma_db"))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'test_rag.db').as_posix()}")

    get_settings.cache_clear()
    reset_vector_stores()
    reset_orchestrator()

    store = DatabaseStore(database_url=f"sqlite:///{(tmp_path / 'test_rag.db').as_posix()}")
    set_store(store)
    yield tmp_path
    store.close()
    set_store(None)
    reset_vector_stores()
    reset_orchestrator()
    get_settings.cache_clear()


def test_document_processor_splits_and_preserves_metadata():
    processor = DocumentProcessor(chunk_size=120, chunk_overlap=20)
    sample = (
        "Acme Corp reported Q4 2025 revenue of $50.0 million, up 12% year-over-year. "
        "Operating income reached $10.0 million with strong cash flow. "
        "Net income rose to $7.5 million due to lower cloud infrastructure costs."
    )
    chunks = processor.process_text(sample, source="acme_q4.txt")
    assert len(chunks) >= 2
    assert all(c.metadata["source"] == "acme_q4.txt" for c in chunks)
    assert chunks[0].metadata["chunk_index"] == 0


def test_local_embeddings_and_vector_store_persistence(tmp_path: Path):
    embedder = LocalHashEmbeddings(dim=128)
    v1 = embedder.embed_query("Apple Q4 revenue growth")
    v2 = embedder.embed_query("Apple Q4 revenue growth")
    assert len(v1) == 128
    assert v1 == pytest.approx(v2)

    store = LocalVectorStore(persist_dir=str(tmp_path), collection_name="unit_test")
    proc = DocumentProcessor(chunk_size=300, chunk_overlap=50)
    chunks = proc.process_text(
        "Tesla reported Q4 revenue of $25.2 billion and free cash flow of $2.3 billion.",
        source="tesla.txt",
    )
    assert store.add_documents(chunks) == len(chunks)

    # Reload from disk to verify persistence
    reloaded = LocalVectorStore(persist_dir=str(tmp_path), collection_name="unit_test")
    hits = reloaded.similarity_search("Tesla revenue Q4", k=2)
    assert len(hits) == 1
    assert "$25.2 billion" in hits[0].page_content

    assert reloaded.delete_by_source("tesla.txt") == len(chunks)
    assert reloaded.count() == 0


def test_orchestrator_routes_to_specialized_agents(isolated_env: Path):
    store = LocalVectorStore(persist_dir=str(isolated_env / "chroma_db"))
    proc = DocumentProcessor()
    chunks = proc.process_text(
        "Tesla Inc. reported Q4 revenue of $25.2 billion. Operating income was $2.1 billion with 8.2% operating margin.",
        source="tesla_q4.txt",
    )
    store.add_documents(chunks)

    orch = OrchestratorAgent(vector_store=store)

    res_research = orch.process("What was Tesla's Q4 revenue?")
    assert res_research["agent_used"] == "research"
    assert "25.2 billion" in res_research["response"]

    res_fin = orch.process("Calculate the profit margin from the report")
    assert res_fin["agent_used"] == "financial"
    assert "Financial Analysis" in res_fin["response"]
    assert "8.33%" in res_fin["response"]

    res_sum = orch.process("Summarize the quarterly highlights")
    assert res_sum["agent_used"] == "summary"
    assert "Executive Summary:" in res_sum["response"]


def test_standalone_graph_routing(isolated_env: Path):
    out = run_agent_graph(
        "Calculate operating margin",
        context="Revenue was $100 million and operating income was $25 million.",
    )
    assert out["agent_used"] == "financial"
    assert "25.00%" in out["response"]


def test_api_end_to_end_upload_chat_metrics_delete(isolated_env: Path):
    client = TestClient(app)

    # Health checks
    assert client.get("/").status_code == 200
    assert client.get("/health").json() == {"status": "healthy"}
    assert client.get("/chat/health").json() == {"status": "ok"}

    # Reject unsupported extension cleanly with 400 (not 500)
    bad = client.post(
        "/documents/upload",
        files={"file": ("malware.exe", b"binary", "application/octet-stream")},
    )
    assert bad.status_code == 400

    # Upload TXT report
    report_bytes = (
        b"Nvidia reported Q4 revenue of $22.1 billion and operating income of $13.6 billion.\n"
        b"Data Center revenue grew significantly year-over-year."
    )
    up = client.post(
        "/documents/upload",
        files={"file": ("nvidia_q4.txt", report_bytes, "text/plain")},
    )
    assert up.status_code == 200
    up_data = up.json()
    assert up_data["filename"] == "nvidia_q4.txt"
    assert up_data["num_chunks"] >= 1
    doc_id = up_data["id"]

    # List documents
    listed = client.get("/documents/list").json()
    assert len(listed) == 1
    assert listed[0]["id"] == doc_id

    # Chat query triggers FinancialAgent and records real metrics
    chat_resp = client.post(
        "/chat/",
        json={"message": "Calculate Nvidia profit margin for Q4", "session_id": "s1"},
    )
    assert chat_resp.status_code == 200
    chat_data = chat_resp.json()
    assert chat_data["agent_used"] == "financial"
    assert "61.54%" in chat_data["response"]

    # Real metrics reflect 1 document and 1 financial query
    metrics = client.get("/metrics/summary").json()
    assert metrics["total_documents"] == 1
    assert metrics["total_queries"] == 1
    assert metrics["agent_usage"]["financial"] == 1
    assert metrics["agent_percentages"]["financial"] == 100.0

    # Delete document removes both SQLite record and vector chunks
    deleted = client.delete(f"/documents/{doc_id}")
    assert deleted.status_code == 200
    assert deleted.json()["removed_chunks"] >= 1
    assert client.get("/documents/list").json() == []
