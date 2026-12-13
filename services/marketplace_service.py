from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from services.coin_service import adjust_balance
from services.notification_service import create_notification
from utils.db import connect_db, transaction


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def create_listing(
    db_path,
    owner_id: int,
    item: str,
    price: float,
    quantity_value: int,
    quantity_unit: str,
    location: str,
    image_path: str = "",
) -> int:
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        cursor = conn.execute(
            """
            INSERT INTO marketplace(
                owner, item, price, quantity, quantity_value, quantity_unit,
                image_path, location, status, timestamp, updated_at
            )
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'active', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                owner_id,
                item,
                price,
                f"{quantity_value} {quantity_unit}",
                quantity_value,
                quantity_unit,
                image_path,
                location,
            ),
        )
        create_notification(db_path, owner_id, f"Listing created for {item}.", connection=conn)
        return int(cursor.lastrowid)


def list_active_listings(db_path) -> List[Dict[str, object]]:
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            """
            SELECT marketplace.id, marketplace.owner, marketplace.item, marketplace.price,
                   marketplace.quantity_value, marketplace.quantity_unit, marketplace.image_path,
                   marketplace.location, marketplace.status, marketplace.updated_at,
                   users.username AS owner_name
            FROM marketplace
            JOIN users ON users.id = marketplace.owner
            WHERE marketplace.status = 'active'
            ORDER BY marketplace.updated_at DESC
            """
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]


def get_listing_by_id(db_path, listing_id: int) -> Optional[Dict[str, object]]:
    connection = connect_db(db_path)
    try:
        row = connection.execute(
            """
            SELECT marketplace.*, users.username AS owner_name
            FROM marketplace
            JOIN users ON users.id = marketplace.owner
            WHERE marketplace.id = ?
            """,
            (listing_id,),
        ).fetchone()
    finally:
        connection.close()
    return dict(row) if row else None


def delete_listing(db_path, listing_id: int, owner_id: int) -> None:
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        row = conn.execute(
            "SELECT item, owner FROM marketplace WHERE id = ?",
            (listing_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Listing not found.")
        if int(row["owner"]) != owner_id:
            raise ValueError("Only the owner can delete this listing.")
        conn.execute(
            "UPDATE marketplace SET status = 'deleted', updated_at = ? WHERE id = ?",
            (_now(), listing_id),
        )
        create_notification(db_path, owner_id, f"Listing deleted for {row['item']}.", connection=conn)


def buy_listing(db_path, listing_id: int, buyer_id: int, quantity_to_buy: int) -> Dict[str, object]:
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        listing = conn.execute(
            "SELECT * FROM marketplace WHERE id = ?",
            (listing_id,),
        ).fetchone()
        if listing is None:
            raise ValueError("Listing not found.")
        if listing["status"] != "active":
            raise ValueError("Listing is no longer active.")
        if int(listing["owner"]) == buyer_id:
            raise ValueError("You cannot buy your own listing.")
        available = int(listing["quantity_value"])
        if quantity_to_buy < 1 or quantity_to_buy > available:
            raise ValueError("Requested quantity is unavailable.")

        adjust_balance(db_path, buyer_id, -10, connection=conn)
        adjust_balance(db_path, int(listing["owner"]), 10, connection=conn)

        remaining = available - quantity_to_buy
        new_status = "closed" if remaining <= 0 else "active"
        conn.execute(
            """
            UPDATE marketplace
            SET quantity_value = ?, quantity = ?, status = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                remaining,
                f"{remaining} {listing['quantity_unit']}",
                new_status,
                _now(),
                listing_id,
            ),
        )
        cursor = conn.execute(
            """
            INSERT INTO trades(userA, userB, itemA, itemB, status, kind, coins_awarded, timestamp, updated_at)
            VALUES(?, ?, ?, ?, 'completed', 'marketplace', 10, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                int(listing["owner"]),
                buyer_id,
                f"{listing['item']} x{quantity_to_buy}",
                "marketplace purchase",
            ),
        )
        create_notification(db_path, buyer_id, f"Purchase completed for {listing['item']}.", connection=conn)
        create_notification(db_path, int(listing["owner"]), f"Your listing {listing['item']} was sold.", connection=conn)
        return {
            "trade_id": int(cursor.lastrowid),
            "remaining_quantity": remaining,
            "status": new_status,
            "item": listing["item"],
            "seller_id": int(listing["owner"]),
        }


def list_user_listings(db_path, user_id: int) -> List[Dict[str, object]]:
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            """
            SELECT id, item, price, quantity_value, quantity_unit, status, location, updated_at
            FROM marketplace
            WHERE owner = ?
            ORDER BY updated_at DESC
            """,
            (user_id,),
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]


def list_user_trade_history(db_path, user_id: int) -> List[Dict[str, object]]:
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            """
            SELECT trades.id, trades.itemA, trades.itemB, trades.status, trades.kind,
                   trades.coins_awarded, trades.updated_at,
                   seller.username AS seller_name, buyer.username AS buyer_name
            FROM trades
            JOIN users AS seller ON seller.id = trades.userA
            JOIN users AS buyer ON buyer.id = trades.userB
            WHERE trades.kind = 'marketplace' AND (trades.userA = ? OR trades.userB = ?)
            ORDER BY trades.updated_at DESC, trades.id DESC
            """,
            (user_id, user_id),
        ).fetchall()
    finally:
        connection.close()
    return [dict(row) for row in rows]
