import os
import shutil
import sys
from pathlib import Path

from PIL import Image


# Typical Tesseract installation paths on Windows (in priority order)
_TYPICAL_TESSERACT_PATHS = [
    Path("C:/Program Files/Tesseract-OCR/tesseract.exe"),
    Path("C:/Program Files (x86)/Tesseract-OCR/tesseract.exe"),
]


def _bundled_tesseract_path() -> Path | None:
    """Return the path to tesseract.exe inside a PyInstaller bundle, if present."""
    if not getattr(sys, 'frozen', False):
        return None
    base = Path(getattr(sys, '_MEIPASS', '.'))
    candidate = base / "tesseract" / "tesseract.exe"
    if candidate.exists():
        return candidate
    return None


def find_tesseract(explicit_path: str | None = None) -> str | None:
    """Find a usable tesseract.exe, returning the best available path.

    Priority:
    1. Explicit path provided by the user
    2. Bundled inside the PyInstaller exe (sys._MEIPASS)
    3. Typical installation directories (Program Files)
    4. Any ``tesseract.exe`` found on PATH (via ``shutil.which``)
    """
    # 1. User-specified path
    if explicit_path and Path(explicit_path).exists():
        return explicit_path

    # 2. Bundled with the app
    bundled = _bundled_tesseract_path()
    if bundled:
        return str(bundled)

    # 3. Typical install locations
    for p in _TYPICAL_TESSERACT_PATHS:
        if p.exists():
            return str(p)

    # 4. PATH
    which = shutil.which("tesseract")
    if which:
        return which

    return None


def _ensure_tessdata_prefix(tesseract_cmd: str) -> None:
    """Set TESSDATA_PREFIX environment variable when using a bundled Tesseract.

    PyInstaller bundles tessdata next to tesseract.exe inside the one-dir
    bundle (``tesseract/tessdata/``). Tesseract (4.x/5.x) expects
    ``TESSDATA_PREFIX`` to point directly at the ``tessdata`` directory
    itself — pointing at its parent makes Tesseract look for
    ``<parent>/pol.traineddata`` instead of ``<parent>/tessdata/pol.traineddata``
    and fail with "Failed to load languages".
    """
    if not getattr(sys, 'frozen', False):
        return
    tessdata = Path(tesseract_cmd).parent / "tessdata"
    if tessdata.is_dir():
        os.environ["TESSDATA_PREFIX"] = str(tessdata) + os.sep


def _downscale_for_ocr(img: Image.Image, max_side: int | None) -> Image.Image:
    """Shrink *img* so its longest side is at most *max_side* pixels.

    Tesseract gains no accuracy above ~300 DPI; oversized scans only cost
    time and memory. Returns the original object when no resize is needed.
    """
    if not max_side or max_side <= 0:
        return img
    w, h = img.size
    longest = max(w, h)
    if longest <= max_side:
        return img
    scale = max_side / longest
    new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
    return img.resize(new_size, Image.LANCZOS)


def ocr_image(
    img: Image.Image,
    lang: str = "pol+eng",
    tesseract_cmd: str | None = None,
    psm: int | None = None,
    max_side: int | None = None,
) -> str:
    """Run Tesseract OCR on a PIL Image. Returns extracted text.

    Args:
        img: Source image.
        lang: Tesseract language string, e.g. ``pol+eng``.
        tesseract_cmd: Explicit ``tesseract.exe`` path (None = auto-detect).
        psm: Optional Tesseract page-segmentation mode (``--psm``).
        max_side: Optional cap on the longest image side in pixels.
    """
    # Auto-detect tesseract path if none explicitly given
    cmd = find_tesseract(tesseract_cmd)
    try:
        import pytesseract
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
            _ensure_tessdata_prefix(cmd)
        img = _downscale_for_ocr(img, max_side)
        config = f"--psm {psm}" if psm else ""
        return pytesseract.image_to_string(img, lang=lang, config=config)
    except Exception as e:
        return f"[OCR błąd: {e}]"


def check_tesseract(tesseract_cmd: str | None = None) -> tuple[bool, str]:
    """Return (available, version_or_error).

    When *tesseract_cmd* is None the function will try to auto-detect
    a Tesseract installation (bundled, typical paths, or PATH).
    """
    cmd = find_tesseract(tesseract_cmd)
    try:
        import pytesseract
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
            _ensure_tessdata_prefix(cmd)
        version = pytesseract.get_tesseract_version()
        return True, str(version)
    except Exception as e:
        return False, str(e)
