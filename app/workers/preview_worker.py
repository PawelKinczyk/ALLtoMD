"""Preview worker — converts a single file to Markdown without writing to disk."""

from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from app.models.file_item import FileItem, FileType
from app.utils.markdown_gen import generate_markdown, make_title
from app.utils.metadata import extract_metadata
from app.converters.registry import get_converter, _REGISTRY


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
        title_dot_replacement: str = "",
    ):
        super().__init__()
        self.item = item
        self.source_dir = source_dir
        self.ocr_lang = ocr_lang
        self.copy_originals = copy_originals
        self.tesseract_cmd = tesseract_cmd
        self.user_tags = user_tags or []
        self.custom_attrs = custom_attrs or {}
        self.title_dot_replacement = title_dot_replacement

    def run(self):
        try:
            # Use same converter classes as full conversion, but with lower DPI.
            # max_pages/max_sheets are preview-only limits — pass them only to
            # the converters that actually accept them (BaseConverter does not).
            kwargs = dict(
                ocr_lang=self.ocr_lang,
                tesseract_cmd=self.tesseract_cmd,
                dpi=200,
                max_pages=5,
                max_sheets=3,
            )
            converter_cls = _REGISTRY.get(self.item.file_type)
            if converter_cls is not None:
                import inspect
                accepted = inspect.signature(converter_cls.__init__).parameters
                kwargs = {k: v for k, v in kwargs.items() if k in accepted}
            converter = get_converter(self.item.file_type, **kwargs)

            if converter is None:
                content = "*Brak podglądu dla tego typu pliku.*"
                pages = 1
                ocr_used = False
            else:
                result = converter.convert(self.item)
                content = result.content
                pages = result.pages
                ocr_used = result.ocr_used

            # Generate full markdown with frontmatter
            if self.item.vault_rel is not None:
                source_rel = Path(self.item.vault_rel).as_posix()
            else:
                try:
                    source_rel = self.item.source_path.relative_to(self.source_dir).as_posix()
                except ValueError:
                    source_rel = self.item.source_path.name
            md = generate_markdown(
                title=make_title(self.item.source_path.stem, self.title_dot_replacement),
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
