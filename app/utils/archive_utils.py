"""List contents of archive files (zip, tar, rar, 7z)."""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def list_archive_contents(path: Path) -> list[str]:
    """Return a sorted list of filenames inside an archive.

    Supports ZIP and tar (stdlib). RAR and 7z need optional dependencies;
    returns a placeholder message if they're unavailable.
    """
    ext = path.suffix.lower()
    name_lower = path.name.lower()

    # -- tar (.tar, .tar.gz, .tar.bz2, .tgz) --------------------------------
    if ext in (".tar", ".gz", ".bz2", ".tgz") or name_lower.endswith(
        (".tar.gz", ".tar.bz2")
    ):
        try:
            import tarfile

            with tarfile.open(path, "r:*") as tf:
                return sorted(tf.getnames())
        except Exception as e:
            logger.warning("Failed to list tar %s: %s", path, e)
            return [f"*Błąd odczytu archiwum tar: {e}*"]

    # -- ZIP -----------------------------------------------------------------
    if ext == ".zip":
        try:
            import zipfile

            with zipfile.ZipFile(path, "r") as zf:
                return sorted(zf.namelist())
        except Exception as e:
            logger.warning("Failed to list zip %s: %s", path, e)
            return [f"*Błąd odczytu archiwum ZIP: {e}*"]

    # -- 7z ------------------------------------------------------------------
    if ext == ".7z":
        try:
            import py7zr

            with py7zr.SevenZipFile(path, "r") as szf:
                return sorted(szf.getnames())
        except ImportError:
            return ["*Biblioteka `py7zr` nie jest zainstalowana. Zainstaluj: pip install py7zr*"]
        except Exception as e:
            logger.warning("Failed to list 7z %s: %s", path, e)
            return [f"*Błąd odczytu archiwum 7z: {e}*"]

    # -- RAR -----------------------------------------------------------------
    if ext == ".rar":
        try:
            import rarfile

            with rarfile.RarFile(path, "r") as rf:
                return sorted(rf.namelist())
        except ImportError:
            return ["*Biblioteka `rarfile` nie jest zainstalowana. Zainstaluj: pip install rarfile*"]
        except Exception as e:
            logger.warning("Failed to list rar %s: %s", path, e)
            return [f"*Błąd odczytu archiwum RAR: {e}*"]

    return ["*Nieobsługiwany format archiwum*"]
