@echo off
rem Same as watch.bat, but running as a simulated Raspberry Pi 5 (4 throttled cores, no GPU).
rem Model: retrained with Tunisian data, 512 px, OpenVINO INT8 (about 8 pictures per second).
rem Double-click to choose a video, or drag a video file onto this file.
cd /d "%~dp0"
set SRC=%~1
if "%SRC%"=="" set SRC=pick
".venv\Scripts\python.exe" app\pi_sim.py app --model tn512_openvino_int8 --source "%SRC%" -- --lang ar --conf 0.5
pause
