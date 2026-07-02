from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QLineEdit, QPushButton, QFileDialog,
    QComboBox, QCheckBox, QFormLayout,
)
from PyQt6.QtCore import pyqtSignal, QSettings, Qt
from PyQt6.QtGui import QDragEnterEvent, QDropEvent


class DropLineEdit(QLineEdit):
    """A QLineEdit that accepts folder drag-and-drop."""
    folder_dropped = pyqtSignal(str)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if Path(path).is_dir():
                self.setText(path)
                self.folder_dropped.emit(path)


class SetupTab(QWidget):
    scan_requested = pyqtSignal(Path)
    cancel_scan_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._settings = QSettings("AllTOMd", "AllTOMd")
        self._build_ui()
        self._load_settings()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # --- Source folder ---
        src_group = QGroupBox("Folder źródłowy")
        src_layout = QHBoxLayout(src_group)
        self.src_edit = DropLineEdit()
        self.src_edit.setPlaceholderText("Wybierz folder z dokumentami...")
        src_btn = QPushButton("Przeglądaj…")
        src_btn.clicked.connect(self._browse_source)
        src_layout.addWidget(self.src_edit)
        src_layout.addWidget(src_btn)
        layout.addWidget(src_group)

        # --- Output folder ---
        out_group = QGroupBox("Folder wyjściowy (Obsidian vault)")
        out_layout = QHBoxLayout(out_group)
        self.out_edit = DropLineEdit()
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
        self.tess_edit = DropLineEdit()
        self.tess_edit.setPlaceholderText(
            "Zostaw puste jeśli tesseract.exe jest w PATH, np. C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
        )
        tess_btn = QPushButton("Przeglądaj…")
        tess_btn.clicked.connect(self._browse_tesseract)
        tess_layout.addWidget(self.tess_edit)
        tess_layout.addWidget(tess_btn)
        layout.addWidget(tess_group)

        # --- Scan / Cancel buttons ---
        btn_row = QHBoxLayout()
        self.scan_btn = QPushButton("Skanuj folder źródłowy")
        self.scan_btn.setMinimumHeight(40)
        self.scan_btn.clicked.connect(self._on_scan)
        btn_row.addWidget(self.scan_btn)

        self.cancel_scan_btn = QPushButton("Anuluj skanowanie")
        self.cancel_scan_btn.setMinimumHeight(40)
        self.cancel_scan_btn.setEnabled(False)
        self.cancel_scan_btn.clicked.connect(self._on_cancel_scan)
        btn_row.addWidget(self.cancel_scan_btn)

        layout.addLayout(btn_row)
        layout.addStretch()

    # ------------------------------------------------------------------ #
    #  Settings persistence
    # ------------------------------------------------------------------ #

    def _load_settings(self):
        s = self._settings
        self.src_edit.setText(s.value("source_dir", ""))
        self.out_edit.setText(s.value("output_dir", ""))
        self.tess_edit.setText(s.value("tesseract_cmd", ""))

        ocr_idx = self.ocr_lang_combo.findText(s.value("ocr_lang", "pol+eng"))
        if ocr_idx >= 0:
            self.ocr_lang_combo.setCurrentIndex(ocr_idx)

        self.copy_originals_cb.setChecked(
            s.value("copy_originals", "true") == "true"
        )
        self.drawing_mode_combo.setCurrentIndex(int(s.value("drawing_mode", "0")))
        self.update_mode_combo.setCurrentIndex(int(s.value("update_mode", "0")))

    def _save_settings(self):
        s = self._settings
        s.setValue("source_dir", self.src_edit.text().strip())
        s.setValue("output_dir", self.out_edit.text().strip())
        s.setValue("tesseract_cmd", self.tess_edit.text().strip())
        s.setValue("ocr_lang", self.ocr_lang_combo.currentText())
        s.setValue("copy_originals", "true" if self.copy_originals_cb.isChecked() else "false")
        s.setValue("drawing_mode", str(self.drawing_mode_combo.currentIndex()))
        s.setValue("update_mode", str(self.update_mode_combo.currentIndex()))

    # ------------------------------------------------------------------ #
    #  Browsing
    # ------------------------------------------------------------------ #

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

    # ------------------------------------------------------------------ #
    #  Scan / Cancel
    # ------------------------------------------------------------------ #

    def _on_scan(self):
        src = self.src_edit.text().strip()
        if not src:
            return
        self._save_settings()
        self.scan_btn.setEnabled(False)
        self.cancel_scan_btn.setEnabled(True)
        self.scan_requested.emit(Path(src))

    def _on_cancel_scan(self):
        self.cancel_scan_btn.setEnabled(False)
        self.cancel_scan_requested.emit()

    def unlock_scan(self):
        self.scan_btn.setEnabled(True)
        self.cancel_scan_btn.setEnabled(False)

    # ------------------------------------------------------------------ #
    #  Getters
    # ------------------------------------------------------------------ #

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
