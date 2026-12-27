@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto :install
where py >nul 2>&1
if errorlevel 1 goto :plain
py -3.12 -m venv .venv
if not errorlevel 1 goto :install
py -3 -m venv .venv
if not errorlevel 1 goto :install
:plain
python -m venv .venv
if errorlevel 1 goto :failed
:install
if /I "%~1"=="update" goto :refresh
if exist ".venv\trimtofit-ready" goto :run
:refresh
"%PY%" -m pip install --upgrade -r requirements.txt
if errorlevel 1 goto :failed
"%PY%" -c "import tkinter, customtkinter, yt_dlp, yt_dlp_ejs, numpy, sounddevice, PIL"
if errorlevel 1 goto :failed
echo installed> ".venv\trimtofit-ready"
:run
"%PY%" main.py
if errorlevel 1 goto :failed
exit /b 0
:failed
echo.
echo TrimToFit could not start. See the error above.
echo Use 64-bit Python 3.12 with Tcl/Tk and an internet connection for first setup.
pause
exit /b 1
