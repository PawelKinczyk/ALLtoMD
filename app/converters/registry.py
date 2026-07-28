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
from app.converters.email import EmailConverter
from app.converters.odf import LibreOfficeConverter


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
    FileType.EMAIL:     EmailConverter,
    FileType.ODT:      LibreOfficeConverter,
    FileType.ODS:      LibreOfficeConverter,
    FileType.ODP:      LibreOfficeConverter,
    FileType.DOC:      LibreOfficeConverter,
    FileType.XLS:      LibreOfficeConverter,
}


def get_converter(file_type: FileType, **kwargs) -> BaseConverter | None:
    """Return a converter instance for the given file type, or None if unsupported."""
    cls = _REGISTRY.get(file_type)
    if cls is None:
        return None
    return cls(**kwargs)
