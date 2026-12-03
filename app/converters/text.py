"""Text-based converters — TXT, MD, CSV, HTML, RTF, EPUB."""

from __future__ import annotations

import re

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


# RTF code page numbers (\ansicpgN) → Python codec names. Only the common
# Windows code pages are mapped; anything else falls back to cp1252, which is
# what striprtf itself defaults to.
_RTF_CODEPAGES = {
    437: "cp437", 850: "cp850", 874: "cp874", 932: "cp932", 936: "gbk",
    949: "cp949", 950: "cp950",
    1250: "cp1250", 1251: "cp1251", 1252: "cp1252", 1253: "cp1253",
    1254: "cp1254", 1255: "cp1255", 1256: "cp1256", 1257: "cp1257",
    1258: "cp1258",
    10000: "mac_roman", 65001: "utf-8",
}


def _rtf_codepage(raw: bytes) -> int | None:
    """Return the code page declared by ``\\ansicpgN`` in an RTF header."""
    m = re.search(rb"\\ansicpg(\d+)", raw[:4096])
    return int(m.group(1)) if m else None


def _rtf_encoding(raw: bytes) -> str:
    """Pick the text encoding to read the RTF bytes with.

    Modern RTF (Word 2007+) escapes non-ASCII as ``\\uN`` and stores a pure
    ASCII header declaring ``\\ansicpg65001``. Legacy files store raw bytes in
    an ANSI code page, so the declared ``\\ansicpgN`` is correct for those.
    UTF-8 is tried first only when no code page is declared — decoding such a
    file as cp1252 would mangle it. Files with ``\\uN`` escapes decode
    identically under any single-byte codec.
    """
    cp = _rtf_codepage(raw)
    if cp is not None:
        return _RTF_CODEPAGES.get(cp, "cp1252")
    try:
        raw.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1252"


def _striprtf_encoding(raw: bytes) -> str:
    """Encoding name to hand striprtf for ``\\'hh`` hex-escape interpretation."""
    cp = _rtf_codepage(raw)
    return _RTF_CODEPAGES.get(cp, "cp1252") if cp is not None else "cp1252"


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
            raw = item.source_path.read_bytes()
            rtf_text = raw.decode(_rtf_encoding(raw), errors="replace")
            content = rtf_to_text(rtf_text, encoding=_striprtf_encoding(raw))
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
