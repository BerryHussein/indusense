"""Données MVTec AD : inventaire, split saines / défauts, normalisation.

Arborescence MVTec AD d'une catégorie (ex. `data/mvtec/bottle/`) :

    train/good/*.png                      pièces saines (seules utilisées pour apprendre)
    test/good/*.png                       pièces saines de test
    test/<défaut>/*.png                   pièces défectueuses, un dossier par type de défaut
    ground_truth/<défaut>/*_mask.png      masques des zones défectueuses

L'inventaire et le split ne lisent que les noms de fichiers : ils sont codés et testés dès B7-7.
La lecture et la normalisation des images dépendent de B6.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from indusense import config
from indusense.vision import B6_TODO

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp"}
GOOD = "good"
VALID_SHARE = 0.2            # part des pièces saines d'entraînement gardée pour choisir le seuil


def category_dir(category: str | None = None, data_dir: Path | None = None) -> Path:
    category = category or config.MVTEC_CATEGORY
    if not category:
        raise ValueError("Catégorie MVTec non choisie (config.MVTEC_CATEGORY ou --category) : décision attendue en B6.")
    return Path(data_dir or config.MVTEC_DIR) / category


def inventory(root: Path) -> pd.DataFrame:
    """Une ligne par image : partie (train / test), classe (good ou type de défaut), étiquette (0 saine, 1 défaut),
    chemin relatif et masque associé s'il existe. Tri déterministe."""
    root = Path(root)
    rows = []
    for part in ("train", "test"):
        for cls_dir in sorted(p for p in (root / part).glob("*") if p.is_dir()):
            for f in sorted(p for p in cls_dir.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES):
                mask = root / "ground_truth" / cls_dir.name / f"{f.stem}_mask.png"
                rows.append({"partie": part, "classe": cls_dir.name, "label": int(cls_dir.name != GOOD),
                             "image": f.relative_to(root).as_posix(),
                             "masque": mask.relative_to(root).as_posix() if mask.exists() else None})
    return pd.DataFrame(rows, columns=["partie", "classe", "label", "image", "masque"])


def inventory_checks(inv: pd.DataFrame) -> pd.DataFrame:
    """Contrôles GO / NO GO avant d'entraîner : l'auto-encodeur n'apprend **que** des pièces saines."""
    train, test = inv[inv["partie"] == "train"], inv[inv["partie"] == "test"]
    defects = test[test["label"] == 1]
    rows = [("Des pièces saines pour apprendre (train/good)", len(train) > 0, f"{len(train)} images"),
            ("Aucune pièce défectueuse dans le train", bool((train["label"] == 0).all()), ""),
            ("Le test contient des saines et des défauts (AUROC calculable)",
             test["label"].nunique() == 2, f"{(test['label'] == 0).sum()} saines / {len(defects)} défauts"),
            ("Chaque défaut a son masque (heatmaps comparables)", bool(defects["masque"].notna().all()),
             f"{defects['masque'].notna().sum()} / {len(defects)}")]
    return pd.DataFrame(rows, columns=["contrôle", "ok", "détail"])


def split(inv: pd.DataFrame, seed: int | None = None, valid_share: float = VALID_SHARE) -> dict[str, pd.DataFrame]:
    """train (saines) / valid (saines, pour le seuil) / test (saines + défauts, lu une fois). Tirage à graine fixe."""
    rng = np.random.default_rng(config.RANDOM_SEED if seed is None else seed)
    good = inv[(inv["partie"] == "train") & (inv["label"] == 0)].reset_index(drop=True)
    idx = rng.permutation(len(good))
    n_valid = int(round(valid_share * len(good)))
    return {"train": good.iloc[np.sort(idx[n_valid:])].reset_index(drop=True),
            "valid": good.iloc[np.sort(idx[:n_valid])].reset_index(drop=True),
            "test": inv[inv["partie"] == "test"].reset_index(drop=True)}


def load_images(root: Path, rows: pd.DataFrame, img_size: int = config.IMG_SIZE):
    """Images redimensionnées `img_size` × `img_size`, valeurs dans [0, 1] (normalisation de B6)."""
    raise NotImplementedError(B6_TODO)
