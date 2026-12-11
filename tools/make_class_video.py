r"""Make a test video that shows every one of the 63 sign classes, one after the other.

    .venv\Scripts\python.exe tools\make_class_video.py

Each sign comes closer for 3 seconds on a drawn road, with its class name at the top.
Drawings: Wikimedia Commons (data/wikimedia and data/wikimedia_test, licences in the csv
files there). Five signs have no suitable drawing and use a crop from StreetSignSet.
Result: videos/test_all_classes.mp4 and videos/test_all_classes.csv (what is shown when).
"""
import csv
import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 1280, 720, 30
SHOW, GAP = 3.0, 1.0


def pictures():
    found = {}
    for folder in ("wikimedia", "wikimedia_test"):
        for f in (ROOT / "data" / folder).glob("*.png"):
            found[f.name.split("__")[0]] = (Image.open(f).convert("RGBA"), "drawing")
    for f in (ROOT / "data" / "wikimedia_test" / "real_crops").glob("*.png"):
        im = Image.open(f).convert("RGBA")
        mask = Image.new("L", im.size, 0)                      # these 5 signs are all round
        ImageDraw.Draw(mask).ellipse((0, 0, im.width - 1, im.height - 1), fill=255)
        im.putalpha(mask)
        found[f.stem] = (im, "real crop")
    return found


def road():
    im = Image.new("RGB", (W, H), (150, 185, 215))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 380, W, H), fill=(105, 125, 85))
    d.polygon([(560, 380), (720, 380), (1060, H), (120, H)], fill=(85, 85, 90))
    for y0, y1 in ((400, 420), (455, 495), (550, 620), (665, H)):
        d.polygon([(637, y0), (643, y0), (648, y1), (632, y1)], fill=(230, 230, 230))
    noise = np.random.default_rng(1).normal(0, 4, (H, W, 3))
    return Image.fromarray(np.clip(np.array(im) + noise, 0, 255).astype(np.uint8))


def main():
    names = yaml.safe_load(open(ROOT / "data/combined/combined.yaml"))["names"]
    pics = pictures()
    missing = [n for n in names if n not in pics]
    if missing:
        raise SystemExit(f"No picture for: {missing}")
    background = road()
    font = ImageFont.truetype("arial.ttf", 30)
    out = ROOT / "videos" / "test_all_classes.mp4"
    ff = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo",
         "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)],
        stdin=subprocess.PIPE)
    rows, t = [], 0.0
    for i, name in enumerate(names):
        sign, kind = pics[name]
        rows.append([name, f"{t:.1f}", f"{t + SHOW + GAP:.1f}", kind])
        for n in range(int((SHOW + GAP) * FPS)):
            frame = background.copy()
            d = ImageDraw.Draw(frame)
            d.rectangle((0, 0, W, 50), fill=(0, 0, 0))
            d.text((20, 8), f"{i + 1}/{len(names)}   {name}", font=font, fill="white")
            p = n / (SHOW * FPS)
            if p < 1:
                size = int(55 + 175 * p * p)                   # grows like an approaching sign
                k = size / max(sign.size)
                s = sign.resize((max(1, int(sign.width * k)), max(1, int(sign.height * k))),
                                Image.LANCZOS)
                cx, cy = int(800 + 260 * p * p), int(320 - 60 * p)
                d.rectangle((cx - max(2, size // 30), cy, cx + max(2, size // 30),
                             int(400 + 150 * p * p)), fill=(120, 120, 125))
                frame.paste(s, (cx - s.width // 2, cy - s.height // 2), s)
            ff.stdin.write(frame.tobytes())
        t += SHOW + GAP
    ff.stdin.close()
    ff.wait()
    with open(out.with_suffix(".csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["class", "start_s", "end_s", "picture"]] + rows)
    print(f"{len(rows)} signs, {t:.0f} s -> {out}")


if __name__ == "__main__":
    main()
