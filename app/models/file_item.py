from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum


class FileType(Enum):
    PDF_TEXT = "pdf_text"
    PDF_SCAN = "pdf_scan"
    IMAGE = "image"
    DOCX = "docx"
    XLSX = "xlsx"
    PPTX = "pptx"
    DOC = "doc"
    XLS = "xls"
    TXT = "txt"
    MARKDOWN = "markdown"
    CSV = "csv"
    HTML = "html"
    RTF = "rtf"
    EPUB = "epub"
    EMAIL = "email"
    ODT = "odt"
    ODS = "ods"
    ODP = "odp"
    HEIC = "heic"
    OLD_DOC = "old_doc"
    ARCHIVE = "archive"
    OTHER = "other"


class DrawingMode(Enum):
    FULL = "full"
    RIGHT_SIDE = "right_side"
    SKIP = "skip"


@dataclass
class FileItem:
    source_path: Path
    file_type: FileType
    is_large_format: bool = False
    drawing_mode: DrawingMode = DrawingMode.FULL
    page_count: int = 1
    size_bytes: int = 0
    error: str = ""
    converted: bool = False
    supported: bool = True   # False for unrecognized file extensions
