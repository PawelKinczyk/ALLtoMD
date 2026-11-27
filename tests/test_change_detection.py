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


class TestSizeShortCircuit:
    """Issue #10: size mismatch is conclusive — no full-file hash."""

    def _write_md(self, tmp_path, source, size=None):
        source_hash = file_sha256(source)
        source_mtime = datetime.fromtimestamp(
            source.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        md = tmp_path / "file.md"
        md.write_text(generate_markdown(
            title="file", source_rel="file.txt", file_type="txt", pages=1,
            ocr_used=False, large_format=False, attachment_rel=None,
            content="x", source_mtime=source_mtime, source_hash=source_hash,
            source_size=source.stat().st_size if size is None else size,
        ))
        return md

    def test_size_change_detected_without_hash(self, tmp_path, monkeypatch):
        import app.utils.change_detection as cd
        source = tmp_path / "file.txt"
        source.write_text("hello")
        md = self._write_md(tmp_path, source)

        def _boom(path):
            raise AssertionError("hash must not run when size differs")

        monkeypatch.setattr(cd, "file_sha256", _boom)

        import time
        time.sleep(1.1)
        source.write_text("hello world")  # size changed, mtime changed
        assert cd.has_file_changed(source, md) is True

    def test_same_size_same_mtime_no_hash(self, tmp_path, monkeypatch):
        import app.utils.change_detection as cd
        source = tmp_path / "file.txt"
        source.write_text("hello")
        md = self._write_md(tmp_path, source)

        def _boom(path):
            raise AssertionError("hash must not run when mtime matches")

        monkeypatch.setattr(cd, "file_sha256", _boom)
        assert cd.has_file_changed(source, md) is False


class TestHashCache:
    def test_second_call_uses_cache(self, tmp_path, monkeypatch):
        from app.utils import hash_utils
        hash_utils.clear_hash_cache()
        source = tmp_path / "big.bin"
        source.write_bytes(b"x" * 100_000)

        first = hash_utils.file_sha256(source)

        real_open = open
        calls = {"n": 0}

        def counting_open(*a, **kw):
            calls["n"] += 1
            return real_open(*a, **kw)

        monkeypatch.setattr("builtins.open", counting_open)
        second = hash_utils.file_sha256(source)
        assert first == second
        assert calls["n"] == 0

    def test_cache_invalidated_on_change(self, tmp_path):
        from app.utils import hash_utils
        hash_utils.clear_hash_cache()
        source = tmp_path / "f.bin"
        source.write_bytes(b"aaa")
        h1 = hash_utils.file_sha256(source)
        source.write_bytes(b"bbbb")
        h2 = hash_utils.file_sha256(source)
        assert h1 != h2
        hash_utils.clear_hash_cache()
