from __future__ import annotations


def app_stylesheet(theme: str) -> str:
    dark = theme == "dark"
    background_a = "#0f172a" if dark else "#dff7ff"
    background_b = "#312e81" if dark else "#f7f4ff"
    panel = "rgba(255, 255, 255, 0.13)" if dark else "rgba(255, 255, 255, 0.72)"
    panel_strong = "rgba(255, 255, 255, 0.20)" if dark else "rgba(255, 255, 255, 0.90)"
    border = "rgba(255, 255, 255, 0.23)" if dark else "rgba(130, 160, 210, 0.35)"
    text = "#f8fafc" if dark else "#172033"
    muted = "#cbd5e1" if dark else "#526078"
    accent = "#7dd3fc" if dark else "#2f80ed"
    accent_2 = "#c4b5fd" if dark else "#9b7cff"
    button_text = "#07111f" if dark else "#ffffff"
    table_bg = "rgba(15, 23, 42, 0.44)" if dark else "rgba(255, 255, 255, 0.62)"

    return f"""
    QMainWindow, QWidget#Root {{
        color: {text};
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {background_a}, stop:0.52 {background_b}, stop:1 #eefaff);
        font-family: "Segoe UI", Arial, sans-serif;
        font-size: 13px;
    }}
    QLabel {{
        color: {text};
        background: transparent;
    }}
    QLabel#Muted {{
        color: {muted};
    }}
    QLabel#Title {{
        font-size: 25px;
        font-weight: 700;
    }}
    QLabel#SectionTitle {{
        font-size: 18px;
        font-weight: 650;
    }}
    QFrame#GlassPanel, QDialog {{
        background: {panel};
        border: 1px solid {border};
        border-radius: 16px;
    }}
    QFrame#Sidebar {{
        background: rgba(255, 255, 255, {0.10 if dark else 0.58});
        border-right: 1px solid {border};
    }}
    QFrame#StatCard {{
        background: {panel_strong};
        border: 1px solid {border};
        border-radius: 16px;
    }}
    QPushButton {{
        color: {text};
        border: 1px solid {border};
        border-radius: 10px;
        padding: 8px 12px;
        background: rgba(255, 255, 255, {0.12 if dark else 0.76});
    }}
    QPushButton:hover {{
        background: rgba(125, 211, 252, {0.24 if dark else 0.36});
        border-color: {accent};
    }}
    QPushButton:pressed {{
        background: rgba(196, 181, 253, 0.35);
    }}
    QPushButton#PrimaryButton {{
        color: {button_text};
        font-weight: 650;
        border: 0;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {accent}, stop:1 {accent_2});
    }}
    QPushButton#PrimaryButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #38bdf8, stop:1 #a78bfa);
    }}
    QPushButton#NavButton {{
        text-align: left;
        border: 0;
        border-radius: 12px;
        padding: 11px 12px;
        background: transparent;
    }}
    QPushButton#NavButton:hover, QPushButton#NavButton[active="true"] {{
        background: rgba(125, 211, 252, {0.22 if dark else 0.30});
    }}
    QLineEdit, QSpinBox, QComboBox, QTimeEdit {{
        color: {text};
        border: 1px solid {border};
        border-radius: 10px;
        padding: 7px 10px;
        background: rgba(255, 255, 255, {0.12 if dark else 0.74});
        min-height: 22px;
    }}
    QCheckBox {{
        color: {text};
        spacing: 8px;
    }}
    QTableWidget {{
        color: {text};
        background: {table_bg};
        gridline-color: rgba(148, 163, 184, 0.28);
        border: 1px solid {border};
        border-radius: 12px;
        selection-background-color: rgba(125, 211, 252, 0.32);
        selection-color: {text};
    }}
    QHeaderView::section {{
        color: {text};
        background: rgba(255, 255, 255, {0.12 if dark else 0.72});
        border: 0;
        border-right: 1px solid rgba(148, 163, 184, 0.22);
        padding: 8px;
        font-weight: 650;
    }}
    QTabWidget::pane {{
        border: 0;
    }}
    QScrollBar:vertical {{
        width: 10px;
        background: transparent;
    }}
    QScrollBar::handle:vertical {{
        background: rgba(125, 211, 252, 0.45);
        border-radius: 5px;
    }}
    QToolTip {{
        color: {text};
        background: {panel_strong};
        border: 1px solid {border};
        padding: 6px;
        border-radius: 8px;
    }}
    """
