"""Base class for all format converters."""

from __future__ import annotations

import abc
from dataclasses import dataclass, field

from PIL import Image

from app.models.file_item import FileItem, DrawingMode
from app.utils.ocr_engine import ocr_image


@dataclass
class ConvertResult:
    """Output of a single file conversion."""
    content: str
    ocr_used: bool = False
    pages: int = 1
    embedded_images: list[str] = field(default_factory=list)


class BaseConverter(abc.ABC):
    """Common logic shared by all format converters.

    Subclasses implement ``convert(item) -> ConvertResult``.
    """

    def __init__(
        self,
        ocr_lang: str = "pol+eng",
        tesseract_cmd: str | None = None,
        dpi: int = 300,
        ocr_max_side: int = 0,
        ocr_psm: int = 0,
    ):
        self.ocr_lang = ocr_lang
        self.tesseract_cmd = tesseract_cmd
        self.dpi = dpi
        self.ocr_max_side = ocr_max_side
        self.ocr_psm = ocr_psm

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #

    @abc.abstractmethod
    def convert(self, item: FileItem) -> ConvertResult:
        """Convert a single file. Must be overridden by subclasses."""
        ...

    # ------------------------------------------------------------------ #
    #  Shared helpers
    # ------------------------------------------------------------------ #

    def _ocr(self, img: Image.Image) -> str:
        """Run Tesseract OCR on a PIL image."""
        return ocr_image(
            img,
            self.ocr_lang,
            self.tesseract_cmd,
            psm=self.ocr_psm or None,
            max_side=self.ocr_max_side or None,
        )

    @staticmethod
    def _join_pages(page_sections: list[tuple[int, str]]) -> str:
        """Join per-page text sections into a single Markdown string.

        Page 1 gets no heading (matching DOCX, which only inserts a
        "## Strona N" heading on an actual page-break) so the content fed
        to the LLM doesn't start with a Markdown header — that was priming
        the model to echo a heading back into the AI summary.
        """
        parts: list[str] = []
        for page_num, text in page_sections:
            if page_num <= 1:
                parts.append(text.strip())
            else:
                parts.append(f"## Strona {page_num}\n\n{text.strip()}")
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _needs_title_block_crop(item: FileItem) -> bool:
        """True when a large-format drawing should show only the title block."""
        return item.is_large_format and item.drawing_mode == DrawingMode.RIGHT_SIDE

