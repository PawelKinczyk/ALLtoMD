# Optymalizacje wydajności (scan workers, change detection, pula procesów, OCR)

## Kontekst

Przy okazji analizy wydajności (pytanie: czy przepisywać na inny język) wyszło, że wąskie gardła to Tesseract, PyMuPDF i sieć (LLM) — nie interpreter Pythona. Przepisywanie na Rust/Go/C# nie da realnego zysku. Zamiast tego kilka punktowych optymalizacji.

## Proponowane zmiany

### 1. `scan.py` — sztywne `max_workers=4`

`app/core/scan.py:165` używa `ThreadPoolExecutor(max_workers=4)`, podczas gdy `pipeline.py` ma już dynamiczne `MAX_WORKERS = max(2, cpu_count - 1)`. Ujednolicić — na maszynach z większą liczbą rdzeni skan jest niepotrzebnie wolny.

### 2. Change detection — hash całego pliku przy każdym uruchomieniu

`utils/change_detection.py` + `utils/hash_utils.py`: `file_sha256` streamuje **cały** plik przy każdej konwersji, nawet gdy mtime i rozmiar się nie zmieniły. Sprawdzić najpierw tani warunek (mtime + size z frontmattera), hash liczyć tylko gdy tani test nie rozstrzyga. Duży zysk I/O na dużych vaultach i plikach PDF/skanów.

### 3. Konwersje XML — `ProcessPoolExecutor` zamiast `ThreadPoolExecutor`

`pipeline.py:126` używa wątków. OCR i PyMuPDF zwalniają GIL, więc tam wątki są OK. Ale parsowanie DOCX/XLSX/PPTX (python-docx, openpyxl, python-pptx — czysty Python na XML) trzyma GIL i nie skaluje się przez rdzenie. Rozważyć pulę procesów dla konwersji XML albo hybrydę zależną od typu pliku.

### 4. OCR — ograniczenie rozdzielczości i `--psm`

Renderowanie stron przy `dpi=300` i pełny OCR całych stron jest kosztowny. Rozważyć downscale obrazu przed OCR (Tesseract i tak traci dokładność powyżej ~300 DPI) oraz dobór `--psm` per typ dokumentu.

## KRYTERIA AKCEPTACJI

- [ ] `scan.py` używa dynamicznej liczby workerów spójnej z `pipeline.py`
- [ ] Change detection pomija hashowanie, gdy mtime i rozmiar bez zmian
- [ ] Zmierzony benchmark przed/po (czas konwersji próbki ~100 plików mieszanych)
- [ ] Brak regresji w `pytest`

## Uwaga

Nie jest to zgłoszenie błędu — to lista usprawnień. Każdy punkt można zrealizować osobno.
