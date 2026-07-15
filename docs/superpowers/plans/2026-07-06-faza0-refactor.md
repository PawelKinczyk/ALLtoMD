# Faza 0 – Refaktor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract converters, eliminate ~400 lines of duplication, add logging, API key encryption, parallel scanner, and graceful close handling.

**Architecture:** New `app/converters/` package with `BaseConverter` subclass per format. Both `ConverterThread` and `PreviewWorker` use the same converter classes. MOC generation, change detection, and crypto extracted to `app/utils/`. Scanner parallelized with ThreadPoolExecutor.

**Tech Stack:** Python 3.14, PyQt6, PyMuPDF, pytesseract, stdlib only for new modules.

## Global Constraints

- Python 3.14+ required (type hint syntax `str | None`, `list[str]`)
- No new pip dependencies — stdlib only for new modules
- Backward compatible: existing QSettings keys must still work
- PyMuPDF (`fitz`) is thread-safe for different documents
- Tesseract OCR is NOT thread-safe — existing usage pattern preserved

---

### Task 1: Create `app/converters/` package – BaseConverter + all format converters

**Files:**
- Create: `app/converters/__init__.py`
- Create: `app/converters/base.py`
- Create: `app/converters/pdf.py`
- Create: `app/converters/image.py`
- Create: `app/converters/docx.py`
- Create: `app/converters/xlsx.py`
- Create: `app/converters/pptx.py`
- Create: `app/converters/text.py`
- Create: `app/converters/registry.py`

**Interfaces:**
- Produces: `ConvertResult` dataclass, `BaseConverter` abstract class, `PdfConverter`, `ImageConverter`, `HeicConverter`, `DocxConverter`, `XlsxConverter`, `PptxConverter`, `TextConverter`, `get_converter(file_type, **kwargs) -> BaseConverter`

- [ ] **Step 1: Create `app/converters/__init__.py`**

```python
"""Document converters — one class per file format."""
```

- [ ] **Step 2: Create `app/converters/base.py` with ConvertResult and BaseConverter**

```python
"""Base class for all format converters."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from app.models.file_item import FileItem, DrawingMode
from app.workers.ocr_engine import ocr_image


@dataclass
class ConvertResult:
    """Output of a single file conversion."""
    content: str
    ocr_used: bool = False
    pages: int = 1
    embedded_images: list[str] = field(default_factory=list)


class BaseConverter:
    """Common logic shared by all format converters.

    Subclasses implement ``convert(item) -> ConvertResult``.
    """

    def __init__(
        self,
        ocr_lang: str = "pol+eng",
        tesseract_cmd: str | None = None,
        dpi: int = 300,
    ):
        self.ocr_lang = ocr_lang
        self.tesseract_cmd = tesseract_cmd
        self.dpi = dpi

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #

    def convert(self, item: FileItem) -> ConvertResult:
        """Convert a single file. Must be overridden by subclasses."""
        raise NotImplementedError

    # ------------------------------------------------------------------ #
    #  Shared helpers
    # ------------------------------------------------------------------ #

    def _ocr(self, img: Image.Image) -> str:
        """Run Tesseract OCR on a PIL image."""
        return ocr_image(img, self.ocr_lang, self.tesseract_cmd)

    @staticmethod
    def _join_pages(page_sections: list[tuple[int, str]]) -> str:
        """Join per-page text sections into a single Markdown string."""
        parts: list[str] = []
        for page_num, text in page_sections:
            if page_num == 0:
                parts.append(text.strip())
            else:
                parts.append(f"## Strona {page_num}\n\n{text.strip()}")
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _needs_title_block_crop(item: FileItem) -> bool:
        """True when a large-format drawing should show only the title block."""
        return item.is_large_format and item.drawing_mode == DrawingMode.RIGHT_SIDE

    @staticmethod
    def _should_use_llm(content: str) -> bool:
        """Return False for content that shouldn't be sent to an LLM."""
        stripped = content.strip()
        if not stripped:
            return False
        if stripped == "*Brak treści tekstowej.*":
            return False
        if stripped.startswith("[Błąd"):
            return False
        if len(stripped) < 30:
            return False
        return True
```

- [ ] **Step 3: Create `app/converters/pdf.py`**

```python
"""PDF converter — text extraction + OCR fallback."""

from __future__ import annotations

from app.models.file_item import FileItem, FileType, DrawingMode
from app.utils.pdf_utils import (
    extract_text_from_pdf, render_pdf_page, page_count, is_text_garbled,
)
from app.utils.image_utils import crop_title_block
from app.converters.base import BaseConverter, ConvertResult


class PdfConverter(BaseConverter):
    """Convert PDF files (text-based or scanned) to Markdown."""

    def __init__(self, max_pages: int = 0, **kwargs):
        """
        Args:
            max_pages: Maximum pages to render (0 = unlimited). Used by preview.
        """
        super().__init__(**kwargs)
        self.max_pages = max_pages

    def convert(self, item: FileItem) -> ConvertResult:
        if item.drawing_mode == DrawingMode.SKIP:
            return ConvertResult(content="", ocr_used=False, pages=0)

        n = page_count(item.source_path)
        crop_needed = self._needs_title_block_crop(item)
        page_sections: list[tuple[int, str]] = []
        any_ocr = False

        # Large-format documents always go through OCR (minimal text layer)
        if item.file_type == FileType.PDF_TEXT and not crop_needed and not item.is_large_format:
            pages_text = extract_text_from_pdf(item.source_path)
            for pi, text in enumerate(pages_text):
                if is_text_garbled(text):
                    img = render_pdf_page(item.source_path, pi, dpi=self.dpi)
                    text = self._ocr(img)
                    any_ocr = True
                page_sections.append((pi + 1, text))
        else:
            render_pages = n
            if self.max_pages > 0 and self.max_pages < n:
                render_pages = self.max_pages
            any_ocr = True
            for pi in range(render_pages):
                img = render_pdf_page(item.source_path, pi, dpi=self.dpi)
                if crop_needed:
                    img = crop_title_block(img, dpi=self.dpi)
                text = self._ocr(img)
                page_sections.append((pi + 1, text))
            if self.max_pages > 0 and n > self.max_pages:
                page_sections.append((0, f"\n*… podgląd ograniczony do {self.max_pages} z {n} stron.*"))

        content = self._join_pages(page_sections)
        return ConvertResult(content=content, ocr_used=any_ocr, pages=n)
```

- [ ] **Step 4: Create `app/converters/image.py`**

```python
"""Image and HEIC converters — OCR only."""

from __future__ import annotations

from app.models.file_item import FileItem, DrawingMode
from app.utils.image_utils import open_image, crop_title_block, get_image_dpi
from app.converters.base import BaseConverter, ConvertResult


class ImageConverter(BaseConverter):
    """Convert raster images (PNG, JPG, TIFF, etc.) via OCR."""

    def convert(self, item: FileItem) -> ConvertResult:
        if item.drawing_mode == DrawingMode.SKIP:
            return ConvertResult(content="", ocr_used=False, pages=0)

        img = open_image(item.source_path)
        if self._needs_title_block_crop(item):
            dpi_val = get_image_dpi(img, default=200)
            img = crop_title_block(img, dpi=dpi_val)
        content = self._ocr(img)
        return ConvertResult(content=content, ocr_used=True, pages=1)


class HeicConverter(BaseConverter):
    """Convert HEIC images via OCR."""

    def convert(self, item: FileItem) -> ConvertResult:
        if item.drawing_mode == DrawingMode.SKIP:
            return ConvertResult(content="", ocr_used=False, pages=0)

        img = open_image(item.source_path)
        content = self._ocr(img)
        return ConvertResult(content=content, ocr_used=True, pages=1)
```

- [ ] **Step 5: Create `app/converters/docx.py`**

```python
"""DOCX converter — paragraphs, headings, tables to Markdown."""

from __future__ import annotations

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class DocxConverter(BaseConverter):
    """Convert .docx files to Markdown."""

    def convert(self, item: FileItem) -> ConvertResult:
        try:
            from docx import Document
            from docx.oxml.table import CT_Tbl
            from docx.oxml.text.paragraph import CT_P
            from docx.table import Table
            from docx.text.paragraph import Paragraph

            doc = Document(str(item.source_path))
            lines: list[str] = []
            page_num = 1

            for child in doc.element.body:
                if isinstance(child, CT_P):
                    para = Paragraph(child, doc)
                    for br in child.iter():
                        tag = br.tag.split('}')[-1] if '}' in br.tag else br.tag
                        if tag == 'br' and br.get(
                            '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}type'
                        ) == 'page':
                            page_num += 1
                            lines.append(f"\n---\n\n## Strona {page_num}\n")
                            break
                    md_line = self._para_to_md(para)
                    if md_line:
                        lines.append(md_line)
                elif isinstance(child, CT_Tbl):
                    table = Table(child, doc)
                    lines.append(self._table_to_md(table))

            content = "\n\n".join(l for l in lines if l)
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji DOCX: {e}]", ocr_used=False, pages=1
            )

    # ------------------------------------------------------------------ #
    #  DOCX-specific helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _para_to_md(para) -> str:
        text = para.text.strip()
        if not text:
            return ""
        style = para.style.name.lower() if para.style else ""
        if "heading 1" in style:
            return f"# {text}"
        if "heading 2" in style:
            return f"## {text}"
        if "heading 3" in style:
            return f"### {text}"
        if "heading 4" in style:
            return f"#### {text}"
        return text

    @staticmethod
    def _table_to_md(table) -> str:
        rows: list[str] = []
        for i, row in enumerate(table.rows):
            cells = [c.text.strip().replace("|", "\\|").replace("\n", " ") for c in row.cells]
            rows.append("| " + " | ".join(cells) + " |")
            if i == 0:
                rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
        return "\n".join(rows)
```

- [ ] **Step 6: Create `app/converters/xlsx.py`**

```python
"""XLSX converter — sheets to Markdown tables."""

from __future__ import annotations

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class XlsxConverter(BaseConverter):
    """Convert .xlsx spreadsheets to Markdown tables."""

    def __init__(self, max_sheets: int = 0, **kwargs):
        """
        Args:
            max_sheets: Maximum sheets to convert (0 = unlimited). Used by preview.
        """
        super().__init__(**kwargs)
        self.max_sheets = max_sheets

    def convert(self, item: FileItem) -> ConvertResult:
        try:
            import openpyxl
            wb = openpyxl.load_workbook(str(item.source_path), read_only=True, data_only=True)
            sheets = wb.worksheets
            if self.max_sheets > 0:
                sheets = sheets[:self.max_sheets]

            sections: list[str] = []
            for sheet in sheets:
                rows = list(sheet.iter_rows(values_only=True))
                if not rows:
                    continue
                md_rows: list[str] = []
                for i, row in enumerate(rows):
                    cells = [str(c) if c is not None else "" for c in row]
                    md_rows.append("| " + " | ".join(cells) + " |")
                    if i == 0:
                        md_rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
                sections.append(f"## {sheet.title}\n\n" + "\n".join(md_rows))

            content = "\n\n".join(sections)
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji XLSX: {e}]", ocr_used=False, pages=1
            )
```

- [ ] **Step 7: Create `app/converters/pptx.py`**

```python
"""PPTX converter — slides to Markdown."""

from __future__ import annotations

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class PptxConverter(BaseConverter):
    """Convert .pptx presentations to Markdown."""

    def convert(self, item: FileItem) -> ConvertResult:
        try:
            from pptx import Presentation

            prs = Presentation(str(item.source_path))
            slides_md: list[str] = []

            for slide_num, slide in enumerate(prs.slides, 1):
                slide_lines = [f"## Slajd {slide_num}\n"]
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            text = para.text.strip()
                            if not text:
                                continue
                            level = para.level or 0
                            prefix = "  " * level + "- "
                            slide_lines.append(f"{prefix}{text}")

                    if shape.has_table:
                        table = shape.table
                        slide_lines.append("")
                        rows: list[str] = []
                        for ri, row in enumerate(table.rows):
                            cells = [
                                row.cells[ci].text.strip().replace("|", "\\|").replace("\n", " ")
                                for ci in range(len(row.cells))
                            ]
                            rows.append("| " + " | ".join(cells) + " |")
                            if ri == 0:
                                rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
                        slide_lines.append("\n".join(rows))
                        slide_lines.append("")

                if len(slide_lines) > 1:
                    slides_md.append("\n".join(slide_lines))

            if not slides_md:
                content = "*Prezentacja bez zawartości tekstowej.*"
            else:
                content = "\n\n---\n\n".join(slides_md)

            return ConvertResult(content=content, ocr_used=False, pages=len(prs.slides))
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji PPTX: {e}]", ocr_used=False, pages=1
            )
```

- [ ] **Step 8: Create `app/converters/text.py`**

```python
"""Text-based converters — TXT, MD, CSV, HTML, RTF, EPUB."""

from __future__ import annotations

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class TextConverter(BaseConverter):
    """Convert plain-text and text-derived formats to Markdown.

    Handles: TXT, MD, CSV, HTML, RTF, EPUB.
    Uses file extension sniffing to pick the right parser.
    """

    def convert(self, item: FileItem) -> ConvertResult:
        ext = item.source_path.suffix.lower()

        if ext in (".txt", ".md", ".markdown"):
            return self._convert_plain(item)
        elif ext == ".csv":
            return self._convert_csv(item)
        elif ext in (".html", ".htm"):
            return self._convert_html(item)
        elif ext == ".rtf":
            return self._convert_rtf(item)
        elif ext == ".epub":
            return self._convert_epub(item)
        else:
            return ConvertResult(
                content=f"[Nieobsługiwany format: {ext}]", ocr_used=False, pages=1
            )

    # ------------------------------------------------------------------ #
    #  Format-specific helpers
    # ------------------------------------------------------------------ #

    def _convert_plain(self, item: FileItem) -> ConvertResult:
        try:
            content = item.source_path.read_text(encoding="utf-8", errors="replace")
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd odczytu pliku: {e}]", ocr_used=False, pages=1
            )

    def _convert_csv(self, item: FileItem) -> ConvertResult:
        try:
            import csv
            with open(item.source_path, newline="", encoding="utf-8-sig") as f:
                reader = csv.reader(f)
                rows = list(reader)
            if not rows:
                return ConvertResult(content="*Pusty plik CSV.*", ocr_used=False, pages=1)
            md_rows: list[str] = []
            for i, row in enumerate(rows):
                cells = [c.replace("|", "\\|") for c in row]
                md_rows.append("| " + " | ".join(cells) + " |")
                if i == 0:
                    md_rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
            content = "\n".join(md_rows)
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji CSV: {e}]", ocr_used=False, pages=1
            )

    def _convert_html(self, item: FileItem) -> ConvertResult:
        try:
            from markdownify import markdownify as md
            html = item.source_path.read_text(encoding="utf-8", errors="replace")
            content = md(html, heading_style="ATX", strip=["script", "style"])
            if not content.strip():
                content = "*Pusty dokument HTML.*"
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji HTML: {e}]", ocr_used=False, pages=1
            )

    def _convert_rtf(self, item: FileItem) -> ConvertResult:
        try:
            from striprtf.striprtf import rtf_to_text
            rtf_text = item.source_path.read_text(encoding="utf-8", errors="replace")
            content = rtf_to_text(rtf_text)
            if not content.strip():
                content = "*Pusty dokument RTF.*"
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji RTF: {e}]", ocr_used=False, pages=1
            )

    def _convert_epub(self, item: FileItem) -> ConvertResult:
        try:
            import ebooklib
            from ebooklib import epub
            from markdownify import markdownify as md

            book = epub.read_epub(str(item.source_path))
            chapters: list[str] = []
            for doc_item in book.get_items():
                if doc_item.get_type() == ebooklib.ITEM_DOCUMENT:
                    html = doc_item.get_content().decode("utf-8", errors="replace")
                    text = md(html, heading_style="ATX", strip=["script", "style"])
                    if text.strip():
                        chapters.append(text.strip())

            if not chapters:
                content = "*Książka EPUB bez zawartości tekstowej.*"
            else:
                content = "\n\n---\n\n".join(chapters)

            return ConvertResult(content=content, ocr_used=False,
                                pages=len(chapters) or 1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji EPUB: {e}]", ocr_used=False, pages=1
            )
```

- [ ] **Step 9: Create `app/converters/registry.py`**

```python
"""Converter registry — maps FileType → converter class."""

from __future__ import annotations

from app.models.file_item import FileType
from app.converters.base import BaseConverter
from app.converters.pdf import PdfConverter
from app.converters.image import ImageConverter, HeicConverter
from app.converters.docx import DocxConverter
from app.converters.xlsx import XlsxConverter
from app.converters.pptx import PptxConverter
from app.converters.text import TextConverter


_REGISTRY: dict[FileType, type[BaseConverter]] = {
    FileType.PDF_TEXT:  PdfConverter,
    FileType.PDF_SCAN:  PdfConverter,
    FileType.IMAGE:     ImageConverter,
    FileType.HEIC:      HeicConverter,
    FileType.DOCX:      DocxConverter,
    FileType.XLSX:      XlsxConverter,
    FileType.PPTX:      PptxConverter,
    FileType.TXT:       TextConverter,
    FileType.MARKDOWN:  TextConverter,
    FileType.CSV:       TextConverter,
    FileType.HTML:      TextConverter,
    FileType.RTF:       TextConverter,
    FileType.EPUB:      TextConverter,
}


def get_converter(file_type: FileType, **kwargs) -> BaseConverter | None:
    """Return a converter instance for the given file type, or None if unsupported."""
    cls = _REGISTRY.get(file_type)
    if cls is None:
        return None
    return cls(**kwargs)
```

- [ ] **Step 10: Commit**

```bash
git add app/converters/
git commit -m "feat: add app/converters/ package with BaseConverter and all format converters"
```

---

### Task 2: Rewire ConverterThread and PreviewWorker to use converters

**Files:**
- Modify: `app/workers/converter.py`
- Modify: `app/workers/preview_worker.py`

**Interfaces:**
- Consumes: `get_converter(file_type, **kwargs) -> BaseConverter` from Task 1
- Produces: Same public signals/methods on `ConverterThread` and `PreviewWorker` — no API change

- [ ] **Step 1: Rewrite `app/workers/converter.py` — replace per-format methods with converter calls**

Replace the entire file content:

```python
"""Converter worker — converts FileItems to Markdown using the converters package."""

import re
import shutil
import logging
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from PyQt6.QtCore import QThread, pyqtSignal

from app.models.file_item import FileItem, FileType, DrawingMode
from app.utils.markdown_gen import generate_markdown
from app.utils.metadata import extract_metadata
from app.utils.hash_utils import file_sha256
from app.converters.registry import get_converter

logger = logging.getLogger(__name__)

MAX_WORKERS = max(2, (__import__("os").cpu_count() or 4) - 1)


class ConverterThread(QThread):
    progress = pyqtSignal(int, int, str)       # current, total, message
    log = pyqtSignal(str, str)                 # message, level (info/warn/error)
    attachment_extracted = pyqtSignal(int, str)  # count, source_name
    finished = pyqtSignal()
    cancelled = pyqtSignal()

    def __init__(
        self,
        items: list[FileItem],
        source_dir: Path,
        output_dir: Path,
        ocr_lang: str,
        copy_originals: bool,
        update_mode: str,
        tesseract_cmd: str | None,
        user_tags: list[str] | None = None,
        custom_attrs: dict[str, str] | None = None,
        ai_endpoint: str = "",
        ai_key: str = "",
        ai_model: str = "",
        ai_auto_tags: bool = False,
        ai_auto_summary: bool = False,
        ai_max_chars: int = 32_000,
        generate_moc: bool = False,
    ):
        super().__init__()
        self.items = items
        self.source_dir = source_dir
        self.output_dir = output_dir
        self.ocr_lang = ocr_lang
        self.copy_originals = copy_originals
        self.update_mode = update_mode
        self.tesseract_cmd = tesseract_cmd
        self.user_tags = user_tags or []
        self.custom_attrs = custom_attrs or {}
        self.ai_auto_tags = ai_auto_tags
        self.ai_auto_summary = ai_auto_summary
        self.ai_max_chars = ai_max_chars
        self.generate_moc = generate_moc

        # Create LLM client once — it's stateless and thread-safe
        self._llm = None
        if ai_endpoint and (ai_auto_tags or ai_auto_summary):
            from app.utils.llm import LLMClient
            self._llm = LLMClient(
                endpoint=ai_endpoint,
                api_key=ai_key,
                model=ai_model or "gpt-4o",
                max_chars=ai_max_chars,
            )

    # ------------------------------------------------------------------ #
    #  Main loop
    # ------------------------------------------------------------------ #

    def run(self):
        total = len(self.items)
        completed = 0

        # DPI for full conversion (higher than preview)
        converter_kwargs = dict(
            ocr_lang=self.ocr_lang,
            tesseract_cmd=self.tesseract_cmd,
            dpi=300,
        )

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {}
            for item in self.items:
                future = executor.submit(self._convert_item, item, converter_kwargs)
                futures[future] = item

            for future in as_completed(futures):
                if self.isInterruptionRequested():
                    executor.shutdown(wait=False, cancel_futures=True)
                    self.cancelled.emit()
                    return

                item = futures[future]
                completed += 1
                try:
                    future.result()
                    item.converted = True
                except Exception as e:
                    item.error = str(e)
                    self.log.emit(f"BŁĄD {item.source_path.name}: {e}", "error")
                    logger.error("Conversion error: %s — %s", item.source_path, e)

                self.progress.emit(completed, total, item.source_path.name)

        # Generate MOC index notes after all items are converted
        if self.generate_moc and not self.isInterruptionRequested():
            try:
                self._generate_moc_notes()
            except Exception as e:
                self.log.emit(f"Błąd generowania MOC: {e}", "warn")
                logger.warning("MOC generation error: %s", e)

        self.finished.emit()

    # ------------------------------------------------------------------ #
    #  Path helpers
    # ------------------------------------------------------------------ #

    def _rel(self, path: Path) -> Path:
        return path.relative_to(self.source_dir)

    def _md_path(self, item: FileItem) -> Path:
        rel = self._rel(item.source_path).with_suffix(".md")
        return self.output_dir / rel

    def _attachment_path(self, item: FileItem) -> Path | None:
        if not self.copy_originals:
            return None
        rel = self._rel(item.source_path)
        return self.output_dir / "_attachments" / rel

    def _attachment_rel_str(self, item: FileItem) -> str | None:
        if not self.copy_originals:
            return None
        rel = self._rel(item.source_path)
        return "_attachments/" + rel.as_posix()

    def _attachments_dir(self, item: FileItem) -> Path:
        """Folder for extracted embedded images."""
        rel = self._rel(item.source_path)
        return self.output_dir / "_attachments" / rel.parent

    def _copy_original(self, item: FileItem):
        dest = self._attachment_path(item)
        if dest is None:
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.copy2(item.source_path, dest)

    # ------------------------------------------------------------------ #
    #  Per-item dispatch (uses converters package)
    # ------------------------------------------------------------------ #

    def _convert_item(self, item: FileItem, converter_kwargs: dict):
        if item.file_type == FileType.OTHER:
            if self.copy_originals:
                self._copy_original(item)
            return

        if item.file_type == FileType.OLD_DOC:
            self.log.emit(
                f"POMINIĘTO {item.source_path.name}: {item.error}", "warn"
            )
            return

        # Get the appropriate converter
        converter = get_converter(item.file_type, **converter_kwargs)
        if converter is None:
            self.log.emit(
                f"POMINIĘTO {item.source_path.name}: brak konwertera", "warn"
            )
            return

        # Convert
        result = converter.convert(item)

        # Extract embedded images from DOCX/PPTX/PDF
        embedded = self._extract_embedded(item)
        if embedded:
            self.attachment_extracted.emit(len(embedded), item.source_path.name)

        # Write markdown
        self._enrich_and_write(item, result.content, ocr_used=result.ocr_used,
                               pages=result.pages, embedded_images=embedded)

        # Copy original to attachments
        if self.copy_originals:
            self._copy_original(item)

    # ------------------------------------------------------------------ #
    #  Change detection
    # ------------------------------------------------------------------ #

    def _has_changed(self, item: FileItem) -> bool:
        """Return True if the source file is newer/different than the existing .md."""
        md_path = self._md_path(item)
        if not md_path.exists():
            return True

        current_mtime = item.source_path.stat().st_mtime
        current_mtime_str = datetime.fromtimestamp(
            current_mtime, tz=timezone.utc
        ).isoformat()

        try:
            existing_text = md_path.read_text(encoding="utf-8")
            m = re.search(r'^source_mtime:\s*"([^"]*)"', existing_text, re.MULTILINE)
            if m and m.group(1) == current_mtime_str:
                return False
        except Exception:
            pass

        current_hash = file_sha256(item.source_path)
        try:
            m = re.search(r'^source_hash:\s*"([^"]*)"', existing_text, re.MULTILINE)
            if m and m.group(1) == current_hash:
                return False
        except Exception:
            pass

        return True

    # ------------------------------------------------------------------ #
    #  Enrich & write
    # ------------------------------------------------------------------ #

    def _enrich_and_write(self, item: FileItem, content: str, ocr_used: bool, pages: int,
                          embedded_images: list[str] | None = None):
        source_meta = extract_metadata(item.source_path, item.file_type.value)

        ai_tags: list[str] = []
        summary = ""

        if self._llm and self._should_use_llm(content):
            if self.ai_auto_tags:
                try:
                    ai_tags = self._llm.generate_tags(content)
                    if ai_tags:
                        self.log.emit(
                            f"Tagi AI ({item.source_path.name}): {', '.join(ai_tags)}", "info"
                        )
                except Exception as e:
                    self.log.emit(f"Błąd generowania tagów: {e}", "warn")
                    logger.warning("Tag generation error: %s", e)

            if self.ai_auto_summary:
                try:
                    summary = self._llm.generate_summary(content)
                except Exception as e:
                    self.log.emit(f"Błąd generowania podsumowania: {e}", "warn")
                    logger.warning("Summary generation error: %s", e)

        all_tags = list(self.user_tags)
        for t in ai_tags:
            if t.lower() not in {x.lower() for x in all_tags}:
                all_tags.append(t)

        source_mtime = datetime.fromtimestamp(
            item.source_path.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        source_hash = file_sha256(item.source_path)

        self._write_md(
            item, content, ocr_used=ocr_used, pages=pages,
            tags=all_tags, metadata=source_meta, custom_attrs=self.custom_attrs,
            summary=summary, source_mtime=source_mtime, source_hash=source_hash,
            embedded_images=embedded_images,
        )

    def _write_md(
        self, item: FileItem, content: str, ocr_used: bool, pages: int,
        tags: list[str] | None = None,
        metadata: dict[str, str] | None = None,
        custom_attrs: dict[str, str] | None = None,
        summary: str = "",
        source_mtime: str = "",
        source_hash: str = "",
        embedded_images: list[str] | None = None,
    ):
        md_path = self._md_path(item)

        if self.update_mode == "changed_only":
            if not self._has_changed(item):
                self.log.emit(f"POMINIĘTO (bez zmian) {item.source_path.name}", "info")
                return
        elif self.update_mode == "skip" and md_path.exists():
            self.log.emit(f"POMINIĘTO {item.source_path.name}", "warn")
            return

        md_path.parent.mkdir(parents=True, exist_ok=True)
        title = item.source_path.stem
        source_rel = self._rel(item.source_path).as_posix()
        att_rel = self._attachment_rel_str(item)

        body = content.strip() if content.strip() else "*Brak treści tekstowej.*"
        if embedded_images:
            image_links = "\n\n".join(f"![[{ref}]]" for ref in embedded_images)
            body += f"\n\n## Osadzone obrazy\n\n{image_links}"

        md = generate_markdown(
            title=title,
            source_rel=source_rel,
            file_type=item.file_type.value,
            pages=pages,
            ocr_used=ocr_used,
            large_format=item.is_large_format,
            attachment_rel=att_rel,
            content=body,
            tags=tags,
            metadata=metadata,
            custom_attrs=custom_attrs,
            summary=summary,
            source_mtime=source_mtime,
            source_hash=source_hash,
        )
        md_path.write_text(md, encoding="utf-8")
        self.log.emit(f"OK  {item.source_path.name}", "info")
        logger.info("Converted: %s", item.source_path)

    # ------------------------------------------------------------------ #
    #  Embedded image extraction
    # ------------------------------------------------------------------ #

    def _extract_embedded(self, item: FileItem) -> list[str]:
        """Extract embedded images and return relative paths for ![[...]] embeds."""
        from app.utils.extract_attachments import (
            extract_from_docx, extract_from_pptx, extract_from_pdf,
        )
        att_dir = self._attachments_dir(item)
        try:
            if item.file_type == FileType.DOCX:
                return extract_from_docx(item.source_path, att_dir)
            elif item.file_type == FileType.PPTX:
                return extract_from_pptx(item.source_path, att_dir)
            elif item.file_type in (FileType.PDF_TEXT, FileType.PDF_SCAN):
                return extract_from_pdf(item.source_path, att_dir)
        except Exception as e:
            self.log.emit(f"Błąd wydobywania obrazów z {item.source_path.name}: {e}", "warn")
            logger.warning("Embedded image extraction error: %s — %s", item.source_path, e)
        return []

    # ------------------------------------------------------------------ #
    #  MOC generation
    # ------------------------------------------------------------------ #

    def _generate_moc_notes(self):
        """Generate _index.md MOC notes for each folder in the output directory."""
        self.log.emit("Generowanie indeksów MOC…", "info")
        logger.info("Starting MOC generation for %s", self.output_dir)

        folders: dict[Path, list[Path]] = {}
        for md_file in self.output_dir.rglob("*.md"):
            if md_file.name.startswith("_index"):
                continue
            rel = md_file.relative_to(self.output_dir)
            folder = rel.parent
            folders.setdefault(folder, []).append(rel)

        for folder, md_files in sorted(folders.items()):
            moc_path = self.output_dir / folder / "_index.md"
            lines = [
                "---",
                f'title: "Indeks – {folder.name or "Główny"}"',
                f'generated: "{datetime.now(timezone.utc).isoformat()}"',
                'type: moc',
                "---",
                "",
                f"# {folder.name or 'Vault'}",
                "",
            ]

            by_subfolder: dict[str, list[str]] = {}
            for md_rel in sorted(md_files):
                sub = str(md_rel.parent.relative_to(folder)) if md_rel.parent != folder else "."
                name = md_rel.stem
                by_subfolder.setdefault(sub, []).append(name)

            for sub, names in sorted(by_subfolder.items()):
                if sub != ".":
                    lines.append(f"## {sub}")
                    lines.append("")
                for name in sorted(names):
                    if sub == ".":
                        lines.append(f"- [[{name}]]")
                    else:
                        lines.append(f"- [[{sub}/{name}]]")
                lines.append("")

            moc_path.parent.mkdir(parents=True, exist_ok=True)
            moc_path.write_text("\n".join(lines), encoding="utf-8")
            self.log.emit(f"MOC  {moc_path.relative_to(self.output_dir)}", "info")

    # ------------------------------------------------------------------ #
    #  Helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _should_use_llm(content: str) -> bool:
        stripped = content.strip()
        if not stripped:
            return False
        if stripped == "*Brak treści tekstowej.*":
            return False
        if stripped.startswith("[Błąd"):
            return False
        if len(stripped) < 30:
            return False
        return True
```

- [ ] **Step 2: Rewrite `app/workers/preview_worker.py` — use converters, remove duplication**

Replace the entire file content:

```python
"""Preview worker — converts a single file to Markdown without writing to disk."""

from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from app.models.file_item import FileItem, FileType
from app.utils.markdown_gen import generate_markdown
from app.utils.metadata import extract_metadata
from app.converters.registry import get_converter


class PreviewWorker(QThread):
    """Converts a single FileItem to a Markdown string for preview."""

    preview_ready = pyqtSignal(str, str)   # markdown_text, source_name
    preview_error = pyqtSignal(str)        # error message

    def __init__(
        self,
        item: FileItem,
        source_dir: Path,
        ocr_lang: str,
        copy_originals: bool,
        tesseract_cmd: str | None,
        user_tags: list[str] | None = None,
        custom_attrs: dict[str, str] | None = None,
    ):
        super().__init__()
        self.item = item
        self.source_dir = source_dir
        self.ocr_lang = ocr_lang
        self.copy_originals = copy_originals
        self.tesseract_cmd = tesseract_cmd
        self.user_tags = user_tags or []
        self.custom_attrs = custom_attrs or {}

    def run(self):
        try:
            # Use same converter classes as full conversion, but with lower DPI
            converter = get_converter(
                self.item.file_type,
                ocr_lang=self.ocr_lang,
                tesseract_cmd=self.tesseract_cmd,
                dpi=200,
            )

            if converter is None:
                content = "*Brak podglądu dla tego typu pliku.*"
                pages = 1
                ocr_used = False
            else:
                # Limit PDF preview to 5 pages
                if hasattr(converter, 'max_pages'):
                    converter.max_pages = 5
                # Limit XLSX preview to 3 sheets
                if hasattr(converter, 'max_sheets'):
                    converter.max_sheets = 3

                result = converter.convert(self.item)
                content = result.content
                pages = result.pages
                ocr_used = result.ocr_used

            # Generate full markdown with frontmatter
            source_rel = self.item.source_path.relative_to(self.source_dir).as_posix()
            md = generate_markdown(
                title=self.item.source_path.stem,
                source_rel=source_rel,
                file_type=self.item.file_type.value,
                pages=pages,
                ocr_used=ocr_used,
                large_format=self.item.is_large_format,
                attachment_rel=None,
                content=content,
                tags=self.user_tags,
                metadata=extract_metadata(self.item.source_path, self.item.file_type.value),
                custom_attrs=self.custom_attrs,
                summary="",
            )
            self.preview_ready.emit(md, self.item.source_path.name)
        except Exception as e:
            self.preview_error.emit(str(e))
```

- [ ] **Step 3: Commit**

```bash
git add app/workers/converter.py app/workers/preview_worker.py
git commit -m "refactor: use app/converters/ in ConverterThread and PreviewWorker — eliminate ~400 lines of duplication"
```

---

### Task 3: Extract MOC generation to `app/utils/moc.py`

**Files:**
- Create: `app/utils/moc.py`
- Modify: `app/workers/converter.py` (remove `_generate_moc_notes`, import from moc.py)

**Interfaces:**
- Produces: `generate_moc_notes(output_dir: Path, log_callback: Callable | None = None) -> None`

- [ ] **Step 1: Create `app/utils/moc.py`**

```python
"""MOC (Map of Content) generation — creates _index.md notes per folder."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


def generate_moc_notes(
    output_dir: Path,
    log_callback: Callable[[str, str], None] | None = None,
) -> None:
    """Generate _index.md MOC notes for each folder in the output directory.

    Args:
        output_dir: Root of the output vault.
        log_callback: Optional (message, level) callback for progress reporting.
    """
    def _log(msg: str, level: str = "info"):
        if log_callback:
            log_callback(msg, level)

    _log("Generowanie indeksów MOC…", "info")

    # Collect all generated .md files grouped by folder
    folders: dict[Path, list[Path]] = {}
    for md_file in output_dir.rglob("*.md"):
        if md_file.name.startswith("_index"):
            continue  # Don't index MOC files themselves
        rel = md_file.relative_to(output_dir)
        folder = rel.parent
        folders.setdefault(folder, []).append(rel)

    for folder, md_files in sorted(folders.items()):
        moc_path = output_dir / folder / "_index.md"
        lines = [
            "---",
            f'title: "Indeks – {folder.name or "Główny"}"',
            f'generated: "{datetime.now(timezone.utc).isoformat()}"',
            'type: moc',
            "---",
            "",
            f"# {folder.name or 'Vault'}",
            "",
        ]

        # Group by subfolder
        by_subfolder: dict[str, list[str]] = {}
        for md_rel in sorted(md_files):
            sub = str(md_rel.parent.relative_to(folder)) if md_rel.parent != folder else "."
            name = md_rel.stem
            by_subfolder.setdefault(sub, []).append(name)

        for sub, names in sorted(by_subfolder.items()):
            if sub != ".":
                lines.append(f"## {sub}")
                lines.append("")
            for name in sorted(names):
                if sub == ".":
                    lines.append(f"- [[{name}]]")
                else:
                    lines.append(f"- [[{sub}/{name}]]")
            lines.append("")

        moc_path.parent.mkdir(parents=True, exist_ok=True)
        moc_path.write_text("\n".join(lines), encoding="utf-8")
        _log(f"MOC  {moc_path.relative_to(output_dir)}", "info")
```

- [ ] **Step 2: Update `app/workers/converter.py` — replace `_generate_moc_notes` method with call to `generate_moc_notes` from moc.py**

In `converter.py`, add the import at the top:

```python
from app.utils.moc import generate_moc_notes as _gen_moc_notes
```

Then replace the `_generate_moc_notes` method body with a delegation call:

```python
    def _generate_moc_notes(self):
        """Generate _index.md MOC notes for each folder in the output directory."""
        _gen_moc_notes(
            self.output_dir,
            log_callback=self.log.emit,
        )
```

And remove the old method body (the 47 lines of MOC generation logic). The full method becomes just the 5 lines above.

- [ ] **Step 3: Commit**

```bash
git add app/utils/moc.py app/workers/converter.py
git commit -m "refactor: extract MOC generation to app/utils/moc.py"
```

---

### Task 4: Extract change detection to `app/utils/change_detection.py`

**Files:**
- Create: `app/utils/change_detection.py`
- Modify: `app/workers/converter.py` (remove `_has_changed`, import from change_detection.py)

**Interfaces:**
- Produces: `has_file_changed(source_path: Path, md_path: Path) -> bool`

- [ ] **Step 1: Create `app/utils/change_detection.py`**

```python
"""Change detection — compare source file mtime/hash with existing .md frontmatter."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from app.utils.hash_utils import file_sha256


def has_file_changed(source_path: Path, md_path: Path) -> bool:
    """Return True if the source file is newer/different than the existing .md.

    Uses a two-stage check:
    1. Compare mtime (fast — catches most changes)
    2. If mtime differs, compute SHA-256 hash to confirm actual content change
    """
    if not md_path.exists():
        return True

    # Stage 1: compare mtime
    current_mtime = source_path.stat().st_mtime
    current_mtime_str = datetime.fromtimestamp(
        current_mtime, tz=timezone.utc
    ).isoformat()

    try:
        existing_text = md_path.read_text(encoding="utf-8")
        m = re.search(r'^source_mtime:\s*"([^"]*)"', existing_text, re.MULTILINE)
        if m and m.group(1) == current_mtime_str:
            # mtime matches → file not touched since last conversion
            return False
    except Exception:
        pass

    # Stage 2: mtime differs → recompute hash to confirm actual content change
    current_hash = file_sha256(source_path)
    try:
        m = re.search(r'^source_hash:\s*"([^"]*)"', existing_text, re.MULTILINE)
        if m and m.group(1) == current_hash:
            return False
    except Exception:
        pass

    return True
```

- [ ] **Step 2: Update `app/workers/converter.py` — replace `_has_changed` method with import**

Add import at top:

```python
from app.utils.change_detection import has_file_changed
```

Replace the `_has_changed` method body with delegation:

```python
    def _has_changed(self, item: FileItem) -> bool:
        """Return True if the source file is newer/different than the existing .md."""
        return has_file_changed(item.source_path, self._md_path(item))
```

Remove the old `_has_changed` method body (the ~30 lines of change detection logic).

- [ ] **Step 3: Commit**

```bash
git add app/utils/change_detection.py app/workers/converter.py
git commit -m "refactor: extract change detection to app/utils/change_detection.py"
```

---

### Task 5: Dynamic MAX_WORKERS

**Files:**
- Modify: `app/workers/converter.py` (line 19 — change `MAX_WORKERS = 4` to dynamic)

**Interfaces:**
- Produces: `MAX_WORKERS = max(2, (os.cpu_count() or 4) - 1)` (module-level constant in converter.py)

- [ ] **Step 1: Change MAX_WORKERS in converter.py**

This was already done in Task 2's file rewrite. Verify the line exists at the top of `converter.py`:

```python
MAX_WORKERS = max(2, (__import__("os").cpu_count() or 4) - 1)
```

If not present, add it after the imports and before the `ConverterThread` class definition.

- [ ] **Step 2: Commit**

```bash
git add app/workers/converter.py
git commit -m "feat: dynamic MAX_WORKERS based on CPU count (leave 1 core for UI)"
```

---

### Task 6: closeEvent handling during conversion

**Files:**
- Modify: `app/main_window.py`

- [ ] **Step 1: Add `closeEvent` override to MainWindow**

Insert the method inside the `MainWindow` class, after the `__init__` method:

```python
    def closeEvent(self, event):
        if self._converter and self._converter.isRunning():
            answer = QMessageBox.question(
                self,
                "Konwersja w toku",
                "Konwersja jest w toku. Czy na pewno chcesz przerwać i zamknąć aplikację?",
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
```

- [ ] **Step 2: Commit**

```bash
git add app/main_window.py
git commit -m "feat: add closeEvent confirmation dialog during active conversion"
```

---

### Task 7: File logging alongside UI

**Files:**
- Modify: `app/main_window.py` — add logging config at module level
- Modify: `app/workers/converter.py` — logger already added in Task 2 rewrite

- [ ] **Step 1: Add logging configuration to `main.py` (entry point)**

Read `main.py` first, then add after existing imports:

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("alltomd.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
```

Note: The logger is already used in `converter.py` (from Task 2 rewrite). This step just configures the root logger so those calls actually write to file.

- [ ] **Step 2: Commit**

```bash
git add main.py
git commit -m "feat: add file logging (alltomd.log with rotation)"
```

---

### Task 8: API key encryption

**Files:**
- Create: `app/utils/crypto.py`
- Modify: `app/tabs/setup_tab.py` — encrypt on save, decrypt on load

**Interfaces:**
- Produces: `encrypt_api_key(plain: str) -> str`, `decrypt_api_key(encrypted: str) -> str`
- Consumes by setup_tab.py: encrypt before QSettings save, decrypt after QSettings load

- [ ] **Step 1: Create `app/utils/crypto.py`**

```python
"""Lightweight API key encryption using XOR + base64 (stdlib only)."""

from __future__ import annotations

import base64
import hashlib
import platform


def _machine_key() -> bytes:
    """Derive a 32-byte key from machine identity."""
    raw = platform.node() or "alltomd"
    return hashlib.sha256(raw.encode()).digest()


def encrypt_api_key(plain: str) -> str:
    """Encrypt API key with XOR + base64. Returns 'v1:<base64>'."""
    key = _machine_key()
    plain_bytes = plain.encode("utf-8")
    encrypted = bytes(p ^ key[i % len(key)] for i, p in enumerate(plain_bytes))
    return "v1:" + base64.urlsafe_b64encode(encrypted).decode()


def decrypt_api_key(encrypted: str) -> str:
    """Decrypt API key. Handles legacy plaintext (no 'v1:' prefix)."""
    if not encrypted.startswith("v1:"):
        return encrypted  # legacy plain text — backward compatible
    encrypted_bytes = base64.urlsafe_b64decode(encrypted[3:])
    key = _machine_key()
    decrypted = bytes(b ^ key[i % len(key)] for i, b in enumerate(encrypted_bytes))
    return decrypted.decode("utf-8")
```

- [ ] **Step 2: Modify `app/tabs/setup_tab.py` — encrypt on save, decrypt on load**

In `setup_tab.py`, add import at top:

```python
from app.utils.crypto import encrypt_api_key, decrypt_api_key
```

In `_save_settings()`, change the line:
```python
# OLD:
s.setValue("ai_key", self.ai_key_edit.text().strip())
# NEW:
s.setValue("ai_key", encrypt_api_key(self.ai_key_edit.text().strip()))
```

In `_load_settings()`, change the line:
```python
# OLD:
self.ai_key_edit.setText(s.value("ai_key", ""))
# NEW:
self.ai_key_edit.setText(decrypt_api_key(s.value("ai_key", "")))
```

- [ ] **Step 3: Commit**

```bash
git add app/utils/crypto.py app/tabs/setup_tab.py
git commit -m "feat: encrypt API key in QSettings with XOR+base64 (machine-keyed)"
```

---

### Task 9: Parallel scanner

**Files:**
- Modify: `app/workers/scanner.py`

- [ ] **Step 1: Rewrite `app/workers/scanner.py` with ThreadPoolExecutor**

Replace the entire file content:

```python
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
```

- [ ] **Step 2: Commit**

```bash
git add app/workers/scanner.py
git commit -m "feat: parallel scanner using ThreadPoolExecutor (4 workers)"
```

---

## Execution Order

```
Task 1 (converters package)
  └─► Task 2 (rewire workers)
        ├─► Task 3 (MOC module)
        ├─► Task 4 (change detection)
        ├─► Task 5 (dynamic MAX_WORKERS)
        ├─► Task 6 (closeEvent)
        ├─► Task 7 (file logging)
        ├─► Task 8 (API key crypto)
        └─► Task 9 (parallel scanner)
```

Tasks 3-9 are all independent of each other and can run in parallel after Task 2 completes.
