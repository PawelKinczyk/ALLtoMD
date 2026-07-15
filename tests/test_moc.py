"""Test app.utils.moc — MOC indexing excludes special directories."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.moc import generate_moc_notes


class TestMocExcludes:
    def test_attachments_excluded(self, tmp_path):
        """_index.md should NOT appear inside _attachments/."""
        vault = tmp_path / "vault"
        att_dir = vault / "_attachments"
        att_dir.mkdir(parents=True)
        (att_dir / "copied.md").write_text("---\ntitle: copied\n---\ncontent")

        generate_moc_notes(vault)

        assert not (att_dir / "_index.md").exists()

    def test_templates_excluded(self, tmp_path):
        """_index.md should NOT appear inside _templates/."""
        vault = tmp_path / "vault"
        tpl_dir = vault / "_templates"
        tpl_dir.mkdir(parents=True)
        (tpl_dir / "note.md").write_text("---\ntitle: tpl\n---\n{{content}}")

        generate_moc_notes(vault)

        assert not (tpl_dir / "_index.md").exists()

    def test_conversion_report_excluded(self, tmp_path):
        """_conversion_report.md should NOT appear in root _index.md."""
        vault = tmp_path / "vault"
        vault.mkdir(parents=True)
        (vault / "_conversion_report.md").write_text("# Raport")
        (vault / "note.md").write_text("---\ntitle: note\n---\nbody")

        generate_moc_notes(vault)

        idx = (vault / "_index.md").read_text()
        assert "note" in idx
        assert "_conversion_report" not in idx

    def test_normal_files_indexed(self, tmp_path):
        """Normal .md files in regular folders get indexed — each folder gets own MOC."""
        vault = tmp_path / "vault"
        (vault / "docs").mkdir(parents=True)
        (vault / "docs" / "readme.md").write_text("---\ntitle: readme\n---\ncontent")
        (vault / "notes.md").write_text("---\ntitle: notes\n---\ncontent")

        generate_moc_notes(vault)

        # Root MOC has notes.md
        root_idx = (vault / "_index.md").read_text()
        assert "notes" in root_idx

        # docs/ has its own MOC with readme.md
        docs_idx = (vault / "docs" / "_index.md").read_text()
        assert "readme" in docs_idx
