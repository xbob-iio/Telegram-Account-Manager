from __future__ import annotations

from PyQt6.QtCore import QTime, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from ..models import ActivitySettings, ApiCredential, AppLog, LogLevel, ProxyConfig, ProxyType, TelegramAccount
from .widgets import GlassPanel, StatCard, id_item, page_header, set_compact_table, toolbar


class DashboardPage(QWidget):
    start_requested = pyqtSignal()
    pause_requested = pyqtSignal()
    stop_requested = pyqtSignal()
    restart_requested = pyqtSignal()
    check_accounts_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        layout.addWidget(page_header("Dashboard", "Статистика, состояние системы и быстрые действия."))

        cards = QGridLayout()
        cards.setSpacing(12)
        self.cards = {
            "accounts_total": StatCard("Аккаунтов", "0", "Всего импортировано"),
            "accounts_online": StatCard("Онлайн", "0", "Валидные сессии"),
            "errors": StatCard("Ошибок", "0", "Требуют внимания"),
            "operations_completed": StatCard("Операций", "0", "Выполнено"),
            "proxies_total": StatCard("Прокси", "0", "Всего в базе"),
            "proxies_online": StatCard("Прокси онлайн", "0", "После проверки"),
        }
        for index, card in enumerate(self.cards.values()):
            cards.addWidget(card, index // 3, index % 3)
        layout.addLayout(cards)

        panel = GlassPanel()
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(18, 18, 18, 18)
        title = QLabel("Панель управления")
        title.setObjectName("SectionTitle")
        panel_layout.addWidget(title)

        button_row = QHBoxLayout()
        self.state_label = QLabel("Состояние: stopped")
        self.state_label.setObjectName("Muted")
        buttons = [
            ("Старт", self.start_requested.emit, True),
            ("Пауза", self.pause_requested.emit, False),
            ("Остановка", self.stop_requested.emit, False),
            ("Перезапуск", self.restart_requested.emit, False),
            ("Проверка аккаунтов", self.check_accounts_requested.emit, True),
        ]
        for text, callback, primary in buttons:
            button = QPushButton(text)
            if primary:
                button.setObjectName("PrimaryButton")
            button.clicked.connect(callback)
            button_row.addWidget(button)
        button_row.addStretch(1)
        panel_layout.addLayout(button_row)
        panel_layout.addWidget(self.state_label)
        layout.addWidget(panel)
        layout.addStretch(1)

    def set_stats(self, stats: dict[str, int]) -> None:
        for key, value in stats.items():
            if key in self.cards:
                self.cards[key].set_value(value)

    def set_activity_state(self, state: str) -> None:
        self.state_label.setText(f"Состояние: {state}")


class AccountsPage(QWidget):
    import_sessions_requested = pyqtSignal()
    import_folder_requested = pyqtSignal()
    check_selected_requested = pyqtSignal(list)
    check_all_requested = pyqtSignal()
    delete_selected_requested = pyqtSignal(list)
    show_dialogs_requested = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(page_header("Accounts", "Импорт, проверка и мониторинг Telethon-сессий."))

        import_button = QPushButton("Импорт .session")
        import_button.setObjectName("PrimaryButton")
        import_button.clicked.connect(self.import_sessions_requested.emit)
        folder_button = QPushButton("Импорт папки")
        folder_button.clicked.connect(self.import_folder_requested.emit)
        check_button = QPushButton("Проверить выбранные")
        check_button.clicked.connect(lambda: self.check_selected_requested.emit(self.selected_ids()))
        check_all_button = QPushButton("Проверить все")
        check_all_button.clicked.connect(self.check_all_requested.emit)
        dialogs_button = QPushButton("Чаты/каналы")
        dialogs_button.clicked.connect(self._emit_dialogs)
        delete_button = QPushButton("Удалить")
        delete_button.clicked.connect(lambda: self.delete_selected_requested.emit(self.selected_ids()))
        layout.addWidget(toolbar(import_button, folder_button, check_button, check_all_button, dialogs_button, delete_button))

        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels(["ID", "Имя", "Username", "TG ID", "Телефон", "Активность", "Статус", "Прокси", "API", "Сессия"])
        set_compact_table(self.table)
        layout.addWidget(self.table)

    def set_accounts(self, accounts: list[TelegramAccount]) -> None:
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(accounts))
        for row, account in enumerate(accounts):
            values = [
                (account.id, str(account.id or "")),
                (account.id, account.display_name),
                (account.id, account.username or ""),
                (account.id, str(account.telegram_id or "")),
                (account.id, account.phone or ""),
                (account.id, account.last_active_at or ""),
                (account.id, account.status.value),
                (account.id, account.proxy_label or ""),
                (account.id, account.api_label or ""),
                (account.id, account.session_path),
            ]
            for column, (row_id, value) in enumerate(values):
                item = id_item(row_id, value)
                self.table.setItem(row, column, item)
        self.table.setSortingEnabled(True)

    def selected_ids(self) -> list[int]:
        ids: list[int] = []
        for index in self.table.selectionModel().selectedRows():
            item = self.table.item(index.row(), 0)
            row_id = item.data(256) if item else None
            if isinstance(row_id, int):
                ids.append(row_id)
        return ids

    def _emit_dialogs(self) -> None:
        ids = self.selected_ids()
        if ids:
            self.show_dialogs_requested.emit(ids[0])


class ProxiesPage(QWidget):
    import_requested = pyqtSignal()
    add_requested = pyqtSignal()
    check_selected_requested = pyqtSignal(list)
    check_all_requested = pyqtSignal()
    distribute_requested = pyqtSignal()
    delete_selected_requested = pyqtSignal(list)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(page_header("Proxies", "SOCKS5, HTTP и MTProxy: импорт, проверка и назначение аккаунтам."))

        self.type_combo = QComboBox()
        self.type_combo.addItems([item.value for item in ProxyType])
        import_button = QPushButton("Импорт TXT/CSV")
        import_button.setObjectName("PrimaryButton")
        import_button.clicked.connect(self.import_requested.emit)
        add_button = QPushButton("Добавить")
        add_button.clicked.connect(self.add_requested.emit)
        check_button = QPushButton("Проверить выбранные")
        check_button.clicked.connect(lambda: self.check_selected_requested.emit(self.selected_ids()))
        check_all_button = QPushButton("Проверить все")
        check_all_button.clicked.connect(self.check_all_requested.emit)
        assign_button = QPushButton("Автораспределить")
        assign_button.clicked.connect(self.distribute_requested.emit)
        delete_button = QPushButton("Удалить")
        delete_button.clicked.connect(lambda: self.delete_selected_requested.emit(self.selected_ids()))
        layout.addWidget(toolbar(QLabel("Тип импорта"), self.type_combo, import_button, add_button, check_button, check_all_button, assign_button, delete_button))

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(["ID", "Тип", "Host", "Port", "User", "Статус", "Latency", "Last check", "Метка"])
        set_compact_table(self.table)
        layout.addWidget(self.table)

    def selected_import_type(self) -> ProxyType:
        return ProxyType(self.type_combo.currentText())

    def set_proxies(self, proxies: list[ProxyConfig]) -> None:
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(proxies))
        for row, proxy in enumerate(proxies):
            values = [
                str(proxy.id or ""),
                proxy.proxy_type.value,
                proxy.host,
                str(proxy.port),
                proxy.username or "",
                proxy.status.value,
                "" if proxy.latency_ms is None else f"{proxy.latency_ms} ms",
                proxy.last_checked_at or "",
                proxy.label,
            ]
            for column, value in enumerate(values):
                self.table.setItem(row, column, id_item(proxy.id, value))
        self.table.setSortingEnabled(True)

    def selected_ids(self) -> list[int]:
        ids: list[int] = []
        for index in self.table.selectionModel().selectedRows():
            item = self.table.item(index.row(), 0)
            row_id = item.data(256) if item else None
            if isinstance(row_id, int):
                ids.append(row_id)
        return ids


class ApiManagerPage(QWidget):
    add_requested = pyqtSignal()
    edit_requested = pyqtSignal(int)
    delete_requested = pyqtSignal(int)
    distribute_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(page_header("API Manager", "Несколько API ID/HASH и автоматическое распределение между аккаунтами."))

        add_button = QPushButton("Добавить API")
        add_button.setObjectName("PrimaryButton")
        add_button.clicked.connect(self.add_requested.emit)
        edit_button = QPushButton("Редактировать")
        edit_button.clicked.connect(self._emit_edit)
        delete_button = QPushButton("Удалить")
        delete_button.clicked.connect(self._emit_delete)
        distribute_button = QPushButton("Автораспределить")
        distribute_button.clicked.connect(self.distribute_requested.emit)
        layout.addWidget(toolbar(add_button, edit_button, delete_button, distribute_button))

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ID", "Название", "API ID", "Активен", "Обновлен"])
        set_compact_table(self.table)
        layout.addWidget(self.table)

    def set_api(self, items: list[ApiCredential]) -> None:
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            values = [str(item.id or ""), item.name, str(item.api_id), "Да" if item.is_active else "Нет", item.updated_at]
            for column, value in enumerate(values):
                self.table.setItem(row, column, id_item(item.id, value))
        self.table.setSortingEnabled(True)

    def selected_id(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        item = self.table.item(rows[0].row(), 0)
        row_id = item.data(256) if item else None
        return row_id if isinstance(row_id, int) else None

    def _emit_edit(self) -> None:
        row_id = self.selected_id()
        if row_id is not None:
            self.edit_requested.emit(row_id)

    def _emit_delete(self) -> None:
        row_id = self.selected_id()
        if row_id is not None:
            self.delete_requested.emit(row_id)


class SettingsPage(QWidget):
    save_requested = pyqtSignal(object)
    theme_changed = pyqtSignal(str)
    export_config_requested = pyqtSignal()
    import_config_requested = pyqtSignal()
    check_updates_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(page_header("Settings", "Активность, темы, автосохранение и конфигурация."))

        panel = GlassPanel()
        form = QGridLayout(panel)
        form.setContentsMargins(18, 18, 18, 18)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["dark", "light"])
        self.theme_combo.currentTextChanged.connect(self.theme_changed.emit)

        self.min_interval = QSpinBox()
        self.min_interval.setRange(1, 86400)
        self.max_interval = QSpinBox()
        self.max_interval.setRange(1, 86400)
        self.random_delays = QCheckBox("Случайные задержки")
        self.night_pause_enabled = QCheckBox("Ночные паузы")
        self.night_start = QTimeEdit()
        self.night_end = QTimeEdit()
        self.break_between_accounts = QSpinBox()
        self.break_between_accounts.setRange(0, 86400)
        self.chat_check_interval = QSpinBox()
        self.chat_check_interval.setRange(10, 86400)
        self.max_operations = QSpinBox()
        self.max_operations.setRange(1, 100000)
        self.max_accounts = QSpinBox()
        self.max_accounts.setRange(1, 100000)
        self.minimize_to_tray = QCheckBox("Минимизировать в трей")
        self.autostart = QCheckBox("Автозапуск Windows")

        fields = [
            ("Тема", self.theme_combo),
            ("Мин. интервал, сек", self.min_interval),
            ("Макс. интервал, сек", self.max_interval),
            ("", self.random_delays),
            ("", self.night_pause_enabled),
            ("Ночная пауза с", self.night_start),
            ("Ночная пауза до", self.night_end),
            ("Перерыв между аккаунтами, сек", self.break_between_accounts),
            ("Интервал проверки чатов, сек", self.chat_check_interval),
            ("Макс. операций за цикл", self.max_operations),
            ("Макс. аккаунтов за цикл", self.max_accounts),
            ("", self.minimize_to_tray),
            ("", self.autostart),
        ]
        for row, (label, widget) in enumerate(fields):
            if label:
                muted = QLabel(label)
                muted.setObjectName("Muted")
                form.addWidget(muted, row, 0)
            form.addWidget(widget, row, 1)
        layout.addWidget(panel)

        save_button = QPushButton("Сохранить")
        save_button.setObjectName("PrimaryButton")
        save_button.clicked.connect(lambda: self.save_requested.emit(self.settings()))
        export_button = QPushButton("Экспорт конфигурации")
        export_button.clicked.connect(self.export_config_requested.emit)
        import_button = QPushButton("Импорт конфигурации")
        import_button.clicked.connect(self.import_config_requested.emit)
        updates_button = QPushButton("Проверить обновления")
        updates_button.clicked.connect(self.check_updates_requested.emit)
        layout.addWidget(toolbar(save_button, export_button, import_button, updates_button))
        layout.addStretch(1)

    def set_settings(self, settings: ActivitySettings, theme: str, minimize_to_tray: bool, autostart: bool) -> None:
        self.theme_combo.setCurrentText(theme)
        self.min_interval.setValue(settings.min_interval_seconds)
        self.max_interval.setValue(settings.max_interval_seconds)
        self.random_delays.setChecked(settings.random_delays)
        self.night_pause_enabled.setChecked(settings.night_pause_enabled)
        self.night_start.setTime(QTime.fromString(settings.night_pause_start, "HH:mm"))
        self.night_end.setTime(QTime.fromString(settings.night_pause_end, "HH:mm"))
        self.break_between_accounts.setValue(settings.break_between_accounts_seconds)
        self.chat_check_interval.setValue(settings.chat_check_interval_seconds)
        self.max_operations.setValue(settings.max_operations_per_cycle)
        self.max_accounts.setValue(settings.max_accounts_per_cycle)
        self.minimize_to_tray.setChecked(minimize_to_tray)
        self.autostart.setChecked(autostart)

    def settings(self) -> ActivitySettings:
        min_value = self.min_interval.value()
        max_value = max(self.max_interval.value(), min_value)
        return ActivitySettings(
            min_interval_seconds=min_value,
            max_interval_seconds=max_value,
            random_delays=self.random_delays.isChecked(),
            night_pause_enabled=self.night_pause_enabled.isChecked(),
            night_pause_start=self.night_start.time().toString("HH:mm"),
            night_pause_end=self.night_end.time().toString("HH:mm"),
            break_between_accounts_seconds=self.break_between_accounts.value(),
            chat_check_interval_seconds=self.chat_check_interval.value(),
            max_operations_per_cycle=self.max_operations.value(),
            max_accounts_per_cycle=self.max_accounts.value(),
        )


class LogsPage(QWidget):
    filter_changed = pyqtSignal()
    export_txt_requested = pyqtSignal()
    export_csv_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(page_header("Logs", "Общий лог, ошибки, сетевые события и экспорт."))

        self.level_combo = QComboBox()
        self.level_combo.addItem("Все", None)
        for level in LogLevel:
            self.level_combo.addItem(level.value, level.value)
        self.level_combo.currentIndexChanged.connect(self.filter_changed.emit)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск")
        self.search_edit.textChanged.connect(self.filter_changed.emit)
        export_txt = QPushButton("Экспорт TXT")
        export_txt.clicked.connect(self.export_txt_requested.emit)
        export_csv = QPushButton("Экспорт CSV")
        export_csv.clicked.connect(self.export_csv_requested.emit)
        layout.addWidget(toolbar(QLabel("Уровень"), self.level_combo, self.search_edit, export_txt, export_csv))

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["ID", "Время", "Уровень", "Источник", "Аккаунт", "Сообщение"])
        set_compact_table(self.table)
        layout.addWidget(self.table)

    def selected_level(self) -> LogLevel | None:
        value = self.level_combo.currentData()
        return LogLevel(value) if value else None

    def search_text(self) -> str:
        return self.search_edit.text().strip()

    def set_logs(self, logs: list[AppLog]) -> None:
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(logs))
        for row, item in enumerate(logs):
            values = [
                str(item.id or ""),
                item.created_at,
                item.level.value,
                item.source,
                str(item.account_id or ""),
                item.message if not item.details else f"{item.message} | {item.details}",
            ]
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))
        self.table.setSortingEnabled(True)
