@echo off
setlocal
python -X utf8 "%~dp0desktop.py"
if errorlevel 1 pause
