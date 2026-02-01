# PowerShell script to activate virtual environment and run Flask app
param(
    [switch]$Test,
    [switch]$Activate
)

$ErrorActionPreference = "Stop"
$scriptPath = Split-Path -Parent -Path $MyInvocation.MyCommand.Definition
Set-Location $scriptPath

# Activate virtual environment
Write-Host "Activating Virtual Environment..." -ForegroundColor Green
& ".\.venv\Scripts\Activate.ps1"

if ($Test) {
    Write-Host "`nRunning Facial Detection Tests..." -ForegroundColor Cyan
    python test_facial_detection.py
}
elseif ($Activate) {
    Write-Host "`nVirtual Environment is now active!" -ForegroundColor Green
    Write-Host "To run the Flask app, execute: python app.py" -ForegroundColor Yellow
}
else {
    Write-Host "`nStarting Flask Application..." -ForegroundColor Green
    Write-Host "Application will run at: http://localhost:5000" -ForegroundColor Yellow
    Write-Host "Press Ctrl+C to stop the server`n" -ForegroundColor Yellow
    python app.py
}
