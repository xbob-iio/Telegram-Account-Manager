import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tg_account_manager.models import ProxyType
from tg_account_manager.services.proxy_service import ProxyService, parse_proxy_line


class ProxyServiceTests(unittest.TestCase):
    def test_parse_ip_port(self) -> None:
        proxy = parse_proxy_line("127.0.0.1:1080", ProxyType.SOCKS5)
        self.assertEqual(proxy.host, "127.0.0.1")
        self.assertEqual(proxy.port, 1080)
        self.assertIsNone(proxy.username)
        self.assertEqual(proxy.proxy_type, ProxyType.SOCKS5)

    def test_parse_ip_port_user_password(self) -> None:
        proxy = parse_proxy_line("10.0.0.1:8080:user:pass", ProxyType.HTTP)
        self.assertEqual(proxy.host, "10.0.0.1")
        self.assertEqual(proxy.port, 8080)
        self.assertEqual(proxy.username, "user")
        self.assertEqual(proxy.password, "pass")
        self.assertEqual(proxy.proxy_type, ProxyType.HTTP)

    def test_parse_user_password_at_host(self) -> None:
        proxy = parse_proxy_line("user:pass@example.com:9000", ProxyType.SOCKS5)
        self.assertEqual(proxy.host, "example.com")
        self.assertEqual(proxy.port, 9000)
        self.assertEqual(proxy.username, "user")
        self.assertEqual(proxy.password, "pass")

    def test_parse_mtproxy_secret(self) -> None:
        proxy = parse_proxy_line("mt.example.com:443:abcdef", ProxyType.MTPROXY)
        self.assertEqual(proxy.host, "mt.example.com")
        self.assertEqual(proxy.port, 443)
        self.assertEqual(proxy.secret, "abcdef")

    def test_parse_csv_text(self) -> None:
        service = ProxyService(repository=None)  # type: ignore[arg-type]
        proxies = service.parse_text("host,port,user,password\n1.1.1.1,1080,u,p\n", ProxyType.SOCKS5, is_csv=True)
        self.assertEqual(len(proxies), 1)
        self.assertEqual(proxies[0].host, "1.1.1.1")
        self.assertEqual(proxies[0].username, "u")


if __name__ == "__main__":
    unittest.main()
