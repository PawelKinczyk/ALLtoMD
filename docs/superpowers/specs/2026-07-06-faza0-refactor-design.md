# Faza 0 – Refaktor (Design Spec)

**Data:** 2026-07-06
**Status:** ✅ zatwierdzone
**Kolejność realizacji:** Faza 0 → Faza 2 → Faza 1 → Faza 3 → Faza 4

---

## Cel

Usunięcie duplikacji kodu, przygotowanie architektury pod nowe funkcje (Fazy 2-4).

---

## Zadania

### 0.1 – Wydzielenie konwerterów do osobnych klas

**Nowy pakiet:** `app/converters/`

```
app/converters/
├── __init__.py
├── base.py              # BaseConverter – klasa bazowa
├── pdf.py               # PdfConverter
├── image.py             # ImageConverter + HeicConverter
├── docx.py              # DocxConverter
├── xlsx.py              # XlsxConverter
├── pptx.py              # PptxConverter
├── text.py              # TextConverter (TXT, MD, CSV, HTML, RTF, EPUB)
└── registry.py          # get_converter(file_type, **kwargs) → BaseConverter
```

**`ConvertResult`** — dataclass zwracana przez każdy konwerter:
```python
@dataclass
class ConvertResult:
    content: str
    ocr_used: bool = False
    pages: int = 1
    embedded_images: list[str] = field(default_factory=list)
```

**`BaseConverter`** — klasa bazowa:
- `__init__(ocr_lang, tesseract_cmd, dpi=300)` — wspólne zależności
- `_ocr(img) → str` — helper do OCR (woła `ocr_image`)
- `_join_pages(sections) → str` — wspólne łączenie stron
- `_needs_title_block_crop(item) → bool` — logika przycinania rysunków
- `convert(item: FileItem) → ConvertResult` — **abstrakcyjna**, implementowana per format

**`registry.py`:**
- `get_converter(file_type: FileType, **kwargs) → BaseConverter`
- Mapuje `FileType` na klasę konwertera, tworzy instancję z `**kwargs`

**Konwertery per format:**
- `PdfConverter` — logika z `_convert_pdf` (linie 362-401 converter.py)
- `ImageConverter` — logika z `_convert_image` (linie 407-417)
- `HeicConverter` — logika z `_convert_heic` (linie 419-426)
- `DocxConverter` — logika z `_convert_docx` (linie 432-472)
- `XlsxConverter` — logika z `_convert_xlsx` (linie 502-521)
- `PptxConverter` — logika z `_convert_pptx` (linie 527-577)
- `TextConverter` — logika z `_convert_text`, `_convert_csv`, `_convert_html`, `_convert_rtf`, `_convert_epub` (linie 583-671)

### 0.2 – Użycie konwerterów w ConverterThread i PreviewWorker

**Przed:** ConverterThread i PreviewWorker mają własne, zduplikowane metody konwersji (~400 linii duplikacji).

**Po:** Oba używają tych samych klas z `app/converters/`:

```python
# ConverterThread – konwersja pelna
converter = get_converter(item.file_type, ocr_lang=..., tesseract_cmd=..., dpi=300)
result = converter.convert(item)

# PreviewWorker – podgląd (mniejsze DPI, limit stron)
converter = get_converter(item.file_type, ocr_lang=..., tesseract_cmd=..., dpi=200)
result = converter.convert(item)
```

PreviewWorker przekazuje do PdfConverter parametr `preview=True` (lub `max_pages=5`), który ogranicza liczbę renderowanych stron.

**Efekt:** ~400 linii mniej, jedna implementacja na format, łatwe dodawanie nowych formatów w Fazie 2.

### 0.3 – Wydzielenie MOC generation do osobnego modułu

**Nowy plik:** `app/utils/moc.py`

```python
def generate_moc_notes(output_dir: Path, log_callback: Callable[[str, str], None] | None = None) -> None:
    """Generate _index.md MOC notes for each folder in the output directory."""
```

- Przeniesiona logika z `ConverterThread._generate_moc_notes()` (linie 677-723)
- Przyjmuje callback do logowania zamiast emisji sygnału Qt
- Czysta funkcja — używalna zarówno z ConverterThread, jak i przyszłego trybu CLI

### 0.4 – Wydzielenie change detection

**Nowy plik:** `app/utils/change_detection.py`

```python
def has_file_changed(source_path: Path, md_path: Path) -> bool:
    """Return True if source file is newer/different than the existing .md."""
```

- Przeniesiona logika z `ConverterThread._has_changed()` (linie 155-186)
- Porównuje `source_mtime` i `source_hash` we frontmatterze
- Czysta funkcja, bezstanowa

### 0.5 – MAX_WORKERS dynamiczny

```python
# converter.py
import os
MAX_WORKERS = max(2, (os.cpu_count() or 4) - 1)
```

- Zostawia 1 rdzeń dla UI
- Minimum 2 wątki
- Jeśli `os.cpu_count()` zwróci None → fallback 4

### 0.6 – Obsługa zamknięcia podczas konwersji

Nadpisanie `closeEvent` w `MainWindow`:

```python
def closeEvent(self, event):
    if self._converter and self._converter.isRunning():
        answer = QMessageBox.question(
            self, "Konwersja w toku",
            "Konwersja jest w toku. Czy na pewno chcesz przerwać i zamknąć aplikację?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._converter.requestInterruption()
            self._converter.wait(3000)
            event.accept()
        else:
            event.ignore()
    else:
        event.accept()
```

### 0.7 – Logowanie do pliku

```python
# main_window.py – przy starcie aplikacji
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("alltomd.log", encoding="utf-8"),
        logging.StreamHandler(),  # też na stdout
    ],
)
```

- Logi z timestampem i poziomem
- Równolegle do sygnału `log` w UI (logi idą zarówno do pliku, jak i do QTextEdit)
- Plik `alltomd.log` w CWD (obok exe lub w folderze projektu)

### 0.8 – Zabezpieczenie klucza API

**Nowy plik:** `app/utils/crypto.py`

```python
import base64
import hashlib
import platform

def _machine_key() -> bytes:
    """Derive a 32-byte key from machine identity."""
    raw = platform.node() or "alltomd"
    return hashlib.sha256(raw.encode()).digest()

def encrypt_api_key(plain: str) -> str:
    """Encrypt API key with XOR + base64. Returns 'v1:<base64>'."""
    key = _machine_key()
    plain_bytes = plain.encode("utf-8")
    encrypted = bytes(p ^ key[i % len(key)] for i, p in enumerate(plain_bytes))
    return "v1:" + base64.urlsafe_b64encode(encrypted).decode()

def decrypt_api_key(encrypted: str) -> str:
    """Decrypt API key. Handles legacy plaintext (no 'v1:' prefix)."""
    if not encrypted.startswith("v1:"):
        return encrypted  # legacy plain text
    encrypted_bytes = base64.urlsafe_b64decode(encrypted[3:])
    key = _machine_key()
    decrypted = bytes(b ^ key[i % len(key)] for i, b in enumerate(encrypted_bytes))
    return decrypted.decode("utf-8")
```

- `setup_tab.py` woła `encrypt_api_key()` przy zapisie, `decrypt_api_key()` przy odczycie
- Prefiks `v1:` dla wersjonowania — jeśli brak, traktujemy jako legacy plain text
- Brak zewnętrznych zależności (tylko stdlib)

### 0.9 – Skaner równoległy

```python
# scanner.py
from concurrent.futures import ThreadPoolExecutor, as_completed

class ScannerThread(QThread):
    def run(self):
        items = []
        files = [f for f in self.source_dir.rglob("*") if f.is_file()]
        total = len(files)

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {executor.submit(self._classify_file, f): f for f in files}
            completed = 0
            for future in as_completed(futures):
                if self.isInterruptionRequested():
                    executor.shutdown(wait=False, cancel_futures=True)
                    self.cancelled.emit()
                    return
                completed += 1
                self.progress.emit(f"Skanowanie: {completed}/{total}")
                result = future.result()
                if result:
                    items.append(result)

        # Sort items by source path to maintain deterministic order
        items.sort(key=lambda x: x.source_path)
        self.finished.emit(items)
```

- `_classify_file(f)` — wyodrębniona wersja `_classify` dla pojedynczego pliku
- Równoległa klasyfikacja (I/O-bound), PyMuPDF thread-safe dla różnych plików
- Zachowana kolejność wyjściowa (sortowanie po ścieżce)
- Obsługa przerwania (cancel futures)

---

## Diagram zależności

```
app/converters/base.py  ◄──  app/converters/pdf.py, docx.py, ...
         ▲
         │
    ┌────┴────────────┐
    │                  │
ConverterThread    PreviewWorker
    │                  │
    ├── app/utils/moc.py
    ├── app/utils/change_detection.py
    ├── app/utils/crypto.py
    └── app/utils/markdown_gen.py
```

---

## Pliki do zmiany / utworzenia

| Plik | Akcja |
|------|-------|
| `app/converters/__init__.py` | NOWY |
| `app/converters/base.py` | NOWY |
| `app/converters/pdf.py` | NOWY |
| `app/converters/image.py` | NOWY |
| `app/converters/docx.py` | NOWY |
| `app/converters/xlsx.py` | NOWY |
| `app/converters/pptx.py` | NOWY |
| `app/converters/text.py` | NOWY |
| `app/converters/registry.py` | NOWY |
| `app/utils/moc.py` | NOWY |
| `app/utils/change_detection.py` | NOWY |
| `app/utils/crypto.py` | NOWY |
| `app/workers/converter.py` | MODYFIKUJ — używa konwerterów, usuwa methods |
| `app/workers/preview_worker.py` | MODYFIKUJ — używa konwerterów, usuwa duplikację |
| `app/workers/scanner.py` | MODYFIKUJ — równoległy |
| `app/main_window.py` | MODYFIKUJ — closeEvent, logging |
| `app/tabs/setup_tab.py` | MODYFIKUJ — encrypt/decrypt API key |

---

## Ryzyka i uwagi

- PyMuPDF (`fitz`) jest thread-safe dla **różnych** dokumentów — OK dla równoległego skanera
- Tesseract OCR nie jest thread-safe — ale `LLMClient._lock` już istnieje; OCR i tak jest wołane z osobnych wątków w `ThreadPoolExecutor`, ale dotychczas działało. Konwertery nie zmieniają tego zachowania
- PreviewWorker ogranicza PDF do 5 stron — to zostaje zachowane przez parametr `max_pages` w PdfConverter
