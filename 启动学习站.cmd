@echo off
where.exe python >nul 2>nul
if errorlevel 1 (
  echo Python 3 is required to start the local server.
  pause
  exit /b 1
)
python "%~dp0scripts\serve.py" --open
if errorlevel 1 pause
