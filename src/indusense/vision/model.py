"""Auto-encodeur convolutif (B6) : 3 convolutions (encodeur) / 3 déconvolutions (décodeur).

Principe : appris sur des pièces **saines** seulement, il reconstruit mal ce qu'il n'a jamais vu ; l'erreur de
reconstruction (`anomaly.py`) devient le score d'anomalie. Pertes prévues : MSE, ou SSIM (plus sensible à la texture).
"""

from __future__ import annotations

from indusense.vision import B6_TODO

ARCHITECTURE = {"encodeur": [32, 64, 128], "décodeur": [128, 64, 32], "noyau": 3, "pas": 2,
                "sortie": "sigmoïde (pixels dans [0, 1])", "pertes": ["mse", "ssim"]}


def make_autoencoder(img_size: int, channels: int = 3, loss: str = "mse"):
    raise NotImplementedError(B6_TODO)
