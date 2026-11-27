# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for AllTOMd – onedir bundle with Tesseract OCR."""

import sys
from pathlib import Path

# ---- imports ------------------------------------------------------------
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

# ---- hidden imports -----------------------------------------------------
hiddenimports = [
    'pytesseract',
    'PIL._imaging',
    'PIL._webp',
    'fitz',          # PyMuPDF
    'markdownify',
    'striprtf',
    'ebooklib',
    'docx',
    'openpyxl',
    'pptx',
    'email',
    'email.mime',
    'app.utils.i18n',
    'app.utils.archive_utils',
    'app.core.xml_workers',   # ProcessPoolExecutor target (imported lazily)
    'app.converters.registry',  # re-imported inside process-pool children
    'multiprocessing',
    'multiprocessing.spawn',
    'concurrent.futures.process',
    'PyQt6.QtSvg',
    # Optional – won't fail if missing:
    # 'extract_msg',  # may not be installed
]

# ---- excludes ----------------------------------------------------------
excluded_modules = [
    'tkinter', 'tcl', 'tk',
    'matplotlib', 'numpy', 'scipy',
    'pandas', 'IPython', 'jupyter',
    'setuptools', 'pip', 'wheel',
    'pytest', 'unittest', 'test',
]

# ---- binaries (Tesseract + DLLs) ---------------------------------------
binaries = []
tesseract_dir = Path('vendor/tesseract')
if tesseract_dir.is_dir():
    for f in tesseract_dir.glob('*.dll'):
        binaries.append((str(f), 'tesseract'))
    tesseract_exe = tesseract_dir / 'tesseract.exe'
    if tesseract_exe.exists():
        binaries.append((str(tesseract_exe), 'tesseract'))

# ---- datas (tessdata + resources) --------------------------------------
datas = []

# SVG icons for the ribbon bar
icons_dir = Path('resources/icons')
if icons_dir.is_dir():
    for f in icons_dir.glob('*.svg'):
        datas.append((str(f), 'resources/icons'))

tessdata_dir = tesseract_dir / 'tessdata'
if tessdata_dir.is_dir():
    for f in tessdata_dir.glob('*'):
        datas.append((str(f), 'tesseract/tessdata'))

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluded_modules,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AllTOMd',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AllTOMd',
)
