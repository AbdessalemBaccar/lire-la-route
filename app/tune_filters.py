"""Compare filter settings on a video without re-running the detector for each one.

1) The detector runs once on every frame with a low threshold; its boxes are cached.
2) Each setting (confidence, minimum box size, area of interest) is replayed through the
   real tracker and alert logic in a second, so many settings can be compared.
3) For the alerts of each setting, a sheet of image crops is saved, to check them by eye.

    python app/tune_filters.py --video videos/tunis_clip_6m-9m.mp4
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from filters import FULL, keep  # noqa: E402
from signs import AlertManager, Detection, Tracker, phrase  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LOW_CONF = 0.2

# name, confidence, min box (pixels), area of interest
SETTINGS = [
    ("now (conf 0.35)", 0.35, 0, FULL),
    ("conf 0.50", 0.50, 0, FULL),
    ("conf 0.60", 0.60, 0, FULL),
    ("conf 0.50 + box 24", 0.50, 24, FULL),
    ("conf 0.50 + box 24 + area", 0.50, 24, (0.0, 0.0, 1.0, 0.85)),
    ("conf 0.60 + box 24 + area", 0.60, 24, (0.0, 0.0, 1.0, 0.85)),
]


def detect_once(video, weights, imgsz, cache):
    if cache.exists():
        return json.loads(cache.read_text())
    from ultralytics import YOLO
    model = YOLO(weights, task="detect")
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frames, n = [], 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        r = model.predict(frame, conf=LOW_CONF, imgsz=imgsz, verbose=False)[0]
        frames.append([[*map(float, b), int(c), float(s)] for b, c, s in
                       zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist())])
        n += 1
        if n % 1000 == 0:
            print(f"  {n} frames")
    data ={"fps": fps, "width": cap.get(cv2.CAP_PROP_FRAME_WIDTH),
            "height": cap.get(cv2.CAP_PROP_FRAME_HEIGHT), "names": model.names, "frames": frames}
    cache.write_text(json.dumps(data))
    return data


def replay(data, conf, min_box, roi):
    names = {int(k): v for k, v in data["names"].items()}
    w, h, fps = data["width"], data["height"], data["fps"]
    # same confirmation rule as the app's defaults (3 detections over 0.3 s)
    tracker = Tracker(min_hits=3, min_time=0.3, max_gap=0.5)
    manager, alerts = AlertManager(), []
    for i, boxes in enumerate(data["frames"]):
        dets = [Detection(tuple(b[:4]), names[b[4]], b[5]) for b in boxes
                if b[5] >= conf and keep(b[:4], w, h, min_box, roi)]
        seen = tracker.update(dets, i / fps)
        for a in manager.update(tracker, seen, i / fps):
            track = next(t for t in seen if t.id == a.track_id)
            alerts.append({"time_s": round(a.time, 2), "frame": i, "class": a.label,
                           "message": a.text, "box": [round(v) for v in track.box],
                           "mean_conf": round(track.votes[a.label] / track.hits, 2)})
    return alerts


def crop_sheet(video, alerts, path, cols=6, size=200):
    """Each alert: the sign enlarged with some context, and what was said."""
    if not alerts:
        return
    cap = cv2.VideoCapture(str(video))
    tiles = []
    for a in alerts:
        cap.set(cv2.CAP_PROP_POS_FRAMES, a["frame"])
        ok, frame = cap.read()
        if not ok:
            continue
        x1, y1, x2, y2 = a["box"]
        side = max(x2 - x1, y2 - y1) * 3 + 40
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        H, W = frame.shape[:2]
        X1, Y1 = max(0, cx - side // 2), max(0, cy - side // 2)
        X2, Y2 = min(W, X1 + side), min(H, Y1 + side)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 1)
        tile = cv2.resize(frame[Y1:Y2, X1:X2], (size, size))
        label = np.zeros((34, size, 3), np.uint8)
        cv2.putText(label, f"{len(tiles) + 1}. {a['message']}"[:30], (4, 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
        cv2.putText(label, f"t={a['time_s']}s conf {a['mean_conf']}", (4, 29),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, (180, 180, 180), 1)
        tiles.append(np.vstack([tile, label]))
    blank = np.zeros_like(tiles[0])
    rows = [np.hstack(tiles[i:i + cols] + [blank] * (cols - len(tiles[i:i + cols])))
            for i in range(0, len(tiles), cols)]
    cv2.imwrite(str(path), np.vstack(rows))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--video", required=True)
    p.add_argument("--weights", default=str(ROOT / "best.pt"))
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--tag", default="", help="name added to the output folder (e.g. old / new model)")
    args = p.parse_args()
    video = Path(args.video)
    out = ROOT / "runs" / "tune" / (video.stem + (f"_{args.tag}" if args.tag else ""))
    out.mkdir(parents=True, exist_ok=True)
    data = detect_once(video, args.weights, args.imgsz, out / "detections.json")

    rows = []
    for k, (name, conf, min_box, roi) in enumerate(SETTINGS):
        alerts = replay(data, conf, min_box, roi)
        tag = f"setting{k}"
        with open(out / f"{tag}_alerts.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, ["time_s", "frame", "class", "message", "box", "mean_conf"])
            w.writeheader()
            w.writerows(alerts)
        crop_sheet(video, alerts, out / f"{tag}_crops.jpg")
        rows.append((tag, name, len(alerts)))
    print(f"\n{len(data['frames'])} frames, results in {out}")
    for tag, name, n in rows:
        print(f"{tag}: {name:30s} {n} alerts")


if __name__ == "__main__":
    main()
