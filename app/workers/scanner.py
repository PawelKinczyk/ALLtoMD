from pathlib import Path
from PyQt6.QtCore import QThread, pyqtSignal

from app.models.file_item import FileItem, FileType
from app.utils.pdf_utils import (
    extract_text_from_pdf, has_text_layer, is_large_format_pdf, page_count
)
from app.utils.image_utils import open_image, is_large_format_image

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp"}
PDF_EXT = ".pdf"
DOCX_EXT = ".docx"
XLSX_EXT = ".xlsx"
PPTX_EXT = ".pptx"


class ScannerThread(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal(list)
    cancelled = pyqtSignal()

    def __init__(self, source_dir: Path):
        super().__init__()
        self.source_dir = source_dir

    def run(self):
        items: list[FileItem] = []
        all_files = list(self.source_dir.rglob("*"))
        files = [f for f in all_files if f.is_file()]

        for f in files:
            if self.isInterruptionRequested():
                self.cancelled.emit()
                return
            self.progress.emit(f"Skanowanie: {f.name}")
            ext = f.suffix.lower()
            item = self._classify(f, ext)
            if item:
                items.append(item)

        self.finished.emit(items)

    def _classify(self, f: Path, ext: str) -> FileItem | None:
        size = f.stat().st_size

        if ext == PDF_EXT:
            try:
                pages_text = extract_text_from_pdf(f)
                n = len(pages_text) or 1
                text_ok = has_text_layer(pages_text)
                ftype = FileType.PDF_TEXT if text_ok else FileType.PDF_SCAN
                large = is_large_format_pdf(f)
                return FileItem(
                    source_path=f,
                    file_type=ftype,
                    is_large_format=large,
                    page_count=n,
                    size_bytes=size,
                )
            except Exception as e:
                return FileItem(source_path=f, file_type=FileType.PDF_SCAN,
                                size_bytes=size, error=str(e))

        elif ext in IMAGE_EXTS:
            try:
                img = open_image(f)
                large = is_large_format_image(img)
                return FileItem(source_path=f, file_type=FileType.IMAGE,
                                is_large_format=large, size_bytes=size)
            except Exception as e:
                return FileItem(source_path=f, file_type=FileType.IMAGE,
                                size_bytes=size, error=str(e))

        elif ext == DOCX_EXT:
            return FileItem(source_path=f, file_type=FileType.DOCX, size_bytes=size)

        elif ext == XLSX_EXT:
            return FileItem(source_path=f, file_type=FileType.XLSX, size_bytes=size)

        elif ext == PPTX_EXT:
            return FileItem(source_path=f, file_type=FileType.PPTX, size_bytes=size)

        else:
            return FileItem(source_path=f, file_type=FileType.OTHER, size_bytes=size)
