"""File hashing for change detection — streams entire file in blocks."""

import hashlib
import threading
from collections import OrderedDict
from pathlib import Path

BLOCK_SIZE = 1_000_000  # 1 MB chunks

# Bounded cache: (resolved path) → (st_mtime_ns, st_size, digest).
# The pipeline hashes the same file twice (change detection, then write),
# so a second full read is pure waste. Keyed by mtime+size, so a file that
# actually changed never returns a stale digest.
_CACHE_MAX = 4096
_cache: OrderedDict[str, tuple[int, int, str]] = OrderedDict()
_cache_lock = threading.Lock()


def file_sha256(path: Path) -> str:
    """Return a SHA-256 hex digest of the **entire** file.

    Streams in 1 MB blocks — safe for large files (>1 MB) where incremental
    edits may append changes at the end (e.g. PDF incremental saves).

    Results are memoised by ``(path, st_mtime_ns, st_size)`` so repeated
    hashing of an unchanged file costs one ``stat`` call, not a full read.
    """
    path = Path(path)
    try:
        st = path.stat()
    except OSError:
        st = None

    key = str(path)

    if st is not None:
        with _cache_lock:
            hit = _cache.get(key)
            if hit is not None and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
                _cache.move_to_end(key)
                return hit[2]

    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(BLOCK_SIZE)
            if not chunk:
                break
            h.update(chunk)
    digest = h.hexdigest()

    if st is not None:
        with _cache_lock:
            _cache[key] = (st.st_mtime_ns, st.st_size, digest)
            _cache.move_to_end(key)
            while len(_cache) > _CACHE_MAX:
                _cache.popitem(last=False)

    return digest


def clear_hash_cache() -> None:
    """Drop every memoised digest (used by tests)."""
    with _cache_lock:
        _cache.clear()
