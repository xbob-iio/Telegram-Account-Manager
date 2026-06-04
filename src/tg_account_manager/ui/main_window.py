from __future__ import annotations

import sys
import uuid
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QEasingCurve, QObject, QPropertyAnimation, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QCloseEvent
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from ..config import APP_NAME, APP_VERSION, AppPaths
from ..models import LogLevel
from ..services import AccountService, ActivityController, AsyncRuntime, ProxyService
from ..storage.database import Repository
from .dialogs import ApiDialog, DialogListDialog, ProxyDialog
from .pages import AccountsPage, ApiManagerPage, DashboardPage, LogsPage, ProxiesPage, SettingsPage
from .style import app_stylesheet


class TaskBridge(QObject):
    completed = pyqtSignal(str, object, object)


class MainWindow(QMainWindow):
    def __init__(self, paths: AppPaths, repository: Repository, runtime: AsyncRuntime) -> None:
        super().__init__()
        self.paths = paths
        self.repository = repository
        self.runtime = runtime
        self.account_service = AccountService(paths, repository)
        self.proxy_service = ProxyService(repository)
        self.activity = ActivityController(repository)
        self.bridge = TaskBridge()
        self.bridge.completed.connect(self._task_completed)
        self._task_callbacks: dict[str, Callable[[object], None]] = {}
        self._force_quit = False
        self._fade_animation: QPropertyAnimation | None = None

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1280, 780)
        self.setMinimumSize(1080, 680)
        self._build_ui()
        self._setup_tray()
        self._connect_signals()
        self._load_settings_to_page()
        self.apply_theme(self.repository.get_setting("theme", "dark"))
        self.refresh_all()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(5000)
        self.refresh_timer.timeout.connect(self.refresh_lightweight)
        self.refresh_timer.start()

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(230)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(18, 22, 18, 18)
        sidebar_layout.setSpacing(10)

        title = QLabel("Telegram\nManager")
        title.setStyleSheet("font-size: 24px; font-weight: 800;")
        subtitle = QLabel("Windows desktop")
        subtitle.setObjectName("Muted")
        sidebar_layout.addWidget(title)
        sidebar_layout.addWidget(subtitle)
        sidebar_layout.addSpacing(18)

        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.accounts_page = AccountsPage()
        self.proxies_page = ProxiesPage()
        self.api_page = ApiManagerPage()
        self.settings_page = SettingsPage()
        self.logs_page = LogsPage()
        self.pages = [
            ("Dashboard", self.dashboard_page, QStyle.StandardPixmap.SP_ComputerIcon),
            ("Accounts", self.accounts_page, QStyle.StandardPixmap.SP_FileDialogDetailedView),
            ("Proxies", self.proxies_page, QStyle.StandardPixmap.SP_DriveNetIcon),
            ("API Manager", self.api_page, QStyle.StandardPixmap.SP_DialogApplyButton),
            ("Settings", self.settings_page, QStyle.StandardPixmap.SP_FileDialogInfoView),
            ("Logs", self.logs_page, QStyle.StandardPixmap.SP_MessageBoxInformation),
        ]

        self.nav_buttons: list[QPushButton] = []
        for index, (label, page, icon) in enumerate(self.pages):
            self.stack.addWidget(page)
            button = QPushButton(label)
            button.setObjectName("NavButton")
            button.setIcon(self.style().standardIcon(icon))
            button.setProperty("active", index == 0)
            button.clicked.connect(lambda checked=False, value=index: self.switch_page(value))
            self.nav_buttons.append(button)
            sidebar_layout.addWidget(button)
        sidebar_layout.addStretch(1)

        footer = QLabel(f"v{APP_VERSION}")
        footer.setObjectName("Muted")
        sidebar_layout.addWidget(footer)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 22, 24, 24)
        content_layout.setSpacing(0)
        content_layout.addWidget(self.stack)

        layout.addWidget(self.sidebar)
        layout.addWidget(content, 1)

        self.toast = QLabel("", self)
        self.toast.setObjectName("Toast")
        self.toast.setStyleSheet(
            "QLabel#Toast { background: rgba(15, 23, 42, 0.86); color: white; "
            "border: 1px solid rgba(255,255,255,0.24); border-radius: 12px; padding: 10px 14px; }"
        )
        self.toast.hide()

    def _setup_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        tray = QSystemTrayIcon(icon, self)
        tray.setToolTip(APP_NAME)
        menu = QMenu()
        show_action = QAction("Открыть", self)
        show_action.triggered.connect(self._restore_from_tray)
        exit_action = QAction("Выход", self)
        exit_action.triggered.connect(self._exit_from_tray)
        menu.addAction(show_action)
        menu.addSeparator()
        menu.addAction(exit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda reason: self._restore_from_tray() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        tray.show()
        self.tray = tray

    def _connect_signals(self) -> None:
        self.dashboard_page.start_requested.connect(self._activity_start)
        self.dashboard_page.pause_requested.connect(self._activity_pause)
        self.dashboard_page.stop_requested.connect(self._activity_stop)
        self.dashboard_page.restart_requested.connect(self._activity_restart)
        self.dashboard_page.check_accounts_requested.connect(self._check_all_accounts)

        self.accounts_page.import_sessions_requested.connect(self._import_sessions)
        self.accounts_page.import_folder_requested.connect(self._import_session_folder)
        self.accounts_page.check_selected_requested.connect(self._check_account_ids)
        self.accounts_page.check_all_requested.connect(self._check_all_accounts)
        self.accounts_page.delete_selected_requested.connect(self._delete_accounts)
        self.accounts_page.show_dialogs_requested.connect(self._show_dialogs)

        self.proxies_page.import_requested.connect(self._import_proxies)
        self.proxies_page.add_requested.connect(self._add_proxy)
        self.proxies_page.check_selected_requested.connect(self._check_proxy_ids)
        self.proxies_page.check_all_requested.connect(self._check_all_proxies)
        self.proxies_page.distribute_requested.connect(self._distribute_proxies)
        self.proxies_page.delete_selected_requested.connect(self._delete_proxies)

        self.api_page.add_requested.connect(self._add_api)
        self.api_page.edit_requested.connect(self._edit_api)
        self.api_page.delete_requested.connect(self._delete_api)
        self.api_page.distribute_requested.connect(self._distribute_api)

        self.settings_page.save_requested.connect(self._save_settings)
        self.settings_page.theme_changed.connect(self.apply_theme)
        self.settings_page.export_config_requested.connect(self._export_config)
        self.settings_page.import_config_requested.connect(self._import_config)
        self.settings_page.check_updates_requested.connect(self._check_updates)

        self.logs_page.filter_changed.connect(self.refresh_logs)
        self.logs_page.export_txt_requested.connect(self._export_logs_txt)
        self.logs_page.export_csv_requested.connect(self._export_logs_csv)

    def switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for button_index, button in enumerate(self.nav_buttons):
            button.setProperty("active", button_index == index)
            button.style().unpolish(button)
            button.style().polish(button)

    def apply_theme(self, theme: str) -> None:
        self.repository.set_setting("theme", theme)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(app_stylesheet(theme))

    def refresh_all(self) -> None:
        self.dashboard_page.set_stats(self.repository.dashboard_stats())
        self.dashboard_page.set_activity_state(self.activity.state)
        self.accounts_page.set_accounts(self.repository.list_accounts())
        self.proxies_page.set_proxies(self.repository.list_proxies())
        self.api_page.set_api(self.repository.list_api())
        self.refresh_logs()

    def refresh_lightweight(self) -> None:
        self.dashboard_page.set_stats(self.repository.dashboard_stats())
        if self.stack.currentWidget() == self.logs_page:
            self.refresh_logs()

    def refresh_logs(self) -> None:
        self.logs_page.set_logs(self._current_logs())

    def _current_logs(self):
        return self.repository.list_logs(self.logs_page.selected_level(), self.logs_page.search_text())

    def _load_settings_to_page(self) -> None:
        self.settings_page.set_settings(
            self.repository.load_activity_settings(),
            self.repository.get_setting("theme", "dark"),
            bool(self.repository.get_setting("minimize_to_tray", True)),
            bool(self.repository.get_setting("autostart", False)),
        )

    def _activity_start(self) -> None:
        self.dashboard_page.set_activity_state(self.activity.start())
        self.refresh_logs()
        self.show_toast("Мониторинг запущен")

    def _activity_pause(self) -> None:
        self.dashboard_page.set_activity_state(self.activity.pause())
        self.refresh_logs()
        self.show_toast("Мониторинг на паузе")

    def _activity_stop(self) -> None:
        self.dashboard_page.set_activity_state(self.activity.stop())
        self.refresh_logs()
        self.show_toast("Мониторинг остановлен")

    def _activity_restart(self) -> None:
        self.dashboard_page.set_activity_state(self.activity.restart())
        self.refresh_logs()
        self.show_toast("Мониторинг перезапущен")

    def _import_sessions(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Импорт Telethon-сессий", str(Path.home()), "Telethon sessions (*.session)")
        if not files:
            return
        imported = 0
        for file in files:
            try:
                self.account_service.import_session_file(Path(file))
                imported += 1
            except Exception as exc:
                self.repository.add_log(LogLevel.ERROR, "account", f"Session import failed: {file}", details=str(exc))
        self.refresh_all()
        self.show_toast(f"Импортировано сессий: {imported}")

    def _import_session_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Импорт папки с Telethon-сессиями", str(Path.home()))
        if not folder:
            return
        try:
            imported = self.account_service.import_session_folder(Path(folder))
            self.refresh_all()
            self.show_toast(f"Импортировано сессий: {imported}")
        except Exception as exc:
            self.show_error("Импорт папки", exc)

    def _check_all_accounts(self) -> None:
        ids = [item.id for item in self.repository.list_accounts() if item.id is not None]
        self._check_account_ids(ids)

    def _check_account_ids(self, account_ids: list[int]) -> None:
        if not account_ids:
            self.show_toast("Выберите аккаунты для проверки")
            return
        self.show_toast(f"Проверяю аккаунты: {len(account_ids)}")
        self.run_async_task(
            self.account_service.check_many(account_ids),
            lambda result: self._after_accounts_checked(result),
        )

    def _after_accounts_checked(self, result: object) -> None:
        self.refresh_all()
        if isinstance(result, dict):
            ok = sum(1 for value in result.values() if value)
            self.show_toast(f"Проверка завершена: {ok}/{len(result)} валидны")

    def _delete_accounts(self, account_ids: list[int]) -> None:
        if not account_ids:
            return
        if QMessageBox.question(self, "Удаление", f"Удалить аккаунты: {len(account_ids)}?") != QMessageBox.StandardButton.Yes:
            return
        for account_id in account_ids:
            self.repository.delete_account(account_id)
        self.refresh_all()
        self.show_toast("Аккаунты удалены")

    def _show_dialogs(self, account_id: int) -> None:
        self.show_toast("Получаю список чатов и каналов")
        self.run_async_task(
            self.account_service.fetch_dialogs(account_id),
            lambda result: DialogListDialog(result if isinstance(result, list) else [], self).exec(),
        )

    def _import_proxies(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Импорт прокси", str(Path.home()), "Proxy files (*.txt *.csv)")
        if not files:
            return
        imported = 0
        for file in files:
            try:
                imported += self.proxy_service.import_file(Path(file), self.proxies_page.selected_import_type())
            except Exception as exc:
                self.repository.add_log(LogLevel.ERROR, "proxy", f"Proxy import failed: {file}", details=str(exc))
        self.refresh_all()
        self.show_toast(f"Импортировано прокси: {imported}")

    def _add_proxy(self) -> None:
        dialog = ProxyDialog(self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        proxy = dialog.proxy()
        if proxy is None:
            return
        self.repository.add_proxy(proxy)
        self.refresh_all()
        self.show_toast("Прокси добавлен")

    def _check_all_proxies(self) -> None:
        ids = [item.id for item in self.repository.list_proxies() if item.id is not None]
        self._check_proxy_ids(ids)

    def _check_proxy_ids(self, proxy_ids: list[int]) -> None:
        if not proxy_ids:
            self.show_toast("Выберите прокси для проверки")
            return
        self.show_toast(f"Проверяю прокси: {len(proxy_ids)}")
        self.run_async_task(
            self.proxy_service.check_many(proxy_ids),
            lambda result: self._after_proxies_checked(result),
        )

    def _after_proxies_checked(self, result: object) -> None:
        self.refresh_all()
        if isinstance(result, dict):
            ok = sum(1 for value in result.values() if value)
            self.show_toast(f"Прокси онлайн: {ok}/{len(result)}")

    def _distribute_proxies(self) -> None:
        count = self.repository.distribute_proxies()
        self.refresh_all()
        self.show_toast(f"Прокси назначены аккаунтам: {count}")

    def _delete_proxies(self, proxy_ids: list[int]) -> None:
        if not proxy_ids:
            return
        if QMessageBox.question(self, "Удаление", f"Удалить прокси: {len(proxy_ids)}?") != QMessageBox.StandardButton.Yes:
            return
        for proxy_id in proxy_ids:
            self.repository.delete_proxy(proxy_id)
        self.refresh_all()
        self.show_toast("Прокси удалены")

    def _add_api(self) -> None:
        dialog = ApiDialog(parent=self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        credential = dialog.credential()
        if credential is None:
            return
        self.repository.add_api(credential)
        self.refresh_all()
        self.show_toast("API добавлен")

    def _edit_api(self, api_row_id: int) -> None:
        credential = self.repository.get_api(api_row_id)
        if credential is None:
            return
        dialog = ApiDialog(credential=credential, parent=self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        updated = dialog.credential()
        if updated is None:
            return
        self.repository.update_api(updated)
        self.refresh_all()
        self.show_toast("API обновлен")

    def _delete_api(self, api_row_id: int) -> None:
        if QMessageBox.question(self, "Удаление", "Удалить выбранный API?") != QMessageBox.StandardButton.Yes:
            return
        self.repository.delete_api(api_row_id)
        self.refresh_all()
        self.show_toast("API удален")

    def _distribute_api(self) -> None:
        count = self.repository.distribute_api()
        self.refresh_all()
        self.show_toast(f"API назначены аккаунтам: {count}")

    def _save_settings(self, settings) -> None:
        self.repository.save_activity_settings(settings)
        self.repository.set_setting("minimize_to_tray", self.settings_page.minimize_to_tray.isChecked())
        autostart_enabled = self.settings_page.autostart.isChecked()
        self.repository.set_setting("autostart", autostart_enabled)
        self._apply_autostart(autostart_enabled)
        self.refresh_logs()
        self.show_toast("Настройки сохранены")

    def _export_config(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт конфигурации", str(self.paths.exports_dir / "config.json"), "JSON (*.json)")
        if not path:
            return
        try:
            self.repository.export_configuration(Path(path))
            self.show_toast("Конфигурация экспортирована")
        except Exception as exc:
            self.show_error("Экспорт конфигурации", exc)

    def _import_config(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Импорт конфигурации", str(Path.home()), "JSON (*.json)")
        if not path:
            return
        try:
            api_count, proxy_count = self.repository.import_configuration(Path(path))
            self._load_settings_to_page()
            self.refresh_all()
            self.show_toast(f"Импорт: API {api_count}, прокси {proxy_count}")
        except Exception as exc:
            self.show_error("Импорт конфигурации", exc)

    def _check_updates(self) -> None:
        self.repository.add_log(LogLevel.INFO, "updates", "Update check requested; update source is not configured")
        self.refresh_logs()
        self.show_toast("Источник обновлений не настроен")

    def _export_logs_txt(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт TXT", str(self.paths.exports_dir / "logs.txt"), "Text (*.txt)")
        if path:
            self.repository.export_logs_txt(Path(path), self._current_logs())
            self.show_toast("Логи экспортированы в TXT")

    def _export_logs_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт CSV", str(self.paths.exports_dir / "logs.csv"), "CSV (*.csv)")
        if path:
            self.repository.export_logs_csv(Path(path), self._current_logs())
            self.show_toast("Логи экспортированы в CSV")

    def run_async_task(self, coroutine, on_done: Callable[[object], None]) -> None:
        token = str(uuid.uuid4())
        self._task_callbacks[token] = on_done
        future = self.runtime.submit(coroutine)

        def done_callback(done_future) -> None:
            try:
                result = done_future.result()
                error = None
            except Exception as exc:
                result = None
                error = exc
            self.bridge.completed.emit(token, result, error)

        future.add_done_callback(done_callback)

    def _task_completed(self, token: str, result: object, error: object) -> None:
        callback = self._task_callbacks.pop(token, None)
        if error is not None:
            self.repository.add_log(LogLevel.ERROR, "runtime", "Async task failed", details=str(error))
            self.refresh_all()
            self.show_error("Async task", error)
            return
        if callback:
            callback(result)

    def show_toast(self, message: str) -> None:
        self.toast.setText(message)
        self.toast.adjustSize()
        margin = 24
        self.toast.move(self.width() - self.toast.width() - margin, margin)
        self.toast.show()
        self.toast.raise_()
        QTimer.singleShot(3200, self.toast.hide)

    def show_error(self, title: str, error: object) -> None:
        QMessageBox.warning(self, title, str(error))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.toast.isVisible():
            self.toast.move(self.width() - self.toast.width() - 24, 24)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._fade_animation is not None:
            return
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(260)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(lambda: self.setGraphicsEffect(None))
        self._fade_animation = animation
        animation.start()

    def closeEvent(self, event: QCloseEvent) -> None:
        minimize_to_tray = bool(self.repository.get_setting("minimize_to_tray", True))
        if not self._force_quit and minimize_to_tray and self.tray is not None:
            event.ignore()
            self.hide()
            self.tray.showMessage(APP_NAME, "Приложение свернуто в трей.", QSystemTrayIcon.MessageIcon.Information, 2500)
            return
        super().closeEvent(event)

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _exit_from_tray(self) -> None:
        self._force_quit = True
        QApplication.quit()

    def _apply_autostart(self, enabled: bool) -> None:
        if sys.platform != "win32":
            return
        try:
            import winreg

            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    executable = Path(sys.argv[0]).resolve()
                    if getattr(sys, "frozen", False):
                        command = f'"{executable}"'
                    else:
                        command = f'"{Path(sys.executable).resolve()}" "{executable}"'
                    winreg.SetValueEx(key, "TelegramAccountManager", 0, winreg.REG_SZ, command)
                else:
                    try:
                        winreg.DeleteValue(key, "TelegramAccountManager")
                    except FileNotFoundError:
                        pass
        except Exception as exc:
            self.repository.add_log(LogLevel.WARNING, "settings", "Autostart update failed", details=str(exc))
