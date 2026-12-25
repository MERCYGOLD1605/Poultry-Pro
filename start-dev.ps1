# PoultryPro Local Development Launcher
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting PoultryPro Backend (http://127.0.0.1:8000)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "Starting PoultryPro Frontend (http://localhost:5173)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\frontend'; npm run dev"

Write-Host "PoultryPro launched! Open http://localhost:5173 in your browser." -ForegroundColor Cyan
