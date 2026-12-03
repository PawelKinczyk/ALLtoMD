"""Vault tracking & synchronisation — pure Python (zero PyQt6).

AllTOMd keeps a small register of the notes it wrote in
``<vault>/.alltomd/manifest.json``: for every note, its source file, where that
source came from (``origin``), the source hash and the attachments generated
for it (copied original, extracted images). The register makes three things
safe that frontmatter alone cannot:

* **sync / prune** — notes whose source file disappeared are found exactly and
  moved to the vault's ``.trash/`` together with their attachments, without
  ever touching notes the user wrote by hand;
* **manual updates win** — a note refreshed from a file added from outside the
  source folder, or dropped raw into the vault ("inbox"), is not overwritten
  by the older copy still sitting in the source folder;
* **inbox** — raw documents (PDF, DOCX, …) placed directly in the vault are
  detected so they can be converted in place.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from app.models.file_item import FileItem, FileType
from app.utils.change_detection import has_file_changed

MANIFEST_DIR = ".alltomd"
MANIFEST_NAME = "manifest.json"
TRASH_DIR = ".trash"          # Obsidian's own vault trash folder
ATTACHMENTS_DIR = "_attachments"

# Origins whose note must not be overwritten by a different source file in a
# normal folder sync — the user updated it deliberately.
MANUAL_ORIGINS = ("external", "inbox")

# Raw documents that the inbox looks for inside a vault. Images, .md, .txt,
# .csv and .html are left alone: in an Obsidian vault those are usually
# intentional (pasted screenshots, notes, embeds).
INBOX_EXTS = {
    ".pdf", ".docx", ".xlsx", ".pptx", ".doc", ".xls", ".ppt",
    ".odt", ".ods", ".odp", ".eml", ".msg", ".epub", ".rtf",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _posix(p: Path) -> str:
    return p.as_posix()


# ---------------------------------------------------------------------- #
#  Paths
# ---------------------------------------------------------------------- #

def item_rel(item: FileItem, base_dir: Path) -> Path:
    """Vault-relative path of *item* with its source file name (see FileItem.vault_rel)."""
    if item.vault_rel is not None:
        return Path(item.vault_rel)
    return item.source_path.relative_to(base_dir)


def note_rel_for(item: FileItem, base_dir: Path) -> Path:
    return item_rel(item, base_dir).with_suffix(".md")


# ---------------------------------------------------------------------- #
#  Manifest
# ---------------------------------------------------------------------- #

class Manifest:
    """``<vault>/.alltomd/manifest.json`` — note path → provenance record."""

    VERSION = 1

    def __init__(self, vault: Path, notes: dict[str, dict] | None = None):
        self.vault = vault
        self.notes: dict[str, dict] = notes or {}

    @property
    def path(self) -> Path:
        return self.vault / MANIFEST_DIR / MANIFEST_NAME

    @classmethod
    def load(cls, vault: Path) -> "Manifest":
        m = cls(vault)
        try:
            data = json.loads(m.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("notes"), dict):
                m.notes = data["notes"]
        except (OSError, ValueError):
            pass
        return m

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"version": self.VERSION, "notes": self.notes},
                       ensure_ascii=False, indent=1, sort_keys=True),
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def get(self, note_rel: Path | str) -> dict | None:
        return self.notes.get(_posix(Path(note_rel)))

    def record(self, note_rel: Path | str, *, source: Path, origin: str,
               root: Path | None, source_hash: str = "",
               attachments: list[str] | None = None) -> None:
        self.notes[_posix(Path(note_rel))] = {
            "source": str(source),
            "origin": origin,
            "root": str(root) if root else None,
            "source_hash": source_hash,
            "attachments": sorted(set(attachments or [])),
            "converted": _now(),
        }

    def remove(self, note_rel: Path | str) -> None:
        self.notes.pop(_posix(Path(note_rel)), None)


# ---------------------------------------------------------------------- #
#  Sync plan
# ---------------------------------------------------------------------- #

@dataclass
class OrphanNote:
    """A tracked note whose source file no longer exists."""

    note_rel: str
    source: str
    attachments: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"note": self.note_rel, "source": self.source,
                "attachments": list(self.attachments)}


def classify_for_sync(item: FileItem, base_dir: Path, vault: Path,
                      manifest: Manifest | None = None,
                      override_manual: bool = False) -> str:
    """Return the sync status of *item*: new | changed | unchanged | manual | unsupported."""
    if item.file_type == FileType.OLD_DOC:
        return "unsupported"
    note_rel = note_rel_for(item, base_dir)
    if manifest is not None and item.origin == "batch" and not override_manual:
        entry = manifest.get(note_rel)
        if entry and entry.get("origin") in MANUAL_ORIGINS \
                and entry.get("source") != str(item.source_path):
            return "manual"
    md = vault / note_rel
    if not md.exists():
        return "new"
    return "changed" if has_file_changed(item.source_path, md) else "unchanged"


def annotate_sync_status(items: list[FileItem], base_dir: Path, vault: Path,
                         override_manual: bool = False) -> dict[str, int]:
    """Set ``item.sync_status`` on every item; return counts per status."""
    manifest = Manifest.load(vault)
    counts: dict[str, int] = {}
    for it in items:
        it.sync_status = classify_for_sync(it, base_dir, vault, manifest, override_manual)
        counts[it.sync_status] = counts.get(it.sync_status, 0) + 1
    return counts


def find_orphans(vault: Path, base_dir: Path) -> list[OrphanNote]:
    """Tracked notes from *base_dir* (or below) whose source file is gone.

    Only notes AllTOMd converted from a scanned folder (origin "batch") and
    recorded in the manifest qualify — hand-written notes, inbox/external
    notes and notes from other source folders are never returned.
    """
    manifest = Manifest.load(vault)
    base = base_dir.resolve()
    out: list[OrphanNote] = []
    for note_rel, entry in sorted(manifest.notes.items()):
        if entry.get("origin") != "batch":
            continue
        src = Path(entry.get("source", ""))
        try:
            src.relative_to(base)
        except ValueError:
            continue
        if src.exists():
            continue
        out.append(OrphanNote(note_rel, str(src), list(entry.get("attachments", []))))
    return out


# ---------------------------------------------------------------------- #
#  Removal (to .trash)
# ---------------------------------------------------------------------- #

def trash_paths(vault: Path, rel_paths: list[str], hard_delete: bool = False,
                stamp: str | None = None) -> list[str]:
    """Move vault-relative files to ``.trash/alltomd-<stamp>/`` (or delete them).

    Returns the paths actually removed. Missing files are ignored.
    """
    stamp = stamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    trash_root = vault / TRASH_DIR / f"alltomd-{stamp}"
    removed: list[str] = []
    for rel in rel_paths:
        src = vault / rel
        if not src.is_file():
            continue
        if hard_delete:
            src.unlink()
        else:
            dest = trash_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
        removed.append(rel)
        _remove_empty_parents(src.parent, vault)
    return removed


def _remove_empty_parents(folder: Path, vault: Path) -> None:
    """Delete folders left empty (or holding only a MOC ``_index.md``)."""
    vault = vault.resolve()
    folder = folder.resolve()
    while folder != vault and vault in folder.parents:
        try:
            entries = list(folder.iterdir())
        except OSError:
            return
        if len(entries) == 1 and entries[0].name == "_index.md":
            entries[0].unlink()
            entries = []
        if entries:
            return
        folder.rmdir()
        folder = folder.parent


def prune(vault: Path, orphans: list[OrphanNote], hard_delete: bool = False) -> list[dict]:
    """Remove orphaned notes and their attachments; drop them from the manifest."""
    if not orphans:
        return []
    manifest = Manifest.load(vault)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    done: list[dict] = []
    for o in orphans:
        removed = trash_paths(vault, [o.note_rel, *o.attachments], hard_delete, stamp)
        manifest.remove(o.note_rel)
        done.append({**o.to_dict(), "removed": removed,
                     "to": None if hard_delete else f"{TRASH_DIR}/alltomd-{stamp}"})
    manifest.save()
    return done


# ---------------------------------------------------------------------- #
#  Inbox — raw documents inside the vault
# ---------------------------------------------------------------------- #

def find_inbox(vault: Path) -> list[Path]:
    """Raw documents placed directly in the vault (outside ``_*`` / ``.*`` folders)."""
    found: list[Path] = []
    if not vault.is_dir():
        return found
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith((".", "_"))]
        for name in files:
            p = Path(root) / name
            if p.suffix.lower() in INBOX_EXTS and not name.startswith("~$"):
                found.append(p.resolve())
    return sorted(found)


def inbox_items(vault: Path) -> list[FileItem]:
    """Classify inbox files as FileItems that convert in place (origin "inbox")."""
    from app.core.scan import classify_file

    vault = vault.resolve()
    items: list[FileItem] = []
    for p in find_inbox(vault):
        it = classify_file(p)
        if it is None:
            continue
        it.vault_rel = p.relative_to(vault)
        it.origin = "inbox"
        items.append(it)
    return items


def external_items(paths: list[Path], vault: Path, into: Path | None = None,
                   replace_note: Path | None = None) -> list[FileItem]:
    """Classify files from outside the source folder for placement in *vault*.

    * ``into`` — vault-relative folder for the new notes (default: vault root).
    * ``replace_note`` — vault-relative ``.md`` to overwrite with a single file
      (the note keeps its name and place; only one path allowed).
    """
    from app.core.scan import classify_file

    if replace_note is not None and len(paths) != 1:
        raise ValueError("replacing a note takes exactly one file")
    items: list[FileItem] = []
    for p in paths:
        it = classify_file(p)
        if it is None:
            continue
        if replace_note is not None:
            it.vault_rel = Path(replace_note).with_suffix(p.suffix)
        else:
            it.vault_rel = (Path(into) if into else Path()) / p.name
        it.origin = "external"
        items.append(it)
    return items
