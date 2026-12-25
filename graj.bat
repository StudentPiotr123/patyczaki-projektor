@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe gra.py
if errorlevel 1 pause
