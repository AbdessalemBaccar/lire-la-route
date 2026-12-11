@echo off
rem Opens the launcher window: choose webcam or video, PC or simulated Raspberry Pi 5,
rem language, voice, model, confidence and outputs, then press Start.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" app\launcher.py
