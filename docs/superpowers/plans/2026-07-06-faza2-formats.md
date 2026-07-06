# Faza 2 – Nowe formaty + rozszerzenia Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add email (.eml/.msg) and ODF (.odt/.ods/.odp) converters, folder-based tags, conversion report, "Open in Obsidian" button, and a user-customizable template system.

**Architecture:** Two new converter classes in `app/converters/` (EmailConverter, LibreOfficeConverter) following the Phase 0 BaseConverter pattern. UI additions in SetupTab (folder tags, template folder) and ProgressTab (Obsidian button). Template engine with `{{placeholder}}` substitution in `app/utils/templates.py`.

**Tech Stack:** Python 3.14+, PyQt6, `email` (stdlib), `extract-msg` (optional), LibreOffice headless (subprocess), existing converters infrastructure.

## Global Constraints

- Python 3.14+ required (type hint syntax `str | None`, `list[str]`)
- No mandatory new pip dependencies — `extract-msg` is optional (graceful error if missing)
- LibreOffice is optional — graceful error if `soffice` not in PATH
- Backward compatible: existing QSettings keys and FileTypes unchanged
- Follow existing converter pattern: subclass `BaseConverter`, implement `convert(item) -> ConvertResult`
- Follow existing UI patterns in SetupTab and ProgressTab

---

### Task 1: EmailConverter (.eml + .msg) + FileType.EMAIL + scanner

**Files:**
- Create: `app/converters/email.py`
- Modify: `app/models/file_item.py` — add `EMAIL = "email"` to FileType enum
- Modify: `app/workers/scanner.py` — add `.eml`, `.msg` extensions
- Modify: `app/converters/registry.py` — add `FileType.EMAIL: EmailConverter`
- Modify: `app/tabs/progress_tab.py` — add `"E-mail"` label and color for EMAIL

**Interfaces:**
- Produces: `EmailConverter(BaseConverter)` with `convert(item) -> ConvertResult`
- Produces: `FileType.EMAIL` enum value
- Consumes: `BaseConverter`, `ConvertResult` from Phase 0

- [ ] **Step 1: Add `EMAIL = "email"` to FileType enum in `app/models/file_item.py`**

In the `FileType` enum, add after `EPUB`:
```python
    EMAIL = "email"
```

- [ ] **Step 2: Add scanner extensions in `app/workers/scanner.py`**

Add at module level near other extension sets:
```python
EMAIL_EXTS = {".eml", ".msg"}
```

In `_classify_file`, add before `elif ext in OLD_OFFICE_EXTS`:
```python
        elif ext in EMAIL_EXTS:
            return FileItem(source_path=f, file_type=FileType.EMAIL, size_bytes=size)
```

- [ ] **Step 3: Add EMAIL label and color in `app/tabs/progress_tab.py`**

Add to `FILE_TYPE_LABELS`:
```python
    FileType.EMAIL:     "E-mail",
```

Add to `FILE_TYPE_COLORS`:
```python
    FileType.EMAIL:     "#80cbc4",
```

- [ ] **Step 4: Create `app/converters/email.py`**

```python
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
            attachments = self._extract_eml_attachments(msg, path)

            content = self._format_email(sender, date_str, subject, body, attachments)
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji EML: {e}]", ocr_used=False, pages=1
            )

    @staticmethod
    def _get_body(msg) -> str:
        """Extract text body, preferring plain text over HTML."""
        if msg.is_multipart():
            parts = []
            for part in msg.walk():
                ct = part.get_content_type()
                if ct == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        return payload.decode("utf-8", errors="replace")
                elif ct == "text/html":
                    payload = part.get_payload(decode=True)
                    if payload:
                        html = payload.decode("utf-8", errors="replace")
                        try:
                            from markdownify import markdownify as md
                            parts.append(md(html, heading_style="ATX", strip=["script", "style"]))
                        except Exception:
                            parts.append(html)
            if parts:
                return "\n\n".join(parts)
            return "*Brak treści tekstowej.*"
        else:
            ct = msg.get_content_type()
            payload = msg.get_payload(decode=True)
            if not payload:
                return "*Brak treści tekstowej.*"
            if ct == "text/html":
                try:
                    from markdownify import markdownify as md
                    return md(payload.decode("utf-8", errors="replace"), heading_style="ATX",
                             strip=["script", "style"])
                except Exception:
                    return payload.decode("utf-8", errors="replace")
            return payload.decode("utf-8", errors="replace")

    @staticmethod
    def _extract_eml_attachments(msg, source_path: Path) -> list[str]:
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
```

- [ ] **Step 5: Add EmailConverter to registry in `app/converters/registry.py`**

Add import:
```python
from app.converters.email import EmailConverter
```

Add to `_REGISTRY` dict:
```python
    FileType.EMAIL:    EmailConverter,
```

- [ ] **Step 6: Verify**

```bash
python -c "from app.converters.email import EmailConverter; from app.models.file_item import FileType; print('OK')"
```

- [ ] **Step 7: Commit**

```bash
git add app/converters/email.py app/models/file_item.py app/workers/scanner.py app/converters/registry.py app/tabs/progress_tab.py
git commit -m "feat: add EmailConverter for .eml and .msg files"
```

---

### Task 2: LibreOfficeConverter (.odt/.ods/.odp) + FileTypes + scanner

**Files:**
- Create: `app/converters/odf.py`
- Modify: `app/models/file_item.py` — add ODT, ODS, ODP to FileType enum
- Modify: `app/workers/scanner.py` — add `.odt`, `.ods`, `.odp` extensions
- Modify: `app/converters/registry.py` — add ODT, ODS, ODP entries
- Modify: `app/tabs/progress_tab.py` — add labels and colors

**Interfaces:**
- Produces: `LibreOfficeConverter(BaseConverter)` with `convert(item) -> ConvertResult`
- Produces: `FileType.ODT`, `FileType.ODS`, `FileType.ODP` enum values
- Consumes: `BaseConverter`, `ConvertResult` from Phase 0

- [ ] **Step 1: Add ODT, ODS, ODP to FileType enum in `app/models/file_item.py`**

Add after EMAIL:
```python
    ODT = "odt"
    ODS = "ods"
    ODP = "odp"
```

- [ ] **Step 2: Add scanner extensions in `app/workers/scanner.py`**

Add at module level:
```python
ODF_EXTS = {".odt", ".ods", ".odp"}
```

In `_classify_file`, add after the EMAIL block:
```python
        elif ext in ODF_EXTS:
            ext_map = {".odt": FileType.ODT, ".ods": FileType.ODS, ".odp": FileType.ODP}
            return FileItem(source_path=f, file_type=ext_map.get(ext, FileType.OTHER),
                           size_bytes=size)
```

- [ ] **Step 3: Add ODF labels and colors in `app/tabs/progress_tab.py`**

Add to `FILE_TYPE_LABELS`:
```python
    FileType.ODT:       "ODT",
    FileType.ODS:       "ODS",
    FileType.ODP:       "ODP",
```

Add to `FILE_TYPE_COLORS`:
```python
    FileType.ODT:       "#a5d6a7",
    FileType.ODS:       "#4db6ac",
    FileType.ODP:       "#ffb74d",
```

- [ ] **Step 4: Create `app/converters/odf.py`**

```python
"""ODF converter — .odt, .ods, .odp via LibreOffice headless."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult


class LibreOfficeConverter(BaseConverter):
    """Convert ODF files (.odt, .ods, .odp) using LibreOffice headless."""

    TIMEOUT_S = 60

    def convert(self, item: FileItem) -> ConvertResult:
        # Check if LibreOffice is available
        if not shutil.which("soffice"):
            return ConvertResult(
                content=(
                    "[Błąd: LibreOffice nie został znaleziony. "
                    "Zainstaluj LibreOffice i upewnij się, że 'soffice' jest w PATH.]"
                ),
                ocr_used=False, pages=1,
            )

        ext = item.source_path.suffix.lower()
        if ext == ".odt":
            return self._convert_odt(item.source_path)
        elif ext == ".ods":
            return self._convert_ods(item.source_path)
        elif ext == ".odp":
            return self._convert_odp(item.source_path)
        return ConvertResult(
            content=f"[Nieobsługiwany format ODF: {ext}]", ocr_used=False, pages=1
        )

    # ------------------------------------------------------------------ #
    #  .odt
    # ------------------------------------------------------------------ #

    def _convert_odt(self, path: Path) -> ConvertResult:
        return self._soffice_convert(path, "txt:Text", ".txt")

    # ------------------------------------------------------------------ #
    #  .ods
    # ------------------------------------------------------------------ #

    def _convert_ods(self, path: Path) -> ConvertResult:
        return self._soffice_convert(
            path, 'csv:"Text - txt - csv (StarCalc)"', ".csv"
        )

    # ------------------------------------------------------------------ #
    #  .odp
    # ------------------------------------------------------------------ #

    def _convert_odp(self, path: Path) -> ConvertResult:
        return self._soffice_convert(path, "txt:Text", ".txt")

    # ------------------------------------------------------------------ #
    #  Shared soffice runner
    # ------------------------------------------------------------------ #

    def _soffice_convert(
        self, path: Path, filter_name: str, out_ext: str
    ) -> ConvertResult:
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [
                "soffice",
                "--headless",
                f"--convert-to", filter_name,
                "--outdir", tmp,
                str(path),
            ]
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=self.TIMEOUT_S,
                )
            except subprocess.TimeoutExpired:
                return ConvertResult(
                    content="[Błąd: Konwersja LibreOffice przekroczyła limit czasu (60s).]",
                    ocr_used=False, pages=1,
                )
            except Exception as e:
                return ConvertResult(
                    content=f"[Błąd uruchamiania LibreOffice: {e}]",
                    ocr_used=False, pages=1,
                )

            if result.returncode != 0:
                stderr = result.stderr.strip()[:500] if result.stderr else ""
                return ConvertResult(
                    content=f"[Błąd LibreOffice (kod {result.returncode}): {stderr}]",
                    ocr_used=False, pages=1,
                )

            # Find the output file
            stem = path.stem
            out_file = Path(tmp) / f"{stem}{out_ext}"
            if not out_file.exists():
                # Sometimes LibreOffice uses different naming
                candidates = list(Path(tmp).glob(f"*{out_ext}"))
                if candidates:
                    out_file = candidates[0]
                else:
                    return ConvertResult(
                        content="[Błąd: LibreOffice nie utworzył pliku wynikowego.]",
                        ocr_used=False, pages=1,
                    )

            try:
                content = out_file.read_text(encoding="utf-8", errors="replace")
            except Exception as e:
                return ConvertResult(
                    content=f"[Błąd odczytu pliku wynikowego: {e}]",
                    ocr_used=False, pages=1,
                )

            if not content.strip():
                content = "*Dokument bez zawartości tekstowej.*"

            return ConvertResult(content=content, ocr_used=False, pages=1)
```

- [ ] **Step 5: Add LibreOfficeConverter to registry in `app/converters/registry.py`**

Add import:
```python
from app.converters.odf import LibreOfficeConverter
```

Add to `_REGISTRY` dict:
```python
    FileType.ODT:      LibreOfficeConverter,
    FileType.ODS:      LibreOfficeConverter,
    FileType.ODP:      LibreOfficeConverter,
```

- [ ] **Step 6: Verify**

```bash
python -c "from app.converters.odf import LibreOfficeConverter; from app.models.file_item import FileType; print('OK')"
```

- [ ] **Step 7: Commit**

```bash
git add app/converters/odf.py app/models/file_item.py app/workers/scanner.py app/converters/registry.py app/tabs/progress_tab.py
git commit -m "feat: add LibreOfficeConverter for .odt, .ods, .odp files"
```

---

### Task 3: Tagi z folderów + Raport konwersji

**Files:**
- Modify: `app/tabs/setup_tab.py` — checkbox + spinner for folder tags
- Modify: `app/main_window.py` — pass folder_tags settings to ConverterThread
- Modify: `app/workers/converter.py` — folder tags logic + conversion report generation

**Interfaces:**
- Consumes: `ConverterThread` current constructor, `SetupTab` UI patterns
- Produces: `folder_tags_enabled` (bool), `folder_tags_depth` (int) parameters through to ConverterThread

- [ ] **Step 1: Add folder tags checkbox + spinner to SetupTab**

In `_build_ui()`, inside the tags_group after the custom attributes table, add before the closing of tags_layout:

```python
        # Folder-based tags
        folder_tags_row = QHBoxLayout()
        self.folder_tags_cb = QCheckBox("Dodaj tagi ze ścieżki folderów")
        self.folder_tags_cb.setChecked(False)
        folder_tags_row.addWidget(self.folder_tags_cb)
        folder_tags_row.addWidget(QLabel("Głębokość:"))
        self.folder_tags_depth_spin = QSpinBox()
        self.folder_tags_depth_spin.setRange(1, 10)
        self.folder_tags_depth_spin.setValue(1)
        self.folder_tags_depth_spin.setToolTip(
            "Ile poziomów folderów (od góry) użyć jako tagi.\n"
            "Np. finanse/faktury/2024 → depth=2 → tagi: finanse, faktury"
        )
        folder_tags_row.addWidget(self.folder_tags_depth_spin)
        folder_tags_row.addStretch()
        tags_layout.addLayout(folder_tags_row)
```

- [ ] **Step 2: Add getters in SetupTab**

```python
    def folder_tags_enabled(self) -> bool:
        return self.folder_tags_cb.isChecked()

    def folder_tags_depth(self) -> int:
        return self.folder_tags_depth_spin.value()
```

- [ ] **Step 3: Add settings persistence in SetupTab**

In `_load_settings()`, add:
```python
        self.folder_tags_cb.setChecked(s.value("folder_tags_enabled", "false") == "true")
        self.folder_tags_depth_spin.setValue(int(s.value("folder_tags_depth", "1")))
```

In `_save_settings()`, add:
```python
        s.setValue("folder_tags_enabled", "true" if self.folder_tags_cb.isChecked() else "false")
        s.setValue("folder_tags_depth", str(self.folder_tags_depth_spin.value()))
```

- [ ] **Step 4: Pass folder_tags settings through MainWindow to ConverterThread**

In `main_window.py`, `_on_convert_requested()`, add to ConverterThread constructor args:
```python
            folder_tags_enabled=self.setup_tab.folder_tags_enabled(),
            folder_tags_depth=self.setup_tab.folder_tags_depth(),
```

- [ ] **Step 5: Add folder_tags parameters to ConverterThread.__init__**

In `app/workers/converter.py`, add to `__init__` signature:
```python
        folder_tags_enabled: bool = False,
        folder_tags_depth: int = 1,
```

Add to `__init__` body:
```python
        self.folder_tags_enabled = folder_tags_enabled
        self.folder_tags_depth = folder_tags_depth
```

- [ ] **Step 6: Add folder tags logic in `_enrich_and_write`**

In `_enrich_and_write()`, before the line `all_tags = list(self.user_tags)`:
```python
        # Folder-based tags
        folder_tags: list[str] = []
        if self.folder_tags_enabled:
            try:
                rel = self._rel(item.source_path)
                parts = rel.parent.parts[:self.folder_tags_depth]
                folder_tags = [p.lower().replace(" ", "_") for p in parts if p]
            except Exception:
                pass
```

And change `all_tags = list(self.user_tags)` to:
```python
        all_tags = folder_tags + list(self.user_tags)
```

- [ ] **Step 7: Add conversion report to ConverterThread**

Add to `__init__`:
```python
        self._conversion_start_time: float | None = None
        self._error_items: list[tuple[str, str]] = []  # (filename, error)
```

At the start of `run()`:
```python
        import time
        self._conversion_start_time = time.time()
        self._error_items = []
```

In the error handler inside the as_completed loop, after `item.error = str(e)`:
```python
                    self._error_items.append((item.source_path.name, str(e)))
```

After the MOC generation block in `run()`, add before `self.finished.emit()`:
```python
        # Generate conversion report
        try:
            self._write_conversion_report(start_time=self._conversion_start_time or 0)
        except Exception as e:
            self.log.emit(f"Błąd generowania raportu: {e}", "warn")
```

Add the method:
```python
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
```

- [ ] **Step 8: Verify**

```bash
python -c "from app.workers.converter import ConverterThread; from app.tabs.setup_tab import SetupTab; print('OK')"
```

- [ ] **Step 9: Commit**

```bash
git add app/tabs/setup_tab.py app/main_window.py app/workers/converter.py
git commit -m "feat: add folder-based tags and conversion report"
```

---

### Task 4: Otwórz w Obsidianie

**Files:**
- Modify: `app/tabs/progress_tab.py` — add button and logic

**Interfaces:**
- Consumes: `ProgressTab` current layout, `self._output_dir`
- Produces: Button "Otwórz w Obsidianie" that opens `obsidian://open?vault=...`

- [ ] **Step 1: Add "Open in Obsidian" button to ProgressTab**

In `_build_ui()`, add to `btn_row2` (after the open_output_btn and clear_btn):

```python
        self.obsidian_btn = QPushButton("Otwórz w Obsidianie")
        self.obsidian_btn.setMinimumHeight(36)
        self.obsidian_btn.setEnabled(False)
        self.obsidian_btn.setToolTip("Folder nie jest vaultem Obsidian")
        self.obsidian_btn.clicked.connect(self._open_obsidian)
        btn_row2.addWidget(self.obsidian_btn)
```

- [ ] **Step 2: Add vault detection and open logic**

Add to `set_output_dir`:
```python
    def set_output_dir(self, path: Path | None):
        self._output_dir = path
        self.open_output_btn.setEnabled(path is not None)
        # Check if it's an Obsidian vault
        is_vault = path is not None and (path / ".obsidian").is_dir()
        self.obsidian_btn.setEnabled(is_vault)
        if not is_vault and path is not None:
            self.obsidian_btn.setToolTip("Folder nie jest vaultem Obsidian (brak folderu .obsidian)")
        elif is_vault:
            self.obsidian_btn.setToolTip("")
```

Add method:
```python
    def _open_obsidian(self):
        if not self._output_dir:
            return
        from PyQt6.QtGui import QDesktopServices
        from PyQt6.QtCore import QUrl
        vault_name = self._output_dir.name
        url = f"obsidian://open?vault={vault_name}"
        QDesktopServices.openUrl(QUrl(url))
```

Update `on_conversion_started` to disable the obsidian button:
```python
        self.obsidian_btn.setEnabled(False)
```

Update `on_finished`:
```python
        self.obsidian_btn.setEnabled(
            self._output_dir is not None and (self._output_dir / ".obsidian").is_dir()
        )
```

- [ ] **Step 3: Verify**

```bash
python -c "from app.tabs.progress_tab import ProgressTab; print('OK')"
```

- [ ] **Step 4: Commit**

```bash
git add app/tabs/progress_tab.py
git commit -m "feat: add 'Open in Obsidian' button to ProgressTab"
```

---

### Task 5: System szablonów

**Files:**
- Create: `app/utils/templates.py`
- Modify: `app/tabs/setup_tab.py` — optional template folder selector
- Modify: `app/main_window.py` — pass template_dir to ConverterThread
- Modify: `app/workers/converter.py` — use templates in `_write_md`

**Interfaces:**
- Produces: `load_template(file_type: str, output_dir: Path, custom_dir: Path | None) -> str | None`
- Produces: `render_template(template: str, variables: dict) -> str`
- Consumes: `generate_markdown` (fallback), `ConverterThread._write_md`

- [ ] **Step 1: Create `app/utils/templates.py`**

```python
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

    Args:
        template: Template string with {{key}} placeholders.
        variables: Dict of placeholder → value mappings.

    Returns:
        Rendered string with all placeholders replaced.
    """
    result = template
    for key, value in variables.items():
        placeholder = f"{{{{{key}}}}}"
        result = result.replace(placeholder, str(value))
    return result
```

- [ ] **Step 2: Add template folder selector to SetupTab**

In `_build_ui()`, add after the output folder group:

```python
        # --- Template folder ---
        tmpl_group = QGroupBox("Folder szablonów (opcjonalnie)")
        tmpl_layout = QHBoxLayout(tmpl_group)
        self.tmpl_edit = DropLineEdit()
        self.tmpl_edit.setPlaceholderText(
            "Zostaw puste, aby używać domyślnego formatowania"
        )
        tmpl_btn = QPushButton("Przeglądaj…")
        tmpl_btn.clicked.connect(self._browse_templates)
        tmpl_layout.addWidget(self.tmpl_edit)
        tmpl_layout.addWidget(tmpl_btn)
        layout.addWidget(tmpl_group)
```

Add browse method:
```python
    def _browse_templates(self):
        d = QFileDialog.getExistingDirectory(self, "Wybierz folder z szablonami")
        if d:
            self.tmpl_edit.setText(d)
```

Add getter:
```python
    def template_dir(self) -> Path | None:
        t = self.tmpl_edit.text().strip()
        return Path(t) if t else None
```

Add to `_load_settings()`:
```python
        self.tmpl_edit.setText(s.value("template_dir", ""))
```

Add to `_save_settings()`:
```python
        s.setValue("template_dir", self.tmpl_edit.text().strip())
```

- [ ] **Step 3: Pass template_dir through MainWindow to ConverterThread**

In `main_window.py`, `_on_convert_requested()`, add to ConverterThread constructor args:
```python
            template_dir=self.setup_tab.template_dir(),
```

- [ ] **Step 4: Add template_dir to ConverterThread**

In `__init__` signature:
```python
        template_dir: Path | None = None,
```

In `__init__` body:
```python
        self.template_dir = template_dir
```

- [ ] **Step 5: Use templates in `_write_md`**

At the top of `_write_md`, after computing `att_rel`, replace the `generate_markdown` call with template-aware logic:

```python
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
```

- [ ] **Step 6: Verify**

```bash
python -c "from app.utils.templates import load_template, render_template; print('OK')"
```

- [ ] **Step 7: Commit**

```bash
git add app/utils/templates.py app/tabs/setup_tab.py app/main_window.py app/workers/converter.py
git commit -m "feat: add user-customizable template system for Markdown output"
```

---

### Task 6: Add `extract-msg` to requirements.txt

**Files:**
- Modify: `requirements.txt`

- [ ] **Step 1: Add to requirements.txt**

Append:
```
extract-msg>=0.50.0
```

- [ ] **Step 2: Commit**

```bash
git add requirements.txt
git commit -m "chore: add extract-msg dependency for .msg email support"
```

---

## Execution Order

```
Task 1 (EmailConverter)
  ├─► Task 2 (LibreOfficeConverter) — independent, can run after or parallel
  ├─► Task 3 (folder tags + report)
  ├─► Task 4 (Obsidian button)
  ├─► Task 5 (templates)
  └─► Task 6 (requirements.txt)
```

Tasks 1-2 add new converters (new files, no conflicts with each other).
Tasks 3-5 modify existing files but touch different parts (setup_tab for 3, progress_tab for 4, converter for 3+5, templates.py new for 5).
Tasks 3 and 5 both modify converter.py — run sequentially (3 then 5).
