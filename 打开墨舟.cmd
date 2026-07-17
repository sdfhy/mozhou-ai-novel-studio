@echo off
cd /d "%~dp0"
title Mozhou Novel Writer
start "" powershell.exe -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8765/?v=0.11.0'"
"%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765
echo.
echo Mozhou service stopped. Press any key to close.
pause >nul
