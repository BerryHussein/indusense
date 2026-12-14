"""Score d'anomalie à partir de la reconstruction : carte d'erreur, score par image, seuil, AUROC.

Indépendant du framework (numpy + scikit-learn) : codé et testé dès B7-7. Les images sont des tableaux
(n, h, w, c) ou (n, h, w) de valeurs dans [0, 1].
"""

from __future__ import annotations

import numpy as np

THRESHOLD_QUANTILE = 0.99    # seuil = 99e centile des scores des pièces saines de validation
TOP_SHARE = 0.01             # score d'une image = moyenne du 1 % des pixels les plus mal reconstruits


def error_map(images: np.ndarray, reconstructions: np.ndarray) -> np.ndarray:
    """Erreur quadratique par pixel, moyennée sur les canaux : (n, h, w). C'est la heatmap."""
    images, reconstructions = np.asarray(images, dtype=float), np.asarray(reconstructions, dtype=float)
    if images.shape != reconstructions.shape:
        raise ValueError(f"formes différentes : {images.shape} et {reconstructions.shape}")
    e = (images - reconstructions) ** 2
    return e.mean(axis=-1) if e.ndim == 4 else e


def image_scores(maps: np.ndarray, top_share: float = TOP_SHARE) -> np.ndarray:
    """Score par image : moyenne des pixels les plus mal reconstruits. Un petit défaut localisé ne se perd pas dans
    la moyenne de toute l'image."""
    flat = np.sort(np.asarray(maps, dtype=float).reshape(len(maps), -1), axis=1)
    k = max(1, int(np.ceil(top_share * flat.shape[1])))
    return flat[:, -k:].mean(axis=1)


def choose_threshold(healthy_scores: np.ndarray, quantile: float = THRESHOLD_QUANTILE) -> float:
    """Seuil fixé sur des pièces **saines** seulement (validation) : aucun défaut n'est vu avant le test."""
    return float(np.quantile(np.asarray(healthy_scores, dtype=float), quantile))


def evaluate(scores: np.ndarray, labels: np.ndarray, threshold: float) -> dict:
    """AUROC (sans seuil), puis lecture au seuil : défauts détectés, fausses alertes."""
    from sklearn.metrics import roc_auc_score

    scores, labels = np.asarray(scores, dtype=float), np.asarray(labels, dtype=int)
    alert = scores >= threshold
    return {"AUROC": float(roc_auc_score(labels, scores)), "seuil": float(threshold),
            "défauts détectés": int((alert & (labels == 1)).sum()), "défauts": int((labels == 1).sum()),
            "fausses alertes": int((alert & (labels == 0)).sum()), "saines": int((labels == 0).sum())}


def heatmap(error: np.ndarray) -> np.ndarray:
    """Carte d'erreur ramenée à [0, 1] pour l'affichage (superposée à l'image en B6)."""
    e = np.asarray(error, dtype=float)
    span = e.max() - e.min()
    return (e - e.min()) / span if span > 0 else np.zeros_like(e)
