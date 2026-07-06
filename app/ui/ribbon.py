"""Obsidian-style vertical icon ribbon bar for navigation.

Replaces the default QTabWidget with a narrow sidebar of icon buttons,
similar to Obsidian's left ribbon.
"""

from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QButtonGroup, QSizePolicy,
)
from PyQt6.QtCore import QSize, pyqtSignal, Qt
from PyQt6.QtGui import QIcon

from app.utils.i18n import tr, get_language, LANG_PL


class RibbonBar(QWidget):
    """Vertical icon sidebar that switches between stacked views."""

    tab_changed = pyqtSignal(int)   # emitted when user clicks a ribbon button

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ribbonBar")
        self.setFixedWidth(48)
        self._buttons: list[QPushButton] = []
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._is_dark = False
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 4, 8)
        layout.setSpacing(4)

        # Resolve icon directory relative to this file:
        #   app/ui/ribbon.py -> ../../resources/icons/
        icon_dir = Path(__file__).resolve().parent.parent.parent / "resources" / "icons"

        # Navigation buttons — try SVG icon file, fall back to unicode character
        nav_defs = [
            ("setup.svg",     "⚙",  "Konfiguracja"),
            ("progress.svg",  "⇄",  "Konwersja"),
            ("preview.svg",   "▶",  "Podgląd"),
            ("search.svg",    "🔍", "Szukaj"),
        ]

        for filename, icon_char, tooltip in nav_defs:
            btn = QPushButton()
            btn.setObjectName("ribbonButton")
            btn.setCheckable(True)
            btn.setToolTip(tooltip)
            btn.setFixedSize(40, 40)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)

            # Load SVG icon if available, fall back to unicode text
            svg_path = icon_dir / filename
            if svg_path.exists():
                icon = QIcon(str(svg_path))
                btn.setIcon(icon)
                btn.setIconSize(QSize(20, 20))
            else:
                btn.setText(icon_char)

            self._group.addButton(btn)
            self._buttons.append(btn)
            layout.addWidget(btn)

        # Spacer pushes action buttons to the bottom
        layout.addStretch()

        # Language toggle button
        self.lang_btn = QPushButton("PL")
        self.lang_btn.setObjectName("ribbonButton")
        self.lang_btn.setCheckable(False)
        self.lang_btn.setFixedSize(40, 40)
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.lang_btn)

        # Theme toggle button at the bottom
        self.theme_btn = QPushButton("☀")  # ☀ sun (shown in dark mode)
        self.theme_btn.setObjectName("ribbonButton")
        self.theme_btn.setCheckable(False)
        self.theme_btn.setToolTip("Przełącz motyw (ciemny / jasny)")
        self.theme_btn.setFixedSize(40, 40)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.theme_btn)

        # Wire signals
        for i, btn in enumerate(self._buttons):
            btn.clicked.connect(lambda checked, idx=i: self.tab_changed.emit(idx))

        # Select the first tab by default (Konfiguracja)
        self._buttons[0].setChecked(True)

        # Apply current language to all translatable strings
        self.retranslate(get_language())

    def set_theme_icon(self, is_dark: bool):
        """Update the theme button icon based on current theme."""
        self._is_dark = is_dark
        self.theme_btn.setText("☀" if is_dark else "☁")  # ☀ or ☁
        self.theme_btn.setToolTip(
            tr("ribbon.toggle_light") if is_dark
            else tr("ribbon.toggle_dark")
        )

    def retranslate(self, lang: str) -> None:
        """Update all translatable UI strings for the given language."""
        # Navigation button tooltips
        nav_keys = ["ribbon.config", "ribbon.conversion",
                     "ribbon.preview", "ribbon.search"]
        for btn, key in zip(self._buttons, nav_keys):
            btn.setToolTip(tr(key, lang))

        # Theme button tooltip
        if self._is_dark:
            self.theme_btn.setToolTip(tr("ribbon.toggle_light", lang))
        else:
            self.theme_btn.setToolTip(tr("ribbon.toggle_dark", lang))

        # Language button
        self.lang_btn.setText("PL" if lang == LANG_PL else "EN")
        self.lang_btn.setToolTip(tr("ribbon.lang", lang))

    def set_current_index(self, idx: int):
        """Programmatically select a ribbon tab."""
        if 0 <= idx < len(self._buttons):
            self._buttons[idx].setChecked(True)
