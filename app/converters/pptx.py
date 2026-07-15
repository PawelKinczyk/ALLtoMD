"""PPTX converter — slides to Markdown."""

from __future__ import annotations

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class PptxConverter(BaseConverter):
    """Convert .pptx presentations to Markdown."""

    def convert(self, item: FileItem) -> ConvertResult:
        try:
            from pptx import Presentation

            prs = Presentation(str(item.source_path))
            slides_md: list[str] = []
            img_idx = 0

            for slide_num, slide in enumerate(prs.slides, 1):
                slide_lines = [f"## Slajd {slide_num}\n"]
                slide_img_count = 0
                for shape in slide.shapes:
                    if shape.shape_type == 13:  # MSO_SHAPE_TYPE.PICTURE
                        slide_img_count += 1
                        continue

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
                        rows: list[str] = []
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

                # Insert image placeholders for each image found on this slide
                for _ in range(slide_img_count):
                    slide_lines.append(f"[IMG_IDX:{img_idx}]")
                    img_idx += 1

                if len(slide_lines) > 1:
                    slides_md.append("\n".join(slide_lines))

            if not slides_md:
                content = "*Prezentacja bez zawartości tekstowej.*"
            else:
                content = "\n\n---\n\n".join(slides_md)

            return ConvertResult(content=content, ocr_used=False, pages=len(prs.slides))
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji PPTX: {e}]", ocr_used=False, pages=1
            )
