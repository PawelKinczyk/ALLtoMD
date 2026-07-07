# AllTOMd — Konwerter dokumentów do Obsidian vault

Aplikacja desktopowa (Python 3.14 + PyQt6) do masowej konwersji folderów dokumentów do notatek Obsidian w formacie Markdown.

---

## 🚀 Szybki start

### Zainstaluj zależności

```bash
pip install -r requirements.txt
```

### Uruchom (GUI)

```bash
python main.py
```

### Uruchom (CLI — bez GUI)

```bash
python cli.py --source ./dokumenty --output ./vault --ocr-lang pol+eng --moc
```

### Zbuduj exe

```powershell
.\scripts\download_tesseract.ps1   # pobiera Tesseract OCR do vendor/
.\scripts\build.ps1                 # PyInstaller → dist/AllTOMd/AllTOMd.exe
```

---

## 📄 Obsługiwane formaty

| Format | Rozszerzenia | Metoda |
|--------|-------------|--------|
| PDF (tekst) | `.pdf` | PyMuPDF — ekstrakcja tekstu |
| PDF (skan) | `.pdf` | Renderowanie + Tesseract OCR |
| Obrazy | `.jpg`, `.png`, `.tiff`, `.bmp`, `.webp` | Tesseract OCR |
| HEIC | `.heic` | Pillow + Tesseract OCR |
| Word | `.docx` | python-docx → Markdown |
| Excel | `.xlsx` | openpyxl → tabela Markdown |
| PowerPoint | `.pptx` | python-pptx → Markdown |
| E-mail | `.eml`, `.msg` | stdlib `email` / extract-msg |
| LibreOffice | `.odt`, `.ods`, `.odp` | LibreOffice headless |
| EPUB | `.epub` | ebooklib + markdownify |
| HTML | `.html`, `.htm` | markdownify |
| RTF | `.rtf` | striprtf |
| CSV | `.csv` | csv → tabela Markdown |
| TXT/MD | `.txt`, `.md` | Odczyt bezpośredni |

### Format wyjściowy

Każdy plik źródłowy → plik `.md` z frontmatterem YAML:

```yaml
---
title: "Nazwa dokumentu"
source: "sciezka/do/pliku.pdf"
converted: "2026-07-06"
ocr: false
file_type: pdf_text
pages: 3
large_format: false
tags: ["faktura", "2024"]
---
# Nazwa dokumentu
Treść dokumentu w Markdown...
```

---

## 🧩 Architektura

```
app/
├── converters/          # Konwertery per format (BaseConverter + registry)
│   ├── base.py          # BaseConverter, ConvertResult
│   ├── pdf.py           # PdfConverter
│   ├── image.py         # ImageConverter, HeicConverter
│   ├── docx.py          # DocxConverter
│   ├── xlsx.py          # XlsxConverter
│   ├── pptx.py          # PptxConverter
│   ├── text.py          # TextConverter (TXT, MD, CSV, HTML, RTF, EPUB)
│   ├── email.py         # EmailConverter (.eml, .msg)
│   ├── odf.py           # LibreOfficeConverter (.odt, .ods, .odp)
│   └── registry.py      # get_converter(file_type) → BaseConverter
├── workers/             # Wątki robocze
│   ├── scanner.py       # Skaner plików (ThreadPoolExecutor)
│   ├── converter.py     # Wątek konwersji (MAX_WORKERS = CPU - 1)
│   ├── preview_worker.py # Podgląd pojedynczego pliku
│   ├── watch_worker.py  # Monitorowanie folderu (watchdog)
│   └── ocr_engine.py    # Tesseract OCR wrapper
├── tabs/                # Zakładki UI
│   ├── setup_tab.py     # Konfiguracja konwersji
│   ├── progress_tab.py  # Postęp + lista plików
│   ├── preview_tab.py   # Podgląd Markdown
│   └── search_tab.py    # Wyszukiwanie full-text
├── utils/               # Narzędzia
│   ├── markdown_gen.py  # Generowanie Markdown
│   ├── moc.py           # Map of Content (_index.md)
│   ├── change_detection.py # Detekcja zmian (mtime + SHA-256)
│   ├── llm.py           # Klient AI (OpenAI/Ollama/LM Studio)
│   ├── crypto.py        # Szyfrowanie klucza API
│   ├── templates.py     # System szablonów
│   └── i18n.py          # Internacjonalizacja PL/EN
└── ui/
    ├── ribbon.py        # Pasek nawigacji (Obsidian-style)
    └── theme.py         # Dark/light theme (QSS)
```

---

## ✨ Funkcje

### Konwersja
- Masowa konwersja całych folderów z zachowaniem struktury
- OCR (pol+eng) dla PDF-ów i obrazów przez Tesseract
- Obsługa rysunków wielkoformatowych: full / tabela rysunkowa / pomiń
- Kopiowanie oryginalnych plików do `_attachments/`
- Wydobywanie osadzonych obrazków z DOCX/PPTX/PDF

### AI / LLM
- Auto-generowanie tagów i podsumowań przez AI
- Wsparcie dla OpenAI, Ollama (lokalny), LM Studio (lokalny)

### Automatyzacja
- **Watch mode** — monitorowanie folderu i auto-konwersja nowych plików
- **CLI** — `python cli.py --source ... --output ...` do cron/skryptów
- **MOC** — automatyczne indeksy `_index.md` z wiki-linkami
- **Raport konwersji** — `_conversion_report.md` po każdej konwersji

### UI/UX
- Obsidian-style ribbon + dark/light theme
- Podgląd Markdown z kolorowaniem frontmattera
- Drag & drop folderów i pojedynczych plików
- Przycisk "Otwórz w Obsidianie"
- i18n: polski / angielski
- Eksport/import ustawień (JSON)

---

## ⌨️ CLI

```bash
python cli.py \
  --source ./dokumenty \
  --output ./vault \
  --ocr-lang pol+eng \
  --copy-originals \
  --update-mode changed_only \
  --tags "ważne, 2024" \
  --moc \
  --folder-tags \
  --folder-tags-depth 2 \
  --ai-endpoint "http://localhost:11434/v1" \
  --ai-model "llama3"
```

### Opcje CLI

| Opcja | Domyślnie | Opis |
|-------|-----------|------|
| `--source` | wymagane | Folder źródłowy |
| `--output` | wymagane | Folder wyjściowy (vault) |
| `--ocr-lang` | `pol+eng` | Język OCR |
| `--copy-originals` | false | Kopiuj oryginały do vault |
| `--update-mode` | `overwrite` | `overwrite` / `changed_only` / `skip` |
| `--tags` | — | Tagi po przecinku |
| `--moc` | false | Generuj indeksy MOC |
| `--folder-tags` | false | Tagi z nazw folderów |
| `--folder-tags-depth` | 1 | Głębokość tagów z folderów |
| `--template-dir` | — | Folder z szablonami |
| `--ai-endpoint` | — | Endpoint API AI |
| `--ai-key` | — | Klucz API |
| `--ai-model` | — | Model AI |

---

## 📦 Budowanie exe

### Wymagania

- Windows 10/11 64-bit
- Python 3.14+
- [Inno Setup](https://jrsoftware.org/isinfo.php) (opcjonalnie, do instalatora)

### Kroki

```powershell
# 1. Pobierz zależności
pip install -r requirements.txt

# 2. Pobierz Tesseract OCR
.\scripts\download_tesseract.ps1

# 3. Zbuduj
.\scripts\build.ps1

# Output:
# dist\AllTOMd\AllTOMd.exe           — aplikacja (uruchamialna bezpośrednio)
# installer\AllTOMd-Setup-1.0.0.exe  — instalator (jeśli Inno Setup dostępne)
```

---

## 🔧 Wymagania systemowe

### Uruchomienie (źródła)
- Python 3.14+
- Tesseract OCR 5.x (pol + eng)
- Zależności z `requirements.txt`

### Uruchomienie (exe)
- Windows 10/11 64-bit
- Nic więcej — Tesseract i Python są w bundle'u

### Opcjonalne
- LibreOffice (dla .odt/.ods/.odp)
- Klucz API OpenAI / lokalny Ollama (dla AI)

---

## 📄 Licencja

MIT
