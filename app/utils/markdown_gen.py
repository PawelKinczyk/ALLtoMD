from __future__ import annotations

from datetime import datetime, timezone


def make_title(stem: str, dot_replacement: str = "") -> str:
    """Derive a note title from a filename stem (extension already stripped).

    Filenames with multiple dots (e.g. ``specyfikacja.v1.2.draft``) keep their
    internal dots by default. If ``dot_replacement`` is set, every remaining
    dot is replaced with it — useful when those dots get misread downstream
    (e.g. as Obsidian/markdown syntax). Disabled by default so existing vaults
    are unaffected.
    """
    if dot_replacement:
        return stem.replace(".", dot_replacement)
    return stem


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
    source_size: int = 0,
) -> str:
    today = datetime.now(timezone.utc).date().isoformat()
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
    if source_size:
        fm_lines.append(f"source_size: {source_size}")

    # Tags – Obsidian uses underscores for multi-word tags. The field is always
    # present (even as an empty list) so the note has a place to add tags to
    # later, regardless of whether any were assigned at conversion time.
    if tags is not None:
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
        # Use YAML block scalar so multi-line markdown (headings, newlines,
        # colons) doesn't break frontmatter parsing in Obsidian.
        indented = "\n".join("  " + line for line in summary.splitlines())
        fm_lines.append("summary: |-")
        fm_lines.append(indented)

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
    s = s.replace('\\', '\\\\')
    return s.replace('"', '\\"')


def _tag_slug(tag: str) -> str:
    """Convert a tag to Obsidian format: spaces → underscores, strip punctuation."""
    return tag.strip().replace(" ", "_")
