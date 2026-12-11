import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from src.api.models import (
    ChatMessageOut,
    CitationSource,
    DocumentOut,
    ReasoningTrace,
    SessionDetail,
    SessionSummary,
)
from src.config import get_settings


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class LocalDatabase:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else get_settings().sqlite_db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    mode TEXT,
                    verification TEXT,
                    is_emergency INTEGER NOT NULL DEFAULT 0,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    reasoning_json TEXT,
                    feedback TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    page_count INTEGER NOT NULL,
                    uploaded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback_log (
                    id TEXT PRIMARY KEY,
                    message_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    rating TEXT NOT NULL,
                    comment TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

    def create_session(self, title: str) -> str:
        sid = str(uuid.uuid4())
        now = _now_iso()
        clean_title = title.strip()[:72] or "New Consultation"
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (sid, clean_title, now, now),
            )
        return sid

    def list_sessions(self) -> list[SessionSummary]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT s.id, s.title, s.updated_at, COUNT(m.id) AS msg_count
                FROM sessions s
                LEFT JOIN messages m ON m.session_id = s.id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
        return [
            SessionSummary(
                id=r["id"],
                title=r["title"],
                updated_at=datetime.fromisoformat(r["updated_at"]),
                message_count=r["msg_count"],
            )
            for r in rows
        ]

    def get_session(self, session_id: str) -> Optional[SessionDetail]:
        with self._conn() as conn:
            s = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if not s:
                return None
            msgs = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC",
                (session_id,),
            ).fetchall()

        parsed_msgs = [
            ChatMessageOut(
                id=m["id"],
                role=m["role"],
                content=m["content"],
                mode=m["mode"],
                verification=m["verification"],
                is_emergency=bool(m["is_emergency"]),
                sources=[CitationSource(**src) for src in json.loads(m["sources_json"] or "[]")],
                reasoning=ReasoningTrace(**json.loads(m["reasoning_json"]))
                if m["reasoning_json"]
                else None,
                feedback=m["feedback"],
                created_at=datetime.fromisoformat(m["created_at"]),
            )
            for m in msgs
        ]
        return SessionDetail(
            id=s["id"],
            title=s["title"],
            created_at=datetime.fromisoformat(s["created_at"]),
            updated_at=datetime.fromisoformat(s["updated_at"]),
            messages=parsed_msgs,
        )

    def rename_session(self, session_id: str, title: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
                (title.strip(), _now_iso(), session_id),
            )
            return cur.rowcount > 0

    def delete_session(self, session_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0

    def save_message(self, session_id: str, msg: ChatMessageOut) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO messages
                (id, session_id, role, content, mode, verification, is_emergency, sources_json, reasoning_json, feedback, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg.id,
                    session_id,
                    msg.role,
                    msg.content,
                    msg.mode,
                    msg.verification,
                    int(msg.is_emergency),
                    json.dumps([s.model_dump() for s in msg.sources]),
                    msg.reasoning.model_dump_json() if msg.reasoning else None,
                    msg.feedback,
                    msg.created_at.isoformat(),
                ),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (msg.created_at.isoformat(), session_id),
            )

    def save_feedback(self, session_id: str, message_id: str, rating: str, comment: Optional[str]) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE messages SET feedback = ? WHERE id = ? AND session_id = ?",
                (rating, message_id, session_id),
            )
            conn.execute(
                "INSERT INTO feedback_log (id, message_id, session_id, rating, comment, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), message_id, session_id, rating, comment, _now_iso()),
            )

    def add_document(
        self, doc_id: str, filename: str, file_path: str, chunk_count: int, page_count: int
    ) -> DocumentOut:
        now = _now_iso()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO documents (id, filename, file_path, chunk_count, page_count, uploaded_at) VALUES (?, ?, ?, ?, ?, ?)",
                (doc_id, filename, file_path, chunk_count, page_count, now),
            )
        return DocumentOut(
            id=doc_id,
            filename=filename,
            chunk_count=chunk_count,
            page_count=page_count,
            uploaded_at=datetime.fromisoformat(now),
        )

    def list_documents(self) -> list[DocumentOut]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY uploaded_at DESC").fetchall()
        return [
            DocumentOut(
                id=r["id"],
                filename=r["filename"],
                chunk_count=r["chunk_count"],
                page_count=r["page_count"],
                uploaded_at=datetime.fromisoformat(r["uploaded_at"]),
            )
            for r in rows
        ]

    def delete_document(self, doc_id: str) -> Optional[str]:
        with self._conn() as conn:
            row = conn.execute("SELECT file_path FROM documents WHERE id = ?", (doc_id,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            return row["file_path"]
