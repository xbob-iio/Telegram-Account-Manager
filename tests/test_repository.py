import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tg_account_manager.models import AccountStatus, ApiCredential, ProxyConfig, ProxyType, TelegramAccount
from tg_account_manager.storage.database import DatabaseManager, Repository


def make_repo(path: Path) -> tuple[DatabaseManager, Repository]:
    database = DatabaseManager(path)
    database.ensure_schema()
    return database, Repository(database)


class RepositoryTests(unittest.TestCase):
    def test_repository_account_api_proxy_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            tmp_path = Path(temp_dir)
            database, repo = make_repo(tmp_path / "manager.sqlite3")
            try:
                api_id = repo.add_api(ApiCredential(id=None, name="Main", api_id=12345, api_hash="hash"))
                proxy_id = repo.add_proxy(ProxyConfig(id=None, proxy_type=ProxyType.SOCKS5, host="127.0.0.1", port=1080))
                account_id = repo.upsert_account(
                    TelegramAccount(
                        id=None,
                        session_path=str(tmp_path / "acc.session"),
                        display_name="acc",
                        status=AccountStatus.UNKNOWN,
                    )
                )

                repo.assign_api(account_id, api_id)
                repo.assign_proxy(account_id, proxy_id)

                account = repo.get_account(account_id)
                self.assertIsNotNone(account)
                assert account is not None
                self.assertEqual(account.api_id, api_id)
                self.assertEqual(account.proxy_id, proxy_id)
                self.assertEqual(repo.dashboard_stats()["accounts_total"], 1)
            finally:
                database.close()

    def test_configuration_export(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            tmp_path = Path(temp_dir)
            database, repo = make_repo(tmp_path / "manager.sqlite3")
            try:
                repo.add_api(ApiCredential(id=None, name="Main", api_id=12345, api_hash="hash"))
                repo.add_proxy(ProxyConfig(id=None, proxy_type=ProxyType.HTTP, host="example.com", port=8080))
                output = tmp_path / "config.json"
                repo.export_configuration(output)
                text = output.read_text(encoding="utf-8")
                self.assertIn('"api_id": 12345', text)
                self.assertIn('"host": "example.com"', text)
            finally:
                database.close()


if __name__ == "__main__":
    unittest.main()
