"""Test app.utils.markdown_gen — frontmatter generation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.markdown_gen import generate_markdown, make_title


class TestGenerateMarkdown:
    def test_frontmatter_contains_title(self):
        md = generate_markdown(
            title="TestDoc",
            source_rel="docs/test.pdf",
            file_type="pdf_text",
            pages=3,
            ocr_used=False,
            large_format=False,
            attachment_rel=None,
            content="# Hello\n\nWorld",
            tags=["tag1", "tag2"],
            source_mtime="2026-01-01T00:00:00+00:00",
            source_hash="abc123",
        )
        assert 'title: "TestDoc"' in md
        assert 'file_type: pdf_text' in md
        assert "pages: 3" in md
        assert "source_hash" in md
        assert "tag1" in md
        assert "tag2" in md
        assert 'source: "docs/test.pdf"' in md
        assert "# Hello" in md

    def test_ocr_false(self):
        md = generate_markdown(
            title="Doc", source_rel="x.txt", file_type="txt",
            pages=1, ocr_used=False, large_format=False,
            attachment_rel=None, content="Text",
            source_mtime="", source_hash="",
        )
        assert "ocr: false" in md


class TestMakeTitle:
    def test_single_extension_stem_unchanged(self):
        # Path("raport.pdf").stem already strips the real extension —
        # the title must not re-add or duplicate it (issue #6).
        assert make_title("raport") == "raport"

    def test_internal_dots_kept_by_default(self):
        # Disabled by default — existing vaults/behaviour unaffected (issue #7).
        assert make_title("specyfikacja.v1.2.draft") == "specyfikacja.v1.2.draft"

    def test_dot_replacement_when_enabled(self):
        assert make_title("specyfikacja.v1.2.draft", "_") == "specyfikacja_v1_2_draft"

    def test_empty_replacement_disables_feature(self):
        assert make_title("a.b.c", "") == "a.b.c"
