"""AES-256 encrypted SQLCipher conversation and session repository."""

from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlcipher3 import dbapi2 as sqlcipher


@dataclass(slots=True)
class SessionRecord:
    """Metadata for a single conversation session."""

    id: str
    title: str | None
    created_at: str
    summary: str | None = None


def _generate_session_title(content: str, max_len: int = 48) -> str | None:
    cleaned = " ".join(content.split()).strip()
    if not cleaned:
        return None
    if len(cleaned) <= max_len:
        return cleaned
    truncated = cleaned[: max_len - 3].rsplit(" ", 1)[0].strip()
    return f"{truncated or cleaned[: max_len - 3]}..."


@dataclass(slots=True)
class MessageRecord:
    """Persisted turn inside a conversation session."""

    id: str
    session_id: str
    role: str
    content: str
    thinking: str | None = None
    sentiment: str | None = None
    model_used: str | None = None
    token_count: int = 0
    created_at: str = ""


@dataclass(slots=True)
class MemoryRecord:
    """Persisted long-term 2nd-brain memory (fact, preference, decision, project, person, episodic)."""

    id: str
    kind: str
    content: str
    source_session_id: str | None
    confidence: float
    created_at: str
    updated_at: str
    topic_key: str | None = None
    last_accessed_at: str | None = None
    supersedes_id: str | None = None
    active: bool = True


def _derive_hex_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


class DatabaseStore:
    """Thread-safe SQLCipher repository for AURA sessions and messages."""

    def __init__(
        self,
        db_path: Path,
        db_key: str,
        allow_plaintext_dev: bool = False,
    ) -> None:
        if not allow_plaintext_dev and len(db_key.strip()) < 16:
            raise ValueError("Database key must be at least 16 characters.")
        self._db_path = db_path
        self._db_key = db_key
        self._allow_plaintext_dev = allow_plaintext_dev
        self._lock = threading.RLock()
        self._conn: sqlcipher.Connection | sqlite3.Connection | None = None

    def _open_connection(self, path: Path) -> sqlcipher.Connection | sqlite3.Connection:
        path.parent.mkdir(parents=True, exist_ok=True)
        if self._allow_plaintext_dev and not self._db_key.strip():
            conn = sqlite3.connect(str(path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
        else:
            conn = sqlcipher.connect(str(path), check_same_thread=False)
            if os.name != "nt":
                conn.execute("PRAGMA cipher_memory_security = ON")
            hex_key = _derive_hex_key(self._db_key)
            conn.execute(f"PRAGMA key = \"x'{hex_key}'\"")
            conn.execute("PRAGMA cipher_compatibility = 4")
            conn.row_factory = sqlcipher.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA secure_delete = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def init(self) -> None:
        """Open the database and ensure schema tables exist."""
        with self._lock:
            if self._conn is None:
                self._conn = self._open_connection(self._db_path)
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    created_at TEXT NOT NULL,
                    summary TEXT
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    thinking TEXT,
                    sentiment TEXT,
                    model_used TEXT,
                    token_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_messages_session_created
                    ON messages(session_id, created_at);
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    content TEXT NOT NULL,
                    topic_key TEXT,
                    source_session_id TEXT,
                    confidence REAL NOT NULL DEFAULT 0.85,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_accessed_at TEXT,
                    supersedes_id TEXT,
                    active INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (source_session_id) REFERENCES sessions(id) ON DELETE SET NULL
                );
                CREATE INDEX IF NOT EXISTS idx_memories_active_kind
                    ON memories(active, kind, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_memories_session
                    ON memories(source_session_id);
                """
            )
            sess_cols = {
                str(r["name"])
                for r in self._conn.execute("PRAGMA table_info(sessions)").fetchall()
            }
            if "summary" not in sess_cols:
                self._conn.execute("ALTER TABLE sessions ADD COLUMN summary TEXT")
            mem_cols = {
                str(r["name"])
                for r in self._conn.execute("PRAGMA table_info(memories)").fetchall()
            }
            if "topic_key" not in mem_cols:
                self._conn.execute("ALTER TABLE memories ADD COLUMN topic_key TEXT")
            self._conn.commit()

    def close(self) -> None:
        """Close the active database connection."""
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    def _require_conn(self) -> sqlcipher.Connection | sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("DatabaseStore.init() must be called before querying.")
        return self._conn

    def create_session(self, title: str | None = None) -> SessionRecord:
        """Create and persist a new conversation session."""
        session = SessionRecord(
            id=str(uuid.uuid4()),
            title=title,
            created_at=datetime.now(UTC).isoformat(),
            summary=None,
        )
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                "INSERT INTO sessions (id, title, created_at, summary) VALUES (?, ?, ?, ?)",
                (session.id, session.title, session.created_at, None),
            )
            conn.commit()
        return session

    def get_session(self, session_id: str) -> SessionRecord | None:
        """Fetch metadata and rolling summary for a single session."""
        with self._lock:
            conn = self._require_conn()
            r = conn.execute(
                "SELECT id, title, created_at, summary FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
        if r is None:
            return None
        return SessionRecord(
            id=r["id"],
            title=r["title"],
            created_at=r["created_at"],
            summary=r["summary"],
        )

    def update_session_summary(self, session_id: str, summary: str) -> None:
        """Persist updated rolling conversation summary for a session."""
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                "UPDATE sessions SET summary = ? WHERE id = ?",
                (summary, session_id),
            )
            conn.commit()

    def list_sessions(self) -> list[SessionRecord]:
        """Return all sessions ordered newest first."""
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                "SELECT id, title, created_at, summary FROM sessions ORDER BY created_at DESC"
            ).fetchall()
        return [
            SessionRecord(
                id=r["id"],
                title=r["title"],
                created_at=r["created_at"],
                summary=r["summary"],
            )
            for r in rows
        ]

    def append_message(
        self,
        session_id: str,
        role: str,
        content: str,
        *,
        thinking: str | None = None,
        sentiment: str | None = None,
        model_used: str | None = None,
        token_count: int = 0,
    ) -> MessageRecord:
        """Append a message turn to an existing session (creating session if missing)."""
        msg = MessageRecord(
            id=str(uuid.uuid4()),
            session_id=session_id,
            role=role,
            content=content,
            thinking=thinking,
            sentiment=sentiment,
            model_used=model_used,
            token_count=token_count,
            created_at=datetime.now(UTC).isoformat(),
        )
        with self._lock:
            conn = self._require_conn()
            exists = conn.execute(
                "SELECT title FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            auto_title = _generate_session_title(content) if role == "user" else None
            if exists is None:
                conn.execute(
                    "INSERT INTO sessions (id, title, created_at, summary) VALUES (?, ?, ?, ?)",
                    (session_id, auto_title, msg.created_at, None),
                )
            elif exists["title"] is None and auto_title is not None:
                conn.execute(
                    "UPDATE sessions SET title = ? WHERE id = ? AND title IS NULL",
                    (auto_title, session_id),
                )
            conn.execute(
                """
                INSERT INTO messages (
                    id, session_id, role, content, thinking, sentiment,
                    model_used, token_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg.id,
                    msg.session_id,
                    msg.role,
                    msg.content,
                    msg.thinking,
                    msg.sentiment,
                    msg.model_used,
                    msg.token_count,
                    msg.created_at,
                ),
            )
            conn.commit()
        return msg

    @staticmethod
    def _rows_to_messages(rows: list[sqlite3.Row]) -> list[MessageRecord]:
        return [
            MessageRecord(
                id=r["id"],
                session_id=r["session_id"],
                role=r["role"],
                content=r["content"],
                thinking=r["thinking"],
                sentiment=r["sentiment"],
                model_used=r["model_used"],
                token_count=r["token_count"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def get_messages(self, session_id: str) -> list[MessageRecord]:
        """Fetch ordered conversation turns for a session."""
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                """
                SELECT id, session_id, role, content, thinking, sentiment,
                       model_used, token_count, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY rowid ASC
                """,
                (session_id,),
            ).fetchall()
        return self._rows_to_messages(rows)

    def get_recent_messages(self, session_id: str, limit: int = 40) -> list[MessageRecord]:
        """Fetch the newest `limit` messages for a session in chronological order."""
        bounded = max(1, limit)
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                """
                SELECT id, session_id, role, content, thinking, sentiment,
                       model_used, token_count, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY rowid DESC
                LIMIT ?
                """,
                (session_id, bounded),
            ).fetchall()
        rows.reverse()
        return self._rows_to_messages(rows)

    def delete_session(self, session_id: str) -> bool:
        """Delete a session, remove its episodic gist, and retain durable memories."""
        with self._lock:
            conn = self._require_conn()
            conn.execute("DELETE FROM memories WHERE id = ?", (f"ep:{session_id}",))
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
            return cur.rowcount > 0

    @staticmethod
    def _row_to_memory(r: sqlite3.Row) -> MemoryRecord:
        keys = r.keys() if hasattr(r, "keys") else ()
        return MemoryRecord(
            id=r["id"],
            kind=r["kind"],
            content=r["content"],
            topic_key=r["topic_key"] if "topic_key" in keys else None,
            source_session_id=r["source_session_id"],
            confidence=float(r["confidence"]),
            created_at=r["created_at"],
            updated_at=r["updated_at"],
            last_accessed_at=r["last_accessed_at"],
            supersedes_id=r["supersedes_id"],
            active=bool(r["active"]),
        )

    def add_memory(
        self,
        *,
        kind: str,
        content: str,
        topic_key: str | None = None,
        source_session_id: str | None = None,
        confidence: float = 0.85,
        supersedes_id: str | None = None,
        memory_id: str | None = None,
    ) -> MemoryRecord:
        """Persist a new active long-term memory entry."""
        now = datetime.now(UTC).isoformat()
        clean_topic = topic_key.strip() if isinstance(topic_key, str) and topic_key.strip() else None
        rec = MemoryRecord(
            id=memory_id or str(uuid.uuid4()),
            kind=kind.strip().lower(),
            content=content.strip(),
            topic_key=clean_topic,
            source_session_id=source_session_id,
            confidence=confidence,
            created_at=now,
            updated_at=now,
            last_accessed_at=None,
            supersedes_id=supersedes_id,
            active=True,
        )
        with self._lock:
            conn = self._require_conn()
            if rec.source_session_id is not None:
                conn.execute(
                    "INSERT OR IGNORE INTO sessions (id, title, created_at, summary) VALUES (?, NULL, ?, NULL)",
                    (rec.source_session_id, now),
                )
            conn.execute(
                """
                INSERT INTO memories (
                    id, kind, content, topic_key, source_session_id, confidence,
                    created_at, updated_at, last_accessed_at, supersedes_id, active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    rec.id,
                    rec.kind,
                    rec.content,
                    rec.topic_key,
                    rec.source_session_id,
                    rec.confidence,
                    rec.created_at,
                    rec.updated_at,
                    None,
                    rec.supersedes_id,
                ),
            )
            conn.commit()
        return rec

    def upsert_episodic_memory(self, session_id: str, content: str) -> MemoryRecord:
        """Create or update the canonical `ep:{session_id}` episodic memory."""
        now = datetime.now(UTC).isoformat()
        mem_id = f"ep:{session_id}"
        cleaned = content.strip()
        with self._lock:
            conn = self._require_conn()
            existing = conn.execute(
                "SELECT created_at FROM memories WHERE id = ?", (mem_id,)
            ).fetchone()
            created_at = str(existing["created_at"]) if existing else now
            conn.execute(
                """
                INSERT INTO memories (
                    id, kind, content, source_session_id, confidence,
                    created_at, updated_at, last_accessed_at, supersedes_id, active
                ) VALUES (?, 'episodic', ?, ?, 0.90, ?, ?, NULL, NULL, 1)
                ON CONFLICT(id) DO UPDATE SET
                    content = excluded.content,
                    updated_at = excluded.updated_at,
                    active = 1
                """,
                (mem_id, cleaned, session_id, created_at, now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (mem_id,)).fetchone()
        assert row is not None
        return self._row_to_memory(row)

    def get_memory(self, memory_id: str) -> MemoryRecord | None:
        """Fetch a single memory record by ID."""
        with self._lock:
            conn = self._require_conn()
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return self._row_to_memory(row) if row is not None else None

    def list_memories(
        self,
        *,
        kind: str | None = None,
        query: str | None = None,
        active_only: bool = True,
        limit: int = 50,
    ) -> list[MemoryRecord]:
        """List memories filtered optionally by active state, kind, or substring query."""
        clauses: list[str] = []
        params: list[object] = []
        if active_only:
            clauses.append("active = 1")
        if kind and kind.strip():
            clauses.append("kind = ?")
            params.append(kind.strip().lower())
        if query and query.strip():
            clauses.append("LOWER(content) LIKE ?")
            params.append(f"%{query.strip().lower()}%")
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM memories {where_sql} ORDER BY updated_at DESC LIMIT ?"
        params.append(max(1, min(limit, 500)))
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_memory(r) for r in rows]

    def deactivate_memory(self, memory_id: str) -> bool:
        """Mark a memory inactive without destroying audit/supersede lineage."""
        now = datetime.now(UTC).isoformat()
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute(
                "UPDATE memories SET active = 0, updated_at = ? WHERE id = ? AND active = 1",
                (now, memory_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def touch_memory(self, memory_id: str) -> None:
        """Refresh updated_at and last_accessed_at when a duplicate or hit is confirmed."""
        now = datetime.now(UTC).isoformat()
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                "UPDATE memories SET updated_at = ?, last_accessed_at = ? WHERE id = ?",
                (now, now, memory_id),
            )
            conn.commit()

    def verify_integrity(self, schema: str = "main") -> str:
        """Run PRAGMA integrity_check on the database (or attached backup schema)."""
        with self._lock:
            conn = self._require_conn()
            row = conn.execute(f"PRAGMA {schema}.integrity_check").fetchone()
            status = str(row[0]) if row else "unknown"
            if status.lower() != "ok":
                raise RuntimeError(f"Database integrity check failed ({schema}): {status}")
            return status

    def backup_to(self, dest_path: Path) -> None:
        """Create a consistent encrypted online backup of the active database."""
        with self._lock:
            conn = self._require_conn()
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            if dest_path.exists():
                dest_path.unlink()
            if self._allow_plaintext_dev and not self._db_key.strip():
                dest_conn = sqlite3.connect(str(dest_path))
                try:
                    conn.backup(dest_conn)
                    row = dest_conn.execute("PRAGMA integrity_check").fetchone()
                    if not row or str(row[0]).lower() != "ok":
                        raise RuntimeError("Plaintext DB backup failed integrity_check.")
                finally:
                    dest_conn.close()
                return

            hex_key = _derive_hex_key(self._db_key)
            escaped = str(dest_path).replace("'", "''")
            conn.execute(f"ATTACH DATABASE '{escaped}' AS aura_backup KEY \"x'{hex_key}'\"")
            try:
                conn.execute("SELECT sqlcipher_export('aura_backup')")
                row = conn.execute("PRAGMA aura_backup.integrity_check").fetchone()
                if not row or str(row[0]).lower() != "ok":
                    raise RuntimeError("Encrypted SQLCipher backup failed integrity_check.")
            finally:
                conn.execute("DETACH DATABASE aura_backup")
