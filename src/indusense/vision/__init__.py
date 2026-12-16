"""Briques Deep Learning (vision, détection d'anomalies sur MVTec AD `metal_nut`).

Squelette posé en B7-7 ; partie 1 de B6 (données) faite ; partie 2 (auto-encodeur, faite) en **PyTorch** : TensorFlow
n'existe pas pour Python 3.15 (décisions B6-Q3 et B6-Q14).

| Module | Rôle | État |
|---|---|---|
| `dataset.py` | téléchargement, chargement, normalisation, split, masques, géométrie | codé (B6 partie 1) |
| `augment.py` | augmentation Albumentations des saines d'entraînement | codé (B6 partie 1) |
| `figures.py` | figures du notebook | codé (B6 partie 1), complété en partie 2 |
| `model.py` | auto-encodeur 3 conv / 3 déconv, summary, pertes MSE / SSIM, reproductibilité | codé (B6-5, B6-6) |
| `train.py` | entraînement + MLflow + CodeCarbon, sauvegarde | codé (B6-7) ; MLflow et CodeCarbon réutilisent `maintenance` |
| `anomaly.py` | carte d'erreur (MSE, SSIM), score, seuil, AUROC image / pixel, bootstrap, confusion | codé (B7-7, B6-8, B6-9) |
| `synthetic.py` | faux défauts sur les saines de validation (choix sans le test) | codé (B6-8) |
| `patchcore.py` | PatchCore : réseau pré-entraîné figé (chargé hors ligne), banque, coreset, score | codé (B6-11, B6-12) |

"""

import os

# Aucune sortie réseau cachée (B6-0) : albumentations interroge pypi.org à l'import pour annoncer ses mises à jour,
# huggingface_hub envoie des statistiques d'usage. Les deux sont coupés ici, avant tout import de ces bibliothèques.
os.environ.setdefault("NO_ALBUMENTATIONS_UPDATE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")       # message d'aide de MLflow en console (sans réseau)
