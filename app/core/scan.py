"""File scanner — pure Python (zero PyQt6). Recursively classifies files in a directory."""

import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable

from app.models.file_item import FileItem, FileType
from app.utils.pdf_utils import (
    extract_text_from_pdf, has_text_layer, is_large_format_pdf, page_count
)
from app.utils.image_utils import open_image, is_large_format_image

# Same policy as ConversionPipeline.MAX_WORKERS — classification opens PDFs
# and images, so more cores help. Leave one core for the UI thread.
MAX_SCAN_WORKERS = max(4, (os.cpu_count() or 4) - 1)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp"}
HEIC_EXTS = {".heic"}
PDF_EXT = ".pdf"
DOCX_EXT = ".docx"
XLSX_EXT = ".xlsx"
PPTX_EXT = ".pptx"
DOC_EXT = ".doc"
XLS_EXT = ".xls"
TEXT_EXTS = {".txt"}
MARKDOWN_EXTS = {".md", ".markdown"}
CSV_EXTS = {".csv"}
HTML_EXTS = {".html", ".htm"}
RTF_EXTS = {".rtf"}
EPUB_EXTS = {".epub"}
EMAIL_EXTS = {".eml", ".msg"}
ODF_EXTS = {".odt", ".ods", ".odp"}
OLD_OFFICE_EXTS = {".ppt"}  # legacy formats with no converter — detected and flagged
ARCHIVE_EXTS = {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".tgz", ".tar.gz", ".tar.bz2"}


def classify_file(f: Path) -> FileItem | None:
    """Classify a single file. Thread-safe for use with ThreadPoolExecutor."""
    ext = f.suffix.lower()
    try:
        size = f.stat().st_size
    except OSError as e:
        return FileItem(source_path=f, file_type=FileType.OTHER,
                        size_bytes=0, error=f"stat failed: {e}", supported=False)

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

    elif ext == DOC_EXT:
        return FileItem(source_path=f, file_type=FileType.DOC, size_bytes=size)

    elif ext == XLS_EXT:
        return FileItem(source_path=f, file_type=FileType.XLS, size_bytes=size)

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
        ext_map = {".ppt": ".pptx"}
        new_ext = ext_map.get(ext, ".pptx")
        return FileItem(
            source_path=f,
            file_type=FileType.OLD_DOC,
            size_bytes=size,
            error=f"Stary format Office. Zapisz jako {new_ext} i dodaj ponownie.",
        )

    elif ext in ARCHIVE_EXTS or f.name.lower().endswith((".tar.gz", ".tar.bz2")):
        return FileItem(source_path=f, file_type=FileType.ARCHIVE,
                        size_bytes=size)

    else:
        return FileItem(source_path=f, file_type=FileType.OTHER,
                        size_bytes=size, supported=False)


def scan_directory(
    source: Path,
    on_progress: Callable[[str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
    exclude: set[Path] | None = None,
    file_filter: Callable[[Path], bool] | None = None,
) -> list[FileItem]:
    """Recursively scan a directory and classify all files.

    Args:
        source: Root directory to scan.
        on_progress: Optional callback(str) for progress updates.
        is_cancelled: Optional callback() -> bool for cancellation checks.
        exclude: Optional set of directories to skip (e.g. output_dir).
        file_filter: Optional predicate(path) -> bool; files for which it
            returns False are dropped *before* classification (which opens
            PDFs/images), so filtering is cheap.

    Returns:
        Sorted list of classified FileItems.
    """
    all_files = list(source.rglob("*"))
    if exclude:
        all_files = [f for f in all_files if not set(f.parents) & exclude]
    files = [f for f in all_files if f.is_file()]
    if file_filter:
        files = [f for f in files if file_filter(f)]
    total = len(files)

    items: list[FileItem] = []

    with ThreadPoolExecutor(max_workers=MAX_SCAN_WORKERS) as executor:
        futures = {executor.submit(classify_file, f): f for f in files}
        completed = 0

        for future in as_completed(futures):
            if is_cancelled and is_cancelled():
                executor.shutdown(wait=False, cancel_futures=True)
                return items

            completed += 1
            if on_progress:
                on_progress(f"Skanowanie: {completed}/{total}")

            try:
                result = future.result()
                if result:
                    items.append(result)
            except Exception as e:
                # Log but don't crash — single file failure shouldn't stop the scan
                if on_progress:
                    on_progress(f"Skanowanie: błąd klasyfikacji — {e}")

    items.sort(key=lambda x: x.source_path)
    return items
