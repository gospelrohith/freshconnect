from __future__ import annotations

import re
from typing import Optional, Tuple


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_username(username: str) -> Optional[str]:
    if not username.strip():
        return "Username is required."
    if len(username.strip()) < 3:
        return "Username must be at least 3 characters."
    return None


def validate_email(email: str) -> Optional[str]:
    if not email.strip():
        return "Email is required."
    if not EMAIL_PATTERN.match(email.strip()):
        return "Enter a valid email address."
    return None


def validate_password(password: str) -> Optional[str]:
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if password.lower() == password or password.upper() == password:
        return "Password must include both upper and lower case letters."
    if not any(char.isdigit() for char in password):
        return "Password must include at least one number."
    return None


def password_strength(password: str) -> Tuple[int, str]:
    score = 0
    if len(password) >= 8:
        score += 1
    if any(char.isupper() for char in password):
        score += 1
    if any(char.islower() for char in password):
        score += 1
    if any(char.isdigit() for char in password):
        score += 1
    if any(not char.isalnum() for char in password):
        score += 1
    labels = {0: "Very weak", 1: "Weak", 2: "Okay", 3: "Good", 4: "Strong", 5: "Excellent"}
    return score, labels.get(score, "Weak")


def validate_required(label: str, value: str) -> Optional[str]:
    if not value or not value.strip():
        return f"{label} is required."
    return None


def validate_confirm_password(password: str, confirm_password: str) -> Optional[str]:
    if password != confirm_password:
        return "Passwords do not match."
    return None


def validate_terms(accepted: bool) -> Optional[str]:
    if not accepted:
        return "Accept the terms to continue."
    return None


def validate_otp(otp: str) -> Optional[str]:
    if otp.strip() != "123456":
        return "Use OTP `123456` for the current simulation."
    return None
