from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


APP_NAME = "Telegram Account Manager"
APP_VERSION = "0.1.0"


@dataclass(frozen=True)
class AppPaths:
    base_dir: Path
    database_path: Path
    sessions_dir: Path
    exports_dir: Path

    @classmethod
    def default(cls) -> "AppPaths":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        base_dir = Path(os.environ.get("TG_ACCOUNT_MANAGER_HOME", base / "TelegramAccountManager"))
        return cls(
            base_dir=base_dir,
            database_path=base_dir / "manager.sqlite3",
            sessions_dir=base_dir / "sessions",
            exports_dir=base_dir / "exports",
        )

    def ensure(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
