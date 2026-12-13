from __future__ import annotations

from datetime import datetime
from typing import Dict, List

from services.coin_service import adjust_balance
from services.notification_service import create_notification
from utils.db import connect_db, transaction


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def find_matches(db_path, user_id: int, have: str, need: str) -> List[Dict[str, object]]:
    normalized_have = _normalize(have)
    normalized_need = _normalize(need)
    if not normalized_have or not normalized_need:
        return []
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            """
            SELECT trades.id, trades.userA, trades.itemA, trades.itemB, users.username
            FROM trades
            JOIN users ON users.id = trades.userA
            WHERE trades.kind = 'exchange'
              AND trades.status = 'open'
              AND trades.userA != ?
              AND lower(trades.itemA) = ?
              AND lower(trades.itemB) = ?
            ORDER BY trades.updated_at DESC, trades.id DESC
            """,
            (user_id, normalized_need, normalized_have),
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]


def create_exchange_trade(db_path, user_id: int, have: str, need: str) -> Dict[str, object]:
    normalized_have = _normalize(have)
    normalized_need = _normalize(need)
    if not normalized_have or not normalized_need:
        raise ValueError("Both have and need values are required.")
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        reciprocal = conn.execute(
            """
            SELECT id, userA, itemA, itemB
            FROM trades
            WHERE kind = 'exchange'
              AND status = 'open'
              AND userA != ?
              AND lower(itemA) = ?
              AND lower(itemB) = ?
            ORDER BY updated_at DESC, id DESC
            LIMIT 1
            """,
            (user_id, normalized_need, normalized_have),
        ).fetchone()

        if reciprocal is None:
            cursor = conn.execute(
                """
                INSERT INTO trades(userA, userB, itemA, itemB, status, kind, coins_awarded, timestamp, updated_at)
                VALUES(?, ?, ?, ?, 'open', 'exchange', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (user_id, user_id, normalized_have, normalized_need),
            )
            return {"status": "open", "trade_id": int(cursor.lastrowid)}

        conn.execute(
            """
            UPDATE trades
            SET userB = ?, status = 'matched', updated_at = ?
            WHERE id = ?
            """,
            (user_id, _now(), int(reciprocal["id"])),
        )
        create_notification(
            db_path,
            int(reciprocal["userA"]),
            f"Veg exchange match found for {reciprocal['itemA']} and {reciprocal['itemB']}.",
            connection=conn,
        )
        create_notification(
            db_path,
            user_id,
            f"Veg exchange match found for {normalized_have} and {normalized_need}.",
            connection=conn,
        )
        return {
            "status": "matched",
            "trade_id": int(reciprocal["id"]),
            "partner_id": int(reciprocal["userA"]),
        }


def complete_exchange_trade(db_path, trade_id: int, user_id: int) -> None:
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        row = conn.execute(
            "SELECT * FROM trades WHERE id = ? AND kind = 'exchange'",
            (trade_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Trade not found.")
        if int(row["userA"]) != user_id and int(row["userB"]) != user_id:
            raise ValueError("You cannot complete this trade.")
        if row["status"] != "matched":
            raise ValueError("Only matched trades can be completed.")
        adjust_balance(db_path, int(row["userA"]), 5, connection=conn)
        adjust_balance(db_path, int(row["userB"]), 5, connection=conn)
        conn.execute(
            """
            UPDATE trades
            SET status = 'completed', coins_awarded = 10, updated_at = ?
            WHERE id = ?
            """,
            (_now(), trade_id),
        )
        create_notification(db_path, int(row["userA"]), "Veg exchange completed. +5 coins awarded.", connection=conn)
        create_notification(db_path, int(row["userB"]), "Veg exchange completed. +5 coins awarded.", connection=conn)


def list_user_exchange_trades(db_path, user_id: int) -> List[Dict[str, object]]:
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            """
            SELECT trades.*, user_a.username AS user_a_name, user_b.username AS user_b_name
            FROM trades
            JOIN users AS user_a ON user_a.id = trades.userA
            JOIN users AS user_b ON user_b.id = trades.userB
            WHERE trades.kind = 'exchange' AND (trades.userA = ? OR trades.userB = ?)
            ORDER BY trades.updated_at DESC, trades.id DESC
            """,
            (user_id, user_id),
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]
