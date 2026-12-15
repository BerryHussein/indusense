"""Briques Deep Learning (vision, détection d'anomalies sur MVTec AD) — **squelette B7-7**.

Décision B7-Q13 (option a) : la pipeline DL est reportée après B6 (auto-encodeur pas encore fait, TensorFlow
indisponible pour Python 3.15). On prépare dès maintenant la même organisation que `maintenance/` :

| Module | Rôle | État |
|---|---|---|
| `dataset.py` | arborescence MVTec AD, split saines / défauts, normalisation | inventaire et split codés ; lecture des images en B6 |
| `augment.py` | augmentation des pièces saines | interface (B6) |
| `model.py` | auto-encodeur 3 conv / 3 déconv, pertes MSE / SSIM | interface (B6) |
| `train.py` | entraînement + MLflow + CodeCarbon | interface (B6) ; MLflow et CodeCarbon réutilisent `maintenance` |
| `anomaly.py` | erreur de reconstruction, score, seuil, AUROC, heatmaps | codé et testé (numpy, indépendant du framework) |

Ce qui dépend du framework (PyTorch ou TensorFlow, à choisir en B6) lève `NotImplementedError` avec la raison.
"""

import os

# Aucune sortie réseau cachée (B6-0) : albumentations interroge pypi.org à l'import pour annoncer ses mises à jour,
# huggingface_hub envoie des statistiques d'usage. Les deux sont coupés ici, avant tout import de ces bibliothèques.
os.environ.setdefault("NO_ALBUMENTATIONS_UPDATE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

B6_TODO = ("à écrire avec B6 (auto-encodeur) : décision B7-Q13, option a. Le framework (PyTorch ou TensorFlow) "
           "sera choisi à ce moment-là.")
