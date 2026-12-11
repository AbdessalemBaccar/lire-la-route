@echo off
rem Check and correct the model's boxes on the Tunisian pictures (press h in the window for help).
cd /d "%~dp0"
".venv\Scripts\python.exe" tools\label_tool.py
pause
