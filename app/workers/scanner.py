"""File scanner — QThread wrapper around app.core.scan."""

from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.scan import classify_file, scan_directory, IMAGE_EXTS, HEIC_EXTS
from app.core.scan import PDF_EXT, DOCX_EXT, XLSX_EXT, PPTX_EXT
from app.core.scan import TEXT_EXTS, MARKDOWN_EXTS, CSV_EXTS, HTML_EXTS, RTF_EXTS, EPUB_EXTS
from app.core.scan import EMAIL_EXTS, ODF_EXTS, OLD_OFFICE_EXTS, ARCHIVE_EXTS

# Re-export for backward compatibility (main_window.py imports these)
__all__ = [
    "classify_file", "scan_directory", "ScannerThread",
    "IMAGE_EXTS", "HEIC_EXTS", "PDF_EXT", "DOCX_EXT", "XLSX_EXT", "PPTX_EXT",
    "TEXT_EXTS", "MARKDOWN_EXTS", "CSV_EXTS", "HTML_EXTS", "RTF_EXTS", "EPUB_EXTS",
    "EMAIL_EXTS", "ODF_EXTS", "OLD_OFFICE_EXTS", "ARCHIVE_EXTS",
]


class ScannerThread(QThread):
    """QThread wrapper — emits scan_progress/scan_finished instead of overriding QThread.finished."""

    scan_progress = pyqtSignal(str)
    scan_finished = pyqtSignal(list)
    scan_cancelled = pyqtSignal()
    # Emitted before scan_finished when an output vault is known: notes whose
    # source file disappeared (list[app.core.vault.OrphanNote]).
    orphans_found = pyqtSignal(list)

    def __init__(self, source_dir: Path, output_dir: Path | None = None):
        super().__init__()
        self.source_dir = source_dir
        self.output_dir = output_dir

    def run(self):
        excl = None
        if self.output_dir is not None:
            try:
                excl = {self.output_dir.resolve()}
            except OSError:
                excl = None
        items = scan_directory(
            self.source_dir,
            on_progress=lambda msg: self.scan_progress.emit(msg),
            is_cancelled=self.isInterruptionRequested,
            exclude=excl,
        )
        if self.isInterruptionRequested():
            self.scan_cancelled.emit()
        elif self.output_dir is not None:
            # Sync preview: new / changed / unchanged per file + notes to remove.
            from app.core import vault
            try:
                vault.annotate_sync_status(items, self.source_dir, self.output_dir)
                self.orphans_found.emit(vault.find_orphans(self.output_dir, self.source_dir))
            except Exception as e:  # preview is best-effort, never block the scan
                self.scan_progress.emit(f"Sync preview error: {e}")
        self.scan_finished.emit(items)
