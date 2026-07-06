"""Template system — user-customizable Markdown frontmatter templates."""

from __future__ import annotations

from pathlib import Path


def load_template(
    file_type: str,
    output_dir: Path,
    custom_dir: Path | None = None,
) -> str | None:
    """Load a template for the given file type.

    Search order:
    1. custom_dir / {file_type}.md (if custom_dir is set)
    2. output_dir / _templates / {file_type}.md
    3. output_dir / _templates / default.md
    4. None (use built-in generate_markdown)
    """
    candidates = []
    if custom_dir:
        candidates.append(custom_dir / f"{file_type}.md")
    candidates.append(output_dir / "_templates" / f"{file_type}.md")
    candidates.append(output_dir / "_templates" / "default.md")

    for path in candidates:
        if path.exists():
            try:
                return path.read_text(encoding="utf-8")
            except Exception:
                pass

    return None


def render_template(template: str, variables: dict[str, str]) -> str:
    """Replace {{placeholder}} markers with values.

    Uses a single-pass regex to avoid ordering vulnerabilities
    (e.g., {{content}} value containing {{tags}} substring).

    Args:
        template: Template string with {{key}} placeholders.
        variables: Dict of placeholder → value mappings.
                   Keys may include dots for namespacing (e.g. "metadata.author").

    Returns:
        Rendered string with all placeholders replaced.
        Unknown placeholders are left unchanged.
    """
    import re

    def _replacer(match: re.Match) -> str:
        key = match.group(1)
        return variables.get(key, match.group(0))

    return re.sub(r"\{\{(\w+(?:\.\w+)*)\}\}", _replacer, template)
