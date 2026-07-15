# Faza 3 – Zaawansowane funkcje (Design Spec)

**Data:** 2026-07-06
**Status:** ✅ zatwierdzone

---

## Zadania

### 3.1 – Tryb watch (watchdog)

**WatchWorker(QThread)** + `watchdog` (`pip install watchdog`).

- UI: checkbox "Monitoruj folder źródłowy" w SetupTab
- Monitoruje `source_dir` rekurencyjnie
- Zdarzenia: `on_created`, `on_modified` → skanowanie pliku → dodanie do listy
- Debouncing 2s przed konwersją
- Auto-restart watcha po ręcznym skanie

### 3.2 – Tryb CLI

**Plik:** `cli.py` z `argparse`.

```bash
alltomd --source ./docs --output ./vault [opcje]
```

Argumenty: `--source` (wymagane), `--output` (wymagane), `--ocr-lang`, `--copy-originals`, `--no-gui`, `--update-mode`, `--tags`, `--ai-endpoint`, `--ai-key`, `--ai-model`, `--moc`, `--folder-tags`, `--folder-tags-depth`, `--template-dir`.

Bez GUI: używa tych samych `ScannerThread` + `ConverterThread` + `app/converters/`. Wszystko przez `QCoreApplication` (bez QApplication) albo zwykłe wywołania synchroniczne.

### 3.3 – Eksport/import ustawień

Dwa przyciski w SetupTab: "Zapisz konfigurację…" / "Wczytaj konfigurację…"

JSON z wszystkimi ustawieniami. Import waliduje klucze, pyta przed nadpisaniem.

### 3.4 – Wyszukiwanie full-text

Nowa zakładka "Szukaj" (SearchTab) w ribbonie.

Silnik: `grep` przez subprocess (szybki), fallback `pathlib.rglob` + `str.contains`.

UI: pole tekstowe, lista wyników (tytuł + fragment z kontekstem), kliknięcie otwiera plik.

---

## Pliki

| Plik | Akcja |
|------|-------|
| `app/workers/watch_worker.py` | NOWY |
| `cli.py` | NOWY |
| `app/tabs/search_tab.py` | NOWY |
| `app/tabs/setup_tab.py` | MODYFIKUJ — przyciski eksport/import, checkbox watch |
| `app/tabs/progress_tab.py` | MODYFIKUJ — auto-konwersja checkbox |
| `app/main_window.py` | MODYFIKUJ — watch worker, search tab |
| `app/ui/ribbon.py` | MODYFIKUJ — zakładka Szukaj |
| `requirements.txt` | MODYFIKUJ — `watchdog` |
