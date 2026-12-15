"""Faux défauts dessinés sur les saines de validation (B6-8, décision B6-Q18).

La validation ne contient que des pièces saines : on ne peut pas y mesurer une AUROC pour **choisir** une variante
d'auto-encodeur. Le test, lui, n'est lu qu'une fois, à la fin. On fabrique donc des défauts artificiels sur les 44
saines de validation, chacun avec son masque, pour comparer les variantes **sans regarder le test**.

| Faux défaut | Imite (défaut réel) | Comment |
|---|---|---|
| `rayure` | `scratch` | trait fin (1 pixel), clair ou sombre, 15 à 35 pixels de long |
| `tache` | `color` | petite ellipse colorée (rayon 3 à 6 pixels), mélangée à la pièce |
| `deformation` | `bent` | morceau de la pièce (10 à 16 pixels) copié ailleurs sur la pièce et tourné d'un quart de tour |

Limites : ces défauts ne ressemblent pas exactement aux vrais ; `flip` (pièce retournée, image miroir) n'est pas
imitable par un défaut local. Ils servent à **classer** les variantes, pas à prédire le score du test.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from indusense import config

KINDS = ("rayure", "tache", "deformation")
FOREGROUND = 0.25                       # comme `dataset.geometry` : pixel de l'écrou si luminosité > 0,25
STAIN_COLORS = ((0.55, 0.30, 0.15), (0.08, 0.08, 0.10), (0.25, 0.30, 0.60))     # rouille, sombre, bleuté


def _nut_pixels(image: np.ndarray, margin: int) -> np.ndarray:
    """Coordonnées (y, x) des pixels de l'écrou, assez loin du bord de la pièce (érosion de `margin` pixels)."""
    import cv2

    fg = (image.mean(axis=-1) > FOREGROUND).astype(np.uint8)
    if margin > 0:
        fg = cv2.erode(fg, np.ones((2 * margin + 1, 2 * margin + 1), np.uint8))
    return np.argwhere(fg > 0)


def _scratch(img, rng):
    import cv2

    pts = _nut_pixels(img, 2)
    y, x = pts[rng.integers(len(pts))]
    length, angle = rng.uniform(15, 35), rng.uniform(0, np.pi)
    dx, dy = np.cos(angle) * length / 2, np.sin(angle) * length / 2
    p1, p2 = (int(x - dx), int(y - dy)), (int(x + dx), int(y + dy))
    value = 0.9 if rng.random() < 0.5 else 0.05
    out = img.copy()
    cv2.line(out, p1, p2, (value, value, value), 1, lineType=cv2.LINE_AA)
    return out


def _stain(img, rng):
    import cv2

    pts = _nut_pixels(img, 6)
    y, x = pts[rng.integers(len(pts))]
    axes = (int(rng.integers(3, 7)), int(rng.integers(3, 7)))
    layer = np.zeros(img.shape[:2], np.float32)
    cv2.ellipse(layer, (int(x), int(y)), axes, float(rng.uniform(0, 180)), 0, 360, 1.0, -1, lineType=cv2.LINE_AA)
    color = np.array(STAIN_COLORS[rng.integers(len(STAIN_COLORS))], np.float32)
    alpha = 0.8 * layer[..., None]
    return (img * (1 - alpha) + color * alpha).astype(np.float32)


def _deformation(img, rng):
    size = int(rng.integers(10, 17))
    half = size // 2
    h, w = img.shape[:2]
    pts = _nut_pixels(img, 3)
    pts = pts[(pts[:, 0] >= half) & (pts[:, 0] < h - size + half) & (pts[:, 1] >= half) & (pts[:, 1] < w - size + half)]
    (ys, xs), (yd, xd) = pts[rng.integers(len(pts))], pts[rng.integers(len(pts))]
    patch = np.rot90(img[ys - half:ys - half + size, xs - half:xs - half + size], k=int(rng.integers(1, 4)))
    out = img.copy()
    out[yd - half:yd - half + size, xd - half:xd - half + size] = patch
    return out


DRAW = {"rayure": _scratch, "tache": _stain, "deformation": _deformation}
MIN_CHANGE = 0.02                       # un pixel compte dans le masque s'il change de plus de 0,02 (sur [0, 1])


def make_defects(images: np.ndarray, kinds=KINDS, seed: int | None = None) -> dict:
    """Une copie de chaque image saine par type de faux défaut. Renvoie les images (n × len(kinds), h, w, c), les
    masques binaires (pixels réellement modifiés), et un tableau (image d'origine, type, pixels modifiés)."""
    rng = np.random.default_rng(config.RANDOM_SEED if seed is None else seed)
    imgs, masks, rows = [], [], []
    for kind in kinds:
        for i, img in enumerate(images):
            for _ in range(20):                         # un copier-coller peut tomber sur une zone identique
                out = np.clip(DRAW[kind](img, rng), 0, 1).astype(np.float32)
                mask = (np.abs(out - img).max(axis=-1) > MIN_CHANGE).astype(np.uint8)
                if mask.sum() >= 5:
                    break
            imgs.append(out)
            masks.append(mask)
            rows.append({"image": i, "type": kind, "pixels modifiés": int(mask.sum())})
    return {"images": np.stack(imgs), "masks": np.stack(masks), "rows": pd.DataFrame(rows)}


def validation_set(valid_images: np.ndarray, seed: int | None = None) -> dict:
    """Jeu de choix : les 44 saines de validation (étiquette 0) + leurs versions à faux défaut (étiquette 1)."""
    d = make_defects(valid_images, seed=seed)
    n = len(valid_images)
    rows = pd.concat([pd.DataFrame({"image": range(n), "type": "saine", "pixels modifiés": 0}), d["rows"]],
                     ignore_index=True)
    rows["label"] = (rows["type"] != "saine").astype(int)
    return {"images": np.concatenate([valid_images, d["images"]]),
            "masks": np.concatenate([np.zeros((n, *valid_images.shape[1:3]), np.uint8), d["masks"]]),
            "rows": rows}
