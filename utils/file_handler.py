from __future__ import annotations

import re
import time
import uuid
from pathlib import Path
from typing import Optional

from utils.config import AppConfig


ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg"}
SAFE_NAME_PATTERN = re.compile(r"[^A-Za-z0-9._-]+")


def validate_upload(filename: str, size_bytes: int, config: AppConfig) -> Optional[str]:
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        return "Only PNG and JPG files are allowed."
    if size_bytes > config.max_upload_size_mb * 1024 * 1024:
        return f"File exceeds {config.max_upload_size_mb}MB limit."
    return None


def _safe_stem(filename: str) -> str:
    cleaned = SAFE_NAME_PATTERN.sub("_", Path(filename).stem).strip("._")
    return cleaned or "upload"


def save_temp_upload(filename: str, content: bytes, config: AppConfig) -> Path:
    extension = Path(filename).suffix.lower()
    destination = config.upload_path / f"{_safe_stem(filename)}_{uuid.uuid4().hex[:8]}{extension}"
    destination.write_bytes(content)
    return destination


def save_media_upload(filename: str, content: bytes, config: AppConfig, folder: str) -> Path:
    extension = Path(filename).suffix.lower()
    target_dir = config.media_path / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    destination = target_dir / f"{_safe_stem(filename)}_{uuid.uuid4().hex[:10]}{extension}"
    destination.write_bytes(content)
    return destination


def cleanup_temp_files(config: AppConfig) -> int:
    deleted = 0
    now = time.time()
    for path in config.upload_path.glob("*"):
        if not path.is_file():
            continue
        if now - path.stat().st_mtime > config.temp_file_ttl_seconds:
            path.unlink(missing_ok=True)
            deleted += 1
    return deleted
