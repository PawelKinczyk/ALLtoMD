"""ODF + legacy Office converter — .odt/.ods/.odp/.doc/.xls via LibreOffice headless."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class LibreOfficeConverter(BaseConverter):
    """Convert ODF and legacy binary Office files (.odt/.doc, .ods/.xls, .odp)
    using LibreOffice headless. LibreOffice auto-detects the source format
    from content, so the legacy binary formats reuse the same export filters
    as their ODF counterparts."""

    TIMEOUT_S = 60

    def convert(self, item: FileItem) -> ConvertResult:
        # Check if LibreOffice is available
        if not shutil.which("soffice"):
            return ConvertResult(
                content=(
                    "[Błąd: LibreOffice nie został znaleziony. "
                    "Zainstaluj LibreOffice i upewnij się, że 'soffice' jest w PATH.]"
                ),
                ocr_used=False, pages=1,
            )

        ext = item.source_path.suffix.lower()
        if ext in (".odt", ".doc"):
            return self._convert_odt(item.source_path)
        elif ext in (".ods", ".xls"):
            return self._convert_ods(item.source_path)
        elif ext == ".odp":
            return self._convert_odp(item.source_path)
        return ConvertResult(
            content=f"[Nieobsługiwany format: {ext}]", ocr_used=False, pages=1
        )

    # ------------------------------------------------------------------ #
    #  .odt / .doc — text documents
    # ------------------------------------------------------------------ #

    def _convert_odt(self, path: Path) -> ConvertResult:
        return self._soffice_convert(path, "txt:Text", ".txt")

    # ------------------------------------------------------------------ #
    #  .ods / .xls — spreadsheets
    # ------------------------------------------------------------------ #

    def _convert_ods(self, path: Path) -> ConvertResult:
        return self._soffice_convert(
            path, 'csv:"Text - txt - csv (StarCalc)"', ".csv"
        )

    # ------------------------------------------------------------------ #
    #  .odp
    # ------------------------------------------------------------------ #

    def _convert_odp(self, path: Path) -> ConvertResult:
        return self._soffice_convert(path, "txt:Text", ".txt")

    # ------------------------------------------------------------------ #
    #  Shared soffice runner
    # ------------------------------------------------------------------ #

    def _soffice_convert(
        self, path: Path, filter_name: str, out_ext: str
    ) -> ConvertResult:
        with tempfile.TemporaryDirectory() as tmp:
            # Isolated user profile — required for concurrent soffice processes
            profile_dir = Path(tmp) / ".lo_profile"
            profile_dir.mkdir(parents=True, exist_ok=True)
            cmd = [
                "soffice",
                f"-env:UserInstallation=file:///{profile_dir.as_posix()}",
                "--headless",
                f"--convert-to", filter_name,
                "--outdir", tmp,
                str(path),
            ]
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=self.TIMEOUT_S,
                )
            except subprocess.TimeoutExpired:
                return ConvertResult(
                    content="[Błąd: Konwersja LibreOffice przekroczyła limit czasu (60s).]",
                    ocr_used=False, pages=1,
                )
            except Exception as e:
                return ConvertResult(
                    content=f"[Błąd uruchamiania LibreOffice: {e}]",
                    ocr_used=False, pages=1,
                )

            if result.returncode != 0:
                stderr = result.stderr.strip()[:500] if result.stderr else ""
                return ConvertResult(
                    content=f"[Błąd LibreOffice (kod {result.returncode}): {stderr}]",
                    ocr_used=False, pages=1,
                )

            # Find the output file
            stem = path.stem
            out_file = Path(tmp) / f"{stem}{out_ext}"
            if not out_file.exists():
                # Sometimes LibreOffice uses different naming
                candidates = list(Path(tmp).glob(f"*{out_ext}"))
                if candidates:
                    out_file = candidates[0]
                else:
                    return ConvertResult(
                        content="[Błąd: LibreOffice nie utworzył pliku wynikowego.]",
                        ocr_used=False, pages=1,
                    )

            try:
                content = out_file.read_text(encoding="utf-8", errors="replace")
            except Exception as e:
                return ConvertResult(
                    content=f"[Błąd odczytu pliku wynikowego: {e}]",
                    ocr_used=False, pages=1,
                )

            if not content.strip():
                content = "*Dokument bez zawartości tekstowej.*"

            return ConvertResult(content=content, ocr_used=False, pages=1)
