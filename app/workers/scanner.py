"""File scanner — recursively classifies files in a source directory."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from PyQt6.QtCore import QThread, pyqtSignal

from app.models.file_item import FileItem, FileType
from app.utils.pdf_utils import (
    extract_text_from_pdf, has_text_layer, is_large_format_pdf, page_count
)
from app.utils.image_utils import open_image, is_large_format_image

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp"}
HEIC_EXTS = {".heic"}
PDF_EXT = ".pdf"
DOCX_EXT = ".docx"
XLSX_EXT = ".xlsx"
PPTX_EXT = ".pptx"
TEXT_EXTS = {".txt"}
MARKDOWN_EXTS = {".md", ".markdown"}
CSV_EXTS = {".csv"}
HTML_EXTS = {".html", ".htm"}
RTF_EXTS = {".rtf"}
EPUB_EXTS = {".epub"}
EMAIL_EXTS = {".eml", ".msg"}
ODF_EXTS = {".odt", ".ods", ".odp"}
OLD_OFFICE_EXTS = {".doc", ".xls", ".ppt"}


class ScannerThread(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal(list)
    cancelled = pyqtSignal()

    def __init__(self, source_dir: Path):
        super().__init__()
        self.source_dir = source_dir

    def run(self):
        all_files = list(self.source_dir.rglob("*"))
        files = [f for f in all_files if f.is_file()]
        total = len(files)

        items: list[FileItem] = []

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {executor.submit(self._classify_file, f): f for f in files}
            completed = 0

            for future in as_completed(futures):
                if self.isInterruptionRequested():
                    executor.shutdown(wait=False, cancel_futures=True)
                    self.cancelled.emit()
                    return

                completed += 1
                self.progress.emit(f"Skanowanie: {completed}/{total}")

                try:
                    result = future.result()
                    if result:
                        items.append(result)
                except Exception:
                    # Skip files that can't be classified
                    pass

        # Sort by source path for deterministic order
        items.sort(key=lambda x: x.source_path)
        self.finished.emit(items)

    def _classify_file(self, f: Path) -> FileItem | None:
        """Classify a single file. Thread-safe for use with ThreadPoolExecutor."""
        ext = f.suffix.lower()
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

        elif ext in HEIC_EXTS:
            try:
                img = open_image(f)
                large = is_large_format_image(img)
                return FileItem(source_path=f, file_type=FileType.HEIC,
                                is_large_format=large, size_bytes=size)
            except Exception as e:
                return FileItem(source_path=f, file_type=FileType.HEIC,
                                size_bytes=size, error=str(e))

        elif ext == DOCX_EXT:
            return FileItem(source_path=f, file_type=FileType.DOCX, size_bytes=size)

        elif ext == XLSX_EXT:
            return FileItem(source_path=f, file_type=FileType.XLSX, size_bytes=size)

        elif ext == PPTX_EXT:
            return FileItem(source_path=f, file_type=FileType.PPTX, size_bytes=size)

        elif ext in TEXT_EXTS:
            return FileItem(source_path=f, file_type=FileType.TXT, size_bytes=size)

        elif ext in MARKDOWN_EXTS:
            return FileItem(source_path=f, file_type=FileType.MARKDOWN, size_bytes=size)

        elif ext in CSV_EXTS:
            return FileItem(source_path=f, file_type=FileType.CSV, size_bytes=size)

        elif ext in HTML_EXTS:
            return FileItem(source_path=f, file_type=FileType.HTML, size_bytes=size)

        elif ext in RTF_EXTS:
            return FileItem(source_path=f, file_type=FileType.RTF, size_bytes=size)

        elif ext in EPUB_EXTS:
            return FileItem(source_path=f, file_type=FileType.EPUB, size_bytes=size)

        elif ext in EMAIL_EXTS:
            return FileItem(source_path=f, file_type=FileType.EMAIL, size_bytes=size)

        elif ext in ODF_EXTS:
            ext_map = {".odt": FileType.ODT, ".ods": FileType.ODS, ".odp": FileType.ODP}
            return FileItem(source_path=f, file_type=ext_map.get(ext, FileType.OTHER),
                           size_bytes=size)

        elif ext in OLD_OFFICE_EXTS:
            ext_map = {".doc": ".docx", ".xls": ".xlsx", ".ppt": ".pptx"}
            new_ext = ext_map.get(ext, ".docx")
            return FileItem(
                source_path=f,
                file_type=FileType.OLD_DOC,
                size_bytes=size,
                error=f"Stary format Office. Zapisz jako {new_ext} i dodaj ponownie.",
            )

        else:
            return FileItem(source_path=f, file_type=FileType.OTHER, size_bytes=size)
