"""Briques Deep Learning (vision, détection d'anomalies sur MVTec AD `metal_nut`).

Squelette posé en B7-7 ; partie 1 de B6 (données) faite ; partie 2 (auto-encodeur) en **PyTorch** : TensorFlow
n'existe pas pour Python 3.15 (décisions B6-Q3 et B6-Q14).

| Module | Rôle | État |
|---|---|---|
| `dataset.py` | téléchargement, chargement, normalisation, split, masques, géométrie | codé (B6 partie 1) |
| `augment.py` | augmentation Albumentations des saines d'entraînement | codé (B6 partie 1) |
| `figures.py` | figures du notebook | codé (B6 partie 1), complété en partie 2 |
| `model.py` | auto-encodeur 3 conv / 3 déconv, pertes MSE / SSIM, reproductibilité | `setup_torch` codé (B6-5) ; modèle en B6-6 |
| `train.py` | entraînement + MLflow + CodeCarbon | B6-7 ; MLflow et CodeCarbon réutilisent `maintenance` |
| `anomaly.py` | erreur de reconstruction, score, seuil, AUROC, heatmaps | codé et testé (numpy, indépendant du framework) |

Ce qui reste à écrire lève `NotImplementedError` avec la raison.
"""

import os

# Aucune sortie réseau cachée (B6-0) : albumentations interroge pypi.org à l'import pour annoncer ses mises à jour,
# huggingface_hub envoie des statistiques d'usage. Les deux sont coupés ici, avant tout import de ces bibliothèques.
os.environ.setdefault("NO_ALBUMENTATIONS_UPDATE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

B6_TODO = "à écrire en B6 partie 2 (auto-encodeur PyTorch) : voir docs/PLAN_B6_AE.md."
