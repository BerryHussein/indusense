"""Entraînement de l'auto-encodeur (B6), suivi par MLflow et mesuré par CodeCarbon.

MLflow et CodeCarbon sont **les mêmes** que pour le ML : `maintenance.train.mlflow_setup` (télémétrie coupée) et
`maintenance.carbon.measure` (hors ligne, France). Seule la boucle d'entraînement est propre au DL.
"""

from __future__ import annotations

from indusense.vision import B6_TODO

VISION_EXPERIMENT = "indusense-vision"


def fit(model, train_images, valid_images, epochs: int, batch_size: int, seed: int | None = None):
    """Entraîne sur les saines ; renvoie l'historique des pertes (train / valid) par époque."""
    raise NotImplementedError(B6_TODO)


def save(model, model_dir, card: dict) -> dict:
    """Écrit le modèle et sa fiche (`card.json`) dans `model_dir` (écrasés à chaque relance)."""
    raise NotImplementedError(B6_TODO)


def reconstruct(model, images):
    """Images reconstruites, même forme que `images` (n, h, w, c), valeurs dans [0, 1]."""
    raise NotImplementedError(B6_TODO)


def prerequisites(category: str | None, data_dir) -> list[dict]:
    """Ce qui manque pour lancer la pipeline DL : catégorie choisie, données MVTec présentes, framework installé,
    auto-encodeur écrit, entraînement écrit. Chaque ligne : {prérequis, ok, détail}."""
    import importlib.util
    from pathlib import Path

    from indusense import config
    from indusense.vision import model

    root = Path(data_dir or config.MVTEC_DIR) / category if category else None
    frameworks = [n for n in ("torch", "tensorflow") if importlib.util.find_spec(n) is not None]
    def written(fn, *args) -> bool:
        try:
            fn(*args)
        except NotImplementedError:
            return False
        except Exception:          # écrit, mais l'appel a besoin d'autre chose : il existe bien
            return True
        return True

    model_ok = bool(frameworks) and written(model.make_autoencoder, config.IMG_SIZE)
    fit_ok = written(fit, None, None, None, 0, 0)
    return [
        {"prérequis": "catégorie MVTec choisie (--category)", "ok": bool(category), "détail": category or "aucune"},
        {"prérequis": "données MVTec AD présentes (train/good)", "ok": bool(root and (root / "train" / "good").is_dir()),
         "détail": root.as_posix() if root else "—"},
        {"prérequis": "framework DL installé (torch ou tensorflow)", "ok": bool(frameworks),
         "détail": ", ".join(frameworks) or "aucun (TensorFlow indisponible pour Python 3.15)"},
        {"prérequis": "auto-encodeur écrit (vision/model.py, B6)", "ok": model_ok,
         "détail": "écrit" if model_ok else "à écrire (B6-6)"},
        {"prérequis": "entraînement écrit (vision/train.py, B6)", "ok": fit_ok,
         "détail": "écrit" if fit_ok else "à écrire (B6-7)"},
    ]
