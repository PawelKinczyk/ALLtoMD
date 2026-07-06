"""Email converter — .eml and .msg to Markdown."""

from __future__ import annotations

import email
import email.policy
from pathlib import Path

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class EmailConverter(BaseConverter):
    """Convert .eml and .msg files to Markdown."""

    def convert(self, item: FileItem) -> ConvertResult:
        ext = item.source_path.suffix.lower()
        if ext == ".eml":
            return self._convert_eml(item.source_path)
        elif ext == ".msg":
            return self._convert_msg(item.source_path)
        return ConvertResult(
            content=f"[Nieobsługiwany format: {ext}]", ocr_used=False, pages=1
        )

    # ------------------------------------------------------------------ #
    #  .eml
    # ------------------------------------------------------------------ #

    def _convert_eml(self, path: Path) -> ConvertResult:
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
            msg = email.message_from_string(raw, policy=email.policy.default)

            sender = msg.get("From", "")
            date_str = msg.get("Date", "")
            subject = msg.get("Subject", "")

            body = self._get_body(msg)
            attachments = self._extract_eml_attachments(msg)

            content = self._format_email(sender, date_str, subject, body, attachments)
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji EML: {e}]", ocr_used=False, pages=1
            )

    @staticmethod
    def _get_body(msg) -> str:
        """Extract text body, preferring plain text over HTML.

        Uses ``part.get_content()`` which (under email.policy.default)
        automatically handles charset decoding from the Content-Type header.
        """
        if msg.is_multipart():
            parts = []
            for part in msg.walk():
                ct = part.get_content_type()
                if ct == "text/plain":
                    try:
                        text = part.get_content()
                    except Exception:
                        continue
                    if text and text.strip():
                        return text
                elif ct == "text/html":
                    try:
                        html = part.get_content()
                    except Exception:
                        continue
                    if html:
                        try:
                            from markdownify import markdownify as md
                            parts.append(md(html, heading_style="ATX", strip=["script", "style"]))
                        except Exception:
                            parts.append(html)
            if parts:
                return "\n\n".join(parts)
            return "*Brak treści tekstowej.*"
        else:
            try:
                text = msg.get_content()
            except Exception:
                return "*Brak treści tekstowej.*"
            if not text:
                return "*Brak treści tekstowej.*"
            ct = msg.get_content_type()
            if ct == "text/html":
                try:
                    from markdownify import markdownify as md
                    return md(text, heading_style="ATX", strip=["script", "style"])
                except Exception:
                    return text
            return text

    @staticmethod
    def _extract_eml_attachments(msg) -> list[str]:
        """Extract non-text attachments. Returns list of filenames."""
        names: list[str] = []
        if msg.is_multipart():
            for part in msg.walk():
                disp = part.get_content_disposition()
                if disp == "attachment":
                    filename = part.get_filename()
                    if filename:
                        names.append(filename)
        return names

    # ------------------------------------------------------------------ #
    #  .msg
    # ------------------------------------------------------------------ #

    def _convert_msg(self, path: Path) -> ConvertResult:
        try:
            import extract_msg

            msg = extract_msg.Message(str(path))
            sender = msg.sender or ""
            date_str = str(msg.date) if msg.date else ""
            subject = msg.subject or ""
            body = msg.body or "*Brak treści tekstowej.*"

            content = self._format_email(sender, date_str, subject, body, [])
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except ImportError:
            return ConvertResult(
                content="[Błąd: biblioteka extract-msg nie jest zainstalowana. "
                        "Zainstaluj: pip install extract-msg]",
                ocr_used=False, pages=1,
            )
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji MSG: {e}]", ocr_used=False, pages=1
            )

    # ------------------------------------------------------------------ #
    #  Shared formatting
    # ------------------------------------------------------------------ #

    @staticmethod
    def _format_email(
        sender: str, date_str: str, subject: str, body: str, attachments: list[str]
    ) -> str:
        lines = []
        if subject:
            lines.append(f"## Temat: {subject}")
            lines.append("")
        if sender:
            lines.append(f"**Nadawca:** {sender}")
        if date_str:
            lines.append(f"**Data:** {date_str}")
        if sender or date_str:
            lines.append("")
        lines.append(body)
        if attachments:
            lines.append("")
            lines.append("### Załączniki")
            for name in attachments:
                lines.append(f"- `{name}`")
        return "\n".join(lines)
