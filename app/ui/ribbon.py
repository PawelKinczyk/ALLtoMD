"""Obsidian-style vertical icon ribbon bar for navigation."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QButtonGroup,
)
from PyQt6.QtCore import pyqtSignal, Qt

from app.utils.i18n import tr, get_language, LANG_PL, LANG_EN


class RibbonBar(QWidget):
    """Vertical icon sidebar that switches between stacked views."""

    tab_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ribbonBar")
        self.setFixedWidth(52)
        self._buttons: list[QPushButton] = []
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._is_dark = False
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 4, 8)
        layout.setSpacing(4)

        # Navigation buttons
        self._nav_icons = ["⚙", "⇄", "▸", "⌕"]

        for icon_char in self._nav_icons:
            btn = QPushButton(icon_char)
            btn.setObjectName("ribbonButton")
            btn.setCheckable(True)
            btn.setFixedSize(44, 44)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._group.addButton(btn)
            self._buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()

        # Language toggle — shows target language (what you switch TO)
        self.lang_btn = QPushButton()
        self.lang_btn.setObjectName("ribbonActionButton")
        self.lang_btn.setCheckable(False)
        self.lang_btn.setFixedSize(44, 44)
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.lang_btn)

        # Theme toggle
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("ribbonActionButton")
        self.theme_btn.setCheckable(False)
        self.theme_btn.setFixedSize(44, 44)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.theme_btn)

        # Wire signals
        for i, btn in enumerate(self._buttons):
            btn.clicked.connect(lambda checked, idx=i: self.tab_changed.emit(idx))

        self._buttons[0].setChecked(True)
        self.retranslate(get_language())

    def set_theme_icon(self, is_dark: bool):
        """Update theme icon: shows what you'll switch TO."""
        self._is_dark = is_dark
        # Dark mode → show sun (switch to light); Light mode → show moon (switch to dark)
        self.theme_btn.setText("☀" if is_dark else "☾")  # ☀ or ☾

    def retranslate(self, lang: str) -> None:
        """Update translatable strings and language button."""
        nav_keys = ["ribbon.config", "ribbon.conversion",
                     "ribbon.preview", "ribbon.search"]
        for btn, key in zip(self._buttons, nav_keys):
            btn.setToolTip(tr(key, lang))

        # Theme tooltip
        self.theme_btn.setToolTip(
            tr("ribbon.toggle_light" if self._is_dark else "ribbon.toggle_dark", lang)
        )

        # Language button — shows language you switch TO (opposite of current)
        target = LANG_EN if lang == LANG_PL else LANG_PL
        self.lang_btn.setText(target.upper())   # "EN" or "PL"
        self.lang_btn.setToolTip(tr("ribbon.lang", lang))

    def set_current_index(self, idx: int):
        if 0 <= idx < len(self._buttons):
            self._buttons[idx].setChecked(True)
