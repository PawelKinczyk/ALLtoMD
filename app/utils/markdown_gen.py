from __future__ import annotations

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
    tags: list[str] | None = None,
    metadata: dict[str, str] | None = None,
    custom_attrs: dict[str, str] | None = None,
    summary: str = "",
    source_mtime: str = "",
    source_hash: str = "",
) -> str:
    today = date.today().isoformat()
    ocr_flag = "true" if ocr_used else "false"
    lf_flag = "true" if large_format else "false"

    # ---- Build frontmatter ----
    fm_lines = [
        "---",
        f'title: "{_escape(title)}"',
        f'source: "{_escape(source_rel)}"',
        f'converted: "{today}"',
        f"ocr: {ocr_flag}",
        f"file_type: {file_type}",
        f"pages: {pages}",
        f"large_format: {lf_flag}",
    ]

    if source_mtime:
        fm_lines.append(f'source_mtime: "{_escape(source_mtime)}"')
    if source_hash:
        fm_lines.append(f'source_hash: "{_escape(source_hash)}"')

    # Tags – Obsidian uses underscores for multi-word tags
    if tags:
        tag_list = ", ".join(f'"{_escape(_tag_slug(t))}"' for t in tags)
        fm_lines.append(f"tags: [{tag_list}]")

    # Source metadata (author, subject, etc.)
    if metadata:
        fm_lines.append("metadata:")
        for key, value in metadata.items():
            fm_lines.append(f'  {key}: "{_escape(value)}"')

    # Custom user attributes
    if custom_attrs:
        fm_lines.append("custom:")
        for key, value in custom_attrs.items():
            fm_lines.append(f'  {key}: "{_escape(value)}"')

    if summary:
        fm_lines.append(f'summary: "{_escape(summary)}"')

    fm_lines.append("---")
    frontmatter = "\n".join(fm_lines)

    # ---- Attachment block ----
    attachment_block = ""
    if attachment_rel:
        attachment_block = f"""
> [!info] Oryginalny plik
> ![[{attachment_rel}]]

---
"""

    # ---- Summary callout ----
    summary_block = ""
    if summary:
        summary_block = f"""
> [!summary] Podsumowanie AI
> {summary}

---
"""

    body = content.strip() if content.strip() else "*Brak treści tekstowej.*"

    return (
        f"{frontmatter}\n\n"
        f"# {title}\n"
        f"{attachment_block}"
        f"{summary_block}\n"
        f"{body}\n"
    )


def _escape(s: str) -> str:
    return s.replace('"', '\\"')


def _tag_slug(tag: str) -> str:
    """Convert a tag to Obsidian format: spaces → underscores, strip punctuation."""
    return tag.strip().replace(" ", "_")
