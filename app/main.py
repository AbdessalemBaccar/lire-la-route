"""Real-time traffic sign assistant.

Webcam:      python app/main.py --weights best.pt
Video file:  python app/main.py --weights best.pt --source road.mp4 --save out.mp4
Watch a video live: python app/main.py --weights best.pt --pick --realtime --lang ar
Press space to pause, q or Esc to quit.
At the end a trip summary is shown and saved next to the alert log (alerts_summary.txt).
"""
import argparse
import csv
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from ar_text import put_text, text_size
from camera import LatestFrame
from filters import FULL, keep
from signs import AlertManager, Detection, Tracker, phrase
from trip import summarise
from voice import Voice

GREEN, GREY, WHITE, BLACK, RED = (0, 200, 0), (150, 150, 150), (255, 255, 255), (0, 0, 0), (0, 0, 220)
FONT = cv2.FONT_HERSHEY_SIMPLEX
WINDOW = "Traffic sign assistant  (space: pause, q: quit)"


def window_open():
    return cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) >= 1


def parse_args():
    p = argparse.ArgumentParser(description="Traffic sign detection with voice alerts")
    p.add_argument("--weights", required=True, help="trained model (best.pt or best.onnx)")
    p.add_argument("--source", default="0", help="camera number or video file")
    p.add_argument("--conf", type=float, default=0.35, help="detector confidence threshold")
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--min-hits", type=int, default=3, help="detections needed to confirm a sign")
    p.add_argument("--confirm-time", type=float, default=0.3,
                   help="a sign must also be followed for this many seconds before it is "
                        "announced (the same on a fast PC and a slow Raspberry Pi)")
    p.add_argument("--max-gap", type=float, default=0.5,
                   help="forget a sign not detected for this many seconds")
    p.add_argument("--cooldown", type=float, default=8.0, help="seconds before repeating an alert")
    p.add_argument("--save", help="write the annotated video to this file")
    p.add_argument("--log", default="alerts.csv", help="CSV file listing every alert")
    p.add_argument("--no-show", action="store_true", help="no window (for Colab)")
    p.add_argument("--no-voice", action="store_true")
    p.add_argument("--lang", default="en", choices=["en", "ar"],
                   help="language of the voice and of the text on screen "
                        "(the Arabic voice needs a Windows Arabic voice)")
    p.add_argument("--realtime", action="store_true",
                   help="play a video file like a live camera: frames that arrive while the "
                        "previous one is processed are dropped (used by the embedded simulation)")
    p.add_argument("--min-box", type=float, default=0,
                   help="ignore boxes smaller than this many pixels (too small to read)")
    p.add_argument("--roi", type=float, nargs=4, default=list(FULL), metavar=("X1", "Y1", "X2", "Y2"),
                   help="only keep boxes whose centre is in this area (fractions of the frame), "
                        "e.g. 0 0 1 0.85 ignores the bottom 15 %%")
    p.add_argument("--pick", action="store_true", help="choose the video file in a window")
    p.add_argument("--display-width", type=int, default=1280,
                   help="shrink the window to this width (the saved video keeps full size)")
    args = p.parse_args()
    if args.pick:
        args.source = pick_video()
    return args


def pick_video():
    from tkinter import Tk, filedialog
    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    path = filedialog.askopenfilename(
        title="Choose a road video",
        filetypes=[("Videos", "*.mp4 *.avi *.mov *.mkv *.webm"), ("All files", "*.*")])
    root.destroy()
    if not path:
        raise SystemExit("No video chosen")
    return path


def draw(frame, tracker, seen, alerts_text, limit, fps, lang="en"):
    for t in seen:
        ok = tracker.confirmed(t)
        colour = GREEN if ok else GREY
        x1, y1, x2, y2 = (int(v) for v in t.box)
        cv2.rectangle(frame, (x1, y1), (x2, y2), colour, 2)
        if ok and lang == "ar":
            text = phrase(t.label, "ar")
            put_text(frame, text, x2, max(y1 - text_size(text, 24)[1] - 4, 0), 24, colour, "right")
        elif ok:
            cv2.putText(frame, phrase(t.label), (x1, max(y1 - 6, 15)), FONT, 0.6, colour, 2)
    h, w = frame.shape[:2]
    cv2.putText(frame, f"{fps:.1f} FPS", (10, 25), FONT, 0.7, WHITE, 2)
    if limit is not None:
        centre = (w - 60, 60)
        cv2.circle(frame, centre, 45, WHITE, -1)
        cv2.circle(frame, centre, 45, RED, 8)
        (tw, th), _ = cv2.getTextSize(str(limit), FONT, 1.0, 3)
        cv2.putText(frame, str(limit), (centre[0] - tw // 2, centre[1] + th // 2), FONT, 1.0, BLACK, 3)
    if alerts_text and lang == "ar":
        cv2.rectangle(frame, (0, h - 50), (w, h), BLACK, -1)
        put_text(frame, alerts_text, w - 12, h - 44, 30, WHITE, "right")
    elif alerts_text:
        cv2.rectangle(frame, (0, h - 45), (w, h), BLACK, -1)
        cv2.putText(frame, alerts_text, (10, h - 14), FONT, 0.8, WHITE, 2)


def summary_card(lines, lang, max_lines=24):
    """A picture of the trip summary, shown in the window at the end."""
    if len(lines) > max_lines:
        lines = lines[:max_lines - 1] + ["..."]
    card = np.zeros((40 + 34 * len(lines), 900, 3), np.uint8)
    for i, line in enumerate(lines):
        size, colour = (32, GREEN) if i == 0 else (24, WHITE)
        if lang == "ar":
            put_text(card, line.strip(), 880, 20 + 34 * i, size, colour, "right")
        else:
            put_text(card, line, 20, 20 + 34 * i, size, colour)
    return card


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Arabic in the console
    args = parse_args()
    live = args.source.isdigit()
    cap = cv2.VideoCapture(int(args.source) if live else args.source)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video source: {args.source}")
    source_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    model = YOLO(args.weights, task="detect")
    realtime = live or args.realtime
    if args.realtime:
        # Load the model fully before the clock starts, as a device would at boot.
        ok, first = cap.read()
        if ok:
            model.predict(first, conf=args.conf, imgsz=args.imgsz, verbose=False)
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    # A live camera is read in its own thread, which always keeps the newest frame.
    camera = LatestFrame(cap) if live else None
    position = 0  # index of the next frame in a video file
    tracker = Tracker(min_hits=args.min_hits, min_time=args.confirm_time, max_gap=args.max_gap)
    all_alerts = []
    manager = AlertManager(cooldown=args.cooldown)
    voice = Voice(enabled=not args.no_voice, lang=args.lang)
    if voice.name:
        print("Voice:", voice.name)
    voice.prepare(phrase(name, args.lang) for name in model.names.values())
    writer = None
    banner, banner_until = "", 0.0
    frames, infer_total = 0, 0.0
    start = previous = time.monotonic()
    fps = 0.0

    try:
        with open(args.log, "w", newline="", encoding="utf-8") as log_file:
            log = csv.writer(log_file)
            log.writerow(["time_s", "track_id", "class", "message"])
            while True:
                if args.realtime and not live:
                    # Like a live camera: wait for the next frame if we are early,
                    # skip the frames shown during processing if we are late.
                    elapsed = time.monotonic() - start
                    if position / source_fps > elapsed:
                        time.sleep(position / source_fps - elapsed)
                    due = int((time.monotonic() - start) * source_fps)
                    while position < due and cap.grab():
                        position += 1
                ok, frame = camera.read() if camera else cap.read()
                if not ok:
                    break
                position += 1
                # A video file normally uses its own clock, so results do not depend on PC speed.
                now = time.monotonic() - start if realtime else frames / source_fps

                t0 = time.perf_counter()
                result = model.predict(frame, conf=args.conf, imgsz=args.imgsz, verbose=False)[0]
                infer_total += time.perf_counter() - t0
                fh, fw = frame.shape[:2]
                detections = [
                    Detection(tuple(box), result.names[int(cls)], float(conf))
                    for box, cls, conf in zip(result.boxes.xyxy.tolist(),
                                              result.boxes.cls.tolist(),
                                              result.boxes.conf.tolist())
                    if keep(box, fw, fh, args.min_box, args.roi)
                ]

                seen = tracker.update(detections, now)
                alerts = manager.update(tracker, seen, now)
                all_alerts += alerts
                for a in alerts:
                    print(f"[{a.time:7.2f}s] {a.text}")
                    log.writerow([f"{a.time:.2f}", a.track_id, a.label, a.text])
                    voice.say(phrase(a.label, args.lang))
                if alerts:
                    banner = " | ".join(phrase(a.label, args.lang) for a in alerts)
                    banner_until = now + 3.0

                tick = time.monotonic()
                fps = 0.9 * fps + 0.1 / max(tick - previous, 1e-6)
                previous = tick
                frames += 1

                draw(frame, tracker, seen, banner if now < banner_until else "",
                     manager.current_limit, fps, args.lang)
                if args.save:
                    if writer is None:
                        h, w = frame.shape[:2]
                        writer = cv2.VideoWriter(args.save, cv2.VideoWriter_fourcc(*"mp4v"),
                                                 source_fps, (w, h))
                    writer.write(frame)
                if not args.no_show:
                    h, w = frame.shape[:2]
                    if w > args.display_width:
                        frame = cv2.resize(frame, (args.display_width, int(h * args.display_width / w)))
                    cv2.imshow(WINDOW, frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord(" "):       # pause; the clock stops too
                        paused = time.monotonic()
                        key = 0
                        while key not in (ord(" "), ord("q"), 27) and window_open():
                            key = cv2.waitKey(50) & 0xFF
                        start += time.monotonic() - paused
                        previous = time.monotonic()
                    if key in (ord("q"), 27) or not window_open():   # q, Esc or window closed
                        break
    finally:
        if camera:
            camera.stop()
        cap.release()
        if writer:
            writer.release()
        voice.close()

    if frames:
        total = max(time.monotonic() - start, 1e-6)
        print(f"\n{frames} frames | inference {1000 * infer_total / frames:.1f} ms/frame "
              f"| whole pipeline {frames / total:.1f} FPS | alerts saved in {args.log}")
        # trip summary: drive time is the video time for a file, the clock for a camera
        lines = summarise(all_alerts, now, frames / total, args.lang)
        path = Path(args.log).with_name(Path(args.log).stem + "_summary.txt")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n" + "\n".join(lines) + f"\n\nSummary saved in {path}")
        if not args.no_show:
            cv2.imshow(WINDOW, summary_card(lines, args.lang))
            while window_open() and cv2.waitKey(100) == -1:   # any key or closing the window
                pass
    if not args.no_show:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
