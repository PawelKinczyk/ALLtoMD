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

        # Append image placeholders so the pipeline can inline them
        page_sections_with_imgs: list[tuple[int, str]] = []
        for pn, text in page_sections:
            page_sections_with_imgs.append(
                (pn, text + f"\n\n[IMG_PAGE_IMG:{pn}]")
            )
        content = self._join_pages(page_sections_with_imgs)
        return ConvertResult(content=content, ocr_used=any_ocr, pages=n)
