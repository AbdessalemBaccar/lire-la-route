# Graphiques pour la présentation

Pour les refaire : `.venv\Scripts\python.exe docs\make_charts.py`. Le script lit les fichiers de `runs/`. Les chiffres des vidéos vérifiées à la main sont écrits dans le script.

| # | Fichier | Ce qu'il montre | Ce qu'il faut dire |
|---|---|---|---|
| 1 | 01_training_curves.png | mAP50 en validation à chaque époque, pour 3 entraînements | La précision monte puis se stabilise. Le modèle réentraîné finit le plus haut (0,82). |
| 2 | 02_old_vs_retrained.png | Premier modèle vs modèle réentraîné, sur StreetSignSet et sur les images tunisiennes | Routes tunisiennes : mAP50 de 0,39 à 0,47. Le jeu d'origine progresse aussi (0,76 à 0,81), donc rien n'a été perdu. |
| 3 | 03_input_size.png | Taille d'entrée 640 vs 416 | Exécuter en 416 fait perdre de la précision (0,76 à 0,67). Entraîner en 416 en récupère une partie (0,70). |
| 4 | 04_pc_formats.png | PyTorch / ONNX / OpenVINO / INT8 : vitesse, précision, taille | INT8 est 1,6× plus rapide et plus léger (3,4 Mo contre 5,5) que PyTorch, avec le même mAP50. C'est la réponse à « faire un bon modèle puis l'alléger ». |
| 5 | 05_pi_formats_fps.png | Images/s de chaque format sur le Pi 5 simulé | PyTorch tourne à 3 i/s sur le Pi, INT8 à 14,5 i/s (416). Le modèle final 512 donne 7,8 i/s dans l'application complète. |
| 6 | 06_pi_run_slideshow.png | Panneaux annoncés et délai, PC vs formats sur le Pi | Le Pi annonce à peu près autant de panneaux que le PC, avec un délai inférieur à 0,8 s. |
| 7 | 07_night_clip.png | Vidéo de nuit : alertes correctes vs fausses alertes, par modèle | Réentraîné en 960 : 7 correctes et 0 fausse alarme, contre 4 correctes et 5 fausses pour le premier modèle. |
| 8 | 08_pi_fix.png | Le Pi sur la vidéo de jour, avant et après la correction | Le nouveau suivi et le modèle 512 font passer de 4 à 27 alertes (24 en accord avec le PC), au prix de quelques images/s. |
| 9 | 09_tracker_variants.png | Règles de suivi rejouées sur les mêmes détections | À faible vitesse, un panneau se déplace beaucoup entre deux images. Associer les détections par distance des centres garde le suivi. |
| 10 | 10_per_class_ap.png | Types de panneaux les plus difficiles et les plus faciles | Points faibles : virages serrés, flèches bleues et limitations de vitesse qui se ressemblent. |
| 11 | 11_pc_vs_pi.png | Résumé PC vs Pi | Même application sur les deux : le Pi est plus lent et donne moins d'alertes, mais ce sont en grande partie les mêmes. |

Les graphiques 7, 8, 9 et 11 viennent de vidéos notées à la main (chaîne YouTube Tunisian Roads, utilisée seulement pour des tests en local). À l'oral, dites « vérifié à la main sur une vidéo ».
