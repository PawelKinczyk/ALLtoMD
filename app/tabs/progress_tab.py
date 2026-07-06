import os
from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QProgressBar, QTextEdit, QTreeWidget,
    QTreeWidgetItem, QHeaderView, QAbstractItemView, QComboBox,
)
from PyQt6.QtCore import pyqtSignal, Qt, QPropertyAnimation
from PyQt6.QtGui import (
    QColor, QTextCharFormat, QTextCursor,
    QDragEnterEvent, QDropEvent,
)

from app.models.file_item import FileItem, FileType, DrawingMode


# Human-readable labels for file types
FILE_TYPE_LABELS = {
    FileType.PDF_TEXT:  "PDF (tekst)",
    FileType.PDF_SCAN:  "PDF (skan)",
    FileType.IMAGE:     "Obraz",
    FileType.DOCX:      "DOCX",
    FileType.XLSX:      "XLSX",
    FileType.PPTX:      "PPTX",
    FileType.TXT:       "TXT",
    FileType.MARKDOWN:  "Markdown",
    FileType.CSV:       "CSV",
    FileType.HTML:      "HTML",
    FileType.RTF:       "RTF",
    FileType.EPUB:      "EPUB",
    FileType.EMAIL:     "E-mail",
    FileType.ODT:       "ODT",
    FileType.ODS:       "ODS",
    FileType.ODP:       "ODP",
    FileType.HEIC:      "HEIC",
    FileType.OLD_DOC:   "Stary Office",
    FileType.OTHER:     "Inny",
}

# Colors for file types in the tree
FILE_TYPE_COLORS = {
    FileType.PDF_TEXT:  "#4fc3f7",
    FileType.PDF_SCAN:  "#ff8a65",
    FileType.IMAGE:     "#81c784",
    FileType.DOCX:      "#64b5f6",
    FileType.XLSX:      "#4db6ac",
    FileType.PPTX:      "#ffb74d",
    FileType.TXT:       "#e0e0e0",
    FileType.MARKDOWN:  "#ce93d8",
    FileType.CSV:       "#26a69a",
    FileType.HTML:      "#ff7043",
    FileType.RTF:       "#90a4ae",
    FileType.EPUB:      "#a5d6a7",
    FileType.EMAIL:     "#80cbc4",
    FileType.ODT:       "#a5d6a7",
    FileType.ODS:       "#4db6ac",
    FileType.ODP:       "#ffb74d",
    FileType.HEIC:      "#ef9a9a",
    FileType.OLD_DOC:   "#ff4444",
    FileType.OTHER:     "#9e9e9e",
}

DRAWING_MODE_OPTIONS = ["full", "right_side", "skip"]
DRAWING_MODE_LABELS = {
    "full":       "Cały dokument",
    "right_side": "Tabela rysunkowa",
    "skip":       "Pomiń",
}


class DropTreeWidget(QTreeWidget):
    """A QTreeWidget that accepts file drag-and-drop."""

    file_dropped = pyqtSignal(object)  # carries Path

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            p = Path(path)
            if p.is_file():
                self.file_dropped.emit(p)


class ProgressTab(QWidget):
    convert_requested = pyqtSignal()
    cancel_convert_requested = pyqtSignal()
    preview_requested = pyqtSignal(object)   # carries FileItem
    file_dropped = pyqtSignal(object)        # carries Path

    COL_CHECK = 0
    COL_NAME = 1
    COL_TYPE = 2
    COL_PAGES = 3
    COL_SIZE = 4
    COL_DRAWING_MODE = 5
    COL_STATUS = 6

    def __init__(self):
        super().__init__()
        self._output_dir: Path | None = None
        self._items: list[FileItem] = []
        self._progress_anim: QPropertyAnimation | None = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # Summary bar
        self.summary_label = QLabel("Gotowy do konwersji.")
        layout.addWidget(self.summary_label)

        # --- File tree ---
        self.tree = DropTreeWidget()
        self.tree.setHeaderLabels([
            "", "Nazwa pliku", "Typ", "Stron", "Rozmiar", "Tryb rysunku", "Status"
        ])
        self.tree.setColumnWidth(self.COL_CHECK, 30)
        self.tree.setColumnWidth(self.COL_NAME, 260)
        self.tree.setColumnWidth(self.COL_TYPE, 110)
        self.tree.setColumnWidth(self.COL_PAGES, 55)
        self.tree.setColumnWidth(self.COL_SIZE, 70)
        self.tree.setColumnWidth(self.COL_DRAWING_MODE, 150)
        self.tree.setColumnWidth(self.COL_STATUS, 50)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree.file_dropped.connect(self.file_dropped.emit)
        header = self.tree.header()
        header.setStretchLastSection(True)
        layout.addWidget(self.tree)

        # Select / deselect buttons
        sel_row = QHBoxLayout()
        self.select_all_btn = QPushButton("Zaznacz wszystkie")
        self.select_all_btn.clicked.connect(self._select_all)
        self.deselect_all_btn = QPushButton("Odznacz wszystkie")
        self.deselect_all_btn.clicked.connect(self._deselect_all)
        sel_info = QLabel("")
        sel_info.setAlignment(Qt.AlignmentFlag.AlignRight)
        sel_row.addWidget(self.select_all_btn)
        sel_row.addWidget(self.deselect_all_btn)
        sel_row.addStretch()
        sel_row.addWidget(sel_info)
        layout.addLayout(sel_row)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self._progress_anim = QPropertyAnimation(self.progress_bar, b"value")
        self._progress_anim.setDuration(300)
        layout.addWidget(self.progress_bar)

        # Current file label
        self.current_label = QLabel("")
        self.current_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.current_label)

        # Log
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setFontFamily("Consolas")
        self.log_edit.document().setMaximumBlockCount(5000)
        layout.addWidget(self.log_edit)

        # Buttons row 1 – Convert / Cancel
        btn_row = QHBoxLayout()
        self.start_btn = QPushButton("Rozpocznij konwersję")
        self.start_btn.setMinimumHeight(40)
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self.convert_requested)

        self.cancel_btn = QPushButton("Anuluj konwersję")
        self.cancel_btn.setMinimumHeight(40)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel_convert_requested)

        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.cancel_btn)
        layout.addLayout(btn_row)

        # Buttons row 2 – Open output / Clear log
        btn_row2 = QHBoxLayout()
        self.open_output_btn = QPushButton("Otwórz folder wynikowy")
        self.open_output_btn.setMinimumHeight(36)
        self.open_output_btn.setEnabled(False)
        self.open_output_btn.clicked.connect(self._open_output)

        self.clear_btn = QPushButton("Wyczyść log")
        self.clear_btn.clicked.connect(self.log_edit.clear)

        btn_row2.addWidget(self.open_output_btn)
        btn_row2.addWidget(self.clear_btn)

        self.obsidian_btn = QPushButton("Otwórz w Obsidianie")
        self.obsidian_btn.setMinimumHeight(36)
        self.obsidian_btn.setEnabled(False)
        self.obsidian_btn.setToolTip("Folder nie jest vaultem Obsidian")
        self.obsidian_btn.clicked.connect(self._open_obsidian)
        btn_row2.addWidget(self.obsidian_btn)

        layout.addLayout(btn_row2)

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #

    def set_summary(self, items: list[FileItem], default_mode: DrawingMode = DrawingMode.FULL):
        self._items = items
        self.tree.clear()
        total = len(items)
        large = sum(1 for i in items if i.is_large_format)

        for item in items:
            tree_item = QTreeWidgetItem()
            tree_item.setCheckState(self.COL_CHECK, Qt.CheckState.Checked)
            tree_item.setText(self.COL_NAME, item.source_path.name)
            tree_item.setText(self.COL_TYPE, FILE_TYPE_LABELS.get(item.file_type, "?"))
            tree_item.setText(self.COL_PAGES, str(item.page_count))
            tree_item.setText(self.COL_SIZE, self._format_size(item.size_bytes))
            tree_item.setText(self.COL_STATUS, "")
            tree_item.setData(0, Qt.ItemDataRole.UserRole, item)

            # Color code by type
            color = FILE_TYPE_COLORS.get(item.file_type, "#ffffff")
            tree_item.setForeground(self.COL_TYPE, QColor(color))

            if item.is_large_format:
                tree_item.setText(self.COL_NAME, f"📐 {item.source_path.name}")
                # Per-file DrawingMode dropdown
                item.drawing_mode = default_mode
                combo = QComboBox()
                for mode_key in DRAWING_MODE_OPTIONS:
                    combo.addItem(DRAWING_MODE_LABELS[mode_key], mode_key)
                combo.setCurrentIndex(DRAWING_MODE_OPTIONS.index(item.drawing_mode.value))
                combo.currentIndexChanged.connect(
                    lambda idx, it=item, cb=combo: self._on_drawing_mode_changed(it, cb)
                )
                self.tree.setItemWidget(tree_item, self.COL_DRAWING_MODE, combo)

            if item.error:
                tree_item.setForeground(self.COL_NAME, QColor("#ff4444"))
                tree_item.setToolTip(self.COL_NAME, item.error)

            self.tree.addTopLevelItem(tree_item)

        self.summary_label.setText(
            f"Znaleziono {total} plików, w tym {large} rysunków wielkoformatowych."
        )
        self.start_btn.setEnabled(total > 0)
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(0)
        self._update_selection_info()

    def add_item(self, item: FileItem, default_mode: DrawingMode = DrawingMode.FULL):
        """Append a single item to the existing tree (used by watch mode)."""
        tree_item = QTreeWidgetItem()
        tree_item.setCheckState(self.COL_CHECK, Qt.CheckState.Checked)
        tree_item.setText(self.COL_NAME, item.source_path.name)
        tree_item.setText(self.COL_TYPE, FILE_TYPE_LABELS.get(item.file_type, "?"))
        tree_item.setText(self.COL_PAGES, str(item.page_count))
        tree_item.setText(self.COL_SIZE, self._format_size(item.size_bytes))
        tree_item.setText(self.COL_STATUS, "")
        tree_item.setData(0, Qt.ItemDataRole.UserRole, item)

        color = FILE_TYPE_COLORS.get(item.file_type, "#ffffff")
        tree_item.setForeground(self.COL_TYPE, QColor(color))

        if item.is_large_format:
            tree_item.setText(self.COL_NAME, f"\U0001f4d0 {item.source_path.name}")
            item.drawing_mode = default_mode
            combo = QComboBox()
            for mode_key in DRAWING_MODE_OPTIONS:
                combo.addItem(DRAWING_MODE_LABELS[mode_key], mode_key)
            combo.setCurrentIndex(DRAWING_MODE_OPTIONS.index(item.drawing_mode.value))
            combo.currentIndexChanged.connect(
                lambda idx, it=item, cb=combo: self._on_drawing_mode_changed(it, cb)
            )
            self.tree.setItemWidget(tree_item, self.COL_DRAWING_MODE, combo)

        if item.error:
            tree_item.setForeground(self.COL_NAME, QColor("#ff4444"))
            tree_item.setToolTip(self.COL_NAME, item.error)

        self.tree.addTopLevelItem(tree_item)
        self._update_selection_info()

    def _on_drawing_mode_changed(self, item: FileItem, combo: QComboBox):
        mode_str = combo.currentData()
        if mode_str in DRAWING_MODE_OPTIONS:
            item.drawing_mode = DrawingMode(mode_str)

    def checked_items(self) -> list[FileItem]:
        """Return only items whose checkbox is checked."""
        checked: list[FileItem] = []
        for i in range(self.tree.topLevelItemCount()):
            tree_item = self.tree.topLevelItem(i)
            if tree_item.checkState(self.COL_CHECK) == Qt.CheckState.Checked:
                item = tree_item.data(0, Qt.ItemDataRole.UserRole)
                if item:
                    checked.append(item)
        return checked

    def update_item_status(self, item: FileItem, status: str, error: str = ""):
        """Update the tree status for a specific item after conversion.

        Sets a status symbol in COL_STATUS: ✓ (ok), ✗ (error), ⏳ (skipped/pending).
        """
        for i in range(self.tree.topLevelItemCount()):
            tree_item = self.tree.topLevelItem(i)
            if tree_item.data(0, Qt.ItemDataRole.UserRole) is item:
                if status == "ok":
                    tree_item.setText(self.COL_STATUS, "✓")
                    tree_item.setForeground(self.COL_STATUS, QColor("#00cc44"))
                    tree_item.setForeground(self.COL_NAME, QColor("#00cc44"))
                elif status == "error":
                    tree_item.setText(self.COL_STATUS, "✗")
                    tree_item.setForeground(self.COL_STATUS, QColor("#ff4444"))
                    tree_item.setForeground(self.COL_NAME, QColor("#ff4444"))
                    if error:
                        tree_item.setToolTip(self.COL_NAME, error)
                elif status == "skipped":
                    tree_item.setText(self.COL_STATUS, "⏳")
                    tree_item.setForeground(self.COL_STATUS, QColor("#2196f3"))
                    tree_item.setForeground(self.COL_NAME, QColor("#ffaa00"))
                break

    def update_progress(self, current: int, total: int, filename: str):
        self.progress_bar.setMaximum(total)
        self._progress_anim.stop()
        self._progress_anim.setStartValue(self.progress_bar.value())
        self._progress_anim.setEndValue(current)
        self._progress_anim.start()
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

    def set_output_dir(self, path: Path | None):
        self._output_dir = path
        self.open_output_btn.setEnabled(path is not None)
        # Check if it's an Obsidian vault
        is_vault = path is not None and (path / ".obsidian").is_dir()
        self.obsidian_btn.setEnabled(is_vault)
        if not is_vault and path is not None:
            self.obsidian_btn.setToolTip("Folder nie jest vaultem Obsidian (brak folderu .obsidian)")
        elif is_vault:
            self.obsidian_btn.setToolTip("")

    def on_conversion_started(self):
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.open_output_btn.setEnabled(False)
        self.obsidian_btn.setEnabled(False)
        self.select_all_btn.setEnabled(False)
        self.deselect_all_btn.setEnabled(False)

    def on_finished(self):
        self.current_label.setText("Konwersja zakończona.")
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.open_output_btn.setEnabled(self._output_dir is not None)
        self.obsidian_btn.setEnabled(
            self._output_dir is not None and (self._output_dir / ".obsidian").is_dir()
        )
        self.select_all_btn.setEnabled(True)
        self.deselect_all_btn.setEnabled(True)
        self.append_log("=== Konwersja zakończona ===", "info")

    def reset(self):
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.open_output_btn.setEnabled(False)
        self.select_all_btn.setEnabled(True)
        self.deselect_all_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.current_label.setText("")
        self.tree.clear()

    # ------------------------------------------------------------------ #
    #  Slots
    # ------------------------------------------------------------------ #

    def _select_all(self):
        for i in range(self.tree.topLevelItemCount()):
            self.tree.topLevelItem(i).setCheckState(self.COL_CHECK, Qt.CheckState.Checked)
        self._update_selection_info()

    def _deselect_all(self):
        for i in range(self.tree.topLevelItemCount()):
            self.tree.topLevelItem(i).setCheckState(self.COL_CHECK, Qt.CheckState.Unchecked)
        self._update_selection_info()

    def _update_selection_info(self):
        total = self.tree.topLevelItemCount()
        checked = sum(
            1 for i in range(total)
            if self.tree.topLevelItem(i).checkState(self.COL_CHECK) == Qt.CheckState.Checked
        )
        self.summary_label.setText(
            f"Wybrano {checked} z {total} plików do konwersji."
        )
        self.start_btn.setEnabled(checked > 0)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        """Double-click a file to preview its Markdown output."""
        file_item = item.data(0, Qt.ItemDataRole.UserRole)
        if file_item and column != self.COL_CHECK:
            self.preview_requested.emit(file_item)

    def _open_output(self):
        if self._output_dir and self._output_dir.exists():
            os.startfile(str(self._output_dir))

    def _open_obsidian(self):
        if not self._output_dir:
            return
        from urllib.parse import quote
        from PyQt6.QtGui import QDesktopServices
        from PyQt6.QtCore import QUrl
        vault_name = quote(self._output_dir.name, safe='')
        url = f"obsidian://open?vault={vault_name}"
        QDesktopServices.openUrl(QUrl(url))

    @staticmethod
    def _format_size(size_bytes: int) -> str:
        if size_bytes >= 1_000_000:
            return f"{size_bytes / 1_000_000:.1f} MB"
        if size_bytes >= 1_000:
            return f"{size_bytes / 1_000:.0f} KB"
        return f"{size_bytes} B"
