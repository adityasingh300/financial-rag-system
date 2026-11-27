"""Lightweight SQLite persistence layer for documents, conversations, and query metrics."""

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from threading import Lock
from typing import Any, Dict, Generator, List, Optional

from app.core.config import get_settings


@dataclass
class DocumentRecord:
    id: int
    filename: str
    file_type: str
    content_preview: str
    num_chunks: int
    uploaded_at: datetime


@dataclass
class ConversationRecord:
    id: int
    session_id: str
    user_message: str
    agent_used: str
    agent_response: str
    created_at: datetime


def _resolve_sqlite_path(database_url: str) -> str:
    if database_url == ":memory:" or database_url.endswith(":memory:"):
        return ":memory:"
    if database_url.startswith("sqlite:///"):
        path = Path(database_url[len("sqlite:///"):])
        path.parent.mkdir(parents=True, exist_ok=True)
        return str(path)
    # Fallback to local SQLite file if a remote Postgres URL is configured without driver
    settings_dir = Path(__file__).resolve().parent.parent.parent
    fallback = settings_dir / "financial_rag.db"
    fallback.parent.mkdir(parents=True, exist_ok=True)
    return str(fallback)


class DatabaseStore:
    """Thread-safe SQLite repository for documents, chat history, and telemetry."""

    def __init__(self, database_url: Optional[str] = None) -> None:
        url = database_url or get_settings().DATABASE_URL
        self.db_path = _resolve_sqlite_path(url)
        self._lock = Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    content_preview TEXT DEFAULT '',
                    num_chunks INTEGER NOT NULL DEFAULT 0,
                    uploaded_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    user_message TEXT NOT NULL,
                    agent_used TEXT NOT NULL,
                    agent_response TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS query_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_used TEXT NOT NULL,
                    latency_sec REAL NOT NULL,
                    input_tokens INTEGER NOT NULL,
                    output_tokens INTEGER NOT NULL,
                    cost_usd REAL NOT NULL,
                    success INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                )
                """
            )

    # ── Documents ────────────────────────────────────────────────────────────

    def add_document(
        self,
        filename: str,
        file_type: str,
        content_preview: str,
        num_chunks: int,
    ) -> DocumentRecord:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO documents (filename, file_type, content_preview, num_chunks, uploaded_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (filename, file_type, content_preview, num_chunks, now),
            )
            doc_id = int(cur.lastrowid)
        return DocumentRecord(
            id=doc_id,
            filename=filename,
            file_type=file_type,
            content_preview=content_preview,
            num_chunks=num_chunks,
            uploaded_at=datetime.fromisoformat(now),
        )

    def list_documents(self) -> List[DocumentRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM documents ORDER BY id DESC"
            ).fetchall()
        return [
            DocumentRecord(
                id=row["id"],
                filename=row["filename"],
                file_type=row["file_type"],
                content_preview=row["content_preview"],
                num_chunks=row["num_chunks"],
                uploaded_at=datetime.fromisoformat(row["uploaded_at"]),
            )
            for row in rows
        ]

    def get_document(self, document_id: int) -> Optional[DocumentRecord]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        if not row:
            return None
        return DocumentRecord(
            id=row["id"],
            filename=row["filename"],
            file_type=row["file_type"],
            content_preview=row["content_preview"],
            num_chunks=row["num_chunks"],
            uploaded_at=datetime.fromisoformat(row["uploaded_at"]),
        )

    def delete_document(self, document_id: int) -> Optional[DocumentRecord]:
        doc = self.get_document(document_id)
        if not doc:
            return None
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        return doc

    # ── Conversations & Metrics ──────────────────────────────────────────────

    def add_conversation(
        self,
        session_id: str,
        user_message: str,
        agent_used: str,
        agent_response: str,
    ) -> ConversationRecord:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO conversations (session_id, user_message, agent_used, agent_response, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, user_message, agent_used, agent_response, now),
            )
            conv_id = int(cur.lastrowid)
        return ConversationRecord(
            id=conv_id,
            session_id=session_id,
            user_message=user_message,
            agent_used=agent_used,
            agent_response=agent_response,
            created_at=datetime.fromisoformat(now),
        )

    def list_conversations(self, session_id: Optional[str] = None) -> List[ConversationRecord]:
        with self._lock:
            if session_id:
                rows = self._conn.execute(
                    "SELECT * FROM conversations WHERE session_id = ? ORDER BY id DESC",
                    (session_id,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM conversations ORDER BY id DESC"
                ).fetchall()
        return [
            ConversationRecord(
                id=row["id"],
                session_id=row["session_id"],
                user_message=row["user_message"],
                agent_used=row["agent_used"],
                agent_response=row["agent_response"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def record_query_metric(
        self,
        agent_used: str,
        latency_sec: float,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
        success: bool = True,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO query_metrics
                    (agent_used, latency_sec, input_tokens, output_tokens, cost_usd, success, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    agent_used,
                    round(latency_sec, 4),
                    input_tokens,
                    output_tokens,
                    round(cost_usd, 6),
                    1 if success else 0,
                    now,
                ),
            )

    def get_metrics_summary(self) -> Dict[str, Any]:
        with self._lock:
            doc_stats = self._conn.execute(
                "SELECT COUNT(*) AS cnt, COALESCE(SUM(num_chunks), 0) AS chunks FROM documents"
            ).fetchone()
            q_stats = self._conn.execute(
                """
                SELECT
                    COUNT(*) AS total_queries,
                    COALESCE(AVG(latency_sec), 0.0) AS avg_time,
                    COALESCE(MIN(latency_sec), 0.0) AS fastest,
                    COALESCE(MAX(latency_sec), 0.0) AS slowest,
                    COALESCE(SUM(cost_usd), 0.0) AS total_cost,
                    COALESCE(SUM(input_tokens), 0) AS input_tokens,
                    COALESCE(SUM(output_tokens), 0) AS output_tokens,
                    COALESCE(AVG(success) * 100.0, 100.0) AS success_rate
                FROM query_metrics
                """
            ).fetchone()
            agent_rows = self._conn.execute(
                "SELECT agent_used, COUNT(*) AS cnt FROM query_metrics GROUP BY agent_used"
            ).fetchall()

        total_queries = int(q_stats["total_queries"])
        total_cost = float(q_stats["total_cost"])
        agent_usage = {"research": 0, "financial": 0, "summary": 0}
        for row in agent_rows:
            name = row["agent_used"]
            agent_usage[name] = int(row["cnt"])

        total_agent_queries = sum(agent_usage.values())
        agent_percentages = (
            {k: round((v / total_agent_queries) * 100.0, 2) for k, v in agent_usage.items()}
            if total_agent_queries > 0
            else {k: 0.0 for k in agent_usage}
        )

        return {
            "total_queries": total_queries,
            "avg_response_time": round(float(q_stats["avg_time"]), 3),
            "total_cost": round(total_cost, 6),
            "success_rate": round(float(q_stats["success_rate"]), 1),
            "cost_per_query": round(total_cost / total_queries, 6) if total_queries else 0.0,
            "fastest_query": round(float(q_stats["fastest"]), 3),
            "slowest_query": round(float(q_stats["slowest"]), 3),
            "total_documents": int(doc_stats["cnt"]),
            "total_chunks": int(doc_stats["chunks"]),
            "total_input_tokens": int(q_stats["input_tokens"]),
            "total_output_tokens": int(q_stats["output_tokens"]),
            "agent_usage": agent_usage,
            "agent_percentages": agent_percentages,
        }

    def close(self) -> None:
        with self._lock:
            self._conn.close()


_default_store: Optional[DatabaseStore] = None


def get_store() -> DatabaseStore:
    global _default_store
    if _default_store is None:
        _default_store = DatabaseStore()
    return _default_store


def set_store(store: Optional[DatabaseStore]) -> None:
    """Override the singleton store (useful for isolated tests)."""
    global _default_store
    _default_store = store


def get_db() -> Generator[DatabaseStore, None, None]:
    yield get_store()
