from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional

from utils.db import connect_db, transaction


def send_message(
    db_path,
    sender_id: int,
    receiver_id: int,
    message: str,
    context_type: str = "direct",
    context_ref: Optional[int] = None,
    connection: Optional[sqlite3.Connection] = None,
) -> int:
    if connection is not None:
        cursor = connection.execute(
            """
            INSERT INTO messages(sender, receiver, message, timestamp, seen, context_type, context_ref)
            VALUES(?, ?, ?, CURRENT_TIMESTAMP, 0, ?, ?)
            """,
            (sender_id, receiver_id, message, context_type, context_ref),
        )
        return int(cursor.lastrowid)
    standalone = connect_db(db_path)
    with transaction(standalone) as conn:
        cursor = conn.execute(
            """
            INSERT INTO messages(sender, receiver, message, timestamp, seen, context_type, context_ref)
            VALUES(?, ?, ?, CURRENT_TIMESTAMP, 0, ?, ?)
            """,
            (sender_id, receiver_id, message, context_type, context_ref),
        )
        return int(cursor.lastrowid)


def append_system_message(
    db_path,
    sender_id: int,
    receiver_id: int,
    message: str,
    context_type: str,
    context_ref: Optional[int] = None,
    connection: Optional[sqlite3.Connection] = None,
) -> int:
    return send_message(
        db_path=db_path,
        sender_id=sender_id,
        receiver_id=receiver_id,
        message=message,
        context_type=context_type,
        context_ref=context_ref,
        connection=connection,
    )


def list_threads(db_path, user_id: int, search: str = "") -> List[Dict[str, object]]:
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            """
            SELECT
                CASE WHEN sender = ? THEN receiver ELSE sender END AS partner_id,
                message,
                timestamp,
                sender,
                context_type,
                seen
            FROM messages
            WHERE sender = ? OR receiver = ?
            ORDER BY timestamp DESC, id DESC
            """,
            (user_id, user_id, user_id),
        ).fetchall()
        user_rows = connection.execute(
            "SELECT id, username, profile_image_path FROM users LEFT JOIN profiles ON profiles.user_id = users.id"
        ).fetchall()
    finally:
        connection.close()

    user_index = {int(row["id"]): dict(row) for row in user_rows}
    grouped: Dict[int, Dict[str, object]] = {}
    lowered_search = search.strip().lower()
    for row in rows:
        partner_id = int(row["partner_id"])
        partner = user_index.get(partner_id)
        if partner is None:
            continue
        thread = grouped.get(partner_id)
        if thread is None:
            if lowered_search and lowered_search not in partner["username"].lower() and lowered_search not in str(row["message"]).lower():
                continue
            grouped[partner_id] = {
                "partner_id": partner_id,
                "partner_name": partner["username"],
                "profile_image_path": partner.get("profile_image_path", ""),
                "last_message": row["message"],
                "last_timestamp": row["timestamp"],
                "context_type": row["context_type"],
                "unread_count": 0,
            }
            thread = grouped[partner_id]
        if int(row["sender"]) == partner_id and int(row["seen"]) == 0:
            thread["unread_count"] = int(thread["unread_count"]) + 1
    return list(grouped.values())


def list_messages(db_path, user_id: int, partner_id: int, page: int = 0, per_page: int = 20) -> List[Dict[str, object]]:
    offset = max(page, 0) * per_page
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            """
            SELECT id, sender, receiver, message, timestamp, seen, context_type, context_ref
            FROM messages
            WHERE (sender = ? AND receiver = ?) OR (sender = ? AND receiver = ?)
            ORDER BY timestamp DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            (user_id, partner_id, partner_id, user_id, per_page, offset),
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in reversed(rows)]


def mark_thread_seen(db_path, user_id: int, partner_id: int) -> None:
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        conn.execute(
            "UPDATE messages SET seen = 1 WHERE receiver = ? AND sender = ?",
            (user_id, partner_id),
        )
