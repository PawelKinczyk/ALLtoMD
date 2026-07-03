# Roadmap – AllTOMd

Plan rozwoju aplikacji AllTOMd (konwerter folderów dokumentów do vaulta Obsidian).
Cele nadrzędne: **dużo możliwości konwersji + intuicyjność + dystrybucja jako pojedynczy plik exe**.

---

## Etap 1 – Dystrybucja: Tesseract w exe 🔥

Największy ból wdrożeniowy — aplikacja ma działać z jednego pliku exe bez ręcznej
instalacji Tesseracta.

- [ ] **Spakowanie Tesseracta do buildu** (Tesseract jest na licencji Apache 2.0 — redystrybucja dozwolona)
  - dodać `tesseract.exe` + wymagane DLL-e do `binaries` w `build.spec`
  - dodać `tessdata` (tylko `pol.traineddata` + `eng.traineddata`) do `datas`
  - w `app/workers/ocr_engine.py` ustawiać domyślne `tesseract_cmd` na ścieżkę
    wewnątrz `sys._MEIPASS`, gdy aplikacja działa jako zamrożony exe
- [ ] **Auto-detekcja typowych ścieżek instalacji** przed pokazaniem ostrzeżenia
  (np. `C:\Program Files\Tesseract-OCR\tesseract.exe`)
- [ ] **Zachować ręczne wskazanie tesseract.exe** jako fallback (już istnieje w Konfiguracji)
- [ ] **Usunąć `pdf2image`** z `requirements.txt` i `hiddenimports` w `build.spec` —
  nieużywane w kodzie (rendering robi PyMuPDF), a ciągnie ukrytą zależność od Popplera
- [ ] Rozważyć **tryb onedir + instalator** (np. Inno Setup) zamiast onefile —
  exe z Tesseractem urośnie o ~60–80 MB, a onefile rozpakowuje się do temp przy każdym starcie
  (wolny start); dla użytkownika instalator to nadal „jeden plik do pobrania"

**Alternatywy rozważone:**
- *Windows OCR* (`Windows.Media.Ocr` przez pakiet `winocr`) — zero binariów, offline,
  ale jakość niższa przy skanach technicznych i wymaga systemowego pakietu językowego
- *RapidOCR* (ONNX Runtime, modele PaddleOCR) — czysto pipowy, ale ~100 MB modeli
  i słabsze wsparcie polskiego

**Decyzja:** opcja A (bundlowanie Tesseracta) jako domyślna + ręczna ścieżka jako fallback.

---

## Etap 2 – Intuicyjność: podgląd przed konwersją

- [ ] **Podgląd wygenerowanego Markdownu** — kliknięcie pliku na liście konwertuje
  pojedynczy plik w tle i pokazuje wynik przed uruchomieniem pełnej konwersji;
  pozwala korygować ustawienia bez przelatywania całego folderu
- [ ] **Ustawienia per plik w tabeli** — kolumna z rozwijaną listą trybu rysunku
  (`DrawingMode`) dla pojedynczych plików wielkoformatowych, zamiast wyłącznie
  globalnego ustawienia

---

## Etap 3 – Wygląd: motyw Obsidiana

- [ ] **Motyw ciemny w QSS** z paletą Obsidiana:
  - tło `#1e1e1e` / `#202020`, panele boczne `#161616`
  - obramowania `#333`, tekst `#dadada`
  - akcent fioletowy `#7f6df2` (przyciski, focus, progress bar)
  - zaokrąglenia 6–8 px
- [ ] **Pionowy pasek ikon po lewej** (jak ribbon w Obsidianie) zamiast klasycznego
  `QTabWidget` — przełączane widoki
- [ ] **Podgląd MD w stylu Obsidiana** — font Inter/Segoe UI dla treści,
  monospace dla frontmattera
- [ ] **Przełącznik dark/light** zapisywany w istniejących ustawieniach

---

## Etap 4 – Nowe formaty plików (tanie) + obrazki

Uporządkowane wg stosunku wartości do wysiłku:

| Format | Jak | Wysiłek |
|---|---|---|
| `.txt`, `.md` | kopiowanie + frontmatter | trywialny |
| `.csv` | jak XLSX (kod tabel już istnieje) | trywialny |
| `.html` | `markdownify` lub `html2text` | mały |
| `.rtf` | `striprtf` | mały |
| `.epub` | `ebooklib` + ścieżka HTML | mały |
| `.heic` (zdjęcia z iPhone'a) | `pillow-heif` → istniejąca ścieżka OCR | mały |
| `.eml` / `.msg` (maile) | stdlib `email` / `extract-msg` | średni |
| `.odt` / `.ods` / `.odp` | `odfpy` albo parsowanie XML z zipa | średni |
| `.doc` / `.xls` / `.ppt` (stare Office) | tylko LibreOffice headless — nie do spakowania w exe | duży |

- [ ] Formaty trywialne i małe (txt, md, csv, html, rtf, epub, heic)
- [ ] **Wydobywanie osadzonych obrazków z DOCX/PPTX/PDF** — zapis do `_attachments/`
  i wstawianie `![[...]]` w notatce (duża wartość w Obsidianie)
- [ ] Stare formaty Office: wykrywać w skanerze i pokazywać czytelny komunikat
  „zapisz jako .docx" zamiast ciągnąć LibreOffice
- [ ] Rozważyć **MarkItDown** (Microsoft, MIT) jako fallback dla „innych" rozszerzeń —
  nie jako fundament (mniejsza kontrola nad frontmatterem, podziałem na strony, OCR)

---

## Etap 5 – Synchronizacja i integracja z vaultem

- [ ] **Tryb aktualizacji „tylko zmienione"** — zapis mtime/hash źródła we frontmatterze,
  ponowna konwersja dotyka tylko nowych i zmienionych plików
  (zamienia aplikację z jednorazowego konwertera w narzędzie synchronizacji)
- [ ] **Notatka-indeks (MOC)** — automatycznie generowany spis z wikilinkami per folder
- [ ] **Presety endpointów AI w UI** — „OpenAI / Ollama / LM Studio / własny";
  `LLMClient` już jest kompatybilny z każdym endpointem OpenAI-owym,
  brakuje tylko wygodnego wyboru w ustawieniach

---

## Dalsze pomysły (backlog)

- Tryb watch — obserwowanie folderu źródłowego i automatyczna konwersja nowych plików
- Tryb CLI do automatyzacji (bez GUI)
- Raport z konwersji zapisywany jako notatka w vaultcie
- Transkrypcja audio (przez endpoint AI)
- i18n — interfejs PL/EN
