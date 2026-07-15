"""XLSX converter — sheets to Markdown tables."""

from __future__ import annotations

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class XlsxConverter(BaseConverter):
    """Convert .xlsx spreadsheets to Markdown tables."""

    def __init__(self, max_sheets: int = 0, **kwargs):
        """
        Args:
            max_sheets: Maximum sheets to convert (0 = unlimited). Used by preview.
        """
        super().__init__(**kwargs)
        self.max_sheets = max_sheets

    def convert(self, item: FileItem) -> ConvertResult:
        try:
            import openpyxl
            wb = openpyxl.load_workbook(str(item.source_path), read_only=True, data_only=True)
            sheets = wb.worksheets
            if self.max_sheets > 0:
                sheets = sheets[:self.max_sheets]

            sections: list[str] = []
            for sheet in sheets:
                rows = list(sheet.iter_rows(values_only=True))
                if not rows:
                    continue
                md_rows: list[str] = []
                for i, row in enumerate(rows):
                    cells = [str(c) if c is not None else "" for c in row]
                    md_rows.append("| " + " | ".join(cells) + " |")
                    if i == 0:
                        md_rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
                sections.append(f"## {sheet.title}\n\n" + "\n".join(md_rows))

            content = "\n\n".join(sections)
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji XLSX: {e}]", ocr_used=False, pages=1
            )
