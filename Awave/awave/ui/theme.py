"""Оформление Awave: две палитры (светлая «Лист» и тёмная «Ночь»), шрифты и таблица стилей Qt.

Замысел: рабочее место настройщика — тихий нейтральный фон, один цвет действия (хвойно-бирюзовый, как экран осциллографа),
каналы различаются по стороне (левый — кобальт, правый — кирпичный), предупреждения — янтарные.
Цвет всегда сопровождается словом или формой, поэтому интерфейс читается и без различения оттенков.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

PALETTES = {
    "light": dict(
        bg="#ECEFF2", surface="#FFFFFF", raised="#F5F7F9", ink="#17222D", muted="#66727F", line="#D3D9E0",
        accent="#0B6E75", accent_hover="#095A60", accent_soft="#DCEEF0", on_accent="#FFFFFF",
        ok="#1E7B4F", ok_soft="#DDF1E6", warn="#9A5B00", warn_soft="#FBEFD9", err="#B3382C", err_soft="#F8E0DC",
        side_l="#3B63D6", side_r="#C4553B", side_c="#7B8794", before="#9AA6B2", rear="#D98A1E",
    ),
    "dark": dict(
        bg="#0E1317", surface="#151C22", raised="#1B242C", ink="#E4EAF0", muted="#8795A3", line="#263039",
        accent="#3FB8B0", accent_hover="#62CBC4", accent_soft="#12302F", on_accent="#08201F",
        ok="#58C58E", ok_soft="#143122", warn="#E2A03F", warn_soft="#35270F", err="#EE7A6D", err_soft="#3A1B18",
        side_l="#6F90F0", side_r="#E3806A", side_c="#8795A3", before="#6B7885", rear="#E8A23A",
    ),
}

_current = {"name": "light", "body": "Segoe UI", "display": "Segoe UI"}


def colors(name: str | None = None) -> dict:
    return PALETTES[name or _current["name"]]


def current() -> str:
    return _current["name"]


def pick_fonts() -> tuple[str, str]:
    have = set(QFontDatabase.families())
    body = next((f for f in ("Segoe UI Variable Text", "Segoe UI", "Noto Sans", "Ubuntu", "DejaVu Sans") if f in have), "")
    display = next((f for f in ("Bahnschrift", "Segoe UI Semibold", "Noto Sans", "DejaVu Sans") if f in have), body)
    return body or QFont().family(), display or QFont().family()


def display_font(size_pt: float, weight=QFont.DemiBold) -> QFont:
    f = QFont(_current["display"])
    f.setPointSizeF(size_pt)
    f.setWeight(weight)
    return f


def _palette(p: dict) -> QPalette:
    pal = QPalette()
    c = QColor
    pal.setColor(QPalette.Window, c(p["bg"]))
    pal.setColor(QPalette.WindowText, c(p["ink"]))
    pal.setColor(QPalette.Base, c(p["surface"]))
    pal.setColor(QPalette.AlternateBase, c(p["raised"]))
    pal.setColor(QPalette.Text, c(p["ink"]))
    pal.setColor(QPalette.Button, c(p["surface"]))
    pal.setColor(QPalette.ButtonText, c(p["ink"]))
    pal.setColor(QPalette.Highlight, c(p["accent"]))
    pal.setColor(QPalette.HighlightedText, c(p["on_accent"]))
    pal.setColor(QPalette.ToolTipBase, c(p["ink"]))
    pal.setColor(QPalette.ToolTipText, c(p["surface"]))
    pal.setColor(QPalette.PlaceholderText, c(p["muted"]))
    pal.setColor(QPalette.Disabled, QPalette.Text, c(p["muted"]))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, c(p["muted"]))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, c(p["muted"]))
    return pal


def stylesheet(p: dict, body: str, display: str) -> str:
    return f"""
* {{ font-family: "{body}"; }}
QMainWindow, QDialog {{ background: {p['bg']}; }}
QWidget#workspace {{ background: {p['surface']}; border: 1px solid {p['line']}; border-radius: 10px; }}
QWidget#header {{ background: {p['surface']}; border-bottom: 1px solid {p['line']}; }}
QWidget#rail {{ background: {p['bg']}; }}
QWidget#footer {{ background: {p['surface']}; border-top: 1px solid {p['line']}; border-bottom-left-radius: 10px; border-bottom-right-radius: 10px; }}
QLabel {{ background: transparent; color: {p['ink']}; }}
QLabel[role="title"] {{ font-family: "{display}"; font-size: 20pt; font-weight: 600; }}
QLabel[role="lead"] {{ color: {p['muted']}; font-size: 10.5pt; }}
QLabel[role="h3"] {{ font-family: "{display}"; font-size: 11.5pt; font-weight: 600; }}
QLabel[role="muted"] {{ color: {p['muted']}; }}
QLabel[role="brand"] {{ font-family: "{display}"; font-size: 15pt; font-weight: 700; color: {p['accent']}; }}
QLabel[role="kpi"] {{ font-family: "{display}"; font-size: 24pt; font-weight: 600; }}
QLabel[role="kpiname"] {{ color: {p['muted']}; }}
QLabel[role="hint"] {{ color: {p['muted']}; }}
QFrame[role="rule"] {{ background: {p['line']}; max-height: 1px; min-height: 1px; border: none; }}
QFrame[role="vrule"] {{ background: {p['line']}; max-width: 1px; min-width: 1px; border: none; }}

QLabel[chip="ok"] {{ background: {p['ok_soft']}; color: {p['ok']}; border-radius: 9px; padding: 2px 9px; }}
QLabel[chip="warn"] {{ background: {p['warn_soft']}; color: {p['warn']}; border-radius: 9px; padding: 2px 9px; }}
QLabel[chip="err"] {{ background: {p['err_soft']}; color: {p['err']}; border-radius: 9px; padding: 2px 9px; }}
QLabel[chip="idle"] {{ background: {p['raised']}; color: {p['muted']}; border-radius: 9px; padding: 2px 9px; }}
QLabel[chip="side_L"] {{ background: {p['side_l']}; color: white; border-radius: 4px; padding: 1px 6px; font-weight: 600; }}
QLabel[chip="side_R"] {{ background: {p['side_r']}; color: white; border-radius: 4px; padding: 1px 6px; font-weight: 600; }}
QLabel[chip="side_C"] {{ background: {p['side_c']}; color: white; border-radius: 4px; padding: 1px 6px; font-weight: 600; }}

QFrame[role="banner"][kind="warn"] {{ background: {p['warn_soft']}; border: 1px solid {p['warn']}; border-radius: 8px; }}
QFrame[role="banner"][kind="err"] {{ background: {p['err_soft']}; border: 1px solid {p['err']}; border-radius: 8px; }}
QFrame[role="banner"][kind="info"] {{ background: {p['accent_soft']}; border: 1px solid {p['accent']}; border-radius: 8px; }}
QFrame[role="banner"] QLabel {{ background: transparent; }}

QFrame[role="slot"] {{ background: {p['raised']}; border: 1px dashed {p['line']}; border-radius: 8px; }}
QFrame[role="slot"][filled="true"] {{ background: {p['surface']}; border: 1px solid {p['line']}; }}
QFrame[role="slot"][drag="true"] {{ border: 1px solid {p['accent']}; background: {p['accent_soft']}; }}
QFrame[role="tile"] {{ background: {p['surface']}; border: 1px solid {p['line']}; border-radius: 10px; }}
QFrame[role="tile"]:hover {{ border-color: {p['accent']}; }}

QPushButton {{ background: {p['surface']}; color: {p['ink']}; border: 1px solid {p['line']}; border-radius: 7px; padding: 6px 14px; }}
QPushButton:hover {{ border-color: {p['accent']}; color: {p['accent']}; }}
QPushButton:pressed {{ background: {p['accent_soft']}; }}
QPushButton:disabled {{ color: {p['muted']}; background: {p['raised']}; border-color: {p['line']}; }}
QPushButton:focus {{ border: 2px solid {p['accent']}; padding: 5px 13px; }}
QPushButton[kind="primary"] {{ background: {p['accent']}; color: {p['on_accent']}; border: 1px solid {p['accent']}; font-weight: 600; padding: 8px 20px; }}
QPushButton[kind="primary"]:hover {{ background: {p['accent_hover']}; border-color: {p['accent_hover']}; color: {p['on_accent']}; }}
QPushButton[kind="primary"]:disabled {{ background: {p['raised']}; color: {p['muted']}; border-color: {p['line']}; }}
QPushButton[kind="flat"] {{ background: transparent; border: none; color: {p['muted']}; padding: 6px 10px; }}
QPushButton[kind="flat"]:hover {{ color: {p['accent']}; }}
QPushButton[kind="link"] {{ background: transparent; border: none; color: {p['accent']}; padding: 2px 4px; text-align: left; }}
QPushButton[kind="link"]:hover {{ text-decoration: underline; }}
QPushButton[seg="true"] {{ border-radius: 0; padding: 6px 16px; margin-left: -1px; }}
QPushButton[seg="true"]:checked {{ background: {p['accent']}; color: {p['on_accent']}; border-color: {p['accent']}; }}
QPushButton[seg="first"] {{ border-top-left-radius: 7px; border-bottom-left-radius: 7px; border-top-right-radius: 0; border-bottom-right-radius: 0; padding: 6px 16px; }}
QPushButton[seg="last"] {{ border-top-right-radius: 7px; border-bottom-right-radius: 7px; border-top-left-radius: 0; border-bottom-left-radius: 0; padding: 6px 16px; margin-left: -1px; }}
QPushButton[seg="first"]:checked, QPushButton[seg="last"]:checked {{ background: {p['accent']}; color: {p['on_accent']}; border-color: {p['accent']}; }}
QToolButton[role="fold"] {{ background: transparent; border: none; color: {p['ink']}; font-weight: 600; padding: 4px 2px; }}
QToolButton[role="fold"]:hover {{ color: {p['accent']}; }}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background: {p['surface']}; color: {p['ink']}; border: 1px solid {p['line']}; border-radius: 7px; padding: 5px 8px; selection-background-color: {p['accent']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border: 2px solid {p['accent']}; padding: 4px 7px; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{ background: {p['raised']}; color: {p['muted']}; }}
QComboBox QAbstractItemView {{ background: {p['surface']}; color: {p['ink']}; selection-background-color: {p['accent_soft']}; selection-color: {p['ink']}; border: 1px solid {p['line']}; }}
QCheckBox, QRadioButton {{ spacing: 8px; color: {p['ink']}; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; border: 2px solid {p['muted']}; background: {p['surface']}; }}
QCheckBox::indicator {{ border-radius: 5px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {p['accent']}; }}
QCheckBox::indicator:checked {{ background: {p['accent']}; border-color: {p['accent']}; }}
QRadioButton::indicator:checked {{ background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 {p['accent']}, stop:0.5 {p['accent']}, stop:0.6 {p['surface']}, stop:1 {p['surface']}); border-color: {p['accent']}; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}
QSlider::groove:horizontal {{ height: 4px; background: {p['line']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {p['surface']}; border: 2px solid {p['accent']}; width: 14px; height: 14px; margin: -7px 0; border-radius: 9px; }}

QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ padding: 8px 10px; border-radius: 8px; color: {p['ink']}; }}
QListWidget::item:hover {{ background: {p['raised']}; }}
QListWidget::item:selected {{ background: {p['accent_soft']}; color: {p['ink']}; }}

QTableWidget {{ background: {p['surface']}; alternate-background-color: {p['raised']}; border: 1px solid {p['line']}; border-radius: 8px; gridline-color: {p['line']}; selection-background-color: {p['accent_soft']}; selection-color: {p['ink']}; }}
QHeaderView::section {{ background: {p['raised']}; color: {p['muted']}; border: none; border-bottom: 1px solid {p['line']}; padding: 6px 8px; font-weight: 600; }}
QPlainTextEdit {{ background: {p['surface']}; color: {p['ink']}; border: 1px solid {p['line']}; border-radius: 8px; padding: 6px; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {p['line']}; }}
QTabBar::tab {{ background: transparent; color: {p['muted']}; padding: 8px 16px; border: none; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {p['ink']}; border-bottom: 2px solid {p['accent']}; font-weight: 600; }}
QTabBar::tab:hover {{ color: {p['accent']}; }}

QProgressBar {{ background: {p['raised']}; border: none; border-radius: 4px; max-height: 8px; min-height: 8px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {p['accent']}; border-radius: 4px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p['line']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p['line']}; border-radius: 4px; min-width: 30px; }}
QStatusBar {{ background: {p['bg']}; color: {p['muted']}; }}
QToolTip {{ background: {p['ink']}; color: {p['surface']}; border: none; padding: 4px 8px; }}
"""


def apply(app: QApplication, name: str = "light") -> None:
    """Применяет тему ко всему приложению (можно вызывать повторно для переключения)."""
    from . import charts

    body, display = pick_fonts()
    _current.update(name=name, body=body, display=display)
    p = PALETTES[name]
    app.setStyle("Fusion")
    app.setPalette(_palette(p))
    f = QFont(body)
    f.setPointSizeF(10.0)
    app.setFont(f)
    app.setStyleSheet(stylesheet(p, body, display))
    charts.C_BEFORE, charts.C_AFTER, charts.C_REAR = p["before"], p["accent"], p["rear"]
