from __future__ import annotations

import sqlite3
from typing import Optional

from utils.db import connect_db, transaction


def get_balance(db_path, user_id: int) -> int:
    connection = connect_db(db_path)
    try:
        row = connection.execute("SELECT coins FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        connection.close()
    if row is None:
        raise ValueError("User not found.")
    return int(row["coins"])


def adjust_balance(
    db_path,
    user_id: int,
    delta: int,
    connection: Optional[sqlite3.Connection] = None,
) -> int:
    if connection is not None:
        return _adjust_balance_with_connection(connection, user_id, delta)
    standalone_connection = connect_db(db_path)
    with transaction(standalone_connection) as conn:
        return _adjust_balance_with_connection(conn, user_id, delta)


def _adjust_balance_with_connection(connection: sqlite3.Connection, user_id: int, delta: int) -> int:
    row = connection.execute("SELECT coins FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise ValueError("User not found.")
    new_balance = int(row["coins"]) + delta
    if new_balance < 0:
        raise ValueError("Insufficient coins.")
    connection.execute("UPDATE users SET coins = ? WHERE id = ?", (new_balance, user_id))
    return new_balance
