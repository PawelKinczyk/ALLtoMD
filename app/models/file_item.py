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
    # Where the note goes, relative to the vault, *including the source file
    # name* (the .md path is this with the suffix swapped). None = mirror the
    # source's path relative to the scanned folder. Set for files added from
    # outside the source folder, inbox files and explicit replacements.
    vault_rel: Path | None = None
    # "batch" (scanned source folder), "external" (added from elsewhere) or
    # "inbox" (raw document found inside the vault itself).
    origin: str = "batch"
    # Sync preview: "new" | "changed" | "unchanged" | "manual" | "" (unknown)
    sync_status: str = ""
