from __future__ import annotations

import asyncio
import csv
import time
from pathlib import Path

from ..models import LogLevel, ProxyConfig, ProxyStatus, ProxyType
from ..storage.database import Repository


def parse_proxy_line(line: str, proxy_type: ProxyType = ProxyType.SOCKS5) -> ProxyConfig:
    value = line.strip()
    if not value or value.startswith("#"):
        raise ValueError("Empty proxy line")

    for prefix in ("socks5://", "http://", "https://", "mtproxy://"):
        if value.lower().startswith(prefix):
            value = value[len(prefix) :]
            break

    username: str | None = None
    password: str | None = None
    secret: str | None = None

    if "@" in value:
        auth, address = value.rsplit("@", 1)
        username, password = _split_auth(auth)
        host, port = _split_host_port(address)
    else:
        parts = value.split(":")
        if proxy_type == ProxyType.MTPROXY and len(parts) == 3:
            host, port_text, secret = parts
            port = int(port_text)
        elif len(parts) == 2:
            host, port = _split_host_port(value)
        elif len(parts) == 4:
            host, port_text, username, password = parts
            port = int(port_text)
        else:
            raise ValueError(f"Unsupported proxy format: {line}")

    if not host:
        raise ValueError("Proxy host is empty")
    if not 1 <= int(port) <= 65535:
        raise ValueError("Proxy port is out of range")

    return ProxyConfig(
        id=None,
        proxy_type=proxy_type,
        host=host.strip(),
        port=int(port),
        username=username,
        password=password,
        secret=secret,
    )


def _split_auth(auth: str) -> tuple[str | None, str | None]:
    if ":" not in auth:
        return auth or None, None
    username, password = auth.split(":", 1)
    return username or None, password or None


def _split_host_port(address: str) -> tuple[str, int]:
    if ":" not in address:
        raise ValueError(f"Proxy address has no port: {address}")
    host, port = address.rsplit(":", 1)
    return host.strip(), int(port.strip())


class ProxyService:
    def __init__(self, repository: Repository) -> None:
        self.repository = repository

    def import_file(self, path: Path, proxy_type: ProxyType) -> int:
        text = path.read_text(encoding="utf-8-sig")
        proxies = self.parse_text(text, proxy_type, is_csv=path.suffix.lower() == ".csv")
        inserted = self.repository.add_proxies(proxies)
        self.repository.add_log(LogLevel.INFO, "proxy", f"Imported {inserted} proxies from {path.name}")
        return inserted

    def parse_text(self, text: str, proxy_type: ProxyType, is_csv: bool = False) -> list[ProxyConfig]:
        proxies: list[ProxyConfig] = []
        if is_csv:
            for row in csv.reader(text.splitlines()):
                if not row:
                    continue
                cleaned = [cell.strip() for cell in row if cell.strip()]
                if not cleaned or cleaned[0].lower() in {"host", "ip"}:
                    continue
                if len(cleaned) == 1:
                    proxies.append(parse_proxy_line(cleaned[0], proxy_type))
                elif len(cleaned) >= 2:
                    line = ":".join(cleaned[:4])
                    proxies.append(parse_proxy_line(line, proxy_type))
            return proxies

        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            proxies.append(parse_proxy_line(stripped, proxy_type))
        return proxies

    async def check_proxy(self, proxy_id: int, timeout: float = 8.0) -> bool:
        proxy = self.repository.get_proxy(proxy_id)
        if not proxy:
            return False
        self.repository.update_proxy_status(proxy_id, ProxyStatus.CHECKING, None)
        started = time.perf_counter()
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(proxy.host, proxy.port), timeout=timeout)
            writer.close()
            await writer.wait_closed()
            latency_ms = int((time.perf_counter() - started) * 1000)
            self.repository.update_proxy_status(proxy_id, ProxyStatus.ONLINE, latency_ms)
            self.repository.increment_stat("operations_completed")
            return True
        except Exception as exc:  # Network diagnostics should not crash the UI.
            self.repository.update_proxy_status(proxy_id, ProxyStatus.OFFLINE, None, details=str(exc))
            return False

    async def check_many(self, proxy_ids: list[int]) -> dict[int, bool]:
        results: dict[int, bool] = {}
        for proxy_id in proxy_ids:
            results[proxy_id] = await self.check_proxy(proxy_id)
            await asyncio.sleep(0.1)
        return results
