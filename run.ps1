# run.ps1 — setup + launch buhotch
$ErrorActionPreference = "Stop"

Write-Host "=== Buhotch Setup ===" -ForegroundColor Cyan

# Find Python
$python = $null
$candidates = @(
    "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
    "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
    "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
    "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe",
    "C:\Python313\python.exe",
    "C:\Python312\python.exe",
    "C:\Python311\python.exe"
)

foreach ($p in $candidates) {
    if (Test-Path $p) { $python = $p; break }
}

if (-not $python) {
    # try py launcher
    try {
        $null = & py --version 2>&1
        $python = "py"
    } catch {
        Write-Host "[ERR] Python не найден." -ForegroundColor Red
        Write-Host "Скачай: https://www.python.org/downloads/" -ForegroundColor Yellow
        Write-Host "При установке отметь 'Add Python to PATH'" -ForegroundColor Yellow
        Read-Host "Enter для выхода"
        exit 1
    }
}

Write-Host "[OK] Python: $python" -ForegroundColor Green

# Install deps
Write-Host "`nУстанавливаю зависимости..." -ForegroundColor Cyan
& $python -m pip install flask pymongo --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERR] pip install failed" -ForegroundColor Red
    Read-Host "Enter для выхода"
    exit 1
}
Write-Host "[OK] flask + pymongo установлены" -ForegroundColor Green

# Run
Write-Host "`nЗапускаю Flask..." -ForegroundColor Cyan
Write-Host "Открой браузер: http://localhost:5000" -ForegroundColor Yellow
Write-Host "Ctrl+C для остановки`n"
& $python app.py
