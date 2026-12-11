# Lire la route

Reconnaissance des panneaux de signalisation tunisiens avec YOLO11.
Abdessalem Baccar, Ahmed Dhouib, Mohammed Amine Neifer.

## Contenu

| Élément | Où |
|---|---|
| Présentation | `docs/slides/Lire_la_route.pptx` |
| Notes de l'orateur | `docs/slides/Notes_orateur.pdf` |
| Code source de l'application | `app/`, `tests/` |
| Scripts d'entraînement et outils | `train_*.py`, `train_colab.ipynb`, `tools/` |
| Base de données | `data/` (StreetSignSet, images tunisiennes, images synthétiques, dessins) |
| Modèle final | `runs/yolo11n_signs_tn/weights/best.pt` |
| Autres modèles | `best.pt` (premier modèle), `best.onnx`, `runs/yolo11n_signs_416/`, `runs/pi_models/` (Raspberry Pi) |
| Résultats et graphiques | `runs/`, `docs/charts/` |
| Explications | `PROJECT_EXPLAINED.md`, `GUIDE.md` (en anglais) |
| Vidéo de test (63 panneaux) | `videos/test_all_classes.mp4` |

## Lancer l'application (Windows)

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app\launcher.py
```

Certains fichiers `.yaml` de données contiennent le chemin `D:/vision` : il faut l'adapter pour réentraîner.

## Sources

* StreetSignSet, Alessandro Ferrante, licence CC BY 4.0.
* Dessins de panneaux : Wikimedia Commons (licences dans `data/wikimedia/licences.csv` et `data/wikimedia_test/licences_extra.csv`).
* Images de routes tunisiennes : chaîne YouTube Tunisian Roads, pour un usage pédagogique. Les vidéos complètes ne sont pas incluses.

## Version GitHub

Le jeu de données public StreetSignSet (1,3 Go, Alessandro Ferrante, CC BY 4.0) n'est pas dans ce dépôt car il est trop lourd. Il se place dans `data/streetsignset/`.
