from PIL import Image


def ocr_image(img: Image.Image, lang: str = "pol+eng", tesseract_cmd: str | None = None) -> str:
    """Run Tesseract OCR on a PIL Image. Returns extracted text."""
    try:
        import pytesseract
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        return pytesseract.image_to_string(img, lang=lang)
    except Exception as e:
        return f"[OCR błąd: {e}]"


def check_tesseract(tesseract_cmd: str | None = None) -> tuple[bool, str]:
    """Return (available, version_or_error)."""
    try:
        import pytesseract
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        version = pytesseract.get_tesseract_version()
        return True, str(version)
    except Exception as e:
        return False, str(e)
