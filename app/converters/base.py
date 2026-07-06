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
