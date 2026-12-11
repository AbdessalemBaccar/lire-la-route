"""Take pictures from the Tunisian drive for labelling, with the model's boxes as a first guess.

    python tools/extract_frames.py

Pictures chosen:
  * at every alert of the narrated run, and 0.6 s before it (the sign a little farther away):
    these contain the right AND the wrong detections that need correcting;
  * 40 random moments without any alert: road with (probably) no sign, so the model also
    learns what is NOT a sign.
Existing labels are never overwritten, so the script can be re-run safely.
"""
import csv
import random
import sys
from pathlib import Path

import cv2
import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "videos" / "tunis_drive.mp4"
ALERTS = ROOT / "runs" / "narrated" / "tunis_drive" / "alerts.csv"
DATA = ROOT / "data" / "tunisia"
EMPTY_FRAMES, MIN_GAP, CONF = 40, 0.4, 0.3


def moments(duration):
    with open(ALERTS, encoding="utf-8") as f:
        alerts = [float(r["time_s"]) for r in csv.DictReader(f)]
    times = [t for a in alerts for t in (a, a - 0.6) if 0 <= t < duration]
    rng = random.Random(0)
    quiet = []
    while len(quiet) < EMPTY_FRAMES:
        t = rng.uniform(0, duration)
        if all(abs(t - a) > 3 for a in alerts):
            quiet.append(t)
    chosen = []
    for t in sorted(times + quiet):
        if not chosen or t - chosen[-1] >= MIN_GAP:
            chosen.append(t)
    return chosen


def main():
    (DATA / "images").mkdir(parents=True, exist_ok=True)
    (DATA / "labels").mkdir(parents=True, exist_ok=True)
    classes = DATA / "classes.txt"
    if not classes.exists():
        names = yaml.safe_load((ROOT / "data" / "streetsignset" / "data.yaml").read_text())["names"]
        classes.write_text("\n".join(names) + "\n", encoding="utf-8")

    cap = cv2.VideoCapture(str(VIDEO))
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    model = YOLO(str(ROOT / "best.pt"))
    new = 0
    for t in moments(duration):
        name = f"tn_{t:07.2f}".replace(".", "_")
        image, label = DATA / "images" / f"{name}.jpg", DATA / "labels" / f"{name}.txt"
        if image.exists():
            continue
        cap.set(cv2.CAP_PROP_POS_FRAMES, round(t * fps))
        ok, frame = cap.read()
        if not ok:
            continue
        cv2.imwrite(str(image), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not label.exists():
            r = model.predict(frame, conf=CONF, verbose=False)[0]
            lines = [f"{int(c)} {x:.6f} {y:.6f} {w:.6f} {h:.6f}"
                     for c, (x, y, w, h) in zip(r.boxes.cls.tolist(), r.boxes.xywhn.tolist())]
            label.write_text("\n".join(lines) + ("\n" if lines else ""))
        new += 1
    total = len(list((DATA / "images").glob("*.jpg")))
    print(f"{new} new pictures, {total} in {DATA / 'images'}")


if __name__ == "__main__":
    sys.exit(main())
