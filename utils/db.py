from __future__ import annotations

import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Generator, Iterable, Optional

from utils.config import AppConfig


LATEST_DB_VERSION = 2

BASE_SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS meta (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        coins INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS profiles (
        user_id INTEGER PRIMARY KEY,
        diet TEXT DEFAULT 'Flexible',
        allergies TEXT DEFAULT '',
        preferences TEXT DEFAULT '',
        dislikes TEXT DEFAULT '',
        profile_image_path TEXT DEFAULT '',
        location TEXT DEFAULT '',
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender INTEGER NOT NULL,
        receiver INTEGER NOT NULL,
        message TEXT NOT NULL,
        timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        seen INTEGER NOT NULL DEFAULT 0,
        context_type TEXT NOT NULL DEFAULT 'direct',
        context_ref INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS marketplace (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner INTEGER NOT NULL,
        item TEXT NOT NULL,
        price REAL NOT NULL,
        quantity TEXT DEFAULT '',
        quantity_value INTEGER NOT NULL DEFAULT 1,
        quantity_unit TEXT NOT NULL DEFAULT 'item',
        image_path TEXT DEFAULT '',
        location TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'active',
        timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        userA INTEGER NOT NULL,
        userB INTEGER NOT NULL,
        itemA TEXT NOT NULL,
        itemB TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        kind TEXT NOT NULL DEFAULT 'exchange',
        coins_awarded INTEGER NOT NULL DEFAULT 0,
        timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user INTEGER NOT NULL,
        text TEXT NOT NULL,
        seen INTEGER NOT NULL DEFAULT 0,
        timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)",
    "CREATE INDEX IF NOT EXISTS idx_messages_users ON messages(sender, receiver, timestamp)",
    "CREATE INDEX IF NOT EXISTS idx_messages_receiver_seen ON messages(receiver, seen, timestamp)",
    "CREATE INDEX IF NOT EXISTS idx_marketplace_owner ON marketplace(owner, status, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_marketplace_status ON marketplace(status, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_trades_users ON trades(userA, userB, status, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_notifications_user_seen ON notifications(user, seen, timestamp)",
]

MIGRATION_COLUMNS = {
    "profiles": [
        ("dislikes", "TEXT DEFAULT ''"),
        ("profile_image_path", "TEXT DEFAULT ''"),
        ("location", "TEXT DEFAULT ''"),
    ],
    "messages": [
        ("seen", "INTEGER NOT NULL DEFAULT 0"),
        ("context_type", "TEXT NOT NULL DEFAULT 'direct'"),
        ("context_ref", "INTEGER"),
    ],
    "marketplace": [
        ("image_path", "TEXT DEFAULT ''"),
        ("location", "TEXT DEFAULT ''"),
        ("status", "TEXT NOT NULL DEFAULT 'active'"),
        ("quantity_value", "INTEGER NOT NULL DEFAULT 1"),
        ("quantity_unit", "TEXT NOT NULL DEFAULT 'item'"),
        ("updated_at", "TEXT DEFAULT ''"),
    ],
    "trades": [
        ("kind", "TEXT NOT NULL DEFAULT 'exchange'"),
        ("coins_awarded", "INTEGER NOT NULL DEFAULT 0"),
        ("updated_at", "TEXT DEFAULT ''"),
    ],
}


def connect_db(db_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(db_path), check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL;")
    connection.execute("PRAGMA busy_timeout=5000;")
    connection.execute("PRAGMA foreign_keys=ON;")
    return connection


def _table_exists(connection: sqlite3.Connection, table_name: str) -> bool:
    row = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _column_exists(connection: sqlite3.Connection, table_name: str, column_name: str) -> bool:
    if not _table_exists(connection, table_name):
        return False
    rows = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    return any(row["name"] == column_name for row in rows)


def _get_db_version(connection: sqlite3.Connection) -> int:
    if not _table_exists(connection, "meta"):
        return 0
    row = connection.execute("SELECT value FROM meta WHERE key = 'db_version'").fetchone()
    if row is None:
        return 0
    try:
        return int(row["value"])
    except (TypeError, ValueError):
        return 0


def _create_base_schema(connection: sqlite3.Connection) -> None:
    for statement in BASE_SCHEMA_STATEMENTS:
        connection.execute(statement)


def _migrate_to_v2(connection: sqlite3.Connection) -> None:
    for table_name, columns in MIGRATION_COLUMNS.items():
        for column_name, definition in columns:
            if not _column_exists(connection, table_name, column_name):
                connection.execute(
                    f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
                )
    if _column_exists(connection, "marketplace", "updated_at"):
        connection.execute(
            "UPDATE marketplace SET updated_at = COALESCE(NULLIF(updated_at, ''), timestamp, CURRENT_TIMESTAMP)"
        )
    if _column_exists(connection, "trades", "updated_at"):
        connection.execute(
            "UPDATE trades SET updated_at = COALESCE(NULLIF(updated_at, ''), timestamp, CURRENT_TIMESTAMP)"
        )


def init_db(config: AppConfig) -> None:
    should_backup = config.db_path.exists() and config.db_path.stat().st_size > 0
    connection = connect_db(config.db_path)
    try:
        current_version = _get_db_version(connection)
    finally:
        connection.close()

    if should_backup and current_version < min(config.db_version, LATEST_DB_VERSION):
        backup_database(config)

    with transaction(connect_db(config.db_path)) as conn:
        _create_base_schema(conn)
        if current_version < 2:
            _migrate_to_v2(conn)
        conn.execute(
            "INSERT INTO meta(key, value) VALUES('db_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(min(config.db_version, LATEST_DB_VERSION)),),
        )


@contextmanager
def transaction(connection: sqlite3.Connection) -> Generator[sqlite3.Connection, None, None]:
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def backup_database(config: AppConfig) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = config.backup_path / f"app_backup_{timestamp}.db"
    if config.db_path.exists():
        shutil.copy2(config.db_path, destination)
    else:
        destination.write_bytes(b"")
    return destination
