"""Converter worker — converts FileItems to Markdown using the converters package."""

import shutil
import logging
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from PyQt6.QtCore import QThread, pyqtSignal

from app.models.file_item import FileItem, FileType
from app.utils.markdown_gen import generate_markdown
from app.utils.metadata import extract_metadata
from app.utils.change_detection import has_file_changed
from app.utils.hash_utils import file_sha256
from app.utils.moc import generate_moc_notes as _gen_moc_notes
from app.converters.registry import get_converter

logger = logging.getLogger(__name__)

MAX_WORKERS = max(2, (__import__("os").cpu_count() or 4) - 1)


class ConverterThread(QThread):
    progress = pyqtSignal(int, int, str)       # current, total, message
    log = pyqtSignal(str, str)                 # message, level (info/warn/error)
    attachment_extracted = pyqtSignal(int, str)  # count, source_name
    finished = pyqtSignal()
    cancelled = pyqtSignal()

    def __init__(
        self,
        items: list[FileItem],
        source_dir: Path,
        output_dir: Path,
        ocr_lang: str,
        copy_originals: bool,
        update_mode: str,
        tesseract_cmd: str | None,
        user_tags: list[str] | None = None,
        custom_attrs: dict[str, str] | None = None,
        ai_endpoint: str = "",
        ai_key: str = "",
        ai_model: str = "",
        ai_auto_tags: bool = False,
        ai_auto_summary: bool = False,
        ai_max_chars: int = 32_000,
        generate_moc: bool = False,
        folder_tags_enabled: bool = False,
        folder_tags_depth: int = 1,
        template_dir: Path | None = None,
    ):
        super().__init__()
        self.items = items
        self.source_dir = source_dir
        self.output_dir = output_dir
        self.ocr_lang = ocr_lang
        self.copy_originals = copy_originals
        self.update_mode = update_mode
        self.tesseract_cmd = tesseract_cmd
        self.user_tags = user_tags or []
        self.custom_attrs = custom_attrs or {}
        self.ai_auto_tags = ai_auto_tags
        self.ai_auto_summary = ai_auto_summary
        self.ai_max_chars = ai_max_chars
        self.generate_moc = generate_moc
        self.folder_tags_enabled = folder_tags_enabled
        self.folder_tags_depth = folder_tags_depth
        self.template_dir = template_dir
        self._conversion_start_time: float | None = None
        self._error_items: list[tuple[str, str]] = []  # (filename, error)

        # Create LLM client once — it's stateless and thread-safe
        self._llm = None
        if ai_endpoint and (ai_auto_tags or ai_auto_summary):
            from app.utils.llm import LLMClient
            self._llm = LLMClient(
                endpoint=ai_endpoint,
                api_key=ai_key,
                model=ai_model or "gpt-4o",
                max_chars=ai_max_chars,
            )

    # ------------------------------------------------------------------ #
    #  Main loop
    # ------------------------------------------------------------------ #

    def run(self):
        import time
        self._conversion_start_time = time.time()
        self._error_items = []

        total = len(self.items)
        completed = 0

        # DPI for full conversion (higher than preview)
        converter_kwargs = dict(
            ocr_lang=self.ocr_lang,
            tesseract_cmd=self.tesseract_cmd,
            dpi=300,
        )

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {}
            for item in self.items:
                if not item.supported:
                    self.log.emit(f"POMINIĘTO {item.source_path.name}: nieobsługiwany format", "warn")
                    continue
                future = executor.submit(self._convert_item, item, converter_kwargs)
                futures[future] = item

            for future in as_completed(futures):
                if self.isInterruptionRequested():
                    executor.shutdown(wait=False, cancel_futures=True)
                    self.cancelled.emit()
                    return

                item = futures[future]
                completed += 1
                try:
                    future.result()
                    item.converted = True
                except Exception as e:
                    item.error = str(e)
                    self._error_items.append((item.source_path.name, str(e)))
                    self.log.emit(f"BŁĄD {item.source_path.name}: {e}", "error")
                    logger.error("Conversion error: %s — %s", item.source_path, e)

                self.progress.emit(completed, total, item.source_path.name)

        # Generate MOC index notes after all items are converted
        if self.generate_moc and not self.isInterruptionRequested():
            try:
                self._generate_moc_notes()
            except Exception as e:
                self.log.emit(f"Błąd generowania MOC: {e}", "warn")
                logger.warning("MOC generation error: %s", e)

        # Generate conversion report
        try:
            self._write_conversion_report(start_time=self._conversion_start_time or 0)
        except Exception as e:
            self.log.emit(f"Błąd generowania raportu: {e}", "warn")

        self.finished.emit()

    # ------------------------------------------------------------------ #
    #  Path helpers
    # ------------------------------------------------------------------ #

    def _rel(self, path: Path) -> Path:
        return path.relative_to(self.source_dir)

    def _md_path(self, item: FileItem) -> Path:
        rel = self._rel(item.source_path).with_suffix(".md")
        return self.output_dir / rel

    def _attachment_path(self, item: FileItem) -> Path | None:
        if not self.copy_originals:
            return None
        rel = self._rel(item.source_path)
        return self.output_dir / "_attachments" / rel

    def _attachment_rel_str(self, item: FileItem) -> str | None:
        if not self.copy_originals:
            return None
        rel = self._rel(item.source_path)
        return "_attachments/" + rel.as_posix()

    def _attachments_dir(self, item: FileItem) -> Path:
        """Folder for extracted embedded images."""
        rel = self._rel(item.source_path)
        return self.output_dir / "_attachments" / rel.parent

    def _copy_original(self, item: FileItem):
        dest = self._attachment_path(item)
        if dest is None:
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.copy2(item.source_path, dest)

    # ------------------------------------------------------------------ #
    #  Per-item dispatch (uses converters package)
    # ------------------------------------------------------------------ #

    def _convert_item(self, item: FileItem, converter_kwargs: dict):
        if item.file_type == FileType.OTHER:
            if self.copy_originals:
                self._copy_original(item)
            return

        if item.file_type == FileType.OLD_DOC:
            self.log.emit(
                f"POMINIĘTO {item.source_path.name}: {item.error}", "warn"
            )
            self._error_items.append((item.source_path.name, item.error))
            return

        # Get the appropriate converter
        converter = get_converter(item.file_type, **converter_kwargs)
        if converter is None:
            self.log.emit(
                f"POMINIĘTO {item.source_path.name}: brak konwertera", "warn"
            )
            return

        # Convert
        result = converter.convert(item)

        # Extract embedded images from DOCX/PPTX/PDF
        embedded = self._extract_embedded(item)
        if embedded:
            self.attachment_extracted.emit(len(embedded), item.source_path.name)

        # Write markdown
        self._enrich_and_write(item, result.content, ocr_used=result.ocr_used,
                               pages=result.pages, embedded_images=embedded)

        # Copy original to attachments
        if self.copy_originals:
            self._copy_original(item)

    # ------------------------------------------------------------------ #
    #  Change detection
    # ------------------------------------------------------------------ #

    def _has_changed(self, item: FileItem) -> bool:
        """Return True if the source file is newer/different than the existing .md."""
        return has_file_changed(item.source_path, self._md_path(item))

    # ------------------------------------------------------------------ #
    #  Enrich & write
    # ------------------------------------------------------------------ #

    def _enrich_and_write(self, item: FileItem, content: str, ocr_used: bool, pages: int,
                          embedded_images: list[str] | None = None):
        source_meta = extract_metadata(item.source_path, item.file_type.value)

        ai_tags: list[str] = []
        summary = ""

        if self._llm and self._should_use_llm(content):
            if self.ai_auto_tags:
                try:
                    ai_tags = self._llm.generate_tags(content)
                    if ai_tags:
                        self.log.emit(
                            f"Tagi AI ({item.source_path.name}): {', '.join(ai_tags)}", "info"
                        )
                except Exception as e:
                    self.log.emit(f"Błąd generowania tagów: {e}", "warn")
                    logger.warning("Tag generation error: %s", e)

            if self.ai_auto_summary:
                try:
                    summary = self._llm.generate_summary(content)
                except Exception as e:
                    self.log.emit(f"Błąd generowania podsumowania: {e}", "warn")
                    logger.warning("Summary generation error: %s", e)

        # Folder-based tags
        folder_tags: list[str] = []
        if self.folder_tags_enabled:
            try:
                rel = self._rel(item.source_path)
                parts = rel.parent.parts[:self.folder_tags_depth]
                folder_tags = [p.lower().replace(" ", "_") for p in parts if p]
            except Exception:
                pass

        all_tags = folder_tags + list(self.user_tags)
        for t in ai_tags:
            if t.lower() not in {x.lower() for x in all_tags}:
                all_tags.append(t)

        source_mtime = datetime.fromtimestamp(
            item.source_path.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        source_hash = file_sha256(item.source_path)

        self._write_md(
            item, content, ocr_used=ocr_used, pages=pages,
            tags=all_tags, metadata=source_meta, custom_attrs=self.custom_attrs,
            summary=summary, source_mtime=source_mtime, source_hash=source_hash,
            embedded_images=embedded_images,
        )

    def _write_md(
        self, item: FileItem, content: str, ocr_used: bool, pages: int,
        tags: list[str] | None = None,
        metadata: dict[str, str] | None = None,
        custom_attrs: dict[str, str] | None = None,
        summary: str = "",
        source_mtime: str = "",
        source_hash: str = "",
        embedded_images: list[str] | None = None,
    ):
        md_path = self._md_path(item)

        if self.update_mode == "changed_only":
            if not self._has_changed(item):
                self.log.emit(f"POMINIĘTO (bez zmian) {item.source_path.name}", "info")
                return
        elif self.update_mode == "skip" and md_path.exists():
            self.log.emit(f"POMINIĘTO {item.source_path.name}", "warn")
            return

        md_path.parent.mkdir(parents=True, exist_ok=True)
        title = item.source_path.stem
        source_rel = self._rel(item.source_path).as_posix()
        att_rel = self._attachment_rel_str(item)

        body = content.strip() if content.strip() else "*Brak treści tekstowej.*"
        if embedded_images:
            image_links = "\n\n".join(f"![[{ref}]]" for ref in embedded_images)
            body += f"\n\n## Osadzone obrazy\n\n{image_links}"

        # Try loading a template
        from app.utils.templates import load_template, render_template

        template = load_template(item.file_type.value, self.output_dir, self.template_dir)

        if template:
            # Render template with variables
            all_tags_str = ", ".join(f'"{t}"' for t in (tags or []))
            metadata_str = "\n".join(f"  {k}: \"{v}\"" for k, v in (metadata or {}).items())
            custom_str = "\n".join(f"  {k}: \"{v}\"" for k, v in (custom_attrs or {}).items())

            variables = {
                "title": title,
                "source": source_rel,
                "date": datetime.now(timezone.utc).isoformat()[:10],
                "file_type": item.file_type.value,
                "pages": str(pages),
                "ocr": "true" if ocr_used else "false",
                "large_format": "true" if item.is_large_format else "false",
                "tags": all_tags_str,
                "summary": summary or "",
                "metadata": metadata_str,
                "custom": custom_str,
                "content": body,
                "attachment": att_rel or "",
            }
            # Per-key metadata and custom attribute placeholders
            for k, v in (metadata or {}).items():
                variables[f"metadata.{k}"] = v
            for k, v in (custom_attrs or {}).items():
                variables[f"custom.{k}"] = v
            md = render_template(template, variables)
        else:
            # Fall back to built-in generate_markdown
            md = generate_markdown(
                title=title,
                source_rel=source_rel,
                file_type=item.file_type.value,
                pages=pages,
                ocr_used=ocr_used,
                large_format=item.is_large_format,
                attachment_rel=att_rel,
                content=body,
                tags=tags,
                metadata=metadata,
                custom_attrs=custom_attrs,
                summary=summary,
                source_mtime=source_mtime,
                source_hash=source_hash,
            )
        md_path.write_text(md, encoding="utf-8")
        self.log.emit(f"OK  {item.source_path.name}", "info")
        logger.info("Converted: %s", item.source_path)

    # ------------------------------------------------------------------ #
    #  Embedded image extraction
    # ------------------------------------------------------------------ #

    def _extract_embedded(self, item: FileItem) -> list[str]:
        """Extract embedded images and return relative paths for ![[...]] embeds."""
        from app.utils.extract_attachments import (
            extract_from_docx, extract_from_pptx, extract_from_pdf,
        )
        att_dir = self._attachments_dir(item)
        try:
            if item.file_type == FileType.DOCX:
                return extract_from_docx(item.source_path, att_dir)
            elif item.file_type == FileType.PPTX:
                return extract_from_pptx(item.source_path, att_dir)
            elif item.file_type in (FileType.PDF_TEXT, FileType.PDF_SCAN):
                return extract_from_pdf(item.source_path, att_dir)
        except Exception as e:
            self.log.emit(f"Błąd wydobywania obrazów z {item.source_path.name}: {e}", "warn")
            logger.warning("Embedded image extraction error: %s — %s", item.source_path, e)
        return []

    # ------------------------------------------------------------------ #
    #  MOC generation
    # ------------------------------------------------------------------ #

    def _generate_moc_notes(self):
        """Generate _index.md MOC notes for each folder in the output directory."""
        _gen_moc_notes(
            self.output_dir,
            log_callback=self.log.emit,
        )

    # ------------------------------------------------------------------ #
    #  Conversion report
    # ------------------------------------------------------------------ #

    def _write_conversion_report(self, start_time: float):
        """Write _conversion_report.md to the output directory."""
        import time
        elapsed = time.time() - start_time
        elapsed_str = f"{int(elapsed // 60)}m {int(elapsed % 60)}s"

        ok_count = sum(1 for i in self.items if i.converted and not i.error)
        skipped_count = sum(1 for i in self.items if not i.converted and not i.error)
        error_count = len(self._error_items)

        lines = [
            "# Raport konwersji",
            "",
            f"**Data:** {datetime.now(timezone.utc).isoformat()}",
            f"**Folder źródłowy:** {self.source_dir}",
            f"**Folder wyjściowy:** {self.output_dir}",
            "",
            "| Status | Liczba |",
            "|--------|--------|",
            f"| ✅ Skonwertowane | {ok_count} |",
            f"| ⏭️ Pominięte | {skipped_count} |",
            f"| ❌ Błędy | {error_count} |",
            f"| **Razem** | **{len(self.items)}** |",
            "",
            f"**Czas konwersji:** {elapsed_str}",
            f"**Język OCR:** {self.ocr_lang}",
            "",
        ]

        if self._error_items:
            lines.append("## Błędy")
            lines.append("")
            for fname, err in self._error_items:
                lines.append(f"- `{fname}` — {err}")

        report_path = self.output_dir / "_conversion_report.md"
        report_path.write_text("\n".join(lines), encoding="utf-8")
        self.log.emit(f"Raport  {report_path.relative_to(self.output_dir)}", "info")

    # ------------------------------------------------------------------ #
    #  Helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _should_use_llm(content: str) -> bool:
        stripped = content.strip()
        if not stripped:
            return False
        if stripped == "*Brak treści tekstowej.*":
            return False
        if stripped.startswith("[Błąd"):
            return False
        if len(stripped) < 30:
            return False
        return True
