"""Make a test video: the detections drawn on the road video, and as the ONLY sound the
voice alerts the driver would hear, each at the moment the assistant raised it.

    python app/narrate_video.py --video videos/tunis_drive.mp4 --lang ar

Steps: 1) app/main.py processes every frame of the video (video clock, so the timing does
not depend on the PC speed) and logs the alerts; 2) the recorded voice sentences are placed
on a sound track at those times, one after another like the real voice queue; 3) ffmpeg
joins the annotated picture and that sound track. The original sound is not used.
"""
import argparse
import array
import csv
import subprocess
import sys
import wave
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signs import phrase  # noqa: E402
from voice import Voice  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MAX_WAIT = 3.0   # an alert that would start later than this after its sign is dropped


def detect(args, annotated, log):
    cmd = [sys.executable, str(ROOT / "app" / "main.py"), "--weights", args.weights,
           "--imgsz", str(args.imgsz), "--conf", str(args.conf), "--source", args.video,
           "--save", str(annotated), "--log", str(log), "--no-show", "--no-voice", *args.extra]
    subprocess.run(cmd, check=True)


def sound_track(log, duration, lang, out_wav):
    voice = Voice(lang=lang, mute=True, record=True)
    if not voice.available:
        raise SystemExit(f"No Windows voice for '{lang}'")
    with open(log, encoding="utf-8") as f:
        alerts = [(float(r["time_s"]), r["class"]) for r in csv.DictReader(f)]
    voice.prepare(phrase(c, lang) for _, c in alerts)
    rate, track = None, None
    cursor, spoken, dropped = 0.0, 0, 0
    for t, label in sorted(alerts):
        with wave.open(str(voice._wav(phrase(label, lang)))) as w:
            if rate is None:
                rate = w.getframerate()
                track = array.array("h", bytes(2 * int((duration + 5) * rate)))
            samples = array.array("h", w.readframes(w.getnframes()))
        start = max(t, cursor)
        if start - t > MAX_WAIT:
            dropped += 1
            continue
        i = int(start * rate)
        for k, s in enumerate(samples[: len(track) - i]):
            track[i + k] = s
        cursor = start + len(samples) / rate + 0.15
        spoken += 1
    voice.close()
    if track is None:                       # no alert at all: a silent track
        rate, track = 16000, array.array("h", bytes(2 * int(duration * 16000)))
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(track[: int(duration * rate)].tobytes())
    return len(alerts), spoken, dropped


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--video", required=True)
    p.add_argument("--weights", default=str(ROOT / "best.pt"))
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--conf", type=float, default=0.35)
    p.add_argument("--lang", default="ar")
    p.add_argument("--height", type=int, default=720, help="height of the final video")
    p.add_argument("--out", help="final video (default: next to the input, *_narrated.mp4)")
    p.add_argument("--skip-detect", action="store_true", help="reuse the last detection run")
    args, args.extra = p.parse_known_args()   # other options (--min-box, --roi...) go to main.py

    video = Path(args.video)
    work = ROOT / "runs" / "narrated" / video.stem
    work.mkdir(parents=True, exist_ok=True)
    annotated, log, narration = work / "annotated.mp4", work / "alerts.csv", work / f"voice_{args.lang}.wav"
    out = Path(args.out) if args.out else video.with_name(f"{video.stem}_narrated_{args.lang}.mp4")

    if not args.skip_detect:
        detect(args, annotated, log)
    cap = cv2.VideoCapture(str(annotated))
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30.0)
    cap.release()
    total, spoken, dropped = sound_track(log, duration, args.lang, narration)

    import imageio_ffmpeg
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
                    "-i", str(annotated), "-i", str(narration), "-map", "0:v", "-map", "1:a",
                    "-vf", f"scale=-2:{args.height}", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", str(out)],
                   check=True)
    print(f"\n{total} alerts, {spoken} spoken, {dropped} dropped (would have been more than "
          f"{MAX_WAIT:.0f} s late)\nVideo: {out}\nAlert log: {log}")


if __name__ == "__main__":
    main()
