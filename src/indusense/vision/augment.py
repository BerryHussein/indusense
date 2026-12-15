"""Augmentation des pièces saines d'entraînement (B6-3, étape 2 de la consigne), avec Albumentations.

Règles :
- appliquée **uniquement** aux saines d'entraînement (jamais à la validation ni au test) ;
- reproduire les variations **réelles** des photos (mesurées en B6-2), sans jamais fabriquer un aspect de défaut.

Transformations (décision Q8, révisée le 15/12 après la mesure des orientations) :

| Transformation | Réglage | Pourquoi |
|---|---|---|
| Rotation | 0 à 360° | les écrous sont photographiés dans toutes les orientations (répartition uniforme) |
| Translation | ± 5 % | pièces centrées à ± 3,5 % près |
| Échelle | ± 5 % | taille apparente stable |
| Luminosité / contraste | ± 10 % | petites variations d'éclairage |

Écartées : retournements (une pièce saine retournée = image miroir = aspect du défaut `flip`), teinte / saturation
(brouille le défaut `color`), flou, bruit, découpe (imitent `scratch` ou un manque de matière).

Albumentations 1.4.18 (seule version installable pour Python 3.15, voir B6-0) n'accepte pas de graine dans
`Compose` : la reproductibilité passe par `random.seed` et `numpy.random.seed`, fixés par `augment_images`.
"""

from __future__ import annotations

import random

import numpy as np

from indusense import config

ROTATE = (-180, 180)
TRANSLATE = (-0.05, 0.05)
SCALE = (0.95, 1.05)
BRIGHTNESS = 0.10
CONTRAST = 0.10

EXCLUDED = {"HorizontalFlip", "VerticalFlip", "Transpose", "RandomRotate90", "D4", "HueSaturationValue",
            "ColorJitter", "RGBShift", "ChannelShuffle", "ToGray", "Blur", "GaussianBlur", "MotionBlur",
            "GaussNoise", "ISONoise", "CoarseDropout", "GridDropout"}

DEFAULT_BACKGROUND = (0.07, 0.07, 0.08)    # fond sombre de metal_nut ; remplacé par la mesure sur le train


def background_color(images: np.ndarray, threshold: float = 0.25) -> tuple[float, float, float]:
    """Couleur médiane du fond (pixels sombres) : sert à remplir les coins découverts par la rotation, au lieu d'un
    reflet qui recopierait des morceaux d'écrou dans les coins."""
    flat = images.reshape(-1, images.shape[-1])
    bg = flat[flat.mean(axis=1) < threshold]
    return tuple(float(v) for v in np.median(bg, axis=0))


def make_augmenter(img_size: int = config.IMG_SIZE, seed: int | None = None, background=DEFAULT_BACKGROUND):
    """Pipeline Albumentations des saines d'entraînement. `seed` est appliqué par `augment_images`."""
    import albumentations as A
    import cv2

    return A.Compose([
        A.Affine(rotate=ROTATE, translate_percent=TRANSLATE, scale=SCALE, interpolation=cv2.INTER_LINEAR,
                 mode=cv2.BORDER_CONSTANT, cval=tuple(background), p=1.0),
        A.RandomBrightnessContrast(brightness_limit=BRIGHTNESS, contrast_limit=CONTRAST, p=1.0),
    ])


def transform_names(augmenter) -> list[str]:
    return [type(t).__name__ for t in augmenter.transforms]


def augment_images(images: np.ndarray, augmenter, copies: int = 1, seed: int | None = None) -> np.ndarray:
    """`copies` versions augmentées de chaque image, dans l'ordre (image 0 copie 0, image 0 copie 1, …).
    Même graine → mêmes images. Les valeurs restent float32 dans [0, 1]."""
    s = config.RANDOM_SEED if seed is None else seed
    random.seed(s)
    np.random.seed(s)
    out = np.empty((len(images) * copies, *images.shape[1:]), dtype=np.float32)
    k = 0
    for img in images:
        for _ in range(copies):
            out[k] = np.clip(augmenter(image=img)["image"], 0.0, 1.0)
            k += 1
    return out


def augmentation_checks(images: np.ndarray, augmenter, seed: int | None = None) -> "pd.DataFrame":
    """Contrôles : forme et plage gardées, reproductibilité, aucune transformation écartée, fond des coins."""
    import pandas as pd

    a = augment_images(images, augmenter, 2, seed)
    b = augment_images(images, augmenter, 2, seed)
    c = augment_images(images, augmenter, 2, (seed or 0) + 1)
    names = transform_names(augmenter)
    corner = a[:, :4, :4].reshape(-1, a.shape[-1]).mean(axis=1)
    rows = [("Forme et type conservés (float32)", a.shape[1:] == images.shape[1:] and a.dtype == np.float32,
             str(a.shape)),
            ("Valeurs dans [0, 1]", bool(a.min() >= 0 and a.max() <= 1), f"{a.min():.3f} à {a.max():.3f}"),
            ("Même graine → mêmes images", bool(np.array_equal(a, b)), ""),
            ("Autre graine → autres images", not np.array_equal(a, c), ""),
            ("Aucune transformation écartée dans le pipeline", not set(names) & EXCLUDED, " + ".join(names)),
            ("Coins remplis par le fond (pas de reflet de la pièce)", bool(np.median(corner) < 0.25),
             f"luminosité médiane des coins {np.median(corner):.3f}")]
    return pd.DataFrame(rows, columns=["contrôle", "ok", "détail"])
