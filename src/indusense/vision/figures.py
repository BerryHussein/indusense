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


# ------------------------------------------------------------------ partie 2 : auto-encodeur

def bottleneck_figure(summaries: dict[str, pd.DataFrame], input_values: int):
    """Nombre de valeurs transportées après chaque couche (convolutions et déconvolutions), pour chaque variante.
    La ligne pointillée marque la taille de l'image d'entrée : un goulot proche de cette ligne laisse passer presque
    toute l'image (piège de l'identité)."""
    import matplotlib.pyplot as plt

    colors = {"A": "#d9822b", "B": "#2b6cb0"}
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for key, s in summaries.items():
        s = s[s["type"].isin(["Conv2d", "ConvTranspose2d"])].reset_index(drop=True)
        x = np.arange(len(s) + 1)
        y = [input_values] + list(s["valeurs en sortie"])
        wide = key == "B"                     # tracée plus large dessous : les segments communs restent visibles
        ax.plot(x, y, marker="o", color=colors.get(key), label=f"variante {key}", lw=4 if wide else 1.6,
                alpha=0.55 if wide else 1, zorder=2 if wide else 3)
        z = int(s["valeurs en sortie"].iloc[2])
        ratio = f"{input_values / z:.1f}".replace(".", ",")
        values = f"{z:,}".replace(",", " ")
        label = f"goulot {key} : {values} valeurs (ratio {ratio})"
        if wide:
            ax.annotate(label, (3, z), textcoords="offset points", xytext=(14, -4), fontsize=9, color=colors[key])
        else:                                 # dans la zone vide à droite, flèche vers le point
            ax.annotate(label, (3, z), xytext=(4.25, z / 3), fontsize=9, color=colors[key],
                        arrowprops={"arrowstyle": "->", "color": colors[key], "lw": 1})
    ax.axhline(input_values, ls="--", color="grey", lw=1)
    ax.text(0.1, input_values / 1.4, f"image d'entrée : {input_values:,} valeurs".replace(",", " "), fontsize=9,
            color="grey")
    ax.set_yscale("log")
    ax.set_xticks(range(7), ["entrée", "conv 1", "conv 2", "conv 3\n(goulot)", "déconv 1", "déconv 2",
                             "déconv 3\n(sortie)"])
    ax.set_ylabel("valeurs transportées (échelle log)")
    ax.set_title("Taille de la représentation couche par couche", fontsize=11)
    ax.legend(loc="lower left")
    ax.grid(alpha=0.3, which="both")
    fig.tight_layout()
    return fig


RUN_COLORS = {"ae-A-mse": "#d9822b", "ae-A-ssim": "#f0b37e", "ae-B-mse": "#2b6cb0", "ae-B-ssim": "#7fb3e0"}


def learning_curves(histories: dict[str, pd.DataFrame]):
    """Trois panneaux, une courbe par variante : perte d'entraînement et de validation (chaque modèle avec sa propre
    perte), puis MSE et SSIM de validation (mêmes mesures pour tous : comparables)."""
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.3))
    for name, h in histories.items():
        c = RUN_COLORS.get(name)
        axes[0].plot(h["époque"], h["perte train"], color=c, ls=":", lw=1)
        axes[0].plot(h["époque"], h["perte validation"], color=c, lw=1.6, label=name)
        axes[1].plot(h["époque"], h["MSE validation"], color=c, lw=1.6, label=name)
        axes[2].plot(h["époque"], h["SSIM validation"], color=c, lw=1.6, label=name)
        best = h.loc[h["meilleure"]].iloc[0]
        axes[0].plot(best["époque"], best["perte validation"], "o", color=c, ms=5)
    axes[0].set(title="Perte propre à chaque modèle\n(pointillé : train ; plein : validation ; ● meilleure époque)",
                yscale="log", xlabel="époque")
    axes[1].set(title="MSE de validation (plus bas = mieux)", yscale="log", xlabel="époque")
    axes[2].set(title="SSIM de validation (plus haut = mieux)", xlabel="époque")
    for ax in axes:
        ax.grid(alpha=0.3, which="both")
    axes[1].legend(fontsize=9)
    fig.tight_layout()
    return fig


def reconstructions(images: np.ndarray, recons: dict[str, np.ndarray], idx=(0, 1, 2), title: str = ""):
    """Une ligne par image : l'original puis la reconstruction de chaque variante (pièces saines de validation)."""
    import matplotlib.pyplot as plt

    cols = 1 + len(recons)
    fig, axes = plt.subplots(len(idx), cols, figsize=(2.6 * cols, 2.7 * len(idx)))
    axes = np.atleast_2d(axes)
    for r, i in enumerate(idx):
        axes[r, 0].imshow(images[i])
        axes[r, 0].set_title("original", fontsize=9)
        for c, (name, rec) in enumerate(recons.items(), start=1):
            axes[r, c].imshow(np.clip(rec[i], 0, 1))
            axes[r, c].set_title(name, fontsize=9)
    for ax in axes.ravel():
        ax.axis("off")
    if title:
        fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    return fig


def synthetic_defects(valid_images: np.ndarray, synth: dict, idx=(0, 1, 2)):
    """Ligne par image de validation : la pièce saine, puis chaque faux défaut avec le contour de son masque."""
    import matplotlib.pyplot as plt

    rows = synth["rows"]
    kinds = [k for k in rows["type"].unique() if k != "saine"]
    fig, axes = plt.subplots(len(idx), 1 + len(kinds), figsize=(2.8 * (1 + len(kinds)), 2.9 * len(idx)))
    axes = np.atleast_2d(axes)
    for r, i in enumerate(idx):
        axes[r, 0].imshow(valid_images[i])
        axes[r, 0].set_title("saine (validation)", fontsize=9)
        for c, k in enumerate(kinds, start=1):
            j = rows.index[(rows["image"] == i) & (rows["type"] == k)][0]
            axes[r, c].imshow(synth["images"][j])
            axes[r, c].contour(synth["masks"][j], levels=[0.5], colors="#e53e3e", linewidths=0.8)
            axes[r, c].set_title(f"faux défaut : {k}", fontsize=9)
    for ax in axes.ravel():
        ax.axis("off")
    fig.tight_layout()
    return fig


SCORE_LABEL = "score d'anomalie (moyenne du 1 % des pixels les plus mal reconstruits)"


def score_histogram(scores: np.ndarray, groups: pd.Series, threshold: float, title: str = "",
                    xlabel: str = SCORE_LABEL):
    """Histogramme des scores d'anomalie par groupe (« saine » puis chaque type de défaut), ligne du seuil."""
    import matplotlib.pyplot as plt

    groups = pd.Series(groups).reset_index(drop=True)
    order = ["saine"] + [g for g in groups.unique() if g != "saine"]
    palette = ["#2f855a", "#d9822b", "#c53030", "#6b46c1", "#2b6cb0", "#975a16"]
    bins = np.linspace(np.min(scores), np.max(scores), 40)
    fig, ax = plt.subplots(figsize=(9, 4))
    for g, color in zip(order, palette):
        s = np.asarray(scores)[groups == g]
        ax.hist(s, bins=bins, alpha=0.55 if g != "saine" else 0.8, color=color, label=f"{g} ({len(s)})",
                histtype="stepfilled" if g == "saine" else "step", lw=1.8)
    ax.axvline(threshold, color="black", ls="--", lw=1.2)
    ax.text(threshold, ax.get_ylim()[1] * 0.95, "  seuil", va="top", fontsize=9)
    ax.set(xlabel=xlabel, ylabel="images", title=title)
    ax.legend(fontsize=9)
    fig.tight_layout()
    return fig


def threshold_tradeoff(curve: pd.DataFrame, threshold: float, title: str = ""):
    """Défauts détectés et fausses alertes selon le seuil : abaisser le seuil fait monter les deux."""
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(curve["seuil"], 100 * curve["défauts détectés"], color="#c53030", label="défauts détectés (%)")
    ax.plot(curve["seuil"], 100 * curve["fausses alertes"], color="#2b6cb0", label="saines en fausse alerte (%)")
    ax.axvline(threshold, color="black", ls="--", lw=1.2)
    ax.text(threshold, 97, "  seuil retenu", va="top", fontsize=9)
    ax.set(xlabel="seuil", ylabel="%", ylim=(0, 101), title=title)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=9)
    fig.tight_layout()
    return fig


def heatmaps(images: np.ndarray, recons: np.ndarray | None, maps: np.ndarray, masks: np.ndarray, idx, titles,
             vmax: float | None = None, map_title: str = "heatmap (erreur)", bar_label: str = "erreur par pixel"):
    """Une ligne par image : original | reconstruction | heatmap (carte superposée) | masque de vérité.
    Sans reconstruction (`recons=None`, PatchCore) : la colonne reconstruction disparaît.
    L'échelle de couleur de la heatmap est **commune** à toutes les lignes (`vmax`) : on compare les intensités."""
    import matplotlib.pyplot as plt

    vmax = vmax or float(np.quantile(np.asarray(maps)[list(idx)], 0.999))
    ncol = 4 if recons is not None else 3
    fig, axes = plt.subplots(len(idx), ncol, figsize=(2.75 * ncol, 2.75 * len(idx)))
    axes = np.atleast_2d(axes)
    for r, (i, title) in enumerate(zip(idx, titles)):
        c = 0
        axes[r, c].imshow(images[i])
        axes[r, c].set_title(title, fontsize=9)
        if recons is not None:
            c += 1
            axes[r, c].imshow(np.clip(recons[i], 0, 1))
            axes[r, c].set_title("reconstruction", fontsize=9)
        c += 1
        axes[r, c].imshow(images[i].mean(axis=-1), cmap="gray")
        im = axes[r, c].imshow(maps[i], cmap="inferno", alpha=0.65, vmin=0, vmax=vmax)
        axes[r, c].set_title(map_title, fontsize=9)
        c += 1
        axes[r, c].imshow(images[i])
        if masks[i].any():
            axes[r, c].contour(masks[i], levels=[0.5], colors="#38a169", linewidths=1.2)
        axes[r, c].set_title("masque (vérité)" if masks[i].any() else "aucun masque (saine)", fontsize=9)
    for ax in axes.ravel():
        ax.axis("off")
    fig.tight_layout(rect=(0, 0, 0.9, 1))
    cax = fig.add_axes((0.92, 0.3, 0.015, 0.4))         # à droite de la grille : ne réduit pas les images
    fig.colorbar(im, cax=cax, label=bar_label)
    return fig


def confusion_figure(matrix: pd.DataFrame, title: str = ""):
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(4.6, 3.6))
    ax.imshow(matrix.to_numpy(), cmap="Blues")
    for (r, c), v in np.ndenumerate(matrix.to_numpy()):
        ax.text(c, r, str(v), ha="center", va="center", fontsize=14,
                color="white" if v > matrix.to_numpy().max() / 2 else "black")
    ax.set_xticks(range(2), matrix.columns, fontsize=9)
    ax.set_yticks(range(2), matrix.index, fontsize=9)
    ax.set_title(title, fontsize=10)
    fig.tight_layout()
    return fig


def comparison_heatmaps(images: np.ndarray, maps: dict[str, np.ndarray], masks: np.ndarray, idx, titles,
                        vmax: dict[str, float] | None = None):
    """Une ligne par image : original | une carte par méthode | masque. Chaque méthode a **sa propre** échelle de
    couleur (unités différentes : erreur de reconstruction, distance à la banque), commune à toutes ses lignes ;
    par défaut, de son 1er au 99,9e centile sur les images montrées."""
    import cv2
    import matplotlib.pyplot as plt

    size = images.shape[1]
    resized = {k: np.stack([cv2.resize(m.astype(np.float32), (size, size), interpolation=cv2.INTER_LINEAR)
                            if m.shape[0] != size else m for m in np.asarray(v)[list(idx)]]) for k, v in maps.items()}
    scale = {k: (float(np.quantile(v, 0.01)), (vmax or {}).get(k) or float(np.quantile(v, 0.999)))
             for k, v in resized.items()}
    ncol = 2 + len(maps)
    fig, axes = plt.subplots(len(idx), ncol, figsize=(2.75 * ncol, 2.75 * len(idx)))
    axes = np.atleast_2d(axes)
    for r, (i, title) in enumerate(zip(idx, titles)):
        axes[r, 0].imshow(images[i])
        axes[r, 0].set_title(title, fontsize=9)
        for c, (name, v) in enumerate(resized.items(), start=1):
            axes[r, c].imshow(images[i].mean(axis=-1), cmap="gray")
            axes[r, c].imshow(v[r], cmap="inferno", alpha=0.65, vmin=scale[name][0], vmax=scale[name][1])
            axes[r, c].set_title(name, fontsize=9)
        axes[r, -1].imshow(images[i])
        if masks[i].any():
            axes[r, -1].contour(masks[i], levels=[0.5], colors="#38a169", linewidths=1.2)
        axes[r, -1].set_title("masque (vérité)" if masks[i].any() else "aucun masque (saine)", fontsize=9)
    for ax in axes.ravel():
        ax.axis("off")
    fig.tight_layout()
    return fig
