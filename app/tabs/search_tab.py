"""Full-text search tab with grep backend and Python rglob fallback."""

import subprocess
from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QTextEdit, QApplication,
)
from PyQt6.QtCore import QSettings

from app.utils.i18n import tr, get_language


class SearchTab(QWidget):
    """Full-text search across converted Markdown files.

    Attempts ``grep -rnl`` via subprocess first; falls back to a pure-Python
    walk using ``Path.rglob`` + ``read_text`` + ``find`` when grep is
    unavailable (e.g. on Windows without Git Bash in PATH).
    """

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

        results = self._search_with_grep(query, output_dir)

        if not results:
            self.info_label.setText(tr("search.no_results", L))
        else:
            self.info_label.setText(
                tr("search.results_count", L).format(len(results))
            )
            self.results_text.setPlainText("\n".join(results))

    def _search_with_grep(self, query: str, output_dir: Path) -> list[str]:
        """Try ``grep -rnl`` first, fall back to Python rglob on failure."""
        try:
            result = subprocess.run(
                ["grep", "-rnl", query, str(output_dir)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                return [
                    line.strip()
                    for line in result.stdout.splitlines()
                    if line.strip()
                ]
            if result.returncode == 1:
                return []   # no matches
            # Any other exit code → grep error; fall through to Python path
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

        return self._search_python(query, output_dir)

    # ------------------------------------------------------------------ #
    #  Python fallback
    # ------------------------------------------------------------------ #

    def _search_python(self, query: str, output_dir: Path) -> list[str]:
        """Pure-Python fallback: walk all files and search case-insensitively."""
        results: list[str] = []
        query_lower = query.lower()
        for fpath in sorted(output_dir.rglob("*")):
            if not fpath.is_file():
                continue
            try:
                text = fpath.read_text(encoding="utf-8", errors="replace")
                if query_lower in text.lower():
                    results.append(str(fpath))
            except Exception:
                continue
        return results
