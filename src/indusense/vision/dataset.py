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


# ------------------------------------------------------------------ téléchargement et manifeste (B6-1)

def manifest_file(category: str | None = None) -> Path:
    return config.MVTEC_MANIFEST_DIR / f"mvtec_{category or config.MVTEC_CATEGORY}.csv"


def md5(path: Path) -> str:
    import hashlib
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_manifest(root: Path) -> pd.DataFrame:
    """Une ligne par fichier image de la catégorie : chemin relatif, taille, md5. Tri déterministe."""
    root = Path(root)
    files = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)
    return pd.DataFrame([{"fichier": p.relative_to(root).as_posix(), "octets": p.stat().st_size, "md5": md5(p)}
                         for p in files], columns=["fichier", "octets", "md5"])


def verify(root: Path, expected: pd.DataFrame) -> dict:
    """Compare les fichiers présents au manifeste attendu : manquants, en trop, modifiés."""
    have = build_manifest(root).set_index("fichier") if Path(root).is_dir() else pd.DataFrame(columns=["octets", "md5"])
    exp = expected.set_index("fichier")
    missing = sorted(set(exp.index) - set(have.index))
    extra = sorted(set(have.index) - set(exp.index))
    common = exp.index.intersection(have.index)
    changed = sorted(common[(exp.loc[common, "md5"] != have.loc[common, "md5"]).to_numpy()])
    return {"attendus": len(exp), "présents": len(have), "manquants": missing, "en trop": extra, "modifiés": changed,
            "ok": not (missing or extra or changed)}


def download(category: str | None = None, revision: str | None = None, data_dir: Path | None = None) -> Path:
    """Télécharge une catégorie MVTec AD depuis le miroir Hugging Face, à une **révision figée** (jeu de données,
    pas un modèle). Les fichiers déjà présents et identiques ne sont pas retéléchargés. Renvoie le dossier."""
    from huggingface_hub import snapshot_download

    category = category or config.MVTEC_CATEGORY
    data_dir = Path(data_dir or config.MVTEC_DIR)
    snapshot_download(repo_id=config.MVTEC_HF_REPO, repo_type="dataset", revision=revision or config.MVTEC_HF_REVISION,
                      allow_patterns=[f"{category}/**", "README.md"], local_dir=data_dir)
    return data_dir / category


# ------------------------------------------------------------------ chargement et normalisation (B6-2)

def _read_resized(path: Path, img_size: int, mode: str):
    """Lit une image (pillow, robuste aux chemins Windows) et la redimensionne (opencv).
    RVB : interpolation « aire » (moyenne des pixels couverts, la bonne méthode pour réduire, sans crénelage).
    Masque : plus proche voisin (aucune valeur intermédiaire inventée : le masque reste binaire)."""
    import cv2
    from PIL import Image

    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB" if mode == "rgb" else "L"))
    interp = cv2.INTER_AREA if mode == "rgb" else cv2.INTER_NEAREST
    return cv2.resize(a, (img_size, img_size), interpolation=interp)


def load_images(root: Path, rows: pd.DataFrame, img_size: int = config.IMG_SIZE) -> np.ndarray:
    """Images `img_size` × `img_size` × 3, float32, valeurs dans [0, 1] (division par 255)."""
    root = Path(root)
    out = np.empty((len(rows), img_size, img_size, 3), dtype=np.float32)
    for i, rel in enumerate(rows["image"]):
        out[i] = _read_resized(root / rel, img_size, "rgb") / 255.0
    return out


def load_masks(root: Path, rows: pd.DataFrame, img_size: int = config.IMG_SIZE) -> np.ndarray:
    """Masques `img_size` × `img_size`, uint8 dans {0, 1} ; une image saine (sans masque) a un masque nul."""
    root = Path(root)
    out = np.zeros((len(rows), img_size, img_size), dtype=np.uint8)
    for i, rel in enumerate(rows["masque"]):
        if isinstance(rel, str):
            out[i] = (_read_resized(root / rel, img_size, "mask") > 127).astype(np.uint8)
    return out


def prepare(category: str | None = None, data_dir: Path | None = None, img_size: int = config.IMG_SIZE,
            seed: int | None = None) -> dict:
    """Étape 1 de la consigne : inventaire, split (saines train / validation, test), chargement, masques du test."""
    root = category_dir(category, data_dir)
    inv = inventory(root)
    parts = split(inv, seed)
    images = {k: load_images(root, v, img_size) for k, v in parts.items()}
    return {"root": root, "inventory": inv, "rows": parts, "images": images,
            "test_masks": load_masks(root, parts["test"], img_size), "img_size": img_size}


def prepare_checks(prep: dict) -> pd.DataFrame:
    """Contrôles GO / NO GO des données préparées."""
    rows, imgs, n = prep["rows"], prep["images"], prep["img_size"]
    masks = prep["test_masks"]
    again = split(prep["inventory"])
    defects = rows["test"]["label"].to_numpy() == 1
    checks = [
        ("Formes identiques (n, taille, taille, 3)", all(a.shape[1:] == (n, n, 3) for a in imgs.values()),
         " / ".join(f"{k} {a.shape[0]}" for k, a in imgs.items())),
        ("Valeurs float32 dans [0, 1]", all(a.dtype == np.float32 and a.min() >= 0 and a.max() <= 1 for a in imgs.values()), ""),
        ("Aucune pièce défectueuse en train ni en validation",
         bool((rows["train"]["label"] == 0).all() and (rows["valid"]["label"] == 0).all()), ""),
        ("Train et validation disjoints", not set(rows["train"]["image"]) & set(rows["valid"]["image"]), ""),
        ("Split identique d'une exécution à l'autre (graine fixe)",
         again["train"]["image"].tolist() == rows["train"]["image"].tolist()
         and again["valid"]["image"].tolist() == rows["valid"]["image"].tolist(), ""),
        ("Masques binaires {0, 1}", set(np.unique(masks).tolist()) <= {0, 1}, ""),
        ("Chaque défaut garde une zone dans son masque après réduction", bool(masks[defects].reshape(defects.sum(), -1).max(axis=1).all()),
         f"plus petite zone : {int(masks[defects].reshape(defects.sum(), -1).sum(axis=1).min())} pixels"),
        ("Images saines du test : masque nul", bool(masks[~defects].max() == 0) if (~defects).any() else True, ""),
    ]
    return pd.DataFrame(checks, columns=["contrôle", "ok", "détail"])


def pixel_stats(images: np.ndarray) -> pd.DataFrame:
    """Moyenne et écart-type par canal (sur le train) : repère pour la partie 2."""
    flat = images.reshape(-1, images.shape[-1])
    return pd.DataFrame({"canal": ["R", "V", "B"], "moyenne": flat.mean(axis=0), "écart-type": flat.std(axis=0)})


# ------------------------------------------------------------------ géométrie des pièces (B6-2, utile pour B6-3)

FOREGROUND = 0.25       # seuil de luminosité qui sépare l'écrou (clair) du fond (sombre)
ANGLE_STEP = 2          # pas de recherche de l'orientation, en degrés


def geometry(images: np.ndarray) -> pd.DataFrame:
    """Position et taille de la pièce : centre de la zone claire (écart au centre de l'image, en % du côté) et part
    de l'image occupée. Mesure la variation **réelle** de cadrage entre photos."""
    n, h, w, _ = images.shape
    gray = images.mean(axis=-1)
    rows = []
    for g in gray:
        ys, xs = np.nonzero(g > FOREGROUND)
        rows.append({"décalage x (%)": 100 * (xs.mean() - (w - 1) / 2) / w, "décalage y (%)": 100 * (ys.mean() - (h - 1) / 2) / h,
                     "surface (%)": 100 * len(xs) / (h * w)})
    return pd.DataFrame(rows)


def orientations(images: np.ndarray, reference: int = 0, step: int = ANGLE_STEP) -> np.ndarray:
    """Orientation de chaque pièce par rapport à une pièce de référence : l'angle (0 à 360°) qui, appliqué à la
    référence, ressemble le plus à la pièce (corrélation des niveaux de gris centrés sur la pièce)."""
    import cv2

    gray = images.mean(axis=-1).astype(np.float32)
    h, w = gray.shape[1:]
    angles = np.arange(0, 360, step)
    ref = gray[reference]
    center = (w / 2 - 0.5, h / 2 - 0.5)
    rotated = np.stack([cv2.warpAffine(ref, cv2.getRotationMatrix2D(center, float(a), 1.0), (w, h)) for a in angles])
    rotated = rotated.reshape(len(angles), -1)
    rotated = rotated - rotated.mean(axis=1, keepdims=True)
    rotated /= np.linalg.norm(rotated, axis=1, keepdims=True)
    g = gray.reshape(len(gray), -1)
    g = g - g.mean(axis=1, keepdims=True)
    g /= np.linalg.norm(g, axis=1, keepdims=True)
    return angles[np.argmax(g @ rotated.T, axis=1)].astype(float)


def orientation_summary(angles: np.ndarray, sym: int = 1) -> dict:
    """Dispersion des orientations : part des pièces à moins de 15° de la référence (modulo la symétrie `sym`)."""
    period = 360 / sym
    a = np.mod(angles, period)
    dev = np.minimum(a, period - a)
    return {"symétrie": sym, "pièces à ± 15° de la référence": float((dev <= 15).mean()),
            "écart médian (°)": float(np.median(dev)), "écart max (°)": float(dev.max())}
