"""MOC (Map of Content) generation -- creates _index.md notes per folder."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


def generate_moc_notes(
    output_dir: Path,
    log_callback: Callable[[str, str], None] | None = None,
) -> None:
    """Generate _index.md MOC notes for each folder in the output directory.

    Args:
        output_dir: Root of the output vault.
        log_callback: Optional (message, level) callback for progress reporting.
    """
    def _log(msg: str, level: str = "info"):
        if log_callback:
            log_callback(msg, level)

    _log("Generowanie indeksów MOC…", "info")

    # Collect all generated .md files grouped by folder
    _SKIP_DIRS = {"_attachments", "_templates"}
    _SKIP_PREFIXES = ("_",)  # _conversion_report.md, _index.md (latter already filtered below)

    folders: dict[Path, list[Path]] = {}
    for md_file in output_dir.rglob("*.md"):
        if md_file.name.startswith("_index"):
            continue  # Don't index MOC files themselves
        rel = md_file.relative_to(output_dir)
        # Skip special directories and files with underscore prefix
        if set(rel.parts) & _SKIP_DIRS:
            continue
        # .trash (pruned notes), .alltomd, .obsidian — never part of the index
        if any(part.startswith(".") for part in rel.parts[:-1]):
            continue
        if rel.name.startswith(_SKIP_PREFIXES):
            continue
        folder = rel.parent
        folders.setdefault(folder, []).append(rel)

    for folder, md_files in sorted(folders.items()):
        moc_path = output_dir / folder / "_index.md"
        lines = [
            "---",
            f'title: "Indeks – {folder.name or "Główny"}"',
            f'generated: "{datetime.now(timezone.utc).isoformat()}"',
            "type: moc",
            "---",
            "",
            f"# {folder.name or 'Vault'}",
            "",
        ]

        # Group by subfolder
        by_subfolder: dict[str, list[str]] = {}
        for md_rel in sorted(md_files):
            sub = str(md_rel.parent.relative_to(folder)) if md_rel.parent != folder else "."
            name = md_rel.stem
            by_subfolder.setdefault(sub, []).append(name)

        for sub, names in sorted(by_subfolder.items()):
            if sub != ".":
                lines.append(f"## {sub}")
                lines.append("")
            for name in sorted(names):
                if sub == ".":
                    lines.append(f"- [[{name}]]")
                else:
                    lines.append(f"- [[{sub}/{name}]]")
            lines.append("")

        moc_path.parent.mkdir(parents=True, exist_ok=True)
        moc_path.write_text("\n".join(lines), encoding="utf-8")
        _log(f"MOC  {moc_path.relative_to(output_dir)}", "info")
