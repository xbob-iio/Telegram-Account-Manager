from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..models import ApiCredential, ProxyConfig, ProxyType
from .widgets import set_compact_table


class ApiDialog(QDialog):
    def __init__(self, credential: ApiCredential | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("API")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit(credential.name if credential else "")
        self.api_id_edit = QLineEdit(str(credential.api_id) if credential else "")
        self.api_hash_edit = QLineEdit(credential.api_hash if credential else "")
        self.api_hash_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.active_check = QCheckBox("Активен")
        self.active_check.setChecked(True if credential is None else credential.is_active)

        form.addRow("Название", self.name_edit)
        form.addRow("API ID", self.api_id_edit)
        form.addRow("API HASH", self.api_hash_edit)
        form.addRow("", self.active_check)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._credential_id = credential.id if credential else None

    def credential(self) -> ApiCredential | None:
        try:
            api_id = int(self.api_id_edit.text().strip())
        except ValueError:
            QMessageBox.warning(self, "API", "API ID должен быть числом.")
            return None
        api_hash = self.api_hash_edit.text().strip()
        if not api_hash:
            QMessageBox.warning(self, "API", "API HASH не должен быть пустым.")
            return None
        name = self.name_edit.text().strip() or f"API {api_id}"
        return ApiCredential(
            id=self._credential_id,
            name=name,
            api_id=api_id,
            api_hash=api_hash,
            is_active=self.active_check.isChecked(),
        )


class ProxyDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Прокси")
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.type_combo = QComboBox()
        self.type_combo.addItems([item.value for item in ProxyType])
        self.host_edit = QLineEdit()
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(1080)
        self.user_edit = QLineEdit()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.secret_edit = QLineEdit()
        self.label_edit = QLineEdit()

        form.addRow("Тип", self.type_combo)
        form.addRow("Host/IP", self.host_edit)
        form.addRow("Port", self.port_spin)
        form.addRow("User", self.user_edit)
        form.addRow("Password", self.password_edit)
        form.addRow("MTProxy secret", self.secret_edit)
        form.addRow("Метка", self.label_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def proxy(self) -> ProxyConfig | None:
        host = self.host_edit.text().strip()
        if not host:
            QMessageBox.warning(self, "Прокси", "Host/IP не должен быть пустым.")
            return None
        return ProxyConfig(
            id=None,
            proxy_type=ProxyType(self.type_combo.currentText()),
            host=host,
            port=self.port_spin.value(),
            username=self.user_edit.text().strip() or None,
            password=self.password_edit.text().strip() or None,
            secret=self.secret_edit.text().strip() or None,
            label=self.label_edit.text().strip(),
        )


class DialogListDialog(QDialog):
    def __init__(self, dialogs: list[dict], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Чаты и каналы")
        self.resize(760, 460)
        layout = QVBoxLayout(self)
        title = QLabel(f"Найдено: {len(dialogs)}")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(["Название", "ID", "Канал", "Группа", "Unread"])
        set_compact_table(table)
        table.setRowCount(len(dialogs))
        for row, item in enumerate(dialogs):
            values = [
                item.get("name", ""),
                str(item.get("id", "")),
                "Да" if item.get("is_channel") else "Нет",
                "Да" if item.get("is_group") else "Нет",
                str(item.get("unread_count", 0)),
            ]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                table.setItem(row, column, cell)
        layout.addWidget(table)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


def horizontal_form_row(label: str, widget) -> QHBoxLayout:
    row = QHBoxLayout()
    row.addWidget(QLabel(label))
    row.addWidget(widget)
    return row
