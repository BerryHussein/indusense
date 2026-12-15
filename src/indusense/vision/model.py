"""Auto-encodeur convolutif (B6 partie 2, PyTorch) : 3 convolutions (encodeur) / 3 déconvolutions (décodeur).

Principe : appris sur des pièces **saines** seulement, il reconstruit mal ce qu'il n'a jamais vu ; l'erreur de
reconstruction (`anomaly.py`) devient le score d'anomalie. Pertes : MSE, ou SSIM (plus sensible à la texture).

Le piège central de la consigne : si le goulot (sortie de l'encodeur) garde presque autant de valeurs que l'image,
le modèle peut apprendre à **recopier** son entrée, défauts compris. Deux variantes sont donc comparées (B6-Q15) :

| Variante | Canaux de l'encodeur | Goulot (128 × 128) | Ratio de compression |
|---|---|---|---|
| A « large » | 32, 64, 128 | 16 × 16 × 128 = 32 768 | 1,5 |
| B « étroit » | 32, 64, 8 | 16 × 16 × 8 = 2 048 | 24 |

PyTorch est importé dans les fonctions : le reste du package (`dataset`, `augment`, `anomaly`) s'utilise sans lui.
Les images du projet sont des tableaux numpy (n, h, w, c) ; PyTorch travaille en (n, c, h, w) : `to_tensor` et
`to_numpy` font la conversion.
"""

from __future__ import annotations

import random

import numpy as np
import pandas as pd

from indusense import config

# Reproductibilité (B6-5) : sur processeur, l'ordre des sommes dépend du nombre de threads. On le fixe pour que deux
# exécutions avec la même graine donnent exactement les mêmes poids.
THREADS = 6

VARIANTS = {"A": (32, 64, 128), "B": (32, 64, 8)}       # B6-Q15 : goulot large (piège) / goulot étroit
DEFAULT_VARIANT = "B"
# Retenu en B6-8 (15/12), sur les faux défauts de validation, AVANT toute lecture du test : (variante, perte
# d'entraînement, carte d'erreur). AUROC image de validation 0,798 (suivant : A-MSE / carte MSE, 0,739).
CHOSEN = ("A", "ssim", "mse")
KERNEL, STRIDE = 3, 2
LOSSES = ("mse", "ssim")

# SSIM (Wang et al., 2004), mêmes réglages que `skimage.metrics.structural_similarity(gaussian_weights=True,
# sigma=1.5, use_sample_covariance=False, data_range=1)` : fenêtre gaussienne 11 × 11, K1 = 0,01, K2 = 0,03.
SSIM_SIGMA, SSIM_WINDOW, SSIM_K1, SSIM_K2 = 1.5, 11, 0.01, 0.03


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


# ------------------------------------------------------------------ architecture

def make_autoencoder(img_size: int = config.IMG_SIZE, channels: int = 3, filters=None, seed: int | None = None):
    """Auto-encodeur 3 conv / 3 déconv. `filters` : canaux des 3 convolutions (par défaut la variante B, ou une
    clé de `VARIANTS`). Chaque convolution de pas 2 divise la taille par 2 ; chaque déconvolution la double.
    Sortie sigmoïde : pixels dans [0, 1], comme les images normalisées. Poids initialisés avec la graine."""
    import torch
    from torch import nn

    if img_size % 8:
        raise ValueError(f"img_size doit être divisible par 8 (3 réductions de moitié) : {img_size}")
    if filters is None or isinstance(filters, str):
        filters = VARIANTS[filters or DEFAULT_VARIANT]
    c1, c2, c3 = filters
    setup_torch(seed)
    pad, out_pad = KERNEL // 2, STRIDE - 1
    encoder = nn.Sequential(
        nn.Conv2d(channels, c1, KERNEL, STRIDE, pad), nn.ReLU(),
        nn.Conv2d(c1, c2, KERNEL, STRIDE, pad), nn.ReLU(),
        nn.Conv2d(c2, c3, KERNEL, STRIDE, pad), nn.ReLU(),
    )
    decoder = nn.Sequential(
        nn.ConvTranspose2d(c3, c2, KERNEL, STRIDE, pad, output_padding=out_pad), nn.ReLU(),
        nn.ConvTranspose2d(c2, c1, KERNEL, STRIDE, pad, output_padding=out_pad), nn.ReLU(),
        nn.ConvTranspose2d(c1, channels, KERNEL, STRIDE, pad, output_padding=out_pad), nn.Sigmoid(),
    )
    from collections import OrderedDict
    net = nn.Sequential(OrderedDict(encoder=encoder, decoder=decoder))
    net.config = {"img_size": img_size, "channels": channels, "filters": list(filters)}
    with torch.no_grad():
        net(torch.zeros(1, channels, img_size, img_size))          # contrôle des formes dès la construction
    return net


def summary(net, img_size: int | None = None) -> pd.DataFrame:
    """Équivalent du `model.summary()` de Keras : une ligne par couche (forme de sortie, nombre de paramètres)."""
    import torch

    img_size = img_size or net.config["img_size"]
    rows, hooks = [], []
    for name, layer in net.named_modules():
        if len(list(layer.children())) or not name:
            continue
        def hook(mod, inp, out, name=name):
            rows.append({"couche": name, "type": type(mod).__name__, "sortie (c, h, w)": tuple(out.shape[1:]),
                         "valeurs en sortie": int(np.prod(out.shape[1:])),
                         "paramètres": sum(p.numel() for p in mod.parameters())})
        hooks.append(layer.register_forward_hook(hook))
    try:
        with torch.no_grad():
            net(torch.zeros(1, net.config["channels"], img_size, img_size))
    finally:
        for h in hooks:
            h.remove()
    return pd.DataFrame(rows)


def parameter_count(net) -> int:
    return sum(p.numel() for p in net.parameters())


def bottleneck(net, img_size: int | None = None) -> dict:
    """Taille du goulot et ratio de compression = valeurs en entrée ÷ valeurs dans le goulot."""
    import torch

    img_size = img_size or net.config["img_size"]
    c = net.config["channels"]
    with torch.no_grad():
        z = net.encoder(torch.zeros(1, c, img_size, img_size))
    n_in, n_z = c * img_size * img_size, int(np.prod(z.shape[1:]))
    return {"entrée": n_in, "goulot (c, h, w)": tuple(z.shape[1:]), "goulot": n_z, "ratio": n_in / n_z}


def compression_ratio(net, img_size: int | None = None) -> float:
    return bottleneck(net, img_size)["ratio"]


def describe_variants(img_size: int = config.IMG_SIZE) -> pd.DataFrame:
    """Tableau de comparaison des variantes : canaux, goulot, ratio, paramètres."""
    rows = []
    for key, filters in VARIANTS.items():
        net = make_autoencoder(img_size, filters=filters)
        b = bottleneck(net)
        rows.append({"variante": key, "canaux de l'encodeur": filters, "goulot (c, h, w)": b["goulot (c, h, w)"],
                     "valeurs dans le goulot": b["goulot"], "ratio de compression": round(b["ratio"], 1),
                     "paramètres": parameter_count(net)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ conversions numpy <-> torch

def to_tensor(images: np.ndarray):
    """(n, h, w, c) numpy float32 → (n, c, h, w) torch float32."""
    import torch

    return torch.from_numpy(np.ascontiguousarray(np.asarray(images, dtype=np.float32).transpose(0, 3, 1, 2)))


def to_numpy(tensor) -> np.ndarray:
    """(n, c, h, w) torch → (n, h, w, c) numpy float32."""
    return tensor.detach().cpu().numpy().transpose(0, 2, 3, 1).astype(np.float32)


# ------------------------------------------------------------------ pertes : MSE et SSIM

def _gaussian_window(channels: int, dtype):
    """Fenêtre gaussienne 11 × 11 normalisée (comme `scipy.ndimage.gaussian_filter`, truncate = 3,5), une par canal."""
    import torch

    half = SSIM_WINDOW // 2
    x = torch.arange(-half, half + 1, dtype=dtype)
    g = torch.exp(-0.5 * (x / SSIM_SIGMA) ** 2)
    g = g / g.sum()
    return (g[:, None] * g[None, :]).expand(channels, 1, SSIM_WINDOW, SSIM_WINDOW).contiguous()


def ssim_map(x, y, data_range: float = 1.0, same_size: bool = False):
    """Carte SSIM par pixel et par canal, (n, c, h', w'). Valeur 1 = identique localement.

    `same_size=False` : seulement les positions où la fenêtre tient entière dans l'image (bords exclus, comme
    scikit-image pour la moyenne). `same_size=True` : bords complétés par réflexion → carte de la taille de l'image
    (pour les heatmaps)."""
    import torch.nn.functional as F

    c = x.shape[1]
    w = _gaussian_window(c, x.dtype).to(x.device)
    if same_size:
        p = SSIM_WINDOW // 2
        x, y = F.pad(x, (p, p, p, p), mode="reflect"), F.pad(y, (p, p, p, p), mode="reflect")
    blur = lambda t: F.conv2d(t, w, groups=c)                       # noqa: E731
    mx, my = blur(x), blur(y)
    vx, vy, cxy = blur(x * x) - mx * mx, blur(y * y) - my * my, blur(x * y) - mx * my
    c1, c2 = (SSIM_K1 * data_range) ** 2, (SSIM_K2 * data_range) ** 2
    return ((2 * mx * my + c1) * (2 * cxy + c2)) / ((mx * mx + my * my + c1) * (vx + vy + c2))


def ssim(x, y, data_range: float = 1.0):
    """SSIM moyen par image, (n,). Identique à scikit-image (`channel_axis`, réglages ci-dessus)."""
    return ssim_map(x, y, data_range).mean(dim=(1, 2, 3))


def make_loss(name: str = "mse"):
    """Perte de reconstruction : `mse` (erreur quadratique moyenne) ou `ssim` (1 − SSIM moyen du lot)."""
    import torch.nn.functional as F

    if name == "mse":
        return lambda recon, target: F.mse_loss(recon, target)
    if name == "ssim":
        return lambda recon, target: 1 - ssim(recon, target).mean()
    raise ValueError(f"perte inconnue : {name} (attendu : {', '.join(LOSSES)})")


ARCHITECTURE = {"variantes": VARIANTS, "noyau": KERNEL, "pas": STRIDE, "activations": "ReLU",
                "sortie": "sigmoïde (pixels dans [0, 1])", "pertes": list(LOSSES)}
