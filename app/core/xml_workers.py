"""Process-pool execution for GIL-bound XML conversions (DOCX/XLSX/PPTX).

python-docx, openpyxl and python-pptx parse OOXML in pure Python, so a
``ThreadPoolExecutor`` cannot scale them across cores — every thread waits on
the same GIL. Those conversions are dispatched to a ``ProcessPoolExecutor``
instead, while OCR/PDF work (which releases the GIL) stays on threads.

Only files above ``MIN_PROCESS_BYTES`` are dispatched — process startup costs
more than it saves on tiny documents.
"""

from __future__ import annotations

import logging
import multiprocessing
import os
import threading
from concurrent.futures import ProcessPoolExecutor

from app.models.file_item import FileType

logger = logging.getLogger(__name__)

# File types whose converters are pure-Python XML parsers.
XML_FILE_TYPES = frozenset({FileType.DOCX, FileType.XLSX, FileType.PPTX})

# Below this size the pool costs more than it saves.
MIN_PROCESS_BYTES = 256 * 1024

_pool: ProcessPoolExecutor | None = None
_pool_lock = threading.Lock()


def _max_workers() -> int:
    return max(1, (os.cpu_count() or 2) - 1)


def get_pool() -> ProcessPoolExecutor:
    """Return the lazily-created, process-wide conversion pool."""
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ProcessPoolExecutor(max_workers=_max_workers())
    return _pool


def shutdown_pool() -> None:
    """Tear the pool down (used at interpreter shutdown and by tests)."""
    global _pool
    with _pool_lock:
        pool, _pool = _pool, None
    if pool is not None:
        pool.shutdown(wait=False, cancel_futures=True)


def convert_in_subprocess(item, converter_kwargs: dict):
    """Module-level worker: build the converter in the child and convert.

    Must live at module level so it is picklable by reference.
    """
    from app.converters.registry import get_converter

    converter = get_converter(item.file_type, **converter_kwargs)
    if converter is None:
        raise RuntimeError(f"no converter for {item.file_type}")
    return converter.convert(item)


def freeze_support() -> None:
    """Harmless no-op wrapper so entry points read clearly."""
    multiprocessing.freeze_support()
