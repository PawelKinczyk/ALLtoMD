"""Batch input collection — pure Python (zero PyQt6).

Turns any mix of files, directories and glob patterns into one classified
``FileItem`` list plus the common base directory that output paths are
mirrored from. Used by the CLI so an agent can say "convert these 12 files and
that folder" in one call instead of one call per folder.
"""

from __future__ import annotations

import glob
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path
from typing import Callable, Iterable

from app.core.scan import MAX_SCAN_WORKERS, classify_file, scan_directory
from app.models.file_item import DrawingMode, FileItem

_GLOB_CHARS = set("*?[")


class InputError(ValueError):
    """Raised for inputs that cannot be resolved (missing path, no common base)."""


@dataclass
class Selection:
    """Filters applied to every candidate file before classification."""

    include: list[str] = field(default_factory=list)   # glob patterns, any match keeps
    exclude: list[str] = field(default_factory=list)   # glob patterns, any match drops
    extensions: set[str] = field(default_factory=set)  # lower-case, without dot

    def accepts(self, path: Path, base_dir: Path) -> bool:
        if self.extensions:
            name = path.name.lower()
            if not any(name.endswith("." + ext) for ext in self.extensions):
                return False
        try:
            rel = path.relative_to(base_dir).as_posix()
        except ValueError:
            rel = path.name
        candidates = (rel, path.name)
        if self.include and not any(
            fnmatch(c, pat) for pat in self.include for c in candidates
        ):
            return False
        if any(fnmatch(c, pat) for pat in self.exclude for c in candidates):
            return False
        return True


def parse_extensions(values: Iterable[str]) -> set[str]:
    """``["pdf,docx", ".XLSX"]`` → ``{"pdf", "docx", "xlsx"}``."""
    out: set[str] = set()
    for v in values:
        for part in v.split(","):
            part = part.strip().lower().lstrip(".")
            if part:
                out.add(part)
    return out


def expand_inputs(raw_inputs: Iterable[str | Path]) -> list[Path]:
    """Resolve files/dirs and expand glob patterns (Windows shells do not).

    Raises InputError for a literal path that does not exist or a pattern that
    matches nothing — silently converting fewer files than asked is worse than
    failing loudly.
    """
    paths: list[Path] = []
    seen: set[Path] = set()
    for raw in raw_inputs:
        text = str(raw)
        if _GLOB_CHARS & set(text):
            matches = sorted(glob.glob(text, recursive=True))
            if not matches:
                raise InputError(f"pattern matched no files: {text}")
            candidates = [Path(m) for m in matches]
        else:
            p = Path(text)
            if not p.exists():
                raise InputError(f"path does not exist: {text}")
            candidates = [p]
        for c in candidates:
            r = c.resolve()
            if r not in seen:
                seen.add(r)
                paths.append(r)
    return paths


def common_base(paths: list[Path]) -> Path:
    """Directory all *paths* live under — a lone directory is its own base."""
    if not paths:
        raise InputError("no input paths given")
    if len(paths) == 1 and paths[0].is_dir():
        return paths[0]
    roots = [p if p.is_dir() else p.parent for p in paths]
    try:
        return Path(os.path.commonpath([str(r) for r in roots]))
    except ValueError:
        raise InputError(
            "inputs are on different drives — pass --base-dir or convert them "
            "in separate runs"
        )


def collect_items(
    inputs: list[Path],
    base_dir: Path | None = None,
    selection: Selection | None = None,
    exclude_dirs: set[Path] | None = None,
    drawing_mode: DrawingMode = DrawingMode.FULL,
    on_progress: Callable[[str], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> tuple[list[FileItem], Path]:
    """Classify every file reachable from *inputs* (already expanded/resolved).

    Directories are scanned recursively; explicit files are taken as-is (still
    subject to *selection*). Returns ``(items, base_dir)``; every item's
    ``source_path`` is inside ``base_dir`` so the vault mirrors that layout.
    """
    selection = selection or Selection()
    base = (base_dir.resolve() if base_dir else common_base(inputs))
    excl = {d.resolve() for d in (exclude_dirs or set())}

    for p in inputs:
        try:
            p.relative_to(base)
        except ValueError:
            raise InputError(f"{p} is not inside the base directory {base}")

    def _keep(f: Path) -> bool:
        return selection.accepts(f, base)

    items: list[FileItem] = []
    seen: set[Path] = set()
    loose_files: list[Path] = []

    for p in inputs:
        if is_cancelled and is_cancelled():
            break
        if p.is_dir():
            for item in scan_directory(
                p, on_progress=on_progress, is_cancelled=is_cancelled,
                exclude=excl or None, file_filter=_keep,
            ):
                if item.source_path not in seen:
                    seen.add(item.source_path)
                    items.append(item)
        elif _keep(p) and p not in seen:
            seen.add(p)
            loose_files.append(p)

    if loose_files:
        with ThreadPoolExecutor(max_workers=MAX_SCAN_WORKERS) as ex:
            for item in ex.map(classify_file, loose_files):
                if item:
                    items.append(item)

    for item in items:
        item.drawing_mode = drawing_mode

    items.sort(key=lambda x: x.source_path)
    return items, base
