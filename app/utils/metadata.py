"""Extract metadata from various document formats for Obsidian frontmatter."""

from pathlib import Path


def extract_pdf_metadata(pdf_path: Path) -> dict[str, str]:
    """Extract title, author, subject, keywords from a PDF."""
    result: dict[str, str] = {}
    try:
        import fitz
        doc = fitz.open(str(pdf_path))
        meta = doc.metadata
        doc.close()

        for key, label in [
            ("title", "title"),
            ("author", "author"),
            ("subject", "subject"),
            ("keywords", "keywords"),
        ]:
            val = (meta.get(label) or "").strip()
            if val and val != "none":
                result[key] = val
    except Exception:
        pass
    return result


def extract_docx_metadata(docx_path: Path) -> dict[str, str]:
    """Extract core properties from a DOCX file."""
    result: dict[str, str] = {}
    try:
        from docx import Document
        doc = Document(str(docx_path))
        props = doc.core_properties
        for key in ("title", "author", "subject", "keywords", "category", "last_modified_by"):
            val = str(getattr(props, key, "") or "").strip()
            if val:
                result[key] = val
    except Exception:
        pass
    return result


def extract_pptx_metadata(pptx_path: Path) -> dict[str, str]:
    """Extract core properties from a PPTX file."""
    result: dict[str, str] = {}
    try:
        from pptx import Presentation
        prs = Presentation(str(pptx_path))
        props = prs.core_properties
        for key in ("title", "author", "subject", "keywords", "category", "last_modified_by"):
            val = str(getattr(props, key, "") or "").strip()
            if val:
                result[key] = val
    except Exception:
        pass
    return result


def extract_image_metadata(image_path: Path) -> dict[str, str]:
    """Extract EXIF data from an image."""
    result: dict[str, str] = {}
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS
        img = Image.open(str(image_path))
        exif_data = img.getexif()
        if not exif_data:
            return result

        interesting = {"Make", "Model", "DateTime", "ImageDescription", "Artist", "Copyright"}
        for tag_id, value in exif_data.items():
            tag_name = TAGS.get(tag_id, "")
            if tag_name in interesting and value:
                result[tag_name.lower()] = str(value).strip()
    except Exception:
        pass
    return result


def extract_metadata(file_path: Path, file_type_str: str) -> dict[str, str]:
    """Dispatch to the right extractor based on file type string."""
    if file_type_str in ("pdf_text", "pdf_scan"):
        return extract_pdf_metadata(file_path)
    elif file_type_str == "docx":
        return extract_docx_metadata(file_path)
    elif file_type_str == "pptx":
        return extract_pptx_metadata(file_path)
    elif file_type_str == "image":
        return extract_image_metadata(file_path)
    return {}
