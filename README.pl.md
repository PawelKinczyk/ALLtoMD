[🇬🇧 English](README.md) | 🇵🇱 Polski

# AllTOMd — Konwerter folderu dokumentów na vault Obsidiana

**Masowa konwersja folderu pełnego PDF-ów, dokumentów Office, obrazów i innych plików do
notatek Markdown gotowych na vault Obsidiana — z OCR, tagami/podsumowaniami AI oraz CLI do
automatyzacji.**

Aplikacja desktopowa (Python 3.14 + PyQt6) do masowej konwersji folderów dokumentów na
notatki Markdown w stylu Obsidiana, z rdzeniem w czystym Pythonie, który napędza też
bezekranowe (headless) CLI.

---

## 🚀 Szybki start

### Instalacja zależności

```bash
pip install -r requirements.txt
```

Do instalacji bezekranowej (tylko CLI, bez GUI — np. serwer albo NAS), użyj lżejszych
zależności core:

```bash
pip install -r requirements-core.txt
```

### Uruchomienie (GUI)

```bash
python main.py
```

### Uruchomienie (CLI — bez GUI)

```bash
python cli.py ./dokumenty --output ./vault --ocr-lang pol+eng --moc
# lub, po `pipx install .`:  alltomd ./dokumenty --output ./vault --json
```

### Budowanie exe

```powershell
.\scripts\download_tesseract.ps1   # pobiera Tesseract OCR do vendor/
.\scripts\build.ps1                 # PyInstaller → dist/AllTOMd/AllTOMd.exe (+ instalator)
```

---

## 📄 Obsługiwane formaty

| Format | Rozszerzenia | Metoda |
|--------|-----------|--------|
| PDF (tekstowy) | `.pdf` | PyMuPDF — ekstrakcja tekstu |
| PDF (skan) | `.pdf` | Renderowany do obrazu + Tesseract OCR |
| Obrazy | `.jpg`, `.png`, `.tiff`, `.bmp`, `.webp` | Tesseract OCR |
| HEIC | `.heic` | Pillow + Tesseract OCR |
| Word | `.docx` | python-docx → Markdown |
| Excel | `.xlsx` | openpyxl → tabela Markdown |
| PowerPoint | `.pptx` | python-pptx → Markdown |
| E-mail | `.eml`, `.msg` | stdlib `email` / extract-msg |
| LibreOffice | `.odt`, `.ods`, `.odp` | LibreOffice headless |
| Word (stary) | `.doc` | LibreOffice headless (ten sam silnik co `.odt`) |
| Excel (stary) | `.xls` | LibreOffice headless (ten sam silnik co `.ods`) |
| EPUB | `.epub` | ebooklib + markdownify |
| HTML | `.html`, `.htm` | markdownify |
| RTF | `.rtf` | striprtf |
| CSV | `.csv` | csv → tabela Markdown |
| TXT/MD | `.txt`, `.md` | Odczyt bezpośredni |
| Archiwa | `.zip`, `.tar`, `.tar.gz`, `.tar.bz2`, `.7z`*, `.rar`* | Zawartość wypisana w notatce referencyjnej (bez rozpakowywania/konwersji) |
| Stary Office (nieobsługiwany) | `.ppt` | Wykrywane i oznaczane — zapisz ponownie jako `.pptx`, żeby skonwertować |

\* Wypisanie zawartości `.7z` i `.rar` wymaga opcjonalnych pakietów `py7zr` / `rarfile`.

Każde inne rozszerzenie jest rozpoznawane jako **nieobsługiwane** i pokazywane wyszarzone
z ikoną ostrzeżenia, zamiast po cichu zawodzić.

### Format wyjściowy

Każdy plik źródłowy staje się plikiem `.md` z frontmatterem YAML. Metadane wyciągnięte
z dokumentu źródłowego (autor, tytuł, słowa kluczowe, EXIF, …), odciski palca do detekcji
zmian oraz opcjonalne podsumowanie AI są dołączane, gdy dostępne:

```yaml
---
title: "Nazwa dokumentu"
source: "path/to/file.pdf"
converted: "2026-07-19"
ocr: false
file_type: pdf_text
pages: 3
large_format: false
source_mtime: "2026-07-18T10:22:00+00:00"
source_hash: "b1946ac9..."
source_size: 48213
tags: ["faktura", "2024"]
metadata:
  author: "Jane Doe"
  title: "Faktura Q4"
custom:
  project: "AllTOMd"
summary: |-
  Krótkie podsumowanie dokumentu wygenerowane przez AI.
---
# Nazwa dokumentu

> [!info] Plik oryginalny
> ![[../_attachments/file.pdf]]

> [!summary] Podsumowanie AI
> Krótkie podsumowanie dokumentu wygenerowane przez AI.

Treść dokumentu w Markdown, z osadzonymi obrazami umieszczonymi w tekście
jako linki ![[...]] w miejscu, w którym pierwotnie występowały.
```

Obrazy osadzone w DOCX/PPTX/PDF są wstawiane **w tekście**, w miejscu, w którym występują
w dokumencie źródłowym, jako względne linki `![[...]]` Obsidiana, rozwiązywane względem
lokalizacji samego pliku `.md` (nie korzenia vaultu) — każdy obraz, którego konwerter nie
mógł umieścić w tekście, i tak trafia na koniec notatki, więc nic nie ginie.

---

## 🧩 Architektura

```
app/
├── core/                # Czysty Python — zero PyQt6, współdzielony przez GUI i CLI
│   ├── scan.py          # Rekurencyjne skanowanie katalogu + klasyfikacja plików (ThreadPoolExecutor)
│   ├── pipeline.py      # ConversionPipeline — orkiestruje konwersję, OCR, AI, MOC, zapis
│   └── search.py        # Pełnotekstowe wyszukiwanie w vault (backend grep, czysto-Pythonowy fallback)
├── models/
│   └── file_item.py     # FileItem, FileType, DrawingMode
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
├── workers/             # Wątki robocze PyQt6 (cienkie wrappery wokół app/core/)
│   ├── scanner.py       # Wątek skanowania GUI
│   ├── converter.py     # Wątek konwersji GUI (MAX_WORKERS = CPU - 1)
│   └── preview_worker.py # Podgląd pojedynczego pliku
├── tabs/                # Zakładki UI
│   ├── setup_tab.py     # Konfiguracja konwersji
│   ├── progress_tab.py  # Postęp, filtrowanie, pasek statystyk, lista plików
│   ├── preview_tab.py   # Podgląd Markdown
│   └── search_tab.py    # Wyszukiwanie pełnotekstowe
├── utils/
│   ├── markdown_gen.py       # Generowanie Markdown/frontmattera
│   ├── moc.py                # Map of Content (_index.md)
│   ├── metadata.py           # Ekstrakcja metadanych źródłowych (PDF/DOCX/PPTX/EXIF)
│   ├── change_detection.py   # Detekcja zmian (mtime + SHA-256)
│   ├── hash_utils.py         # Pomocnicze funkcje hashowania plików
│   ├── pdf_utils.py          # Pomocnicze funkcje tekst/strony PDF
│   ├── image_utils.py        # Wczytywanie obrazów / detekcja wielkiego formatu
│   ├── ocr_engine.py          # Wykrywanie Tesseract (paczka/PATH/typowe katalogi) + uruchamianie OCR
│   ├── extract_attachments.py # Ekstrakcja osadzonych obrazów (DOCX/PPTX/PDF)
│   ├── archive_utils.py       # Wypisywanie zawartości archiwów (zip/tar/7z/rar)
│   ├── llm.py                 # Klient AI (OpenAI/Ollama/LM Studio)
│   ├── crypto.py               # Szyfrowanie klucza API
│   ├── templates.py            # System szablonów
│   └── i18n.py                  # Internacjonalizacja (PL/EN)
├── main_window.py       # Główne okno GUI
└── ui/
    ├── ribbon.py         # Pasek nawigacji (styl Obsidiana)
    └── theme.py          # Motyw jasny/ciemny (QSS)
```

`app/core/` nie ma zależności od PyQt6, więc `cli.py` i wątki robocze GUI wywołują tę samą
logikę skanowania/konwersji/wyszukiwania — CLI to nie reimplementacja, tylko ten sam silnik
uruchomiony bezekranowo.

---

## ✨ Funkcje

### Konwersja
- Masowa konwersja całych folderów, z zachowaniem struktury katalogów
- OCR (pol+eng) dla zeskanowanych PDF-ów i obrazów przez Tesseract
- Umieszczanie osadzonych obrazów w tekście, w oryginalnej pozycji (DOCX/PPTX/PDF), jako
  linki `![[...]]` względne wobec vaultu — wykrywanie i umieszczanie można całkowicie wyłączyć
- Rysunki wielkoformatowe obsługiwane jako cała strona / tabela boczna / pominięcie
- Kopiowanie oryginalnych plików źródłowych do `_attachments/`
- Ekstrakcja metadanych źródłowych (autor, tytuł, słowa kluczowe, EXIF) do frontmattera
- Tytuły notatek zawsze pochodzą z nazwy pliku z usuniętym prawdziwym rozszerzeniem
  (`raport.pdf` → `raport`); opcjonalnie, pozostałe kropki w nazwach wielokropkowych
  (`spec.v1.2.draft.docx`) można zastąpić bezpiecznym znakiem — domyślnie wyłączone
- Detekcja zmian (mtime + SHA-256), by pomijać niezmienione pliki przy ponownych uruchomieniach
- Pliki archiwów (`.zip`/`.tar`/`.7z`/`.rar`) wypisywane jako notatki referencyjne; stary
  `.ppt` wykrywany i oznaczany zamiast po cichu zawodzić

### AI / LLM
- Automatycznie generowane tagi i podsumowania przez podpinany klient AI
- Działa z OpenAI, Ollama (lokalnie) lub LM Studio (lokalnie)
- Tryb tagowania: **swobodny** (AI wymyśla własne tagi), **restrict** (AI wybiera tylko
  z Twojej zdefiniowanej listy tagów, oceniając każdy per dokument) lub **extend** (lista +
  AI może dodać nowe) — każdy kandydujący tag jest oceniany true/false względem faktycznej
  treści dokumentu przez structured output (JSON Schema), a nie ślepo doklejany do każdej notatki
- Zaszyfrowane lokalne przechowywanie klucza API

### Automatyzacja
- **CLI** — `alltomd ŚCIEŻKA... --output ...` do cronów / skryptów / serwerów headless / agentów AI
- **MOC** — automatyczne indeksy folderów `_index.md` z linkami wiki
- **Raport konwersji** — `_conversion_report.md` zapisywany po każdym uruchomieniu

### UI/UX
- Pasek nawigacji w stylu Obsidiana z motywem jasnym/ciemnym
- Podgląd Markdown z podświetlaniem frontmattera
- Wyszukiwanie pełnotekstowe w skonwertowanym vault
- Pasek filtrów (tekst + typ pliku) i pasek statystyk na żywo w widoku postępu
- Przeciąganie i upuszczanie folderów oraz pojedynczych plików
- Przycisk "Otwórz w Obsidianie"
- i18n: polski / angielski
- Eksport/import ustawień (JSON)

---

## ⌨️ CLI

Zainstaluj polecenie `alltomd` (sam silnik, bez PyQt6) — albo uruchamiaj `python cli.py`
z repo z tymi samymi argumentami:

```bash
pipx install .            # lub: pip install .
```

Dowolna mieszanka plików, folderów i wzorców glob (w cudzysłowie), konwertowana w jednej partii:

```bash
alltomd ./dokumenty raport.pdf "skany/**/*.jpg" --output ./vault \
  --ocr-lang pol+eng --copy-originals --update-mode changed_only \
  --tags "wazne, 2024" --attr projekt=Alfa \
  --moc --folder-tags --folder-tags-depth 2 \
  --ai-tags --ai-summary            # lokalna Ollama/LM Studio, jeśli działa; inaczej pomijane
```

Każda opcja z aplikacji desktopowej ma flagę CLI (tryb rysunków, własne atrybuty, preset AI,
tryb tagów, długość kontekstu, ścieżka Tesseracta…). Przydatne dodatki:

| Opcja | Do czego |
|-------|----------|
| `--app-settings` | Użyj ustawień zapisanych przez aplikację desktopową; jawne flagi i tak wygrywają |
| `--config PLIK` | Użyj pliku JSON z „Eksportuj ustawienia” w aplikacji |
| `--include` / `--exclude GLOB`, `--ext pdf,docx` | Wybór plików z drzewa folderów |
| `--json` | Raport maszynowy na stdout (status każdego pliku, ścieżka wyniku, OCR, tagi, błędy) |
| `--stdout` | Wypisz sam Markdown (bez `--output` — nic nie zostaje na dysku) |
| `--dry-run` | Pokaż, co zostałoby skonwertowane, nic nie zapisuj |
| `--check` | Tesseract + zainstalowane języki OCR, LibreOffice, działające lokalne modele |
| `--ai-preset auto\|ollama\|lmstudio\|openai\|custom` | Backend AI; `auto` (domyślny) pomija AI, gdy nie działa żaden lokalny serwer |

Pełna tabela opcji: [`.claude/skills/alltomd/reference.md`](.claude/skills/alltomd/reference.md) lub `alltomd --help`.
Stara składnia `--source KATALOG --output KATALOG` oraz `--ai-auto-tags/--ai-auto-summary` nadal działa.

CLI instaluje handler `SIGINT` do bezpiecznego anulowania i loguje do rotowanego pliku
`alltomd.log` w `%LOCALAPPDATA%\AllTOMd\logs` (`~/.local/state/alltomd` na innych systemach;
`ALLTOMD_LOG_DIR` zmienia lokalizację). Kody wyjścia: `0` ok, `1` błędne argumenty/ścieżki,
`2` część plików z błędem, `3` `--ai-required`, a brak backendu AI, `130` przerwano.

### 🔄 Utrzymywanie vaultu w aktualności

AllTOMd prowadzi rejestr notatek, które zapisał: `<vault>/.alltomd/manifest.json`, czyli plik
źródłowy każdej notatki, skąd pochodzi i które załączniki do niej należą. Dzięki temu
aktualizacje są bezpieczne:

| Sytuacja | Aplikacja desktopowa | CLI |
|----------|----------------------|-----|
| Nowe / zmienione / usunięte pliki w folderze źródłowym | Po **Skanuj** lista pokazuje *Nowy*, *Zmieniony*, *Bez zmian* i czerwone wiersze *Do usunięcia*. Odznaczone wiersze są pomijane; zaznaczone *Do usunięcia* trafiają z załącznikami do `.trash/` w vaulcie | `--sync` (= `--update-mode changed_only --prune`) |
| Podgląd zmian bez zapisu | sama lista po skanowaniu | `--status` |
| Plik z innego miejsca (np. Pobrane) | **➕ Dodaj pliki z zewnątrz…** → folder w vaulcie | `--into FOLDER_W_VAULCIE` |
| Nowsza wersja dokumentu pod inną nazwą | **➕ Dodaj pliki…** → *Zastąp notatkę…* | `--replace sciezka/notatka.md` |
| Ktoś wrzucił surowy PDF/DOCX prosto do vaultu | **📥 Skrzynka vaultu** — notatka powstaje obok, plik trafia do `_attachments/` | `--inbox` |

Usuwane mogą być tylko notatki, które AllTOMd skonwertował ze skanowanego folderu — ręcznie
pisane notatki są nietykalne. Notatka zaktualizowana z pliku spoza folderu lub ze skrzynki
jest oznaczona *Zaktualizowana ręcznie* i **nie zostanie cofnięta** przez starszą kopię
w folderze źródłowym (`--override-manual`, by wymusić). Kopie oryginałów w `_attachments/` są
teraz odświeżane przy zmianie źródła. Notatki skonwertowane przed tą wersją są dopisywane do
rejestru przy pierwszej synchronizacji.

Synchronizacja z harmonogramu (Harmonogram zadań Windows, cron):
`alltomd D:\Dokumenty -o D:\Vault --sync --inbox --app-settings --json --quiet`

### 🤖 AllTOMd dla agentów AI (Claude Code, Codex)

[`.claude/skills/alltomd/`](.claude/skills/alltomd/SKILL.md) to [Agent Skill](https://agentskills.io), który uczy
agentów konwertować dokumenty przez AllTOMd zamiast pisać kod z PyMuPDF/python-docx: kiedy
użyć `--stdout --json` (kilka plików), a kiedy vaultu z raportem `--json` (partie), jak działa
fallback AI, jak czytać raport i kody wyjścia.

Najpierw zainstaluj polecenie `alltomd`, potem skopiuj folder skilla:

| Agent | Lokalizacja skilla |
|-------|--------------------|
| Claude Code | `~/.claude/skills/alltomd/` (wszystkie projekty) lub `<projekt>/.claude/skills/alltomd/` |
| Codex CLI / aplikacja | `~/.codex/skills/alltomd/` |

Skill wymaga agenta, który może uruchamiać lokalne polecenia. Aplikacje czatowe, których
narzędzia działają w chmurowym sandboksie (np. czat w Claude Desktop), nie dosięgną lokalnie
zainstalowanego CLI.

---

## 🧪 Testy

```bash
pip install pytest
pytest
```

Zestaw testów (`tests/`) obejmuje skanowanie/klasyfikację, pipeline konwersji od początku
do końca, generowanie Markdown/frontmattera, generowanie MOC, detekcję zmian oraz
heurystyki podsumowań AI.

---

## 📦 Budowanie exe

### Wymagania

- Windows 10/11 64-bit
- Python 3.14+
- [Inno Setup](https://jrsoftware.org/isinfo.php) (opcjonalnie, do instalatora)

### Kroki

```powershell
# 1. Instalacja zależności
pip install -r requirements.txt

# 2. Pobranie Tesseract OCR
.\scripts\download_tesseract.ps1

# 3. Build
.\scripts\build.ps1

# Wynik:
# dist\AllTOMd\AllTOMd.exe           — aplikacja (uruchamiana bezpośrednio)
# installer\AllTOMd-Setup-1.0.0.exe  — instalator (jeśli dostępny jest Inno Setup)
```

---

## 🔧 Wymagania systemowe

### Uruchomienie ze źródeł
- Python 3.14+
- Tesseract OCR 5.x (pol + eng)
- Zależności z `requirements.txt` (lub `requirements-core.txt` dla użycia tylko-CLI/headless)

### Uruchomienie exe
- Windows 10/11 64-bit
- Nic więcej — Tesseract i Python są w paczce

### Opcjonalnie
- LibreOffice (dla `.odt`/`.ods`/`.odp`/`.doc`/`.xls`)
- `py7zr` / `rarfile` (do wypisywania zawartości archiwów `.7z` / `.rar`)
- Klucz API OpenAI lub lokalna instancja Ollama/LM Studio (dla funkcji AI)

---

## 📄 Licencja

[GNU AGPL-3.0](LICENSE) — Copyright (C) 2026 Paweł Kińczyk.

Projekt jest na licencji copyleft, ponieważ korzysta z dwóch zależności na licencji
AGPL-3.0: [PyMuPDF](https://github.com/pymupdf/PyMuPDF) (obsługa PDF) oraz
[ebooklib](https://github.com/aerkalov/ebooklib) (obsługa EPUB) — łączenie kodu na
licencji permisywnej z zależnościami AGPL i tak czyni całość dzieła AGPL. W praktyce, dla
aplikacji desktopowej dystrybuowanej "as-is", oznacza to głównie: jeśli modyfikujesz i
redystrybuujesz AllTOMd, Twój zmodyfikowany kod źródłowy też musi być udostępniony na
licencji AGPL-3.0.
