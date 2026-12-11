"""Fine-tune the trained 640 px model at a smaller input size for the Raspberry Pi.

A model trained at 640 px loses accuracy when it is simply run at 416 px (the objects look
smaller than anything it learned). Continuing the training at 416 px teaches it that scale,
while the Pi gets about twice the frame rate of 640 px.

    python train_small.py                # 416 px
    python train_small.py --imgsz 480
Run the same command again to continue an interrupted training.
"""
import argparse
import csv
from pathlib import Path

import torch
from ultralytics import YOLO

from train_local import ROOT, write_data_config

START = ROOT / 'runs' / 'yolo11n_signs' / 'weights' / 'best.pt'   # the 640 px model


def evaluate(weights, data_yaml, imgsz, name):
    m = YOLO(weights).val(data=str(data_yaml), split='test', imgsz=imgsz, batch=16, workers=2,
                          project=str(ROOT / 'runs' / 'evaluations'), name=name, exist_ok=True,
                          verbose=False)
    return {'model': name, 'imgsz': imgsz, 'mAP50': round(m.box.map50, 3),
            'mAP50_95': round(m.box.map, 3), 'precision': round(m.box.mp, 3),
            'recall': round(m.box.mr, 3)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--imgsz', type=int, default=416)
    p.add_argument('--epochs', type=int, default=30)
    p.add_argument('--batch', type=int, default=16)
    p.add_argument('--more', type=int, default=0,
                   help='train this many extra epochs starting from the finished small model')
    args = p.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit('PyTorch cannot see the GPU')

    data_yaml = write_data_config()
    base = ROOT / 'runs' / f'yolo11n_signs_{args.imgsz}'
    start, name, epochs, warmup = START, base.name, args.epochs, 1
    if args.more:
        # A finished training cannot be resumed, so a second short training starts from its
        # best weights, without warm-up (the model is already trained).
        start, name, epochs, warmup = base / 'weights' / 'best.pt', base.name + '_more', args.more, 0
    run = ROOT / 'runs' / name
    last = run / 'weights' / 'last.pt'
    finished = last.exists() and torch.load(last, map_location='cpu', weights_only=False)['epoch'] < 0
    if last.exists() and not finished:
        YOLO(last).train(resume=True, device=0, workers=2)
    elif not finished:
        YOLO(start).train(
            data=str(data_yaml), imgsz=args.imgsz, epochs=epochs, batch=args.batch,
            patience=10, device=0, workers=2, project=str(ROOT / 'runs'), name=name, exist_ok=True,
            warmup_epochs=warmup, close_mosaic=5,
            # same augmentation choices as the 640 px training
            fliplr=0.0, flipud=0.0, hsv_h=0.015, hsv_s=0.7, hsv_v=0.5, degrees=5.0, scale=0.5,
            mosaic=1.0)

    rows = [evaluate(START, data_yaml, 640, 'test_640_model_at_640'),
            evaluate(START, data_yaml, args.imgsz, f'test_640_model_at_{args.imgsz}'),
            evaluate(base / 'weights' / 'best.pt', data_yaml, args.imgsz,
                     f'test_{args.imgsz}_model_at_{args.imgsz}')]
    if args.more:
        rows.append(evaluate(run / 'weights' / 'best.pt', data_yaml, args.imgsz,
                             f'test_{args.imgsz}_model_plus_{args.more}_epochs'))
    out = ROOT / 'runs' / f'compare_{name.removeprefix("yolo11n_signs_")}.csv'
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    print('Saved', out)


if __name__ == '__main__':    # required on Windows when using data workers
    main()
