"""Score d'anomalie à partir de la reconstruction : carte d'erreur, score par image, seuil, AUROC.

Indépendant du framework (numpy + scikit-learn) : codé et testé dès B7-7. Les images sont des tableaux
(n, h, w, c) ou (n, h, w) de valeurs dans [0, 1].
"""

from __future__ import annotations

import numpy as np

THRESHOLD_QUANTILE = 0.99    # seuil = 99e centile des scores des pièces saines de validation
TOP_SHARE = 0.01             # score d'une image = moyenne du 1 % des pixels les plus mal reconstruits


MAP_KINDS = ("mse", "ssim")


def error_map(images: np.ndarray, reconstructions: np.ndarray, kind: str = "mse") -> np.ndarray:
    """Carte d'erreur par pixel, moyennée sur les canaux : (n, h, w). C'est la heatmap.

    `mse` : erreur quadratique. `ssim` : 1 − SSIM local (fenêtre 11 × 11, bords par réflexion), la carte qui
    correspond à un modèle entraîné avec la perte SSIM (B6-8) ; elle demande PyTorch."""
    images, reconstructions = np.asarray(images, dtype=float), np.asarray(reconstructions, dtype=float)
    if images.shape != reconstructions.shape:
        raise ValueError(f"formes différentes : {images.shape} et {reconstructions.shape}")
    if kind == "ssim":
        from indusense.vision import model

        if images.ndim == 3:
            images, reconstructions = images[..., None], reconstructions[..., None]
        out = []
        for i in range(0, len(images), 64):
            s = model.ssim_map(model.to_tensor(images[i:i + 64]).double(),
                               model.to_tensor(reconstructions[i:i + 64]).double(), same_size=True)
            out.append((1 - s).mean(dim=1).clamp(min=0).numpy())
        return np.concatenate(out)
    if kind != "mse":
        raise ValueError(f"carte inconnue : {kind} (attendu : {', '.join(MAP_KINDS)})")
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


def pixel_auroc(maps: np.ndarray, masks: np.ndarray) -> float:
    """AUROC au niveau du pixel : la carte d'erreur sépare-t-elle les pixels des défauts (masque = 1) des autres ?
    Calculée sur tous les pixels de toutes les images fournies (saines comprises), comme pour MVTec AD."""
    from sklearn.metrics import roc_auc_score

    return float(roc_auc_score(np.asarray(masks).ravel().astype(int), np.asarray(maps, dtype=float).ravel()))


def threshold_curve(scores: np.ndarray, labels: np.ndarray, n: int = 200) -> "pd.DataFrame":
    """Pour une grille de seuils : part des défauts détectés (rappel) et part des saines en fausse alerte.
    Abaisser le seuil fait monter les deux : c'est l'arbitrage du point de réflexion de la consigne."""
    import pandas as pd

    scores, labels = np.asarray(scores, dtype=float), np.asarray(labels, dtype=int)
    grid = np.unique(np.quantile(scores, np.linspace(0, 1, n)))
    return pd.DataFrame({"seuil": grid,
                         "défauts détectés": [(scores[labels == 1] >= s).mean() for s in grid],
                         "fausses alertes": [(scores[labels == 0] >= s).mean() for s in grid]})



def bootstrap_auroc(scores: np.ndarray, labels: np.ndarray, n: int = 2000, seed: int = 0,
                    level: float = 0.90) -> tuple[float, float]:
    """Intervalle de confiance de l'AUROC image par bootstrap stratifié (saines et défauts rééchantillonnés
    séparément, effectifs conservés). Avec 22 saines au test, l'intervalle est large : il faut le dire."""
    from sklearn.metrics import roc_auc_score

    scores, labels = np.asarray(scores, dtype=float), np.asarray(labels, dtype=int)
    rng = np.random.default_rng(seed)
    pos, neg = np.flatnonzero(labels == 1), np.flatnonzero(labels == 0)
    values = []
    for _ in range(n):
        idx = np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])
        values.append(roc_auc_score(labels[idx], scores[idx]))
    a = (1 - level) / 2
    return float(np.quantile(values, a)), float(np.quantile(values, 1 - a))


def confusion(scores: np.ndarray, labels: np.ndarray, threshold: float) -> "pd.DataFrame":
    """Matrice de confusion au seuil : lignes = vérité (saine / défaut), colonnes = décision (normale / alerte)."""
    import pandas as pd

    scores, labels = np.asarray(scores, dtype=float), np.asarray(labels, dtype=int)
    alert = scores >= threshold
    return pd.DataFrame([[int(((labels == 0) & ~alert).sum()), int(((labels == 0) & alert).sum())],
                         [int(((labels == 1) & ~alert).sum()), int(((labels == 1) & alert).sum())]],
                        index=["vérité : saine", "vérité : défaut"], columns=["décision : normale", "décision : alerte"])
