from pathlib import Path
from PIL import Image


# At 200dpi, A3 = 3307 x 2339 px (landscape)
A3_PX_200DPI_LONG = 3307
A3_PX_200DPI_SHORT = 2339

MM_PER_INCH = 25.4
# A4 portrait dimensions in mm
A4_W_MM = 210
A4_H_MM = 297


def open_image(path: Path) -> Image.Image:
    ext = path.suffix.lower()
    if ext == ".heic":
        from pillow_heif import open_heif
        heif_file = open_heif(str(path))
        img = Image.frombytes(
            heif_file.mode, heif_file.size,
            heif_file.data if heif_file.mode != "RGBA" else heif_file.data,
        )
        # Convert RGBA to RGB if needed
        if img.mode == "RGBA":
            img = img.convert("RGB")
    else:
        img = Image.open(str(path))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
    return img


def get_image_dpi(img: Image.Image, default: int = 200) -> int:
    dpi_info = img.info.get("dpi")
    if dpi_info:
        try:
            return int(dpi_info[0])
        except (TypeError, IndexError):
            pass
    return default


def is_large_format_image(img: Image.Image) -> bool:
    w, h = img.size
    long_side = max(w, h)
    short_side = min(w, h)
    return long_side >= A3_PX_200DPI_LONG and short_side >= A3_PX_200DPI_SHORT


def crop_title_block(img: Image.Image, dpi: int = 200) -> Image.Image:
    """Crop A4-sized area from the bottom-right corner (drawing title block)."""
    a4_w_px = int(A4_W_MM / MM_PER_INCH * dpi)
    a4_h_px = int(A4_H_MM / MM_PER_INCH * dpi)
    w, h = img.size
    left = max(0, w - a4_w_px)
    top = max(0, h - a4_h_px)
    return img.crop((left, top, w, h))


def resize_for_thumbnail(img: Image.Image, max_size: int = 200) -> Image.Image:
    img.thumbnail((max_size, max_size), Image.LANCZOS)
    return img
