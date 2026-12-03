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


class TestTextConverterRtf:
    """Issue #9: RTF conversion must preserve non-ASCII text.

    The original implementation read RTF as UTF-8, which turned every
    Polish diacritic in a legacy ANSI RTF into U+FFFD.
    """

    BODY = "Zażółć gęślą jaźń. Ćwiczenie śledź źdźbło."
    BS = "\\"

    def _convert(self, tmp_path, name, raw):
        f = tmp_path / f"{name}.rtf"
        f.write_bytes(raw)
        item = FileItem(source_path=f, file_type=FileType.RTF,
                        size_bytes=len(raw))
        return TextConverter().convert(item)

    def test_ansi_cp1250_preserved(self, tmp_path):
        raw = (r"{\rtf1\ansi\ansicpg1250\deff0\f0\fs24 "
               + self.BODY + r"\par}").encode("cp1250")
        result = self._convert(tmp_path, "polski", raw)
        assert self.BODY in result.content
        assert "�" not in result.content
        assert not result.ocr_used

    def test_word_unicode_escapes(self, tmp_path):
        esc = "".join(
            (self.BS + "u%d?" % ord(c)) if ord(c) > 127 else c
            for c in self.BODY
        )
        raw = ("{" + self.BS + "rtf1" + self.BS + "ansi"
               + self.BS + "ansicpg65001" + self.BS + "deff0" + self.BS
               + "f0" + self.BS + "fs24 " + esc + self.BS + "par}").encode("ascii")
        result = self._convert(tmp_path, "word", raw)
        assert self.BODY in result.content

    def test_utf8_body_without_codepage(self, tmp_path):
        raw = (r"{\rtf1\ansi\deff0\f0\fs24 "
               + self.BODY + r"\par}").encode("utf-8")
        result = self._convert(tmp_path, "utf8", raw)
        assert self.BODY in result.content

    def test_hex_escapes_cp1250(self, tmp_path):
        parts = []
        for ch in self.BODY:
            if ord(ch) > 127:
                parts.append("".join(self.BS + "'" + format(b, "02x")
                                     for b in ch.encode("cp1250")))
            else:
                parts.append(ch)
        raw = (r"{\rtf1\ansi\ansicpg1250\deff0\f0\fs24 "
               + "".join(parts) + r"\par}").encode("ascii")
        result = self._convert(tmp_path, "hex", raw)
        assert self.BODY in result.content

    def test_plain_ascii(self, tmp_path):
        raw = r"{\rtf1\ansi\deff0\f0\fs24 Hello world.\par}".encode("ascii")
        result = self._convert(tmp_path, "ascii", raw)
        assert "Hello world." in result.content

    def test_empty_rtf(self, tmp_path):
        raw = r"{\rtf1\ansi\deff0}".encode("ascii")
        result = self._convert(tmp_path, "empty", raw)
        assert "Pusty" in result.content or result.content.strip() == ""
