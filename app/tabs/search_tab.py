"""Full-text search tab — thin UI over app.core.search."""

from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QTextEdit, QApplication,
)
from PyQt6.QtCore import QSettings

from app.core.search import search_vault
from app.utils.i18n import tr, get_language


class SearchTab(QWidget):
    """Full-text search across converted Markdown files (grep + Python fallback)."""

    def __init__(self):
        super().__init__()
        self._settings = QSettings("AllTOMd", "AllTOMd")
        self._lang = get_language()
        self._build_ui()

    # ------------------------------------------------------------------ #
    #  UI construction
    # ------------------------------------------------------------------ #

    def _build_ui(self):
        L = self._lang
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # Header
        self.header = QLabel(tr("search.title", L))
        self.header.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(self.header)

        # Search row: query input + button
        search_row = QHBoxLayout()
        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText(tr("search.placeholder", L))
        self.query_edit.returnPressed.connect(self._do_search)
        search_row.addWidget(self.query_edit, 1)

        self.search_btn = QPushButton(tr("search.button", L))
        self.search_btn.clicked.connect(self._do_search)
        search_row.addWidget(self.search_btn)
        layout.addLayout(search_row)

        # Info label
        self.info_label = QLabel("")
        self.info_label.setStyleSheet("color: #999; font-size: 12px;")
        layout.addWidget(self.info_label)

        # Results area
        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setFontFamily("Consolas")
        self.results_text.setFontPointSize(11)
        layout.addWidget(self.results_text)

    def retranslate(self, lang: str) -> None:
        """Update all UI strings to the given language."""
        self._lang = lang
        L = lang
        self.header.setText(tr("search.title", L))
        self.query_edit.setPlaceholderText(tr("search.placeholder", L))
        self.search_btn.setText(tr("search.button", L))

    # ------------------------------------------------------------------ #
    #  Search
    # ------------------------------------------------------------------ #

    def _do_search(self):
        L = self._lang
        query = self.query_edit.text().strip()
        if not query:
            self.info_label.setText(tr("search.enter_query", L))
            self.results_text.clear()
            return

        output_dir_str = self._settings.value("output_dir", "")
        if not output_dir_str:
            self.info_label.setText(tr("search.no_output_dir", L))
            self.results_text.clear()
            return

        output_dir = Path(output_dir_str)
        if not output_dir.is_dir():
            self.info_label.setText(tr("search.output_not_exist", L))
            self.results_text.clear()
            return

        self.info_label.setText(tr("search.searching", L))
        self.results_text.clear()
        QApplication.processEvents()   # allow the UI to repaint

        results = search_vault(query, output_dir)

        if not results:
            self.info_label.setText(tr("search.no_results", L))
        else:
            self.info_label.setText(
                tr("search.results_count", L).format(len(results))
            )
            self.results_text.setPlainText("\n".join(results))

