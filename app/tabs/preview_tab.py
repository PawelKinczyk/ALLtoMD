"""Preview tab — shows generated Markdown for a single file before full conversion."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTextEdit, QPushButton, QHBoxLayout,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QTextCharFormat, QTextCursor, QColor


class PreviewTab(QWidget):
    """Displays a preview of the generated Markdown for a single file."""

    def __init__(self):
        super().__init__()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # Header
        header_row = QHBoxLayout()
        self.title_label = QLabel("Podgląd Markdown")
        self.title_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        header_row.addWidget(self.title_label)
        header_row.addStretch()

        self.back_btn = QPushButton("◀ Powrót do konwersji")
        self.back_btn.setToolTip("Wróć do listy plików")
        header_row.addWidget(self.back_btn)
        layout.addLayout(header_row)

        # Info label
        self.info_label = QLabel("")
        self.info_label.setStyleSheet("color: #999; font-size: 12px;")
        layout.addWidget(self.info_label)

        # Preview text area
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setFontFamily("Consolas")
        self.text_edit.setFontPointSize(11)
        layout.addWidget(self.text_edit)

    def show_loading(self, source_name: str):
        self.title_label.setText(f"Podgląd: {source_name}")
        self.info_label.setText("Konwertowanie…")
        self.text_edit.setPlainText("Trwa generowanie podglądu…")

    def show_preview(self, markdown_text: str, source_name: str):
        self.title_label.setText(f"Podgląd: {source_name}")
        self.info_label.setText(
            "To jest podgląd pojedynczego pliku. Wróć do konwersji, aby zapisać wszystkie pliki."
        )

        # Render with syntax coloring: grey for frontmatter, white for body
        self.text_edit.clear()
        cursor = self.text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)

        # Detect frontmatter block
        if markdown_text.startswith("---"):
            end_idx = markdown_text.find("---", 3)
            if end_idx != -1:
                end_idx += 3
                # Frontmatter in grey
                fm_fmt = QTextCharFormat()
                fm_fmt.setForeground(QColor("#999999"))
                fm_fmt.setFontItalic(True)
                cursor.insertText(markdown_text[:end_idx], fm_fmt)

                # Rest in normal colour
                body_fmt = QTextCharFormat()
                body_fmt.setForeground(QColor("#dadada"))
                cursor.insertText(markdown_text[end_idx:], body_fmt)
            else:
                self.text_edit.setPlainText(markdown_text)
        else:
            self.text_edit.setPlainText(markdown_text)

    def show_error(self, error: str):
        self.title_label.setText("Błąd podglądu")
        self.info_label.setText("")
        self.text_edit.setPlainText(f"[Błąd generowania podglądu]\n\n{error}")
