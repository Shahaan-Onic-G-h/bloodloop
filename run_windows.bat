@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto use_dotvenv
if exist "venv\Scripts\python.exe" goto use_venv
py -m venv .venv
if errorlevel 1 exit /b 1
set "PYTHON=.venv\Scripts\python.exe"
goto install
:use_dotvenv
set "PYTHON=.venv\Scripts\python.exe"
goto install
:use_venv
set "PYTHON=venv\Scripts\python.exe"
:install
if not exist ".env" copy ".env.example" ".env" >nul
"%PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_bloodloop.ps1"
exit /b %ERRORLEVEL%
