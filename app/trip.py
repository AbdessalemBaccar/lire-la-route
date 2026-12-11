"""Trip summary: what the assistant saw during the drive, written when the program ends.

Standard library only (plus signs.py), so it can be tested without a GPU.
"""
from collections import Counter

from signs import phrase, speed_limit

TITLES = {
    "en": {"title": "Trip summary", "duration": "Duration", "fps": "Processing rate",
           "alerts": "Alerts", "kinds": "By kind", "top": "Most seen signs",
           "limits": "Speed limits in order", "timeline": "Timeline", "none": "none",
           "warn": "warnings", "forb": "prohibitions", "mand": "mandatory", "info": "information",
           "prio": "priority"},
    "ar": {"title": "ملخص الرحلة", "duration": "المدة", "fps": "معدل المعالجة",
           "alerts": "التنبيهات", "kinds": "حسب النوع", "top": "أكثر العلامات",
           "limits": "حدود السرعة بالترتيب", "timeline": "التسلسل الزمني", "none": "لا شيء",
           "warn": "تحذير", "forb": "منع", "mand": "إجباري", "info": "إرشاد", "prio": "أولوية"},
}


def clock(seconds):
    m, s = divmod(int(round(seconds)), 60)
    return f"{m:02d}:{s:02d}"


def kind(label):
    return label.split("_", 1)[0]


def summarise(alerts, duration, fps=None, lang="en"):
    """alerts: objects with .time and .label (signs.Alert); duration: drive time in seconds;
    fps: frames processed per second by the program. Returns a list of text lines."""
    t = TITLES[lang]
    lines = [t["title"], ""]
    lines.append(f"{t['duration']}: {clock(duration)}")
    if fps:
        lines.append(f"{t['fps']}: {fps:.1f} FPS")
    lines.append(f"{t['alerts']}: {len(alerts)}")
    if not alerts:
        return lines

    # in Arabic (right to left) an arrow would read backwards: use the Arabic comma
    comma, arrow = ("، ", "، ") if lang == "ar" else (", ", " > ")
    kinds = Counter(kind(a.label) for a in alerts)
    lines.append(f"{t['kinds']}: " + comma.join(f"{n} {t.get(k, k)}" for k, n in kinds.most_common()))

    lines += ["", t["top"] + ":"]
    for label, n in Counter(a.label for a in alerts).most_common(5):
        lines.append(f"  {n} × {phrase(label, lang)}")

    limits = []
    for a in alerts:
        limit = speed_limit(a.label)
        if limit is not None and (not limits or limits[-1] != limit):
            limits.append(limit)
    lines.append(f"{t['limits']}: " + (arrow.join(map(str, limits)) if limits else t["none"]))

    lines += ["", t["timeline"] + ":"]
    for a in sorted(alerts, key=lambda a: a.time):
        lines.append(f"  {clock(a.time)}  {phrase(a.label, lang)}")
    return lines
