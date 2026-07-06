# Faza 1 – EXE / Dystrybucja (Design Spec)

**Data:** 2026-07-06
**Status:** ✅ zatwierdzone
**Kolejność:** Faza 0 (✅) → Faza 2 (✅) → Faza 1 → Faza 3 → Faza 4

---

## Cel

Aplikacja jako jeden instalator, działająca na czystym Windows bez instalowania Pythona i Tesseracta.

**Decyzja architektoniczna:** onedir + Inno Setup > onefile. Instalator to nadal "jeden plik do pobrania".

---

## Zadania

### 1.1 – Pobranie i przygotowanie Tesseract + tessdata

**Skrypt:** `scripts/download_tesseract.ps1`

1. Pobiera instalator Tesseract 5.5.0 z UB-Mannheim GitHub releases
2. Instaluje cicho: `tesseract-ocr-w64-setup-5.5.0.20241111.exe /SILENT /NORESTART`
3. Kopiuje pliki do `vendor/tesseract/`:
   - `tesseract.exe`
   - Wszystkie DLL-e MinGW z folderu instalacyjnego
   - `tessdata/pol.traineddata`
   - `tessdata/eng.traineddata`
4. Zapisuje `vendor/tesseract/VERSION.txt`

### 1.2 – build.spec (PyInstaller)

Konfiguracja onedir:
- `datas`: `vendor/tesseract/*` → `tesseract/`, `vendor/tesseract/tessdata/*` → `tessdata/`
- `hiddenimports`: `pytesseract`, `PIL._imaging`, itp.
- `excludes`: `tkinter`, `matplotlib`, `numpy`, nieużywane moduły
- `console=False`
- Output: `COLLECT` → `dist/AllTOMd/`

### 1.3 – Test auto-detekcji ścieżki Tesseract

`_bundled_tesseract_path()` w `ocr_engine.py` już istnieje. W frozen exe szuka:
`sys._MEIPASS / "tesseract" / "tesseract.exe"`. Ścieżka zgodna z build.spec.

Test: uruchomienie zbudowanego exe → Tesseract wykrywany automatycznie.

### 1.4 – Skrypt budowania + Inno Setup

**`scripts/build.ps1`:**
1. Czyści `dist/`, `build/`
2. PyInstaller: `pyinstaller build.spec --clean --noconfirm`
3. Inno Setup: `iscc scripts/setup.iss`

**`scripts/setup.iss` (Inno Setup):**
- Instaluje do `C:\Program Files\AllTOMd`
- Dodaje folder do PATH
- Tworzy skrót na pulpicie i w Menu Start
- Output: `AllTOMd-Setup-{version}.exe`

### 1.5 – Test na czystej maszynie

Checklista po instalacji:
- [ ] Aplikacja uruchamia się
- [ ] Tesseract wykrywany automatycznie
- [ ] OCR działa (pol+eng)
- [ ] `alltomd` dostępne z PATH
- [ ] Konwersja PDF → .md działa
- [ ] Logi zapisują się poprawnie

---

## Pliki do utworzenia / zmiany

| Plik | Akcja |
|------|-------|
| `scripts/download_tesseract.ps1` | NOWY |
| `build.spec` | NOWY |
| `scripts/build.ps1` | NOWY |
| `scripts/setup.iss` | NOWY |
| `app/workers/ocr_engine.py` | WERYFIKUJ — `_bundled_tesseract_path()` zgodna z build.spec |

---

## Ryzyka

- Tesseract 5.5.0 wymaga DLL-i MinGW — muszą być poprawnie skopiowane
- Rozmiar instalatora ~80-120 MB
- Inno Setup musi być zainstalowane na maszynie buildera
