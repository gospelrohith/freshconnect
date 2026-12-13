from __future__ import annotations

import hashlib
from typing import Dict, List, Optional, Union

from utils.db import connect_db, transaction

try:
    import bcrypt  # type: ignore
except ImportError:  # pragma: no cover
    bcrypt = None


UserPayload = Dict[str, Union[int, str, List[str], None]]


def hash_password(password: str) -> str:
    if bcrypt is not None:
        return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    return "sha256$" + hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(password: str, hashed_password: str) -> bool:
    if hashed_password.startswith("sha256$"):
        return hashed_password == "sha256$" + hashlib.sha256(password.encode("utf-8")).hexdigest()
    if bcrypt is None:
        return False
    return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))


def _parse_csv(value: str) -> List[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _serialize_csv(values: List[str]) -> str:
    return ", ".join(sorted({value.strip() for value in values if value.strip()}))


def _build_user_payload(row) -> UserPayload:
    if row is None:
        return {}
    return {
        "id": row["id"],
        "username": row["username"],
        "email": row["email"],
        "coins": row["coins"],
        "diet": row["diet"] or "Flexible",
        "allergies": _parse_csv(row["allergies"] or ""),
        "preferences": _parse_csv(row["preferences"] or ""),
        "dislikes": _parse_csv(row["dislikes"] or ""),
        "profile_image_path": row["profile_image_path"] or "",
        "location": row["location"] or "",
    }


def register_user(
    db_path,
    username: str,
    email: str,
    password: str,
    diet: str = "Flexible",
    allergies: Optional[List[str]] = None,
    preferences: Optional[List[str]] = None,
    dislikes: Optional[List[str]] = None,
    profile_image_path: str = "",
    location: str = "",
) -> None:
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        cursor = conn.execute(
            "INSERT INTO users(username, email, password_hash, coins) VALUES(?, ?, ?, ?)",
            (username, email.lower(), hash_password(password), 50),
        )
        conn.execute(
            """
            INSERT INTO profiles(user_id, diet, allergies, preferences, dislikes, profile_image_path, location)
            VALUES(?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cursor.lastrowid,
                diet,
                _serialize_csv(allergies or []),
                _serialize_csv(preferences or []),
                _serialize_csv(dislikes or []),
                profile_image_path,
                location,
            ),
        )


def login_user(db_path, email: str, password: str) -> Optional[UserPayload]:
    connection = connect_db(db_path)
    try:
        row = connection.execute(
            """
            SELECT users.id, users.username, users.email, users.password_hash, users.coins,
                   profiles.diet, profiles.allergies, profiles.preferences, profiles.dislikes,
                   profiles.profile_image_path, profiles.location
            FROM users
            LEFT JOIN profiles ON profiles.user_id = users.id
            WHERE users.email = ?
            """,
            (email.lower(),),
        ).fetchone()
    finally:
        connection.close()
    if row is None or not verify_password(password, row["password_hash"]):
        return None
    return _build_user_payload(row)


def get_user_by_id(db_path, user_id: int) -> Optional[UserPayload]:
    connection = connect_db(db_path)
    try:
        row = connection.execute(
            """
            SELECT users.id, users.username, users.email, users.coins,
                   profiles.diet, profiles.allergies, profiles.preferences, profiles.dislikes,
                   profiles.profile_image_path, profiles.location
            FROM users
            LEFT JOIN profiles ON profiles.user_id = users.id
            WHERE users.id = ?
            """,
            (user_id,),
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        return None
    return _build_user_payload(row)


def list_other_users(db_path, user_id: int) -> List[UserPayload]:
    connection = connect_db(db_path)
    try:
        rows = connection.execute(
            """
            SELECT users.id, users.username, users.email, users.coins,
                   profiles.diet, profiles.allergies, profiles.preferences, profiles.dislikes,
                   profiles.profile_image_path, profiles.location
            FROM users
            LEFT JOIN profiles ON profiles.user_id = users.id
            WHERE users.id != ?
            ORDER BY users.username COLLATE NOCASE
            """,
            (user_id,),
        ).fetchall()
    finally:
        connection.close()
    return [_build_user_payload(row) for row in rows]


def update_profile(
    db_path,
    user_id: int,
    diet: str,
    allergies: List[str],
    preferences: List[str],
    dislikes: List[str],
    location: str,
    profile_image_path: Optional[str] = None,
) -> None:
    connection = connect_db(db_path)
    with transaction(connection) as conn:
        if profile_image_path is None:
            conn.execute(
                """
                UPDATE profiles
                SET diet = ?, allergies = ?, preferences = ?, dislikes = ?, location = ?
                WHERE user_id = ?
                """,
                (
                    diet,
                    _serialize_csv(allergies),
                    _serialize_csv(preferences),
                    _serialize_csv(dislikes),
                    location,
                    user_id,
                ),
            )
        else:
            conn.execute(
                """
                UPDATE profiles
                SET diet = ?, allergies = ?, preferences = ?, dislikes = ?, location = ?, profile_image_path = ?
                WHERE user_id = ?
                """,
                (
                    diet,
                    _serialize_csv(allergies),
                    _serialize_csv(preferences),
                    _serialize_csv(dislikes),
                    location,
                    profile_image_path,
                    user_id,
                ),
            )


def ensure_demo_user(db_path) -> None:
    connection = connect_db(db_path)
    try:
        existing = connection.execute("SELECT id FROM users WHERE email = ?", ("demo@freshconnect.app",)).fetchone()
    finally:
        connection.close()
    if existing is not None:
        return
    register_user(
        db_path=db_path,
        username="demo_farmer",
        email="demo@freshconnect.app",
        password="Fresh@123",
        diet="Vegetarian",
        allergies=["Prawn"],
        preferences=["Local produce", "Healthy meals"],
        dislikes=["Capsicum"],
        location="Coimbatore",
    )
