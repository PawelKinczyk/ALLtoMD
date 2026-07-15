"""Obsidian-style vertical icon ribbon bar with Lucide SVG icons."""

from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QButtonGroup,
)
from PyQt6.QtCore import pyqtSignal, Qt, QSize, QSettings
from PyQt6.QtGui import QIcon, QPixmap, QPainter
from PyQt6.QtSvg import QSvgRenderer

from app.utils.i18n import tr, get_language, LANG_PL, LANG_EN

_ICONS_DIR = Path(__file__).resolve().parent.parent.parent / "resources" / "icons"

# Navigation icon file names (without .svg extension)
_NAV_ICON_NAMES = ["settings", "arrow-left-right", "eye", "search"]

# Theme stroke colors for Lucide icons
_NAV_ICON_COLOR_DARK = "#888888"
_NAV_ICON_COLOR_LIGHT = "#777777"
_ACTION_ICON_COLOR_DARK = "#999999"
_ACTION_ICON_COLOR_LIGHT = "#666666"

_ICON_SIZE = 24         # px, rendered into the pixmap
_BUTTON_ICON_SIZE = 24  # px, QIcon display size on button


def _load_svg(name: str, stroke_color: str) -> QIcon:
    """Load an SVG icon, replace ``currentColor`` with *stroke_color*,
    render to a QPixmap, and return a QIcon."""
    svg_path = _ICONS_DIR / f"{name}.svg"
    svg_data = svg_path.read_text(encoding="utf-8")
    svg_data = svg_data.replace('stroke="currentColor"', f'stroke="{stroke_color}"')

    renderer = QSvgRenderer(svg_data.encode("utf-8"))
    pixmap = QPixmap(_ICON_SIZE, _ICON_SIZE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()

    return QIcon(pixmap)


class RibbonBar(QWidget):
    """Vertical icon sidebar that switches between stacked views."""

    tab_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ribbonBar")
        self.setFixedWidth(60)
        self._buttons: list[QPushButton] = []
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)

        # Read persisted theme so icons render correctly from the start
        s = QSettings("AllTOMd", "AllTOMd")
        self._is_dark = s.value("theme", "dark") == "dark"

        self._build_ui()

    # ------------------------------------------------------------------ #
    #  UI Construction
    # ------------------------------------------------------------------ #

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 4, 8)
        layout.setSpacing(4)

        for name in _NAV_ICON_NAMES:
            btn = QPushButton()
            btn.setObjectName("ribbonButton")
            btn.setCheckable(True)
            btn.setFixedSize(48, 48)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._group.addButton(btn)
            self._buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()

        # Language toggle — shows target language (what you switch TO)
        self.lang_btn = QPushButton()
        self.lang_btn.setObjectName("ribbonActionButton")
        self.lang_btn.setCheckable(False)
        self.lang_btn.setFixedSize(48, 48)
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.lang_btn)

        # Theme toggle
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("ribbonActionButton")
        self.theme_btn.setCheckable(False)
        self.theme_btn.setFixedSize(48, 48)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.theme_btn)

        # Wire navigation signals
        for i, btn in enumerate(self._buttons):
            btn.clicked.connect(lambda checked, idx=i: self.tab_changed.emit(idx))

        self._buttons[0].setChecked(True)

        # Load icons with default (dark) theme
        self._reload_icons()
        self.retranslate(get_language())

    # ------------------------------------------------------------------ #
    #  Icon management
    # ------------------------------------------------------------------ #

    def _reload_icons(self):
        """(Re)load all SVG icons using the current theme colours."""
        nav_color = _NAV_ICON_COLOR_DARK if self._is_dark else _NAV_ICON_COLOR_LIGHT
        action_color = _ACTION_ICON_COLOR_DARK if self._is_dark else _ACTION_ICON_COLOR_LIGHT

        for btn, name in zip(self._buttons, _NAV_ICON_NAMES):
            icon = _load_svg(name, nav_color)
            btn.setIcon(icon)
            btn.setIconSize(QSize(_BUTTON_ICON_SIZE, _BUTTON_ICON_SIZE))

        # Theme toggle: sun in dark mode (switch to light), moon in light mode
        theme_icon_name = "sun" if self._is_dark else "moon"
        self.theme_btn.setIcon(_load_svg(theme_icon_name, action_color))
        self.theme_btn.setIconSize(QSize(_BUTTON_ICON_SIZE, _BUTTON_ICON_SIZE))

        # Language toggle — text is clearest (EN / PL)
        lang = get_language()
        target = LANG_EN if lang == LANG_PL else LANG_PL
        self.lang_btn.setText(target.upper())

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #

    def set_theme_icon(self, is_dark: bool):
        """Update theme icon and reload all icons for the new theme."""
        self._is_dark = is_dark
        self._reload_icons()

    def retranslate(self, lang: str) -> None:
        """Update tooltips and language button text."""
        nav_keys = ["ribbon.config", "ribbon.conversion",
                     "ribbon.preview", "ribbon.search"]
        for btn, key in zip(self._buttons, nav_keys):
            btn.setToolTip(tr(key, lang))

        # Theme tooltip
        self.theme_btn.setToolTip(
            tr("ribbon.toggle_light" if self._is_dark else "ribbon.toggle_dark", lang)
        )

        # Language button — text is clearest
        target = LANG_EN if lang == LANG_PL else LANG_PL
        self.lang_btn.setText(target.upper())
        self.lang_btn.setToolTip(tr("ribbon.lang", lang))

    def set_current_index(self, idx: int):
        if 0 <= idx < len(self._buttons):
            self._buttons[idx].setChecked(True)
