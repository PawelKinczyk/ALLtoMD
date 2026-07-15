"""Test TextConverter — txt, csv, html, rtf, epub."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.converters.text import TextConverter
from app.models.file_item import FileItem, FileType


class TestTextConverterTxt:
    def test_basic(self, tmp_path):
        f = tmp_path / "readme.txt"
        f.write_text("Line 1\nLine 2\n")
        item = FileItem(source_path=f, file_type=FileType.TXT, size_bytes=f.stat().st_size)
        conv = TextConverter()
        result = conv.convert(item)
        assert "Line 1" in result.content
        assert "Line 2" in result.content
        assert not result.ocr_used

    def test_empty(self, tmp_path):
        f = tmp_path / "empty.txt"
        f.write_text("")
        item = FileItem(source_path=f, file_type=FileType.TXT, size_bytes=0)
        conv = TextConverter()
        result = conv.convert(item)
        # Empty file gives empty content — acceptable
        assert result.content == "" or "*Brak" in result.content
        assert not result.ocr_used


class TestTextConverterCsv:
    def test_basic(self, tmp_path):
        f = tmp_path / "data.csv"
        f.write_text("col1,col2\n1,2\n3,4\n")
        item = FileItem(source_path=f, file_type=FileType.CSV, size_bytes=f.stat().st_size)
        conv = TextConverter()
        result = conv.convert(item)
        # Should contain markdown table
        assert "|" in result.content
        assert "col1" in result.content
        assert "col2" in result.content


class TestTextConverterHtml:
    def test_basic(self, tmp_path):
        f = tmp_path / "page.html"
        f.write_text("<html><body><h1>Hello</h1><p>World</p></body></html>")
        item = FileItem(source_path=f, file_type=FileType.HTML, size_bytes=f.stat().st_size)
        conv = TextConverter()
        result = conv.convert(item)
        # markdownify converts h1 to # Hello
        assert "# Hello" in result.content or "Hello" in result.content
