"""Simple labelling tool: check and correct the boxes the model proposed on Tunisian frames.

    python tools/label_tool.py

Mouse
  drag on the picture        draw a new box (then choose its class)
  click inside a box         select it (thick yellow outline)
Keys
  c                          change the class of the selected box
  d or Delete                delete the selected box
  x                          delete ALL boxes: "no sign in this picture" (teaches what is not a sign)
  space, n or right arrow    save, mark as checked, next picture
  p or left arrow            save, previous picture
  h                          show or hide this help
  q or Esc                   save and quit (you can continue later where you stopped)

Only pictures you moved past with space/n/arrows are marked "checked"; training uses only
checked pictures, so unchecked guesses from the model never reach the training set.
In the class list, type to filter. A sign that is not in the list: type a new short name
(e.g. tn_stop_arabic) and press Enter; it is added as a new class.
"""
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from signs import phrase  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "tunisia"
IMAGES, LABELS = DATA / "images", DATA / "labels"
CLASSES, CHECKED = DATA / "classes.txt", DATA / "checked.txt"
WINDOW = "Labelling (h: help)"
MAX_W, MAX_H = 1500, 860
HELP = __doc__.split("Mouse")[1].split("Only pictures")[0].strip().splitlines()


class Labeller:
    def __init__(self):
        self.classes = CLASSES.read_text(encoding="utf-8").split()
        self.images = sorted(IMAGES.glob("*.jpg"))
        if not self.images:
            raise SystemExit(f"No pictures in {IMAGES}: run tools/extract_frames.py first")
        self.checked = set(CHECKED.read_text().split()) if CHECKED.exists() else set()
        self.index = next((i for i, p in enumerate(self.images) if p.name not in self.checked), 0)
        self.selected, self.drag, self.show_help, self.last_class = None, None, False, 0
        self.tk = None

    # ---------------------------------------------------------------- files
    def load(self):
        img = self.images[self.index]
        self.frame = cv2.imread(str(img))
        h, w = self.frame.shape[:2]
        self.scale = min(MAX_W / w, MAX_H / h, 1.0)
        self.boxes = []      # [class id, x1, y1, x2, y2] in pixels of the original picture
        label = LABELS / (img.stem + ".txt")
        if label.exists():
            for line in label.read_text().splitlines():
                c, cx, cy, bw, bh = line.split()
                cx, cy, bw, bh = float(cx) * w, float(cy) * h, float(bw) * w, float(bh) * h
                self.boxes.append([int(c), cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2])
        self.selected = None

    def save(self, mark_checked):
        img = self.images[self.index]
        h, w = self.frame.shape[:2]
        lines = [f"{c} {(x1 + x2) / 2 / w:.6f} {(y1 + y2) / 2 / h:.6f} {(x2 - x1) / w:.6f} {(y2 - y1) / h:.6f}"
                 for c, x1, y1, x2, y2 in self.boxes]
        (LABELS / (img.stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""))
        if mark_checked:
            self.checked.add(img.name)
            CHECKED.write_text("\n".join(sorted(self.checked)) + "\n")

    # ---------------------------------------------------------------- class picker
    def pick_class(self, current):
        import tkinter as tk
        if self.tk is None:
            self.tk = tk.Tk()
            self.tk.withdraw()
        win = tk.Toplevel(self.tk)
        win.title("Choose the class")
        win.attributes("-topmost", True)
        win.geometry("+200+120")
        query = tk.StringVar()
        entry = tk.Entry(win, textvariable=query, width=48, font=("Segoe UI", 11))
        entry.pack(padx=8, pady=(8, 4), fill="x")
        box = tk.Listbox(win, width=60, height=22, font=("Segoe UI", 10))
        box.pack(padx=8, pady=(0, 8), fill="both", expand=True)
        result, shown = {"value": None}, []

        def refresh(*_):
            q = query.get().lower().strip()
            box.delete(0, "end")
            shown.clear()
            for i, name in enumerate(self.classes):
                text = f"{name}   ({phrase(name)})"
                if q in text.lower():
                    shown.append(i)
                    box.insert("end", text)
            if shown:
                box.selection_set(shown.index(current) if current in shown else 0)

        def choose(*_):
            sel = box.curselection()
            if sel:
                result["value"] = shown[sel[0]]
            elif query.get().strip():
                name = query.get().strip().replace(" ", "_")
                from tkinter import messagebox
                if messagebox.askyesno("New class", f"Add the new class '{name}'?", parent=win):
                    self.classes.append(name)
                    CLASSES.write_text("\n".join(self.classes) + "\n", encoding="utf-8")
                    result["value"] = len(self.classes) - 1
            win.destroy()

        def move(step):
            sel = box.curselection()
            i = min(max((sel[0] if sel else 0) + step, 0), box.size() - 1)
            box.selection_clear(0, "end")
            box.selection_set(i)
            box.see(i)
            return "break"

        query.trace_add("write", refresh)
        entry.bind("<Return>", choose)
        entry.bind("<Down>", lambda e: move(1))
        entry.bind("<Up>", lambda e: move(-1))
        entry.bind("<Escape>", lambda e: win.destroy())
        box.bind("<Double-Button-1>", choose)
        refresh()
        if current in shown:
            box.see(shown.index(current))
        entry.focus_force()
        self.tk.wait_window(win)
        return result["value"]

    # ---------------------------------------------------------------- drawing and mouse
    def draw(self):
        view = cv2.resize(self.frame, None, fx=self.scale, fy=self.scale)
        for k, (c, x1, y1, x2, y2) in enumerate(self.boxes):
            p1 = (int(x1 * self.scale), int(y1 * self.scale))
            p2 = (int(x2 * self.scale), int(y2 * self.scale))
            colour, thick = ((0, 255, 255), 3) if k == self.selected else ((0, 220, 0), 1)
            cv2.rectangle(view, p1, p2, colour, thick)
            name = self.classes[c] if c < len(self.classes) else f"class {c}"
            cv2.putText(view, name, (p1[0], max(p1[1] - 5, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                        (0, 0, 0), 3)
            cv2.putText(view, name, (p1[0], max(p1[1] - 5, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, colour, 1)
        if self.drag and self.drag[2]:
            cv2.rectangle(view, self.drag[0], self.drag[2], (255, 200, 0), 1)
        img = self.images[self.index]
        status = (f"{self.index + 1}/{len(self.images)}  {img.name}  |  {len(self.boxes)} boxes  |  "
                  f"checked {len(self.checked)}/{len(self.images)}"
                  + ("  (already checked)" if img.name in self.checked else ""))
        cv2.rectangle(view, (0, 0), (view.shape[1], 24), (30, 30, 30), -1)
        cv2.putText(view, status, (8, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        if self.show_help:
            y = 50
            cv2.rectangle(view, (10, 34), (560, 40 + 20 * len(HELP)), (30, 30, 30), -1)
            for line in HELP:
                cv2.putText(view, line.rstrip(), (18, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
                y += 20
        cv2.imshow(WINDOW, view)

    def mouse(self, event, x, y, flags, _):
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drag = [(x, y), None, None]
        elif event == cv2.EVENT_MOUSEMOVE and self.drag:
            self.drag[2] = (x, y)
        elif event == cv2.EVENT_LBUTTONUP and self.drag:
            (x0, y0), _, _ = self.drag
            self.drag = None
            if abs(x - x0) > 4 and abs(y - y0) > 4:          # a new box
                c = self.pick_class(self.last_class)
                if c is not None:
                    s = self.scale
                    self.boxes.append([c, min(x0, x) / s, min(y0, y) / s, max(x0, x) / s, max(y0, y) / s])
                    self.selected, self.last_class = len(self.boxes) - 1, c
            else:                                             # a click: select the smallest box under it
                hits = [(abs((b[3] - b[1]) * (b[4] - b[2])), k) for k, b in enumerate(self.boxes)
                        if b[1] * self.scale <= x <= b[3] * self.scale and b[2] * self.scale <= y <= b[4] * self.scale]
                self.selected = min(hits)[1] if hits else None
        self.draw()

    # ---------------------------------------------------------------- main loop
    def run(self):
        cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
        cv2.setMouseCallback(WINDOW, self.mouse)
        self.load()
        while True:
            self.draw()
            key = cv2.waitKeyEx(50)
            if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                self.save(False)
                break
            if key == -1:
                continue
            ch = key & 0xFF if key < 256 else None
            if ch in (ord("q"), 27):
                self.save(False)
                break
            if ch in (ord(" "), ord("n")) or key == 2555904:          # right arrow
                self.save(True)
                if self.index < len(self.images) - 1:
                    self.index += 1
                    self.load()
                else:
                    print("Last picture reached.")
            elif ch == ord("p") or key == 2424832:                    # left arrow
                self.save(False)
                self.index = max(0, self.index - 1)
                self.load()
            elif ch == ord("d") or key == 3014656:                    # Delete
                if self.selected is not None:
                    self.boxes.pop(self.selected)
                    self.selected = None
            elif ch == ord("x"):
                self.boxes, self.selected = [], None
            elif ch == ord("c") and self.selected is not None:
                c = self.pick_class(self.boxes[self.selected][0])
                if c is not None:
                    self.boxes[self.selected][0] = self.last_class = c
            elif ch == ord("h"):
                self.show_help = not self.show_help
        cv2.destroyAllWindows()
        print(f"Checked {len(self.checked)} of {len(self.images)} pictures.")


if __name__ == "__main__":
    Labeller().run()
