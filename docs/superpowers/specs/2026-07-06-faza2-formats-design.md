# Faza 2 – Nowe formaty + rozszerzenia (Design Spec)

**Data:** 2026-07-06
**Status:** ✅ zatwierdzone
**Kolejność:** Faza 0 (✅) → Faza 2 → Faza 1 → Faza 3 → Faza 4

---

## Cel

Więcej typów plików i głębsza integracja z Obsidianem. Zadania 2.1-2.6 już zrealizowane — ten dokument obejmuje 2.7-2.12.

---

## Zadania

### 2.7 – .eml / .msg (maile)

**Konwerter:** `app/converters/email.py` — `EmailConverter`

**`.eml`:**
- `email` z Python stdlib, `email.policy.default`
- Wyciąga nagłówki: `From`, `Date`, `Subject`
- Body: preferuje `text/plain`, fallback `text/html` → `markdownify`
- Załączniki: zapisywane do `_attachments/`, linkowane w body jako `![[...]]`

**`.msg` (Outlook):**
- Opcjonalny import `extract-msg` (dodany do `requirements.txt`)
- `extract_msg.Message(path)` → `.sender`, `.date`, `.subject`, `.body`
- Przy braku biblioteki: czytelny błąd "Zainstaluj extract-msg: pip install extract-msg"

**ConvertResult:** `content` = sformatowana treść maila z frontmatterem, `ocr_used=False`, `pages=1`

**Rejestracja:** `FileType.EMAIL` → `EmailConverter`

### 2.8 – .odt / .ods / .odp

**Konwerter:** `app/converters/odf.py` — `LibreOfficeConverter`

- Wywołuje LibreOffice headless przez `subprocess`:
  - `.odt` → `soffice --headless --convert-to txt:"Text" <plik> --outdir <tmp>`
  - `.ods` → `soffice --headless --convert-to csv:"Text - txt - csv (StarCalc)" <plik> --outdir <tmp>`
  - `.odp` → `soffice --headless --convert-to txt:"Text" <plik> --outdir <tmp>`
- Czyta wynikowy plik i zwraca jako content
- Sprawdza `shutil.which("soffice")` — jeśli brak → błąd z komunikatem
- Timeout 60s na proces
- Sprząta pliki tymczasowe

**Rejestracja:** `FileType.ODT`, `FileType.ODS`, `FileType.ODP` → `LibreOfficeConverter`

### 2.9 – Tagi z folderów

**UI:** Checkbox "Dodaj tagi ze ścieżki folderów" + spinner "Głębokość:" w `SetupTab` (grupa "Tagi i atrybuty")

**QSettings:** `folder_tags_enabled` (bool), `folder_tags_depth` (int, domyślnie 1)

**Logika w `ConverterThread._enrich_and_write()`:**
```python
if folder_tags_enabled:
    rel = self._rel(item.source_path)
    parts = rel.parent.parts[:folder_tags_depth]
    folder_tags = [p.lower().replace(" ", "_") for p in parts if p]
    all_tags = folder_tags + all_tags
```

Folder tags są dodawane przed tagami użytkownika i AI.

### 2.10 – Raport konwersji

Po zakończeniu konwersji zapisywany `_conversion_report.md` w katalogu wyjściowym.

**Zawartość:** data, foldery źródłowy/wyjściowy, liczba plików (skonwertowane/pominięte/błędy), czas konwersji, język OCR, lista błędów.

**Generowanie:** w `ConverterThread.run()` po pętli, przed MOC.

### 2.11 – Otwórz w Obsidianie

**UI:** Przycisk "Otwórz w Obsidianie" w `ProgressTab`, pod "Otwórz folder wynikowy".

- Enabled po zakończeniu konwersji
- Sprawdza czy `.obsidian/` istnieje w folderze wyjściowym
- Jeśli nie → przycisk wyszarzony + tooltip "Folder nie jest vaultem Obsidian"
- URL: `obsidian://open?vault=<nazwa_folderu_output>`
- Wywołanie: `QDesktopServices.openUrl(QUrl(url))`

### 2.12 – System szablonów

**Folder:** `_templates/` w katalogu wyjściowym.

**Pliki szablonów:** `pdf_text.md`, `pdf_scan.md`, `image.md`, `docx.md`, `xlsx.md`, `pptx.md`, `email.md`, `default.md`

**Funkcja `load_template(file_type: str, output_dir: Path) -> str | None`** w `app/utils/templates.py`:
- Szuka `{file_type}.md` → `default.md` → None

**Placeholdery:** `{{title}}`, `{{source}}`, `{{date}}`, `{{file_type}}`, `{{pages}}`, `{{ocr}}`, `{{large_format}}`, `{{tags}}`, `{{summary}}`, `{{metadata.key}}`, `{{custom.key}}`, `{{content}}`, `{{attachment}}`

**Integracja:** W `ConverterThread._write_md()` — jeśli szablon istnieje, renderuj go; w przeciwnym razie użyj `generate_markdown()`.

**UI:** `SetupTab` — przycisk "Wybierz folder szablonów" (opcjonalny, obok folderu wyjściowego). Jeśli pusty → używane są szablony z `output_dir/_templates/`.

---

## Pliki do zmiany / utworzenia

| Plik | Akcja |
|------|-------|
| `app/converters/email.py` | NOWY — EmailConverter (.eml + .msg) |
| `app/converters/odf.py` | NOWY — LibreOfficeConverter (.odt/.ods/.odp) |
| `app/converters/registry.py` | MODYFIKUJ — dodaj wpisy EMAIL, ODT, ODS, ODP |
| `app/models/file_item.py` | MODYFIKUJ — dodaj FileType.EMAIL, ODT, ODS, ODP |
| `app/workers/scanner.py` | MODYFIKUJ — dodaj rozszerzenia .eml, .msg, .odt, .ods, .odp |
| `app/workers/converter.py` | MODYFIKUJ — dodaj folder_tags, raport konwersji |
| `app/utils/templates.py` | NOWY — load_template + render_template |
| `app/tabs/setup_tab.py` | MODYFIKUJ — checkbox tagów z folderów + spinner głębokości + przycisk folderu szablonów |
| `app/tabs/progress_tab.py` | MODYFIKUJ — przycisk "Otwórz w Obsidianie" |
| `requirements.txt` | MODYFIKUJ — dodaj `extract-msg` |

---

## Ryzyka

- LibreOffice headless wymaga instalacji — musi być jasno komunikowane użytkownikowi
- `extract-msg` to dodatkowa zależność — ale tylko dla użytkowników z plikami .msg
- Nazwa vaulta do `obsidian://open` musi być poprawnie odkodowana z nazwy folderu
