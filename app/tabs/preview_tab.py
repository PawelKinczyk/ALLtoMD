"""Preview tab — shows generated Markdown for a single file before full conversion."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTextEdit, QPushButton, QHBoxLayout,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QTextCharFormat, QTextCursor, QColor

from app.utils.i18n import tr, get_language


class PreviewTab(QWidget):
    """Displays a preview of the generated Markdown for a single file."""

    def __init__(self):
        super().__init__()
        self._lang = get_language()
        self._build_ui()

    def _build_ui(self):
        L = self._lang
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        # Header
        header_row = QHBoxLayout()
        self.title_label = QLabel(tr("preview.title", L))
        self.title_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        header_row.addWidget(self.title_label)
        header_row.addStretch()

        self.back_btn = QPushButton(tr("preview.back", L))
        self.back_btn.setToolTip(tr("preview.back_tooltip", L))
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

    def retranslate(self, lang: str) -> None:
        """Update all UI strings to the given language."""
        self._lang = lang
        L = lang
        self.title_label.setText(tr("preview.title", L))
        self.back_btn.setText(tr("preview.back", L))
        self.back_btn.setToolTip(tr("preview.back_tooltip", L))

    def show_loading(self, source_name: str):
        L = self._lang
        self.title_label.setText(tr("preview.preview_of", L).format(source_name))
        self.info_label.setText(tr("preview.converting", L))
        self.text_edit.setPlainText(tr("preview.generating", L))

    def show_preview(self, markdown_text: str, source_name: str):
        L = self._lang
        self.title_label.setText(tr("preview.preview_of", L).format(source_name))
        self.info_label.setText(tr("preview.info", L))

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
        L = self._lang
        self.title_label.setText(tr("preview.error_title", L))
        self.info_label.setText("")
        self.text_edit.setPlainText(f"{tr('preview.error_prefix', L)}\n\n{error}")
