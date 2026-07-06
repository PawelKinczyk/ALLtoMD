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
