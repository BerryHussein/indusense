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

B6_TODO = ("à écrire avec B6 (auto-encodeur) : décision B7-Q13, option a. Le framework (PyTorch ou TensorFlow) "
           "sera choisi à ce moment-là.")
