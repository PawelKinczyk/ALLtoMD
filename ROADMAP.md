# Roadmap – AllTOMd

Plan rozwoju aplikacji AllTOMd (konwerter folderów dokumentów do vaulta Obsidian).
Cele nadrzędne: **refaktor → dużo możliwości konwersji → intuicyjność → dystrybucja jako pojedynczy plik exe**.

Status: ✅ zrealizowane | 🔄 w trakcie | ⏳ planowane

---

## Faza 0 – Refaktor (fundament)

*Cel: usunięcie duplikacji kodu, przygotowanie architektury pod nowe funkcje.*

| # | Zadanie | Status | Pliki |
|---|---------|--------|-------|
| 0.1 | **Wydzielenie konwerterów do osobnych klas** | ✅ | `app/converters/` (nowy pakiet) — osobne klasy dla PDF, DOCX, XLSX, PPTX, TXT, CSV, HTML, RTF, EPUB, IMAGE, HEIC |
| 0.2 | **Użycie konwerterów w ConverterThread i PreviewWorker** | ✅ | `converter.py`, `preview_worker.py` — oba workery wołają te same klasy, eliminacja ~400 linii duplikacji |
| 0.3 | **Wydzielenie MOC generation do osobnego modułu** | ✅ | `app/utils/moc.py` |
| 0.4 | **Wydzielenie change detection** | ✅ | `app/utils/change_detection.py` |
| 0.5 | **MAX_WORKERS dynamiczny** | ✅ | `converter.py` — `max(2, os.cpu_count() or 4)` zamiast sztywnego 4 |
| 0.6 | **Obsługa zamknięcia podczas konwersji** | ✅ | `main_window.py` — `closeEvent` z pytaniem, anulowanie wątków |
| 0.7 | **Logowanie do pliku obok UI** | ✅ | `converter.py`, `main_window.py` — `alltomd.log` z rotation |
| 0.8 | **Zabezpieczenie klucza API** | ✅ | `setup_tab.py` — szyfrowanie klucza AI (base64 XOR lub `keyring`) |
| 0.9 | **Skaner równoległy** | ✅ | `scanner.py` — `ThreadPoolExecutor` do klasyfikacji plików |

---

## Faza 1 – EXE / Dystrybucja

*Cel: aplikacja jako jeden plik, działająca na czystym Windows bez instalowania zależności.*

| # | Zadanie | Status | Opis |
|---|---------|--------|------|
| 1.1 | **Pobranie i przygotowanie Tesseract + tessdata** | ✅ | Skrypt `download_tesseract.ps1` automatyzujący ściągnięcie `tesseract.exe`, DLL-i (MinGW), `pol.traineddata`, `eng.traineddata` |
| 1.2 | **Stworzenie build.spec** | ✅ | Spec PyInstallera z `binaries` (Tesseract + DLL), `datas` (tessdata), `excludes` (nieużywane moduły), `console=False` |
| 1.3 | **Test auto-detekcji ścieżki Tesseract** | ✅ | Weryfikacja `_bundled_tesseract_path()` w `ocr_engine.py` przy frozen exe |
| 1.4 | **Skrypt budowania + Inno Setup** | ✅ | `build.ps1` — czyści → PyInstaller → Inno Setup. Użytkownik dostaje jeden instalator .exe |
| 1.5 | **Test na czystej maszynie** | ✅ | Uruchomienie na VM/kompie bez Pythona, bez Tesseract |

**Decyzja architektoniczna:** onedir + Inno Setup > onefile. Exe z Tesseractem ~80-120 MB,
a onefile rozpakowuje się do temp przy każdym uruchomieniu. Instalator to nadal "jeden plik do pobrania".

**Alternatywy rozważone:**
- *Windows OCR* (`Windows.Media.Ocr`) — zero binariów, ale gorsza jakość przy skanach technicznych
- *RapidOCR* (PaddleOCR przez ONNX) — ~100 MB modeli, słabsze wsparcie polskiego

---

## Faza 2 – Nowe formaty + rozszerzenia

*Cel: więcej typów plików i głębsza integracja z Obsidianem.*

| # | Zadanie | Status | Opis |
|---|---------|--------|------|
| 2.1 | **Formaty trywialne (zrealizowane)** | ✅ | txt, md, csv, html, rtf, epub, heic — konwersja działa |
| 2.2 | **Wydobywanie osadzonych obrazków** | ✅ | DOCX/PPTX/PDF → `_attachments/` → `![[...]]` |
| 2.3 | **Stare Office (.doc/.xls/.ppt)** | ✅ | `.doc`/`.xls` konwertowane przez LibreOffice headless (ten sam silnik co `.odt`/`.ods`); `.ppt` nadal tylko wykrywany i oznaczany — brak konwertera |
| 2.4 | **Tryb aktualizacji "tylko zmienione"** | ✅ | mtime/hash we frontmatterze, pomijanie niezmienionych |
| 2.5 | **MOC (Map of Content)** | ✅ | Automatyczne `_index.md` z wikilinkami per folder |
| 2.6 | **Presety AI (OpenAI/Ollama/LM Studio)** | ✅ | Wybór endpointu w UI |
| 2.7 | **.eml / .msg (maile)** | ✅ | Nadawca, data, temat → frontmatter; treść → body. `email` ze stdlib + opcjonalnie `extract-msg` |
| 2.8 | **.odt / .ods / .odp** | ✅ | `odfpy` lub LibreOffice headless |
| 2.9 | **Tagi z folderów** | ✅ | Np. `finanse/faktury/` → tagi `finanse`, `faktury`. Opcja w UI (checkbox) |
| 2.10 | **Raport konwersji** | ✅ | Po konwersji zapis `_conversion_report.md` z liczbą plików, błędami, czasem |
| 2.11 | **Otwórz w Obsidianie** | ✅ | Przycisk → `obsidian://open?vault=...` |
| 2.12 | **System szablonów** | ✅ | Pliki `_templates/*.md` — użytkownik definiuje własny frontmatter per typ pliku |
| 2.13 | **Notatki referencyjne dla nieobsługiwanych formatów** | ✅ | Dla plików DWG, RVT itp. – tworzy notatkę .md z metadanymi i załącznikiem oryginału |

---

## Faza 3 – Nowe większe funkcje

*Cel: wykraczamy poza podstawową konwersję, dodajemy automatyzację i użyteczność.*

| # | Zadanie | Status | Opis |
|---|---------|--------|------|
| 3.1 | **Tryb watch (watchdog)** | 🗑️ usunięte | Było zaimplementowane (monitorowanie folderu + auto-konwersja), wycięte przed release v1 — niepotrzebne przy obecnym flow (odpal → konwertuj → zamknij) |
| 3.2 | **Tryb CLI** | ✅ | `alltomd --source X --output Y [--ocr-lang pol+eng] [--no-gui]` — do automatyzacji (cron, skrypty) |
| 3.3 | **Eksport/import ustawień** | ✅ | Przycisk "Zapisz konfigurację" → JSON / "Wczytaj konfigurację" ← JSON |
| 3.4 | **Wyszukiwanie w vaultcie** | ✅ | Proste full-text search w skonwertowanych notatkach (Whoosh lub grep) |

---

## Faza 4 – UI/UX polerka

*Cel: dopracowanie wyglądu i doświadczenia użytkownika.*

| # | Zadanie | Status | Opis |
|---|---------|--------|------|
| 4.1 | **Motyw ciemny Obsidiana** | ✅ | QSS z paletą Obsidiana: tło `#1e1e1e`, akcent `#7f6df2` |
| 4.2 | **Pionowy ribbon zamiast QTabWidget** | ✅ | Obsidian-style lewy pasek ikon |
| 4.3 | **Przełącznik dark/light** | ✅ | Zapisywany w QSettings |
| 4.4 | **Podgląd Markdown** | ✅ | Preview pojedynczego pliku z kolorowaniem frontmattera |
| 4.5 | **Ikonki zamiast unicode w ribbonie** | ✅ | Małe PNG/SVG zamiast ⚙ ⇄ ▶ |
| 4.6 | **Status konwersji w kolumnie** | ✅ | ✓ / ✗ / ⏳ zamiast samego koloru tekstu |
| 4.7 | **Przeciąganie pojedynczych plików** | ✅ | Drag & drop plików do kolejki konwersji |
| 4.8 | **Płynny progress bar** | ✅ | Animacja zamiast skoków co plik |
| 4.9 | **i18n PL/EN** | ✅ | Obsługa języka angielskiego |

---

## Backlog (pomysły)

- Transkrypcja audio przez endpoint AI
- Integracja z Zapier / Make.com przez webhook
- Wersja web (Flask/FastAPI) jako serwer vaultu
- Batch OCR — osobna zakładka do OCRowania skanów przed konwersją

---

## Diagram zależności między fazami

```
Faza 0 (refaktor) ── fundament
  ├── Faza 1 (exe) ── niezależna, można równolegle
  ├── Faza 2 (formaty) ── zależna od 0.1-0.2 (wydzielone konwertery)
  │    └── Faza 3 (watch/cli) ── zależna od 2.x
  └── Faza 4 (ui) ── można wpleść między fazy, niezależna
```

## Rekomendowana kolejność realizacji

1. **Faza 0** (fundament — bez tego nowe funkcje będą multiplikować duplikację kodu)
2. **Faza 2** (nowe formaty — najwięcej wartości dla użytkownika przy małym wysiłku)
3. **Faza 1** (exe — dystrybucja, ale wymaga decyzji o Tesseract bundlingu)
4. **Faza 3** (watch, CLI — większe funkcje)
5. **Faza 4** (polerka — można przeplatać)

---

*Ostatnia aktualizacja: 2026-07-13*
