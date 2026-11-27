"""Tests for issue #10 performance work: scan workers, OCR tuning, XML pool."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.xml_workers import (
    MIN_PROCESS_BYTES, XML_FILE_TYPES, convert_in_subprocess, shutdown_pool,
)
from app.models.file_item import FileItem, FileType
from app.core.pipeline import ConversionPipeline
from app.core.scan import MAX_SCAN_WORKERS
from app.utils.ocr_engine import _downscale_for_ocr
from PIL import Image


class TestScanWorkers:
    def test_scan_workers_at_least_four(self):
        assert MAX_SCAN_WORKERS >= 4


class TestProcessPoolDecision:
    def _item(self, file_type, size):
        return FileItem(source_path=Path("x"), file_type=file_type,
                        size_bytes=size)

    def test_xml_types_above_threshold(self):
        for ft in XML_FILE_TYPES:
            item = self._item(ft, MIN_PROCESS_BYTES)
            assert ConversionPipeline._should_use_process_pool(item) is True

    def test_small_file_stays_in_thread(self):
        item = self._item(FileType.DOCX, MIN_PROCESS_BYTES - 1)
        assert ConversionPipeline._should_use_process_pool(item) is False

    def test_pdf_never_uses_process_pool(self):
        item = self._item(FileType.PDF_TEXT, MIN_PROCESS_BYTES * 10)
        assert ConversionPipeline._should_use_process_pool(item) is False


class TestProcessPoolConversion:
    def test_docx_converted_in_subprocess(self, tmp_path):
        """Real round-trip through the process pool (pickling, spawn)."""
        from docx import Document

        src = tmp_path / "big.docx"
        doc = Document()
        # ZIP deflate squashes repeated text, so use unique random strings.
        import random
        rng = random.Random(1234)
        for i in range(5000):
            doc.add_paragraph(
                f"{i}: " + "".join(rng.choice("abcdefghij0123456789")
                                   for _ in range(120))
            )
        doc.save(str(src))
        assert src.stat().st_size >= MIN_PROCESS_BYTES

        item = FileItem(source_path=src, file_type=FileType.DOCX,
                        size_bytes=src.stat().st_size)
        kwargs = dict(ocr_lang="eng", tesseract_cmd=None, dpi=300,
                      ocr_max_side=0, ocr_psm=0)
        try:
            result = convert_in_subprocess(item, kwargs)
        finally:
            shutdown_pool()
        assert "4999: " in result.content


class TestOcrTuning:
    def test_downscales_large_image(self):
        img = Image.new("RGB", (8000, 4000))
        out = _downscale_for_ocr(img, 4000)
        assert max(out.size) == 4000
        assert out.size == (4000, 2000)

    def test_small_image_untouched(self):
        img = Image.new("RGB", (800, 600))
        assert _downscale_for_ocr(img, 4000) is img

    def test_zero_means_no_limit(self):
        img = Image.new("RGB", (8000, 4000))
        assert _downscale_for_ocr(img, 0) is img
