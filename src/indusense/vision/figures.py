"""Figures de la partie vision (B6) : grille saines / défauts avec masques, géométrie des pièces, augmentation.

Chaque fonction renvoie la figure matplotlib ; `save` l'écrit dans `config.VISION_FIGURES_DIR` (écrasée à chaque
exécution)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from indusense import config


def save(fig, name: str, out_dir: Path | None = None) -> Path:
    out = Path(out_dir or config.VISION_FIGURES_DIR)
    out.mkdir(parents=True, exist_ok=True)
    f = out / name
    fig.savefig(f, dpi=110, bbox_inches="tight")
    return f


def healthy_and_defects(prep: dict, n_healthy: int = 4, seed: int = 0):
    """Ligne 1 : saines d'entraînement. Lignes 2 et 3 : un exemple par défaut, puis le même avec le contour du masque
    (vérité terrain) superposé. Images après chargement, 128 × 128, valeurs [0, 1]."""
    import matplotlib.pyplot as plt

    rng = np.random.default_rng(seed)
    tr, te = prep["images"]["train"], prep["images"]["test"]
    rows_te = prep["rows"]["test"]
    defects = [c for c in sorted(rows_te["classe"].unique()) if c != "good"]
    cols = max(n_healthy, len(defects))
    fig, axes = plt.subplots(3, cols, figsize=(2.6 * cols, 8))
    for ax in axes.ravel():
        ax.axis("off")
    for j, i in enumerate(rng.choice(len(tr), n_healthy, replace=False)):
        axes[0, j].imshow(tr[i])
        axes[0, j].set_title(f"saine (train) — {prep['rows']['train']['image'].iloc[i].split('/')[-1]}", fontsize=8)
    for j, d in enumerate(defects):
        i = int(rows_te.index[rows_te["classe"] == d][0])
        axes[1, j].imshow(te[i])
        axes[1, j].set_title(f"défaut : {d}", fontsize=9)
        axes[2, j].imshow(te[i])
        axes[2, j].contour(prep["test_masks"][i], levels=[0.5], colors="red", linewidths=1)
        axes[2, j].set_title(f"{d} + masque (vérité terrain)", fontsize=9)
    fig.suptitle(f"MVTec AD metal_nut après chargement ({prep['img_size']} × {prep['img_size']}, valeurs dans [0, 1])")
    fig.tight_layout()
    return fig


def geometry_figure(geo: pd.DataFrame, angles: np.ndarray, sym: int = 4):
    """Cadrage (décalage du centre, surface) et orientation des pièces saines, modulo la symétrie de l'écrou."""
    import matplotlib.pyplot as plt

    period = 360 / sym
    a = np.mod(angles + period / 2, period) - period / 2
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.6))
    axes[0].scatter(geo["décalage x (%)"], geo["décalage y (%)"], s=10)
    axes[0].axhline(0, c="grey", lw=0.5); axes[0].axvline(0, c="grey", lw=0.5)
    axes[0].set(xlim=(-6, 6), ylim=(-6, 6), xlabel="décalage x (% du côté)", ylabel="décalage y (% du côté)",
                title="Centre de la pièce")
    axes[1].hist(geo["surface (%)"], bins=20)
    axes[1].set(xlabel="part de l'image occupée (%)", title="Taille apparente")
    axes[2].hist(a, bins=18, range=(-period / 2, period / 2))
    axes[2].axvspan(-10, 10, color="orange", alpha=0.3, label="rotation ± 10° (décision Q8)")
    axes[2].set(xlabel=f"orientation par rapport à la référence (°, modulo {period:.0f}°)", title="Orientation")
    axes[2].legend(fontsize=8)
    fig.suptitle("Géométrie des 176 pièces saines d'entraînement : ce qui varie vraiment d'une photo à l'autre")
    fig.tight_layout()
    return fig


def augmentations(image: np.ndarray, augmenter, n: int = 8, seed: int = 0):
    """Figure 2 de la consigne : une pièce saine originale et `n` versions augmentées (même graine → même figure)."""
    import matplotlib.pyplot as plt

    from indusense.vision import augment

    aug = augment.augment_images(image[None], augmenter, n, seed)
    cols = (n + 1 + 1) // 2
    fig, axes = plt.subplots(2, cols, figsize=(2.6 * cols, 6.2))
    for ax in axes.ravel():
        ax.axis("off")
    axes[0, 0].imshow(image)
    axes[0, 0].set_title("originale", fontsize=10, color="tab:blue")
    for k in range(n):
        ax = axes.ravel()[k + 1]
        ax.imshow(aug[k])
        ax.set_title(f"augmentée {k + 1}", fontsize=9)
    fig.suptitle("Augmentation des saines : rotation 0–360°, translation / échelle ± 5 %, luminosité / contraste ± 10 %")
    fig.tight_layout(h_pad=2.0)
    return fig


def rejected(image: np.ndarray, prep: dict, seed: int = 0):
    """Pourquoi certaines transformations sont écartées : chacune à côté du défaut réel qu'elle imite."""
    import random

    import albumentations as A
    import matplotlib.pyplot as plt

    rows_te, te = prep["rows"]["test"], prep["images"]["test"]

    def defect(name):
        return te[int(rows_te.index[rows_te["classe"] == name][0])]

    def apply(t):
        random.seed(seed)
        np.random.seed(seed)
        return np.clip(A.Compose([t])(image=image)["image"], 0, 1)

    panels = [
        ("retournement (miroir)", apply(A.HorizontalFlip(p=1)), "défaut réel : flip", defect("flip")),
        ("teinte / saturation", apply(A.HueSaturationValue(hue_shift_limit=(15, 15), sat_shift_limit=(0.15, 0.15),
                                                             val_shift_limit=0, p=1)), "défaut réel : color", defect("color")),
        ("bruit + flou", apply(A.Compose([A.GaussNoise(var_limit=(0.002, 0.002), p=1), A.Blur(blur_limit=(5, 5), p=1)])),
         "défaut réel : scratch (texture fine)", defect("scratch")),
    ]
    fig, axes = plt.subplots(len(panels), 3, figsize=(8, 2.7 * len(panels)))
    for r, (t_name, t_img, d_name, d_img) in enumerate(panels):
        for c, (img, title) in enumerate(((image, "saine originale"), (t_img, f"écartée : {t_name}"), (d_img, d_name))):
            axes[r, c].imshow(img)
            axes[r, c].set_title(title, fontsize=9, color="tab:red" if c == 1 else "black")
            axes[r, c].axis("off")
    fig.suptitle("Transformations écartées : chacune rapproche une pièce saine d'un défaut réel")
    fig.tight_layout()
    return fig
