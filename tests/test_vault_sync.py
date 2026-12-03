"""Vault tracking: sync (new/changed/removed), inbox, external files, manual-update protection."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from app.core import vault  # noqa: E402
from app.core.pipeline import ConversionPipeline  # noqa: E402
from app.core.scan import scan_directory  # noqa: E402


def _run(items, src, out, **kw):
    return ConversionPipeline(
        items=items, source_dir=src, output_dir=out, ocr_lang="eng",
        copy_originals=kw.pop("copy_originals", True), update_mode=kw.pop("update_mode", "changed_only"),
        tesseract_cmd=None, **kw,
    ).execute()


def _setup(tmp_path):
    src, out = tmp_path / "src", tmp_path / "vault"
    (src / "k").mkdir(parents=True)
    (src / "k" / "a.txt").write_text("Alpha one", encoding="utf-8")
    (src / "k" / "b.txt").write_text("Bravo one", encoding="utf-8")
    (src / "c.txt").write_text("Charlie one", encoding="utf-8")
    _run(scan_directory(src), src, out)
    return src, out


def test_manifest_records_notes_and_attachments(tmp_path):
    _, out = _setup(tmp_path)
    m = vault.Manifest.load(out)
    assert set(m.notes) == {"k/a.md", "k/b.md", "c.md"}
    assert m.get("k/a.md")["origin"] == "batch"
    assert m.get("k/a.md")["attachments"] == ["_attachments/k/a.txt"]


def test_sync_status_and_orphans(tmp_path):
    src, out = _setup(tmp_path)
    (src / "k" / "a.txt").write_text("Alpha TWO — longer", encoding="utf-8")
    (src / "k" / "b.txt").unlink()
    (src / "k" / "new.txt").write_text("New", encoding="utf-8")
    items = scan_directory(src)
    counts = vault.annotate_sync_status(items, src, out)
    assert counts == {"changed": 1, "new": 1, "unchanged": 1}
    orphans = vault.find_orphans(out, src)
    assert [o.note_rel for o in orphans] == ["k/b.md"]

    done = vault.prune(out, orphans)
    assert not (out / "k" / "b.md").exists()
    assert not (out / "_attachments" / "k" / "b.txt").exists()
    trash = out / done[0]["to"]
    assert (trash / "k" / "b.md").exists() and (trash / "_attachments" / "k" / "b.txt").exists()
    assert vault.Manifest.load(out).get("k/b.md") is None


def test_orphans_never_include_hand_written_or_other_folders(tmp_path):
    src, out = _setup(tmp_path)
    (out / "moja-notatka.md").write_text("# hand written", encoding="utf-8")
    other = tmp_path / "other"
    other.mkdir()
    (other / "x.txt").write_text("other folder", encoding="utf-8")
    _run(scan_directory(other), other, out)
    (other / "x.txt").unlink()
    assert vault.find_orphans(out, src) == []          # other folder's orphan not in scope
    assert [o.note_rel for o in vault.find_orphans(out, other)] == ["x.md"]


def test_changed_source_refreshes_copied_original(tmp_path):
    src, out = _setup(tmp_path)
    (src / "c.txt").write_text("Charlie TWO, different size", encoding="utf-8")
    _run(scan_directory(src), src, out)
    assert (out / "_attachments" / "c.txt").read_text(encoding="utf-8").startswith("Charlie TWO")


def test_inbox_converts_in_place_and_moves_original(tmp_path):
    _, out = _setup(tmp_path)
    raw = out / "k" / "dropped.rtf"
    raw.write_text(r"{\rtf1\ansi Dropped document text}", encoding="utf-8")
    (out / "k" / "screenshot.png").write_bytes(b"not converted")  # images stay alone
    items = vault.inbox_items(out)
    assert [i.source_path.name for i in items] == ["dropped.rtf"]
    r = _run(items, out, out)
    assert r["files"][0]["status"] == "converted"
    assert not raw.exists()
    assert (out / "_attachments" / "k" / "dropped.rtf").exists()
    md = (out / "k" / "dropped.md").read_text(encoding="utf-8")
    assert "Dropped document text" in md and "_attachments/k/dropped.rtf" in md
    assert vault.Manifest.load(out).get("k/dropped.md")["origin"] == "inbox"


def test_external_replace_is_kept_by_later_sync(tmp_path):
    src, out = _setup(tmp_path)
    dl = tmp_path / "dl"
    dl.mkdir()
    (dl / "c_v2.txt").write_text("Charlie from the client, v2", encoding="utf-8")
    items = vault.external_items([dl / "c_v2.txt"], out, replace_note=Path("c.md"))
    _run(items, dl, out)
    assert "v2" in (out / "c.md").read_text(encoding="utf-8")

    # A folder sync must not revert it to the older c.txt still in the source.
    items = scan_directory(src)
    vault.annotate_sync_status(items, src, out)
    assert {i.source_path.name: i.sync_status for i in items}["c.txt"] == "manual"
    r = _run(items, src, out)
    assert {Path(f["source"]).name: f["status"] for f in r["files"]}["c.txt"] == "kept_manual"
    assert "v2" in (out / "c.md").read_text(encoding="utf-8")

    _run(scan_directory(src), src, out, override_manual=True)
    assert "Charlie one" in (out / "c.md").read_text(encoding="utf-8")


def test_external_into_folder(tmp_path):
    _, out = _setup(tmp_path)
    f = tmp_path / "regulamin.txt"
    f.write_text("Regulamin", encoding="utf-8")
    _run(vault.external_items([f], out, into=Path("klient/dok")), tmp_path, out)
    assert (out / "klient" / "dok" / "regulamin.md").exists()
    assert vault.Manifest.load(out).get("klient/dok/regulamin.md")["origin"] == "external"


def test_moc_ignores_trash(tmp_path):
    src, out = _setup(tmp_path)
    (src / "k" / "b.txt").unlink()
    vault.prune(out, vault.find_orphans(out, src))
    _run(scan_directory(src), src, out, generate_moc=True)
    index = (out / "k" / "_index.md").read_text(encoding="utf-8")
    assert "[[a]]" in index and "[[b]]" not in index
    assert not list((out / ".trash").rglob("_index.md"))


def test_cli_sync_and_status(tmp_path):
    src, out = _setup(tmp_path)
    (src / "k" / "b.txt").unlink()
    (out / "k" / "dropped.rtf").write_text(r"{\rtf1\ansi Dropped}", encoding="utf-8")

    def cli(*args):
        return subprocess.run([sys.executable, str(ROOT / "cli.py"), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "ALLTOMD_LOG_DIR": str(tmp_path)})

    r = cli(src, "-o", out, "--status", "--json")
    assert r.returncode == 0, r.stderr
    st = json.loads(r.stdout)
    assert [o["note"] for o in st["to_remove"]] == ["k/b.md"]
    assert {f["sync_status"] for f in st["files"]} == {"unchanged", "new"}  # dropped.rtf is new
    assert (out / "k" / "b.md").exists()  # --status wrote nothing

    r = cli(src, "-o", out, "--sync", "--inbox", "--json")
    assert r.returncode == 0, r.stderr
    rep = json.loads(r.stdout)
    assert rep["counts"]["removed"] == 1
    assert not (out / "k" / "b.md").exists() and (out / "k" / "dropped.md").exists()

    r = cli(tmp_path / "missing.txt", "-o", out, "--into", "x", "--prune")
    assert r.returncode == 1
