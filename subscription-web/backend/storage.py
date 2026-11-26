"""SQLite-хранилище результатов анализа, изолированных по сессии."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

_DB_PATH = Path(__file__).resolve().parent / "scanner.db"
SESSION_RETENTION_DAYS = 30
MAX_SESSIONS = 1000


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS session_state ("
        " session_id TEXT PRIMARY KEY,"
        " payload TEXT NOT NULL,"
        " updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    return conn


def _cleanup(conn: sqlite3.Connection) -> None:
    conn.execute(
        "DELETE FROM session_state WHERE julianday(updated_at) < julianday('now', ?)",
        (f"-{SESSION_RETENTION_DAYS} days",),
    )
    conn.execute(
        "DELETE FROM session_state WHERE session_id IN ("
        " SELECT session_id FROM session_state"
        " ORDER BY updated_at DESC, session_id DESC LIMIT -1 OFFSET ?)",
        (MAX_SESSIONS,),
    )


def save_state(session_id: str, payload: dict) -> None:
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO session_state (session_id, payload) VALUES (?, ?) "
            "ON CONFLICT(session_id) DO UPDATE SET "
            "payload = excluded.payload, updated_at = CURRENT_TIMESTAMP",
            (session_id, json.dumps(payload, ensure_ascii=False)),
        )
        _cleanup(conn)


def load_state(session_id: str) -> dict | None:
    with closing(_connect()) as conn:
        row = conn.execute(
            "SELECT payload FROM session_state WHERE session_id = ?", (session_id,)
        ).fetchone()
    return json.loads(row[0]) if row else None


def clear_state(session_id: str) -> None:
    with closing(_connect()) as conn, conn:
        conn.execute("DELETE FROM session_state WHERE session_id = ?", (session_id,))
