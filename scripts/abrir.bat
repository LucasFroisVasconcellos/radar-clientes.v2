@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" ( echo Rode antes o scripts\preparar.bat & exit /b 1 )
".venv\Scripts\python.exe" -m radar2
