from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AccountStatus(StrEnum):
    UNKNOWN = "unknown"
    CHECKING = "checking"
    VALID = "valid"
    INVALID = "invalid"
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"


class ProxyType(StrEnum):
    SOCKS5 = "SOCKS5"
    HTTP = "HTTP"
    MTPROXY = "MTProxy"


class ProxyStatus(StrEnum):
    UNKNOWN = "unknown"
    CHECKING = "checking"
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass(slots=True)
class ApiCredential:
    id: int | None
    name: str
    api_id: int
    api_hash: str
    is_active: bool = True
    created_at: str = ""
    updated_at: str = ""

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "ApiCredential":
        return cls(
            id=row["id"],
            name=row["name"],
            api_id=row["api_id"],
            api_hash=row["api_hash"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


@dataclass(slots=True)
class ProxyConfig:
    id: int | None
    proxy_type: ProxyType
    host: str
    port: int
    username: str | None = None
    password: str | None = None
    secret: str | None = None
    label: str = ""
    status: ProxyStatus = ProxyStatus.UNKNOWN
    last_checked_at: str | None = None
    latency_ms: int | None = None
    created_at: str = ""

    @property
    def display_name(self) -> str:
        auth = f"{self.username}@" if self.username else ""
        return self.label or f"{self.proxy_type.value} {auth}{self.host}:{self.port}"

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "ProxyConfig":
        return cls(
            id=row["id"],
            proxy_type=ProxyType(row["type"]),
            host=row["host"],
            port=row["port"],
            username=row["username"],
            password=row["password"],
            secret=row["secret"],
            label=row["label"] or "",
            status=ProxyStatus(row["status"]),
            last_checked_at=row["last_checked_at"],
            latency_ms=row["latency_ms"],
            created_at=row["created_at"],
        )


@dataclass(slots=True)
class TelegramAccount:
    id: int | None
    session_path: str
    display_name: str
    username: str | None = None
    telegram_id: int | None = None
    phone: str | None = None
    last_active_at: str | None = None
    status: AccountStatus = AccountStatus.UNKNOWN
    proxy_id: int | None = None
    api_id: int | None = None
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""
    proxy_label: str | None = None
    api_label: str | None = None

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "TelegramAccount":
        return cls(
            id=row["id"],
            session_path=row["session_path"],
            display_name=row["display_name"],
            username=row["username"],
            telegram_id=row["telegram_id"],
            phone=row["phone"],
            last_active_at=row["last_active_at"],
            status=AccountStatus(row["status"]),
            proxy_id=row["proxy_id"],
            api_id=row["api_id"],
            notes=row["notes"] or "",
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            proxy_label=row.get("proxy_label"),
            api_label=row.get("api_label"),
        )


@dataclass(slots=True)
class AppLog:
    id: int | None
    created_at: str
    level: LogLevel
    source: str
    message: str
    account_id: int | None = None
    details: str | None = None

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "AppLog":
        return cls(
            id=row["id"],
            created_at=row["created_at"],
            level=LogLevel(row["level"]),
            source=row["source"],
            message=row["message"],
            account_id=row["account_id"],
            details=row["details"],
        )


@dataclass(slots=True)
class ActivitySettings:
    min_interval_seconds: int = 60
    max_interval_seconds: int = 180
    random_delays: bool = True
    night_pause_enabled: bool = False
    night_pause_start: str = "23:00"
    night_pause_end: str = "08:00"
    break_between_accounts_seconds: int = 30
    chat_check_interval_seconds: int = 300
    max_operations_per_cycle: int = 20
    max_accounts_per_cycle: int = 10

    def to_dict(self) -> dict[str, Any]:
        return {
            "min_interval_seconds": self.min_interval_seconds,
            "max_interval_seconds": self.max_interval_seconds,
            "random_delays": self.random_delays,
            "night_pause_enabled": self.night_pause_enabled,
            "night_pause_start": self.night_pause_start,
            "night_pause_end": self.night_pause_end,
            "break_between_accounts_seconds": self.break_between_accounts_seconds,
            "chat_check_interval_seconds": self.chat_check_interval_seconds,
            "max_operations_per_cycle": self.max_operations_per_cycle,
            "max_accounts_per_cycle": self.max_accounts_per_cycle,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ActivitySettings":
        defaults = cls().to_dict()
        defaults.update(data)
        return cls(**defaults)
