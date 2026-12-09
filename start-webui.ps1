# Start Website Downloader Web UI
$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$python = Join-Path $root "website-downloader\.venv\Scripts\python.exe"
$runScript = Join-Path $root "website-downloader-webui\run.py"

if (-not (Test-Path $python)) {
    Write-Host "[ERROR] Virtual environment Python not found at: $python" -ForegroundColor Red
    Write-Host "Please ensure website-downloader/.venv is set up." -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path $runScript)) {
    Write-Host "[ERROR] Web UI runner not found at: $runScript" -ForegroundColor Red
    exit 1
}

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "   Starting Website Downloader Web UI     " -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Python: $python" -ForegroundColor DarkGray
Write-Host "Script: $runScript" -ForegroundColor DarkGray
Write-Host ""

& $python $runScript @args
