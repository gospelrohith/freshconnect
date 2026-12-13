from __future__ import annotations

import sqlite3
from typing import List, Optional

from utils.db import connect_db, transaction


def create_notification(
    db_path,
    user_id: int,
    text: str,
    connection: Optional[sqlite3.Connection] = None,
) -> None:
    if connection is not None:
        connection.execute(
            "INSERT INTO notifications(user, text, seen) VALUES(?, ?, 0)",
            (user_id, text),
        )
        return

    standalone_connection = connect_db(db_path)
    with transaction(standalone_connection) as conn:
        conn.execute(
            "INSERT INTO notifications(user, text, seen) VALUES(?, ?, 0)",
            (user_id, text),
        )


def get_unread_notifications(db_path, user_id: int, limit: int = 10) -> List[dict]:
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            "SELECT id, text, timestamp FROM notifications WHERE user = ? AND seen = 0 "
            "ORDER BY timestamp DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]


def list_notifications(db_path, user_id: int, limit: int = 20) -> List[dict]:
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            "SELECT id, text, seen, timestamp FROM notifications WHERE user = ? "
            "ORDER BY timestamp DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]


def count_unread_notifications(db_path, user_id: int) -> int:
    connection = connect_db(db_path)
    try:
        row = connection.execute(
            "SELECT COUNT(*) AS unread_count FROM notifications WHERE user = ? AND seen = 0",
            (user_id,),
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        return 0
    return int(row["unread_count"])


def mark_notifications_seen(db_path, user_id: int) -> None:
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        conn.execute("UPDATE notifications SET seen = 1 WHERE user = ?", (user_id,))
