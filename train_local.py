"""Finish the Colab training on a local NVIDIA GPU, then evaluate on the test set.

Put last.pt and best.pt (downloaded from Drive) next to this file, then run:
    python train_local.py
If it is interrupted, run the same command again: it continues from the last finished epoch.
"""
import csv
import shutil
from pathlib import Path

import torch
import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data' / 'streetsignset'
RUN = ROOT / 'runs' / 'yolo11n_signs'
WEIGHTS = RUN / 'weights'
BATCH = 8       # a 4 GB card; lower to 4 if you get "CUDA out of memory"
WORKERS = 2


def write_data_config():
    names = yaml.safe_load((DATA / 'data.yaml').read_text(encoding='utf-8'))['names']
    cfg = {'path': DATA.as_posix(), 'train': 'train/images', 'val': 'valid/images',
           'test': 'test/images', 'nc': len(names), 'names': names}
    path = ROOT / 'signs_local.yaml'
    path.write_text(yaml.safe_dump(cfg), encoding='utf-8')
    return path


def prepare_checkpoint(data_yaml):
    """Copy the downloaded checkpoint once and replace its Colab paths with local ones."""
    WEIGHTS.mkdir(parents=True, exist_ok=True)
    last = WEIGHTS / 'last.pt'
    if not last.exists():
        for name in ('last.pt', 'best.pt'):
            source = ROOT / name
            if not source.exists():
                raise SystemExit(f'Missing {source}: download it from Drive first')
            shutil.copy(source, WEIGHTS / name)
    ckpt = torch.load(last, map_location='cpu', weights_only=False)
    if ckpt['epoch'] < 0:
        return last, True    # training already finished
    ckpt['train_args'].update(data=str(data_yaml), project=str(ROOT / 'runs'), name=RUN.name,
                              save_dir=str(RUN), batch=BATCH, workers=WORKERS, device=0)
    torch.save(ckpt, last)
    print(f"Epochs already finished: {ckpt['epoch'] + 1}")
    return last, False


def fix_optimizer(trainer):
    # The checkpoint comes from other hardware: use the standard (not "fused") optimizer
    opt = trainer.optimizer
    opt._step_supports_amp_scaling = False
    for group in opt.param_groups:
        group['fused'] = False
        group['foreach'] = False
    for p, state in opt.state.items():
        for key, value in state.items():
            if torch.is_tensor(value):
                state[key] = value.cpu().float() if key == 'step' else value.to(p.device, p.dtype)


def evaluate(data_yaml):
    best = YOLO(WEIGHTS / 'best.pt')
    m = best.val(data=str(data_yaml), split='test', batch=BATCH, workers=WORKERS,
                 project=str(ROOT / 'runs' / 'evaluations'), name='test_eval', exist_ok=True)
    print('mAP@0.5      :', round(m.box.map50, 3))
    print('mAP@0.5:0.95 :', round(m.box.map, 3))
    print('precision    :', round(m.box.mp, 3))
    print('recall       :', round(m.box.mr, 3))
    rows = sorted(((best.names[int(c)], round(float(m.box.ap50[i]), 3))
                   for i, c in enumerate(m.box.ap_class_index)), key=lambda r: r[1])
    with open(ROOT / 'runs' / 'per_class_ap.csv', 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows([('class', 'AP@0.5'), *rows])
    print('10 weakest classes:', rows[:10])
    shutil.copy(WEIGHTS / 'best.pt', ROOT / 'best.pt')


def main():
    if not torch.cuda.is_available():
        raise SystemExit('PyTorch cannot see the GPU: install the CUDA version of PyTorch')
    print('GPU:', torch.cuda.get_device_name(0))
    data_yaml = write_data_config()
    last, finished = prepare_checkpoint(data_yaml)
    if not finished:
        model = YOLO(last)
        model.add_callback('on_train_start', fix_optimizer)
        model.train(resume=True, device=0, batch=BATCH, workers=WORKERS)
    evaluate(data_yaml)


if __name__ == '__main__':    # required on Windows when using data workers
    main()
