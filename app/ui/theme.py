"""Obsidian-inspired QSS themes for AllTOMd.

Provides ``apply_theme(app, theme_name)`` that sets a complete QSS stylesheet.
Theme preference is persisted in QSettings.
"""

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QSettings

# -- Palette ------------------------------------------------------------
# Dark theme
DARK_BG = "#1e1e1e"
DARK_BG_DEEP = "#161616"
DARK_BG_WIDGET = "#202020"
DARK_BORDER = "#333333"
DARK_TEXT = "#dadada"
DARK_TEXT_SECONDARY = "#999999"
DARK_ACCENT = "#7f6df2"
DARK_ACCENT_HOVER = "#9b8ef5"
DARK_ERROR = "#ff4444"
DARK_WARN = "#ffaa00"
DARK_OK = "#00cc44"
DARK_SELECTION = "#3a3a3a"
DARK_RIBBON_BG = "#141414"
DARK_RIBBON_HOVER = "#2a2a2a"
DARK_RIBBON_ICON = "#777777"
DARK_RIBBON_ACTION_ICON = "#888888"

# Light theme
LIGHT_BG = "#ffffff"
LIGHT_BG_DEEP = "#f5f5f5"
LIGHT_BG_WIDGET = "#fafafa"
LIGHT_BORDER = "#cccccc"
LIGHT_TEXT = "#333333"
LIGHT_TEXT_SECONDARY = "#777777"
LIGHT_ACCENT = "#6c31f5"
LIGHT_ACCENT_HOVER = "#845ef7"
LIGHT_ERROR = "#d32f2f"
LIGHT_WARN = "#e67e00"
LIGHT_OK = "#2e7d32"
LIGHT_SELECTION = "#e8e0ff"
LIGHT_RIBBON_BG = "#f0f0f0"
LIGHT_RIBBON_HOVER = "#e0e0e0"
LIGHT_RIBBON_ICON = "#888888"
LIGHT_RIBBON_ACTION_ICON = "#777777"

RADIUS = "6px"
RADIUS_SM = "4px"

# -- QSS templates ------------------------------------------------------

_OBSIDIAN_DARK_QSS = f"""
/* === AllTOMd - Obsidian Dark Theme === */

/* -- Ribbon Bar -- */
QWidget#ribbonBar {{
    background-color: {DARK_RIBBON_BG};
    border-right: 1px solid {DARK_BORDER};
}}
#ribbonButton {{
    background: transparent;
    border: none;
    border-radius: {RADIUS};
    color: {DARK_RIBBON_ICON};
    font-size: 18px;
    font-weight: bold;
}}
#ribbonButton:hover {{
    background-color: {DARK_RIBBON_HOVER};
    color: {DARK_ACCENT};
}}
#ribbonButton:checked {{
    background-color: {DARK_ACCENT};
    color: white;
}}
#ribbonActionButton {{
    background: transparent;
    border: none;
    border-radius: {RADIUS};
    color: {DARK_RIBBON_ACTION_ICON};
    font-size: 13px;
    font-weight: bold;
}}
#ribbonActionButton:hover {{
    background-color: {DARK_RIBBON_HOVER};
    color: {DARK_ACCENT};
}}
#ribbonActionButton:hover {{
    background-color: {DARK_RIBBON_HOVER};
    color: {DARK_ACCENT};
}}

QMainWindow {{
    background-color: {DARK_BG};
}}
QWidget {{
    color: {DARK_TEXT};
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}}

/* -- ScrollArea -- */
QScrollArea {{
    border: none;
    background: transparent;
}}

/* -- GroupBox -- */
QGroupBox {{
    background-color: {DARK_BG_WIDGET};
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS};
    margin-top: 14px;
    padding: 14px 10px 10px 10px;
    font-weight: bold;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {DARK_ACCENT};
}}

/* -- Buttons -- */
QPushButton {{
    background-color: {DARK_BG_WIDGET};
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS};
    padding: 6px 16px;
    color: {DARK_TEXT};
    min-height: 20px;
}}
QPushButton:hover {{
    background-color: {DARK_SELECTION};
    border-color: {DARK_ACCENT};
}}
QPushButton:pressed {{
    background-color: {DARK_ACCENT};
    color: #ffffff;
}}
QPushButton:disabled {{
    color: {DARK_TEXT_SECONDARY};
    background-color: {DARK_BG_DEEP};
}}
QPushButton:checked {{
    background-color: {DARK_ACCENT};
    color: #ffffff;
}}

/* -- LineEdit -- */
QLineEdit {{
    background-color: {DARK_BG_DEEP};
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS_SM};
    padding: 5px 8px;
    color: {DARK_TEXT};
    selection-background-color: {DARK_ACCENT};
}}
QLineEdit:focus {{
    border-color: {DARK_ACCENT};
}}

/* -- ComboBox -- */
QComboBox {{
    background-color: {DARK_BG_DEEP};
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS_SM};
    padding: 5px 8px;
    color: {DARK_TEXT};
    min-width: 80px;
}}
QComboBox:hover {{ border-color: {DARK_ACCENT}; }}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background-color: {DARK_BG_WIDGET};
    border: 1px solid {DARK_BORDER};
    selection-background-color: {DARK_ACCENT};
    color: {DARK_TEXT};
}}

/* -- CheckBox -- */
QCheckBox {{
    spacing: 8px;
    color: {DARK_TEXT};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {DARK_BORDER};
    border-radius: 3px;
    background-color: {DARK_BG_DEEP};
}}
QCheckBox::indicator:checked {{
    background-color: {DARK_ACCENT};
    border-color: {DARK_ACCENT};
}}

/* -- TableWidget -- */
QTableWidget, QTreeWidget {{
    background-color: {DARK_BG_DEEP};
    alternate-background-color: #1c1c1c;
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS_SM};
    gridline-color: transparent;
    selection-background-color: {DARK_SELECTION};
    outline: none;
}}
QTableWidget::item, QTreeWidget::item {{
    padding: 5px 6px;
    border: none;
}}
QTreeWidget::item:hover {{
    background-color: #2a2a2a;
}}
QTreeWidget::indicator {{
    width: 18px;
    height: 18px;
    border: 2px solid {DARK_ACCENT};
    border-radius: 3px;
    background-color: transparent;
}}
QTreeWidget::indicator:checked {{
    background-color: {DARK_ACCENT};
    border-color: {DARK_ACCENT_HOVER};
}}
QTreeWidget::indicator:unchecked {{
    background-color: transparent;
}}
QTreeWidget::indicator:hover {{
    border-color: {DARK_ACCENT_HOVER};
}}
QTreeWidget::item:selected {{
    background-color: {DARK_SELECTION};
    color: {DARK_TEXT};
}}
QHeaderView::section {{
    background-color: #1c1c1c;
    border: none;
    border-bottom: 2px solid {DARK_BORDER};
    padding: 6px 8px;
    font-weight: bold;
    color: {DARK_TEXT_SECONDARY};
    font-size: 12px;
}}

/* -- ProgressBar -- */
QProgressBar {{
    background-color: {DARK_BG_DEEP};
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS_SM};
    text-align: center;
    color: {DARK_TEXT};
    min-height: 18px;
}}
QProgressBar::chunk {{
    background-color: {DARK_ACCENT};
    border-radius: {RADIUS_SM};
}}

/* -- TextEdit (log, preview) -- */
QTextEdit {{
    background-color: {DARK_BG_DEEP};
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS_SM};
    padding: 8px;
    color: {DARK_TEXT};
    font-family: "Consolas", "Cascadia Code", monospace;
    font-size: 12px;
    selection-background-color: {DARK_ACCENT};
}}

/* -- StatusBar -- */
QStatusBar {{
    background-color: {DARK_BG_DEEP};
    border-top: 1px solid {DARK_BORDER};
    color: {DARK_TEXT_SECONDARY};
    padding: 2px 8px;
}}

/* -- TabWidget (fallback, when ribbon is not used) -- */
QTabWidget::pane {{
    border: 1px solid {DARK_BORDER};
    background: {DARK_BG};
}}
QTabBar::tab {{
    background: {DARK_BG_DEEP};
    border: 1px solid {DARK_BORDER};
    border-bottom: none;
    border-top-left-radius: {RADIUS_SM};
    border-top-right-radius: {RADIUS_SM};
    padding: 6px 16px;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background: {DARK_BG};
    border-bottom: 2px solid {DARK_ACCENT};
}}
QTabBar::tab:hover:!selected {{
    background: {DARK_SELECTION};
}}

/* -- ScrollBar -- */
QScrollBar:vertical {{
    background: {DARK_BG_DEEP};
    width: 10px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical {{
    background: {DARK_BORDER};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: {DARK_TEXT_SECONDARY};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: {DARK_BG_DEEP};
    height: 10px;
    border-radius: 5px;
}}
QScrollBar::handle:horizontal {{
    background: {DARK_BORDER};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {DARK_TEXT_SECONDARY};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* -- ToolTip -- */
QToolTip {{
    background-color: {DARK_BG_WIDGET};
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS_SM};
    padding: 4px 8px;
    color: {DARK_TEXT};
}}

/* -- Splitter -- */
QSplitter::handle {{
    background-color: {DARK_BORDER};
}}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}

/* -- Menu -- */
QMenu {{
    background-color: {DARK_BG_WIDGET};
    border: 1px solid {DARK_BORDER};
    border-radius: {RADIUS_SM};
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 24px;
    border-radius: 3px;
}}
QMenu::item:selected {{
    background-color: {DARK_ACCENT};
}}
"""

_OBSIDIAN_LIGHT_QSS = f"""
/* === AllTOMd - Obsidian Light Theme === */

/* -- Ribbon Bar -- */
QWidget#ribbonBar {{
    background-color: {LIGHT_RIBBON_BG};
    border-right: 1px solid {LIGHT_BORDER};
}}
#ribbonButton {{
    background: transparent;
    border: none;
    border-radius: {RADIUS};
    color: {LIGHT_RIBBON_ICON};
    font-size: 18px;
    font-weight: bold;
}}
#ribbonButton:hover {{
    background-color: {LIGHT_RIBBON_HOVER};
    color: {LIGHT_ACCENT};
}}
#ribbonButton:checked {{
    background-color: {LIGHT_ACCENT};
    color: white;
}}
#ribbonActionButton {{
    background: transparent;
    border: none;
    border-radius: {RADIUS};
    color: {LIGHT_RIBBON_ACTION_ICON};
    font-size: 13px;
    font-weight: bold;
}}
#ribbonActionButton:hover {{
    background-color: {LIGHT_RIBBON_HOVER};
    color: {LIGHT_ACCENT};
}}
#ribbonActionButton:hover {{
    background-color: {LIGHT_RIBBON_HOVER};
    color: {LIGHT_ACCENT};
}}

QMainWindow {{
    background-color: {LIGHT_BG};
}}
QWidget {{
    color: {LIGHT_TEXT};
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}}

QScrollArea {{ border: none; background: transparent; }}

QGroupBox {{
    background-color: {LIGHT_BG_WIDGET};
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS};
    margin-top: 14px;
    padding: 14px 10px 10px 10px;
    font-weight: bold;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {LIGHT_ACCENT};
}}

QPushButton {{
    background-color: {LIGHT_BG_WIDGET};
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS};
    padding: 6px 16px;
    color: {LIGHT_TEXT};
    min-height: 20px;
}}
QPushButton:hover {{
    background-color: {LIGHT_SELECTION};
    border-color: {LIGHT_ACCENT};
}}
QPushButton:pressed {{
    background-color: {LIGHT_ACCENT};
    color: #ffffff;
}}
QPushButton:disabled {{
    color: {LIGHT_TEXT_SECONDARY};
    background-color: {LIGHT_BG_DEEP};
}}
QPushButton:checked {{
    background-color: {LIGHT_ACCENT};
    color: #ffffff;
}}

QLineEdit {{
    background-color: {LIGHT_BG};
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS_SM};
    padding: 5px 8px;
    color: {LIGHT_TEXT};
    selection-background-color: {LIGHT_ACCENT};
}}
QLineEdit:focus {{ border-color: {LIGHT_ACCENT}; }}

QComboBox {{
    background-color: {LIGHT_BG};
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS_SM};
    padding: 5px 8px;
    color: {LIGHT_TEXT};
    min-width: 80px;
}}
QComboBox:hover {{ border-color: {LIGHT_ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background-color: {LIGHT_BG};
    border: 1px solid {LIGHT_BORDER};
    selection-background-color: {LIGHT_ACCENT};
    color: {LIGHT_TEXT};
}}

QCheckBox {{ spacing: 8px; color: {LIGHT_TEXT}; }}
QCheckBox::indicator {{
    width: 16px; height: 16px;
    border: 1px solid {LIGHT_BORDER};
    border-radius: 3px;
    background-color: {LIGHT_BG};
}}
QCheckBox::indicator:checked {{
    background-color: {LIGHT_ACCENT};
    border-color: {LIGHT_ACCENT};
}}

QTableWidget, QTreeWidget {{
    background-color: {LIGHT_BG};
    alternate-background-color: #f0f0f0;
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS_SM};
    gridline-color: transparent;
    selection-background-color: {LIGHT_SELECTION};
    outline: none;
}}
QTableWidget::item, QTreeWidget::item {{ padding: 5px 6px; border: none; }}
QTreeWidget::item:hover {{ background-color: #e8e8e8; }}
QTreeWidget::indicator {{
    width: 18px;
    height: 18px;
    border: 2px solid {LIGHT_ACCENT};
    border-radius: 3px;
    background-color: transparent;
}}
QTreeWidget::indicator:checked {{
    background-color: {LIGHT_ACCENT};
    border-color: {LIGHT_ACCENT_HOVER};
}}
QTreeWidget::indicator:unchecked {{
    background-color: transparent;
}}
QTreeWidget::indicator:hover {{
    border-color: {LIGHT_ACCENT_HOVER};
}}
QTreeWidget::item:selected {{ background-color: {LIGHT_SELECTION}; color: {LIGHT_TEXT}; }}
QHeaderView::section {{
    background-color: #f0f0f0;
    border: none;
    border-bottom: 2px solid {LIGHT_BORDER};
    padding: 6px 8px;
    font-weight: bold;
    color: {LIGHT_TEXT_SECONDARY};
    font-size: 12px;
}}

QProgressBar {{
    background-color: {LIGHT_BG};
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS_SM};
    text-align: center;
    color: {LIGHT_TEXT};
    min-height: 18px;
}}
QProgressBar::chunk {{
    background-color: {LIGHT_ACCENT};
    border-radius: {RADIUS_SM};
}}

QTextEdit {{
    background-color: {LIGHT_BG};
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS_SM};
    padding: 8px;
    color: {LIGHT_TEXT};
    font-family: "Consolas", "Cascadia Code", monospace;
    font-size: 12px;
    selection-background-color: {LIGHT_ACCENT};
}}

QStatusBar {{
    background-color: {LIGHT_BG_DEEP};
    border-top: 1px solid {LIGHT_BORDER};
    color: {LIGHT_TEXT_SECONDARY};
    padding: 2px 8px;
}}

QTabWidget::pane {{ border: 1px solid {LIGHT_BORDER}; background: {LIGHT_BG}; }}
QTabBar::tab {{
    background: {LIGHT_BG_DEEP};
    border: 1px solid {LIGHT_BORDER};
    border-bottom: none;
    border-top-left-radius: {RADIUS_SM};
    border-top-right-radius: {RADIUS_SM};
    padding: 6px 16px;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background: {LIGHT_BG};
    border-bottom: 2px solid {LIGHT_ACCENT};
}}
QTabBar::tab:hover:!selected {{ background: {LIGHT_SELECTION}; }}

QScrollBar:vertical {{
    background: {LIGHT_BG_DEEP};
    width: 10px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical {{
    background: {LIGHT_BORDER};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {LIGHT_TEXT_SECONDARY}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: {LIGHT_BG_DEEP};
    height: 10px;
    border-radius: 5px;
}}
QScrollBar::handle:horizontal {{
    background: {LIGHT_BORDER};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{ background: {LIGHT_TEXT_SECONDARY}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

QToolTip {{
    background-color: {LIGHT_BG};
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS_SM};
    padding: 4px 8px;
    color: {LIGHT_TEXT};
}}

QSplitter::handle {{ background-color: {LIGHT_BORDER}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}

QMenu {{
    background-color: {LIGHT_BG};
    border: 1px solid {LIGHT_BORDER};
    border-radius: {RADIUS_SM};
    padding: 4px;
}}
QMenu::item {{ padding: 6px 24px; border-radius: 3px; }}
QMenu::item:selected {{ background-color: {LIGHT_ACCENT}; color: #ffffff; }}
"""

THEME_QSS = {
    "dark": _OBSIDIAN_DARK_QSS,
    "light": _OBSIDIAN_LIGHT_QSS,
}


def get_theme() -> str:
    """Read the persisted theme preference. Returns 'dark' or 'light'."""
    s = QSettings("AllTOMd", "AllTOMd")
    return s.value("theme", "dark")


def set_theme(theme_name: str):
    """Persist the theme preference."""
    s = QSettings("AllTOMd", "AllTOMd")
    s.setValue("theme", theme_name)


def apply_theme(app: QApplication, theme_name: str | None = None):
    """Apply a QSS theme to the application.

    Args:
        app: The QApplication instance.
        theme_name: ``'dark'`` or ``'light'``. If ``None``, reads from QSettings.
    """
    if theme_name is None:
        theme_name = get_theme()
    app.setStyle("Fusion")
    qss = THEME_QSS.get(theme_name, _OBSIDIAN_DARK_QSS)
    app.setStyleSheet(qss)
