r"""Make the comparison charts for the presentation.

Reads the result files in runs/ (plus the hand-scored video results written
below) and saves one PNG per chart in docs/charts/.
Run:  .venv\Scripts\python.exe docs\make_charts.py
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
OUT = ROOT / "docs" / "charts"
OUT.mkdir(parents=True, exist_ok=True)

# Fixed colour order (checked for colour-blind safety). Never cycled.
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 12,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 15, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False, "figure.dpi": 150,
})


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(fig, name, note=None):
    if note:
        fig.text(0.01, 0.01, note, color=INK2, fontsize=9, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.04 if note else 0, 1, 1))
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)
    print("saved", name)


def label_bars(ax, bars, fmt="{:.2f}", horizontal=False):
    for b in bars:
        if horizontal:
            v = b.get_width()
            ax.text(v, b.get_y() + b.get_height() / 2, " " + fmt.format(v),
                    va="center", ha="left", color=INK, fontsize=10)
        else:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v, fmt.format(v),
                    va="bottom", ha="center", color=INK, fontsize=10)


def grouped(ax, groups, series, fmt="{:.2f}"):
    """series: list of (name, values). Bars side by side with a small gap."""
    n = len(series)
    w = 0.8 / n
    for i, (name, vals) in enumerate(series):
        xs = [g + (i - (n - 1) / 2) * w for g in range(len(groups))]
        bars = ax.bar(xs, vals, w * 0.92, color=C[i], label=name)
        label_bars(ax, bars, fmt)
    ax.set_xticks(range(len(groups)), groups)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 1.0), ncol=n)


# 1. Training curves --------------------------------------------------------
def training_curves():
    runs = [("Premier modèle (StreetSignSet, 640)", "yolo11n_signs"),
            ("Modèle 416 px", "yolo11n_signs_416"),
            ("Réentraîné avec données tunisiennes", "yolo11n_signs_tn")]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for i, (name, folder) in enumerate(runs):
        p = RUNS / folder / "results.csv"
        if not p.exists():
            continue
        rows = read(p)
        key = [k for k in rows[0] if "mAP50(B)" in k][0]
        ep = [int(float(r["epoch"])) for r in rows]
        m = [float(r[key]) for r in rows]
        ax.plot(ep, m, color=C[i], lw=2, marker="o", ms=4, label=name)
        ax.annotate(f"{m[-1]:.2f}", (ep[-1], m[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=10)
    ax.set_title("Entraînement : précision (mAP50 en validation) par époque")
    ax.set_xlabel("Époque")
    ax.set_ylabel("mAP50")
    ax.legend(loc="lower right")
    save(fig, "01_training_curves.png",
         "Pour le premier modèle, seules les époques entraînées sur ce PC sont enregistrées.")


# 2. Old vs retrained ---------------------------------------------------------
def old_vs_new():
    rows = read(RUNS / "compare_tunisia.csv")
    get = lambda m, t, k: float(next(r for r in rows if r["model"] == m and r["test_set"] == t)[k])
    fig, ax = plt.subplots(figsize=(10, 5.5))
    groups = ["Test StreetSignSet\nmAP50", "Test StreetSignSet\nmAP50-95",
              "Test routes tunisiennes\nmAP50", "Test routes tunisiennes\nmAP50-95"]
    old = [get("old", "streetsignset", "mAP50"), get("old", "streetsignset", "mAP50_95"),
           get("old", "tunisia", "mAP50"), get("old", "tunisia", "mAP50_95")]
    new = [get("new", "streetsignset", "mAP50"), get("new", "streetsignset", "mAP50_95"),
           get("new", "tunisia", "mAP50"), get("new", "tunisia", "mAP50_95")]
    grouped(ax, groups, [("Premier modèle", old), ("Réentraîné (tunisien + synthétique)", new)])
    ax.set_ylim(0, 1)
    ax.set_title("Le réentraînement améliore les deux jeux de test")
    ax.set_ylabel("Score (plus haut = meilleur)")
    save(fig, "02_old_vs_retrained.png",
         "Test tunisien = images de la fin des vidéos, jamais vues à l'entraînement.")


# 3. Input size ---------------------------------------------------------------
def input_size():
    rows = read(RUNS / "compare_416.csv")
    names = {"test_640_model_at_640": "Modèle 640\nexécuté en 640",
             "test_640_model_at_416": "Modèle 640\nexécuté en 416",
             "test_416_model_at_416": "Modèle entraîné\nen 416"}
    groups = [names[r["model"]] for r in rows]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    grouped(ax, groups, [(k, [float(r[c]) for r in rows]) for k, c in
                         [("mAP50", "mAP50"), ("mAP50-95", "mAP50_95"),
                          ("Précision", "precision"), ("Rappel", "recall")]])
    ax.set_ylim(0, 1)
    ax.set_title("Images plus petites : entraîner en 416 récupère une partie de la perte")
    ax.set_ylabel("Score")
    save(fig, "03_input_size.png")


# 4. PC format benchmark (two panels, one axis each) -------------------------
def pc_formats():
    rows = read(RUNS / "benchmark" / "benchmark.csv")
    names = [r["variant"].replace("_", " ") for r in rows]
    fig, axes = plt.subplots(1, 3, figsize=(14, 5.5), sharey=True)
    for ax, (col, title, fmt, color) in zip(axes, [
            ("FPS", "Vitesse (images/s)", "{:.1f}", C[0]),
            ("mAP50", "Précision (mAP50)", "{:.3f}", C[1]),
            ("size_MB", "Taille du fichier (Mo)", "{:.1f}", C[2])]):
        vals = [float(r[col]) for r in rows]
        bars = ax.barh(names, vals, 0.6, color=color)
        label_bars(ax, bars, fmt, horizontal=True)
        ax.set_title(title, fontsize=13)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, max(vals) * 1.25)
    axes[0].invert_yaxis()
    fig.suptitle("Formats d'export sur le CPU du PC : INT8 est le plus rapide à précision égale",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    save(fig, "04_pc_formats.png")


# 5. Simulated Pi speed per format ---------------------------------------------
def pi_formats():
    rows = read(RUNS / "pi_sim" / "pi_bench.csv")
    rows += [{"variant": "tn512_openvino_int8 (final)", "FPS": "7.8"}]
    names = [r["variant"].replace("_", " ") for r in rows]
    vals = [float(r["FPS"]) for r in rows]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    colors = [C[0]] * (len(rows) - 1) + [C[1]]
    bars = ax.barh(names, vals, 0.6, color=colors)
    label_bars(ax, bars, "{:.1f} i/s", horizontal=True)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(vals) * 1.25)
    ax.set_title("Raspberry Pi 5 simulé : images par seconde selon le format")
    ax.set_xlabel("Images par seconde (plus haut = meilleur)")
    save(fig, "05_pi_formats_fps.png",
         "Mesure du détecteur seul ; modèle final mesuré dans l'application complète sur une vidéo routière.")


# 6. Pi slideshow run: announced signs and delay -------------------------------
def pi_run():
    rows = read(RUNS / "pi_sim" / "pi_run.csv")
    names = [r["setup"].replace("Pi 5 sim, ", "Pi : ").replace("_", " ") for r in rows]
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), sharey=True)
    ann = [int(r["announced"]) for r in rows]
    b = axes[0].barh(names, ann, 0.6, color=C[0])
    label_bars(axes[0], b, "{:.0f} / 44", horizontal=True)
    axes[0].set_title("Panneaux annoncés (sur 44)", fontsize=13)
    axes[0].set_xlim(0, 52)
    d = [float(r["mean_delay_s"]) for r in rows]
    b = axes[1].barh(names, d, 0.6, color=C[1])
    label_bars(axes[1], b, "{:.2f} s", horizontal=True)
    axes[1].set_title("Délai moyen avant l'alerte vocale (plus bas = meilleur)", fontsize=13)
    axes[1].set_xlim(0, 1)
    for ax in axes:
        ax.grid(axis="y", visible=False)
    axes[0].invert_yaxis()
    fig.suptitle("Application complète sur le diaporama de test : PC vs Pi simulé",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    save(fig, "06_pi_run_slideshow.png")


# 7. Night clip (hand-scored) --------------------------------------------------
def night_clip():
    groups = ["Premier modèle\n640", "Réentraîné\n640", "Réentraîné\n960"]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    grouped(ax, groups, [("Alertes correctes", [4, 4, 7]),
                         ("Fausses alertes (pas un panneau)", [5, 1, 0])], fmt="{:.0f}")
    ax.set_ylim(0, 9)
    ax.set_title("Vidéo de nuit : plus d'alertes correctes, aucune fausse alarme")
    ax.set_ylabel("Nombre d'alertes (vérifiées à la main)")
    save(fig, "07_night_clip.png", "Vidéo tunisienne de nuit hors entraînement, notée en regardant le résultat.")


# 8. Pi fix on the day clip ----------------------------------------------------
def pi_fix():
    groups = ["Avant\n(ft416, ancien suivi)", "ft416 +\nnouveau suivi",
              "tn416 +\nnouveau suivi", "tn512 +\nnouveau suivi"]
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), gridspec_kw={"width_ratios": [3, 1.3]})
    grouped(axes[0], groups, [("Alertes données", [4, 20, 23, 27]),
                              ("En accord avec le PC", [3, 15, 14, 24])], fmt="{:.0f}")
    axes[0].set_ylim(0, 32)
    axes[0].set_title("Alertes sur la vidéo de jour", fontsize=13)
    b = axes[1].bar(["ft416", "tn416", "tn512"], [11.1, 11.1, 7.8], 0.6, color=C[2])
    label_bars(axes[1], b, "{:.1f}")
    axes[1].set_title("Images par seconde", fontsize=13)
    axes[1].set_ylim(0, 14)
    axes[1].grid(axis="x", visible=False)
    fig.suptitle("Correction du Pi simulé : suivi + modèle 512 px (référence PC : 57 alertes)",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    save(fig, "08_pi_fix.png")


# 9. Tracker variants -----------------------------------------------------------
def tracker():
    groups = ["Ancienne règle\n(recouvrement 0,3)", "Recouvrement 0,1", "Distance des centres\n1,5 boîte",
              "Distance +\nconfirmation rapide"]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    grouped(ax, groups, [("Alertes données", [11, 18, 24, 36]),
                         ("En accord avec le PC", [6, 12, 17, 23])], fmt="{:.0f}")
    ax.set_ylim(0, 42)
    ax.set_title("Règles de suivi rejouées à 11 i/s (vitesse du Pi)")
    ax.set_ylabel("Nombre d'alertes")
    save(fig, "09_tracker_variants.png",
         "Mêmes détections rejouées avec chaque règle ; seul le suivi change.")


# 10. Per-class AP ---------------------------------------------------------------
def per_class():
    rows = read(RUNS / "per_class_ap.csv")
    rows = sorted(rows, key=lambda r: float(r["AP@0.5"]))
    worst, best = rows[:10], rows[-10:]
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    for ax, part, color, title in [(axes[0], worst, C[1], "Les 10 panneaux les plus difficiles"),
                                   (axes[1], best[::-1], C[0], "Les 10 panneaux les plus faciles")]:
        names = [r["class"].replace("_", " ") for r in part]
        vals = [float(r["AP@0.5"]) for r in part]
        b = ax.barh(names, vals, 0.6, color=color)
        label_bars(ax, b, "{:.2f}", horizontal=True)
        ax.set_xlim(0, 1.15)
        ax.invert_yaxis()
        ax.grid(axis="y", visible=False)
        ax.set_title(title, fontsize=13)
    fig.suptitle("Précision par type de panneau (AP50, premier modèle, test StreetSignSet)",
                 x=0.01, ha="left", fontsize=15, fontweight="bold")
    save(fig, "10_per_class_ap.png")


# 11. PC vs Pi summary -------------------------------------------------------------
def pc_vs_pi():
    groups = ["PC (GTX 1650)\nréentraîné 960", "Pi 5 simulé\ntn512 INT8"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    b = axes[0].bar(groups, [29, 7.8], 0.55, color=[C[0], C[1]])
    label_bars(axes[0], b, "{:.1f}")
    axes[0].set_title("Images par seconde", fontsize=13)
    axes[0].set_ylim(0, 34)
    b = axes[1].bar(groups, [57, 27], 0.55, color=[C[0], C[1]])
    label_bars(axes[1], b, "{:.0f}")
    axes[1].set_title("Alertes sur la vidéo de jour", fontsize=13)
    axes[1].set_ylim(0, 66)
    for ax in axes:
        ax.grid(axis="x", visible=False)
    fig.suptitle("Même application, deux machines", x=0.01, ha="left", fontsize=15, fontweight="bold")
    save(fig, "11_pc_vs_pi.png", "PC : environ 41 alertes correctes sur 57. Pi : 24 sur 27 en accord avec le PC.")


if __name__ == "__main__":
    for f in [training_curves, old_vs_new, input_size, pc_formats, pi_formats, pi_run,
              night_clip, pi_fix, tracker, per_class, pc_vs_pi]:
        f()
