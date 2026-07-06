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
