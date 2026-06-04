from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from typing import Any

from telethon import TelegramClient

from ..config import AppPaths
from ..models import AccountStatus, LogLevel, ProxyConfig, ProxyType, TelegramAccount
from ..storage.database import Repository


class AccountService:
    def __init__(self, paths: AppPaths, repository: Repository) -> None:
        self.paths = paths
        self.repository = repository

    def import_session_file(self, source: Path) -> int:
        if source.suffix.lower() != ".session":
            raise ValueError("Only Telethon .session files are supported")
        destination = self._copy_session(source)
        account = TelegramAccount(
            id=None,
            session_path=str(destination),
            display_name=destination.stem,
            status=AccountStatus.UNKNOWN,
        )
        return self.repository.upsert_account(account)

    def import_session_folder(self, folder: Path) -> int:
        imported = 0
        for file in folder.rglob("*.session"):
            self.import_session_file(file)
            imported += 1
        self.repository.add_log(LogLevel.INFO, "account", f"Imported {imported} sessions from {folder}")
        return imported

    async def check_account(self, account_id: int) -> bool:
        account = self.repository.get_account(account_id)
        if not account:
            return False
        self.repository.update_account_status(account_id, AccountStatus.CHECKING)

        api = self.repository.get_api(account.api_id) if account.api_id else None
        if api is None:
            active_api = self.repository.list_api(active_only=True)
            api = active_api[0] if active_api else None
        if api is None:
            self.repository.update_account_status(account_id, AccountStatus.ERROR, "No active API credentials configured")
            return False

        proxy = self.repository.get_proxy(account.proxy_id) if account.proxy_id else None
        client: TelegramClient | None = None
        try:
            kwargs = self._client_kwargs(proxy)
            client = TelegramClient(self._telethon_session_name(account.session_path), api.api_id, api.api_hash, **kwargs)
            await client.connect()
            authorized = await client.is_user_authorized()
            if not authorized:
                self.repository.update_account_status(account_id, AccountStatus.INVALID, "Session is not authorized")
                return False
            me = await client.get_me()
            display_name = " ".join(part for part in [getattr(me, "first_name", None), getattr(me, "last_name", None)] if part)
            display_name = display_name or getattr(me, "username", None) or getattr(me, "phone", None) or account.display_name
            self.repository.update_account_identity(
                account_id=account_id,
                display_name=display_name,
                username=getattr(me, "username", None),
                telegram_id=getattr(me, "id", None),
                phone=getattr(me, "phone", None),
                status=AccountStatus.VALID,
            )
            self.repository.increment_stat("operations_completed")
            return True
        except Exception as exc:
            self.repository.update_account_status(account_id, AccountStatus.ERROR, str(exc))
            return False
        finally:
            if client is not None:
                await client.disconnect()
            await asyncio.sleep(0)

    async def check_many(self, account_ids: list[int]) -> dict[int, bool]:
        results: dict[int, bool] = {}
        for account_id in account_ids:
            results[account_id] = await self.check_account(account_id)
            await asyncio.sleep(0.2)
        return results

    async def fetch_dialogs(self, account_id: int, limit: int = 100) -> list[dict[str, Any]]:
        account = self.repository.get_account(account_id)
        if not account:
            return []
        api = self.repository.get_api(account.api_id) if account.api_id else None
        if api is None:
            active_api = self.repository.list_api(active_only=True)
            api = active_api[0] if active_api else None
        if api is None:
            raise RuntimeError("No active API credentials configured")

        proxy = self.repository.get_proxy(account.proxy_id) if account.proxy_id else None
        client = TelegramClient(self._telethon_session_name(account.session_path), api.api_id, api.api_hash, **self._client_kwargs(proxy))
        dialogs: list[dict[str, Any]] = []
        try:
            await client.connect()
            if not await client.is_user_authorized():
                raise RuntimeError("Session is not authorized")
            async for dialog in client.iter_dialogs(limit=limit):
                entity = dialog.entity
                dialogs.append(
                    {
                        "name": dialog.name,
                        "id": getattr(entity, "id", None),
                        "is_channel": bool(getattr(entity, "broadcast", False)),
                        "is_group": bool(getattr(entity, "megagroup", False) or getattr(entity, "gigagroup", False)),
                        "unread_count": dialog.unread_count,
                    }
                )
            self.repository.increment_stat("operations_completed")
            self.repository.add_log(LogLevel.INFO, "account", f"Fetched {len(dialogs)} dialogs", account_id=account_id)
            return dialogs
        finally:
            await client.disconnect()

    def _copy_session(self, source: Path) -> Path:
        self.paths.sessions_dir.mkdir(parents=True, exist_ok=True)
        destination = self.paths.sessions_dir / source.name
        if source.resolve() == destination.resolve():
            return destination
        if destination.exists():
            destination = self.paths.sessions_dir / f"{source.stem}_{source.stat().st_mtime_ns}.session"
        shutil.copy2(source, destination)
        return destination

    @staticmethod
    def _telethon_session_name(session_path: str) -> str:
        path = Path(session_path)
        return str(path.with_suffix("")) if path.suffix.lower() == ".session" else str(path)

    @staticmethod
    def _client_kwargs(proxy: ProxyConfig | None) -> dict[str, Any]:
        if proxy is None:
            return {}
        if proxy.proxy_type == ProxyType.MTPROXY:
            try:
                from telethon.network.connection.tcpmtproxy import ConnectionTcpMTProxyRandomizedIntermediate
            except Exception:
                return {}
            return {
                "connection": ConnectionTcpMTProxyRandomizedIntermediate,
                "proxy": (proxy.host, proxy.port, proxy.secret or ""),
            }

        try:
            import socks
        except Exception:
            return {}
        proxy_type = socks.SOCKS5 if proxy.proxy_type == ProxyType.SOCKS5 else socks.HTTP
        return {
            "proxy": (
                proxy_type,
                proxy.host,
                proxy.port,
                True,
                proxy.username,
                proxy.password,
            )
        }
