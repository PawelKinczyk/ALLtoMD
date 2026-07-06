# download_tesseract.ps1
# Downloads and prepares Tesseract 5.5.0 binaries for bundling with AllTOMd

$ErrorActionPreference = "Stop"
$TESS_VERSION = "5.5.0.20241111"
$TESS_URL = "https://github.com/UB-Mannheim/tesseract/releases/download/v5.5.0.20241111/tesseract-ocr-w64-setup-5.5.0.20241111.exe"
$INSTALLER = "$env:TEMP\tesseract-setup.exe"
$VENDOR_DIR = "$PSScriptRoot\..\vendor\tesseract"

Write-Host "=== AllTOMd – Tesseract Download ==="

# 1. Download installer
Write-Host "[1/4] Pobieranie instalatora Tesseract $TESS_VERSION..."
Invoke-WebRequest -Uri $TESS_URL -OutFile $INSTALLER

# 2. Install silently
Write-Host "[2/4] Instalacja cicha..."
Start-Process -FilePath $INSTALLER -ArgumentList "/SILENT /NORESTART" -Wait

# 3. Find Tesseract installation
$TESS_DIR = ${env:ProgramFiles(x86)}
if (-not $TESS_DIR) { $TESS_DIR = $env:ProgramFiles }
$TESS_DIR = "$TESS_DIR\Tesseract-OCR"
if (-not (Test-Path $TESS_DIR)) {
    $TESS_DIR = "$env:ProgramFiles\Tesseract-OCR"
}

Write-Host "[3/4] Kopiowanie plików z $TESS_DIR do $VENDOR_DIR..."

# Create vendor directory
New-Item -ItemType Directory -Force -Path "$VENDOR_DIR\tessdata" | Out-Null

# Copy tesseract.exe
Copy-Item "$TESS_DIR\tesseract.exe" "$VENDOR_DIR\tesseract.exe" -Force

# Copy all DLLs
Copy-Item "$TESS_DIR\*.dll" "$VENDOR_DIR\" -Force

# Copy tessdata (pol + eng)
Copy-Item "$TESS_DIR\tessdata\pol.traineddata" "$VENDOR_DIR\tessdata\" -Force
Copy-Item "$TESS_DIR\tessdata\eng.traineddata" "$VENDOR_DIR\tessdata\" -Force

# 4. Save version info
Write-Host "[4/4] Zapis wersji..."
$TESS_VERSION | Out-File -FilePath "$VENDOR_DIR\VERSION.txt" -Encoding UTF8

# Cleanup
Remove-Item $INSTALLER -Force -ErrorAction SilentlyContinue

Write-Host "=== Gotowe! Pliki w $VENDOR_DIR ==="
Get-ChildItem $VENDOR_DIR -Recurse | Select-Object FullName, Length
