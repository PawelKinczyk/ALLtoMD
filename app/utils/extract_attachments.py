"""Extract embedded images from DOCX, PPTX, and PDF files.

Returns lists of relative paths suitable for Obsidian ``![[...]]`` embeds.

Duplicate images (same byte content, e.g. logos repeated on every PDF page)
are detected via SHA-256 hash and saved only once per source document.
"""

import hashlib
from pathlib import Path


def _hash_bytes(data: bytes) -> str:
    """Return a short hex digest of *data* for deduplication."""
    return hashlib.sha256(data).hexdigest()[:16]


def _dedup_save(data: bytes, stem: str, ext: str, idx: int,
                output_dir: Path, seen: dict[str, str]) -> str:
    """Save *data* to *output_dir* unless an identical blob was already saved.

    Args:
        data: Raw image bytes.
        stem: Base name for the file (e.g. source file stem).
        ext: File extension including dot.
        idx: Sequential index (used only for the first occurrence).
        output_dir: Directory to write into.
        seen: Dict mapping hash → relative path (mutated in-place).

    Returns:
        Relative path from vault root (e.g. ``_attachments/subdir/logo.png``).
    """
    h = _hash_bytes(data)
    if h in seen:
        return seen[h]

    filename = f"{stem}_img_{idx:03d}{ext}"
    dest = output_dir / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    rel = str(dest.relative_to(output_dir.parent))
    seen[h] = rel
    return rel


def extract_from_docx(docx_path: Path, output_dir: Path) -> list[str]:
    """Extract images from a DOCX file. Returns relative paths from vault root."""
    from docx import Document
    doc = Document(str(docx_path))
    rel_paths = []
    seen: dict[str, str] = {}
    img_idx = 0
    for rel in doc.part.rels.values():
        if "image" in rel.reltype:
            image_part = rel.target_part
            ext = _content_type_to_ext(image_part.content_type) or ".png"
            rel_path = _dedup_save(
                image_part.blob, docx_path.stem, ext, img_idx, output_dir, seen,
            )
            rel_paths.append(rel_path)
            img_idx += 1
    return rel_paths


def extract_from_pptx(pptx_path: Path, output_dir: Path) -> list[str]:
    """Extract images from a PPTX file. Returns relative paths from vault root."""
    from pptx import Presentation
    prs = Presentation(str(pptx_path))
    rel_paths = []
    seen: dict[str, str] = {}
    img_idx = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.shape_type == 13:  # MSO_SHAPE_TYPE.PICTURE = 13
                image = shape.image
                ext = _content_type_to_ext(image.content_type) or ".png"
                rel_path = _dedup_save(
                    image.blob, pptx_path.stem, ext, img_idx, output_dir, seen,
                )
                rel_paths.append(rel_path)
                img_idx += 1
    return rel_paths


def extract_from_pdf(pdf_path: Path, output_dir: Path) -> list[str]:
    """Extract images from a PDF file using PyMuPDF. Returns relative paths from vault root.

    Identical images repeated across pages (logos, headers, watermarks) are
    saved only once — subsequent occurrences reuse the first saved path.
    """
    import fitz
    doc = fitz.open(str(pdf_path))
    rel_paths = []
    seen: dict[str, str] = {}   # hash → relative path
    img_idx = 0
    for page_num in range(len(doc)):
        page = doc[page_num]
        for img_info in page.get_images(full=True):
            xref = img_info[0]
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            ext = base_image["ext"]
            rel_path = _dedup_save(
                image_bytes, pdf_path.stem, f".{ext}", img_idx, output_dir, seen,
            )
            rel_paths.append(rel_path)
            img_idx += 1
    doc.close()
    return rel_paths


def _content_type_to_ext(content_type: str) -> str | None:
    mapping = {
        "image/png":  ".png",
        "image/jpeg": ".jpg",
        "image/gif":  ".gif",
        "image/bmp":  ".bmp",
        "image/tiff": ".tiff",
        "image/tif":  ".tif",
        "image/webp": ".webp",
    }
    return mapping.get(content_type)
