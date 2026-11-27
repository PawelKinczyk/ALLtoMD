"""E2E test — ConversionPipeline on a temp directory with real files."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.pipeline import ConversionPipeline
from app.core.scan import scan_directory


class TestPipelineE2E:
    def test_two_txt_files(self, tmp_path):
        source = tmp_path / "source"
        source.mkdir()
        output = tmp_path / "vault"

        (source / "a.txt").write_text("Content A")
        (source / "b.txt").write_text("Content B")

        items = scan_directory(source)
        assert len(items) == 2

        pipeline = ConversionPipeline(
            items=items,
            source_dir=source,
            output_dir=output,
            ocr_lang="pol+eng",
            copy_originals=False,
            update_mode="overwrite",
            tesseract_cmd=None,
            generate_moc=True,
        )

        result = pipeline.execute()
        assert result["ok"] == 2
        assert result["skipped"] == 0
        assert len(result["errors"]) == 0

        # Verify files exist
        assert (output / "a.md").exists()
        assert (output / "b.md").exists()
        # MOC
        assert (output / "_index.md").exists()

        # Verify content
        a_content = (output / "a.md").read_text()
        assert "Content A" in a_content
        assert 'title: "a"' in a_content
        assert "source_hash" in a_content

        # Verify report
        report = (output / "_conversion_report.md").read_text()
        assert "Skonwertowane" in report
        assert "| 2 |" in report

    def test_multi_dot_filename_title(self, tmp_path):
        """Issues #6 / #7: extension stripped from title; internal dots kept
        unless title_dot_replacement is explicitly enabled."""
        source = tmp_path / "source"
        source.mkdir()
        output = tmp_path / "vault"

        (source / "raport.txt").write_text("Content")
        (source / "specyfikacja.v1.2.draft.txt").write_text("Content")

        items = scan_directory(source)

        pipeline = ConversionPipeline(
            items=items, source_dir=source, output_dir=output,
            ocr_lang="pol+eng", copy_originals=False, update_mode="overwrite",
            tesseract_cmd=None,
        )
        pipeline.execute()

        assert 'title: "raport"' in (output / "raport.md").read_text()
        assert 'title: "specyfikacja.v1.2.draft"' in (
            output / "specyfikacja.v1.2.draft.md"
        ).read_text()

        output2 = tmp_path / "vault2"
        items2 = scan_directory(source)
        pipeline2 = ConversionPipeline(
            items=items2, source_dir=source, output_dir=output2,
            ocr_lang="pol+eng", copy_originals=False, update_mode="overwrite",
            tesseract_cmd=None, title_dot_replacement="_",
        )
        pipeline2.execute()

        assert 'title: "specyfikacja_v1_2_draft"' in (
            output2 / "specyfikacja.v1.2.draft.md"
        ).read_text()

    def test_changed_only_skips_unchanged(self, tmp_path):
        source = tmp_path / "source"
        source.mkdir()
        output = tmp_path / "vault"

        (source / "file.txt").write_text("original")

        items1 = scan_directory(source)

        pipeline1 = ConversionPipeline(
            items=items1, source_dir=source, output_dir=output,
            ocr_lang="pol+eng", copy_originals=False, update_mode="overwrite",
            tesseract_cmd=None,
        )
        result1 = pipeline1.execute()
        assert result1["ok"] == 1
        assert (output / "file.md").exists()

        # Second pass with changed_only — N-05 fixed: should skip, not re-convert
        items2 = scan_directory(source)
        pipeline2 = ConversionPipeline(
            items=items2, source_dir=source, output_dir=output,
            ocr_lang="pol+eng", copy_originals=False, update_mode="changed_only",
            tesseract_cmd=None,
        )
        result2 = pipeline2.execute()
        assert result2["ok"] == 0  # skipped — not re-converted
        assert result2["skipped"] == 1
        assert (output / "file.md").exists()

    def test_extract_images_disabled(self, tmp_path):
        source = tmp_path / "source"
        source.mkdir()
        output = tmp_path / "vault"

        from docx import Document
        from PIL import Image

        img_path = tmp_path / "pic.png"
        Image.new("RGB", (10, 10), color="red").save(img_path)

        doc = Document()
        doc.add_paragraph("Before image")
        doc.add_picture(str(img_path))
        doc.add_paragraph("After image")
        doc.save(str(source / "with_image.docx"))

        items = scan_directory(source)
        pipeline = ConversionPipeline(
            items=items, source_dir=source, output_dir=output,
            ocr_lang="pol+eng", copy_originals=False, update_mode="overwrite",
            tesseract_cmd=None, extract_images=False,
        )
        result = pipeline.execute()
        assert result["ok"] == 1

        content = (output / "with_image.md").read_text()
        assert "IMG_IDX" not in content
        assert "![[" not in content
        assert not (output / "_attachments").exists()

    def test_images_not_inline_section_at_end(self, tmp_path):
        """embed_images_inline=False: images still extracted, but all collected
        in a trailing "Osadzone obrazy" section instead of inline."""
        source = tmp_path / "source"
        source.mkdir()
        output = tmp_path / "vault"

        from docx import Document
        from PIL import Image

        img_path = tmp_path / "pic.png"
        Image.new("RGB", (10, 10), color="blue").save(img_path)

        doc = Document()
        doc.add_paragraph("Before image")
        doc.add_picture(str(img_path))
        doc.add_paragraph("After image")
        doc.save(str(source / "with_image.docx"))

        items = scan_directory(source)
        pipeline = ConversionPipeline(
            items=items, source_dir=source, output_dir=output,
            ocr_lang="pol+eng", copy_originals=False, update_mode="overwrite",
            tesseract_cmd=None, extract_images=True, embed_images_inline=False,
        )
        result = pipeline.execute()
        assert result["ok"] == 1

        content = (output / "with_image.md").read_text()
        assert "IMG_IDX" not in content
        assert "## Osadzone obrazy" in content
        # Image exists on disk
        assert (output / "_attachments").exists()
        # Section appears after the body text
        assert content.index("After image") < content.index("## Osadzone obrazy")
