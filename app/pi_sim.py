"""Embedded simulation: run the assistant on this PC throttled to Raspberry Pi 5 resources.

Windows only, no extra package. Each run is placed in a Windows "job object" that
  * restricts it to 4 physical CPU cores and hides the NVIDIA GPU,
  * caps its CPU time to a fraction calibrated so that the detector is as slow as on a Pi 5,
  * caps its memory to what a 4 GB board leaves for the application.
The rest of the PC and the Windows settings are not changed.

    python app/pi_sim.py make-video   # road-like test video with known signs
    python app/pi_sim.py calibrate    # find the CPU fraction that matches the Pi 5
    python app/pi_sim.py bench        # detector speed of every format on the "Pi"
    python app/pi_sim.py run          # whole assistant: PC vs simulated Pi
    python app/pi_sim.py app          # the assistant with webcam, window and voice, as a Pi

Calibration reference: Ultralytics Raspberry Pi guide, YOLO11n exported to ONNX, 640 px,
Raspberry Pi 5: 147.20 ms per image (inference only), Ultralytics 8.4.14.
Only ONNX is calibrated. Other formats keep the speed ratios of an Intel CPU, which can
differ on the Pi's ARM CPU, so their simulated times are estimates.
"""
import argparse
import csv
import ctypes
import json
import os
import re
import runpy
import statistics
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "pi_sim"
PROFILE = OUT / "profile.json"
TEST_IMAGES = ROOT / "data" / "streetsignset" / "test" / "images"
TEST_LABELS = ROOT / "data" / "streetsignset" / "test" / "labels"
DATA_YAML = ROOT / "data" / "streetsignset" / "data.yaml"

PI5_ONNX_MS = 147.20      # published reference used for calibration
PI_CORES = 4
PI_APP_RAM_GB = 3.5       # 4 GB board minus what Raspberry Pi OS keeps for itself
WORK = ROOT / "runs" / "benchmark_work"
SMALL = ROOT / "runs" / "yolo11n_signs_416" / "weights"
FORMATS = [               # name, model path, image size
    ("pytorch_640", ROOT / "best.pt", 640),
    ("onnx_640", ROOT / "best.onnx", 640),
    ("onnx_416", WORK / "onnx_416" / "best.onnx", 416),
    ("openvino_640", WORK / "openvino_640" / "best_openvino_model", 640),
    ("openvino_int8_640", WORK / "openvino_int8_640" / "best_int8_openvino_model", 640),
    # model fine-tuned at 416 px (train_small.py)
    ("ft416_onnx", SMALL / "best.onnx", 416),
    ("ft416_openvino_int8", SMALL / "best_int8_openvino_model", 416),
    # model retrained with Tunisian data (train_tunisia.py), exported by tools/export_pi.py
    ("tn416_openvino_int8", ROOT / "runs" / "pi_models" / "signs_tn_416_int8_openvino_model", 416),
    ("tn512_openvino_int8", ROOT / "runs" / "pi_models" / "signs_tn_512_int8_openvino_model", 512),
]

# ---------------------------------------------------------------- Windows job object
JOB_OBJECT_LIMIT_AFFINITY = 0x10
JOB_OBJECT_LIMIT_JOB_MEMORY = 0x200
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
CPU_RATE_ENABLE, CPU_RATE_HARD_CAP = 0x1, 0x4
EXTENDED_LIMIT_INFO, CPU_RATE_INFO = 9, 15


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in (
        "Read", "Write", "Other", "ReadBytes", "WriteBytes", "OtherBytes")]


class BASIC_LIMIT(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD)]


class EXTENDED_LIMIT(ctypes.Structure):
    _fields_ = [("Basic", BASIC_LIMIT), ("Io", IO_COUNTERS), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t)]


class CPU_RATE(ctypes.Structure):
    _fields_ = [("ControlFlags", wintypes.DWORD), ("CpuRate", wintypes.DWORD)]


def _kernel32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    k.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
                                            wintypes.DWORD, wintypes.LPDWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    return k


def core_mask(cores):
    """Mask of the first `cores` physical cores (with their hyper-threads).

    Keeping one hyper-thread per core was tried first: ONNX Runtime then ran about twice as
    slowly and very irregularly on this laptop, which made calibration impossible. The CPU-time
    cap below is what sets the speed; the mask only keeps the work on 4 physical cores.
    Returns (mask, logical processors in the mask, logical processors of the PC)."""
    class INFO(ctypes.Structure):
        _fields_ = [("mask", ctypes.c_size_t), ("rel", ctypes.c_int), ("pad", ctypes.c_byte * 16)]
    k = ctypes.WinDLL("kernel32")
    size = wintypes.DWORD(0)
    k.GetLogicalProcessorInformation(None, ctypes.byref(size))
    buf = (INFO * (size.value // ctypes.sizeof(INFO)))()
    k.GetLogicalProcessorInformation(buf, ctypes.byref(size))
    physical = [i.mask for i in buf if i.rel == 0]      # 0 = one physical core
    if cores > len(physical):
        raise SystemExit(f"This PC has only {len(physical)} physical cores")
    mask = 0
    for m in physical[:cores]:
        mask |= m
    total = sum(bin(m).count("1") for m in physical)
    return mask, bin(mask).count("1"), total


class PiJob:
    """A job object limiting cores, CPU time and memory of the processes put in it."""

    def __init__(self, cpu_fraction, cores=PI_CORES, ram_gb=PI_APP_RAM_GB):
        self.k = _kernel32()
        self.handle = self.k.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        mask, in_mask, logical = core_mask(cores)
        info = EXTENDED_LIMIT()
        info.Basic.LimitFlags = (JOB_OBJECT_LIMIT_AFFINITY | JOB_OBJECT_LIMIT_JOB_MEMORY
                                 | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
        info.Basic.Affinity = mask
        info.JobMemoryLimit = int(ram_gb * 2**30)
        self._set(EXTENDED_LIMIT_INFO, info)
        if cpu_fraction < 1.0:
            # CpuRate is a share of the WHOLE machine, in 1/100 of a percent;
            # cpu_fraction is the share of the processors inside the mask.
            rate = CPU_RATE(CPU_RATE_ENABLE | CPU_RATE_HARD_CAP,
                            max(1, round(cpu_fraction * in_mask / logical * 10000)))
            self._set(CPU_RATE_INFO, rate)

    def _set(self, kind, struct):
        if not self.k.SetInformationJobObject(self.handle, kind, ctypes.byref(struct), ctypes.sizeof(struct)):
            raise ctypes.WinError(ctypes.get_last_error())

    def peak_memory_mb(self):
        info = EXTENDED_LIMIT()
        self.k.QueryInformationJobObject(self.handle, EXTENDED_LIMIT_INFO, ctypes.byref(info),
                                         ctypes.sizeof(info), None)
        return info.PeakJobMemoryUsed / 2**20

    def run(self, script_args, cores=PI_CORES):
        """Run `python <script_args>` inside the job; return (stdout text, peak memory MB)."""
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="-1", YOLO_AUTOINSTALL="false",
                   PYTHONIOENCODING="utf-8", OMP_NUM_THREADS=str(cores), MKL_NUM_THREADS=str(cores),
                   OPENBLAS_NUM_THREADS=str(cores))
        # The child waits for "go" so that it is inside the job before doing any work.
        proc = subprocess.Popen([sys.executable, __file__, "_child", *map(str, script_args)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env=env, text=True, encoding="utf-8", errors="replace")
        if not self.k.AssignProcessToJobObject(self.handle, wintypes.HANDLE(int(proc._handle))):
            proc.kill()
            raise ctypes.WinError(ctypes.get_last_error())
        out, _ = proc.communicate("go\n")
        if proc.returncode:
            print(out[-3000:])
            raise SystemExit(f"simulated run failed (exit {proc.returncode})")
        return out, self.peak_memory_mb()


def limit_onnxruntime_threads(threads):
    """ONNX Runtime starts one thread per physical core of the PC (6 here). With only 4 cores
    allowed, the extra threads fight for them, so give it as many threads as the board has."""
    try:
        import onnxruntime
    except ImportError:
        return
    original = onnxruntime.InferenceSession

    def session(path, sess_options=None, *args, **kwargs):
        options = sess_options or onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        return original(path, options, *args, **kwargs)

    onnxruntime.InferenceSession = session


def child(argv):
    sys.stdin.readline()                  # wait until the parent has applied the limits
    limit_onnxruntime_threads(int(os.environ.get("OMP_NUM_THREADS", PI_CORES)))
    script = Path(argv[0])
    sys.argv = [str(script), *argv[1:]]
    sys.path.insert(0, str(script.parent))
    runpy.run_path(str(script), run_name="__main__")


# ---------------------------------------------------------------- detector timing
def valid_images(limit=None):
    images = []
    for f in sorted(TEST_IMAGES.iterdir()):
        if f.suffix.lower() in (".jpg", ".jpeg", ".png"):
            with open(f, "rb") as fh:
                head = fh.read(2)
            if head in (b"\xff\xd8", b"\x89P"):
                images.append(f)
    return images[:limit]


def measure(model_path, imgsz, count):
    """Child side: average detector times on CPU, printed as one JSON line."""
    from ultralytics import YOLO
    model = YOLO(model_path, task="detect")
    images = [str(f) for f in valid_images(count + 5)]
    for image in images[:5]:
        model.predict(image, imgsz=imgsz, device="cpu", verbose=False)
    pre, inf, post, wall = [], [], [], []
    for image in images[5:]:
        start = time.perf_counter()
        r = model.predict(image, imgsz=imgsz, device="cpu", verbose=False)[0]
        wall.append(1000 * (time.perf_counter() - start))
        pre.append(r.speed["preprocess"])
        inf.append(r.speed["inference"])
        post.append(r.speed["postprocess"])
    mean = statistics.fmean
    print("RESULT " + json.dumps({"inference_ms": mean(inf), "pre_post_ms": mean(pre) + mean(post),
                                  "total_ms": mean(wall), "images": len(wall)}))


def timed_run(fraction, model, imgsz, count):
    job = PiJob(fraction)
    out, peak = job.run([__file__, "_measure", model, imgsz, count])
    line = next(l for l in out.splitlines() if l.startswith("RESULT "))
    result = json.loads(line[7:])
    result["peak_memory_MB"] = round(peak)
    return result


def load_profile():
    if not PROFILE.exists():
        raise SystemExit("Run 'python app/pi_sim.py calibrate' first")
    return json.loads(PROFILE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- commands
def cmd_calibrate(args):
    OUT.mkdir(parents=True, exist_ok=True)
    model = str(ROOT / "best.onnx")
    full = timed_run(1.0, model, 640, args.images)
    print(f"4 full-speed PC cores: ONNX inference {full['inference_ms']:.1f} ms")
    if full["inference_ms"] >= PI5_ONNX_MS:
        raise SystemExit("4 cores of this PC are already slower than a Pi 5: nothing to throttle")
    fraction = full["inference_ms"] / PI5_ONNX_MS
    for attempt in range(1, 5):
        r = timed_run(fraction, model, 640, args.images)
        error = r["inference_ms"] / PI5_ONNX_MS - 1
        print(f"try {attempt}: CPU share {100 * fraction:.1f} % -> {r['inference_ms']:.1f} ms "
              f"(target {PI5_ONNX_MS} ms, {100 * error:+.1f} %)")
        if abs(error) <= 0.05:
            break
        fraction = min(1.0, fraction * r["inference_ms"] / PI5_ONNX_MS)
    profile = {"cpu_fraction": round(fraction, 4), "cores": PI_CORES, "app_ram_gb": PI_APP_RAM_GB,
               "target_onnx_ms": PI5_ONNX_MS, "simulated_onnx_ms": round(r["inference_ms"], 1),
               "pc_onnx_ms_4_cores": round(full["inference_ms"], 1),
               "reference": "docs.ultralytics.com/guides/raspberry-pi, YOLO11n ONNX 640, Pi 5, 8.4.14"}
    PROFILE.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    print(f"Saved {PROFILE}")


def cmd_bench(args):
    profile = load_profile()
    rows = []
    for name, path, imgsz in FORMATS:
        if not Path(path).exists():
            print(f"{name}: {path} missing, skipped (run app/benchmark.py first)")
            continue
        r = timed_run(profile["cpu_fraction"], str(path), imgsz, args.images)
        rows.append({"variant": name, "inference_ms": round(r["inference_ms"], 1),
                     "total_ms": round(r["total_ms"], 1), "FPS": round(1000 / r["total_ms"], 1),
                     "peak_memory_MB": r["peak_memory_MB"]})
        print(rows[-1])
    write_table(rows, "pi_bench", "Simulated Raspberry Pi 5: detector alone, CPU, batch 1")


def cmd_make_video(args):
    import cv2
    import yaml
    names = yaml.safe_load(DATA_YAML.read_text(encoding="utf-8"))["names"]
    OUT.mkdir(parents=True, exist_ok=True)
    images = valid_images()[::args.every]
    fps, w, h = 30, 640, 640
    writer = cv2.VideoWriter(str(OUT / "road_sim.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    black = cv2.resize(cv2.imread(str(images[0])), (w, h)) * 0
    truth, t = [], 0.0
    for path in images:
        label = TEST_LABELS / (path.stem + ".txt")
        classes = sorted({names[int(l.split()[0])] for l in label.read_text().split("\n") if l.strip()})
        frame = cv2.resize(cv2.imread(str(path)), (w, h))
        for _ in range(round(args.seconds * fps)):
            writer.write(frame)
        truth.append({"start": round(t, 3), "end": round(t + args.seconds, 3), "classes": classes,
                      "image": path.name})
        t += args.seconds
        for _ in range(round(args.gap * fps)):   # short black gap, like the sign leaving the view
            writer.write(black)
        t += args.gap
    writer.release()
    (OUT / "truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8")
    print(f"{len(images)} signs scenes, {t:.0f} s of video -> {OUT / 'road_sim.mp4'}")


def score(alerts_csv, truth, grace=0.5):
    """Which expected signs were announced while visible (plus a short grace), and how fast."""
    with open(alerts_csv, encoding="utf-8") as f:
        alerts = [(float(r["time_s"]), r["class"]) for r in csv.DictReader(f)]
    expected = announced = 0
    delays, used = [], set()
    for scene in truth:
        for cls in scene["classes"]:
            expected += 1
            hits = [i for i, (t, c) in enumerate(alerts) if c == cls and i not in used
                    and scene["start"] <= t < scene["end"] + grace]
            if hits:
                used.add(hits[0])
                announced += 1
                delays.append(alerts[hits[0]][0] - scene["start"])
    # Unmatched alerts are wrong classes or repeats of a sign already announced in its scene.
    return {"expected": expected, "announced": announced, "unmatched_alerts": len(alerts) - len(used),
            "mean_delay_s": round(statistics.fmean(delays), 2) if delays else None,
            "max_delay_s": round(max(delays), 2) if delays else None}


def cmd_run(args):
    profile = load_profile()
    video, truth_file = OUT / "road_sim.mp4", OUT / "truth.json"
    if not video.exists():
        raise SystemExit("Run 'python app/pi_sim.py make-video' first")
    truth = json.loads(truth_file.read_text(encoding="utf-8"))
    setups = [("PC (GTX 1650)", None, ROOT / "best.pt", 640)]
    setups += [(f"Pi 5 sim, {name}", profile["cpu_fraction"], path, imgsz)
               for name, path, imgsz in FORMATS if name in args.formats]
    rows = []
    for label, fraction, model, imgsz in setups:
        tag = re.sub(r"\W+", "_", label).strip("_").lower()
        log = OUT / f"alerts_{tag}.csv"
        cmd = [ROOT / "app" / "main.py", "--weights", model, "--imgsz", imgsz, "--source", video,
               "--realtime", "--no-show", "--no-voice", "--cooldown", 0, "--log", log]
        if fraction is None:            # the real PC with its GPU, no limits
            proc = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  env=dict(os.environ, YOLO_AUTOINSTALL="false", PYTHONIOENCODING="utf-8"))
            out, peak = proc.stdout + proc.stderr, None
        else:
            out, peak = PiJob(fraction).run(cmd)
        found = re.search(r"inference ([\d.]+) ms/frame \| whole pipeline ([\d.]+) FPS", out)
        if not found:
            print(out[-2000:])
            raise SystemExit(f"{label}: no summary line")
        row = {"setup": label, "detector_ms": float(found[1]), "FPS": float(found[2]),
               **score(log, truth), "peak_memory_MB": round(peak) if peak else "-"}
        rows.append(row)
        print(row)
    write_table(rows, "pi_run", f"Whole assistant on {video.name} played in real time "
                                f"({len(truth)} scenes)")


def cmd_app(args):
    """The normal assistant (window, voice, webcam or video) running as a simulated Pi 5."""
    profile = load_profile()
    if args.source == "pick":
        from tkinter import Tk, filedialog
        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        args.source = filedialog.askopenfilename(
            title="Choose a road video",
            filetypes=[("Videos", "*.mp4 *.avi *.mov *.mkv *.webm"), ("All files", "*.*")])
        root.destroy()
        if not args.source:
            raise SystemExit("No video chosen")
    path, imgsz = next((p, s) for n, p, s in FORMATS if n == args.model)
    if not Path(path).exists():
        raise SystemExit(f"{path} is missing")
    # A Pi processes few frames per second: confirm a sign after 2 detections over 0.15 s
    # (instead of 3 over 0.3 s). Options given after -- still win, as they come last.
    cmd = [ROOT / "app" / "main.py", "--weights", path, "--imgsz", imgsz,
           "--source", args.source, "--log", OUT / "alerts_app.csv",
           "--min-hits", 2, "--confirm-time", 0.15, *args.extra]
    if not args.source.isdigit():
        cmd.append("--realtime")       # a video file is played like a live camera
    print(f"Simulated Raspberry Pi 5 ({100 * profile['cpu_fraction']:.1f} % of 4 cores, no GPU), "
          f"model {args.model}. Press q in the video window to stop.")
    out, peak = PiJob(profile["cpu_fraction"]).run(cmd)
    print(out[-1500:])
    print(f"Peak memory: {peak:.0f} MB of {profile['app_ram_gb']} GB")


def write_table(rows, stem, title):
    profile = load_profile()
    cols = list(rows[0])
    lines = [f"**{title}**", "",
             "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    lines += ["", f"Profile: {profile['cores']} cores at {100 * profile['cpu_fraction']:.1f} % CPU time, "
                  f"{profile['app_ram_gb']} GB memory cap, no GPU; calibrated to "
                  f"{profile['target_onnx_ms']} ms ONNX inference (Pi 5, Ultralytics guide)."]
    (OUT / f"{stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with open(OUT / f"{stem}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
    print("\n" + "\n".join(lines))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "_child":
        return child(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "_measure":
        return measure(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    if sys.platform != "win32":
        raise SystemExit("This simulator uses Windows job objects")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("calibrate")
    c.add_argument("--images", type=int, default=60)
    b = sub.add_parser("bench")
    b.add_argument("--images", type=int, default=60)
    v = sub.add_parser("make-video")
    v.add_argument("--every", type=int, default=5, help="use one test image in N")
    v.add_argument("--seconds", type=float, default=2.0, help="time each sign stays visible")
    v.add_argument("--gap", type=float, default=0.3)
    r = sub.add_parser("run")
    r.add_argument("--formats", nargs="+", default=["onnx_640", "openvino_int8_640"],
                   choices=[f[0] for f in FORMATS])
    a = sub.add_parser("app", help="run the assistant itself as a simulated Pi 5")
    a.add_argument("--model", default="tn512_openvino_int8", choices=[f[0] for f in FORMATS])
    a.add_argument("--source", default="0", help="camera number, video file, or 'pick' to choose one")
    a.add_argument("extra", nargs="*", help="more main.py options, after --  (e.g. -- --no-voice)")
    args = p.parse_args()
    {"calibrate": cmd_calibrate, "bench": cmd_bench, "make-video": cmd_make_video,
     "run": cmd_run, "app": cmd_app}[args.command](args)


if __name__ == "__main__":
    main()
