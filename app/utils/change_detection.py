"""Change detection — compare source file mtime/hash with existing .md frontmatter."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from app.utils.hash_utils import file_sha256


def has_file_changed(source_path: Path, md_path: Path) -> bool:
    """Return True if the source file is newer/different than the existing .md.

    Uses a two-stage check:
    1. Compare mtime (fast — catches most changes)
    2. If mtime differs, compute SHA-256 hash to confirm actual content change
    """
    if not md_path.exists():
        return True

    # Stage 1: compare mtime
    current_mtime = source_path.stat().st_mtime
    current_mtime_str = datetime.fromtimestamp(
        current_mtime, tz=timezone.utc
    ).isoformat()

    existing_text = ""
    try:
        existing_text = md_path.read_text(encoding="utf-8")
        m = re.search(r'^source_mtime:\s*"([^"]*)"', existing_text, re.MULTILINE)
        if m and m.group(1) == current_mtime_str:
            # mtime matches → file not touched since last conversion
            return False
    except Exception:
        pass

    # Stage 2: mtime differs → recompute hash to confirm actual content change
    current_hash = file_sha256(source_path)
    try:
        m = re.search(r'^source_hash:\s*"([^"]*)"', existing_text, re.MULTILINE)
        if m and m.group(1) == current_hash:
            return False
    except Exception:
        pass

    return True
