# My project, explained: a traffic sign assistant for Tunisian roads

This file is for me: what we built, in what order, why, and how each part works, in plain
words. There is no program code here, only the commands to run things myself (last part).

---

## 1. The idea in one picture

A camera films the road. The program looks at every picture, finds the traffic signs, makes
sure they are real (not a one-picture mistake), and then **tells the driver by voice, in
Arabic**, and writes them on the screen.

```
camera  →  detector  →  tracker + vote  →  alert  →  voice + screen  →  trip summary
```

| Part | Its job, simply | Responsible file |
|---|---|---|
| **Camera / video** | gives the pictures one by one (a live camera through a parallel reader) | app\main.py, app\camera.py |
| **Detector** (YOLO11n) | looks at one picture and says "there is a *speed limit 50* here, 82 % sure" | app\main.py (calls the model) |
| **Tracker** | recognises that the sign in this picture is the same sign as in the previous pictures | app\signs.py |
| **Vote** | the sign is announced only if it was seen several times, for long enough, mostly as the same class | app\signs.py |
| **Alert manager** | says each sign once, urgent ones first, remembers the current speed limit | app\signs.py |
| **Voice** | speaks the sentence (pre-recorded Arabic sentences, so it is instant and smooth) | app\voice.py (sentences in app\signs.py) |
| **Screen** | boxes, speed-limit circle, banner, Arabic text | app\main.py, app\ar_text.py |
| **Trip summary** | at the end: how long, how many signs, which speed limits, a timeline | app\trip.py |
| **Launcher** | the window to choose all the settings and press Start | app\launcher.py |

It must also run on a **small embedded computer** (a Raspberry Pi 5), which is much slower
than my PC. That is the "embedded" part of the project.

---

## 2. Step by step: what we did, and why

### Step 1. The data
* **Street Sign Set**: about 7,400 photos of road signs with their boxes drawn, **63 kinds
  of signs** (speed limits, stop, give way, no entry, warnings, mandatory directions...).
* Split in three: **train** (5,467 photos, to learn), **valid** (1,746, to check progress
  during training) and **test** (160, kept aside to give an honest final score).
* Each photo comes with a small text file: for each sign, its class number and its box.
* The class names start with the family: *prio* (priority), *forb* (forbidden), *warn*
  (warning), *mand* (mandatory), *info* (information).
* Some photos were damaged on my PC: they were replaced with clean copies.

**Responsible files:** data\streetsignset (the photos and labels), data\signs.yaml and
data\classes.csv (the 63 class names), signs_local.yaml (where the photos are on my PC,
written by train_local.py).

### Step 2. The model: YOLO11n
* **YOLO** = "You Only Look Once": it looks at the whole picture in one go and outputs all
  the boxes at once. That is why it is fast.
* **11n** = version 11, size "nano": the smallest one (2.6 million numbers, 5 MB). Small
  enough for a Raspberry Pi.
* **Transfer learning**: we did not start from zero. The model already knew everyday objects
  (it was trained before on a big dataset called COCO). It already knows edges, shapes and
  colours; we only taught it road signs. Much faster training.

**Responsible files:** none of mine: the model comes from the Ultralytics library; my
training scripts (next step) load it.

### Step 3. Training (first on Google Colab, then on my PC)
* **An epoch** = the model sees all 5,467 training photos once. We did 40 epochs.
* After each epoch two files are saved: **last.pt** (to continue if it stops) and **best.pt**
  (the best epoch so far, measured on the valid photos).
* **My two choices** (good to explain at the defense):
  * **No mirror images.** Normally training also uses flipped photos, but a flipped "turn
    left" sign looks like "turn right" with the wrong label. So flipping is off.
  * **Stronger brightness changes**, to imitate night, shadows and sun glare.
* **Problems and fixes:**
  * Colab was training on the processor instead of the graphics card (1.5 h per epoch instead
    of 2 min) → changed the Colab settings to use the GPU.
  * Restarting from the saved file failed with an optimizer error → a small fix that
    converts the saved optimizer state for the GPU.
  * Colab's free GPU time ran out after 29 epochs → finished the last 11 epochs on my PC's
    GTX 1650 (about 3.5 min per epoch).

**Responsible files:** train_colab.ipynb (training on Colab, with the optimizer fix),
train_local.py (the end of the training on my PC, then the test score). Result:
runs\yolo11n_signs\weights\best.pt, copied to best.pt in the main folder.

### Step 4. How good is it? (the scores)
* **IoU** (overlap): how much the predicted box covers the real box. If more than 50 %, the
  box counts as correct.
* **Precision**: of everything it says, how much is right. **Recall**: of all real signs, how
  many it finds.
* **mAP@0.5**: one overall score between 0 and 1 that mixes both, at every confidence level.

| First model (640 px) on the test photos | Score |
|---|---|
| Precision | 0.817 |
| Recall | 0.639 |
| **mAP@0.5** | **0.764** |

**Responsible files:** train_local.py (the evaluate part: test score and per-class scores in
runs\per_class_ap.csv). Charts and confusion matrices: runs\evaluations.

### Step 5. The application
* It reads a webcam or a video, runs the detector on each picture and draws the boxes.
* **Tracking**: a box that overlaps a box of the previous pictures is the same sign. Its
  identity is kept. If the boxes do not overlap enough but their centres are close (less
  than 1.5 box sizes apart), it is also the same sign: on a slow board a sign moves and grows
  a lot between two detections (see step 12).
* **Vote**: every detection of that sign votes for a class, weighted by how sure it is.
  The sign is confirmed when it has at least **3 detections over at least 0.3 seconds**
  and one class has **at least 60 %** of the votes. This removes one-picture mistakes and
  hesitations between two classes.
  * Before, the rule was "5 pictures". But 5 pictures is 0.1 s on my PC (50 pictures per
    second) and 0.8 s on a Raspberry Pi (6 per second). Counting **seconds** instead makes
    the assistant react after the same time on any hardware.
* **Alerts**: each sign is said once; urgent signs (stop, give way, no entry) first; the same
  sign is not repeated for 8 seconds; the last speed limit stays in a red circle on screen.
* **Voice**: English uses the Windows voice. **Arabic** uses the Windows Arabic voice
  "Naayf". At the start, every Arabic sentence (one per sign) is recorded once into small
  sound files, with the silence cut off; alerts then just play the file at 1.3× speed, so
  they are instant and do not stutter.
* **Arabic on the screen**: the normal drawing tool only knows Latin letters. Arabic letters
  change shape depending on where they are in the word, and are written right to left; two
  small libraries handle that, then the text is drawn with the Tahoma font.
* **Camera reader in parallel**: a live camera is read by a separate worker that always keeps
  only the newest picture. So when detection is slow, the program never works on old
  pictures (no growing delay).
* **Trip summary**: at the end, a window shows the duration, number of alerts, alerts by
  kind, most seen signs, the speed limits in order, and a timeline. It is also saved as a
  text file.

**Responsible files:**

| What | File |
|---|---|
| the main loop: read picture, detect, track, alert, draw, save, summary at the end | app\main.py |
| tracker (overlap or close centres), vote, alert manager, English and Arabic sentences | app\signs.py |
| voice (recording and playing the sentences) | app\voice.py |
| Arabic text on the screen | app\ar_text.py |
| camera reader in parallel | app\camera.py |
| trip summary | app\trip.py |
| confidence / size / area filters on the boxes | app\filters.py |
| the launcher window | app\launcher.py |
| automatic checks of all this logic | tests\test_signs.py, tests\test_features.py |

### Step 6. Embedded study: making it fast enough for a small board
* The trained model can be saved in different **formats**, each run by a different engine:

| Format | What it is |
|---|---|
| PyTorch | the training format |
| ONNX | a universal format many engines can run |
| OpenVINO | Intel's engine, fast on processors |
| **OpenVINO INT8** | numbers stored on 8 bits instead of 32: smaller and faster, almost as accurate |
| NCNN | the best for the Raspberry Pi, but can only be measured on a real Pi |

* **Input size**: the picture is shrunk before the detector sees it (640 px or 416 px wide).
  Smaller = faster, but distant signs become a few pixels and are harder to read.

**Responsible file:** app\benchmark.py (exports the model in each format and measures its
speed and score; results in runs\benchmark, exported models in runs\benchmark_work).

### Step 7. A Raspberry Pi 5 simulated on my PC
I have no Pi, so the PC imitates one. Windows can lock a program inside a "job" with limits:
* only **4 processor cores** (like the Pi 5), **no graphics card**, **3.5 GB of memory**,
* and only **26.6 % of the processor time**.

**Calibration**: the official Ultralytics measure says YOLO11n in ONNX at 640 px takes
**147.2 ms per picture on a Pi 5**. I lowered the processor share until my PC gave the same
time (146.8 ms). After that, anything run in the job is "as slow as a Pi 5".

**Real-time mode**: a video is played like a live camera. If the program is too slow, the
pictures shown meanwhile are lost, exactly like on a real board. That makes the delays
honest.

**Responsible files:** app\pi_sim.py (the "job" limits, calibration, speed measurements,
running the assistant as a Pi); the real-time mode itself is in app\main.py.

### Step 8. A model trained at 416 px for the Pi
The 640 px model was trained again for 30 epochs at 416 px, so it learns what signs look
like at that smaller size: test score 0.704 instead of 0.669, and about twice as fast as
640 px on the simulated Pi. (20 more epochs made it worse, 0.686, so they were not kept.)

**Responsible file:** train_small.py. Result: runs\yolo11n_signs_416\weights (best.pt, plus
its ONNX and OpenVINO INT8 versions used by the Pi simulation).

### Step 9. Testing on a real Tunisian drive
* I downloaded a real night drive in Tunis from the YouTube channel **Tunisian Roads**
  (for testing only, not to publish, the channel is credited).
* I made a version of the video whose sound is only the Arabic narration of the assistant.
* **Result: bad.** Street lamps were read as signs, small night signs were misread.
* **Why:**
  * the training photos are mostly daytime, close-up, European signs;
  * at night a far sign is about 15 pixels wide once the 1920 px picture is shrunk to 640;
  * almost no "empty road" photos were in the training, so the model never learned what is
    NOT a sign.
* Quick fix: a higher confidence threshold (0.5 instead of 0.35) removes most street lamps.

**Responsible files:** app\narrate_video.py (the video with only the narration as sound),
app\tune_filters.py (runs the detector once on a clip, compares settings, and makes the
picture sheets of every alert to check by eye).

### Step 10. Teaching it Tunisian roads (one retraining with two new sources)
1. **My own labels**: 254 pictures taken from the drive (at the moments of alerts, and some
   empty road), with the model's guesses drawn on them. I corrected every box with the
   labelling tool. Result: 152 signs in 26 classes, and 137 pictures with no sign at all.
   * They are split **by time**: train = before 13:00 in the video, validation = 13:00 to
     15:00, test = after 15:00. Two pictures 0.6 s apart are almost identical; a random
     split would put twins in train and test and the test would be too easy (cheating).
   * The training pictures count 4 times, because they are few but very valuable.
2. **600 synthetic pictures**: 39 sign drawings from Wikimedia Commons (free licence CC BY-SA,
   the authors must be credited, list in data\wikimedia\licences.csv) pasted onto real
   frames of the drive:
   * small (18 to 130 px), mostly on the right of the road, on a grey pole,
   * tilted, slightly rotated, darkened and tinted orange or white like under lamps,
   * blurred (focus and motion), then noise and image compression added.
   * The box of each pasted sign is known exactly, so the labels are free and perfect.
3. 20 epochs starting from the first model (about 75 minutes on the GTX 1650).

**Responsible files:**

| What | File |
|---|---|
| take pictures from the drive, with the model's guesses | tools\extract_frames.py |
| the labelling tool (opened by label.bat) | tools\label_tool.py |
| split my pictures by time (train / validation / test) | tools\tunisia_split.py |
| download the Wikimedia drawings and their licences | tools\wikimedia_signs.py |
| make the 600 synthetic pictures | tools\make_synthetic.py |
| put everything together, retrain, compare old and new | train_tunisia.py |

Result: runs\yolo11n_signs_tn\weights\best.pt.

| Test | Old model | Retrained |
|---|---|---|
| Street Sign Set test, mAP@0.5 | 0.764 | **0.806** |
| Tunisian test pictures (47), mAP@0.5 | 0.385 | **0.468** |

It became better on Tunisian roads **without forgetting** the original signs (it even
improved there).

**On the last 3.5 minutes of the drive** (never seen in training), every alert checked by eye:

| Model | Alerts | Correct | Not even a sign |
|---|---|---|---|
| old, 640 px | 12 | 4 | 5 |
| retrained, 640 px | 9 | 4 | 1 |
| retrained, **960 px** | 15 | **7** | **0** |

At 960 px the picture is shrunk less, so small signs keep more pixels. On my PC's GPU this
still runs at about 27 pictures per second, so **watch.bat now uses the retrained model at
960 px**.

### Step 11. A second real drive, by day
* Another Tunisian Roads video: Habib Bourguiba avenue to Lac 2, **in daylight**, 18 minutes.
  Tested on the part from 12:16 to the end (6 minutes), in the live version (real time,
  960 px, Arabic). It ran at **29 pictures per second** on my PC.
* I checked all 57 alerts by eye (picture sheet in runs\tune\tunis_lac2_from_12m16_new960):
  * about **41 correct (72 %)**: no entry, keep right, give way, stop, no U-turn, no right
    turn, parking, speed limits 30, 50 and 90...;
  * only **2 not signs at all** (a red and white kerb, a face on an advertisement);
  * the most common mistake: the blue "turn right" sign (horizontal arrow) read as "keep
    right" (diagonal arrow), 5 times.
* **By day the assistant works much better than at night** (about 40 % correct on the night
  test). Night, distance and lamps are the real difficulty, not Tunisia itself.
* YouTube gave this video in a heavy format (AV1); it was converted to H.264, which my PC
  decodes 3 times faster, so live playback is not slowed down. The night videos were later
  converted the same way: in the simulated Pi, decoding AV1 was eating most of the time.

**Responsible files:** app\main.py (the live version, started by watch.bat or the launcher),
app\tune_filters.py (the picture sheet used to check every alert). The download and the
conversion are done with commands, not with a file of mine (see part 4).

### Step 12. Fixing the Raspberry Pi version (it was laggy and barely detected anything)
* On the daytime clip (6 minutes) the simulated Pi gave **only 4 alerts**, while the PC gave
  55. Two causes, found by testing each one separately:
  1. **The Pi model was old**: made before the Tunisian retraining, at 416 px (signs shrunk
     4.6 times). Run on every frame, it gave half the alerts of the PC model.
  2. **The tracker lost the signs**: the Pi processes about 1 picture in 5 of the video.
     Between two of its pictures, a sign near the car moves and grows so much that its two
     boxes hardly overlap. The tracker then thought it was a new sign each time, and the
     vote never reached its 3 detections.
* **Fixes:**
  * the tracker also links two boxes whose **centres are close** (less than 1.5 box sizes),
    not only boxes that overlap;
  * on the Pi a sign is confirmed after **2 detections over 0.15 s** (3 over 0.3 s on the PC),
    because the Pi has fewer pictures;
  * a new Pi model made from the **retrained Tunisian model, at 512 px**, OpenVINO INT8.

| Simulated Pi 5, daytime clip | Pictures per second | Alerts | Agree with the PC |
|---|---|---|---|
| before: old 416 px model, old tracker | 11.1 | 4 | 3 |
| old 416 px model, new tracker | 11.1 | 20 | 15 |
| Tunisian model 416 px, new tracker | 11.1 | 23 | 14 |
| **Tunisian model 512 px, new tracker** | **7.8** | **27** | **24** |

("Agree with the PC" = same sign announced within 3 seconds by the PC version, whose alerts
were checked by eye: about 72 % correct.)
* **watch_pi.bat and the launcher now use the 512 px Tunisian model.**
* The picture in the Pi window stays **choppy** (about 8 pictures per second instead of 50):
  that is honest, a real Pi 5 could not show more while detecting.

**Responsible files:** app\signs.py (tracker: matching by centre distance),
tools\export_pi.py (makes the Pi model: OpenVINO INT8 at a chosen size, into
runs\pi_models), app\pi_sim.py (the Pi models list and the Pi confirmation settings).

### What is still weak (say it honestly at the defense)
* Small round red signs at night are still sometimes read with the wrong number (40 read as
  50, "no U-turn" read as 70). More labelled Tunisian pictures would help most.
* The Pi numbers come from a simulation calibrated on one official measurement, not from a
  real board.
* The Tunisian test is small (47 pictures, one drive, at night).
* Blue arrow signs that look alike (turn right / keep right / the Tunisian split arrow) are
  still confused; labelling some frames of the daytime drive would help.

---

## 3. What is in the folder

| Folder / file | What it is |
|---|---|
| **launcher.bat** | double-click: a window to choose webcam/video, PC/Pi, language, model, outputs, then Start |
| **watch.bat** | double-click: choose a video, watch it live with detection and Arabic voice (PC) |
| **watch_pi.bat** | same, as a simulated Raspberry Pi 5 |
| **label.bat** | double-click: the labelling tool for the Tunisian pictures |
| best.pt, best.onnx | the first trained model (640 px), kept for comparisons |
| signs_local.yaml | tells the training and test scripts where the Street Sign Set photos are |
| requirements.txt | the list of Python libraries the project needs |
| app\ | the assistant: main program, tracker and vote, voice, Arabic text, camera reader, trip summary, Pi simulation, format benchmark, filter tuning, narrated video maker |
| tools\ | helpers for the data: take pictures from a video, labelling tool, Wikimedia download, synthetic pictures, Tunisian split |
| tests\ | automatic checks of the logic (19 tests) |
| train_colab.ipynb, train_local.py | first training (Colab, then finished on the PC) |
| train_small.py | the 416 px model for the Pi |
| train_tunisia.py | the retraining with Tunisian data |
| data\streetsignset | the original dataset |
| data\tunisia | my 254 labelled pictures of the drive |
| data\wikimedia | the 39 sign drawings and their licences |
| data\synthetic | the 600 synthetic pictures |
| data\combined | the lists of pictures used for the retraining |
| videos\ | the Tunisian drives, clips cut from them, the narrated video |
| runs\yolo11n_signs | first model training (its weights, curves) |
| runs\yolo11n_signs_416 | the 416 px model (+ its ONNX and OpenVINO INT8 versions) |
| runs\pi_models | **the Pi versions of the retrained model** (OpenVINO INT8, 416 and 512 px) |
| runs\yolo11n_signs_tn | **the retrained Tunisian model** |
| runs\evaluations | test scores with confusion matrices and curves (good for slides) |
| runs\tune | alert lists and picture sheets of every video comparison |
| runs\pi_sim, runs\benchmark | Pi simulation and format measurements |
| runs\logs | the training logs |
| runs\voice_cache | the recorded Arabic sentences |
| docs\code_report.pdf | the PDF explaining the important code |
| GUIDE.md | the detailed technical guide; DEFENSE.md: the defense notes |
| _archive\ | old and temporary files moved out of the way (can be deleted later) |

---

## 4. All the commands to run it myself

Open **PowerShell**, then always go to the project folder first:

```powershell
cd D:\vision
```

The commands below call the project's own Python directly
(`.\.venv\Scripts\python.exe`), so nothing needs to be activated.

### The launcher window (easiest of all)
Double-click **launcher.bat**. In the window choose:
1. **Source**: a webcam (its number, usually 0) or a video file (Browse...);
2. **Hardware**: this PC, or the simulated Raspberry Pi 5, and the model, and the
   confidence threshold;
3. **Language** Arabic or English, voice on or off;
4. **Outputs**: save the annotated video, and where the alert log and trip summary go.

The preview shows the chosen video (move the slider to look at another moment) or one webcam
picture. Press
**Start**; **Stop** ends it. The exact command and the program's messages appear at the
bottom, so you can also copy the command.

From PowerShell:

```powershell
.\.venv\Scripts\python.exe app\launcher.py
```

### Watch a video live (the .bat files)
Double-click **watch.bat** (PC) or **watch_pi.bat** (simulated Pi), choose a video.
Space = pause, q or Esc = quit, then any key closes the trip summary.
You can also drag a video file onto the .bat file.

The same from PowerShell, on the new daytime drive (the whole 18 minutes; or
`videos\tunis_lac2_from_12m16.mp4` for the part from 12:16):

```powershell
.\watch.bat "D:\vision\videos\tunis_lac2_day.mp4"
```

```powershell
.\watch_pi.bat "D:\vision\videos\tunis_lac2_day.mp4"
```

### Webcam, live (PC, retrained model, Arabic)

```powershell
.\.venv\Scripts\python.exe app\main.py --weights runs\yolo11n_signs_tn\weights\best.pt --imgsz 960 --conf 0.5 --lang ar
```

### Webcam as a simulated Raspberry Pi 5

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py app --model tn512_openvino_int8 --source 0 -- --lang ar --conf 0.5
```

### Useful options of the assistant (add them at the end of a main.py command)

| Option | Effect |
|---|---|
| --lang ar / --lang en | language of the voice and of the text on screen |
| --conf 0.5 | only keep detections at least 50 % sure (fewer false alarms) |
| --no-voice | silent |
| --save out.mp4 | also save the video with the boxes drawn |
| --log alerts.csv | file listing every alert (the summary is saved next to it) |
| --confirm-time 0.3 | how long a sign must be followed before it is announced (seconds) |
| --pick | choose the video in a window |
| --realtime | play a video like a live camera (drops pictures if too slow) |

### Make a video whose sound is only the Arabic narration

```powershell
.\.venv\Scripts\python.exe app\narrate_video.py --video videos\tunis_drive.mp4 --lang ar
```

### Compare models on a clip (picture sheets of every alert, to check by eye)

```powershell
.\.venv\Scripts\python.exe app\tune_filters.py --video videos\tunis_clip_15m-end.mp4 --weights runs\yolo11n_signs_tn\weights\best.pt --imgsz 960 --tag new960
```

Results: runs\tune\<clip name>_<tag>\ (open setting1_crops.jpg).

### Download a YouTube drive and cut a clip
Only for my own tests: these videos are not mine, I do not publish them.
Download in 1080p, preferring the H.264 format (quick to decode; YouTube otherwise often
gives AV1, which is heavier and slows down live playback), without sound:

```powershell
.\.venv\Scripts\yt-dlp.exe -f "bv*[height<=1080][vcodec^=avc1]/bv*[height<=1080]" -o "videos\my_drive.%(ext)s" "PASTE-THE-LINK-HERE"
```

Cut from minute 15 to the end (change 900 = seconds where the clip starts):

```powershell
& (.\.venv\Scripts\python.exe -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())") -ss 900 -i videos\tunis_drive.mp4 -c copy -an videos\my_clip.mp4
```

### Label more Tunisian pictures, then retrain
1. Take pictures from the drive (at the alerts, with the model's guesses):

```powershell
.\.venv\Scripts\python.exe tools\extract_frames.py
```

2. Correct them: double-click **label.bat** (press h in the window for the keys).
3. Make the synthetic pictures again (uses the corrected training pictures):

```powershell
.\.venv\Scripts\python.exe tools\make_synthetic.py
```

4. Retrain (about 75 min; to pause, close it after an epoch; run the same command again to
   continue):

```powershell
.\.venv\Scripts\python.exe train_tunisia.py
```

5. Remake the Pi model from the new weights (512 px, about 4 minutes):

```powershell
.\.venv\Scripts\python.exe tools\export_pi.py --imgsz 512
```

### Raspberry Pi simulation measurements

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py calibrate
```

```powershell
.\.venv\Scripts\python.exe app\pi_sim.py bench
```

### Model formats benchmark (PC)

```powershell
.\.venv\Scripts\python.exe app\benchmark.py --weights best.pt --data signs_local.yaml --out runs\benchmark --work runs\benchmark_work
```

### Check that the logic still works (19 automatic tests)

```powershell
.\.venv\Scripts\python.exe -m unittest discover tests
```

### Rebuild the PDF report of the code

```powershell
.\.venv\Scripts\python.exe docs\make_report.py
```

### Install everything on another computer
Install Python 3.12, then in the project folder:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For a graphics card, install the CUDA version of PyTorch first (see pytorch.org). For the
Arabic voice: Windows Settings > Time & language > Speech > Add voices > Arabic.
