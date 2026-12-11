# Traffic sign assistant (Tunisia)

See `GUIDE.md` for a step-by-step explanation of the project and every command.

Detects road signs, follows them over time and announces them by voice.

## Pipeline
1. **Detector**: YOLO11n trained with `train_colab.ipynb` (63 classes).
2. **Tracker** (`app/signs.py`): links each sign across frames by box overlap.
3. **Temporal vote**: a sign is confirmed after 5 detections with at least 60 % of the
   confidence-weighted votes for one class. This filters one-frame false alarms and flicker.
4. **Alerts**: each sign is announced once, urgent signs first, with a cooldown.
   The last confirmed speed limit stays on screen.
5. **Voice** (`app/voice.py`): the Windows speech engine, running without blocking the video.

## Run on a PC
Copy `best.pt` from Google Drive (`tn_signs/runs/yolo11n_signs/weights/`) into this folder.

```powershell
pip install -r requirements.txt
```

```powershell
python app/main.py --weights best.pt
```

With a video file:

```powershell
python app/main.py --weights best.pt --source road.mp4 --save out.mp4
```

## Run on Colab (video file, no voice)
Upload the `app` folder and a road video named `road.mp4` to the `tn_signs` folder in Drive.
After cell 1 of the training notebook, run in a new cell:

```
!python /content/drive/MyDrive/tn_signs/app/main.py \
  --weights /content/drive/MyDrive/tn_signs/runs/yolo11n_signs/weights/best.pt \
  --source /content/drive/MyDrive/tn_signs/road.mp4 \
  --save /content/drive/MyDrive/tn_signs/out.mp4 \
  --log /content/drive/MyDrive/tn_signs/alerts.csv \
  --no-show --no-voice
```

## Embedded simulation (Raspberry Pi 5, Windows)
`app/pi_sim.py` runs the assistant throttled to Pi 5 resources: 4 cores, no GPU, memory cap,
and a CPU-time cap calibrated on the published Pi 5 ONNX speed. Run in this order:

```powershell
python app/pi_sim.py calibrate
```

```powershell
python app/pi_sim.py bench
```

```powershell
python app/pi_sim.py make-video
```

```powershell
python app/pi_sim.py run
```

`bench` needs the exported models from `app/benchmark.py`. Results go to `runs/pi_sim`.

## Tests
```powershell
python -m unittest discover tests
```

## Known limitations
* A speed limit stays displayed until another speed sign is confirmed; the end of a
  limited zone is not detected.
* The tracker matches boxes by overlap, so a very low frame rate or strong camera shake
  can split one sign into two tracks.
* Signs are not checked for which lane or road they apply to.
* The dataset is not specific to Tunisia; accuracy on Tunisian roads must be measured
  on local footage.

## Data
Street Sign Set by Alessandro Ferrante, CC BY 4.0.
