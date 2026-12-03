from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QProgressBar, QTextEdit, QTreeWidget,
    QTreeWidgetItem, QHeaderView, QAbstractItemView, QComboBox,
    QLineEdit,
)
from PyQt6.QtCore import pyqtSignal, Qt, QPropertyAnimation
from PyQt6.QtGui import (
    QColor, QTextCharFormat, QTextCursor,
    QDragEnterEvent, QDropEvent, QFont,
)

from app.models.file_item import FileItem, FileType, DrawingMode
from app.utils.i18n import tr, get_language


# Mapping: FileType → i18n key
_FILE_TYPE_I18N = {
    FileType.PDF_TEXT:  "filetype.pdf_text",
    FileType.PDF_SCAN:  "filetype.pdf_scan",
    FileType.IMAGE:     "filetype.image",
    FileType.DOCX:      "filetype.docx",
    FileType.XLSX:      "filetype.xlsx",
    FileType.PPTX:      "filetype.pptx",
    FileType.DOC:       "filetype.doc",
    FileType.XLS:       "filetype.xls",
    FileType.TXT:       "filetype.txt",
    FileType.MARKDOWN:  "filetype.markdown",
    FileType.CSV:       "filetype.csv",
    FileType.HTML:      "filetype.html",
    FileType.RTF:       "filetype.rtf",
    FileType.EPUB:      "filetype.epub",
    FileType.EMAIL:     "filetype.email",
    FileType.ODT:       "filetype.odt",
    FileType.ODS:       "filetype.ods",
    FileType.ODP:       "filetype.odp",
    FileType.HEIC:      "filetype.heic",
    FileType.OLD_DOC:   "filetype.old_doc",
    FileType.ARCHIVE:   "filetype.archive",
    FileType.OTHER:     "filetype.other",
}

# Mapping: drawing mode value → i18n key
_DRAWING_MODE_I18N = {
    "full":       "drawing.full",
    "right_side": "drawing.right_side",
    "skip":       "drawing.skip",
}

DRAWING_MODE_OPTIONS = ["full", "right_side", "skip"]

# Sync preview: status → (i18n key, colour)
_SYNC_STATUS = {
    "new":         ("sync.new", "#4fc3f7"),
    "changed":     ("sync.changed", "#ffb74d"),
    "unchanged":   ("sync.unchanged", "#9e9e9e"),
    "manual":      ("sync.manual", "#ce93d8"),
    "unsupported": ("sync.unsupported", "#ff4444"),
}

# Tree item data role holding an OrphanNote (rows for notes to remove);
# Qt.ItemDataRole.UserRole holds the FileItem of normal rows.
ORPHAN_ROLE = Qt.ItemDataRole.UserRole + 1

# Colors for file types
FILE_TYPE_COLORS = {
    FileType.PDF_TEXT:  "#4fc3f7",
    FileType.PDF_SCAN:  "#ff8a65",
    FileType.IMAGE:     "#81c784",
    FileType.DOCX:      "#64b5f6",
    FileType.XLSX:      "#4db6ac",
    FileType.PPTX:      "#ffb74d",
    FileType.DOC:       "#64b5f6",
    FileType.XLS:       "#4db6ac",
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
    FileType.ARCHIVE:   "#ffb74d",
    FileType.OTHER:     "#9e9e9e",
}

# Flat list of FileTypes for the filter combo (order matters)
_FILTERABLE_TYPES = [
    FileType.PDF_TEXT, FileType.PDF_SCAN, FileType.IMAGE,
    FileType.DOCX, FileType.XLSX, FileType.PPTX,
    FileType.DOC, FileType.XLS,
    FileType.TXT, FileType.MARKDOWN, FileType.CSV,
    FileType.HTML, FileType.RTF, FileType.EPUB,
    FileType.EMAIL, FileType.ODT, FileType.ODS, FileType.ODP,
    FileType.HEIC, FileType.OLD_DOC, FileType.ARCHIVE, FileType.OTHER,
]


class DropTreeWidget(QTreeWidget):
    """A QTreeWidget that accepts file drag-and-drop."""

    file_dropped = pyqtSignal(object)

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
    preview_requested = pyqtSignal(object)
    file_dropped = pyqtSignal(object)
    inbox_requested = pyqtSignal()
    add_external_requested = pyqtSignal()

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
        self._lang = get_language()
        self._filter_text = ""
        self._filter_type: FileType | None = None
        self._build_ui()

    # ------------------------------------------------------------------ #
    #  UI
    # ------------------------------------------------------------------ #

    def _build_ui(self):
        L = self._lang
        layout = QVBoxLayout(self)
        layout.setSpacing(6)

        # ── Stats bar ──────────────────────────────────────────────
        self.stats_label = QLabel(tr("progress.ready", L))
        self.stats_label.setStyleSheet(
            "color: #888; font-size: 12px; padding: 2px 0;"
        )
        layout.addWidget(self.stats_label)

        # ── Filter bar ─────────────────────────────────────────────
        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(tr("progress.filter_placeholder", L))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self._apply_filter)
        filter_row.addWidget(self.filter_edit, 2)

        self.type_filter_combo = QComboBox()
        self.type_filter_combo.addItem(tr("progress.filter_all_types", L), None)
        for ft in _FILTERABLE_TYPES:
            key = _FILE_TYPE_I18N.get(ft, "filetype.other")
            self.type_filter_combo.addItem(tr(key, L), ft)
        self.type_filter_combo.currentIndexChanged.connect(self._apply_filter)
        filter_row.addWidget(self.type_filter_combo, 1)

        layout.addLayout(filter_row)

        # ── Select toolbar ─────────────────────────────────────────
        sel_toolbar = QHBoxLayout()
        sel_toolbar.setSpacing(4)

        self.select_all_btn = QPushButton(tr("progress.select_all", L))
        self.select_all_btn.clicked.connect(self._select_all)
        sel_toolbar.addWidget(self.select_all_btn)

        self.deselect_all_btn = QPushButton(tr("progress.deselect_all", L))
        self.deselect_all_btn.clicked.connect(self._deselect_all)
        sel_toolbar.addWidget(self.deselect_all_btn)

        self.invert_btn = QPushButton(tr("progress.invert", L))
        self.invert_btn.clicked.connect(self._invert_selection)
        sel_toolbar.addWidget(self.invert_btn)

        self.inbox_btn = QPushButton(tr("progress.inbox", L))
        self.inbox_btn.setToolTip(tr("progress.inbox_tip", L))
        self.inbox_btn.clicked.connect(self.inbox_requested)
        sel_toolbar.addWidget(self.inbox_btn)

        self.add_external_btn = QPushButton(tr("progress.add_external", L))
        self.add_external_btn.setToolTip(tr("progress.add_external_tip", L))
        self.add_external_btn.clicked.connect(self.add_external_requested)
        sel_toolbar.addWidget(self.add_external_btn)

        sel_toolbar.addStretch()

        # Unsupported hint
        self.unsupported_hint = QLabel("")
        self.unsupported_hint.setStyleSheet("color: #ff8a65; font-size: 11px;")
        self.unsupported_hint.setVisible(False)
        sel_toolbar.addWidget(self.unsupported_hint)

        layout.addLayout(sel_toolbar)

        # ── File tree ──────────────────────────────────────────────
        self.tree = DropTreeWidget()
        self.tree.setHeaderLabels([
            "", tr("progress.file", L), tr("progress.type", L),
            tr("progress.pages", L), tr("progress.size", L),
            tr("progress.drawing_mode", L), tr("progress.status", L),
        ])
        self.tree.setColumnWidth(self.COL_CHECK, 30)
        self.tree.setColumnWidth(self.COL_NAME, 270)
        self.tree.setColumnWidth(self.COL_TYPE, 110)
        self.tree.setColumnWidth(self.COL_PAGES, 50)
        self.tree.setColumnWidth(self.COL_SIZE, 65)
        self.tree.setColumnWidth(self.COL_DRAWING_MODE, 150)
        self.tree.setColumnWidth(self.COL_STATUS, 130)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setRootIsDecorated(False)
        self.tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree.itemChanged.connect(self._on_item_changed)
        self.tree.file_dropped.connect(self.file_dropped.emit)
        header = self.tree.header()
        header.setStretchLastSection(True)
        layout.addWidget(self.tree, 1)

        # ── Progress bar & current label ───────────────────────────
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setMaximumHeight(14)
        self._progress_anim = QPropertyAnimation(self.progress_bar, b"value")
        self._progress_anim.setDuration(300)
        layout.addWidget(self.progress_bar)

        self.current_label = QLabel("")
        self.current_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.current_label.setStyleSheet("color: #888; font-size: 12px;")
        layout.addWidget(self.current_label)

        # ── Log ────────────────────────────────────────────────────
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setFontFamily("Consolas")
        self.log_edit.setMaximumHeight(120)
        self.log_edit.document().setMaximumBlockCount(2000)
        layout.addWidget(self.log_edit)

        # ── Action buttons ─────────────────────────────────────────
        btn_row = QHBoxLayout()
        self.start_btn = QPushButton(tr("progress.start", L))
        self.start_btn.setMinimumHeight(38)
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self.convert_requested)
        btn_row.addWidget(self.start_btn)

        self.cancel_btn = QPushButton(tr("progress.cancel", L))
        self.cancel_btn.setMinimumHeight(38)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel_convert_requested)
        btn_row.addWidget(self.cancel_btn)

        self.open_output_btn = QPushButton(tr("progress.open_output", L))
        self.open_output_btn.setMinimumHeight(36)
        self.open_output_btn.setEnabled(False)
        self.open_output_btn.clicked.connect(self._open_output)
        btn_row.addWidget(self.open_output_btn)

        self.clear_btn = QPushButton(tr("progress.clear_log", L))
        self.clear_btn.clicked.connect(self.log_edit.clear)
        btn_row.addWidget(self.clear_btn)

        self.obsidian_btn = QPushButton(tr("progress.open_obsidian", L))
        self.obsidian_btn.setMinimumHeight(36)
        self.obsidian_btn.setEnabled(False)
        self.obsidian_btn.setToolTip(tr("progress.not_vault", L))
        self.obsidian_btn.clicked.connect(self._open_obsidian)
        btn_row.addWidget(self.obsidian_btn)

        layout.addLayout(btn_row)

    # ------------------------------------------------------------------ #
    #  Retranslate
    # ------------------------------------------------------------------ #

    def retranslate(self, lang: str) -> None:
        self._lang = lang
        L = lang

        if self._items:
            self._update_stats()
        else:
            self.stats_label.setText(tr("progress.ready", L))

        self.filter_edit.setPlaceholderText(tr("progress.filter_placeholder", L))

        # Rebuild type filter combo (preserve selection)
        sel_type = self.type_filter_combo.currentData()
        self.type_filter_combo.blockSignals(True)
        self.type_filter_combo.clear()
        self.type_filter_combo.addItem(tr("progress.filter_all_types", L), None)
        for ft in _FILTERABLE_TYPES:
            key = _FILE_TYPE_I18N.get(ft, "filetype.other")
            self.type_filter_combo.addItem(tr(key, L), ft)
        # Restore selection
        if sel_type is not None:
            for i in range(self.type_filter_combo.count()):
                if self.type_filter_combo.itemData(i) == sel_type:
                    self.type_filter_combo.setCurrentIndex(i)
                    break
        self.type_filter_combo.blockSignals(False)

        self.tree.setHeaderLabels([
            "", tr("progress.file", L), tr("progress.type", L),
            tr("progress.pages", L), tr("progress.size", L),
            tr("progress.drawing_mode", L), tr("progress.status", L),
        ])

        self.select_all_btn.setText(tr("progress.select_all", L))
        self.deselect_all_btn.setText(tr("progress.deselect_all", L))
        self.invert_btn.setText(tr("progress.invert", L))
        self.inbox_btn.setText(tr("progress.inbox", L))
        self.inbox_btn.setToolTip(tr("progress.inbox_tip", L))
        self.add_external_btn.setText(tr("progress.add_external", L))
        self.add_external_btn.setToolTip(tr("progress.add_external_tip", L))
        self.start_btn.setText(tr("progress.start", L))
        self.cancel_btn.setText(tr("progress.cancel", L))
        self.open_output_btn.setText(tr("progress.open_output", L))
        self.clear_btn.setText(tr("progress.clear_log", L))
        self.obsidian_btn.setText(tr("progress.open_obsidian", L))

        if self._output_dir and not (self._output_dir / ".obsidian").is_dir():
            self.obsidian_btn.setToolTip(tr("progress.not_vault", L))
        else:
            self.obsidian_btn.setToolTip("")

        self._apply_filter()

    # ------------------------------------------------------------------ #
    #  Filter
    # ------------------------------------------------------------------ #

    def _apply_filter(self):
        """Filter tree by text (filename) and selected file type."""
        for tree_item, combo in getattr(self, "_pending_widgets", []):
            if tree_item.treeWidget() is self.tree:
                self.tree.setItemWidget(tree_item, self.COL_DRAWING_MODE, combo)
        self._pending_widgets = []
        self._filter_text = self.filter_edit.text().lower().strip()
        idx = self.type_filter_combo.currentIndex()
        self._filter_type = self.type_filter_combo.itemData(idx)

        visible_count = 0
        for i in range(self.tree.topLevelItemCount()):
            tree_item = self.tree.topLevelItem(i)
            item: FileItem = tree_item.data(0, Qt.ItemDataRole.UserRole)
            if item is None:
                tree_item.setHidden(False)
                visible_count += 1
                continue

            show = True
            # Text filter
            if self._filter_text and self._filter_text not in item.source_path.name.lower():
                show = False
            # Type filter
            if show and self._filter_type is not None and item.file_type != self._filter_type:
                show = False

            tree_item.setHidden(not show)
            if show:
                visible_count += 1

        self._update_stats(visible_count)

    # ------------------------------------------------------------------ #
    #  Stats
    # ------------------------------------------------------------------ #

    def _update_stats(self, visible_after_filter: int | None = None):
        """Refresh the stats bar and selection info."""
        L = self._lang
        total = self.tree.topLevelItemCount()
        checked = sum(
            1 for i in range(total)
            if not self.tree.topLevelItem(i).isHidden()
            and self.tree.topLevelItem(i).checkState(self.COL_CHECK) == Qt.CheckState.Checked
        )
        unsupported = sum(
            1 for i in range(total)
            if self.tree.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole) is not None
            and not getattr(self.tree.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole), 'supported', True)
        )

        if visible_after_filter is None:
            visible_after_filter = total

        # Build stats text
        unsup_str = ""
        if unsupported > 0:
            unsup_str = " · " + tr("progress.unsupported_count", L).format(unsupported)
            self.unsupported_hint.setText(tr("progress.unsupported_hint", L))
            self.unsupported_hint.setVisible(True)
        else:
            self.unsupported_hint.setVisible(False)

        text = tr("progress.stats_format", L).format(str(total), str(checked), unsup_str)
        counts: dict[str, int] = {}
        for i in range(total):
            ti = self.tree.topLevelItem(i)
            fi = ti.data(0, Qt.ItemDataRole.UserRole)
            if fi is not None and getattr(fi, "sync_status", ""):
                counts[fi.sync_status] = counts.get(fi.sync_status, 0) + 1
            elif ti.data(0, ORPHAN_ROLE) is not None:
                counts["remove"] = counts.get("remove", 0) + 1
        if counts:
            text += "  |  " + tr("sync.summary", L).format(
                counts.get("new", 0), counts.get("changed", 0),
                counts.get("unchanged", 0), counts.get("remove", 0))
        self.stats_label.setText(text)
        self.start_btn.setEnabled(checked > 0)

    # ------------------------------------------------------------------ #
    #  Helpers
    # ------------------------------------------------------------------ #

    def _file_type_label(self, ft: FileType) -> str:
        key = _FILE_TYPE_I18N.get(ft, "filetype.other")
        return tr(key, self._lang)

    def _drawing_mode_label(self, mode_val: str) -> str:
        key = _DRAWING_MODE_I18N.get(mode_val, "drawing.full")
        return tr(key, self._lang)

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #

    def set_summary(self, items: list[FileItem], default_mode: DrawingMode = DrawingMode.FULL,
                    uncheck_unchanged: bool = False):
        """Fill the tree. ``uncheck_unchanged`` pre-unchecks files the sync
        preview found unchanged (nothing to do in "changed only" mode)."""
        self._items = items
        self.tree.clear()
        self._uncheck_unchanged = uncheck_unchanged
        for item in items:
            self.tree.addTopLevelItem(self._build_row(item, default_mode))
        self.progress_bar.setMaximum(len(items) or 1)
        self.progress_bar.setValue(0)
        self._apply_filter()

    def add_item(self, item: FileItem, default_mode: DrawingMode = DrawingMode.FULL):
        self.tree.addTopLevelItem(self._build_row(item, default_mode))
        self._apply_filter()

    def _build_row(self, item: FileItem, default_mode: DrawingMode) -> QTreeWidgetItem:
        L = self._lang
        tree_item = QTreeWidgetItem()
        checked = True
        if item.sync_status == "manual" or (
            item.sync_status == "unchanged" and getattr(self, "_uncheck_unchanged", False)
        ):
            checked = False
        tree_item.setCheckState(
            self.COL_CHECK, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        name = item.source_path.name
        if item.origin == "inbox":
            name = f"📥 {name}"
        elif item.origin == "external":
            name = f"➕ {name}"
        tree_item.setText(self.COL_NAME, name)
        if item.vault_rel is not None:
            tree_item.setToolTip(
                self.COL_NAME,
                f"{item.source_path}\n→ {Path(item.vault_rel).with_suffix('.md').as_posix()}")
        tree_item.setText(self.COL_TYPE, self._file_type_label(item.file_type))
        tree_item.setText(self.COL_PAGES, str(item.page_count))
        tree_item.setText(self.COL_SIZE, self._format_size(item.size_bytes))
        self._set_sync_status(tree_item, item)
        tree_item.setData(0, Qt.ItemDataRole.UserRole, item)

        color = FILE_TYPE_COLORS.get(item.file_type, "#ffffff")
        tree_item.setForeground(self.COL_TYPE, QColor(color))
        indicator = QColor(color)
        indicator.setAlpha(40)
        tree_item.setBackground(self.COL_NAME, indicator)

        if not item.supported:
            dim = QColor("#666666")
            for col in (self.COL_NAME, self.COL_TYPE, self.COL_PAGES, self.COL_SIZE):
                tree_item.setForeground(col, dim)
            font = tree_item.font(self.COL_NAME)
            font.setItalic(True)
            tree_item.setFont(self.COL_NAME, font)
            tree_item.setText(self.COL_NAME, f"⚠ {item.source_path.name}")

        if item.is_large_format:
            if item.supported:
                tree_item.setText(self.COL_NAME, f"📐 {item.source_path.name}")
            item.drawing_mode = default_mode
            combo = QComboBox()
            for mode_key in DRAWING_MODE_OPTIONS:
                combo.addItem(self._drawing_mode_label(mode_key), mode_key)
            combo.setCurrentIndex(DRAWING_MODE_OPTIONS.index(item.drawing_mode.value))
            combo.currentIndexChanged.connect(
                lambda idx, it=item, cb=combo: self._on_drawing_mode_changed(it, cb)
            )
            # The widget can only be set once the row is in the tree.
            self._pending_widgets = getattr(self, "_pending_widgets", [])
            self._pending_widgets.append((tree_item, combo))

        if item.error:
            tree_item.setForeground(self.COL_NAME, QColor("#ff4444"))
            tree_item.setToolTip(self.COL_NAME, item.error)
        return tree_item

    def _set_sync_status(self, tree_item: QTreeWidgetItem, item: FileItem):
        L = self._lang
        if item.origin == "inbox":
            key, color = "sync.inbox", "#80cbc4"
        elif item.origin == "external":
            exists = (self._output_dir is not None and item.vault_rel is not None
                      and (self._output_dir / Path(item.vault_rel).with_suffix(".md")).exists())
            key, color = ("sync.replaces", "#ffb74d") if exists else ("sync.external", "#80cbc4")
        elif item.sync_status in _SYNC_STATUS:
            key, color = _SYNC_STATUS[item.sync_status]
        else:
            tree_item.setText(self.COL_STATUS, "")
            return
        tree_item.setText(self.COL_STATUS, tr(key, L))
        tree_item.setForeground(self.COL_STATUS, QColor(color))
        if item.sync_status == "manual":
            tree_item.setToolTip(self.COL_STATUS, tr("sync.manual_tip", L))

    def set_orphans(self, orphans: list):
        """Add rows for notes whose source file was deleted (checked = remove)."""
        L = self._lang
        for o in orphans:
            ti = QTreeWidgetItem()
            ti.setCheckState(self.COL_CHECK, Qt.CheckState.Checked)
            ti.setText(self.COL_NAME, f"🗑 {o.note_rel}")
            ti.setToolTip(self.COL_NAME, o.source)
            ti.setText(self.COL_TYPE, "—")
            ti.setText(self.COL_STATUS, tr("sync.remove", L))
            ti.setToolTip(self.COL_STATUS, tr("sync.remove_tip", L))
            red = QColor("#ff6b6b")
            ti.setForeground(self.COL_NAME, red)
            ti.setForeground(self.COL_STATUS, red)
            ti.setData(0, ORPHAN_ROLE, o)
            self.tree.addTopLevelItem(ti)
        self._apply_filter()

    def checked_orphans(self) -> list:
        out = []
        for i in range(self.tree.topLevelItemCount()):
            ti = self.tree.topLevelItem(i)
            o = ti.data(0, ORPHAN_ROLE)
            if o is not None and ti.checkState(self.COL_CHECK) == Qt.CheckState.Checked:
                out.append(o)
        return out

    def _on_drawing_mode_changed(self, item: FileItem, combo: QComboBox):
        mode_str = combo.currentData()
        if mode_str in DRAWING_MODE_OPTIONS:
            item.drawing_mode = DrawingMode(mode_str)

    def checked_items(self) -> list[FileItem]:
        checked: list[FileItem] = []
        for i in range(self.tree.topLevelItemCount()):
            tree_item = self.tree.topLevelItem(i)
            if tree_item.checkState(self.COL_CHECK) == Qt.CheckState.Checked:
                item = tree_item.data(0, Qt.ItemDataRole.UserRole)
                if item:
                    checked.append(item)
        return checked

    def update_item_status(self, item: FileItem, status: str, error: str = ""):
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
        L = self._lang
        self._output_dir = path
        self.open_output_btn.setEnabled(path is not None)
        is_vault = path is not None and (path / ".obsidian").is_dir()
        self.obsidian_btn.setEnabled(is_vault)
        if not is_vault and path is not None:
            self.obsidian_btn.setToolTip(tr("progress.not_vault", L))
        elif is_vault:
            self.obsidian_btn.setToolTip("")

    def on_conversion_started(self):
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.open_output_btn.setEnabled(False)
        self.obsidian_btn.setEnabled(False)
        self.select_all_btn.setEnabled(False)
        self.deselect_all_btn.setEnabled(False)
        self.invert_btn.setEnabled(False)
        self.inbox_btn.setEnabled(False)
        self.add_external_btn.setEnabled(False)

    def on_finished(self, result: dict | None = None):
        L = self._lang
        self.current_label.setText(tr("progress.conversion_done", L))
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.open_output_btn.setEnabled(self._output_dir is not None)
        self.obsidian_btn.setEnabled(
            self._output_dir is not None and (self._output_dir / ".obsidian").is_dir()
        )
        self.select_all_btn.setEnabled(True)
        self.deselect_all_btn.setEnabled(True)
        self.invert_btn.setEnabled(True)
        self.inbox_btn.setEnabled(True)
        self.add_external_btn.setEnabled(True)
        self._mark_results(result)
        self.append_log(tr("progress.conversion_done_log", L), "info")

    def _mark_results(self, result: dict | None):
        """Show per-file outcome (✓ / ✗ / ⏭) from ConversionPipeline's result["files"]."""
        if not result:
            return
        by_source = {f["source"]: f for f in result.get("files", [])}
        pruned = {p["note"] for p in result.get("pruned", [])}
        for i in range(self.tree.topLevelItemCount()):
            ti = self.tree.topLevelItem(i)
            o = ti.data(0, ORPHAN_ROLE)
            if o is not None:
                if o.note_rel in pruned:
                    ti.setText(self.COL_STATUS, "🗑 ✓")
                    # Done — don't offer it again on the next run.
                    ti.setCheckState(self.COL_CHECK, Qt.CheckState.Unchecked)
                    ti.setFlags(ti.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
                continue
            fi = ti.data(0, Qt.ItemDataRole.UserRole)
            f = by_source.get(str(fi.source_path)) if fi else None
            if not f:
                continue
            if f["status"] in ("converted", "reference"):
                ti.setText(self.COL_STATUS, "✓")
                ti.setForeground(self.COL_STATUS, QColor("#00cc44"))
            elif f["status"] == "error":
                ti.setText(self.COL_STATUS, "✗")
                ti.setForeground(self.COL_STATUS, QColor("#ff4444"))
                ti.setToolTip(self.COL_STATUS, f.get("error", ""))
            else:
                ti.setText(self.COL_STATUS, "⏭ " + f["status"])
                ti.setForeground(self.COL_STATUS, QColor("#9e9e9e"))

    def reset(self):
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.open_output_btn.setEnabled(False)
        self.select_all_btn.setEnabled(True)
        self.deselect_all_btn.setEnabled(True)
        self.invert_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.current_label.setText("")
        self.tree.clear()
        self.filter_edit.clear()
        self.type_filter_combo.setCurrentIndex(0)
        self.unsupported_hint.setVisible(False)
        self._filter_text = ""
        self._filter_type = None
        self.stats_label.setText(tr("progress.ready", self._lang))

    # ------------------------------------------------------------------ #
    #  Selection slots
    # ------------------------------------------------------------------ #

    def _select_all(self):
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if not item.isHidden():
                file_item: FileItem = item.data(0, Qt.ItemDataRole.UserRole)
                if file_item:
                    item.setCheckState(self.COL_CHECK, Qt.CheckState.Checked)
        self._update_stats()

    def _deselect_all(self):
        for i in range(self.tree.topLevelItemCount()):
            self.tree.topLevelItem(i).setCheckState(self.COL_CHECK, Qt.CheckState.Unchecked)
        self._update_stats()

    def _invert_selection(self):
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if not item.isHidden():
                file_item: FileItem = item.data(0, Qt.ItemDataRole.UserRole)
                if file_item:
                    current = item.checkState(self.COL_CHECK) == Qt.CheckState.Checked
                    item.setCheckState(self.COL_CHECK, Qt.CheckState.Unchecked if current else Qt.CheckState.Checked)
        self._update_stats()

    def _on_item_changed(self, item: QTreeWidgetItem, column: int):
        if column == self.COL_CHECK:
            self._update_stats()

    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        file_item = item.data(0, Qt.ItemDataRole.UserRole)
        if file_item and column != self.COL_CHECK:
            self.preview_requested.emit(file_item)

    def _open_output(self):
        if self._output_dir and self._output_dir.exists():
            from PyQt6.QtGui import QDesktopServices
            from PyQt6.QtCore import QUrl
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._output_dir)))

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
