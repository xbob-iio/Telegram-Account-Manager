from __future__ import annotations

import csv
import json
import sqlite3
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterable

from ..models import (
    AccountStatus,
    ActivitySettings,
    ApiCredential,
    AppLog,
    LogLevel,
    ProxyConfig,
    ProxyStatus,
    TelegramAccount,
    now_iso,
)


class DatabaseManager:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA foreign_keys=ON")

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def ensure_schema(self) -> None:
        schema = """
        CREATE TABLE IF NOT EXISTS api_credentials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            api_id INTEGER NOT NULL,
            api_hash TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS proxies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            host TEXT NOT NULL,
            port INTEGER NOT NULL,
            username TEXT,
            password TEXT,
            secret TEXT,
            label TEXT,
            status TEXT NOT NULL DEFAULT 'unknown',
            last_checked_at TEXT,
            latency_ms INTEGER,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_path TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL,
            username TEXT,
            telegram_id INTEGER,
            phone TEXT,
            last_active_at TEXT,
            status TEXT NOT NULL DEFAULT 'unknown',
            proxy_id INTEGER REFERENCES proxies(id) ON DELETE SET NULL,
            api_id INTEGER REFERENCES api_credentials(id) ON DELETE SET NULL,
            notes TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            level TEXT NOT NULL,
            source TEXT NOT NULL,
            account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
            message TEXT NOT NULL,
            details TEXT
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS statistics (
            key TEXT PRIMARY KEY,
            value INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_accounts_status ON accounts(status);
        CREATE INDEX IF NOT EXISTS idx_logs_level_created ON logs(level, created_at);
        CREATE INDEX IF NOT EXISTS idx_proxies_status ON proxies(status);
        """
        with self._lock:
            self._connection.executescript(schema)
            self._connection.commit()

    def execute(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            cursor = self._connection.execute(sql, tuple(params))
            self._connection.commit()
            return cursor

    def executemany(self, sql: str, params: Iterable[Iterable[Any]]) -> None:
        with self._lock:
            self._connection.executemany(sql, params)
            self._connection.commit()

    def fetch_one(self, sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
        with self._lock:
            row = self._connection.execute(sql, tuple(params)).fetchone()
            return dict(row) if row else None

    def fetch_all(self, sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(sql, tuple(params)).fetchall()
            return [dict(row) for row in rows]


class Repository:
    def __init__(self, database: DatabaseManager) -> None:
        self.db = database

    def add_log(
        self,
        level: LogLevel,
        source: str,
        message: str,
        account_id: int | None = None,
        details: str | None = None,
    ) -> int:
        cursor = self.db.execute(
            """
            INSERT INTO logs(created_at, level, source, account_id, message, details)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (now_iso(), level.value, source, account_id, message, details),
        )
        return int(cursor.lastrowid)

    def list_logs(
        self,
        level: LogLevel | None = None,
        search: str = "",
        limit: int = 500,
    ) -> list[AppLog]:
        params: list[Any] = []
        where: list[str] = []
        if level:
            where.append("level = ?")
            params.append(level.value)
        if search:
            where.append("(message LIKE ? OR source LIKE ? OR details LIKE ?)")
            needle = f"%{search}%"
            params.extend([needle, needle, needle])
        where_sql = f"WHERE {' AND '.join(where)}" if where else ""
        rows = self.db.fetch_all(
            f"""
            SELECT id, created_at, level, source, account_id, message, details
            FROM logs
            {where_sql}
            ORDER BY id DESC
            LIMIT ?
            """,
            (*params, limit),
        )
        return [AppLog.from_row(row) for row in rows]

    def export_logs_txt(self, path: Path, logs: list[AppLog]) -> None:
        with path.open("w", encoding="utf-8") as file:
            for item in reversed(logs):
                details = f" | {item.details}" if item.details else ""
                file.write(f"[{item.created_at}] {item.level.value} {item.source}: {item.message}{details}\n")

    def export_logs_csv(self, path: Path, logs: list[AppLog]) -> None:
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["created_at", "level", "source", "account_id", "message", "details"])
            for item in reversed(logs):
                writer.writerow([item.created_at, item.level.value, item.source, item.account_id, item.message, item.details])

    def add_api(self, credential: ApiCredential) -> int:
        created = now_iso()
        cursor = self.db.execute(
            """
            INSERT INTO api_credentials(name, api_id, api_hash, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (credential.name, credential.api_id, credential.api_hash, int(credential.is_active), created, created),
        )
        self.add_log(LogLevel.INFO, "api", f"API added: {credential.name}")
        return int(cursor.lastrowid)

    def update_api(self, credential: ApiCredential) -> None:
        if credential.id is None:
            raise ValueError("Cannot update API without id")
        self.db.execute(
            """
            UPDATE api_credentials
            SET name = ?, api_id = ?, api_hash = ?, is_active = ?, updated_at = ?
            WHERE id = ?
            """,
            (credential.name, credential.api_id, credential.api_hash, int(credential.is_active), now_iso(), credential.id),
        )
        self.add_log(LogLevel.INFO, "api", f"API updated: {credential.name}")

    def delete_api(self, api_id: int) -> None:
        self.db.execute("DELETE FROM api_credentials WHERE id = ?", (api_id,))
        self.add_log(LogLevel.WARNING, "api", f"API deleted: #{api_id}")

    def list_api(self, active_only: bool = False) -> list[ApiCredential]:
        where = "WHERE is_active = 1" if active_only else ""
        rows = self.db.fetch_all(
            f"""
            SELECT id, name, api_id, api_hash, is_active, created_at, updated_at
            FROM api_credentials
            {where}
            ORDER BY id DESC
            """
        )
        return [ApiCredential.from_row(row) for row in rows]

    def get_api(self, api_row_id: int) -> ApiCredential | None:
        row = self.db.fetch_one(
            """
            SELECT id, name, api_id, api_hash, is_active, created_at, updated_at
            FROM api_credentials
            WHERE id = ?
            """,
            (api_row_id,),
        )
        return ApiCredential.from_row(row) if row else None

    def add_proxy(self, proxy: ProxyConfig) -> int:
        cursor = self.db.execute(
            """
            INSERT INTO proxies(type, host, port, username, password, secret, label, status, last_checked_at, latency_ms, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                proxy.proxy_type.value,
                proxy.host,
                proxy.port,
                proxy.username,
                proxy.password,
                proxy.secret,
                proxy.label,
                proxy.status.value,
                proxy.last_checked_at,
                proxy.latency_ms,
                now_iso(),
            ),
        )
        self.add_log(LogLevel.INFO, "proxy", f"Proxy added: {proxy.display_name}")
        return int(cursor.lastrowid)

    def add_proxies(self, proxies: list[ProxyConfig]) -> int:
        inserted = 0
        for proxy in proxies:
            self.add_proxy(proxy)
            inserted += 1
        return inserted

    def delete_proxy(self, proxy_id: int) -> None:
        self.db.execute("DELETE FROM proxies WHERE id = ?", (proxy_id,))
        self.add_log(LogLevel.WARNING, "proxy", f"Proxy deleted: #{proxy_id}")

    def list_proxies(self) -> list[ProxyConfig]:
        rows = self.db.fetch_all(
            """
            SELECT id, type, host, port, username, password, secret, label, status, last_checked_at, latency_ms, created_at
            FROM proxies
            ORDER BY id DESC
            """
        )
        return [ProxyConfig.from_row(row) for row in rows]

    def get_proxy(self, proxy_id: int) -> ProxyConfig | None:
        row = self.db.fetch_one(
            """
            SELECT id, type, host, port, username, password, secret, label, status, last_checked_at, latency_ms, created_at
            FROM proxies
            WHERE id = ?
            """,
            (proxy_id,),
        )
        return ProxyConfig.from_row(row) if row else None

    def update_proxy_status(self, proxy_id: int, status: ProxyStatus, latency_ms: int | None, details: str = "") -> None:
        self.db.execute(
            """
            UPDATE proxies
            SET status = ?, latency_ms = ?, last_checked_at = ?
            WHERE id = ?
            """,
            (status.value, latency_ms, now_iso(), proxy_id),
        )
        level = LogLevel.INFO if status == ProxyStatus.ONLINE else LogLevel.WARNING
        self.add_log(level, "proxy", f"Proxy #{proxy_id} status: {status.value}", details=details or None)

    def upsert_account(self, account: TelegramAccount) -> int:
        existing = self.db.fetch_one("SELECT id FROM accounts WHERE session_path = ?", (account.session_path,))
        timestamp = now_iso()
        if existing:
            account_id = int(existing["id"])
            self.db.execute(
                """
                UPDATE accounts
                SET display_name = ?, username = ?, telegram_id = ?, phone = ?, last_active_at = ?,
                    status = ?, proxy_id = ?, api_id = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    account.display_name,
                    account.username,
                    account.telegram_id,
                    account.phone,
                    account.last_active_at,
                    account.status.value,
                    account.proxy_id,
                    account.api_id,
                    account.notes,
                    timestamp,
                    account_id,
                ),
            )
            return account_id

        cursor = self.db.execute(
            """
            INSERT INTO accounts(session_path, display_name, username, telegram_id, phone, last_active_at, status, proxy_id, api_id, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                account.session_path,
                account.display_name,
                account.username,
                account.telegram_id,
                account.phone,
                account.last_active_at,
                account.status.value,
                account.proxy_id,
                account.api_id,
                account.notes,
                timestamp,
                timestamp,
            ),
        )
        account_id = int(cursor.lastrowid)
        self.add_log(LogLevel.INFO, "account", f"Account imported: {account.display_name}", account_id=account_id)
        return account_id

    def list_accounts(self) -> list[TelegramAccount]:
        rows = self.db.fetch_all(
            """
            SELECT
                accounts.id, accounts.session_path, accounts.display_name, accounts.username,
                accounts.telegram_id, accounts.phone, accounts.last_active_at, accounts.status,
                accounts.proxy_id, accounts.api_id, accounts.notes, accounts.created_at,
                accounts.updated_at,
                COALESCE(proxies.label, proxies.host || ':' || proxies.port) AS proxy_label,
                api_credentials.name AS api_label
            FROM accounts
            LEFT JOIN proxies ON proxies.id = accounts.proxy_id
            LEFT JOIN api_credentials ON api_credentials.id = accounts.api_id
            ORDER BY accounts.id DESC
            """
        )
        return [TelegramAccount.from_row(row) for row in rows]

    def get_account(self, account_id: int) -> TelegramAccount | None:
        rows = [item for item in self.list_accounts() if item.id == account_id]
        return rows[0] if rows else None

    def delete_account(self, account_id: int) -> None:
        self.db.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        self.add_log(LogLevel.WARNING, "account", f"Account deleted: #{account_id}")

    def update_account_status(self, account_id: int, status: AccountStatus, details: str = "") -> None:
        self.db.execute(
            "UPDATE accounts SET status = ?, updated_at = ? WHERE id = ?",
            (status.value, now_iso(), account_id),
        )
        level = LogLevel.INFO if status in {AccountStatus.VALID, AccountStatus.ONLINE} else LogLevel.WARNING
        self.add_log(level, "account", f"Account #{account_id} status: {status.value}", account_id=account_id, details=details or None)

    def update_account_identity(
        self,
        account_id: int,
        display_name: str,
        username: str | None,
        telegram_id: int | None,
        phone: str | None,
        status: AccountStatus,
    ) -> None:
        self.db.execute(
            """
            UPDATE accounts
            SET display_name = ?, username = ?, telegram_id = ?, phone = ?, last_active_at = ?,
                status = ?, updated_at = ?
            WHERE id = ?
            """,
            (display_name, username, telegram_id, phone, now_iso(), status.value, now_iso(), account_id),
        )
        self.add_log(LogLevel.INFO, "account", f"Account verified: {display_name}", account_id=account_id)

    def assign_proxy(self, account_id: int, proxy_id: int | None) -> None:
        self.db.execute("UPDATE accounts SET proxy_id = ?, updated_at = ? WHERE id = ?", (proxy_id, now_iso(), account_id))

    def assign_api(self, account_id: int, api_id: int | None) -> None:
        self.db.execute("UPDATE accounts SET api_id = ?, updated_at = ? WHERE id = ?", (api_id, now_iso(), account_id))

    def distribute_proxies(self) -> int:
        accounts = self.list_accounts()
        proxies = self.list_proxies()
        if not accounts or not proxies:
            return 0
        for index, account in enumerate(accounts):
            if account.id is not None:
                self.assign_proxy(account.id, proxies[index % len(proxies)].id)
        self.add_log(LogLevel.INFO, "proxy", f"Auto-assigned proxies to {len(accounts)} accounts")
        return len(accounts)

    def distribute_api(self) -> int:
        accounts = self.list_accounts()
        api_items = self.list_api(active_only=True)
        if not accounts or not api_items:
            return 0
        for index, account in enumerate(accounts):
            if account.id is not None:
                self.assign_api(account.id, api_items[index % len(api_items)].id)
        self.add_log(LogLevel.INFO, "api", f"Auto-assigned API credentials to {len(accounts)} accounts")
        return len(accounts)

    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self.db.fetch_one("SELECT value FROM settings WHERE key = ?", (key,))
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return row["value"]

    def set_setting(self, key: str, value: Any) -> None:
        encoded = json.dumps(value, ensure_ascii=False)
        self.db.execute(
            """
            INSERT INTO settings(key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (key, encoded, now_iso()),
        )

    def load_activity_settings(self) -> ActivitySettings:
        value = self.get_setting("activity", {})
        return ActivitySettings.from_dict(value if isinstance(value, dict) else {})

    def save_activity_settings(self, settings: ActivitySettings) -> None:
        self.set_setting("activity", settings.to_dict())
        self.add_log(LogLevel.INFO, "settings", "Activity settings saved")

    def increment_stat(self, key: str, amount: int = 1) -> None:
        self.db.execute(
            """
            INSERT INTO statistics(key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = value + excluded.value, updated_at = excluded.updated_at
            """,
            (key, amount, now_iso()),
        )

    def dashboard_stats(self) -> dict[str, int]:
        rows = self.db.fetch_all("SELECT status, COUNT(*) AS count FROM accounts GROUP BY status")
        by_status = {row["status"]: int(row["count"]) for row in rows}
        errors = by_status.get(AccountStatus.ERROR.value, 0) + by_status.get(AccountStatus.INVALID.value, 0)
        proxy_rows = self.db.fetch_all("SELECT status, COUNT(*) AS count FROM proxies GROUP BY status")
        proxy_status = {row["status"]: int(row["count"]) for row in proxy_rows}
        operations = self.db.fetch_one("SELECT value FROM statistics WHERE key = 'operations_completed'")
        return {
            "accounts_total": sum(by_status.values()),
            "accounts_online": by_status.get(AccountStatus.ONLINE.value, 0) + by_status.get(AccountStatus.VALID.value, 0),
            "errors": errors,
            "operations_completed": int(operations["value"]) if operations else 0,
            "proxies_total": sum(proxy_status.values()),
            "proxies_online": proxy_status.get(ProxyStatus.ONLINE.value, 0),
        }

    def export_configuration(self, path: Path) -> None:
        payload = {
            "api": [asdict(item) for item in self.list_api()],
            "proxies": [asdict(item) | {"proxy_type": item.proxy_type.value, "status": item.status.value} for item in self.list_proxies()],
            "activity": self.load_activity_settings().to_dict(),
            "theme": self.get_setting("theme", "dark"),
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self.add_log(LogLevel.INFO, "settings", f"Configuration exported: {path}")

    def import_configuration(self, path: Path) -> tuple[int, int]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        api_count = 0
        proxy_count = 0
        for item in payload.get("api", []):
            self.add_api(
                ApiCredential(
                    id=None,
                    name=item.get("name", "Imported API"),
                    api_id=int(item["api_id"]),
                    api_hash=item["api_hash"],
                    is_active=bool(item.get("is_active", True)),
                )
            )
            api_count += 1
        from ..models import ProxyType

        for item in payload.get("proxies", []):
            self.add_proxy(
                ProxyConfig(
                    id=None,
                    proxy_type=ProxyType(item.get("proxy_type") or item.get("type")),
                    host=item["host"],
                    port=int(item["port"]),
                    username=item.get("username"),
                    password=item.get("password"),
                    secret=item.get("secret"),
                    label=item.get("label", ""),
                )
            )
            proxy_count += 1
        if "activity" in payload:
            self.save_activity_settings(ActivitySettings.from_dict(payload["activity"]))
        if "theme" in payload:
            self.set_setting("theme", payload["theme"])
        self.add_log(LogLevel.INFO, "settings", f"Configuration imported: {path}")
        return api_count, proxy_count
