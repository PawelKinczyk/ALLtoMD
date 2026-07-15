"""Testy dla _should_use_llm (N-17) i _escape (N-18)."""

import pytest
from app.utils.markdown_gen import _escape
from app.core.pipeline import ConversionPipeline


class TestShouldUseLLM:
    """N-17: _should_use_llm odrzuca komunikaty błędów OCR."""

    def test_empty(self):
        assert ConversionPipeline._should_use_llm("") is False
        assert ConversionPipeline._should_use_llm("   ") is False

    def test_too_short(self):
        assert ConversionPipeline._should_use_llm("abc") is False
        assert ConversionPipeline._should_use_llm("a" * 29) is False
        assert ConversionPipeline._should_use_llm("a" * 30) is True

    def test_no_text_placeholder(self):
        assert ConversionPipeline._should_use_llm("*Brak treści tekstowej.*") is False

    def test_error_prefix(self):
        assert ConversionPipeline._should_use_llm("[Błąd konwersji: timeout]") is False

    def test_ocr_error_prefix(self):
        """N-17: [OCR błąd: …] też jest odrzucany."""
        assert ConversionPipeline._should_use_llm("[OCR błąd: Tesseract not found]") is False

    def test_normal_content(self):
        assert ConversionPipeline._should_use_llm("To jest normalna treść dokumentu, wystarczająco długa.") is True


class TestEscape:
    """N-18: _escape obsługuje backslashe i cudzysłowy."""

    def test_quotes(self):
        assert _escape('test "quoted"') == 'test \\"quoted\\"'

    def test_backslash(self):
        """Backslash w tytule/metadanych nie psuje YAML."""
        escaped = _escape("C:\\Users\\test")
        assert "\\\\" in escaped
        assert escaped == "C:\\\\Users\\\\test"

    def test_both(self):
        escaped = _escape('path\\to\\"file"')
        assert escaped == 'path\\\\to\\\\\\"file\\"'

    def test_no_special(self):
        assert _escape("plain text") == "plain text"
