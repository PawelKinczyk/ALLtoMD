# build.ps1
# Builds AllTOMd: clean → PyInstaller → Inno Setup installer
$ErrorActionPreference = "Stop"
$ROOT = Split-Path -Parent $PSScriptRoot

Write-Host "=== AllTOMd Build ==="

# 1. Check for Tesseract vendor files
$VENDOR = "$ROOT\vendor\tesseract"
if (-not (Test-Path "$VENDOR\tesseract.exe")) {
    Write-Host "[!] Tesseract not found in vendor/. Run: .\scripts\download_tesseract.ps1"
    exit 1
}

# 2. Clean previous build
Write-Host "[1/3] Cleaning previous build..."
Remove-Item -Recurse -Force "$ROOT\dist", "$ROOT\build" -ErrorAction SilentlyContinue

# 3. PyInstaller
Write-Host "[2/3] Running PyInstaller..."
pyinstaller "$ROOT\build.spec" --clean --noconfirm
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

# 4. Inno Setup
Write-Host "[3/3] Running Inno Setup..."
$ISS = "$ROOT\scripts\setup.iss"
if (Get-Command "iscc" -ErrorAction SilentlyContinue) {
    iscc $ISS
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
    Write-Host "=== Done! Installer: installer\AllTOMd-Setup-*.exe ==="
} else {
    Write-Host "[!] Inno Setup (iscc) not found in PATH."
    Write-Host "    Install from: https://jrsoftware.org/isinfo.php"
    Write-Host "    Build output is in dist\AllTOMd\ (runnable without installer)"
}
