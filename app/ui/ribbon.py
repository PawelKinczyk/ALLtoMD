"""Obsidian-style vertical icon ribbon bar for navigation.

Replaces the default QTabWidget with a narrow sidebar of icon buttons,
similar to Obsidian's left ribbon.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QButtonGroup, QSizePolicy,
)
from PyQt6.QtCore import pyqtSignal, Qt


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
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 4, 8)
        layout.setSpacing(4)

        # Navigation buttons — using Unicode glyphs so we avoid icon dependencies
        nav_defs = [
            ("⚙",  "Konfiguracja"),   # ⚙ gear
            ("⇄",  "Konwersja"),      # ⇄ arrows
            ("▶",  "Podgląd"),        # ▶ preview
            ("🔍", "Szukaj"),         # 🔍 search
        ]

        for icon_char, tooltip in nav_defs:
            btn = QPushButton(icon_char)
            btn.setObjectName("ribbonButton")
            btn.setCheckable(True)
            btn.setToolTip(tooltip)
            btn.setFixedSize(40, 40)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._group.addButton(btn)
            self._buttons.append(btn)
            layout.addWidget(btn)

        # Spacer pushes theme button to the bottom
        layout.addStretch()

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

        # Select the second tab by default (Konwersja is the main work area,
        # but Konfiguracja is where users start — select index 0)
        self._buttons[0].setChecked(True)

    def set_theme_icon(self, is_dark: bool):
        """Update the theme button icon based on current theme."""
        self.theme_btn.setText("☀" if is_dark else "☁")  # ☀ or ☁
        self.theme_btn.setToolTip(
            "Przełącz na jasny motyw" if is_dark
            else "Przełącz na ciemny motyw"
        )

    def set_current_index(self, idx: int):
        """Programmatically select a ribbon tab."""
        if 0 <= idx < len(self._buttons):
            self._buttons[idx].setChecked(True)
