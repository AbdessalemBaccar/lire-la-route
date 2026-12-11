"""Make synthetic training pictures: Wikimedia sign drawings pasted on real Tunisian road frames.

    python tools/make_synthetic.py            (600 pictures)
    python tools/make_synthetic.py --count 50 --preview

Why: the model has never seen many Tunisian/French signs at night, small and blurred. Real
labelled frames are few (254), so we add many fake-but-realistic ones:
  * background = a labelled Tunisian frame from the TRAIN part of the drive (its own labels
    are kept, so real signs on it stay labelled);
  * 1-3 drawings pasted on the right/upper part of the road, 18-130 px wide (like real ones);
  * each drawing is tilted (perspective), slightly rotated, darkened and tinted like at
    night, blurred (focus + motion), then the whole picture gets noise and JPEG artefacts.
The box of each pasted sign is computed from its transparent outline, so labels are exact.
Result: data/synthetic/images/*.jpg and data/synthetic/labels/*.txt (YOLO format).
"""
import argparse
import random
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from tunisia_split import split  # noqa: E402

DRAWINGS = ROOT / "data" / "wikimedia"
TUNISIA = ROOT / "data" / "tunisia"
OUT = ROOT / "data" / "synthetic"
OUT_W, OUT_H = 1280, 720          # saved size (frames are 1920x1080)


def load_drawings(names):
    drawings = []
    for path in sorted(DRAWINGS.glob("*.png")):
        cls = path.name.split("__")[0]
        img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if img.shape[2] == 3:
            img = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
        if cls == "prio_give_way":
            # the Tunisian drawing has a text plate under the triangle: keep the triangle only
            b, g, r, a = cv2.split(img)
            red_rows = np.where(((r > 150) & (g < 90) & (a > 128)).any(axis=1))[0]
            img = img[: red_rows.max() + 2]
        ys, xs = np.where(img[:, :, 3] > 20)
        img = img[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
        drawings.append((names.index(cls), img))
    return drawings


def warp(sign, width, rng):
    """Resize to `width`, then tilt (seen from the side), rotate a little."""
    h, w = sign.shape[:2]
    height = max(4, round(width * h / w))
    small = cv2.resize(sign, (width, height), interpolation=cv2.INTER_AREA)
    pad = width // 2 + 4
    small = cv2.copyMakeBorder(small, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    cx, cy = pad + width / 2, pad + height / 2
    src = np.float32([[pad, pad], [pad + width, pad], [pad + width, pad + height], [pad, pad + height]])
    squeeze = rng.uniform(0.6, 1.0)          # sign turned towards the road: narrower
    side = rng.uniform(-0.12, 0.12) * height  # one side farther: shorter
    dst = src.copy()
    dst[:, 0] = cx + (src[:, 0] - cx) * squeeze
    dst[1, 1] += side; dst[2, 1] -= side
    angle = np.deg2rad(rng.uniform(-6, 6))
    rot = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    dst = (dst - [cx, cy]) @ rot.T + [cx, cy]
    m = cv2.getPerspectiveTransform(src, np.float32(dst))
    out = cv2.warpPerspective(small, m, small.shape[1::-1], flags=cv2.INTER_LINEAR)
    ys, xs = np.where(out[:, :, 3] > 60)
    return out[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]


def night_look(sign, background_patch, rng):
    """Darken and tint the drawing so it looks lit by headlights or street lamps."""
    rgb = sign[:, :, :3].astype(np.float32)
    lamp = rng.random()
    if lamp < 0.4:                    # orange street lamp
        rgb *= [rng.uniform(0.55, 0.8), rng.uniform(0.8, 0.95), 1.0]
    elif lamp < 0.6:                  # cold LED / headlight
        rgb *= [1.0, rng.uniform(0.95, 1.0), rng.uniform(0.85, 0.95)]
    bg = background_patch.mean()
    gain = rng.uniform(0.35, 1.0) * np.clip(0.6 + bg / 160, 0.6, 1.2)
    rgb = rgb * gain + rng.uniform(0, 25)
    return np.clip(rgb, 0, 255)


def blur(img, width, rng):
    k = rng.choice([0, 0, 1, 1, 2]) if width > 40 else rng.choice([0, 1])
    if k:
        img = cv2.GaussianBlur(img, (0, 0), k * 0.6)
    if rng.random() < 0.35:            # car moving: horizontal motion blur
        n = rng.randint(3, 7)
        kernel = np.zeros((n, n), np.float32)
        kernel[n // 2] = 1 / n
        img = cv2.filter2D(img, -1, kernel)
    return img


def paste(frame, sign_bgra, x, y, rng):
    h, w = sign_bgra.shape[:2]
    patch = frame[y:y + h, x:x + w].astype(np.float32)
    rgb = night_look(sign_bgra, patch, rng)
    alpha = sign_bgra[:, :, 3:4].astype(np.float32) / 255
    mixed = np.dstack([rgb, alpha[:, :, 0] * 255])
    mixed = blur(mixed, w, rng)
    rgb, alpha = mixed[:, :, :3], np.clip(mixed[:, :, 3:4] / 255, 0, 1)
    frame[y:y + h, x:x + w] = (rgb * alpha + patch * (1 - alpha)).astype(np.uint8)


def pole(frame, x, top, width, rng):
    """A dark grey post under the sign, so signs do not float in the air."""
    H = frame.shape[0]
    bottom = min(H - 1, int(top + width * rng.uniform(1.5, 4)))
    grey = int(rng.uniform(25, 90))
    cv2.line(frame, (x, top), (x, bottom), (grey, grey, grey), max(1, width // 14))


def overlaps(box, boxes):
    x1, y1, x2, y2 = box
    return any(x1 < b[2] + 10 and b[0] - 10 < x2 and y1 < b[3] + 10 and b[1] - 10 < y2 for b in boxes)


def make_one(frame, labels, drawings, rng):
    H, W = frame.shape[:2]
    boxes = [((x - w / 2) * W, (y - h / 2) * H, (x + w / 2) * W, (y + h / 2) * H)
             for _, x, y, w, h in labels]
    out = list(labels)
    for _ in range(rng.choice([1, 1, 2, 2, 3])):
        cls, drawing = rng.choice(drawings)
        width = int(np.exp(rng.uniform(np.log(18), np.log(130))))
        sign = warp(drawing, width, rng)
        h, w = sign.shape[:2]
        for _try in range(20):
            if rng.random() < 0.8:      # Tunisia drives on the right: most signs on the right
                cx = rng.uniform(0.5, 0.97) * W
            else:
                cx = rng.uniform(0.03, 0.35) * W
            # far (small) signs sit near the horizon, near (big) ones higher up
            cy = 0.53 * H - w * rng.uniform(0.3, 2.5)
            x, y = int(cx - w / 2), int(cy - h / 2)
            box = (x, y, x + w, y + h)
            if x >= 0 and y >= 0 and x + w <= W and y + h <= H and not overlaps(box, boxes):
                break
        else:
            continue
        pole(frame, x + w // 2, y + h, w, rng)
        paste(frame, sign, x, y, rng)
        boxes.append(box)
        out.append((cls, (x + w / 2) / W, (y + h / 2) / H, w / W, h / H))
    noise = np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, rng.uniform(2, 7), frame.shape)
    frame = np.clip(frame + noise, 0, 255).astype(np.uint8)
    frame = cv2.resize(frame, (OUT_W, OUT_H), interpolation=cv2.INTER_AREA)
    ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(55, 90)])
    return jpg, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=600)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--preview", action="store_true", help="also save a sheet of crops to check by eye")
    args = ap.parse_args()

    names = (TUNISIA / "classes.txt").read_text(encoding="utf-8").split()
    drawings = load_drawings(names)
    backgrounds = split()["train"]
    print(f"{len(drawings)} drawings, {len(backgrounds)} train backgrounds")
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "images").mkdir(parents=True)
    (OUT / "labels").mkdir(parents=True)

    rng = random.Random(args.seed)
    crops = []
    for i in range(args.count):
        image = rng.choice(backgrounds)
        frame = cv2.imread(str(image))
        label_file = TUNISIA / "labels" / (image.stem + ".txt")
        labels = [(int(p[0]), *map(float, p[1:])) for p in
                  (l.split() for l in label_file.read_text().splitlines() if l.strip())] \
            if label_file.exists() else []
        jpg, labels = make_one(frame, labels, drawings, rng)
        name = f"syn_{i:04d}"
        (OUT / "images" / f"{name}.jpg").write_bytes(jpg.tobytes())
        (OUT / "labels" / f"{name}.txt").write_text(
            "".join(f"{c} {x:.6f} {y:.6f} {w:.6f} {h:.6f}\n" for c, x, y, w, h in labels))
        if args.preview and len(crops) < 48:
            img = cv2.imdecode(jpg, cv2.IMREAD_COLOR)
            for c, x, y, w, h in labels[-1:]:
                x1, y1 = int((x - w) * OUT_W), int((y - h) * OUT_H)
                x2, y2 = int((x + w) * OUT_W), int((y + h) * OUT_H)
                crop = img[max(y1, 0):y2, max(x1, 0):x2]
                crop = cv2.resize(crop, (120, 120), interpolation=cv2.INTER_NEAREST)
                cv2.putText(crop, names[c][:16], (2, 115), cv2.FONT_HERSHEY_SIMPLEX, 0.33, (0, 255, 255), 1)
                crops.append(crop)
    if crops:
        while len(crops) % 8:
            crops.append(np.zeros_like(crops[0]))
        rows = [np.hstack(crops[i:i + 8]) for i in range(0, len(crops), 8)]
        cv2.imwrite(str(OUT / "preview.jpg"), np.vstack(rows))
    print(f"{args.count} pictures in {OUT}")


if __name__ == "__main__":
    main()
