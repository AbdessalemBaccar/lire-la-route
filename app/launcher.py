"""Launcher window: choose source, hardware, language, model and outputs, then press Start.

    double-click launcher.bat     (or: python app/launcher.py)

It only builds the right command for app/main.py (PC) or app/pi_sim.py (simulated
Raspberry Pi 5) and runs it; the detection window opens as usual. The command and the
program's messages are shown at the bottom of the launcher.
"""
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import cv2
from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
if not PY.exists():
    PY = Path(sys.executable)

# label -> (weights, input size, extra options)
PC_MODELS = {
    "Retrained Tunisia, 960 px (best)": ("runs/yolo11n_signs_tn/weights/best.pt", ["960"], []),
    "Retrained Tunisia, 640 px": ("runs/yolo11n_signs_tn/weights/best.pt", ["640"], []),
    "First model, 640 px": ("best.pt", ["640"], []),
}
# label -> pi_sim model name (see APP_MODELS in app/pi_sim.py)
PI_MODELS = {
    "Retrained Tunisia, 512 px, OpenVINO INT8 (best)": "tn512_openvino_int8",
    "Retrained Tunisia, 416 px, OpenVINO INT8 (faster)": "tn416_openvino_int8",
    "First model fine-tuned at 416 px, OpenVINO INT8": "ft416_openvino_int8",
    "First model, ONNX 640 px": "onnx_640",
    "First model, OpenVINO INT8 640 px": "openvino_int8_640",
}
PREVIEW_W, PREVIEW_H = 480, 270


class Launcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Traffic sign assistant - launcher")
        self.resizable(False, False)
        self.proc = None
        self._photo = None

        self.source = tk.StringVar(value="video")
        self.camera = tk.StringVar(value="0")
        self.video = tk.StringVar(value=str(ROOT / "videos" / "tunis_lac2_from_12m16.mp4"))
        self.hardware = tk.StringVar(value="pc")
        self.model = tk.StringVar()
        self.lang = tk.StringVar(value="ar")
        self.voice = tk.BooleanVar(value=True)
        self.conf = tk.DoubleVar(value=0.5)
        self.save = tk.BooleanVar(value=False)
        self.save_path = tk.StringVar(value=str(ROOT / "runs" / "launcher" / "annotated.mp4"))
        self.log_path = tk.StringVar(value=str(ROOT / "runs" / "launcher" / "alerts.csv"))

        left = ttk.Frame(self, padding=10)
        left.grid(row=0, column=0, sticky="n")
        right = ttk.Frame(self, padding=10)
        right.grid(row=0, column=1, sticky="n")
        self._source_box(left)
        self._hardware_box(left)
        self._voice_box(left)
        self._output_box(left)
        self._preview_box(right)
        self._run_box()
        self._hardware_changed()
        self.after(200, self.preview)
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

    # ------------------------------------------------------------------ layout
    def _source_box(self, parent):
        box = ttk.LabelFrame(parent, text="1. Source", padding=8)
        box.pack(fill="x", pady=4)
        ttk.Radiobutton(box, text="Webcam, number", variable=self.source, value="camera",
                        command=self.preview).grid(row=0, column=0, sticky="w")
        ttk.Spinbox(box, from_=0, to=9, width=4, textvariable=self.camera).grid(row=0, column=1, sticky="w")
        ttk.Radiobutton(box, text="Video file", variable=self.source, value="video",
                        command=self.preview).grid(row=1, column=0, sticky="w")
        ttk.Entry(box, textvariable=self.video, width=42).grid(row=2, column=0, columnspan=2, sticky="we")
        ttk.Button(box, text="Browse...", command=self.browse_video).grid(row=2, column=2, padx=4)

    def _hardware_box(self, parent):
        box = ttk.LabelFrame(parent, text="2. Hardware and model", padding=8)
        box.pack(fill="x", pady=4)
        ttk.Radiobutton(box, text="This PC (GPU)", variable=self.hardware, value="pc",
                        command=self._hardware_changed).grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(box, text="Simulated Raspberry Pi 5", variable=self.hardware, value="pi",
                        command=self._hardware_changed).grid(row=0, column=1, sticky="w")
        self.model_menu = ttk.Combobox(box, textvariable=self.model, state="readonly", width=46)
        self.model_menu.grid(row=1, column=0, columnspan=2, sticky="we", pady=4)
        self.model_menu.bind("<<ComboboxSelected>>", lambda e: self.preview())
        ttk.Label(box, text="Confidence threshold").grid(row=2, column=0, sticky="w")
        self.conf_label = ttk.Label(box, text="0.50")
        self.conf_label.grid(row=2, column=1, sticky="e")
        ttk.Scale(box, from_=0.2, to=0.8, variable=self.conf,
                  command=lambda v: self.conf_label.config(text=f"{float(v):.2f}")
                  ).grid(row=3, column=0, columnspan=2, sticky="we")
        ttk.Label(box, text="Higher = fewer false alarms, more missed signs.",
                  foreground="grey").grid(row=4, column=0, columnspan=2, sticky="w")

    def _voice_box(self, parent):
        box = ttk.LabelFrame(parent, text="3. Language and voice", padding=8)
        box.pack(fill="x", pady=4)
        ttk.Radiobutton(box, text="Arabic", variable=self.lang, value="ar").grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(box, text="English", variable=self.lang, value="en").grid(row=0, column=1, sticky="w")
        ttk.Checkbutton(box, text="Voice on", variable=self.voice).grid(row=0, column=2, sticky="w", padx=10)

    def _output_box(self, parent):
        box = ttk.LabelFrame(parent, text="4. Save outputs", padding=8)
        box.pack(fill="x", pady=4)
        ttk.Checkbutton(box, text="Save the annotated video", variable=self.save).grid(row=0, column=0, sticky="w")
        ttk.Entry(box, textvariable=self.save_path, width=42).grid(row=1, column=0, sticky="we")
        ttk.Button(box, text="...", width=3, command=lambda: self.pick_save(self.save_path, ".mp4")
                   ).grid(row=1, column=1, padx=4)
        ttk.Label(box, text="Alert log (the trip summary is saved next to it)").grid(row=2, column=0, sticky="w")
        ttk.Entry(box, textvariable=self.log_path, width=42).grid(row=3, column=0, sticky="we")
        ttk.Button(box, text="...", width=3, command=lambda: self.pick_save(self.log_path, ".csv")
                   ).grid(row=3, column=1, padx=4)

    def _preview_box(self, parent):
        box = ttk.LabelFrame(parent, text="Preview", padding=8)
        box.pack()
        self.canvas = tk.Label(box, width=PREVIEW_W, height=PREVIEW_H, bg="black", fg="white",
                               text="No preview")
        self.canvas.pack()
        row = ttk.Frame(box)
        row.pack(fill="x", pady=4)
        ttk.Button(row, text="Refresh preview", command=self.preview).pack(side="left")
        self.position = tk.DoubleVar(value=0.2)
        ttk.Label(row, text="  position in video").pack(side="left")
        ttk.Scale(row, from_=0, to=0.99, variable=self.position, length=200,
                  command=lambda v: self.preview()).pack(side="left")
        self.info = ttk.Label(box, text="", foreground="grey")
        self.info.pack(anchor="w")

        buttons = ttk.Frame(parent, padding=(0, 10))
        buttons.pack(fill="x")
        self.start_btn = ttk.Button(buttons, text="Start", command=self.start)
        self.start_btn.pack(side="left", expand=True, fill="x", padx=2)
        self.stop_btn = ttk.Button(buttons, text="Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", expand=True, fill="x", padx=2)
        ttk.Label(parent, text="In the detection window: space = pause, q or Esc = quit,\n"
                               "then any key closes the trip summary.", foreground="grey").pack(anchor="w")

    def _run_box(self):
        box = ttk.LabelFrame(self, text="Command and messages", padding=6)
        box.grid(row=1, column=0, columnspan=2, sticky="we", padx=10, pady=(0, 10))
        self.output = tk.Text(box, height=12, width=120, font=("Consolas", 9), wrap="word")
        self.output.pack(side="left", fill="both")
        bar = ttk.Scrollbar(box, command=self.output.yview)
        bar.pack(side="right", fill="y")
        self.output.config(yscrollcommand=bar.set)

    # ------------------------------------------------------------------ actions
    def _hardware_changed(self):
        names = list(PC_MODELS if self.hardware.get() == "pc" else PI_MODELS)
        self.model_menu["values"] = names
        self.model.set(names[0])
        if hasattr(self, "canvas"):
            self.preview()

    def browse_video(self):
        path = filedialog.askopenfilename(
            initialdir=ROOT / "videos", title="Choose a road video",
            filetypes=[("Videos", "*.mp4 *.avi *.mov *.mkv *.webm"), ("All files", "*.*")])
        if path:
            self.video.set(path)
            self.source.set("video")
            self.preview()

    def pick_save(self, var, ext):
        path = filedialog.asksaveasfilename(initialfile=Path(var.get()).name, defaultextension=ext,
                                            initialdir=Path(var.get()).parent)
        if path:
            var.set(path)

    def preview(self):
        """One still picture: from the video at the chosen position, or one webcam frame."""
        if self.proc:
            return      # the camera or file is in use by the running assistant
        if self.source.get() == "camera":
            cap = cv2.VideoCapture(int(self.camera.get()))
            for _ in range(5):          # first webcam frames are often dark
                ok, frame = cap.read()
            info = f"Webcam {self.camera.get()}"
        else:
            cap = cv2.VideoCapture(self.video.get())
            frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            fps = cap.get(cv2.CAP_PROP_FPS) or 30
            if frames > 0:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(frames * self.position.get()))
            ok, frame = cap.read()
            info = ""
            if ok:
                h, w = frame.shape[:2]
                m, s = divmod(int(frames / fps), 60)
                info = f"{Path(self.video.get()).name}: {w}x{h}, {fps:.0f} FPS, {m} min {s:02d} s"
        cap.release()
        if not ok:
            self._photo = None
            self.canvas.config(image="", text="Cannot read this source", width=PREVIEW_W // 8,
                               height=PREVIEW_H // 16)
            self.info.config(text="")
            return
        h, w = frame.shape[:2]
        scale = min(PREVIEW_W / w, PREVIEW_H / h)
        frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
        self._photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
        self.canvas.config(image=self._photo, text="", width=frame.shape[1], height=frame.shape[0])
        self.info.config(text=info)

    def command(self):
        source = self.camera.get() if self.source.get() == "camera" else self.video.get()
        if self.source.get() == "video" and not Path(source).exists():
            raise ValueError(f"Video not found:\n{source}")
        options = ["--conf", f"{self.conf.get():.2f}", "--lang", self.lang.get(),
                   "--log", self.log_path.get()]
        if not self.voice.get():
            options.append("--no-voice")
        if self.save.get():
            options += ["--save", self.save_path.get()]
        Path(self.log_path.get()).parent.mkdir(parents=True, exist_ok=True)
        if self.hardware.get() == "pc":
            weights, imgsz, extra = PC_MODELS[self.model.get()]
            cmd = [str(ROOT / "app" / "main.py"), "--weights", weights, "--imgsz", *imgsz, *extra,
                   "--source", source, *options]
            if self.source.get() == "video":
                cmd.append("--realtime")     # play the video at its real speed, like a camera
        else:
            # pi_sim adds --realtime itself for a video, and writes its own copy of the log
            cmd = [str(ROOT / "app" / "pi_sim.py"), "app", "--model", PI_MODELS[self.model.get()],
                   "--source", source, "--", *options]
        return [str(PY), "-u", *cmd]

    def start(self):
        try:
            cmd = self.command()
        except ValueError as e:
            messagebox.showerror("Cannot start", str(e))
            return
        self.output.delete("1.0", "end")
        shown = " ".join(f'"{c}"' if " " in c else c for c in cmd)
        self.output.insert("end", f"> {shown}\n\n")
        self.proc = subprocess.Popen(
            cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        threading.Thread(target=self._read_output, args=(self.proc,), daemon=True).start()

    def _read_output(self, proc):
        for line in proc.stdout:
            if "%|" in line or "it/s" in line:      # progress bars
                continue
            self.after(0, self._append, line)
        proc.wait()
        self.after(0, self._finished, proc.returncode)

    def _append(self, text):
        self.output.insert("end", text)
        self.output.see("end")

    def _finished(self, code):
        self._append(f"\n[finished, exit code {code}]\n")
        self.proc = None
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")

    def stop(self):
        if self.proc:
            # kill the whole tree (the simulated Pi runs the assistant in a child process)
            subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"],
                           capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)

    def quit_app(self):
        self.stop()
        self.destroy()


if __name__ == "__main__":
    Launcher().mainloop()
