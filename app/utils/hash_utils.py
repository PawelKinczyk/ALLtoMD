"""File hashing for change detection — streams entire file in blocks."""

import hashlib
from pathlib import Path

BLOCK_SIZE = 1_000_000  # 1 MB chunks


def file_sha256(path: Path) -> str:
    """Return a SHA-256 hex digest of the **entire** file.

    Streams in 1 MB blocks — safe for large files (>1 MB) where incremental
    edits may append changes at the end (e.g. PDF incremental saves).
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(BLOCK_SIZE)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()
