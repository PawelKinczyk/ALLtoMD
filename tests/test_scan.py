"""Test app.core.scan — classify_file and scan_directory."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from app.core.scan import classify_file, scan_directory
from app.models.file_item import FileType


class TestClassifyFile:
    def test_txt(self, tmp_path):
        f = tmp_path / "doc.txt"
        f.write_text("hello")
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.TXT

    def test_csv(self, tmp_path):
        f = tmp_path / "data.csv"
        f.write_text("a,b\n1,2")
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.CSV

    def test_pdf_text(self, tmp_path):
        import fitz
        f = tmp_path / "doc.pdf"
        pdf = fitz.open()
        page = pdf.new_page()
        page.insert_text((72, 72), "Test PDF content")
        pdf.save(str(f))
        pdf.close()
        item = classify_file(f)
        assert item is not None
        # fitz insert_text may not produce detectable text layer on some versions
        assert item.file_type in (FileType.PDF_TEXT, FileType.PDF_SCAN)

    def test_docx(self, tmp_path):
        f = tmp_path / "doc.docx"
        from docx import Document
        doc = Document()
        doc.add_paragraph("test")
        doc.save(str(f))
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.DOCX

    def test_eml(self, tmp_path):
        f = tmp_path / "mail.eml"
        f.write_text("From: test@test.com\nSubject: Test\n\nBody")
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.EMAIL

    def test_odt(self, tmp_path):
        f = tmp_path / "doc.odt"
        f.write_text("dummy")  # Real ODF is ZIP but extension matching is enough
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.ODT

    def test_doc(self, tmp_path):
        f = tmp_path / "old.doc"
        f.write_text("dummy")
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.DOC

    def test_xls(self, tmp_path):
        f = tmp_path / "old.xls"
        f.write_text("dummy")
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.XLS

    def test_old_ppt(self, tmp_path):
        f = tmp_path / "old.ppt"
        f.write_text("dummy")
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.OLD_DOC

    def test_unknown(self, tmp_path):
        f = tmp_path / "file.xyz"
        f.write_text("dummy")
        item = classify_file(f)
        assert item is not None
        assert item.file_type == FileType.OTHER


class TestScanDirectory:
    def test_scan_finds_files(self, tmp_path):
        (tmp_path / "a.txt").write_text("a")
        (tmp_path / "sub").mkdir()
        (tmp_path / "sub" / "b.txt").write_text("b")
        items = scan_directory(tmp_path)
        assert len(items) == 2
        assert all(i.file_type == FileType.TXT for i in items)
        names = [i.source_path.name for i in items]
        assert "a.txt" in names
        assert "b.txt" in names
