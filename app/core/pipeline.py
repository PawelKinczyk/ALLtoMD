"""Conversion pipeline — pure Python (zero PyQt6). Usable from CLI and GUI wrappers."""

import re
import shutil
import logging
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable

from app.models.file_item import FileItem, FileType
from app.utils.markdown_gen import generate_markdown, make_title
from app.utils.metadata import extract_metadata
from app.utils.change_detection import has_file_changed
from app.utils.hash_utils import file_sha256
from app.utils.moc import generate_moc_notes as _gen_moc_notes
from app.converters.registry import get_converter

logger = logging.getLogger(__name__)

import os as _os

MAX_WORKERS = max(2, (_os.cpu_count() or 4) - 1)


def _copy_if_changed(src: Path, dest: Path) -> None:
    """Copy *src* to *dest* unless an identical copy (size + mtime) is there.

    copy2 preserves mtime, so a refreshed source is detected on the next run —
    previously a stale original stayed in _attachments/ forever.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        s, d = src.stat(), dest.stat()
        if s.st_size == d.st_size and int(s.st_mtime) == int(d.st_mtime):
            return
    except OSError:
        pass
    shutil.copy2(src, dest)


def _safe_hash(path: Path) -> str:
    try:
        return file_sha256(path)
    except OSError:
        return ""


class ConversionPipeline:
    """Pure-Python conversion pipeline — no Qt signals, uses callbacks instead."""

    def __init__(
        self,
        items: list[FileItem],
        source_dir: Path,
        output_dir: Path,
        ocr_lang: str,
        copy_originals: bool,
        update_mode: str,
        tesseract_cmd: str | None,
        extract_images: bool = True,
        embed_images_inline: bool = True,
        process_pool_xml: bool = False,
        ocr_max_side: int = 4000,
        ocr_psm: int = 0,
        user_tags: list[str] | None = None,
        custom_attrs: dict[str, str] | None = None,
        ai_endpoint: str = "",
        ai_key: str = "",
        ai_model: str = "",
        ai_auto_tags: bool = False,
        ai_auto_summary: bool = False,
        ai_tag_mode: str = "free",
        ai_max_chars: int = 32_000,
        generate_moc: bool = False,
        folder_tags_enabled: bool = False,
        folder_tags_depth: int = 1,
        title_dot_replacement: str = "",
        template_dir: Path | None = None,
        dpi: int = 300,
        track: bool = True,
        override_manual: bool = False,
        # Callbacks (replace Qt signals)
        on_progress: Callable[[int, int, str], None] | None = None,
        on_log: Callable[[str, str], None] | None = None,
        on_attachment: Callable[[int, str], None] | None = None,
        is_cancelled: Callable[[], bool] | None = None,
    ):
        self.items = items
        self.source_dir = source_dir
        self.output_dir = output_dir
        self.ocr_lang = ocr_lang
        self.copy_originals = copy_originals
        self.update_mode = update_mode
        self.tesseract_cmd = tesseract_cmd
        self.extract_images = extract_images
        self.embed_images_inline = embed_images_inline
        self.process_pool_xml = process_pool_xml
        self.ocr_max_side = ocr_max_side
        self.ocr_psm = ocr_psm
        self.user_tags = user_tags or []
        self.custom_attrs = custom_attrs or {}
        self.ai_auto_tags = ai_auto_tags
        self.ai_auto_summary = ai_auto_summary
        self.ai_tag_mode = ai_tag_mode  # "free" | "restrict" | "extend"
        self.ai_max_chars = ai_max_chars
        self.generate_moc = generate_moc
        self.folder_tags_enabled = folder_tags_enabled
        self.folder_tags_depth = folder_tags_depth
        self.title_dot_replacement = title_dot_replacement
        self.template_dir = template_dir
        self.dpi = dpi
        # Vault register (.alltomd/manifest.json) — provenance of every note,
        # used for sync/prune and to protect manually updated notes.
        self.track = track
        self.override_manual = override_manual
        self._manifest = None
        if track:
            from app.core.vault import Manifest
            self._manifest = Manifest.load(output_dir)

        self.on_progress = on_progress or (lambda *a: None)
        self.on_log = on_log or (lambda *a: None)
        self.on_attachment = on_attachment or (lambda *a: None)
        self.is_cancelled = is_cancelled or (lambda: False)

        self._conversion_start_time: float | None = None
        self._error_items: list[tuple[str, str]] = []  # (filename, error)
        # Per-file details filled in by worker threads (dict assignment is
        # atomic under the GIL) — exposed as result["files"] for the CLI.
        self._details: dict[Path, dict] = {}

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
    #  Public API
    # ------------------------------------------------------------------ #

    def execute(self) -> dict:
        """Run the conversion pipeline.

        Returns:
            dict with keys: ok (int), skipped (int), errors (list[(name, err)]),
            files (list[dict] — one entry per processed item: source, output,
            status, file_type, ocr_used, pages, images, tags, summary, error)
        """
        import time

        self._conversion_start_time = time.time()
        self._error_items = []
        self._details = {}
        file_results: list[dict] = []

        total = len(self.items)
        completed = 0
        ok_count = 0
        skipped_count = 0

        converter_kwargs = dict(
            ocr_lang=self.ocr_lang,
            tesseract_cmd=self.tesseract_cmd,
            dpi=self.dpi,
            ocr_max_side=self.ocr_max_side,
            ocr_psm=self.ocr_psm,
        )

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {}
            for item in self.items:
                future = executor.submit(self._convert_item, item, converter_kwargs)
                futures[future] = item

            for future in as_completed(futures):
                if self.is_cancelled():
                    executor.shutdown(wait=False, cancel_futures=True)
                    break

                item = futures[future]
                completed += 1
                error = ""
                try:
                    status = future.result()
                    if status == "converted":
                        ok_count += 1
                        item.converted = True
                    elif status == "reference":
                        ok_count += 1
                        item.converted = True
                    elif status == "skipped":
                        skipped_count += 1
                    # "unsupported" — neither ok nor skipped
                except Exception as e:
                    status = "error"
                    error = str(e)
                    item.error = str(e)
                    self._error_items.append((item.source_path.name, str(e)))
                    self.on_log(f"BŁĄD {item.source_path.name}: {e}", "error")
                    logger.error("Conversion error: %s — %s", item.source_path, e)

                file_results.append(self._file_result(item, status, error))

                self.on_progress(completed, total, item.source_path.name)

        if self._manifest is not None:
            try:
                self._update_manifest(file_results)
            except Exception as e:
                self.on_log(f"Błąd zapisu rejestru vaultu: {e}", "warn")
                logger.warning("Manifest update error: %s", e)

        # Generate MOC index notes after all items are converted
        if self.generate_moc and not self.is_cancelled():
            try:
                self._generate_moc_notes()
            except Exception as e:
                self.on_log(f"Błąd generowania MOC: {e}", "warn")
                logger.warning("MOC generation error: %s", e)

        # Generate conversion report
        try:
            self._write_conversion_report(start_time=self._conversion_start_time or 0)
        except Exception as e:
            self.on_log(f"Błąd generowania raportu: {e}", "warn")

        # Release the process pool once this run is done — it holds OS
        # processes that should not outlive the conversion.
        if self.process_pool_xml:
            try:
                from app.core.xml_workers import shutdown_pool
                shutdown_pool()
            except Exception:
                pass

        file_results.sort(key=lambda r: r["source"])
        return {
            "ok": ok_count,
            "skipped": skipped_count,
            "errors": self._error_items,
            "files": file_results,
        }

    def _update_manifest(self, file_results: list[dict]) -> None:
        """Record provenance of every note written (or confirmed) in this run,
        and move attachments the new version no longer produces to .trash."""
        from app.core.vault import trash_paths

        by_source = {str(it.source_path): it for it in self.items}
        stale: list[str] = []
        for r in file_results:
            item = by_source.get(r["source"])
            if item is None:
                continue
            status = r["status"]
            note_rel = self._md_path(item).relative_to(self.output_dir)
            old = self._manifest.get(note_rel) or {}
            if status in ("converted", "reference"):
                new_att = self._details.get(item.source_path, {}).get("attachments", [])
                stale += [a for a in old.get("attachments", []) if a not in new_att]
            elif status in ("unchanged", "skipped_exists") and (self.output_dir / note_rel).exists():
                # Adopt notes converted before tracking existed; keep known attachments.
                if old and old.get("source") == str(item.source_path):
                    continue
                new_att = old.get("attachments", [])
            else:
                continue
            source = item.source_path
            if item.origin == "inbox":
                # The raw file was moved — the original now lives in _attachments/.
                att = self._attachment_rel_str(item)
                source = self.output_dir / att if att else source
            self._manifest.record(
                note_rel, source=source, origin=item.origin,
                root=None if item.origin != "batch" else self.source_dir.resolve(),
                source_hash=_safe_hash(item.source_path if item.source_path.exists() else source),
                attachments=new_att,
            )
        if stale:
            removed = trash_paths(self.output_dir, sorted(set(stale)))
            if removed:
                self.on_log(f"Przeniesiono {len(removed)} nieaktualnych załączników do .trash", "info")
        self._manifest.save()

    def _file_result(self, item: FileItem, status: str, error: str = "") -> dict:
        """Build the machine-readable per-file entry for ``result["files"]``."""
        details = self._details.get(item.source_path, {})
        md_path = self._md_path(item)
        written = status in ("converted", "reference")
        return {
            "source": str(item.source_path),
            "output": str(md_path) if written or md_path.exists() else None,
            "status": details.get("status", status),
            "file_type": item.file_type.value,
            "ocr_used": details.get("ocr_used", False),
            "pages": details.get("pages"),
            "images": details.get("images", 0),
            "tags": details.get("tags", []),
            "summary": details.get("summary", ""),
            "ai_errors": details.get("ai_errors", []),
            "error": error or details.get("error", ""),
        }

    # ------------------------------------------------------------------ #
    #  Path helpers
    # ------------------------------------------------------------------ #

    def _rel(self, item: FileItem) -> Path:
        """Vault-relative path of the item (with its source file name)."""
        if item.vault_rel is not None:
            return Path(item.vault_rel)
        return item.source_path.relative_to(self.source_dir)

    def _keeps_original(self, item: FileItem) -> bool:
        # Inbox files are *moved* to _attachments/, so the note always links them.
        return self.copy_originals or item.origin == "inbox"

    def _md_path(self, item: FileItem) -> Path:
        rel = self._rel(item).with_suffix(".md")
        return self.output_dir / rel

    def _attachment_path(self, item: FileItem) -> Path | None:
        if not self._keeps_original(item):
            return None
        rel = self._rel(item)
        return self.output_dir / "_attachments" / rel

    def _attachment_rel_str(self, item: FileItem) -> str | None:
        if not self._keeps_original(item):
            return None
        rel = self._rel(item)
        return "_attachments/" + rel.as_posix()

    def _attachments_dir(self, item: FileItem) -> Path:
        rel = self._rel(item)
        return self.output_dir / "_attachments" / rel.parent

    def _copy_original(self, item: FileItem):
        dest = self._attachment_path(item)
        if dest is None:
            return
        _copy_if_changed(item.source_path, dest)

    # ------------------------------------------------------------------ #
    #  Per-item dispatch
    # ------------------------------------------------------------------ #

    def _convert_item(self, item: FileItem, converter_kwargs: dict) -> str:
        """Convert a single file. Returns status: 'converted', 'skipped', or 'unsupported'.

        Skip checks run BEFORE any conversion (OCR/LLM) for performance.
        """
        if item.file_type in (FileType.OTHER, FileType.ARCHIVE):
            return self._create_reference_note(item)

        if item.file_type == FileType.OLD_DOC:
            self.on_log(
                f"POMINIĘTO {item.source_path.name}: {item.error}", "warn"
            )
            self._error_items.append((item.source_path.name, item.error))
            self._details[item.source_path] = {
                "status": "unsupported_legacy", "error": item.error,
            }
            return "skipped"

        # --- Skip checks (before any conversion work — N-06 fix) ---
        md_path = self._md_path(item)
        if self._is_manually_updated(item):
            self.on_log(
                f"POMINIĘTO {item.source_path.name}: notatka zaktualizowana ręcznie "
                "z innego pliku — wersja ze źródła nie nadpisze jej", "warn"
            )
            self._details[item.source_path] = {"status": "kept_manual"}
            return "skipped"
        # Inbox files are always converted: the raw file must leave the vault tree.
        if self.update_mode == "skip" and md_path.exists() and item.origin != "inbox":
            self.on_log(f"POMINIĘTO {item.source_path.name}", "warn")
            self._details[item.source_path] = {"status": "skipped_exists"}
            return "skipped"
        if (self.update_mode == "changed_only" and item.origin != "inbox"
                and not self._has_changed(item)):
            self.on_log(f"POMINIĘTO (bez zmian) {item.source_path.name}", "info")
            self._details[item.source_path] = {"status": "unchanged"}
            return "skipped"

        converter = get_converter(item.file_type, **converter_kwargs)
        if converter is None:
            self.on_log(
                f"POMINIĘTO {item.source_path.name}: brak konwertera", "warn"
            )
            self._details[item.source_path] = {"status": "unsupported"}
            return "unsupported"

        result = self._run_converter(item, converter, converter_kwargs)

        embedded = self._extract_embedded(item) if self.extract_images else []
        # Convert paths from att_dir-relative to output_dir-relative
        if embedded:
            att_dir = self._attachments_dir(item)
            # as_posix: Obsidian links need "/" — str() gave "\\" on Windows.
            embedded = [(att_dir.relative_to(self.output_dir) / p).as_posix() for p in embedded]
            self.on_attachment(len(embedded), item.source_path.name)

        self._enrich_and_write(item, result.content, ocr_used=result.ocr_used,
                               pages=result.pages, embedded_images=embedded)

        if self._keeps_original(item):
            self._copy_original(item)
            att = self._attachment_rel_str(item)
            if att:
                self._details[item.source_path].setdefault("attachments", []).append(att)

        if item.origin == "inbox":
            # The raw file now lives in _attachments/ — take it out of the vault tree.
            try:
                item.source_path.unlink()
            except OSError as e:
                self.on_log(f"Nie usunięto pliku ze skrzynki {item.source_path.name}: {e}", "warn")

        return "converted"

    def _is_manually_updated(self, item: FileItem) -> bool:
        """True if the note was last written from a *different*, manually added
        file (external/inbox) — a folder sync must not revert it."""
        if self._manifest is None or self.override_manual or item.origin != "batch":
            return False
        from app.core.vault import MANUAL_ORIGINS
        entry = self._manifest.get(self._md_path(item).relative_to(self.output_dir))
        return bool(entry and entry.get("origin") in MANUAL_ORIGINS
                    and entry.get("source") != str(item.source_path))

    def _run_converter(self, item: FileItem, converter, converter_kwargs: dict):
        """Run the converter, offloading XML-heavy work to a process pool when enabled.

        DOCX/XLSX/PPTX parsing is pure Python and holds the GIL, so threads do
        not scale it. ``process_pool_xml=True`` dispatches those (above a size
        floor) to ``ProcessPoolExecutor``; everything else runs inline in the
        calling thread. Falls back to in-thread conversion if the pool fails.
        """
        if self.process_pool_xml and self._should_use_process_pool(item):
            try:
                from app.core.xml_workers import get_pool, convert_in_subprocess
                future = get_pool().submit(
                    convert_in_subprocess, item, converter_kwargs
                )
                return future.result()
            except Exception as e:
                logger.warning(
                    "Process-pool conversion failed for %s (%s) — retrying in-thread",
                    item.source_path, e,
                )
        return converter.convert(item)

    @staticmethod
    def _should_use_process_pool(item: FileItem) -> bool:
        from app.core.xml_workers import XML_FILE_TYPES, MIN_PROCESS_BYTES
        if item.file_type not in XML_FILE_TYPES:
            return False
        return (item.size_bytes or 0) >= MIN_PROCESS_BYTES

    def _create_reference_note(self, item: FileItem) -> str:
        """Create a reference note for unsupported binary files (DWG, RVT, etc.).

        The original file is always copied to ``_attachments/`` so the note can
        embed it — without the original, the reference note would be useless.
        """
        # Always copy the original for reference notes (regardless of
        # copy_originals flag) — the file IS the content.
        self._copy_original_always(item)

        md_path = self._md_path(item)
        md_path.parent.mkdir(parents=True, exist_ok=True)

        title = make_title(item.source_path.stem, self.title_dot_replacement)
        source_rel = self._rel(item).as_posix()
        att_rel = self._attachment_rel_str_always(item)

        # Compute depth for relative attachment path
        md_rel = md_path.relative_to(self.output_dir)
        depth = len(md_rel.parent.parts)
        img_prefix = "../" * depth
        if att_rel:
            att_rel = img_prefix + att_rel

        source_mtime = datetime.fromtimestamp(
            item.source_path.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        source_hash = file_sha256(item.source_path)
        source_size = item.source_path.stat().st_size

        # Folder tags
        folder_tags: list[str] = []
        if self.folder_tags_enabled:
            try:
                rel = self._rel(item)
                parts = rel.parent.parts[:self.folder_tags_depth]
                folder_tags = [p.lower().replace(" ", "_") for p in parts if p]
            except Exception:
                pass

        all_tags = folder_tags + list(self.user_tags)

        if item.file_type == FileType.ARCHIVE:
            # List archive contents in the note body
            from app.utils.archive_utils import list_archive_contents
            files = list_archive_contents(item.source_path)
            file_list = "\n".join(f"- `{f}`" for f in files)
            content = (
                f"*Archiwum — plików wewnątrz: {len(files)}*\n\n"
                f"## Zawartość\n\n{file_list}"
            )
            self.on_log(f"ARC  {item.source_path.name} ({len(files)} plików)", "info")
        else:
            content = (
                "*Plik w formacie, który nie podlega konwersji na Markdown. "
                "Załączony w oryginalnym formacie poniżej.*"
            )

        md = generate_markdown(
            title=title,
            source_rel=source_rel,
            file_type=item.file_type.value,
            pages=1,
            ocr_used=False,
            large_format=item.is_large_format,
            attachment_rel=att_rel,
            content=content,
            tags=all_tags,
            metadata={},
            custom_attrs=self.custom_attrs,
            summary="",
            source_mtime=source_mtime,
            source_hash=source_hash,
            source_size=source_size,
        )

        md_path.write_text(md, encoding="utf-8")
        self._details[item.source_path] = {
            "attachments": [self._attachment_rel_str_always(item)],
        }
        self.on_log(f"REF  {item.source_path.name}", "info")
        logger.info("Reference note: %s", item.source_path)

        return "reference"

    def _copy_original_always(self, item: FileItem):
        """Copy source file to _attachments/ — always, ignoring copy_originals flag."""
        rel = self._rel(item)
        dest = self.output_dir / "_attachments" / rel
        _copy_if_changed(item.source_path, dest)

    def _attachment_rel_str_always(self, item: FileItem) -> str:
        """Return vault-relative attachment path — always, ignoring copy_originals flag."""
        rel = self._rel(item)
        return "_attachments/" + rel.as_posix()

    # ------------------------------------------------------------------ #
    #  Change detection
    # ------------------------------------------------------------------ #

    def _has_changed(self, item: FileItem) -> bool:
        return has_file_changed(item.source_path, self._md_path(item))

    # ------------------------------------------------------------------ #
    #  Enrich & write
    # ------------------------------------------------------------------ #

    def _enrich_and_write(self, item: FileItem, content: str, ocr_used: bool,
                          pages: int, embedded_images: list[str] | None = None):
        source_meta = extract_metadata(item.source_path, item.file_type.value)

        ai_tags: list[str] = []
        summary = ""
        ai_errors: list[str] = []

        # "restrict"/"extend" only make sense if there's a tag list to work from —
        # otherwise fall back to free tagging.
        tag_mode = self.ai_tag_mode if self.user_tags else "free"
        tag_selection_used = False

        if self._llm and self._should_use_llm(content):
            if self.ai_auto_tags:
                try:
                    if tag_mode in ("restrict", "extend"):
                        ai_tags = self._llm.generate_tags(
                            content,
                            allowed_tags=self.user_tags,
                            restrict=(tag_mode == "restrict"),
                        )
                        tag_selection_used = True
                    else:
                        ai_tags = self._llm.generate_tags(content)
                    if ai_tags:
                        self.on_log(
                            f"Tagi AI ({item.source_path.name}): {', '.join(ai_tags)}", "info"
                        )
                    elif tag_selection_used:
                        self.on_log(
                            f"Tagi AI ({item.source_path.name}): model nie wybrał "
                            "żadnego z podanej listy — notatka bez tagów", "warn"
                        )
                except Exception as e:
                    ai_errors.append(f"tags: {e}")
                    self.on_log(f"Błąd generowania tagów: {e}", "warn")
                    logger.warning("Tag generation error: %s", e)

            if self.ai_auto_summary:
                try:
                    summary = self._llm.generate_summary(content)
                except Exception as e:
                    ai_errors.append(f"summary: {e}")
                    self.on_log(f"Błąd generowania podsumowania: {e}", "warn")
                    logger.warning("Summary generation error: %s", e)

        folder_tags: list[str] = []
        if self.folder_tags_enabled:
            try:
                rel = self._rel(item)
                parts = rel.parent.parts[:self.folder_tags_depth]
                folder_tags = [p.lower().replace(" ", "_") for p in parts if p]
            except Exception:
                pass

        if tag_selection_used:
            # AI chose which tags apply based on content — don't also force-append
            # the full candidate list.
            all_tags = folder_tags + list(ai_tags)
        else:
            all_tags = folder_tags + list(self.user_tags)
            for t in ai_tags:
                if t.lower() not in {x.lower() for x in all_tags}:
                    all_tags.append(t)

        source_mtime = datetime.fromtimestamp(
            item.source_path.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        source_hash = file_sha256(item.source_path)
        source_size = item.source_path.stat().st_size

        self._details[item.source_path] = {
            "ocr_used": ocr_used,
            "pages": pages,
            "attachments": [Path(p).as_posix() for p in (embedded_images or [])],
            "images": len(embedded_images or []),
            "tags": all_tags,
            "summary": summary,
            "ai_errors": ai_errors,
        }

        self._write_md(
            item, content, ocr_used=ocr_used, pages=pages,
            tags=all_tags, metadata=source_meta, custom_attrs=self.custom_attrs,
            summary=summary, source_mtime=source_mtime, source_hash=source_hash,
            source_size=source_size,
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
        source_size: int = 0,
        embedded_images: list[str] | None = None,
    ) -> None:
        """Write final .md file. Skip logic has already been evaluated in _convert_item."""
        md_path = self._md_path(item)

        md_path.parent.mkdir(parents=True, exist_ok=True)
        title = make_title(item.source_path.stem, self.title_dot_replacement)
        source_rel = self._rel(item).as_posix()
        att_rel = self._attachment_rel_str(item)

        # Compute depth of the .md file relative to output_dir
        # 0 = file directly in output_dir, 1 = one level deep, etc.
        md_rel = md_path.relative_to(self.output_dir)
        depth = len(md_rel.parent.parts)
        img_prefix = "../" * depth

        body = content.strip() if content.strip() else "*Brak treści tekstowej.*"

        # Replace inline image placeholders with actual ![[...]] links
        if embedded_images and self.embed_images_inline:
            body = self._resolve_image_placeholders(
                body, embedded_images, img_prefix
            )
        elif embedded_images:
            # Images extracted but inline placement disabled — drop the
            # markers and collect every image in a trailing section instead.
            body = self._strip_image_placeholders(body)
            body = self._append_images_section(body, embedded_images, img_prefix)
        else:
            body = self._strip_image_placeholders(body)

        # Adjust attachment link to be relative to the .md file
        if att_rel:
            att_rel = img_prefix + att_rel

        from app.utils.templates import load_template, render_template

        template = load_template(item.file_type.value, self.output_dir, self.template_dir)

        if template:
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
                "source_mtime": source_mtime or "",
                "source_hash": source_hash or "",
                "source_size": str(source_size) if source_size else "",
            }
            for k, v in (metadata or {}).items():
                variables[f"metadata.{k}"] = v
            for k, v in (custom_attrs or {}).items():
                variables[f"custom.{k}"] = v
            md = render_template(template, variables)
        else:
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
                source_size=source_size,
            )
        md_path.write_text(md, encoding="utf-8")
        self.on_log(f"OK  {item.source_path.name}", "info")
        logger.info("Converted: %s", item.source_path)

    @staticmethod
    def _strip_image_placeholders(body: str) -> str:
        """Remove [IMG_IDX:N] / [IMG_PAGE_IMG:N] markers when image
        extraction is disabled — no attachment exists for them to link to."""
        body = re.sub(r'\[IMG_IDX:\d+\]\n*', '', body)
        body = re.sub(r'\[IMG_PAGE_IMG:\d+\]\n*', '', body)
        return re.sub(r'\n{3,}', '\n\n', body)

    @staticmethod
    def _append_images_section(
        body: str, embedded_images: list[str], img_prefix: str
    ) -> str:
        """Append every embedded image as a trailing "Osadzone obrazy" section.

        Used when ``embed_images_inline`` is disabled — images are still
        extracted to ``_attachments/`` but kept out of the original text flow.
        """
        image_links = "\n\n".join(
            f"![[{img_prefix}{img}]]" for img in embedded_images
        )
        body += f"\n\n## Osadzone obrazy\n\n{image_links}"
        return body

    @staticmethod
    def _resolve_image_placeholders(
        body: str, embedded_images: list[str], img_prefix: str
    ) -> str:
        """Replace [IMG_IDX:N] and [IMG_PAGE_IMG:N] with ![[path]] links.

        - [IMG_IDX:N] maps directly to embedded_images[N] (DOCX, PPTX).
        - [IMG_PAGE_IMG:N] consumes images from the list in order (PDF).
        - Any embedded images not referenced by a placeholder are appended
          in a trailing "Osadzone obrazy" section so nothing is lost.
        """
        idx_markers = [
            (m.start(), int(m.group(1)))
            for m in re.finditer(r'\[IMG_IDX:(\d+)\]', body)
        ]
        page_markers = [
            (m.start(), int(m.group(1)))
            for m in re.finditer(r'\[IMG_PAGE_IMG:(\d+)\]', body)
        ]

        used_indices: set[int] = set()

        if idx_markers:
            used_indices = {idx for _, idx in idx_markers}

            def _replace_idx(match: re.Match) -> str:
                i = int(match.group(1))
                if 0 <= i < len(embedded_images):
                    return f"![[{img_prefix}{embedded_images[i]}]]"
                return match.group(0)

            body = re.sub(r'\[IMG_IDX:(\d+)\]', _replace_idx, body)

            remaining = [
                img for i, img in enumerate(embedded_images)
                if i not in used_indices
            ]

        elif page_markers:
            consumed: int = 0

            def _replace_page(match: re.Match) -> str:
                nonlocal consumed
                if consumed < len(embedded_images):
                    img = embedded_images[consumed]
                    consumed += 1
                    return f"![[{img_prefix}{img}]]"
                return match.group(0)

            body = re.sub(r'\[IMG_PAGE_IMG:\d+\]', _replace_page, body)
            remaining = embedded_images[consumed:]

        else:
            remaining = list(embedded_images)

        if remaining:
            body = ConversionPipeline._append_images_section(
                body, remaining, img_prefix
            )

        return body

    # ------------------------------------------------------------------ #
    #  Embedded image extraction
    # ------------------------------------------------------------------ #

    def _extract_embedded(self, item: FileItem) -> list[str]:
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
            self.on_log(f"Błąd wydobywania obrazów z {item.source_path.name}: {e}", "warn")
            logger.warning("Embedded image extraction error: %s — %s", item.source_path, e)
        return []

    # ------------------------------------------------------------------ #
    #  MOC generation
    # ------------------------------------------------------------------ #

    def _generate_moc_notes(self):
        _gen_moc_notes(self.output_dir, log_callback=self.on_log)

    # ------------------------------------------------------------------ #
    #  Conversion report
    # ------------------------------------------------------------------ #

    def _write_conversion_report(self, start_time: float):
        import time
        elapsed = time.time() - start_time
        elapsed_str = f"{int(elapsed // 60)}m {int(elapsed % 60)}s"

        ok_count = sum(1 for i in self.items if i.converted and not i.error)
        skipped_count = sum(1 for i in self.items if not i.converted and not i.error and i.file_type not in (FileType.OLD_DOC,))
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
        self.on_log(f"Raport  {report_path.relative_to(self.output_dir)}", "info")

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
        if stripped.startswith("[Błąd") or stripped.startswith("[OCR błąd"):
            return False
        if len(stripped) < 30:
            return False
        return True
