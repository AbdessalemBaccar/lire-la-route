# Project guide: traffic sign assistant

What was done, why, how to run everything, and what is left.
All commands are PowerShell, run from `D:\vision`.

---

## Part 1. What we did, step by step

### 1. The goal
A driver assistant that watches the road through a camera, recognises traffic signs, and
announces them by voice. It must be fast enough for a small embedded board and must not
raise false alarms.

The system has five parts:

```
camera -> detector (YOLO) -> tracker -> temporal vote -> alerts -> voice
```

### 2. The data
**Street Sign Set** (Alessandro Ferrante, CC BY 4.0): 63 sign classes in YOLO format.

| Split | Images | Used for |
|---|---|---|
| train | 5,467 | learning |
| valid | 1,746 | choosing the best epoch during training |
| test | 160 | the final, honest score: never seen during training |

Each image has a `.txt` label file: one line per sign, with the class number and the box
(centre x, centre y, width, height, all between 0 and 1).

Class names start with a family: `prio_` priority, `forb_` prohibition, `warn_` warning,
`mand_` mandatory, `info_` information.

### 3. The model: YOLO11n
YOLO looks at the whole image once and outputs boxes with a class and a confidence.
**YOLO11n** ("nano") is the smallest version: 2.6 million parameters, 5.5 MB. Small means
fast on weak hardware, at the cost of some accuracy on small, distant signs.

We did not start from zero. The model was **pretrained** on COCO (everyday objects), then
**fine-tuned** on road signs. This is called transfer learning: the early layers already
know edges, shapes and colours, so training is much shorter.

### 4. Training on Google Colab (`train_colab.ipynb`)
Settings: 40 epochs, images of 640 px, batch of 16 images, stop early if the validation score
does not improve for 12 epochs.

**Your own choices (explain these to the professor):**
* `fliplr=0.0`: no left-right mirroring. A mirrored "turn left" sign looks like "turn right"
  but would keep the "turn left" label, which teaches the model wrong things.
* `hsv_v=0.5`: stronger random brightness changes, to imitate night, shade and glare.

**What went wrong, and how it was fixed:**
1. **Training ran on the CPU.** The Colab runtime had no GPU selected, so each epoch took
   about 1.5 hours instead of 2 minutes. The log showed `torch ... +cpu` and `GPU_mem 0G`.
   Fix: Runtime > Change runtime type > T4 GPU.
2. **Resuming failed with an optimizer error.** The checkpoint saved on CPU stored the
   optimizer state in a form the fast GPU ("fused") optimizer refused. Fix: a small function
   that switches to the standard optimizer and moves its state to the GPU before training.
3. **Colab's free GPU limit was reached** after 29 epochs.
4. **Training was finished on your PC** (NVIDIA GTX 1650, 4 GB) with `train_local.py`, with
   the batch reduced to 8 to fit in 4 GB. Epochs 30 to 40 took about 3.5 minutes each.

An **epoch** is one pass over all training images. A **checkpoint** (`last.pt`) saves the
model after each epoch, which is why nothing was lost when Colab stopped. `best.pt` is the
epoch with the best validation score.

### 5. Fixing the dataset
Some image files on the PC were damaged (68 in train and valid, 5 in test). They were
replaced with fresh copies from Hugging Face. The originals are in `data\damaged_backup`.
The final test therefore covers all 160 images.

### 6. How the model is scored

| Measure | Meaning | Your 640 px model |
|---|---|---|
| Precision | of the signs it reports, the share that are right | 0.817 |
| Recall | of the real signs, the share it finds | 0.639 |
| mAP@0.5 | overall quality; a box counts as correct if it overlaps the true box by at least 50 % (IoU 0.5) | 0.764 |
| mAP@0.5:0.95 | the same, averaged over stricter overlaps | 0.700 |

**IoU** (intersection over union) = overlap area / combined area of two boxes.
Precision and recall depend on the confidence threshold; mAP summarises all thresholds, so it
is the steadier measure. Weakest classes: `warn_sharp_right_curve`, `mand_go_right`,
`forb_speed_over_60`. Several classes have only 1 or 2 test signs, so their scores are
unstable.

(Earlier evaluations gave 0.773 / 0.765 mAP@0.5 for the same model: small differences come
from the batch size used for evaluation and from the replaced images.)

### 7. The application (`app\`)
* `main.py`: reads the camera or a video, runs the detector on each frame, draws boxes, shows
  the current speed limit, prints, logs and speaks the alerts.
* `signs.py`:
  * **Tracker**: links a box in this frame to a box in the last frames when they overlap
    (IoU at least 0.3), so one sign keeps one identity.
  * **Temporal vote**: each detection votes for its class, weighted by its confidence. A sign
    is confirmed only after **5 detections** with at least **60 %** of the votes. This removes
    one-frame false alarms and class flicker. Cost: a delay of 5 frames.
  * **Alerts**: each sign is said once; urgent signs first (stop, give way, no entry); the
    same class is not repeated for 8 seconds; the last speed limit stays on screen.
* `voice.py`: Windows' built-in speech engine in a separate process, so speaking never
  freezes the video.
* `tests\test_signs.py`: 7 unit tests of the tracker and alert logic.

### 8. Embedded study: model formats (`app\benchmark.py`)
The trained model can be saved in several formats:

| Format | What it is |
|---|---|
| PyTorch (`.pt`) | the training format |
| ONNX (`.onnx`) | a standard format that many runtimes can execute |
| OpenVINO | Intel's runtime, optimised for Intel CPUs |
| OpenVINO INT8 | numbers stored on 8 bits instead of 32: smaller and faster, slightly less accurate. "Calibrated" on sample images |
| NCNN | the fastest format on a Raspberry Pi (ARM CPU); cannot be measured fairly on an Intel PC |

Input size also matters: 416 px has about 42 % of the pixels of 640 px, so it is about twice
as fast, but small signs become harder to see.

### 9. The Raspberry Pi 5 simulation (`app\pi_sim.py`)
You have no Pi, and Docker could not run (virtualisation is off in the BIOS), so the Pi is
imitated on the PC with a Windows **job object**, a container for processes that Windows
enforces:
* 4 physical CPU cores (a Pi 5 has 4),
* no GPU,
* memory capped at 3.5 GB (a 4 GB board minus the operating system),
* **CPU time capped at 26.6 %**.

**Calibration:** Ultralytics publishes 147.2 ms per image for YOLO11n in ONNX at 640 px on a
Raspberry Pi 5. The CPU cap was tuned until your PC gave the same time (146.8 ms). After
that, everything run in the job is "as slow as a Pi 5".

**Limits to state honestly:** only ONNX is calibrated; other formats keep Intel speed ratios,
which may differ on ARM. The test video is a slideshow of test images. Repeated timings vary
by up to about 25 %.

**Real-time playback:** with `--realtime`, a video file is played like a live camera: if
processing is slow, the frames shown meanwhile are lost. That is what makes the alert delay
realistic.

### 10. A faster model for the Pi (`train_small.py`)
The 640 px model was trained 30 more epochs at **416 px**, so that it learns how signs look
at that size.

| Model | Test mAP@0.5 | Simulated Pi 5, OpenVINO INT8 |
|---|---|---|
| 640 px model at 640 px | **0.764** | about 6 to 9 FPS |
| 640 px model run at 416 px | 0.669 | (not exported in INT8) |
| fine-tuned at 416 px | 0.704 | **about 14 to 18 FPS** |

20 further epochs did **not** help (0.686): restarting the learning rate disturbed a model
that had already settled. The first 416 px model is kept.

**Conclusion:** 640 px for accuracy, fine-tuned 416 px for reaction time. At 18 FPS the
5-frame confirmation takes about 0.3 s; at 6 FPS it takes about 0.8 s. (This is why the
app now confirms by time instead, see Part 2.)

### 11. Retraining with Tunisian data (`train_tunisia.py`)
On a real Tunisian night drive the model was weak: few night pictures, small signs, Tunisian
variants. One retraining added two kinds of data:
* **254 frames of the drive, labelled by hand** (`label.bat`). Split by **time** (train
  before 13:00, validation 13:00-15:00, test after 15:00), because frames 0.6 s apart are
  near-copies and a random split would cheat. Training frames count 4 times.
* **600 synthetic pictures** (`tools\make_synthetic.py`): 39 sign drawings from Wikimedia
  Commons (CC BY-SA, credits in `data\wikimedia\licences.csv`) pasted on training frames of
  the drive, small, tilted, darkened and tinted like at night, blurred, on a pole.

20 epochs from the 640 px model, about 75 min on the GTX 1650:

| Test set | Old model | Retrained |
|---|---|---|
| StreetSignSet test, mAP@0.5 | 0.764 | **0.806** |
| Tunisian test frames (47), mAP@0.5 | 0.385 | **0.468** |

On the last 3.5 min of the drive (never used in training), conf 0.5, every alert checked by eye:

| Model, input size | Alerts | Correct | Not even a sign (lamps, lights) |
|---|---|---|---|
| old, 640 | 12 | 4 | 5 |
| retrained, 640 | 9 | 4 | 1 |
| retrained, **960** | 15 | **7** | **0** |

The retrained model no longer mistakes lamps for signs. At 960 px small signs have more
pixels, so more of them are read correctly. Remaining errors are mostly small round red signs
read as the wrong number (40 as 50, no-U-turn as 70). 960 px costs about 2.3 times more
computation: fine on the PC GPU, too slow for the Pi.

---

## Part 2. How to run it

The Python environment is `D:\vision\.venv`. These commands call its Python directly, so no
activation is needed. Press **q** in the video window to stop.

### A. On your PC hardware (GTX 1650 GPU)
Webcam, with window and voice (best accuracy, 640 px model):

```powershell
.\.venv\Scripts\python.exe app\main.py --weights best.pt
```

A video file, saving the annotated result:

```powershell
.\.venv\Scripts\python.exe app\main.py --weights best.pt --source road.mp4 --save out.mp4
```

The fast 416 px model on the PC:

```powershell
.\.venv\Scripts\python.exe app\main.py --weights runs\yolo11n_signs_416\weights\best.pt --imgsz 416
```

Arabic voice (first install one in Windows: Settings > Time & language > Speech >
Add voices > Arabic). It works the same way with `app\pi_sim.py app -- --lang ar`:

```powershell
.\.venv\Scripts\python.exe app\main.py --weights best.pt --lang ar
```

The Arabic sentences are in `app\signs.py` (the `ARABIC` table). With `--lang ar` the text on
screen is in Arabic too (`app\ar_text.py`: letters joined with `arabic-reshaper`, right-to-left
order with `python-bidi`, drawn with the Tahoma font). On the first run the app records every sentence once into `runs\voice_cache`
(about 2 s); alerts then play from those files at 1.3 times normal speed, without the
stutter of live speech. After editing a sentence, delete `runs\voice_cache` to re-record.

Useful options: `--no-voice`, `--conf 0.5` (fewer but surer detections), `--log alerts.csv`,
`--confirm-time 0.3` and `--min-hits 3` (a sign is announced after at least 3 detections
over at least 0.3 s), `--max-gap 0.5` (a sign not seen for 0.5 s is forgotten).

Confirmation is measured in **seconds**, not frames, so the assistant reacts after the same
time on the 50 FPS PC and on a 6 FPS Raspberry Pi (5 frames used to mean 0.1 s or 0.8 s).
A live camera is read in its own thread (`app\camera.py`) that keeps only the newest frame,
so a slow detector never works on old pictures. When the program ends it shows a **trip
summary** (duration, alerts by kind, most seen signs, speed limits in order, timeline);
press a key to close it. It is also saved next to the log, e.g. `alerts_summary.txt`.

The model retrained with Tunisian data (section 11) at a larger input size:

```powershell
.\.venv\Scripts\python.exe app\main.py --weights runs\yolo11n_signs_tn\weights\best.pt --imgsz 960 --pick --realtime --lang ar --conf 0.5
```

### Watch a video live (easiest)
Double-click **`watch.bat`** in `D:\vision`, choose a video, and it plays at its real speed
with the detections drawn and the Arabic voice. You can also drag a video file onto
`watch.bat`. **`watch_pi.bat`** does the same as a simulated Raspberry Pi 5.
Space pauses, q or Esc quits. The same from PowerShell:

```powershell
.\.venv\Scripts\python.exe app\main.py --weights best.pt --pick --realtime --lang ar
```

Make a video file with only the narration as sound (no window):

```powershell
.\.venv\Scripts\python.exe app\narrate_video.py --video videos\tunis_drive.mp4 --lang ar
```

### Settings for real dashcam video
On the Tunisian night drive, the default confidence (0.35) let street lamps through as
"speed limit" or "parking". Use a higher threshold; `--min-box` and `--roi` are also available:

```powershell
.\.venv\Scripts\python.exe app\main.py --weights best.pt --pick --realtime --lang ar --conf 0.5
```

Compare settings on a clip (detector runs once, crops of every alert are saved to
`runs\tune\`):

```powershell
.\.venv\Scripts\python.exe app\tune_filters.py --video videos\tunis_clip_6m-9m.mp4
```

### Labelling Tunisian pictures
Double-click **`label.bat`**. Press `h` in the window for the keys. The pictures are in
`data\tunisia\images`, made by `tools\extract_frames.py`.

### B. As a simulated Raspberry Pi 5
`watch_pi.bat` and the launcher use the retrained Tunisian model at 512 px, OpenVINO INT8
(`tn512_openvino_int8`, made by `tools\export_pi.py`). With it, and with the tracker that also
links boxes with close centres, the daytime clip gives 27 alerts (24 agreeing with the PC)
instead of 4; see PROJECT_EXPLAINED.md, step 12. From PowerShell:
`app\pi_sim.py app --model tn512_openvino_int8 --source pick -- --lang ar --conf 0.5`.

The older Pi model (fine-tuned 416 px, OpenVINO INT8), webcam, window and voice:

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py app
```

The most accurate model instead:

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py app --model openvino_int8_640
```

A video file (played in real time, like a camera):

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py app --source road.mp4
```

Pass extra `main.py` options after `--`, for example without voice:

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py app -- --no-voice
```

Models for `--model`: `pytorch_640`, `onnx_640`, `onnx_416`, `openvino_640`,
`openvino_int8_640`, `ft416_onnx`, `ft416_openvino_int8`.

Watch the FPS in the top-left corner: it should be far lower than on the PC.

### C. Re-make the measurements
Calibration (only after a change of PC or drivers):

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py calibrate
```

Speed of every format on the simulated Pi:

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py bench
```

Whole assistant, PC against simulated Pi, on the test video:

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py run --formats onnx_640 openvino_int8_640 ft416_openvino_int8
```

Unit tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover tests
```

Results are written to `runs\pi_sim\` and `runs\benchmark\`.

### Where things are

| Path | Content |
|---|---|
| `best.pt`, `best.onnx` | the 640 px model |
| `runs\yolo11n_signs\` | 640 px training curves and logs |
| `runs\yolo11n_signs_416\weights\` | the 416 px model, its ONNX and OpenVINO INT8 versions |
| `runs\benchmark_work\` | other exported formats |
| `runs\per_class_ap.csv` | score of each class |
| `runs\compare_416.csv` | 640 vs 416 accuracy |
| `runs\pi_sim\` | Pi simulation tables, test video, alert logs |
| `DEFENSE.md` | numbers and answers for the oral defense |

---

## Part 3. Plan for the remaining steps

| # | Step | Why | Time |
|---|---|---|---|
| 1 | **Back up** `best.pt`, `runs\yolo11n_signs_416\weights\`, `runs\pi_sim\` and `DEFENSE.md` to Google Drive and a USB stick | a crash or format must not cost the results | 15 min |
| 2 | **Try the live demo** with the webcam, on the PC and as a Pi (Part 2), showing signs on your phone | check camera, window and voice before the defense | 30 min |
| 3 | **Film a real road video** (as a passenger or with a fixed phone; never handle the phone while driving), 3 to 5 minutes, in daylight | the dataset is not Tunisian; this is the only test on real local signs | 1 h |
| 4 | **Run it** on PC and as a Pi with `--save`, then count announced, missed and false signs, and fill the "Road video" section of `DEFENSE.md` | gives honest real-world numbers and failure examples | 1 to 2 h |
| 5 | Optional: **compare `--min-hits 3` and 5** on that video as a Pi | shows the speed / false-alarm trade-off of your own vote | 30 min |
| 6 | **Make the slides** (8 slides, outline in `DEFENSE.md`), with the tables, one training curve from `runs\yolo11n_signs\results.png`, and screenshots | the presentation | 3 to 4 h |
| 7 | **Rehearse**: explain each file in your own words, and answer the questions in `DEFENSE.md` aloud | the professor will ask how it works and what is yours | 1 to 2 h |
| 8 | **Prepare a fallback**: keep `out.mp4`, `alerts.csv` and screenshots ready if the live demo fails | demos fail | 15 min |

**Future work to mention (not needed now):** collect and label Tunisian sign images; test on a
real Raspberry Pi 5 with the NCNN format; detect the end of a speed-limit zone; test at night.
