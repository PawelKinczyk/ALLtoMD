"""Full-text search — pure Python (zero PyQt6). Usable from CLI and GUI wrappers."""

import subprocess
from pathlib import Path

_SKIP_DIRS = {"_attachments", "_templates"}
_SKIP_PREFIXES = ("_",)


def search_vault(query: str, output_dir: Path) -> list[str]:
    """Search all Markdown files in a vault directory for a query string.

    Both grep and Python fallback paths are case-insensitive and use
    substring matching (not regex). Skips ``_attachments/``, ``_templates/``,
    and files whose name begins with ``_``.

    Args:
        query: Search query (substring, case-insensitive).
        output_dir: Root directory of the vault to search.

    Returns:
        List of file paths (strings) containing the query.
    """
    try:
        result = subprocess.run(
            ["grep", "-rilF", "-I", "--include=*.md",
             "--exclude-dir=_*", "--exclude=_*",
             query, str(output_dir)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return [
                line.strip()
                for line in result.stdout.splitlines()
                if line.strip()
            ]
        if result.returncode == 1:
            return []   # no matches
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    return _search_python(query, output_dir)


def _search_python(query: str, output_dir: Path) -> list[str]:
    """Pure-Python fallback: walk .md files and search case-insensitively.

    Skips special directories (_attachments, _templates) and underscore-prefixed files.
    """
    results: list[str] = []
    query_lower = query.lower()
    for fpath in sorted(output_dir.rglob("*.md")):
        if not fpath.is_file():
            continue
        rel = fpath.relative_to(output_dir)
        if set(rel.parts) & _SKIP_DIRS:
            continue
        if rel.name.startswith(_SKIP_PREFIXES):
            continue
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
            if query_lower in text.lower():
                results.append(str(fpath))
        except Exception:
            continue
    return results
