from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class AppConfig:
    db_path: Path
    log_path: Path
    upload_path: Path
    media_path: Path
    backup_path: Path
    temp_file_ttl_seconds: int
    max_upload_size_mb: int
    db_version: int
    maintenance_interval_seconds: int
    backup_interval_seconds: int


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _load_dotenv(dotenv_path: Path) -> None:
    if not dotenv_path.exists():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


def load_config() -> AppConfig:
    _load_dotenv(BASE_DIR / ".env")
    db_path = Path(os.getenv("DB_PATH", str(BASE_DIR / "data" / "app.db")))
    log_path = Path(os.getenv("LOG_PATH", str(BASE_DIR / "logs" / "app.log")))
    upload_path = Path(os.getenv("UPLOAD_PATH", str(BASE_DIR / "uploads" / "temp")))
    media_path = Path(os.getenv("MEDIA_PATH", str(BASE_DIR / "uploads" / "media")))
    backup_path = Path(os.getenv("BACKUP_PATH", str(BASE_DIR / "data" / "backups")))

    _ensure_parent(db_path)
    _ensure_parent(log_path)
    upload_path.mkdir(parents=True, exist_ok=True)
    media_path.mkdir(parents=True, exist_ok=True)
    backup_path.mkdir(parents=True, exist_ok=True)

    return AppConfig(
        db_path=db_path,
        log_path=log_path,
        upload_path=upload_path,
        media_path=media_path,
        backup_path=backup_path,
        temp_file_ttl_seconds=int(os.getenv("TEMP_FILE_TTL_SECONDS", "900")),
        max_upload_size_mb=int(os.getenv("MAX_UPLOAD_SIZE_MB", "5")),
        db_version=int(os.getenv("DB_VERSION", "2")),
        maintenance_interval_seconds=int(os.getenv("MAINTENANCE_INTERVAL_SECONDS", "300")),
        backup_interval_seconds=int(os.getenv("BACKUP_INTERVAL_SECONDS", "43200")),
    )
