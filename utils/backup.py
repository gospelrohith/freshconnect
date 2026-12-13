from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional

from utils.config import AppConfig
from utils.db import backup_database


def create_backup(config: AppConfig) -> Path:
    return backup_database(config)


def list_backups(config: AppConfig) -> List[Path]:
    return sorted(config.backup_path.glob("*.db"), reverse=True)


def get_latest_backup(config: AppConfig) -> Optional[Path]:
    backups = list_backups(config)
    return backups[0] if backups else None


def backup_is_due(config: AppConfig) -> bool:
    latest = get_latest_backup(config)
    if latest is None:
        return config.db_path.exists()
    age_seconds = (datetime.now().timestamp() - latest.stat().st_mtime)
    return age_seconds >= config.backup_interval_seconds
