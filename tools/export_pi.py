"""Export a trained model for the Raspberry Pi: OpenVINO INT8 at a chosen input size.

    python tools/export_pi.py                         (retrained Tunisian model, 416 px)
    python tools/export_pi.py --imgsz 512
    python tools/export_pi.py --weights runs/yolo11n_signs_tn416/weights/best.pt --imgsz 416

INT8 = numbers on 8 bits instead of 32: about 2 times faster on a processor, almost as
accurate. It is "calibrated" on the validation pictures (StreetSignSet + Tunisian).
Result: runs/pi_models/<name>_<size>_int8_openvino_model
"""
import argparse
import shutil
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "pi_models"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--weights", default=str(ROOT / "runs" / "yolo11n_signs_tn" / "weights" / "best.pt"))
    p.add_argument("--imgsz", type=int, default=416)
    p.add_argument("--name", default=None, help="name of the result (default: from the run folder)")
    args = p.parse_args()
    weights = Path(args.weights)
    name = args.name or weights.parent.parent.name.replace("yolo11n_signs", "signs")
    exported = Path(YOLO(weights).export(format="openvino", int8=True, imgsz=args.imgsz,
                                         data=str(ROOT / "data" / "combined" / "combined.yaml")))
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{name}_{args.imgsz}_int8_openvino_model"
    if target.exists():
        shutil.rmtree(target)
    shutil.move(str(exported), target)
    print("Saved", target)


if __name__ == "__main__":
    main()
