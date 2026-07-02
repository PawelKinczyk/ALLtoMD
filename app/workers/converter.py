import shutil
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from app.models.file_item import FileItem, FileType, DrawingMode
from app.utils.pdf_utils import (
    extract_text_from_pdf, render_pdf_page, page_count, is_text_garbled
)
from app.utils.image_utils import open_image, crop_title_block, get_image_dpi
from app.workers.ocr_engine import ocr_image
from app.utils.markdown_gen import generate_markdown

RENDER_DPI = 300
RENDER_DPI_LARGE = 200


class ConverterThread(QThread):
    progress = pyqtSignal(int, int, str)   # current, total, message
    log = pyqtSignal(str, str)             # message, level (info/warn/error)
    finished = pyqtSignal()

    def __init__(
        self,
        items: list[FileItem],
        source_dir: Path,
        output_dir: Path,
        ocr_lang: str,
        copy_originals: bool,
        update_mode: str,          # "overwrite" | "skip"
        tesseract_cmd: str | None,
    ):
        super().__init__()
        self.items = items
        self.source_dir = source_dir
        self.output_dir = output_dir
        self.ocr_lang = ocr_lang
        self.copy_originals = copy_originals
        self.update_mode = update_mode
        self.tesseract_cmd = tesseract_cmd

    def run(self):
        total = len(self.items)
        for i, item in enumerate(self.items):
            self.progress.emit(i + 1, total, item.source_path.name)
            try:
                self._convert_item(item)
                item.converted = True
            except Exception as e:
                item.error = str(e)
                self.log.emit(f"BŁĄD {item.source_path.name}: {e}", "error")
        self.finished.emit()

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

    def _copy_original(self, item: FileItem):
        dest = self._attachment_path(item)
        if dest is None:
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.copy2(item.source_path, dest)

    def _write_md(self, item: FileItem, content: str, ocr_used: bool, pages: int):
        md_path = self._md_path(item)
        if self.update_mode == "skip" and md_path.exists():
            self.log.emit(f"POMINIĘTO {item.source_path.name}", "warn")
            return
        md_path.parent.mkdir(parents=True, exist_ok=True)
        title = item.source_path.stem
        source_rel = self._rel(item.source_path).as_posix()
        att_rel = self._attachment_rel_str(item)
        md = generate_markdown(
            title=title,
            source_rel=source_rel,
            file_type=item.file_type.value,
            pages=pages,
            ocr_used=ocr_used,
            large_format=item.is_large_format,
            attachment_rel=att_rel,
            content=content,
        )
        md_path.write_text(md, encoding="utf-8")
        self.log.emit(f"OK  {item.source_path.name}", "info")

    def _ocr(self, img) -> str:
        return ocr_image(img, self.ocr_lang, self.tesseract_cmd)

    # ------------------------------------------------------------------ #

    def _convert_item(self, item: FileItem):
        if item.file_type == FileType.OTHER:
            if self.copy_originals:
                self._copy_original(item)
            return

        if item.file_type in (FileType.PDF_TEXT, FileType.PDF_SCAN):
            self._convert_pdf(item)
        elif item.file_type == FileType.IMAGE:
            self._convert_image(item)
        elif item.file_type == FileType.DOCX:
            self._convert_docx(item)
        elif item.file_type == FileType.XLSX:
            self._convert_xlsx(item)

        if self.copy_originals:
            self._copy_original(item)

    def _needs_title_block_crop(self, item: FileItem) -> bool:
        return item.is_large_format and item.drawing_mode == DrawingMode.RIGHT_SIDE

    def _convert_pdf(self, item: FileItem):
        if item.drawing_mode == DrawingMode.SKIP:
            if self.copy_originals:
                self._copy_original(item)
            return

        n = page_count(item.source_path)
        crop_needed = self._needs_title_block_crop(item)
        page_sections = []
        any_ocr = False

        if item.file_type == FileType.PDF_TEXT and not crop_needed:
            pages_text = extract_text_from_pdf(item.source_path)
            for pi, text in enumerate(pages_text):
                if is_text_garbled(text):
                    # Fallback to OCR for this page
                    img = render_pdf_page(item.source_path, pi, dpi=RENDER_DPI)
                    text = self._ocr(img)
                    any_ocr = True
                page_sections.append((pi + 1, text))
        else:
            # Scan PDF or crop mode: render all pages
            dpi = RENDER_DPI_LARGE if item.is_large_format else RENDER_DPI
            any_ocr = True
            for pi in range(n):
                img = render_pdf_page(item.source_path, pi, dpi=dpi)
                if crop_needed:
                    img = crop_title_block(img, dpi=dpi)
                text = self._ocr(img)
                page_sections.append((pi + 1, text))

        content = self._join_pages(page_sections)
        self._write_md(item, content, ocr_used=any_ocr, pages=n)

    def _convert_image(self, item: FileItem):
        if item.drawing_mode == DrawingMode.SKIP:
            if self.copy_originals:
                self._copy_original(item)
            return
        img = open_image(item.source_path)
        if self._needs_title_block_crop(item):
            dpi = get_image_dpi(img, default=200)
            img = crop_title_block(img, dpi=dpi)
        content = self._ocr(img)
        self._write_md(item, content, ocr_used=True, pages=1)

    def _convert_docx(self, item: FileItem):
        try:
            from docx import Document
            from docx.oxml.table import CT_Tbl
            from docx.oxml.text.paragraph import CT_P
            from docx.table import Table
            from docx.text.paragraph import Paragraph

            doc = Document(str(item.source_path))
            lines = []
            page_num = 1

            for child in doc.element.body:
                if isinstance(child, CT_P):
                    para = Paragraph(child, doc)
                    # Detect explicit page breaks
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
                    lines.append(self._docx_table_to_md(table))

            content = "\n\n".join(l for l in lines if l)
            self._write_md(item, content, ocr_used=False, pages=1)
        except Exception as e:
            self._write_md(item, f"[Błąd konwersji DOCX: {e}]", ocr_used=False, pages=1)

    def _para_to_md(self, para) -> str:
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

    def _docx_table_to_md(self, table) -> str:
        rows = []
        for i, row in enumerate(table.rows):
            cells = [c.text.strip().replace("|", "\\|").replace("\n", " ") for c in row.cells]
            rows.append("| " + " | ".join(cells) + " |")
            if i == 0:
                rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
        return "\n".join(rows)

    def _convert_xlsx(self, item: FileItem):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(str(item.source_path), read_only=True, data_only=True)
            sections = []
            for sheet in wb.worksheets:
                rows = list(sheet.iter_rows(values_only=True))
                if not rows:
                    continue
                md_rows = []
                for i, row in enumerate(rows):
                    cells = [str(c) if c is not None else "" for c in row]
                    md_rows.append("| " + " | ".join(cells) + " |")
                    if i == 0:
                        md_rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
                sections.append(f"## {sheet.title}\n\n" + "\n".join(md_rows))
            content = "\n\n".join(sections)
            self._write_md(item, content, ocr_used=False, pages=1)
        except Exception as e:
            self._write_md(item, f"[Błąd konwersji XLSX: {e}]", ocr_used=False, pages=1)

    @staticmethod
    def _join_pages(page_sections: list[tuple[int, str]]) -> str:
        parts = []
        for page_num, text in page_sections:
            header = f"## Strona {page_num}"
            parts.append(f"{header}\n\n{text.strip()}")
        return "\n\n---\n\n".join(parts)
