"""Change detection — compare source file mtime/size/hash with existing .md frontmatter."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from app.utils.hash_utils import file_sha256


def _frontmatter_value(text: str, key: str) -> str | None:
    """Return the quoted/unquoted frontmatter value for *key*, or None."""
    m = re.search(rf'^{re.escape(key)}:\s*(.+)$', text, re.MULTILINE)
    if not m:
        return None
    value = m.group(1).strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        value = value[1:-1]
    return value


def has_file_changed(source_path: Path, md_path: Path) -> bool:
    """Return True if the source file is newer/different than the existing .md.

    Cheapest checks first, so the expensive full-file read happens only when
    the file genuinely looks different:

    1. mtime matches → unchanged (one ``stat``, no file read)
    2. size differs → definitely changed; skip the hash entirely
    3. size matches but mtime moved → hash and compare with ``source_hash``
    """
    if not md_path.exists():
        return True

    try:
        stat = source_path.stat()
    except OSError:
        return True

    try:
        existing_text = md_path.read_text(encoding="utf-8")
    except Exception:
        return True

    current_mtime_str = datetime.fromtimestamp(
        stat.st_mtime, tz=timezone.utc
    ).isoformat()

    stored_mtime = _frontmatter_value(existing_text, "source_mtime")
    if stored_mtime == current_mtime_str:
        return False

    # Size change is conclusive — no need to read the whole file.
    stored_size = _frontmatter_value(existing_text, "source_size")
    if stored_size is not None and stored_size != str(stat.st_size):
        return True

    # Same size, different mtime — a same-length edit is possible, so hash.
    current_hash = file_sha256(source_path)
    stored_hash = _frontmatter_value(existing_text, "source_hash")
    if stored_hash == current_hash:
        return False

    return True
