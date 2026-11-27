import json
import re
import sys
from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QLineEdit, QPushButton, QFileDialog,
    QComboBox, QCheckBox, QFormLayout, QScrollArea,
    QSpinBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QSizePolicy, QMessageBox,
)
from PyQt6.QtCore import pyqtSignal, QSettings, Qt

from app.utils.crypto import encrypt_api_key, decrypt_api_key
from app.utils.i18n import tr, get_language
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


# Mapping: combo index → preset key (language-independent)
_AI_PRESET_KEYS = ["custom", "openai", "ollama", "lmstudio"]

AI_PRESETS = {
    "openai":   {"endpoint": "https://api.openai.com/v1", "model": "gpt-4o"},
    "ollama":   {"endpoint": "http://localhost:11434/v1", "model": "llama3"},
    "lmstudio": {"endpoint": "http://localhost:1234/v1", "model": "local-model"},
    "custom":   {"endpoint": "", "model": ""},
}


class SetupTab(QWidget):
    scan_requested = pyqtSignal(Path)
    cancel_scan_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._settings = QSettings("AllTOMd", "AllTOMd")
        self._lang = get_language()
        self._build_ui()
        self._load_settings()

    # ------------------------------------------------------------------ #
    #  UI construction
    # ------------------------------------------------------------------ #

    def _build_ui(self):
        L = self._lang
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setSpacing(12)

        # --- Source folder ---
        self.src_group = QGroupBox(tr("setup.source_folder", L))
        src_layout = QHBoxLayout(self.src_group)
        self.src_edit = DropLineEdit()
        self.src_edit.setPlaceholderText(tr("setup.src_placeholder", L))
        self.src_btn = QPushButton(tr("setup.browse", L))
        self.src_btn.clicked.connect(self._browse_source)
        src_layout.addWidget(self.src_edit)
        src_layout.addWidget(self.src_btn)
        layout.addWidget(self.src_group)

        # --- Output folder ---
        self.out_group = QGroupBox(tr("setup.output_folder", L))
        out_layout = QHBoxLayout(self.out_group)
        self.out_edit = DropLineEdit()
        self.out_edit.setPlaceholderText(tr("setup.out_placeholder", L))
        self.out_btn = QPushButton(tr("setup.browse", L))
        self.out_btn.clicked.connect(self._browse_output)
        out_layout.addWidget(self.out_edit)
        out_layout.addWidget(self.out_btn)
        layout.addWidget(self.out_group)

        # --- Template folder ---
        self.tmpl_group = QGroupBox(tr("setup.template_folder", L))
        tmpl_layout = QHBoxLayout(self.tmpl_group)
        self.tmpl_edit = DropLineEdit()
        self.tmpl_edit.setPlaceholderText(tr("setup.template_placeholder", L))
        self.tmpl_btn = QPushButton(tr("setup.browse", L))
        self.tmpl_btn.clicked.connect(self._browse_templates)
        tmpl_layout.addWidget(self.tmpl_edit)
        tmpl_layout.addWidget(self.tmpl_btn)
        layout.addWidget(self.tmpl_group)

        # --- Options ---
        self.opt_group = QGroupBox(tr("setup.conversion_options", L))
        opt_form = QFormLayout(self.opt_group)

        self.ocr_lang_combo = QComboBox()
        self.ocr_lang_combo.addItems(["pol+eng", "pol", "eng"])
        self.ocr_lang_label = QLabel(tr("setup.ocr_lang_label", L))
        opt_form.addRow(self.ocr_lang_label, self.ocr_lang_combo)

        self.copy_originals_cb = QCheckBox(tr("setup.copy_originals", L))
        self.copy_originals_cb.setChecked(True)
        opt_form.addRow(self.copy_originals_cb)

        self.extract_images_cb = QCheckBox(tr("setup.extract_images", L))
        self.extract_images_cb.setChecked(True)
        opt_form.addRow(self.extract_images_cb)

        self.embed_inline_cb = QCheckBox(tr("setup.embed_images_inline", L))
        self.embed_inline_cb.setChecked(True)
        self.embed_inline_cb.setToolTip(tr("setup.embed_images_inline_tooltip", L))
        opt_form.addRow(self.embed_inline_cb)
        self.extract_images_cb.toggled.connect(self.embed_inline_cb.setEnabled)

        self.drawing_mode_combo = QComboBox()
        self.drawing_mode_combo.addItems([
            tr("setup.drawing_full", L),
            tr("setup.drawing_right_side", L),
            tr("setup.drawing_skip", L),
        ])
        self.drawing_mode_label = QLabel(tr("setup.drawing_mode_label", L))
        opt_form.addRow(self.drawing_mode_label, self.drawing_mode_combo)

        self.update_mode_combo = QComboBox()
        self.update_mode_combo.addItems([
            tr("setup.update_overwrite", L),
            tr("setup.update_changed", L),
            tr("setup.update_skip", L),
        ])
        self.update_mode_label = QLabel(tr("setup.update_mode_label", L))
        opt_form.addRow(self.update_mode_label, self.update_mode_combo)

        self.ocr_max_side_spin = QSpinBox()
        self.ocr_max_side_spin.setRange(0, 20000)
        self.ocr_max_side_spin.setSingleStep(500)
        self.ocr_max_side_spin.setValue(4000)
        self.ocr_max_side_spin.setToolTip(tr("setup.ocr_max_side_tooltip", L))
        self.ocr_max_side_label = QLabel(tr("setup.ocr_max_side_label", L))
        opt_form.addRow(self.ocr_max_side_label, self.ocr_max_side_spin)

        self.process_pool_cb = QCheckBox(tr("setup.process_pool_xml", L))
        self.process_pool_cb.setChecked(False)
        self.process_pool_cb.setToolTip(tr("setup.process_pool_xml_tooltip", L))
        opt_form.addRow(self.process_pool_cb)

        self.moc_cb = QCheckBox(tr("setup.generate_moc", L))
        self.moc_cb.setChecked(True)
        opt_form.addRow(self.moc_cb)

        layout.addWidget(self.opt_group)

        # --- Tags & Metadata ---
        self.tags_group = QGroupBox(tr("setup.tags_attributes", L))
        tags_layout = QVBoxLayout(self.tags_group)

        # Tags input
        tags_row = QHBoxLayout()
        self.tags_label = QLabel(tr("setup.tags_label", L))
        tags_row.addWidget(self.tags_label)
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText(tr("setup.tags_placeholder", L))
        tags_row.addWidget(self.tags_edit)
        tags_layout.addLayout(tags_row)

        # Custom attributes table
        attrs_header = QHBoxLayout()
        self.custom_attrs_label = QLabel(tr("setup.custom_attrs_label", L))
        attrs_header.addWidget(self.custom_attrs_label)
        attrs_header.addStretch()
        self.add_attr_btn = QPushButton(tr("setup.add_attr", L))
        self.add_attr_btn.setFixedWidth(80)
        self.add_attr_btn.clicked.connect(self._add_attr_row)
        self.del_attr_btn = QPushButton(tr("setup.del_attr", L))
        self.del_attr_btn.setFixedWidth(80)
        self.del_attr_btn.clicked.connect(self._del_attr_row)
        attrs_header.addWidget(self.add_attr_btn)
        attrs_header.addWidget(self.del_attr_btn)
        tags_layout.addLayout(attrs_header)

        self.attrs_table = QTableWidget(0, 2)
        self.attrs_table.setHorizontalHeaderLabels([
            tr("setup.attr_key", L), tr("setup.attr_value", L)
        ])
        self.attrs_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.attrs_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.attrs_table.setColumnWidth(0, 160)
        self.attrs_table.setMaximumHeight(130)
        self.attrs_table.verticalHeader().setVisible(False)
        tags_layout.addWidget(self.attrs_table)

        # Folder-based tags
        folder_tags_row = QHBoxLayout()
        self.folder_tags_cb = QCheckBox(tr("setup.folder_tags", L))
        self.folder_tags_cb.setChecked(False)
        folder_tags_row.addWidget(self.folder_tags_cb)
        self.depth_label = QLabel(tr("setup.depth_label", L))
        folder_tags_row.addWidget(self.depth_label)
        self.folder_tags_depth_spin = QSpinBox()
        self.folder_tags_depth_spin.setRange(1, 10)
        self.folder_tags_depth_spin.setValue(1)
        self.folder_tags_depth_spin.setToolTip(
            tr("setup.folder_tags_depth_tooltip", L)
        )
        folder_tags_row.addWidget(self.folder_tags_depth_spin)
        folder_tags_row.addStretch()
        tags_layout.addLayout(folder_tags_row)

        # Title dot replacement
        title_dot_row = QHBoxLayout()
        self.title_dot_cb = QCheckBox(tr("setup.title_dot_replace", L))
        self.title_dot_cb.setChecked(False)
        title_dot_row.addWidget(self.title_dot_cb)
        self.title_dot_edit = QLineEdit()
        self.title_dot_edit.setText("_")
        self.title_dot_edit.setMaxLength(3)
        self.title_dot_edit.setFixedWidth(40)
        self.title_dot_edit.setToolTip(tr("setup.title_dot_replace_tooltip", L))
        title_dot_row.addWidget(self.title_dot_edit)
        title_dot_row.addStretch()
        tags_layout.addLayout(title_dot_row)

        layout.addWidget(self.tags_group)

        # --- AI / LLM ---
        self.ai_group = QGroupBox(tr("setup.ai_llm", L))
        ai_form = QFormLayout(self.ai_group)

        self.ai_preset_combo = QComboBox()
        self.ai_preset_combo.addItems([
            tr("setup.ai_preset_custom", L),
            tr("setup.ai_preset_openai", L),
            tr("setup.ai_preset_ollama", L),
            tr("setup.ai_preset_lmstudio", L),
        ])
        self.ai_preset_combo.currentIndexChanged.connect(self._on_ai_preset_changed)
        self.ai_service_label = QLabel(tr("setup.ai_service_label", L))
        ai_form.addRow(self.ai_service_label, self.ai_preset_combo)

        self.ai_endpoint_edit = QLineEdit()
        self.ai_endpoint_edit.setPlaceholderText("https://api.openai.com/v1")
        self.ai_endpoint_label = QLabel(tr("setup.ai_endpoint_label", L))
        ai_form.addRow(self.ai_endpoint_label, self.ai_endpoint_edit)

        self.ai_key_edit = QLineEdit()
        self.ai_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.ai_key_edit.setPlaceholderText(tr("setup.ai_key_placeholder", L))
        self.ai_key_label = QLabel(tr("setup.ai_key_label", L))
        ai_form.addRow(self.ai_key_label, self.ai_key_edit)

        self.ai_model_edit = QLineEdit()
        self.ai_model_edit.setPlaceholderText(tr("setup.ai_model_placeholder", L))
        self.ai_model_label = QLabel(tr("setup.ai_model_label", L))
        ai_form.addRow(self.ai_model_label, self.ai_model_edit)

        ai_checks = QHBoxLayout()
        self.ai_tags_cb = QCheckBox(tr("setup.ai_auto_tags", L))
        self.ai_summary_cb = QCheckBox(tr("setup.ai_auto_summary", L))
        ai_checks.addWidget(self.ai_tags_cb)
        ai_checks.addWidget(self.ai_summary_cb)
        ai_checks.addStretch()
        ai_form.addRow(ai_checks)

        self.ai_tag_mode_combo = QComboBox()
        self.ai_tag_mode_combo.addItems([
            tr("setup.ai_tag_mode_free", L),
            tr("setup.ai_tag_mode_restrict", L),
            tr("setup.ai_tag_mode_extend", L),
        ])
        self.ai_tag_mode_combo.setToolTip(tr("setup.ai_tag_mode_tooltip", L))
        self.ai_tag_mode_combo.setEnabled(self.ai_tags_cb.isChecked())
        self.ai_tags_cb.toggled.connect(self.ai_tag_mode_combo.setEnabled)
        self.ai_tag_mode_label = QLabel(tr("setup.ai_tag_mode_label", L))
        ai_form.addRow(self.ai_tag_mode_label, self.ai_tag_mode_combo)

        # Max context length (characters) – important for local models
        self.ai_max_chars_spin = QSpinBox()
        self.ai_max_chars_spin.setRange(1000, 1_000_000)
        self.ai_max_chars_spin.setSingleStep(1000)
        self.ai_max_chars_spin.setValue(32000)
        self.ai_max_chars_spin.setToolTip(tr("setup.ai_max_chars_tooltip", L))
        self.ai_max_chars_label = QLabel(tr("setup.ai_max_chars_label", L))
        ai_form.addRow(self.ai_max_chars_label, self.ai_max_chars_spin)

        layout.addWidget(self.ai_group)

        # --- Tesseract path (hidden when bundled in EXE) ---
        self.tess_group = QGroupBox(tr("setup.tesseract_path", L))
        tess_layout = QHBoxLayout(self.tess_group)
        self.tess_edit = QLineEdit()
        self.tess_edit.setPlaceholderText(tr("setup.tesseract_placeholder", L))
        self.tess_btn = QPushButton(tr("setup.browse", L))
        self.tess_btn.clicked.connect(self._browse_tesseract)
        tess_layout.addWidget(self.tess_edit)
        tess_layout.addWidget(self.tess_btn)
        if getattr(sys, 'frozen', False):
            self.tess_group.hide()
        else:
            layout.addWidget(self.tess_group)

        # --- Scan / Cancel buttons ---
        btn_row = QHBoxLayout()
        self.scan_btn = QPushButton(tr("setup.scan", L))
        self.scan_btn.setMinimumHeight(40)
        self.scan_btn.clicked.connect(self._on_scan)
        btn_row.addWidget(self.scan_btn)

        self.cancel_scan_btn = QPushButton(tr("setup.cancel_scan", L))
        self.cancel_scan_btn.setMinimumHeight(40)
        self.cancel_scan_btn.setEnabled(False)
        self.cancel_scan_btn.clicked.connect(self._on_cancel_scan)
        btn_row.addWidget(self.cancel_scan_btn)

        layout.addLayout(btn_row)

        # --- Settings export / import buttons ---
        cfg_row = QHBoxLayout()
        self.export_cfg_btn = QPushButton(tr("setup.export_config", L))
        self.export_cfg_btn.clicked.connect(self._export_settings)
        cfg_row.addWidget(self.export_cfg_btn)

        self.import_cfg_btn = QPushButton(tr("setup.import_config", L))
        self.import_cfg_btn.clicked.connect(self._import_settings)
        cfg_row.addWidget(self.import_cfg_btn)

        layout.addLayout(cfg_row)

        layout.addStretch()

        scroll.setWidget(inner)
        outer_layout.addWidget(scroll)

    # ------------------------------------------------------------------ #
    #  Retranslate
    # ------------------------------------------------------------------ #

    def retranslate(self, lang: str) -> None:
        """Update all UI strings to the given language."""
        self._lang = lang
        L = lang

        # Groups
        self.src_group.setTitle(tr("setup.source_folder", L))
        self.out_group.setTitle(tr("setup.output_folder", L))
        self.tmpl_group.setTitle(tr("setup.template_folder", L))
        self.opt_group.setTitle(tr("setup.conversion_options", L))
        self.tags_group.setTitle(tr("setup.tags_attributes", L))
        self.ai_group.setTitle(tr("setup.ai_llm", L))
        self.tess_group.setTitle(tr("setup.tesseract_path", L))

        # Placeholders
        self.src_edit.setPlaceholderText(tr("setup.src_placeholder", L))
        self.out_edit.setPlaceholderText(tr("setup.out_placeholder", L))
        self.tmpl_edit.setPlaceholderText(tr("setup.template_placeholder", L))
        self.tags_edit.setPlaceholderText(tr("setup.tags_placeholder", L))
        self.ai_key_edit.setPlaceholderText(tr("setup.ai_key_placeholder", L))
        self.ai_model_edit.setPlaceholderText(tr("setup.ai_model_placeholder", L))
        self.tess_edit.setPlaceholderText(tr("setup.tesseract_placeholder", L))

        # Buttons
        self.src_btn.setText(tr("setup.browse", L))
        self.out_btn.setText(tr("setup.browse", L))
        self.tmpl_btn.setText(tr("setup.browse", L))
        self.tess_btn.setText(tr("setup.browse", L))
        self.scan_btn.setText(tr("setup.scan", L))
        self.cancel_scan_btn.setText(tr("setup.cancel_scan", L))
        self.export_cfg_btn.setText(tr("setup.export_config", L))
        self.import_cfg_btn.setText(tr("setup.import_config", L))
        self.add_attr_btn.setText(tr("setup.add_attr", L))
        self.del_attr_btn.setText(tr("setup.del_attr", L))

        # Labels
        self.ocr_lang_label.setText(tr("setup.ocr_lang_label", L))
        self.drawing_mode_label.setText(tr("setup.drawing_mode_label", L))
        self.update_mode_label.setText(tr("setup.update_mode_label", L))
        self.tags_label.setText(tr("setup.tags_label", L))
        self.custom_attrs_label.setText(tr("setup.custom_attrs_label", L))
        self.depth_label.setText(tr("setup.depth_label", L))
        self.ai_service_label.setText(tr("setup.ai_service_label", L))
        self.ai_endpoint_label.setText(tr("setup.ai_endpoint_label", L))
        self.ai_key_label.setText(tr("setup.ai_key_label", L))
        self.ai_model_label.setText(tr("setup.ai_model_label", L))
        self.ai_max_chars_label.setText(tr("setup.ai_max_chars_label", L))
        self.ai_tag_mode_label.setText(tr("setup.ai_tag_mode_label", L))

        # Checkboxes
        self.copy_originals_cb.setText(tr("setup.copy_originals", L))
        self.extract_images_cb.setText(tr("setup.extract_images", L))
        self.embed_inline_cb.setText(tr("setup.embed_images_inline", L))
        self.embed_inline_cb.setToolTip(tr("setup.embed_images_inline_tooltip", L))
        self.ocr_max_side_label.setText(tr("setup.ocr_max_side_label", L))
        self.ocr_max_side_spin.setToolTip(tr("setup.ocr_max_side_tooltip", L))
        self.process_pool_cb.setText(tr("setup.process_pool_xml", L))
        self.process_pool_cb.setToolTip(tr("setup.process_pool_xml_tooltip", L))
        self.moc_cb.setText(tr("setup.generate_moc", L))
        self.folder_tags_cb.setText(tr("setup.folder_tags", L))
        self.title_dot_cb.setText(tr("setup.title_dot_replace", L))
        self.title_dot_edit.setToolTip(tr("setup.title_dot_replace_tooltip", L))
        self.ai_tags_cb.setText(tr("setup.ai_auto_tags", L))
        self.ai_summary_cb.setText(tr("setup.ai_auto_summary", L))

        # Table headers
        self.attrs_table.setHorizontalHeaderLabels([
            tr("setup.attr_key", L), tr("setup.attr_value", L)
        ])

        # ComboBox items (preserve current index)
        drawing_idx = self.drawing_mode_combo.currentIndex()
        self.drawing_mode_combo.clear()
        self.drawing_mode_combo.addItems([
            tr("setup.drawing_full", L),
            tr("setup.drawing_right_side", L),
            tr("setup.drawing_skip", L),
        ])
        self.drawing_mode_combo.setCurrentIndex(drawing_idx)

        update_idx = self.update_mode_combo.currentIndex()
        self.update_mode_combo.clear()
        self.update_mode_combo.addItems([
            tr("setup.update_overwrite", L),
            tr("setup.update_changed", L),
            tr("setup.update_skip", L),
        ])
        self.update_mode_combo.setCurrentIndex(update_idx)

        ai_preset_idx = self.ai_preset_combo.currentIndex()
        self.ai_preset_combo.currentIndexChanged.disconnect(self._on_ai_preset_changed)
        self.ai_preset_combo.clear()
        self.ai_preset_combo.addItems([
            tr("setup.ai_preset_custom", L),
            tr("setup.ai_preset_openai", L),
            tr("setup.ai_preset_ollama", L),
            tr("setup.ai_preset_lmstudio", L),
        ])
        self.ai_preset_combo.setCurrentIndex(ai_preset_idx)
        self.ai_preset_combo.currentIndexChanged.connect(self._on_ai_preset_changed)

        tag_mode_idx = self.ai_tag_mode_combo.currentIndex()
        self.ai_tag_mode_combo.clear()
        self.ai_tag_mode_combo.addItems([
            tr("setup.ai_tag_mode_free", L),
            tr("setup.ai_tag_mode_restrict", L),
            tr("setup.ai_tag_mode_extend", L),
        ])
        self.ai_tag_mode_combo.setCurrentIndex(tag_mode_idx)

        # Tooltips
        self.folder_tags_depth_spin.setToolTip(tr("setup.folder_tags_depth_tooltip", L))
        self.ai_max_chars_spin.setToolTip(tr("setup.ai_max_chars_tooltip", L))
        self.ai_tag_mode_combo.setToolTip(tr("setup.ai_tag_mode_tooltip", L))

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

    def _on_ai_preset_changed(self, idx: int):
        if 0 <= idx < len(_AI_PRESET_KEYS):
            preset_key = _AI_PRESET_KEYS[idx]
            preset = AI_PRESETS.get(preset_key, {})
            self.ai_endpoint_edit.setText(preset.get("endpoint", ""))
            self.ai_model_edit.setText(preset.get("model", ""))
        is_custom = (idx == 0)  # "custom" is always index 0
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
        self.extract_images_cb.setChecked(
            s.value("extract_images", "true") == "true"
        )
        self.embed_inline_cb.setChecked(
            s.value("embed_images_inline", "true") == "true"
        )
        self.embed_inline_cb.setEnabled(self.extract_images_cb.isChecked())
        self.drawing_mode_combo.setCurrentIndex(int(s.value("drawing_mode", "0")))
        self.update_mode_combo.setCurrentIndex(int(s.value("update_mode", "0")))
        self.ocr_max_side_spin.setValue(int(s.value("ocr_max_side", "4000")))
        self.process_pool_cb.setChecked(s.value("process_pool_xml", "false") == "true")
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

        # Title dot replacement
        self.title_dot_cb.setChecked(s.value("title_dot_replace_enabled", "false") == "true")
        self.title_dot_edit.setText(s.value("title_dot_replace_char", "_"))

        # AI settings – use index-based persistence
        ai_preset_idx = int(s.value("ai_preset_index", "0"))
        if 0 <= ai_preset_idx < self.ai_preset_combo.count():
            self.ai_preset_combo.setCurrentIndex(ai_preset_idx)
        self.ai_endpoint_edit.setText(s.value("ai_endpoint", ""))
        self.ai_key_edit.setText(decrypt_api_key(s.value("ai_key", "")))
        self.ai_model_edit.setText(s.value("ai_model", ""))
        self.ai_tags_cb.setChecked(s.value("ai_tags", "false") == "true")
        self.ai_summary_cb.setChecked(s.value("ai_summary", "false") == "true")
        self.ai_max_chars_spin.setValue(int(s.value("ai_max_chars", "32000")))
        ai_tag_mode_idx = int(s.value("ai_tag_mode_index", "0"))
        if 0 <= ai_tag_mode_idx < self.ai_tag_mode_combo.count():
            self.ai_tag_mode_combo.setCurrentIndex(ai_tag_mode_idx)

    def _save_settings(self):
        s = self._settings
        s.setValue("source_dir", self.src_edit.text().strip())
        s.setValue("output_dir", self.out_edit.text().strip())
        s.setValue("tesseract_cmd", self.tess_edit.text().strip())
        s.setValue("template_dir", self.tmpl_edit.text().strip())
        s.setValue("ocr_lang", self.ocr_lang_combo.currentText())
        s.setValue("copy_originals", "true" if self.copy_originals_cb.isChecked() else "false")
        s.setValue("extract_images", "true" if self.extract_images_cb.isChecked() else "false")
        s.setValue("embed_images_inline", "true" if self.embed_inline_cb.isChecked() else "false")
        s.setValue("drawing_mode", str(self.drawing_mode_combo.currentIndex()))
        s.setValue("update_mode", str(self.update_mode_combo.currentIndex()))
        s.setValue("ocr_max_side", str(self.ocr_max_side_spin.value()))
        s.setValue("process_pool_xml", "true" if self.process_pool_cb.isChecked() else "false")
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

        # Title dot replacement
        s.setValue("title_dot_replace_enabled", "true" if self.title_dot_cb.isChecked() else "false")
        s.setValue("title_dot_replace_char", self.title_dot_edit.text().strip())

        # AI settings – use index-based persistence
        s.setValue("ai_preset_index", str(self.ai_preset_combo.currentIndex()))
        s.setValue("ai_endpoint", self.ai_endpoint_edit.text().strip())
        s.setValue("ai_key", encrypt_api_key(self.ai_key_edit.text().strip()))
        s.setValue("ai_model", self.ai_model_edit.text().strip())
        s.setValue("ai_tags", "true" if self.ai_tags_cb.isChecked() else "false")
        s.setValue("ai_summary", "true" if self.ai_summary_cb.isChecked() else "false")
        s.setValue("ai_max_chars", str(self.ai_max_chars_spin.value()))
        s.setValue("ai_tag_mode_index", str(self.ai_tag_mode_combo.currentIndex()))

    # ------------------------------------------------------------------ #
    #  Browsing
    # ------------------------------------------------------------------ #

    def _browse_source(self):
        title = tr("setup.dialog_source", self._lang)
        d = QFileDialog.getExistingDirectory(self, title)
        if d:
            self.src_edit.setText(d)

    def _browse_output(self):
        title = tr("setup.dialog_output", self._lang)
        d = QFileDialog.getExistingDirectory(self, title)
        if d:
            self.out_edit.setText(d)

    def _browse_templates(self):
        title = tr("setup.dialog_templates", self._lang)
        d = QFileDialog.getExistingDirectory(self, title)
        if d:
            self.tmpl_edit.setText(d)

    def _browse_tesseract(self):
        title = tr("setup.dialog_tesseract", self._lang)
        f, _ = QFileDialog.getOpenFileName(
            self, title, "", "Executable (*.exe);;All files (*)"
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
    #  Settings export / import
    # ------------------------------------------------------------------ #

    _KNOWN_SETTINGS_KEYS = frozenset({
        "source_dir", "output_dir", "tesseract_cmd", "template_dir",
        "ocr_lang", "copy_originals", "extract_images", "embed_images_inline",
        "drawing_mode", "update_mode", "ocr_max_side", "process_pool_xml",
        "generate_moc", "tags", "custom_attrs_count",
        "folder_tags_enabled", "folder_tags_depth",
        "title_dot_replace_enabled", "title_dot_replace_char",
        "ai_preset_index", "ai_endpoint", "ai_key", "ai_model",
        "ai_tags", "ai_summary", "ai_max_chars", "ai_tag_mode_index",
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
        data.pop("ai_key", None)  # security: never export the API key

        L = self._lang
        file_path, _ = QFileDialog.getSaveFileName(
            self, tr("setup.dialog_save_config", L), "", "JSON (*.json)"
        )
        if not file_path:
            return
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError as e:
            QMessageBox.warning(
                self, tr("setup.error_save", L),
                tr("setup.error_save_msg", L).format(e),
            )

    def _import_settings(self):
        """Load settings from a JSON file into QSettings and refresh the UI."""
        L = self._lang
        file_path, _ = QFileDialog.getOpenFileName(
            self, tr("setup.dialog_load_config", L), "", "JSON (*.json)"
        )
        if not file_path:
            return

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            QMessageBox.warning(
                self, tr("setup.error_load", L),
                tr("setup.error_load_msg", L).format(e),
            )
            return

        if not isinstance(data, dict):
            QMessageBox.warning(
                self, tr("setup.invalid_format", L),
                tr("setup.invalid_format_msg", L),
            )
            return

        # Security: never import an API key from a JSON file
        data.pop("ai_key", None)

        # Validate keys – warn about unknowns but let the user decide
        unknown = [k for k in data if not self._is_known_setting_key(k)]
        if unknown:
            extra = "…" if len(unknown) > 15 else ""
            msg = tr("setup.unknown_keys_msg", L).format(
                ", ".join(unknown[:15]), extra
            )
            reply = QMessageBox.question(
                self, tr("setup.unknown_keys", L), msg,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Confirm
        reply = QMessageBox.question(
            self, tr("setup.import_config_title", L),
            tr("setup.import_config_confirm", L),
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

    def extract_images(self) -> bool:
        return self.extract_images_cb.isChecked()

    def embed_images_inline(self) -> bool:
        return self.embed_inline_cb.isChecked()

    def ocr_max_side(self) -> int:
        return self.ocr_max_side_spin.value()

    def process_pool_xml(self) -> bool:
        return self.process_pool_cb.isChecked()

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
        """Return the user-provided Tesseract path, or None to auto-detect
        (bundled exe, PATH, or typical install locations)."""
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

    def title_dot_replacement(self) -> str:
        """Return the dot-replacement string, or '' if the feature is disabled."""
        if self.title_dot_cb.isChecked():
            return self.title_dot_edit.text().strip()
        return ""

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

    def ai_tag_mode(self) -> str:
        idx = self.ai_tag_mode_combo.currentIndex()
        return ["free", "restrict", "extend"][idx]
