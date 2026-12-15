"""Auto-encodeur convolutif (B6) : 3 convolutions (encodeur) / 3 déconvolutions (décodeur).

Principe : appris sur des pièces **saines** seulement, il reconstruit mal ce qu'il n'a jamais vu ; l'erreur de
reconstruction (`anomaly.py`) devient le score d'anomalie. Pertes prévues : MSE, ou SSIM (plus sensible à la texture).
"""

from __future__ import annotations

import random

import numpy as np

from indusense import config
from indusense.vision import B6_TODO

# Reproductibilité (B6-5) : sur processeur, l'ordre des sommes dépend du nombre de threads. On le fixe pour que deux
# exécutions avec la même graine donnent exactement les mêmes poids.
THREADS = 6


def setup_torch(seed: int | None = None, threads: int = THREADS) -> int:
    """Graines (random, numpy, torch), algorithmes déterministes, nombre de threads fixe. Renvoie la graine."""
    import torch

    s = config.RANDOM_SEED if seed is None else int(seed)
    random.seed(s)
    np.random.seed(s)
    torch.manual_seed(s)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(threads)
    return s


ARCHITECTURE = {"encodeur": [32, 64, 128], "décodeur": [128, 64, 32], "noyau": 3, "pas": 2,
                "sortie": "sigmoïde (pixels dans [0, 1])", "pertes": ["mse", "ssim"]}


def make_autoencoder(img_size: int, channels: int = 3, loss: str = "mse"):
    raise NotImplementedError(B6_TODO)
