"""Environment self-check — pure Python (zero PyQt6).

Answers "what can AllTOMd do on this machine right now?" so an agent can
decide before converting: is OCR available (and for which languages), can
legacy/ODF formats be converted (LibreOffice), is a local LLM running.
"""

from __future__ import annotations

import shutil

from app.core import scan


def supported_extensions() -> dict[str, list[str]]:
    groups = {
        "pdf": [scan.PDF_EXT],
        "image": sorted(scan.IMAGE_EXTS | scan.HEIC_EXTS),
        "office": [scan.DOCX_EXT, scan.XLSX_EXT, scan.PPTX_EXT],
        "office_legacy_libreoffice": [scan.DOC_EXT, scan.XLS_EXT],
        "opendocument_libreoffice": sorted(scan.ODF_EXTS),
        "text": sorted(scan.TEXT_EXTS | scan.MARKDOWN_EXTS | scan.CSV_EXTS
                       | scan.HTML_EXTS | scan.RTF_EXTS),
        "ebook": sorted(scan.EPUB_EXTS),
        "email": sorted(scan.EMAIL_EXTS),
        "archive_reference_note": sorted(scan.ARCHIVE_EXTS),
        "flagged_not_converted": sorted(scan.OLD_OFFICE_EXTS),
    }
    return {k: [e.lstrip(".") for e in v] for k, v in groups.items()}


def check_ocr(tesseract_cmd: str | None = None) -> dict:
    from app.utils.ocr_engine import check_tesseract, find_tesseract

    cmd = find_tesseract(tesseract_cmd)
    ok, info = check_tesseract(tesseract_cmd)
    langs: list[str] = []
    if ok:
        try:
            import pytesseract
            langs = sorted(pytesseract.get_languages(config=""))
        except Exception:
            pass
    return {
        "available": ok,
        "path": cmd,
        "version": info if ok else None,
        "error": None if ok else info,
        "languages": langs,
    }


def check_libreoffice() -> dict:
    path = shutil.which("soffice")
    return {"available": bool(path), "path": path}


def check_ai(probe_local: bool = True) -> dict:
    from app.utils.llm import AI_PRESETS, LOCAL_PRESETS, list_models

    servers = []
    if probe_local:
        for name in LOCAL_PRESETS:
            endpoint = AI_PRESETS[name]["endpoint"]
            try:
                models = list_models(endpoint, timeout_s=1.5)
                servers.append({"preset": name, "endpoint": endpoint,
                                "running": True, "models": models})
            except RuntimeError as e:
                servers.append({"preset": name, "endpoint": endpoint,
                                "running": False, "error": str(e)})
    return {"local_servers": servers}


def collect(tesseract_cmd: str | None = None, probe_local_ai: bool = True) -> dict:
    return {
        "ocr": check_ocr(tesseract_cmd),
        "libreoffice": check_libreoffice(),
        "ai": check_ai(probe_local_ai),
        "formats": supported_extensions(),
    }
