"""Split the labelled Tunisian frames by TIME in the drive, not at random.

Frames 0.6 s apart look almost the same; a random split would put near-copies in train and
test and the test score would be too good. Cutting the drive in time blocks avoids that:
  train : 0 - 780 s      val : 780 - 900 s      test : 900 s - end
Only frames marked as checked in the labelling tool are used.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TUNISIA = ROOT / "data" / "tunisia"
VAL_FROM, TEST_FROM = 780.0, 900.0


def frame_time(path):
    # tn_0123_45.jpg -> 123.45 s
    whole, frac = Path(path).stem[3:].split("_")
    return float(f"{whole}.{frac}")


def split():
    checked = set((TUNISIA / "checked.txt").read_text().split())
    parts = {"train": [], "val": [], "test": []}
    for image in sorted((TUNISIA / "images").glob("tn_*.jpg")):
        if image.name not in checked:
            continue
        t = frame_time(image)
        part = "train" if t < VAL_FROM else "val" if t < TEST_FROM else "test"
        parts[part].append(image)
    return parts


if __name__ == "__main__":
    for name, images in split().items():
        print(name, len(images))
