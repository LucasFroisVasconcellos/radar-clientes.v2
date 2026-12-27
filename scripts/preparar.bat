@echo off
setlocal
cd /d "%~dp0.."
py -3.13 --version >nul 2>&1 || ( echo Falta o Python 3.13. Instale por python.org e tente de novo. & exit /b 1 )
if not exist ".venv" py -3.13 -m venv .venv || exit /b 1
".venv\Scripts\python.exe" -m pip install --require-hashes --only-binary :all: -r requirements.lock || exit /b 1
echo Pronto.
