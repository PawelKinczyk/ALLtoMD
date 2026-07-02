from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QProgressBar, QTextEdit,
)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor

from app.models.file_item import FileItem, DrawingMode


class ProgressTab(QWidget):
    convert_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # Summary bar
        self.summary_label = QLabel("Gotowy do konwersji.")
        layout.addWidget(self.summary_label)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        # Current file label
        self.current_label = QLabel("")
        self.current_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.current_label)

        # Log
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setFontFamily("Consolas")
        layout.addWidget(self.log_edit)

        # Buttons
        btn_row = QHBoxLayout()
        self.start_btn = QPushButton("Rozpocznij konwersję")
        self.start_btn.setMinimumHeight(40)
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self.convert_requested)
        self.clear_btn = QPushButton("Wyczyść log")
        self.clear_btn.clicked.connect(self.log_edit.clear)
        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.clear_btn)
        layout.addLayout(btn_row)

    def set_summary(self, items: list[FileItem]):
        total = len(items)
        large = sum(1 for i in items if i.is_large_format)
        self.summary_label.setText(
            f"Znaleziono {total} plików, w tym {large} rysunków wielkoformatowych."
        )
        self.start_btn.setEnabled(total > 0)
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(0)

    def update_progress(self, current: int, total: int, filename: str):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
        self.current_label.setText(f"[{current}/{total}] {filename}")

    def append_log(self, message: str, level: str = "info"):
        cursor = self.log_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        fmt = QTextCharFormat()
        colors = {"info": "#00cc44", "warn": "#ffaa00", "error": "#ff4444"}
        fmt.setForeground(QColor(colors.get(level, "#ffffff")))
        cursor.setCharFormat(fmt)
        cursor.insertText(message + "\n")
        self.log_edit.setTextCursor(cursor)
        self.log_edit.ensureCursorVisible()

    def on_finished(self):
        self.current_label.setText("Konwersja zakończona.")
        self.start_btn.setEnabled(False)
        self.append_log("=== Konwersja zakończona ===", "info")

    def reset(self):
        self.start_btn.setEnabled(False)
        self.progress_bar.setValue(0)
        self.current_label.setText("")
