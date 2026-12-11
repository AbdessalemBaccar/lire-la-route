@echo off
rem Watch a road video live with the detector and Arabic voice, on this PC (GPU).
rem Model: retrained with Tunisian data, run at 960 px (reads small signs better), conf 0.5.
rem Double-click to choose a video, or drag a video file onto this file.
rem Space: pause.  q or Esc: quit.  At the end: trip summary (any key closes it).
cd /d "%~dp0"
set MODEL=--weights runs\yolo11n_signs_tn\weights\best.pt --imgsz 960 --conf 0.5
if "%~1"=="" (
  ".venv\Scripts\python.exe" app\main.py %MODEL% --pick --realtime --lang ar
) else (
  ".venv\Scripts\python.exe" app\main.py %MODEL% --source "%~1" --realtime --lang ar
)
pause
