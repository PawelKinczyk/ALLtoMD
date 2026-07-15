"""Pure-Python core — zero PyQt6 dependencies. Usable from CLI and GUI wrappers."""

from app.core.scan import classify_file, scan_directory
from app.core.scan import IMAGE_EXTS, HEIC_EXTS, PDF_EXT, DOCX_EXT, XLSX_EXT, PPTX_EXT
from app.core.scan import TEXT_EXTS, MARKDOWN_EXTS, CSV_EXTS, HTML_EXTS, RTF_EXTS, EPUB_EXTS
from app.core.scan import EMAIL_EXTS, ODF_EXTS, OLD_OFFICE_EXTS

__all__ = [
    "classify_file", "scan_directory",
    "IMAGE_EXTS", "HEIC_EXTS", "PDF_EXT", "DOCX_EXT", "XLSX_EXT", "PPTX_EXT",
    "TEXT_EXTS", "MARKDOWN_EXTS", "CSV_EXTS", "HTML_EXTS", "RTF_EXTS", "EPUB_EXTS",
    "EMAIL_EXTS", "ODF_EXTS", "OLD_OFFICE_EXTS",
]
