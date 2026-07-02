import unicodedata
from pathlib import Path


# A3 dimensions in mm (landscape): 420 x 297
A3_WIDTH_MM = 420
A3_HEIGHT_MM = 297

POINTS_PER_MM = 2.8346


def extract_text_from_pdf(pdf_path: Path) -> list[str]:
    """Return list of text strings per page. Empty string means no text layer."""
    try:
        import fitz
        doc = fitz.open(str(pdf_path))
        pages_text = []
        for page in doc:
            pages_text.append(page.get_text())
        doc.close()
        return pages_text
    except Exception:
        return []


def has_text_layer(pages_text: list[str], min_chars_per_page: int = 50) -> bool:
    if not pages_text:
        return False
    total = sum(len(t.strip()) for t in pages_text)
    return total >= min_chars_per_page


def is_text_garbled(text: str, threshold: float = 0.55) -> bool:
    """Return True if text appears to be garbled (wrong font encoding)."""
    cleaned = text.strip()
    if not cleaned:
        return True
    ok_cats = {'Ll', 'Lu', 'Lt', 'Lm', 'Lo', 'Nd', 'Zs', 'Po', 'Pd', 'Pi', 'Pf', 'Ps', 'Pe', 'Cc'}
    ok = sum(1 for c in cleaned if unicodedata.category(c) in ok_cats)
    return (ok / len(cleaned)) < threshold


def is_large_format_pdf(pdf_path: Path) -> bool:
    """Return True if any page is larger than A3."""
    try:
        import fitz
        doc = fitz.open(str(pdf_path))
        for page in doc:
            rect = page.rect
            w_mm = rect.width / POINTS_PER_MM
            h_mm = rect.height / POINTS_PER_MM
            if (w_mm > A3_WIDTH_MM and h_mm > A3_HEIGHT_MM) or \
               (h_mm > A3_WIDTH_MM and w_mm > A3_HEIGHT_MM):
                doc.close()
                return True
        doc.close()
    except Exception:
        pass
    return False


def render_pdf_page(pdf_path: Path, page_index: int = 0, dpi: int = 300):
    """Render a PDF page to a PIL Image."""
    from PIL import Image
    import fitz
    doc = fitz.open(str(pdf_path))
    page = doc[page_index]
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    doc.close()
    return img


def page_count(pdf_path: Path) -> int:
    try:
        import fitz
        doc = fitz.open(str(pdf_path))
        n = len(doc)
        doc.close()
        return n
    except Exception:
        return 1
