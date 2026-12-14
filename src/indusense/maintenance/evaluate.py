"""Évaluation : validation croisée temporelle sur le train, lecture sur la validation, tableau de référence.

Le test n'est jamais lu ici (il l'est une seule fois, à la synthèse B7-8)."""

from __future__ import annotations

import time
import warnings

import numpy as np
import pandas as pd

from indusense import ml_compare as mc
from indusense import ml_optimize as mo


def folds_for(data: dict) -> list[dict]:
    """Plis de la validation croisée temporelle (3 plis, fenêtre croissante, purge 7 jours), identiques au 09/12."""
    tr = data["train"]
    return mo.make_folds(tr["meta"], tr["y"])


def cross_validate(make, data: dict, folds: list[dict], report=None) -> dict:
    """PR-AUC moyenne sur les plis (`make()` fabrique un pipeline neuf pour chaque pli)."""
    return mo.cross_validate(make, data, folds, report=report)


def fit_train(make, data: dict):
    """Ajuste un pipeline neuf sur **tout** le train ; renvoie (modèle, durée en s)."""
    from sklearn.exceptions import ConvergenceWarning

    m = make()
    t0 = time.perf_counter()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        m.fit(data["train"]["X"], data["train"]["y"])
    return m, time.perf_counter() - t0


def valid_view(name: str, model, data: dict) -> dict:
    """Lecture sur la validation : PR-AUC (intervalle par arrêt), ROC-AUC, seuil F2, arrêts annoncés, fausses alertes."""
    return mc.frozen_view(name, model, data)


def train_pr_auc(model, data: dict) -> float:
    from sklearn.metrics import average_precision_score
    tr = data["train"]
    return float(average_precision_score(tr["y"], model.predict_proba(tr["X"])[:, 1]))


REFERENCE_COLUMNS = ["modèle", "PR-AUC VC", "écart-type VC", "ROC-AUC VC", "PR-AUC train", "PR-AUC valid",
                     "IC 90 % bas", "IC 90 % haut", "ROC-AUC valid", "plancher valid", "arrêts annoncés",
                     "fausses alertes / semaine", "ajustement (s)"]


def reference_row(name: str, cv: dict, model, data: dict, fit_s: float) -> dict:
    """Une ligne du tableau de référence : validation croisée + validation + écart train (sur-apprentissage)."""
    v = valid_view(name, model, data)
    return {"modèle": name, "PR-AUC VC": cv["mean"], "écart-type VC": cv["std"], "ROC-AUC VC": cv["roc_mean"],
            "PR-AUC train": train_pr_auc(model, data), "PR-AUC valid": v["PR-AUC valid"],
            "IC 90 % bas": v["IC 90 % bas"], "IC 90 % haut": v["IC 90 % haut"], "ROC-AUC valid": v["ROC-AUC valid"],
            "plancher valid": v["plancher"], "arrêts annoncés": v["arrêts annoncés"],
            "fausses alertes / semaine": v["fausses alertes / semaine"], "ajustement (s)": fit_s}


def same_predictions(make, data: dict) -> bool:
    """Deux ajustements indépendants donnent-ils exactement les mêmes probabilités sur la validation ?"""
    a, _ = fit_train(make, data)
    b, _ = fit_train(make, data)
    X = data["valid"]["X"]
    return bool(np.array_equal(a.predict_proba(X), b.predict_proba(X)))


def to_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)[REFERENCE_COLUMNS]
