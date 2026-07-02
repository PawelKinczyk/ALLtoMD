from pathlib import Path
from datetime import date


def generate_markdown(
    title: str,
    source_rel: str,
    file_type: str,
    pages: int,
    ocr_used: bool,
    large_format: bool,
    attachment_rel: str | None,
    content: str,
) -> str:
    today = date.today().isoformat()
    ocr_flag = "true" if ocr_used else "false"
    lf_flag = "true" if large_format else "false"

    frontmatter = f"""---
title: "{_escape(title)}"
source: "{_escape(source_rel)}"
converted: "{today}"
ocr: {ocr_flag}
file_type: {file_type}
pages: {pages}
large_format: {lf_flag}
---"""

    attachment_block = ""
    if attachment_rel:
        attachment_block = f"""
> [!info] Oryginalny plik
> ![[{attachment_rel}]]

---
"""

    body = content.strip() if content.strip() else "*Brak treści tekstowej.*"

    return f"{frontmatter}\n\n# {title}\n{attachment_block}\n{body}\n"


def _escape(s: str) -> str:
    return s.replace('"', '\\"')
