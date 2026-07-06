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
