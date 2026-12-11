"""Retrain the 640 px model with Tunisian data: the labelled frames of the drive + synthetic pictures.

    python tools/make_synthetic.py      (once, makes data/synthetic)
    python train_tunisia.py
Run the same command again to continue an interrupted training.

Training data (all in one training, starting from the finished 640 px model):
  * StreetSignSet train            - so the model does not forget what it knew
  * Tunisian train frames x4       - few but real; repeated so they weigh more
  * synthetic pictures             - Wikimedia drawings pasted on Tunisian night frames
Validation: StreetSignSet valid + Tunisian val frames.
Tests (never seen in training): StreetSignSet test AND Tunisian test frames (the end of the
drive, cut by time, see tools/tunisia_split.py). The old and new models are compared on both.
"""
import csv
import sys
from pathlib import Path

import torch
import yaml
from ultralytics import YOLO

from train_local import DATA, ROOT, write_data_config

sys.path.insert(0, str(ROOT / 'tools'))
from tunisia_split import split  # noqa: E402

START = ROOT / 'runs' / 'yolo11n_signs' / 'weights' / 'best.pt'   # the 640 px model
NAME = 'yolo11n_signs_tn'
COMBINED = ROOT / 'data' / 'combined'
REPEAT_TUNISIA = 4
EPOCHS, BATCH = 20, 8


def write_list(name, images):
    path = COMBINED / name
    path.write_text(''.join(Path(p).as_posix() + '\n' for p in images), encoding='utf-8')
    return path


def build_dataset():
    COMBINED.mkdir(parents=True, exist_ok=True)
    tn = split()
    synthetic = sorted((ROOT / 'data' / 'synthetic' / 'images').glob('*.jpg'))
    if not synthetic:
        raise SystemExit('No synthetic pictures: run  python tools/make_synthetic.py  first')
    sss_train = sorted((DATA / 'train' / 'images').iterdir())
    sss_valid = sorted((DATA / 'valid' / 'images').iterdir())
    # synthetic first: Ultralytics stores its label cache next to the first list entry
    train = synthetic + sss_train + tn['train'] * REPEAT_TUNISIA
    names = yaml.safe_load((DATA / 'data.yaml').read_text(encoding='utf-8'))['names']
    base = {'nc': len(names), 'names': names}
    combined = dict(base, train=write_list('train.txt', train).as_posix(),
                    val=write_list('val.txt', sss_valid + tn['val']).as_posix(),
                    test=(DATA / 'test' / 'images').as_posix())
    tunisia = dict(base, train=combined['train'], val=combined['val'],
                   test=write_list('tunisia_test.txt', tn['test']).as_posix())
    paths = COMBINED / 'combined.yaml', COMBINED / 'tunisia_test.yaml'
    for path, cfg in zip(paths, (combined, tunisia)):
        path.write_text(yaml.safe_dump(cfg), encoding='utf-8')
    print(f'train: {len(sss_train)} StreetSignSet + {len(tn["train"])} Tunisian x{REPEAT_TUNISIA} '
          f'+ {len(synthetic)} synthetic = {len(train)}')
    print(f'val: {len(sss_valid)} StreetSignSet + {len(tn["val"])} Tunisian;  '
          f'Tunisian test: {len(tn["test"])}')
    return paths


def evaluate(weights, data_yaml, model, test_set):
    m = YOLO(weights).val(data=str(data_yaml), split='test', imgsz=640, batch=16, workers=2,
                          project=str(ROOT / 'runs' / 'evaluations'), name=f'test_{model}_{test_set}',
                          exist_ok=True, verbose=False)
    return {'model': model, 'test_set': test_set, 'mAP50': round(m.box.map50, 3),
            'mAP50_95': round(m.box.map, 3), 'precision': round(m.box.mp, 3),
            'recall': round(m.box.mr, 3)}


def main():
    if not torch.cuda.is_available():
        raise SystemExit('PyTorch cannot see the GPU')
    combined, tunisia = build_dataset()
    run = ROOT / 'runs' / NAME
    last = run / 'weights' / 'last.pt'
    finished = last.exists() and torch.load(last, map_location='cpu', weights_only=False)['epoch'] < 0
    if last.exists() and not finished:
        YOLO(last).train(resume=True, device=0, workers=2)
    elif not finished:
        YOLO(START).train(
            data=str(combined), imgsz=640, epochs=EPOCHS, batch=BATCH, patience=8,
            device=0, workers=2, project=str(ROOT / 'runs'), name=NAME, exist_ok=True,
            warmup_epochs=1, close_mosaic=5,
            # same augmentation choices as the first training
            fliplr=0.0, flipud=0.0, hsv_h=0.015, hsv_s=0.7, hsv_v=0.5, degrees=5.0, scale=0.5,
            mosaic=1.0)

    new = run / 'weights' / 'best.pt'
    sss = write_data_config()
    rows = [evaluate(START, sss, 'old', 'streetsignset'),
            evaluate(new, sss, 'new', 'streetsignset'),
            evaluate(START, tunisia, 'old', 'tunisia'),
            evaluate(new, tunisia, 'new', 'tunisia')]
    out = ROOT / 'runs' / 'compare_tunisia.csv'
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    print('Saved', out)


if __name__ == '__main__':    # required on Windows when using data workers
    main()
