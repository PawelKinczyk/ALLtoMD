from pathlib import Path

from PyQt6.QtWidgets import (
    QMainWindow, QStackedWidget, QHBoxLayout, QWidget,
    QStatusBar, QMessageBox, QApplication,
)
from PyQt6.QtCore import QSettings

from app.tabs.setup_tab import SetupTab
from app.tabs.progress_tab import ProgressTab
from app.tabs.preview_tab import PreviewTab
from app.tabs.search_tab import SearchTab
from app.workers.scanner import ScannerThread, classify_file
from app.workers.converter import ConverterThread
from app.utils.ocr_engine import check_tesseract, find_tesseract
from app.workers.watch_worker import WatchWorker
from app.models.file_item import FileItem, DrawingMode
from app.ui.ribbon import RibbonBar
from app.ui.theme import apply_theme, set_theme, get_theme
from app.utils.i18n import tr, get_language, set_language, LANG_PL, LANG_EN


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(960, 720)

        self._items: list[FileItem] = []
        self._scanner: ScannerThread | None = None
        self._converter: ConverterThread | None = None
        self._watch_worker: WatchWorker | None = None
        self._watch_converter: ConverterThread | None = None
        self._settings = QSettings("AllTOMd", "AllTOMd")
        self._current_lang = get_language()

        self.setWindowTitle(tr("window.title", self._current_lang))
        self._build_ui()
        self._check_deps()

    def closeEvent(self, event):
        self._stop_watch()
        if self._converter and self._converter.isRunning():
            answer = QMessageBox.question(
                self,
                tr("dialog.conversion_in_progress", self._current_lang),
                tr("dialog.confirm_exit", self._current_lang),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self._converter.requestInterruption()
                self._converter.wait(3000)
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()

    def _build_ui(self):
        # Central widget: horizontal layout with ribbon + stacked views
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Left ribbon
        self.ribbon = RibbonBar()
        main_layout.addWidget(self.ribbon)

        # Stacked views (replaces QTabWidget)
        self.stack = QStackedWidget()

        self.setup_tab = SetupTab()
        self.progress_tab = ProgressTab()
        self.preview_tab = PreviewTab()
        self.search_tab = SearchTab()

        self.stack.addWidget(self.setup_tab)     # index 0
        self.stack.addWidget(self.progress_tab)   # index 1
        self.stack.addWidget(self.preview_tab)    # index 2
        self.stack.addWidget(self.search_tab)     # index 3

        main_layout.addWidget(self.stack, 1)

        # Status bar
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage(tr("status.ready", self._current_lang))

        # --- Signals ----------------------------------------------------- #

        # Ribbon navigation
        self.ribbon.tab_changed.connect(self._on_tab_changed)
        self.ribbon.theme_btn.clicked.connect(self._toggle_theme)
        self.ribbon.lang_btn.clicked.connect(self._toggle_language)

        # Setup tab signals
        self.setup_tab.scan_requested.connect(self._on_scan_requested)
        self.setup_tab.cancel_scan_requested.connect(self._on_cancel_scan)
        self.setup_tab.watch_toggled.connect(self._on_watch_toggled)

        # Progress tab signals
        self.progress_tab.convert_requested.connect(self._on_convert_requested)
        self.progress_tab.cancel_convert_requested.connect(self._on_cancel_convert)
        self.progress_tab.preview_requested.connect(self._on_preview_requested)
        self.progress_tab.file_dropped.connect(self._on_file_dropped)

        # Preview tab signals
        self.preview_tab.back_btn.clicked.connect(self._on_back_to_conversion)

        # Apply initial theme icon
        theme = get_theme()
        self.ribbon.set_theme_icon(theme == "dark")

        # Start on setup tab
        self.stack.setCurrentIndex(0)

        # Apply initial language to all UI strings
        self._retranslate_ui()

    def _on_tab_changed(self, idx: int):
        self.stack.setCurrentIndex(idx)

    def _on_back_to_conversion(self):
        """Return from preview tab to conversion/progress tab."""
        self.stack.setCurrentIndex(1)
        self.ribbon.set_current_index(1)

    def _toggle_theme(self):
        current = get_theme()
        new_theme = "light" if current == "dark" else "dark"
        set_theme(new_theme)
        apply_theme(QApplication.instance(), new_theme)
        self.ribbon.set_theme_icon(new_theme == "dark")

    def _toggle_language(self):
        """Toggle between Polish and English and update the entire UI."""
        new_lang = LANG_EN if self._current_lang == LANG_PL else LANG_PL
        self._current_lang = new_lang
        set_language(new_lang)
        self._retranslate_ui()

    def _retranslate_ui(self):
        """Retranslate all UI elements in the MainWindow and tabs."""
        lang = self._current_lang

        # Window title
        self.setWindowTitle(tr("window.title", lang))

        # Ribbon
        self.ribbon.retranslate(lang)

        # Status bar (only if idle — don't overwrite an active message)
        if self.status.currentMessage() in (
            tr("status.ready", LANG_PL), tr("status.ready", LANG_EN),
        ):
            self.status.showMessage(tr("status.ready", lang))

        # Propagate to tabs that implement retranslate()
        for tab in (self.setup_tab, self.progress_tab, self.preview_tab, self.search_tab):
            retranslate_method = getattr(tab, "retranslate", None)
            if retranslate_method is not None:
                retranslate_method(lang)

    def _check_deps(self):
        lang = self._current_lang
        # User-provided path takes priority over auto-detection
        tess_cmd = self.setup_tab.tesseract_cmd()
        if tess_cmd:
            ok, info = check_tesseract(tess_cmd)
            if ok:
                self.status.showMessage(
                    tr("status.tesseract_user", lang).format(info)
                )
                return
        else:
            auto_path = find_tesseract()
            if auto_path:
                ok, info = check_tesseract(auto_path)
                if ok:
                    self.status.showMessage(
                        tr("status.tesseract_auto", lang).format(info, auto_path)
                    )
                    return
            ok, info = False, ""

        # No working Tesseract — warn the user
        QMessageBox.warning(
            self,
            tr("dialog.tesseract_missing", lang),
            tr("dialog.tesseract_missing_msg", lang).format(info),
        )

    # ------------------------------------------------------------------ #
    #  Scanning
    # ------------------------------------------------------------------ #

    def _on_scan_requested(self, source_dir: Path):
        self.status.showMessage(tr("status.scanning", self._current_lang))
        self.progress_tab.reset()

        self._scanner = ScannerThread(source_dir)
        self._scanner.scan_progress.connect(self._on_scan_progress)
        self._scanner.scan_finished.connect(self._on_scan_finished)
        self._scanner.scan_cancelled.connect(self._on_scan_cancelled)
        self._scanner.start()

    def _on_scan_progress(self, msg: str):
        self.status.showMessage(msg)

    def _on_scan_finished(self, items: list[FileItem]):
        try:
            self._items = items
            self._scanner = None
            self.setup_tab.unlock_scan()

            mode_str = self.setup_tab.drawing_mode_str()
            mode_map = {"full": DrawingMode.FULL, "right_side": DrawingMode.RIGHT_SIDE,
                        "skip": DrawingMode.SKIP}
            default_mode = mode_map[mode_str]

            self.progress_tab.set_summary(items, default_mode)
            self.progress_tab.set_output_dir(self.setup_tab.output_dir())
            self.ribbon.set_current_index(1)   # switch to conversion tab
            self.stack.setCurrentIndex(1)
            self.status.showMessage(
                tr("status.scan_done", self._current_lang).format(len(items))
            )
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            QMessageBox.critical(self, "Scan Error", f"{e}\n\n{tb}")
            raise

    def _on_scan_cancelled(self):
        self._scanner = None
        self.setup_tab.unlock_scan()
        self.status.showMessage(tr("status.scan_cancelled", self._current_lang))

    def _on_cancel_scan(self):
        if self._scanner and self._scanner.isRunning():
            self._scanner.requestInterruption()
            self.status.showMessage(tr("status.scan_cancelling", self._current_lang))

    # ------------------------------------------------------------------ #
    #  Conversion
    # ------------------------------------------------------------------ #

    def _on_convert_requested(self):
        output_dir = self.setup_tab.output_dir()
        source_dir = self.setup_tab.source_dir()
        if not output_dir:
            QMessageBox.warning(self,
                                tr("dialog.no_output_dir", self._current_lang),
                                tr("dialog.no_output_dir_msg", self._current_lang))
            self.ribbon.set_current_index(0)
            self.stack.setCurrentIndex(0)
            return

        # Only convert checked items
        checked_items = self.progress_tab.checked_items()
        if not checked_items:
            QMessageBox.information(self,
                                    tr("dialog.no_files", self._current_lang),
                                    tr("dialog.no_files_msg", self._current_lang))
            return

        output_dir.mkdir(parents=True, exist_ok=True)

        self._converter = ConverterThread(
            items=checked_items,
            source_dir=source_dir,
            output_dir=output_dir,
            ocr_lang=self.setup_tab.ocr_lang(),
            copy_originals=self.setup_tab.copy_originals(),
            update_mode=self.setup_tab.update_mode(),
            tesseract_cmd=self.setup_tab.tesseract_cmd(),
            user_tags=self.setup_tab.user_tags(),
            custom_attrs=self.setup_tab.custom_attrs(),
            ai_endpoint=self.setup_tab.ai_endpoint() if self.setup_tab.ai_enabled() else "",
            ai_key=self.setup_tab.ai_key(),
            ai_model=self.setup_tab.ai_model(),
            ai_auto_tags=self.setup_tab.ai_auto_tags(),
            ai_auto_summary=self.setup_tab.ai_auto_summary(),
            ai_max_chars=self.setup_tab.ai_max_chars(),
            generate_moc=self.setup_tab.generate_moc(),
            folder_tags_enabled=self.setup_tab.folder_tags_enabled(),
            folder_tags_depth=self.setup_tab.folder_tags_depth(),
            title_dot_replacement=self.setup_tab.title_dot_replacement(),
            template_dir=self.setup_tab.template_dir(),
        )
        self._converter.conversion_progress.connect(self._on_convert_progress)
        self._converter.conversion_log.connect(self.progress_tab.append_log)
        self._converter.conversion_attachment.connect(self._on_attachment_extracted)
        self._converter.conversion_finished.connect(self._on_convert_finished)
        self._converter.conversion_cancelled.connect(self._on_convert_cancelled)
        self._converter.start()

        self.progress_tab.on_conversion_started()
        self.status.showMessage(tr("status.converting", self._current_lang))

    def _on_convert_progress(self, current: int, total: int, filename: str):
        self.progress_tab.update_progress(current, total, filename)

    def _on_attachment_extracted(self, count: int, source_name: str):
        self.status.showMessage(
            tr("status.attachment_extracted", self._current_lang).format(count, source_name)
        )

    def _on_convert_finished(self, result: dict | None = None):
        self._converter = None
        self.progress_tab.on_finished(result)
        self.status.showMessage(tr("status.convert_done", self._current_lang))

    def _on_convert_cancelled(self):
        self._converter = None
        self.progress_tab.on_finished()
        self.status.showMessage(tr("status.convert_cancelled", self._current_lang))

    def _on_cancel_convert(self):
        if self._converter and self._converter.isRunning():
            self._converter.requestInterruption()
            self.status.showMessage(tr("status.convert_cancelling", self._current_lang))

    # ------------------------------------------------------------------ #
    #  Drag-and-drop
    # ------------------------------------------------------------------ #

    def _on_file_dropped(self, path: Path):
        """Handle a file dropped on the progress tab tree."""
        if not path.is_file():
            return

        # Debounce: skip if already in the items list
        if any(item.source_path == path for item in self._items):
            return

        # Classify the file
        item = classify_file(path)
        if not item:
            return

        self._items.append(item)

        # Add to progress tab tree
        mode_str = self.setup_tab.drawing_mode_str()
        mode_map = {"full": DrawingMode.FULL, "right_side": DrawingMode.RIGHT_SIDE,
                    "skip": DrawingMode.SKIP}
        default_mode = mode_map[mode_str]

        if self.progress_tab.tree.topLevelItemCount() > 0:
            self.progress_tab.add_item(item, default_mode)
        else:
            self.progress_tab.set_summary(self._items, default_mode)

        self.status.showMessage(f"Dodano plik: {path.name}")

    # ------------------------------------------------------------------ #
    #  Preview (single-file conversion)
    # ------------------------------------------------------------------ #

    def _on_preview_requested(self, item: FileItem):
        """Run a quick single-file conversion and show the result in the preview tab."""
        source_dir = self.setup_tab.source_dir()
        if not source_dir:
            return

        self.preview_tab.show_loading(item.source_path.name)

        # Build a temporary converter for a single item
        from app.workers.preview_worker import PreviewWorker

        self._preview_worker = PreviewWorker(
            item=item,
            source_dir=source_dir,
            ocr_lang=self.setup_tab.ocr_lang(),
            copy_originals=False,  # never copy originals in preview
            tesseract_cmd=self.setup_tab.tesseract_cmd(),
            user_tags=self.setup_tab.user_tags(),
            custom_attrs=self.setup_tab.custom_attrs(),
            title_dot_replacement=self.setup_tab.title_dot_replacement(),
        )
        self._preview_worker.preview_ready.connect(self._on_preview_ready)
        self._preview_worker.preview_error.connect(self._on_preview_error)
        self._preview_worker.start()

    def _on_preview_ready(self, markdown_text: str, source_name: str):
        self._preview_worker = None
        self.preview_tab.show_preview(markdown_text, source_name)
        self.ribbon.set_current_index(2)
        self.stack.setCurrentIndex(2)

    def _on_preview_error(self, error: str):
        self._preview_worker = None
        self.preview_tab.show_error(error)

    # ------------------------------------------------------------------ #
    #  Watch mode
    # ------------------------------------------------------------------ #

    def _on_watch_toggled(self, enabled: bool):
        """Start or stop the watch worker based on the checkbox state."""
        if enabled:
            self._start_watch()
        else:
            self._stop_watch()

    def _start_watch(self):
        """Start the watchdog observer on the source directory."""
        if self._watch_worker and self._watch_worker.isRunning():
            return

        source_dir = self.setup_tab.source_dir()
        if not source_dir or not source_dir.is_dir():
            QMessageBox.warning(
                self,
                tr("dialog.no_source_dir", self._current_lang),
                tr("dialog.no_source_dir_msg", self._current_lang),
            )
            self.setup_tab.watch_cb.setChecked(False)
            return

        self._watch_worker = WatchWorker(source_dir)
        self._watch_worker.file_detected.connect(self._on_file_detected)
        self._watch_worker.start()
        self.status.showMessage(tr("status.watch_active", self._current_lang))

    def _stop_watch(self):
        """Stop the watchdog observer."""
        if not self._watch_worker:
            return
        if self._watch_worker.isRunning():
            self._watch_worker.stop()
            self._watch_worker.wait(3000)
        self._watch_worker = None
        self.status.showMessage(tr("status.watch_disabled", self._current_lang))

    def _on_file_detected(self, path_str: str):
        """Handle a file detected by the watch worker."""
        path = Path(path_str)
        if not path.is_file():
            return

        # Debounce: skip if already in the items list
        if any(item.source_path == path for item in self._items):
            return

        # Classify the file
        item = classify_file(path)
        if not item:
            return

        self._items.append(item)

        # Add to progress tab tree
        mode_str = self.setup_tab.drawing_mode_str()
        mode_map = {"full": DrawingMode.FULL, "right_side": DrawingMode.RIGHT_SIDE,
                    "skip": DrawingMode.SKIP}
        default_mode = mode_map[mode_str]

        if self.progress_tab.tree.topLevelItemCount() > 0:
            self.progress_tab.add_item(item, default_mode)
        else:
            self.progress_tab.set_summary(self._items, default_mode)

        self.status.showMessage(
            tr("status.watch_detected", self._current_lang).format(path.name)
        )

        # Auto-convert if enabled and no batch conversion is running
        if self.setup_tab.auto_convert_enabled() and not self._converter:
            self._convert_watch_item(item)

    def _convert_watch_item(self, item: FileItem):
        """Convert a single file detected by watch mode."""
        output_dir = self.setup_tab.output_dir()
        source_dir = self.setup_tab.source_dir()
        if not output_dir or not source_dir:
            return

        output_dir.mkdir(parents=True, exist_ok=True)

        self._watch_converter = ConverterThread(
            items=[item],
            source_dir=source_dir,
            output_dir=output_dir,
            ocr_lang=self.setup_tab.ocr_lang(),
            copy_originals=self.setup_tab.copy_originals(),
            update_mode=self.setup_tab.update_mode(),
            tesseract_cmd=self.setup_tab.tesseract_cmd(),
            user_tags=self.setup_tab.user_tags(),
            custom_attrs=self.setup_tab.custom_attrs(),
            ai_endpoint=self.setup_tab.ai_endpoint() if self.setup_tab.ai_enabled() else "",
            ai_key=self.setup_tab.ai_key(),
            ai_model=self.setup_tab.ai_model(),
            ai_auto_tags=self.setup_tab.ai_auto_tags(),
            ai_auto_summary=self.setup_tab.ai_auto_summary(),
            ai_max_chars=self.setup_tab.ai_max_chars(),
            generate_moc=False,
            folder_tags_enabled=self.setup_tab.folder_tags_enabled(),
            folder_tags_depth=self.setup_tab.folder_tags_depth(),
            title_dot_replacement=self.setup_tab.title_dot_replacement(),
            template_dir=self.setup_tab.template_dir(),
        )
        self._watch_converter.conversion_progress.connect(self._on_convert_progress)
        self._watch_converter.conversion_log.connect(self.progress_tab.append_log)
        self._watch_converter.conversion_finished.connect(self._on_watch_convert_finished)
        self._watch_converter.conversion_cancelled.connect(self._on_watch_convert_finished)
        self._watch_converter.start()
        self.status.showMessage(
            tr("status.watch_converting", self._current_lang).format(item.source_path.name)
        )

    def _on_watch_convert_finished(self, result: dict | None = None):
        """Clean up after a watch-mode single-file conversion."""
        self._watch_converter = None
