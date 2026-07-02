import shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from PyQt6.QtCore import QThread, pyqtSignal

from app.models.file_item import FileItem, FileType, DrawingMode
from app.utils.pdf_utils import (
    extract_text_from_pdf, render_pdf_page, page_count, is_text_garbled
)
from app.utils.image_utils import open_image, crop_title_block, get_image_dpi
from app.workers.ocr_engine import ocr_image
from app.utils.markdown_gen import generate_markdown
from app.utils.metadata import extract_metadata

RENDER_DPI = 300
RENDER_DPI_LARGE = 200
MAX_WORKERS = 4


class ConverterThread(QThread):
    progress = pyqtSignal(int, int, str)   # current, total, message
    log = pyqtSignal(str, str)             # message, level (info/warn/error)
    finished = pyqtSignal()
    cancelled = pyqtSignal()

    def __init__(
        self,
        items: list[FileItem],
        source_dir: Path,
        output_dir: Path,
        ocr_lang: str,
        copy_originals: bool,
        update_mode: str,
        tesseract_cmd: str | None,
        user_tags: list[str] | None = None,
        custom_attrs: dict[str, str] | None = None,
        ai_endpoint: str = "",
        ai_key: str = "",
        ai_model: str = "",
        ai_auto_tags: bool = False,
        ai_auto_summary: bool = False,
    ):
        super().__init__()
        self.items = items
        self.source_dir = source_dir
        self.output_dir = output_dir
        self.ocr_lang = ocr_lang
        self.copy_originals = copy_originals
        self.update_mode = update_mode
        self.tesseract_cmd = tesseract_cmd
        self.user_tags = user_tags or []
        self.custom_attrs = custom_attrs or {}
        self.ai_auto_tags = ai_auto_tags
        self.ai_auto_summary = ai_auto_summary

        # Create LLM client once – it's stateless and thread-safe
        self._llm = None
        if ai_endpoint and (ai_auto_tags or ai_auto_summary):
            from app.utils.llm import LLMClient
            self._llm = LLMClient(
                endpoint=ai_endpoint,
                api_key=ai_key,
                model=ai_model or "gpt-4o",
            )

    def run(self):
        total = len(self.items)
        completed = 0

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {}
            for item in self.items:
                future = executor.submit(self._convert_item, item)
                futures[future] = item

            for future in as_completed(futures):
                if self.isInterruptionRequested():
                    executor.shutdown(wait=False, cancel_futures=True)
                    self.cancelled.emit()
                    return

                item = futures[future]
                completed += 1
                try:
                    future.result()
                    item.converted = True
                except Exception as e:
                    item.error = str(e)
                    self.log.emit(f"BŁĄD {item.source_path.name}: {e}", "error")

                self.progress.emit(completed, total, item.source_path.name)

        self.finished.emit()

    # ------------------------------------------------------------------ #
    #  Path helpers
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

    def _ocr(self, img) -> str:
        return ocr_image(img, self.ocr_lang, self.tesseract_cmd)

    # ------------------------------------------------------------------ #
    #  Enrich & write (metadata + AI → frontmatter)
    # ------------------------------------------------------------------ #

    def _enrich_and_write(self, item: FileItem, content: str, ocr_used: bool, pages: int):
        """Extract metadata, optionally call LLM, then write the .md file."""

        # 1. Extract source metadata
        source_meta = extract_metadata(item.source_path, item.file_type.value)

        # 2. AI tags / summary (fire-and-forget on errors)
        ai_tags: list[str] = []
        summary = ""

        if self._llm and content.strip() and content.strip() != "*Brak treści tekstowej.*":
            if self.ai_auto_tags:
                try:
                    ai_tags = self._llm.generate_tags(content)
                    self.log.emit(f"Tagi AI ({item.source_path.name}): {', '.join(ai_tags)}", "info")
                except Exception as e:
                    self.log.emit(f"Błąd generowania tagów: {e}", "warn")

            if self.ai_auto_summary:
                try:
                    summary = self._llm.generate_summary(content)
                except Exception as e:
                    self.log.emit(f"Błąd generowania podsumowania: {e}", "warn")

        # 3. Merge tags: user tags first, then AI tags (no duplicates)
        all_tags = list(self.user_tags)
        for t in ai_tags:
            if t.lower() not in {x.lower() for x in all_tags}:
                all_tags.append(t)

        # 4. Write
        self._write_md(
            item, content, ocr_used=ocr_used, pages=pages,
            tags=all_tags, metadata=source_meta, custom_attrs=self.custom_attrs,
            summary=summary,
        )

    def _write_md(
        self, item: FileItem, content: str, ocr_used: bool, pages: int,
        tags: list[str] | None = None,
        metadata: dict[str, str] | None = None,
        custom_attrs: dict[str, str] | None = None,
        summary: str = "",
    ):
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
            tags=tags,
            metadata=metadata,
            custom_attrs=custom_attrs,
            summary=summary,
        )
        md_path.write_text(md, encoding="utf-8")
        self.log.emit(f"OK  {item.source_path.name}", "info")

    # ------------------------------------------------------------------ #
    #  Per-item dispatch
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
        elif item.file_type == FileType.PPTX:
            self._convert_pptx(item)

        if self.copy_originals:
            self._copy_original(item)

    def _needs_title_block_crop(self, item: FileItem) -> bool:
        return item.is_large_format and item.drawing_mode == DrawingMode.RIGHT_SIDE

    # ------------------------------------------------------------------ #
    #  PDF
    # ------------------------------------------------------------------ #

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
                    img = render_pdf_page(item.source_path, pi, dpi=RENDER_DPI)
                    text = self._ocr(img)
                    any_ocr = True
                page_sections.append((pi + 1, text))
        else:
            dpi = RENDER_DPI_LARGE if item.is_large_format else RENDER_DPI
            any_ocr = True
            for pi in range(n):
                img = render_pdf_page(item.source_path, pi, dpi=dpi)
                if crop_needed:
                    img = crop_title_block(img, dpi=dpi)
                text = self._ocr(img)
                page_sections.append((pi + 1, text))

        content = self._join_pages(page_sections)
        self._enrich_and_write(item, content, ocr_used=any_ocr, pages=n)

    # ------------------------------------------------------------------ #
    #  Image
    # ------------------------------------------------------------------ #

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
        self._enrich_and_write(item, content, ocr_used=True, pages=1)

    # ------------------------------------------------------------------ #
    #  DOCX
    # ------------------------------------------------------------------ #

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
            self._enrich_and_write(item, content, ocr_used=False, pages=1)
        except Exception as e:
            self._enrich_and_write(item, f"[Błąd konwersji DOCX: {e}]", ocr_used=False, pages=1)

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

    # ------------------------------------------------------------------ #
    #  XLSX
    # ------------------------------------------------------------------ #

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
            self._enrich_and_write(item, content, ocr_used=False, pages=1)
        except Exception as e:
            self._enrich_and_write(item, f"[Błąd konwersji XLSX: {e}]", ocr_used=False, pages=1)

    # ------------------------------------------------------------------ #
    #  PPTX
    # ------------------------------------------------------------------ #

    def _convert_pptx(self, item: FileItem):
        try:
            from pptx import Presentation

            prs = Presentation(str(item.source_path))
            slides_md = []

            for slide_num, slide in enumerate(prs.slides, 1):
                slide_lines = [f"## Slajd {slide_num}\n"]
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            text = para.text.strip()
                            if not text:
                                continue
                            level = para.level or 0
                            prefix = "  " * level + "- "
                            slide_lines.append(f"{prefix}{text}")

                    if shape.has_table:
                        table = shape.table
                        slide_lines.append("")
                        rows = []
                        for ri, row in enumerate(table.rows):
                            cells = [
                                row.cells[ci].text.strip().replace("|", "\\|").replace("\n", " ")
                                for ci in range(len(row.cells))
                            ]
                            rows.append("| " + " | ".join(cells) + " |")
                            if ri == 0:
                                rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
                        slide_lines.append("\n".join(rows))
                        slide_lines.append("")

                if len(slide_lines) > 1:
                    slides_md.append("\n".join(slide_lines))

            if not slides_md:
                content = "*Prezentacja bez zawartości tekstowej.*"
            else:
                content = "\n\n---\n\n".join(slides_md)

            self._enrich_and_write(item, content, ocr_used=False, pages=len(prs.slides))
        except Exception as e:
            self._enrich_and_write(item, f"[Błąd konwersji PPTX: {e}]", ocr_used=False, pages=1)

    # ------------------------------------------------------------------ #
    #  Helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _join_pages(page_sections: list[tuple[int, str]]) -> str:
        parts = []
        for page_num, text in page_sections:
            header = f"## Strona {page_num}"
            parts.append(f"{header}\n\n{text.strip()}")
        return "\n\n---\n\n".join(parts)
