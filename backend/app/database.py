"""SQLite database persistence layer with WAL mode and cascade deletes."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import settings

PathLike = Path | str | None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_db_path(db_path: PathLike = None) -> str:
    if db_path is None:
        target = settings.DATABASE_PATH
    elif isinstance(db_path, str):
        if db_path == ":memory:":
            return ":memory:"
        target = Path(db_path)
    else:
        target = db_path

    target.parent.mkdir(parents=True, exist_ok=True)
    return str(target)


@contextmanager
def get_connection(db_path: PathLike = None) -> Iterator[sqlite3.Connection]:
    """Open a configured SQLite connection with foreign keys and automatic transaction management."""
    resolved = _resolve_db_path(db_path)
    conn = sqlite3.connect(resolved, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        if resolved != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: PathLike = None) -> None:
    """Create the summaries and chat_messages tables (and migrate columns if needed)."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id TEXT NOT NULL,
                youtube_url TEXT NOT NULL,
                title TEXT NOT NULL,
                thumbnail_url TEXT NOT NULL,
                style TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT 'English',
                source_mode TEXT NOT NULL DEFAULT 'transcript',
                transcript_text TEXT NOT NULL,
                transcript_json TEXT NOT NULL,
                short_summary TEXT NOT NULL,
                key_points_json TEXT NOT NULL,
                main_takeaways_json TEXT NOT NULL,
                timestamps_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                summary_id INTEGER NOT NULL REFERENCES summaries(id) ON DELETE CASCADE,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_summaries_created_at
                ON summaries(created_at DESC);

            CREATE INDEX IF NOT EXISTS idx_chat_messages_summary_id
                ON chat_messages(summary_id, id ASC);
            """
        )

        # Safe forward migration for existing local SQLite databases
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(summaries)").fetchall()
        }
        if "source_mode" not in cols:
            conn.execute(
                "ALTER TABLE summaries ADD COLUMN source_mode TEXT NOT NULL DEFAULT 'transcript'"
            )


def _deserialize_summary_row(row: sqlite3.Row) -> dict[str, Any]:
    keys = row.keys()
    return {
        "id": row["id"],
        "video_id": row["video_id"],
        "youtube_url": row["youtube_url"],
        "title": row["title"],
        "thumbnail_url": row["thumbnail_url"],
        "style": row["style"],
        "language": row["language"],
        "source_mode": row["source_mode"] if "source_mode" in keys else "transcript",
        "transcript_text": row["transcript_text"],
        "transcript": json.loads(row["transcript_json"]),
        "short_summary": row["short_summary"],
        "key_points": json.loads(row["key_points_json"]),
        "main_takeaways": json.loads(row["main_takeaways_json"]),
        "timestamps": json.loads(row["timestamps_json"]),
        "created_at": row["created_at"],
    }


def _deserialize_summary_list_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "video_id": row["video_id"],
        "youtube_url": row["youtube_url"],
        "title": row["title"],
        "thumbnail_url": row["thumbnail_url"],
        "style": row["style"],
        "language": row["language"],
        "short_summary": row["short_summary"],
        "created_at": row["created_at"],
    }


def create_summary(data: dict[str, Any], db_path: PathLike = None) -> dict[str, Any]:
    """Insert a summary record and return the stored representation."""
    created_at = data.get("created_at") or _utc_now_iso()
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO summaries (
                video_id, youtube_url, title, thumbnail_url, style, language,
                source_mode, transcript_text, transcript_json, short_summary,
                key_points_json, main_takeaways_json, timestamps_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["video_id"],
                data["youtube_url"],
                data["title"],
                data["thumbnail_url"],
                data["style"],
                data.get("language", "English"),
                data.get("source_mode", "transcript"),
                data["transcript_text"],
                json.dumps(data.get("transcript", []), ensure_ascii=False),
                data["short_summary"],
                json.dumps(data.get("key_points", []), ensure_ascii=False),
                json.dumps(data.get("main_takeaways", []), ensure_ascii=False),
                json.dumps(data.get("timestamps", []), ensure_ascii=False),
                created_at,
            ),
        )
        new_id = int(cursor.lastrowid)
        row = conn.execute("SELECT * FROM summaries WHERE id = ?", (new_id,)).fetchone()
        return _deserialize_summary_row(row)


def get_summary(summary_id: int, db_path: PathLike = None) -> dict[str, Any] | None:
    """Fetch a single summary by ID, or None if missing."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM summaries WHERE id = ?", (summary_id,)
        ).fetchone()
        if row is None:
            return None
        return _deserialize_summary_row(row)


def list_summaries(
    query: str | None = None, db_path: PathLike = None
) -> list[dict[str, Any]]:
    """List summaries ordered newest-first, optionally filtered by search text."""
    with get_connection(db_path) as conn:
        if query and query.strip():
            pattern = f"%{query.strip()}%"
            rows = conn.execute(
                """
                SELECT id, video_id, youtube_url, title, thumbnail_url,
                       style, language, short_summary, created_at
                FROM summaries
                WHERE title LIKE ? OR short_summary LIKE ?
                ORDER BY id DESC
                """,
                (pattern, pattern),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, video_id, youtube_url, title, thumbnail_url,
                       style, language, short_summary, created_at
                FROM summaries
                ORDER BY id DESC
                """
            ).fetchall()
        return [_deserialize_summary_list_row(row) for row in rows]


def delete_summary(summary_id: int, db_path: PathLike = None) -> bool:
    """Delete a summary (and cascade chat messages). Returns True if a row was removed."""
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM summaries WHERE id = ?", (summary_id,))
        return cursor.rowcount > 0


def add_chat_message(
    summary_id: int, role: str, content: str, db_path: PathLike = None
) -> dict[str, Any]:
    """Persist a user or assistant message tied to a summary."""
    created_at = _utc_now_iso()
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO chat_messages (summary_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (summary_id, role, content, created_at),
        )
        msg_id = int(cursor.lastrowid)
        row = conn.execute(
            "SELECT * FROM chat_messages WHERE id = ?", (msg_id,)
        ).fetchone()
        return dict(row)


def get_chat_messages(summary_id: int, db_path: PathLike = None) -> list[dict[str, Any]]:
    """Return ordered Q&A history for a given summary."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, summary_id, role, content, created_at
            FROM chat_messages
            WHERE summary_id = ?
            ORDER BY id ASC
            """,
            (summary_id,),
        ).fetchall()
        return [dict(row) for row in rows]
