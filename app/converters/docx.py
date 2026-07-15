"""DOCX converter — paragraphs, headings, tables to Markdown."""

from __future__ import annotations

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult

WPML = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


class DocxConverter(BaseConverter):
    """Convert .docx files to Markdown."""

    def convert(self, item: FileItem) -> ConvertResult:
        try:
            from docx import Document
            from docx.oxml.table import CT_Tbl
            from docx.oxml.text.paragraph import CT_P
            from docx.table import Table
            from docx.text.paragraph import Paragraph

            doc = Document(str(item.source_path))
            lines: list[str] = []
            page_num = 1
            img_idx = 0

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

                    # Check if this paragraph contains an inline drawing (image)
                    has_drawing = any(
                        el.tag == f'{{{WPML}}}drawing' for el in child.iter()
                    )
                    if has_drawing:
                        placeholder = f"[IMG_IDX:{img_idx}]"
                        img_idx += 1
                        if md_line:
                            md_line = f"{md_line}\n\n{placeholder}"
                        else:
                            md_line = placeholder

                    if md_line:
                        lines.append(md_line)
                elif isinstance(child, CT_Tbl):
                    table = Table(child, doc)
                    lines.append(self._table_to_md(table))

            content = "\n\n".join(l for l in lines if l)
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji DOCX: {e}]", ocr_used=False, pages=1
            )

    # ------------------------------------------------------------------ #
    #  DOCX-specific helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _para_to_md(para) -> str:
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

    @staticmethod
    def _table_to_md(table) -> str:
        rows: list[str] = []
        for i, row in enumerate(table.rows):
            cells = [c.text.strip().replace("|", "\\|").replace("\n", " ") for c in row.cells]
            rows.append("| " + " | ".join(cells) + " |")
            if i == 0:
                rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
        return "\n".join(rows)
