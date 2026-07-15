"""Test app.utils.change_detection — mtime + hash comparison."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.change_detection import has_file_changed
from app.utils.hash_utils import file_sha256
from app.utils.markdown_gen import generate_markdown
from datetime import datetime, timezone


class TestHasFileChanged:
    def test_md_does_not_exist(self, tmp_path):
        source = tmp_path / "file.txt"
        source.write_text("hello")
        md = tmp_path / "file.md"
        assert has_file_changed(source, md) is True

    def test_identical_file(self, tmp_path):
        source = tmp_path / "file.txt"
        source.write_text("hello")
        md = tmp_path / "file.md"
        source_hash = file_sha256(source)
        source_mtime = datetime.fromtimestamp(
            source.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        frontmatter = generate_markdown(
            title="file",
            source_rel="file.txt",
            file_type="txt",
            pages=1,
            ocr_used=False,
            large_format=False,
            attachment_rel=None,
            content="hello",
            source_mtime=source_mtime,
            source_hash=source_hash,
        )
        md.write_text(frontmatter)
        assert has_file_changed(source, md) is False

    def test_content_changed(self, tmp_path):
        source = tmp_path / "file.txt"
        source.write_text("version 1")
        md = tmp_path / "file.md"
        source_hash = file_sha256(source)
        source_mtime = datetime.fromtimestamp(
            source.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        frontmatter = generate_markdown(
            title="file",
            source_rel="file.txt",
            file_type="txt",
            pages=1,
            ocr_used=False,
            large_format=False,
            attachment_rel=None,
            content="version 1",
            source_mtime=source_mtime,
            source_hash=source_hash,
        )
        md.write_text(frontmatter)

        # Small delay to ensure mtime differs
        import time
        time.sleep(1.1)

        # Modify source
        source.write_text("version 2")

        assert has_file_changed(source, md) is True

    def test_no_frontmatter(self, tmp_path):
        source = tmp_path / "file.txt"
        source.write_text("hello")
        md = tmp_path / "file.md"
        md.write_text("no frontmatter here\njust text")
        assert has_file_changed(source, md) is True
