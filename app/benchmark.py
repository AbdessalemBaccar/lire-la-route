"""Stage 4: compare model formats for embedded deployment, on CPU.

python benchmark.py --weights best.pt --data signs.yaml --out results

For each variant it reports file size, accuracy on the test split and latency.
A variant that fails to export is reported and skipped, the others still run.
"""
import argparse
import csv
import shutil
import time
from pathlib import Path

from ultralytics import YOLO

# name, export arguments (None = original PyTorch file), image size
VARIANTS = [
    ("pytorch_640", None, 640),
    ("onnx_640", {"format": "onnx"}, 640),
    ("onnx_416", {"format": "onnx"}, 416),
    ("openvino_640", {"format": "openvino"}, 640),
    ("openvino_int8_640", {"format": "openvino", "int8": True}, 640),
]
COLUMNS = ["variant", "size_MB", "mAP50", "mAP50_95", "latency_ms", "FPS"]


def size_mb(path):
    path = Path(path)
    files = path.rglob("*") if path.is_dir() else [path]
    return sum(f.stat().st_size for f in files if f.is_file()) / 1e6


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    return (ordered[middle] + ordered[~middle]) / 2


def latency_ms(model, images, imgsz):
    """Median time of a full prediction on one image, after a warm-up."""
    for image in images[:5]:
        model.predict(image, imgsz=imgsz, device="cpu", verbose=False)
    times = []
    for image in images:
        start = time.perf_counter()
        model.predict(image, imgsz=imgsz, device="cpu", verbose=False)
        times.append(1000 * (time.perf_counter() - start))
    return median(times)


def test_images(data_file, limit):
    import yaml

    cfg = yaml.safe_load(Path(data_file).read_text(encoding="utf-8"))
    folder = Path(cfg["path"]) / cfg["test"]
    images = sorted(str(f) for f in folder.iterdir()
                    if f.suffix.lower() in (".jpg", ".jpeg", ".png"))
    return images[:limit]


def run_variant(name, export_args, imgsz, args, images):
    # Each variant gets its own copy: exports are written next to the weights.
    folder = Path(args.work) / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "best.pt"
    shutil.copy(args.weights, path)
    if export_args:
        path = YOLO(str(path)).export(imgsz=imgsz, data=args.data, **export_args)
    model = YOLO(str(path), task="detect")
    metrics = model.val(data=args.data, split="test", imgsz=imgsz, batch=1, device="cpu",
                        project=str(folder), name="val", exist_ok=True, verbose=False, plots=False)
    ms = latency_ms(model, images, imgsz)
    return {"variant": name, "size_MB": round(size_mb(path), 1),
            "mAP50": round(float(metrics.box.map50), 3),
            "mAP50_95": round(float(metrics.box.map), 3),
            "latency_ms": round(ms, 1), "FPS": round(1000 / ms, 1)}


def markdown_table(rows):
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    lines += ["| " + " | ".join(str(r[c]) for c in COLUMNS) + " |" for r in rows]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="CPU benchmark of exported models")
    p.add_argument("--weights", required=True, help="trained best.pt")
    p.add_argument("--data", required=True, help="dataset yaml with a test split")
    p.add_argument("--out", default="benchmark_results", help="folder for the tables")
    p.add_argument("--work", default="benchmark_work", help="folder for exported models")
    p.add_argument("--images", type=int, default=100, help="images used for latency")
    args = p.parse_args()

    images = test_images(args.data, args.images)
    if not images:
        raise SystemExit("No test images found: check the dataset yaml.")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    rows = []
    for name, export_args, imgsz in VARIANTS:
        print(f"\n=== {name} ===")
        try:
            rows.append(run_variant(name, export_args, imgsz, args, images))
        except Exception as error:  # a missing backend must not lose the other results
            print(f"{name} skipped: {error}")
            continue
        # Written after every variant, so a disconnect keeps the finished rows.
        with open(out / "benchmark.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        (out / "benchmark.md").write_text(markdown_table(rows) + "\n", encoding="utf-8")

    print("\n" + (markdown_table(rows) if rows else "All variants failed."))


if __name__ == "__main__":
    main()
