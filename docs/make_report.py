"""Build docs/code_report.pdf: what each part of the code is responsible for, with excerpts.

The code excerpts are read from the source files when the report is built, so they always
match the code. Run:  .venv\\Scripts\\python.exe docs\\make_report.py
"""
import ast
import json
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "code_report.pdf"
WIDTH_CHARS = 104                      # Courier 7.5 pt across the text width

ss = getSampleStyleSheet()
INK, ACCENT, SOFT = colors.HexColor("#1f2933"), colors.HexColor("#1d4e89"), colors.HexColor("#eef2f7")
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=ACCENT, fontSize=17, spaceBefore=4, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=ACCENT, fontSize=13, spaceBefore=10, spaceAfter=4)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], textColor=INK, fontSize=10.5, spaceBefore=8, spaceAfter=3)
BODY = ParagraphStyle("Body", parent=ss["BodyText"], fontSize=9.5, leading=13, textColor=INK)
BULLET = ParagraphStyle("Bullet", parent=BODY, leftIndent=12, bulletIndent=2)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=8, leading=10.5, textColor=colors.HexColor("#52606d"))
CODE = ParagraphStyle("Code", fontName="Courier", fontSize=7.5, leading=9.2, textColor=INK,
                      backColor=SOFT, borderPadding=(5, 6, 5, 6), leftIndent=6, rightIndent=6,
                      spaceBefore=4, spaceAfter=8)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=8.5, leading=11)
TITLE = ParagraphStyle("Title", parent=ss["Title"], textColor=ACCENT, fontSize=24, leading=30)


def p(text, style=BODY):
    return Paragraph(text, style)


def bullets(items):
    return [Paragraph(i, BULLET, bulletText="•") for i in items]


def latin(text):
    """Courier/Helvetica have no Arabic glyphs: keep the excerpts to Latin-1."""
    return "".join(c if ord(c) < 256 else "?" for c in text)


def wrap(code):
    lines = []
    for line in latin(code).expandtabs(4).splitlines():
        while len(line) > WIDTH_CHARS:
            indent = len(line) - len(line.lstrip()) + 4
            lines.append(line[:WIDTH_CHARS])
            line = " " * indent + line[WIDTH_CHARS:]
        lines.append(line)
    return "\n".join(lines)


def source(path, name):
    """Source of a function, method (Class.method) or class in a Python file."""
    text = (ROOT / path).read_text(encoding="utf-8")
    tree = ast.parse(text)
    parts = name.split(".")
    nodes = tree.body
    node = None
    for part in parts:
        node = next(n for n in nodes if getattr(n, "name", None) == part)
        nodes = getattr(node, "body", [])
    seg = ast.get_source_segment(text, node)
    indent = node.col_offset
    return "\n".join(l[indent:] if l[:indent].strip() == "" else l for l in seg.splitlines())


def lines_between(path, start, end):
    """Lines from the one containing `start` to the one containing `end` (both included)."""
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    i = next(k for k, l in enumerate(lines) if start in l)
    j = next(k for k in range(i, len(lines)) if end in lines[k])
    block = lines[i:j + 1]
    cut = min(len(l) - len(l.lstrip()) for l in block if l.strip())
    return "\n".join(l[cut:] for l in block)


def notebook_cell(cell_start):
    nb = json.loads((ROOT / "train_colab.ipynb").read_text(encoding="utf-8"))
    for cell in nb["cells"]:
        text = "".join(cell["source"])
        if text.startswith(cell_start):
            return text
    raise KeyError(cell_start)


# ---------------------------------------------------------------- coloured code blocks
# "One Dark" editor theme: dark background, each kind of word in its own colour.
from pygments.lexers import PythonLexer           # noqa: E402
from pygments.token import Token                  # noqa: E402
from reportlab.pdfbase import pdfmetrics          # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont      # noqa: E402
from reportlab.platypus import XPreformatted      # noqa: E402

BG, BG_HEAD, GUTTER = colors.HexColor("#282c34"), colors.HexColor("#21252b"), "#5c6370"
THEME = [  # most specific first
    (Token.Comment, "#7f848e", True), (Token.Literal.String.Doc, "#7f848e", True),
    (Token.Literal.String, "#98c379", False), (Token.Literal.Number, "#d19a66", False),
    (Token.Keyword.Constant, "#d19a66", False), (Token.Keyword, "#c678dd", False),
    (Token.Name.Builtin.Pseudo, "#e06c75", False), (Token.Name.Builtin, "#56b6c2", False),
    (Token.Name.Function, "#61afef", False), (Token.Name.Class, "#e5c07b", False),
    (Token.Name.Decorator, "#61afef", False), (Token.Name.Namespace, "#e5c07b", False),
    (Token.Operator.Word, "#c678dd", False), (Token.Operator, "#56b6c2", False),
]
PLAIN = "#abb2bf"
try:
    for name, file in (("Mono", "consola"), ("Mono-I", "consolai"), ("Mono-B", "consolab")):
        pdfmetrics.registerFont(TTFont(name, f"C:/Windows/Fonts/{file}.ttf"))
    MONO, MONO_I = "Mono", "Mono-I"
except Exception:               # no Consolas: built-in Courier
    MONO, MONO_I = "Courier", "Courier-Oblique"
CODE_SIZE, CODE_CHARS = 7.7, 98
CODE_STYLE = ParagraphStyle("Coloured", fontName=MONO, fontSize=CODE_SIZE, leading=CODE_SIZE * 1.32,
                            textColor=colors.HexColor(PLAIN))
HEAD_STYLE = ParagraphStyle("CodeHead", fontName="Helvetica-Bold", fontSize=7.5, leading=9,
                            textColor=colors.HexColor("#9da5b4"))


def _colour(ttype):
    for kind, colour, italic in THEME:
        if ttype in kind:
            return colour, italic
    return PLAIN, False


def _esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _coloured_lines(text):
    """Split the code into lines of (colour, italic, text) pieces, wrapping long lines.
    Returns (pieces, wrapped) pairs; a wrapped line is the continuation of the one above."""
    lines, line, width, wrapped, indent = [], [], 0, False, 0
    for ttype, value in PythonLexer(stripnl=False).get_tokens(latin(text).expandtabs(4)):
        colour, italic = _colour(ttype)
        for k, piece in enumerate(value.split("\n")):
            if k:
                lines.append((line, wrapped))
                line, width, wrapped = [], 0, False
            if width == 0 and not wrapped:
                indent = len(piece) - len(piece.lstrip(" ")) if piece.strip() else indent
            while width + len(piece) > CODE_CHARS:           # wrap: continue on the next line
                room = CODE_CHARS - width
                line.append((colour, italic, piece[:room]))
                lines.append((line, wrapped))
                pad = " " * (indent + 4)
                line, width, wrapped, piece = [(PLAIN, False, pad)], len(pad), True, piece[room:]
            if piece:
                line.append((colour, italic, piece))
                width += len(piece)
    if line:
        lines.append((line, wrapped))
    while lines and not "".join(t for _, _, t in lines[-1][0]).strip():
        lines.pop()
    return lines


def _markup(pieces, number):
    out = [f'<font color="{GUTTER}">{number:>3}  </font>' if number else '<font>     </font>']
    for colour, italic, piece in pieces:
        font = f' name="{MONO_I}"' if italic else ""
        out.append(f'<font color="{colour}"{font}>{_esc(piece)}</font>')
    return "".join(out)


def code(text, label=""):
    """A dark, colour-coded block with line numbers, split in chunks so it can cross pages."""
    lines = _coloured_lines(text)
    rows, number = [], 0
    if label:
        rows.append([Paragraph(_esc(label), HEAD_STYLE)])
    chunk = []
    for pieces, continued in lines:
        number += 0 if continued else 1
        chunk.append(_markup(pieces, 0 if continued else number))
        if len(chunk) == 18:
            rows.append([XPreformatted("\n".join(chunk), CODE_STYLE)])
            chunk = []
    if chunk:
        rows.append([XPreformatted("\n".join(chunk), CODE_STYLE)])
    t = Table(rows, colWidths=[A4[0] - 3.8 * cm], splitByRow=True)
    style = [("BACKGROUND", (0, 0), (-1, -1), BG),
             ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
             ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
             ("TOPPADDING", (0, 1 if label else 0), (-1, 1 if label else 0), 6),
             ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
             ("ROUNDEDCORNERS", [5, 5, 5, 5])]
    if label:
        style += [("BACKGROUND", (0, 0), (-1, 0), BG_HEAD),
                  ("TOPPADDING", (0, 0), (-1, 0), 4), ("BOTTOMPADDING", (0, 0), (-1, 0), 4)]
    t.setStyle(TableStyle(style))
    return t, len(lines) <= 22


def table(rows, widths, header=True):
    data = [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c4cdd5")),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), SOFT)]
    t.setStyle(TableStyle(style))
    return t


def section(title, role, points, excerpts):
    """One file: its responsibility, the ideas to know, then excerpts with explanations."""
    out = [p(title, H2), p(f"<b>Responsible for:</b> {role}")]
    out += bullets(points)
    label = title.split(" (")[0]
    for heading, explanation, snippet in excerpts:
        block, short = code(snippet, label)
        intro = [p(heading, H3), p(explanation), Spacer(1, 4)]
        if short:                       # keep the explanation and its code on the same page
            out.append(KeepTogether(intro + [block, Spacer(1, 8)]))
        else:
            out += [KeepTogether(intro), block, Spacer(1, 8)]
    return out


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#7b8794"))
    canvas.drawString(2 * cm, 1.2 * cm, "Traffic sign assistant - code report")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"page {doc.page}")
    canvas.restoreState()


def build():
    s = []
    # ------------------------------------------------------------------ cover
    s += [Spacer(1, 3 * cm), p("Traffic sign assistant", TITLE),
          p("Code report: what each part does and why", ParagraphStyle("st", parent=H2, alignment=TA_CENTER)),
          Spacer(1, 0.8 * cm),
          p("Road sign detection with YOLO11n, temporal confirmation, voice alerts in English and "
            "Arabic, and a study of embedded deployment with a simulated Raspberry Pi 5.",
            ParagraphStyle("c", parent=BODY, alignment=TA_CENTER)),
          Spacer(1, 1.5 * cm),
          p(f"Generated on {date.today():%d %B %Y}. Code excerpts are copied from the project files "
            "when this report is built.", ParagraphStyle("c2", parent=SMALL, alignment=TA_CENTER)),
          PageBreak()]

    # ------------------------------------------------------------------ overview
    s += [p("1. The system in one page", H1),
          p("A camera (or a video) is read frame by frame. Each frame goes through five stages:"),
          table([["Stage", "File", "What it does"],
                 ["1. Detector", "app/main.py + model", "YOLO11n finds sign boxes, each with a class and a confidence."],
                 ["2. Tracker", "app/signs.py (Tracker)", "Links each box to the same sign in the previous frames by overlap (IoU)."],
                 ["3. Temporal vote", "app/signs.py (Tracker)", "A sign is confirmed after 5 detections with at least 60 % of the confidence-weighted votes."],
                 ["4. Alerts", "app/signs.py (AlertManager)", "Announces each confirmed sign once, urgent ones first, with an 8 s cooldown; remembers the speed limit."],
                 ["5. Voice", "app/voice.py", "Speaks the alert in English or Arabic without slowing the video."]],
                [2.8 * cm, 4.2 * cm, 10.2 * cm]),
          Spacer(1, 8),
          p("Around this pipeline, other files train the model, measure it and simulate the embedded board:"),
          table([["File", "Responsibility"],
                 ["train_colab.ipynb", "Download the dataset and train YOLO11n on Google Colab (GPU), with the augmentation choices."],
                 ["train_local.py", "Finish an interrupted Colab training on the local GPU, then evaluate on the test set."],
                 ["train_small.py", "Fine-tune the model at 416 px for the Raspberry Pi; compare accuracy with 640 px."],
                 ["app/main.py", "The application: read video, detect, track, alert, draw, speak, save."],
                 ["app/signs.py", "Tracking, temporal vote, alert rules, and the sentences in English and Arabic."],
                 ["app/voice.py", "Non-blocking speech with the Windows voices; records Arabic sentences once."],
                 ["app/benchmark.py", "Export the model to ONNX / OpenVINO / INT8 and compare size, accuracy and speed."],
                 ["app/pi_sim.py", "Raspberry Pi 5 simulation: run the app throttled to Pi 5 resources, calibrated."],
                 ["app/narrate_video.py", "Make a video whose only sound is the voice alerts, at the right times."],
                 ["tests/test_signs.py", "Unit tests of the tracker, the vote, the alerts and the sentences."],
                 ["watch.bat, watch_pi.bat", "Double-click launchers: watch a video live, on the PC or as a Pi."]],
                [4.4 * cm, 12.8 * cm]),
          PageBreak()]

    # ------------------------------------------------------------------ training
    s += [p("2. Training the detector", H1)]
    s += section(
        "train_colab.ipynb (Google Colab)",
        "getting the data and training YOLO11n on a cloud GPU.",
        ["Cell 2 downloads StreetSignSet (63 classes) from Hugging Face; cell 3 writes a dataset "
         "config with correct paths.",
         "The model starts from <b>pretrained</b> weights (COCO) and is <b>fine-tuned</b> on road signs: "
         "transfer learning, so training is much shorter.",
         "Results are written to Google Drive, so a Colab disconnection does not lose the epochs."],
        [("The training call and your augmentation choices",
          "<b>fliplr=0.0</b> forbids mirroring: a mirrored 'turn left' would keep its label while looking "
          "like 'turn right'. <b>hsv_v=0.5</b> varies brightness strongly to imitate night and glare. "
          "<b>patience=12</b> stops early when validation stops improving.",
          notebook_cell("from ultralytics import YOLO\n\nmodel = YOLO('yolo11n.pt')"))])
    s += section(
        "train_local.py",
        "finishing on the local GTX 1650 the training that Colab stopped, then scoring it on the test set.",
        ["Copies the Drive checkpoint, replaces its Colab paths with local ones and lowers the batch "
         "to 8 so it fits in 4 GB of GPU memory.",
         "Running it again continues from the last finished epoch (resume).",
         "At the end, evaluates best.pt on the 160 test images and writes the score of every class."],
        [("Making the checkpoint usable on this PC",
          "The checkpoint stores the training settings of Colab. They are rewritten before resuming.",
          source("train_local.py", "prepare_checkpoint")),
         ("The optimizer fix",
          "The checkpoint started on CPU could not be loaded by the fast 'fused' GPU optimizer "
          "(error: tensors must have the same device and type). This function, called when training "
          "starts, switches to the standard optimizer and moves its saved state to the GPU.",
          source("train_local.py", "fix_optimizer"))])
    s += section(
        "train_small.py",
        "a faster model for the Raspberry Pi: the 640 px model is trained further at 416 px.",
        ["416 px has about 42 % of the pixels of 640 px, so inference is about twice as fast.",
         "Simply running the 640 px model at 416 px lost accuracy (0.764 to 0.669 mAP@0.5); "
         "fine-tuning at 416 px recovered part of it (0.704).",
         "<b>--more N</b> trains N extra epochs: 20 more did not help (0.686), because restarting "
         "the learning rate disturbed a model that had settled."],
        [("The fine-tuning call",
          "Same augmentation as the original training, a short warm-up, and mosaic switched off for the "
          "last 5 epochs so the model ends on normal-looking images.",
          lines_between("train_small.py", "YOLO(start).train(", "mosaic=1.0)"))])
    s.append(PageBreak())

    # ------------------------------------------------------------------ app
    s += [p("3. The application", H1)]
    s += section(
        "app/signs.py",
        "everything that happens after the detector: tracking, temporal vote, alert rules and sentences. "
        "Standard library only, so it is fast and testable without a GPU.",
        ["<b>iou</b>: overlap of two boxes, intersection area divided by union area (0 to 1).",
         "<b>Tracker</b>: gives each physical sign one identity across frames and collects its votes.",
         "<b>AlertManager</b>: decides what is said and when; keeps the current speed limit.",
         "<b>phrase</b> / <b>ARABIC</b>: the sentence for each of the 63 classes, in English or Arabic."],
        [("Box overlap (IoU)", "Used to decide that two boxes in consecutive frames are the same sign.",
          source("app/signs.py", "iou")),
         ("Tracking one frame",
          "All track/detection pairs are sorted by overlap, best first; each track and each detection is "
          "used at most once. Unmatched tracks count a miss and are deleted after 10; unmatched "
          "detections start new tracks. The class is ignored on purpose, so a flickering class stays on "
          "one track and the vote can settle it.",
          source("app/signs.py", "Tracker.update")),
         ("The temporal vote",
          "A track is confirmed only after min_hits detections (5) and if the leading class has at least "
          "60 % of the confidence-weighted votes. This removes one-frame false alarms.",
          source("app/signs.py", "Tracker.confirmed") + "\n\n" + source("app/signs.py", "Track.add")
          + "\n\n" + source("app/signs.py", "Track.share")),
         ("Alert rules",
          "Each confirmed sign is announced once. The same class is not repeated within the cooldown "
          "(8 s), which covers a sign whose track was lost and recreated. Alerts are sorted so that "
          "stop, give way and no entry are spoken first.",
          source("app/signs.py", "AlertManager.update"))])
    s += section(
        "app/main.py",
        "the running program: reads the camera or a video, calls the detector, feeds the tracker and "
        "alert manager, draws the result, speaks, logs and saves.",
        ["<b>Options</b>: --weights (model), --source (camera or file), --pick (file dialog), "
         "--realtime, --lang en/ar, --save, --no-voice, --min-hits, --conf.",
         "<b>Two clocks</b>: a video normally uses its own clock (frame number / FPS), so results do "
         "not depend on PC speed. With --realtime or a camera, the wall clock is used.",
         "<b>Real-time playback</b>: if processing is slow, the frames shown meanwhile are skipped, like "
         "a live camera. This makes the Pi simulation and the alert delays realistic.",
         "Keys: space pauses (the clock stops too), q or Esc quits."],
        [("The main loop (one frame)",
          "Wait or skip frames to stay in real time, read a frame, run YOLO, convert its boxes to "
          "Detections, update the tracker, get the alerts, then log and speak them.",
          lines_between("app/main.py", "while True:", "banner, banner_until = "))])
    s += section(
        "app/voice.py",
        "speaking the alerts without ever freezing the video.",
        ["A PowerShell process stays open and receives sentences on its input; a Python thread "
         "feeds it from a small queue (3 alerts). Late alerts are dropped: they are useless to a driver.",
         "<b>English</b>: the classic Windows engine speaks directly.",
         "<b>Arabic</b>: the modern Windows voice (Microsoft Naayf). Each sentence is recorded once "
         "into a WAV file (runs/voice_cache), silence is trimmed, and alerts play from the file at "
         "1.3 times normal speed. Speaking straight from the stream was slow and stuttered.",
         "Sentences travel as base64 UTF-8, so Arabic letters survive the console encoding."],
        [("Recording every sentence in advance",
          "Called at start-up with the sentences of all classes; only missing files are recorded, so "
          "this costs about 2 s the first time and nothing later.",
          source("app/voice.py", "Voice.prepare")),
         ("The speaking thread", "Takes alerts from the queue and plays them one after another.",
          source("app/voice.py", "Voice._run")),
         ("Removing silence",
          "The voice adds about 0.7 s of silence per sentence; cutting it lets alerts follow quickly.",
          source("app/voice.py", "trim_silence"))])
    s.append(PageBreak())

    # ------------------------------------------------------------------ embedded
    s += [p("4. Embedded deployment", H1)]
    s += section(
        "app/benchmark.py",
        "comparing model formats for a small board: file size, accuracy on the test set, and speed on CPU.",
        ["Each variant is exported from best.pt, validated on the test split and timed on 100 images.",
         "<b>ONNX</b>: standard format; <b>OpenVINO</b>: Intel's runtime; <b>INT8</b>: numbers on 8 bits, "
         "calibrated on sample images, smaller and faster, slightly less accurate.",
         "A failing export is reported and skipped, so one missing library does not lose the other results."],
        [("The variants compared", "Name, export settings and input size of each variant.",
          lines_between("app/benchmark.py", "VARIANTS = [", "]")),
         ("Timing", "Median time of a full prediction after a warm-up of 5 images.",
          source("app/benchmark.py", "latency_ms"))])
    s += section(
        "app/pi_sim.py",
        "imitating a Raspberry Pi 5 on the Windows PC, without Docker or BIOS changes.",
        ["Each run is placed in a Windows <b>job object</b>: 4 physical cores, the GPU hidden, 3.5 GB "
         "memory cap and a hard cap on CPU time.",
         "<b>Calibration</b>: the CPU cap (26.6 %) was tuned until YOLO11n in ONNX at 640 px took the "
         "147.2 ms per image that Ultralytics publishes for a Pi 5 (simulated: 146.8 ms).",
         "Commands: calibrate, bench (detector speed per format), make-video, run (whole assistant, "
         "PC vs Pi, scored against the known signs), app (the normal app as a Pi).",
         "Honest limits: only ONNX is calibrated; other formats keep Intel speed ratios; timings vary by "
         "up to about 25 %."],
        [("Creating the simulated board",
          "Affinity limits the cores, JobMemoryLimit the memory, and CpuRate (a share of the whole "
          "machine, in 1/100 of a percent) the CPU time.",
          source("app/pi_sim.py", "PiJob.__init__")),
         ("Calibration",
          "Measure at full speed, guess the fraction, then correct it until the error is under 5 %.",
          lines_between("app/pi_sim.py", "full = timed_run(1.0", "fraction = min(1.0")),
         ("Scoring a run",
          "A sign counts as announced if an alert of its class comes while it is visible (plus 0.5 s); "
          "the delay is measured from when it appeared.",
          source("app/pi_sim.py", "score"))])
    s += section(
        "app/narrate_video.py",
        "a demonstration video whose only sound is the assistant's voice alerts.",
        ["Runs main.py on every frame (video clock), logs the alerts, then builds a sound track from the "
         "recorded sentences and joins it to the annotated video with ffmpeg.",
         "Overlapping alerts are played one after another; an alert that would be more than 3 s late is "
         "dropped, as in the live app."],
        [("Placing the alerts on the sound track", "Each sentence starts at its alert time or when the "
          "previous one ends, whichever is later.",
          lines_between("app/narrate_video.py", "cursor, spoken, dropped =", "spoken += 1"))])
    s.append(PageBreak())

    # ------------------------------------------------------------------ tests + results
    s += [p("5. Tests, results and questions", H1),
          p("tests/test_signs.py", H2),
          p("<b>Responsible for:</b> proving that the logic behaves as designed. Run with "
            "<font face='Courier'>python -m unittest discover tests</font> (9 tests)."),
          table([["Test", "What it proves"],
                 ["single frame false alarm", "a sign seen in one frame only is never announced"],
                 ["stable sign announced once", "a sign seen for 50 frames gives exactly one alert"],
                 ["majority vote removes flicker", "one wrong class among 8 frames is outvoted; the speed limit is kept"],
                 ["moving box stays on one track", "a sign moving across the image keeps one identity"],
                 ["ordered by priority", "stop is spoken before parking"],
                 ["cooldown then repeat", "no repeat within 8 s, a new announcement later"],
                 ["phrases / Arabic", "correct sentences; every one of the 63 classes has an Arabic sentence"]],
                [5.2 * cm, 12 * cm]),
          p("Key results", H2),
          table([["Measure", "640 px model", "416 px fine-tuned"],
                 ["mAP@0.5 (test, 160 images)", "0.764", "0.704"],
                 ["mAP@0.5:0.95", "0.700", "0.622"],
                 ["Simulated Pi 5, OpenVINO INT8, whole app", "about 9 FPS", "about 18 FPS"],
                 ["Mean alert delay on the test video (Pi 5 sim)", "0.48 s", "0.36 s"]],
                [8 * cm, 4.6 * cm, 4.6 * cm]),
          p("Full tables and their limits: DEFENSE.md.", SMALL),
          p("Questions to be ready for", H2)]
    qa = [("Why YOLO11n?", "Smallest YOLO11 model (2.6 M parameters, 5.5 MB): fast on weak hardware, "
           "less accurate on small, distant signs."),
          ("Why a tracker and a vote, not just the detector?", "A detector alone flickers and makes "
           "one-frame mistakes; voting over 5 frames removes them, at the cost of a short delay."),
          ("What does the delay depend on?", "The frame rate: 5 frames take about 0.17 s at 30 FPS but "
           "about 0.8 s at 6 FPS. A sign visible for less than that may be missed."),
          ("Why record the Arabic sentences?", "Live synthesis was slow and stuttered; a ready-made, "
           "trimmed file plays at once and smoothly, even on a throttled CPU."),
          ("Is the Pi simulation a real Pi?", "No: it reproduces the Pi 5's measured ONNX speed and its "
           "resources. Real timings, and the NCNN format, must be measured on a real board."),
          ("Does it work in Tunisia?", "The training data is European. Answer with what the Tunisian "
           "drive video showed, and propose Tunisian images (synthetic from the Wikimedia drawings, "
           "then real labelled frames).")]
    for q, a in qa:
        s.append(KeepTogether([p(f"<b>{q}</b>", BODY), p(a, BULLET), Spacer(1, 3)]))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=1.9 * cm, rightMargin=1.9 * cm,
                            topMargin=1.8 * cm, bottomMargin=1.9 * cm,
                            title="Traffic sign assistant - code report", author="")
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    print("Saved", OUT)


if __name__ == "__main__":
    build()
