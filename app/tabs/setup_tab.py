from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QLineEdit, QPushButton, QFileDialog,
    QComboBox, QCheckBox, QFormLayout,
)
from PyQt6.QtCore import pyqtSignal


class SetupTab(QWidget):
    scan_requested = pyqtSignal(Path)

    def __init__(self):
        super().__init__()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # --- Source folder ---
        src_group = QGroupBox("Folder źródłowy")
        src_layout = QHBoxLayout(src_group)
        self.src_edit = QLineEdit()
        self.src_edit.setPlaceholderText("Wybierz folder z dokumentami...")
        src_btn = QPushButton("Przeglądaj…")
        src_btn.clicked.connect(self._browse_source)
        src_layout.addWidget(self.src_edit)
        src_layout.addWidget(src_btn)
        layout.addWidget(src_group)

        # --- Output folder ---
        out_group = QGroupBox("Folder wyjściowy (Obsidian vault)")
        out_layout = QHBoxLayout(out_group)
        self.out_edit = QLineEdit()
        self.out_edit.setPlaceholderText("Wybierz lub utwórz folder vault...")
        out_btn = QPushButton("Przeglądaj…")
        out_btn.clicked.connect(self._browse_output)
        out_layout.addWidget(self.out_edit)
        out_layout.addWidget(out_btn)
        layout.addWidget(out_group)

        # --- Options ---
        opt_group = QGroupBox("Opcje konwersji")
        opt_form = QFormLayout(opt_group)

        self.ocr_lang_combo = QComboBox()
        self.ocr_lang_combo.addItems(["pol+eng", "pol", "eng"])
        opt_form.addRow("Język OCR:", self.ocr_lang_combo)

        self.copy_originals_cb = QCheckBox("Kopiuj oryginalne pliki do vault")
        self.copy_originals_cb.setChecked(True)
        opt_form.addRow(self.copy_originals_cb)

        self.drawing_mode_combo = QComboBox()
        self.drawing_mode_combo.addItems([
            "Cały dokument (full)",
            "Tylko tabela rysunkowa – A4 prawy dolny róg (right_side)",
            "Pomiń rysunki wielkoformatowe (skip)",
        ])
        opt_form.addRow("Rysunki wielkoformatowe:", self.drawing_mode_combo)

        self.update_mode_combo = QComboBox()
        self.update_mode_combo.addItems([
            "Nadpisz wszystkie",
            "Pomiń istniejące .md (aktualizacja)",
        ])
        opt_form.addRow("Tryb aktualizacji:", self.update_mode_combo)

        layout.addWidget(opt_group)

        # --- Tesseract path ---
        tess_group = QGroupBox("Ścieżka do Tesseract OCR (opcjonalnie)")
        tess_layout = QHBoxLayout(tess_group)
        self.tess_edit = QLineEdit()
        self.tess_edit.setPlaceholderText(
            "Zostaw puste jeśli tesseract.exe jest w PATH, np. C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
        )
        tess_btn = QPushButton("Przeglądaj…")
        tess_btn.clicked.connect(self._browse_tesseract)
        tess_layout.addWidget(self.tess_edit)
        tess_layout.addWidget(tess_btn)
        layout.addWidget(tess_group)

        # --- Scan button ---
        self.scan_btn = QPushButton("Skanuj folder źródłowy")
        self.scan_btn.setMinimumHeight(40)
        self.scan_btn.clicked.connect(self._on_scan)
        layout.addWidget(self.scan_btn)

        layout.addStretch()

    def _browse_source(self):
        d = QFileDialog.getExistingDirectory(self, "Wybierz folder źródłowy")
        if d:
            self.src_edit.setText(d)

    def _browse_output(self):
        d = QFileDialog.getExistingDirectory(self, "Wybierz folder vault")
        if d:
            self.out_edit.setText(d)

    def _browse_tesseract(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Wskaż tesseract.exe", "", "Executable (*.exe)"
        )
        if f:
            self.tess_edit.setText(f)

    def _on_scan(self):
        src = self.src_edit.text().strip()
        if not src:
            return
        self.scan_btn.setEnabled(False)
        self.scan_requested.emit(Path(src))

    def unlock_scan(self):
        self.scan_btn.setEnabled(True)

    # --- Getters ---

    def source_dir(self) -> Path | None:
        t = self.src_edit.text().strip()
        return Path(t) if t else None

    def output_dir(self) -> Path | None:
        t = self.out_edit.text().strip()
        return Path(t) if t else None

    def ocr_lang(self) -> str:
        return self.ocr_lang_combo.currentText()

    def copy_originals(self) -> bool:
        return self.copy_originals_cb.isChecked()

    def drawing_mode_str(self) -> str:
        idx = self.drawing_mode_combo.currentIndex()
        return ["full", "right_side", "skip"][idx]

    def update_mode(self) -> str:
        return "skip" if self.update_mode_combo.currentIndex() == 1 else "overwrite"

    def tesseract_cmd(self) -> str | None:
        t = self.tess_edit.text().strip()
        return t if t else None
