from pathlib import Path

from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QStatusBar, QMessageBox,
)

from app.tabs.setup_tab import SetupTab
from app.tabs.progress_tab import ProgressTab
from app.workers.scanner import ScannerThread
from app.workers.converter import ConverterThread
from app.workers.ocr_engine import check_tesseract
from app.models.file_item import FileItem, DrawingMode


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AllTOMd – Konwerter do Obsidian")
        self.resize(860, 660)

        self._items: list[FileItem] = []
        self._scanner: ScannerThread | None = None
        self._converter: ConverterThread | None = None

        self._build_ui()
        self._check_deps()

    def _build_ui(self):
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.setup_tab = SetupTab()
        self.progress_tab = ProgressTab()

        self.tabs.addTab(self.setup_tab, "Konfiguracja")
        self.tabs.addTab(self.progress_tab, "Konwersja")

        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("Gotowy.")

        self.setup_tab.scan_requested.connect(self._on_scan_requested)
        self.progress_tab.convert_requested.connect(self._on_convert_requested)

    def _check_deps(self):
        tess_cmd = self.setup_tab.tesseract_cmd()
        ok, info = check_tesseract(tess_cmd)
        if ok:
            self.status.showMessage(f"Tesseract {info} – gotowy.")
        else:
            QMessageBox.warning(
                self,
                "Brak Tesseract OCR",
                "Nie wykryto Tesseract OCR.\n\n"
                "Pobierz: https://github.com/UB-Mannheim/tesseract/wiki\n"
                "Wymagane języki: pol, eng\n\n"
                "Możesz też wskazać tesseract.exe ręcznie w sekcji\n"
                "\"Ścieżka do Tesseract OCR\" w zakładce Konfiguracja.\n\n"
                f"Szczegóły: {info}",
            )

    # ------------------------------------------------------------------ #
    #  Scanning
    # ------------------------------------------------------------------ #

    def _on_scan_requested(self, source_dir: Path):
        self.status.showMessage("Skanowanie…")
        self.progress_tab.reset()

        self._scanner = ScannerThread(source_dir)
        self._scanner.progress.connect(self._on_scan_progress)
        self._scanner.finished.connect(self._on_scan_finished)
        self._scanner.start()

    def _on_scan_progress(self, msg: str):
        self.status.showMessage(msg)

    def _on_scan_finished(self, items: list[FileItem]):
        self._items = items
        self.setup_tab.unlock_scan()

        mode_str = self.setup_tab.drawing_mode_str()
        mode_map = {"full": DrawingMode.FULL, "right_side": DrawingMode.RIGHT_SIDE,
                    "skip": DrawingMode.SKIP}
        mode = mode_map[mode_str]
        for item in self._items:
            if item.is_large_format:
                item.drawing_mode = mode

        self.progress_tab.set_summary(items)
        self.tabs.setCurrentIndex(1)
        self.status.showMessage(f"Skanowanie zakończone. Znaleziono {len(items)} plików.")

    # ------------------------------------------------------------------ #
    #  Conversion
    # ------------------------------------------------------------------ #

    def _on_convert_requested(self):
        output_dir = self.setup_tab.output_dir()
        source_dir = self.setup_tab.source_dir()
        if not output_dir:
            QMessageBox.warning(self, "Brak folderu wyjściowego",
                                "Wskaż folder vault w zakładce Konfiguracja.")
            self.tabs.setCurrentIndex(0)
            return

        output_dir.mkdir(parents=True, exist_ok=True)

        self._converter = ConverterThread(
            items=self._items,
            source_dir=source_dir,
            output_dir=output_dir,
            ocr_lang=self.setup_tab.ocr_lang(),
            copy_originals=self.setup_tab.copy_originals(),
            update_mode=self.setup_tab.update_mode(),
            tesseract_cmd=self.setup_tab.tesseract_cmd(),
        )
        self._converter.progress.connect(self.progress_tab.update_progress)
        self._converter.log.connect(self.progress_tab.append_log)
        self._converter.finished.connect(self._on_convert_finished)
        self._converter.start()
        self.status.showMessage("Konwersja w toku…")

    def _on_convert_finished(self):
        self.progress_tab.on_finished()
        self.status.showMessage("Konwersja zakończona.")
