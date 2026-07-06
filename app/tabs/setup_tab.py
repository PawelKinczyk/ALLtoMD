import json
import re
from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QLineEdit, QPushButton, QFileDialog,
    QComboBox, QCheckBox, QFormLayout, QScrollArea,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QSizePolicy, QMessageBox,
)
from PyQt6.QtCore import pyqtSignal, QSettings, Qt

from app.utils.crypto import encrypt_api_key, decrypt_api_key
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
            p = Path(path)
            if p.is_dir():
                self.setText(path)
                self.folder_dropped.emit(path)
            elif p.is_file():
                parent = str(p.parent)
                self.setText(parent)
                self.folder_dropped.emit(parent)


class SetupTab(QWidget):
    scan_requested = pyqtSignal(Path)
    cancel_scan_requested = pyqtSignal()
    watch_toggled = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self._settings = QSettings("AllTOMd", "AllTOMd")
        self._build_ui()
        self._load_settings()

    # ------------------------------------------------------------------ #
    #  UI construction
    # ------------------------------------------------------------------ #

    def _build_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        inner = QWidget()
        layout = QVBoxLayout(inner)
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

        # --- Template folder ---
        tmpl_group = QGroupBox("Folder szablonów (opcjonalnie)")
        tmpl_layout = QHBoxLayout(tmpl_group)
        self.tmpl_edit = DropLineEdit()
        self.tmpl_edit.setPlaceholderText(
            "Zostaw puste, aby używać domyślnego formatowania"
        )
        tmpl_btn = QPushButton("Przeglądaj…")
        tmpl_btn.clicked.connect(self._browse_templates)
        tmpl_layout.addWidget(self.tmpl_edit)
        tmpl_layout.addWidget(tmpl_btn)
        layout.addWidget(tmpl_group)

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
            "Tylko zmienione (wg daty i hash)",
            "Pomiń istniejące .md (aktualizacja)",
        ])
        opt_form.addRow("Tryb aktualizacji:", self.update_mode_combo)

        self.moc_cb = QCheckBox("Generuj notatkę-indeks (MOC) po konwersji")
        self.moc_cb.setChecked(True)
        opt_form.addRow(self.moc_cb)

        layout.addWidget(opt_group)

        # --- Tags & Metadata ---
        tags_group = QGroupBox("Tagi i atrybuty")
        tags_layout = QVBoxLayout(tags_group)

        # Tags input
        tags_row = QHBoxLayout()
        tags_row.addWidget(QLabel("Tagi (po przecinku):"))
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("np. faktura, 2024, ważne, projektX")
        tags_row.addWidget(self.tags_edit)
        tags_layout.addLayout(tags_row)

        # Custom attributes table
        attrs_header = QHBoxLayout()
        attrs_header.addWidget(QLabel("Atrybuty niestandardowe:"))
        attrs_header.addStretch()
        self.add_attr_btn = QPushButton("+ Dodaj")
        self.add_attr_btn.setFixedWidth(80)
        self.add_attr_btn.clicked.connect(self._add_attr_row)
        self.del_attr_btn = QPushButton("– Usuń")
        self.del_attr_btn.setFixedWidth(80)
        self.del_attr_btn.clicked.connect(self._del_attr_row)
        attrs_header.addWidget(self.add_attr_btn)
        attrs_header.addWidget(self.del_attr_btn)
        tags_layout.addLayout(attrs_header)

        self.attrs_table = QTableWidget(0, 2)
        self.attrs_table.setHorizontalHeaderLabels(["Klucz", "Wartość"])
        self.attrs_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.attrs_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.attrs_table.setColumnWidth(0, 160)
        self.attrs_table.setMaximumHeight(130)
        self.attrs_table.verticalHeader().setVisible(False)
        tags_layout.addWidget(self.attrs_table)

        # Folder-based tags
        folder_tags_row = QHBoxLayout()
        self.folder_tags_cb = QCheckBox("Dodaj tagi ze ścieżki folderów")
        self.folder_tags_cb.setChecked(False)
        folder_tags_row.addWidget(self.folder_tags_cb)
        folder_tags_row.addWidget(QLabel("Głębokość:"))
        self.folder_tags_depth_spin = QSpinBox()
        self.folder_tags_depth_spin.setRange(1, 10)
        self.folder_tags_depth_spin.setValue(1)
        self.folder_tags_depth_spin.setToolTip(
            "Ile poziomów folderów (od góry) użyć jako tagi.\n"
            "Np. finanse/faktury/2024 → depth=2 → tagi: finanse, faktury"
        )
        folder_tags_row.addWidget(self.folder_tags_depth_spin)
        folder_tags_row.addStretch()
        tags_layout.addLayout(folder_tags_row)

        layout.addWidget(tags_group)

        # --- AI / LLM ---
        ai_group = QGroupBox("AI / LLM (generowanie tagów i podsumowań)")
        ai_form = QFormLayout(ai_group)

        self.ai_preset_combo = QComboBox()
        self.ai_preset_combo.addItems([
            "Własny…", "OpenAI", "Ollama (lokalny)", "LM Studio (lokalny)",
        ])
        self.ai_preset_combo.currentIndexChanged.connect(self._on_ai_preset_changed)
        ai_form.addRow("Serwis AI:", self.ai_preset_combo)

        self.ai_endpoint_edit = QLineEdit()
        self.ai_endpoint_edit.setPlaceholderText("https://api.openai.com/v1")
        ai_form.addRow("API endpoint:", self.ai_endpoint_edit)

        self.ai_key_edit = QLineEdit()
        self.ai_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.ai_key_edit.setPlaceholderText("sk-... (dla Ollama/LM Studio zostaw puste)")
        ai_form.addRow("API key:", self.ai_key_edit)

        self.ai_model_edit = QLineEdit()
        self.ai_model_edit.setPlaceholderText("gpt-4o / llama3 / mistral")
        ai_form.addRow("Model:", self.ai_model_edit)

        ai_checks = QHBoxLayout()
        self.ai_tags_cb = QCheckBox("Auto-generuj tagi")
        self.ai_summary_cb = QCheckBox("Generuj podsumowanie")
        ai_checks.addWidget(self.ai_tags_cb)
        ai_checks.addWidget(self.ai_summary_cb)
        ai_checks.addStretch()
        ai_form.addRow(ai_checks)

        # Max context length (characters) – important for local models
        from PyQt6.QtWidgets import QSpinBox
        self.ai_max_chars_spin = QSpinBox()
        self.ai_max_chars_spin.setRange(1000, 1_000_000)
        self.ai_max_chars_spin.setSingleStep(1000)
        self.ai_max_chars_spin.setValue(32000)
        self.ai_max_chars_spin.setToolTip(
            "Maksymalna liczba znaków dokumentu wysyłana do modelu.\n"
            "Dla modeli lokalnych (Ollama/LM Studio) ustaw mniejszą wartość\n"
            "np. 8000 znaków ≈ 2000 tokenów."
        )
        ai_form.addRow("Max długość kontekstu (znaki):", self.ai_max_chars_spin)

        layout.addWidget(ai_group)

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

        # --- Settings export / import buttons ---
        cfg_row = QHBoxLayout()
        self.export_cfg_btn = QPushButton("Zapisz konfigurację…")
        self.export_cfg_btn.clicked.connect(self._export_settings)
        cfg_row.addWidget(self.export_cfg_btn)

        self.import_cfg_btn = QPushButton("Wczytaj konfigurację…")
        self.import_cfg_btn.clicked.connect(self._import_settings)
        cfg_row.addWidget(self.import_cfg_btn)

        layout.addLayout(cfg_row)

        # --- Watch mode ---
        watch_group = QGroupBox("Watch mode (automatyczne wykrywanie)")
        watch_layout = QVBoxLayout(watch_group)

        self.watch_cb = QCheckBox("Monitoruj folder źródłowy (watch mode)")
        self.watch_cb.toggled.connect(self._on_watch_toggled)
        watch_layout.addWidget(self.watch_cb)

        self.auto_convert_cb = QCheckBox("Automatycznie konwertuj nowe pliki")
        watch_layout.addWidget(self.auto_convert_cb)

        layout.addWidget(watch_group)
        layout.addStretch()

        scroll.setWidget(inner)
        outer_layout.addWidget(scroll)

    # ------------------------------------------------------------------ #
    #  Custom attributes table slots
    # ------------------------------------------------------------------ #

    def _add_attr_row(self):
        row = self.attrs_table.rowCount()
        self.attrs_table.insertRow(row)
        self.attrs_table.setItem(row, 0, QTableWidgetItem(""))
        self.attrs_table.setItem(row, 1, QTableWidgetItem(""))

    def _del_attr_row(self):
        rows = {idx.row() for idx in self.attrs_table.selectedIndexes()}
        for row in sorted(rows, reverse=True):
            self.attrs_table.removeRow(row)
        if not rows and self.attrs_table.rowCount() > 0:
            self.attrs_table.removeRow(self.attrs_table.rowCount() - 1)

    # ------------------------------------------------------------------ #
    #  AI presets
    # ------------------------------------------------------------------ #

    AI_PRESETS = {
        "OpenAI":               {"endpoint": "https://api.openai.com/v1", "model": "gpt-4o"},
        "Ollama (lokalny)":     {"endpoint": "http://localhost:11434/v1", "model": "llama3"},
        "LM Studio (lokalny)":  {"endpoint": "http://localhost:1234/v1", "model": "local-model"},
        "Własny…":              {"endpoint": "", "model": ""},
    }

    def _on_ai_preset_changed(self, idx: int):
        preset_name = self.ai_preset_combo.currentText()
        preset = self.AI_PRESETS.get(preset_name, {})
        if preset:
            self.ai_endpoint_edit.setText(preset.get("endpoint", ""))
            self.ai_model_edit.setText(preset.get("model", ""))
        is_custom = (preset_name == "Własny…")
        self.ai_endpoint_edit.setEnabled(is_custom)
        self.ai_model_edit.setEnabled(is_custom)

    # ------------------------------------------------------------------ #
    #  Settings persistence
    # ------------------------------------------------------------------ #

    def _load_settings(self):
        s = self._settings
        self.src_edit.setText(s.value("source_dir", ""))
        self.out_edit.setText(s.value("output_dir", ""))
        self.tess_edit.setText(s.value("tesseract_cmd", ""))
        self.tmpl_edit.setText(s.value("template_dir", ""))

        ocr_idx = self.ocr_lang_combo.findText(s.value("ocr_lang", "pol+eng"))
        if ocr_idx >= 0:
            self.ocr_lang_combo.setCurrentIndex(ocr_idx)

        self.copy_originals_cb.setChecked(
            s.value("copy_originals", "true") == "true"
        )
        self.drawing_mode_combo.setCurrentIndex(int(s.value("drawing_mode", "0")))
        self.update_mode_combo.setCurrentIndex(int(s.value("update_mode", "0")))
        self.moc_cb.setChecked(s.value("generate_moc", "true") == "true")

        # Tags & custom attributes
        self.tags_edit.setText(s.value("tags", ""))

        # Restore custom attributes
        attrs_count = int(s.value("custom_attrs_count", "0"))
        for i in range(attrs_count):
            key = s.value(f"custom_attr_key_{i}", "")
            val = s.value(f"custom_attr_val_{i}", "")
            if key or val:
                row = self.attrs_table.rowCount()
                self.attrs_table.insertRow(row)
                self.attrs_table.setItem(row, 0, QTableWidgetItem(key))
                self.attrs_table.setItem(row, 1, QTableWidgetItem(val))

        # Folder tags
        self.folder_tags_cb.setChecked(s.value("folder_tags_enabled", "false") == "true")
        self.folder_tags_depth_spin.setValue(int(s.value("folder_tags_depth", "1")))

        # AI settings
        ai_preset = s.value("ai_preset", "Własny…")
        idx = self.ai_preset_combo.findText(ai_preset)
        if idx >= 0:
            self.ai_preset_combo.setCurrentIndex(idx)
        self.ai_endpoint_edit.setText(s.value("ai_endpoint", ""))
        self.ai_key_edit.setText(decrypt_api_key(s.value("ai_key", "")))
        self.ai_model_edit.setText(s.value("ai_model", ""))
        self.ai_tags_cb.setChecked(s.value("ai_tags", "false") == "true")
        self.ai_summary_cb.setChecked(s.value("ai_summary", "false") == "true")
        self.ai_max_chars_spin.setValue(int(s.value("ai_max_chars", "32000")))

        # Watch mode
        self.watch_cb.setChecked(s.value("watch_enabled", "false") == "true")
        self.auto_convert_cb.setChecked(s.value("auto_convert_watch", "false") == "true")

    def _save_settings(self):
        s = self._settings
        s.setValue("source_dir", self.src_edit.text().strip())
        s.setValue("output_dir", self.out_edit.text().strip())
        s.setValue("tesseract_cmd", self.tess_edit.text().strip())
        s.setValue("template_dir", self.tmpl_edit.text().strip())
        s.setValue("ocr_lang", self.ocr_lang_combo.currentText())
        s.setValue("copy_originals", "true" if self.copy_originals_cb.isChecked() else "false")
        s.setValue("drawing_mode", str(self.drawing_mode_combo.currentIndex()))
        s.setValue("update_mode", str(self.update_mode_combo.currentIndex()))
        s.setValue("generate_moc", "true" if self.moc_cb.isChecked() else "false")

        # Tags & custom attributes
        s.setValue("tags", self.tags_edit.text().strip())

        old_count = int(s.value("custom_attrs_count", "0"))
        s.setValue("custom_attrs_count", str(self.attrs_table.rowCount()))
        for i in range(self.attrs_table.rowCount()):
            key_item = self.attrs_table.item(i, 0)
            val_item = self.attrs_table.item(i, 1)
            s.setValue(f"custom_attr_key_{i}", key_item.text().strip() if key_item else "")
            s.setValue(f"custom_attr_val_{i}", val_item.text().strip() if val_item else "")
        # Clean up surplus keys from previous saves
        for i in range(self.attrs_table.rowCount(), old_count):
            s.remove(f"custom_attr_key_{i}")
            s.remove(f"custom_attr_val_{i}")

        # Folder tags
        s.setValue("folder_tags_enabled", "true" if self.folder_tags_cb.isChecked() else "false")
        s.setValue("folder_tags_depth", str(self.folder_tags_depth_spin.value()))

        # AI settings
        s.setValue("ai_preset", self.ai_preset_combo.currentText())
        s.setValue("ai_endpoint", self.ai_endpoint_edit.text().strip())
        s.setValue("ai_key", encrypt_api_key(self.ai_key_edit.text().strip()))
        s.setValue("ai_model", self.ai_model_edit.text().strip())
        s.setValue("ai_tags", "true" if self.ai_tags_cb.isChecked() else "false")
        s.setValue("ai_summary", "true" if self.ai_summary_cb.isChecked() else "false")
        s.setValue("ai_max_chars", str(self.ai_max_chars_spin.value()))

        # Watch mode
        s.setValue("watch_enabled", "true" if self.watch_cb.isChecked() else "false")
        s.setValue("auto_convert_watch", "true" if self.auto_convert_cb.isChecked() else "false")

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

    def _browse_templates(self):
        d = QFileDialog.getExistingDirectory(self, "Wybierz folder z szablonami")
        if d:
            self.tmpl_edit.setText(d)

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
    #  Watch mode
    # ------------------------------------------------------------------ #

    def _on_watch_toggled(self, enabled: bool):
        """Emit watch_toggled signal and persist the setting."""
        self._settings.setValue("watch_enabled", "true" if enabled else "false")
        self.watch_toggled.emit(enabled)

    # ------------------------------------------------------------------ #
    #  Settings export / import
    # ------------------------------------------------------------------ #

    _KNOWN_SETTINGS_KEYS = frozenset({
        "source_dir", "output_dir", "tesseract_cmd", "template_dir",
        "ocr_lang", "copy_originals", "drawing_mode", "update_mode",
        "generate_moc", "tags", "custom_attrs_count",
        "folder_tags_enabled", "folder_tags_depth",
        "ai_preset", "ai_endpoint", "ai_key", "ai_model",
        "ai_tags", "ai_summary", "ai_max_chars",
        "watch_enabled", "auto_convert_watch",
    })

    @staticmethod
    def _is_known_setting_key(key: str) -> bool:
        """Return True if *key* is a recognised QSettings key."""
        if key in SetupTab._KNOWN_SETTINGS_KEYS:
            return True
        if re.match(r"^custom_attr_(key|val)_\d+$", key):
            return True
        return False

    def _export_settings(self):
        """Save all QSettings to a JSON file selected by the user."""
        self._save_settings()  # flush current UI state first
        data = {}
        for key in self._settings.allKeys():
            data[key] = self._settings.value(key, "")
        data = dict(sorted(data.items()))

        file_path, _ = QFileDialog.getSaveFileName(
            self, "Zapisz konfigurację", "", "JSON (*.json)"
        )
        if not file_path:
            return
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError as e:
            QMessageBox.warning(
                self, "Błąd zapisu",
                f"Nie udało się zapisać pliku:\n{e}"
            )

    def _import_settings(self):
        """Load settings from a JSON file into QSettings and refresh the UI."""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Wczytaj konfigurację", "", "JSON (*.json)"
        )
        if not file_path:
            return

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            QMessageBox.warning(
                self, "Błąd odczytu",
                f"Nie udało się wczytać pliku:\n{e}"
            )
            return

        if not isinstance(data, dict):
            QMessageBox.warning(
                self, "Nieprawidłowy format",
                "Plik JSON musi zawierać obiekt (słownik) na najwyższym poziomie."
            )
            return

        # Validate keys – warn about unknowns but let the user decide
        unknown = [k for k in data if not self._is_known_setting_key(k)]
        if unknown:
            msg = (
                "Plik zawiera nieznane klucze konfiguracji:\n\n"
                f"{', '.join(unknown[:15])}"
                f"{'…' if len(unknown) > 15 else ''}\n\n"
                "Czy mimo to zaimportować?"
            )
            reply = QMessageBox.question(
                self, "Nieznane klucze", msg,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Confirm
        reply = QMessageBox.question(
            self, "Import konfiguracji",
            "Czy na pewno zaimportować konfigurację?\n"
            "Bieżące ustawienia zostaną nadpisane.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # Write every key to QSettings
        for key, value in data.items():
            self._settings.setValue(key, value)

        # Reload UI from the updated settings
        self._load_settings()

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
        idx = self.update_mode_combo.currentIndex()
        if idx == 1:
            return "changed_only"
        elif idx == 2:
            return "skip"
        return "overwrite"

    def generate_moc(self) -> bool:
        return self.moc_cb.isChecked()

    def tesseract_cmd(self) -> str | None:
        t = self.tess_edit.text().strip()
        return t if t else None

    def template_dir(self) -> Path | None:
        t = self.tmpl_edit.text().strip()
        return Path(t) if t else None

    # --- Tags & attributes ---

    def user_tags(self) -> list[str]:
        """Return the user-entered tags as a clean list."""
        raw = self.tags_edit.text().strip()
        if not raw:
            return []
        return [t.strip() for t in raw.split(",") if t.strip()]

    def custom_attrs(self) -> dict[str, str]:
        """Return the custom attributes table as a dict."""
        result: dict[str, str] = {}
        for i in range(self.attrs_table.rowCount()):
            key_item = self.attrs_table.item(i, 0)
            val_item = self.attrs_table.item(i, 1)
            key = key_item.text().strip() if key_item else ""
            val = val_item.text().strip() if val_item else ""
            if key:
                result[key] = val
        return result

    def folder_tags_enabled(self) -> bool:
        return self.folder_tags_cb.isChecked()

    def folder_tags_depth(self) -> int:
        return self.folder_tags_depth_spin.value()

    # --- AI settings ---

    def ai_enabled(self) -> bool:
        return bool(self.ai_endpoint_edit.text().strip())

    def ai_endpoint(self) -> str:
        return self.ai_endpoint_edit.text().strip()

    def ai_key(self) -> str:
        return self.ai_key_edit.text().strip()

    def ai_model(self) -> str:
        return self.ai_model_edit.text().strip()

    def ai_auto_tags(self) -> bool:
        return self.ai_tags_cb.isChecked()

    def ai_auto_summary(self) -> bool:
        return self.ai_summary_cb.isChecked()

    def ai_max_chars(self) -> int:
        return self.ai_max_chars_spin.value()

    # --- Watch mode ---

    def watch_enabled(self) -> bool:
        return self.watch_cb.isChecked()

    def auto_convert_enabled(self) -> bool:
        return self.auto_convert_cb.isChecked()
