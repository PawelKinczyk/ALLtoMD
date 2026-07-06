"""Fast file hashing for change detection."""

import hashlib
from pathlib import Path


def file_sha256(path: Path, limit_bytes: int = 1_000_000) -> str:
    """Return a SHA-256 hex digest of the first *limit_bytes* of a file.

    For change detection we only need the first 1 MB — we're looking for
    edits, not cryptographic guarantees.
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read(limit_bytes))
    return h.hexdigest()
