"""Fabriques de modèles : logistique (model-v1, saga / elastic net), forêt, HistGradientBoosting, XGBoost.
Tous partagent le même préprocesseur du Gold (sans le one-hot machine, M14).

Brique B7-5 : reprise sans changement de logique de ml.py / ml_compare.py / ml_optimize.py.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from indusense import config, gold
from indusense.config import PROJECT_ROOT
from sklearn.base import BaseEstimator, ClassifierMixin
from indusense.maintenance.data import (  # noqa: F401
    MODEL_ONE_HOT,
)


def class_weights(y_train: pd.Series) -> dict:
    """Poids calculés **sur le train** seulement. `balanced` : w_c = n / (2 · n_c) ; `scale_pos_weight` (XGBoost,
    M11 = non) = n_neg / n_pos, calculé pour mémoire."""
    import numpy as np
    from sklearn.utils.class_weight import compute_class_weight

    w = compute_class_weight("balanced", classes=np.array([0, 1]), y=y_train.to_numpy())
    n, pos = len(y_train), int(y_train.sum())
    return {"fitted_on": "train", "rows": n, "positives": pos, "weight_0": float(w[0]), "weight_1": float(w[1]),
            "ratio_1_over_0": float(w[1] / w[0]), "scale_pos_weight": (n - pos) / pos}


DEFAULT_C = 1.0            # valeur par défaut de scikit-learn ; réglée en phase 4 (M5)


MAX_ITER = 5000


RANDOM_STATE = 0


def make_model(C: float = DEFAULT_C, class_weight: str | None = "balanced", with_machine: bool = True):
    """`Pipeline` complet (M3) : préprocesseur du Gold (imputation médiane → `RobustScaler` pour les numériques,
    one-hot machine / modèle / ligne, criticité ordinale, indicateurs inchangés) → régression logistique L2 pondérée
    (M4, M5). Tout est ajusté par `fit` sur le train : rien n'est appris sur la validation ou le test."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    return Pipeline([
        ("prep", gold.make_preprocessor(None if with_machine else MODEL_ONE_HOT)),
        ("model", LogisticRegression(C=C, class_weight=class_weight, max_iter=MAX_ITER,
                                     random_state=RANDOM_STATE)),
    ])


def make_reference():
    """Référence « toujours 0 » (M10), dans la même interface que le modèle."""
    from sklearn.dummy import DummyClassifier
    return DummyClassifier(strategy="most_frequent")


# Réglages fixes (pas réglés par la grille) : déséquilibre, graine, et pas d'arrêt anticipé pour le boosting —
# celui de scikit-learn tirerait une validation **aléatoire** dans le train, mélangeant passé et avenir.
FOREST_FIXED = {"n_estimators": 500, "class_weight": "balanced_subsample", "random_state": RANDOM_STATE, "n_jobs": -1}


BOOSTING_FIXED = {"class_weight": "balanced", "early_stopping": False, "random_state": RANDOM_STATE}


# Valeurs par défaut de scikit-learn pour les hyperparamètres de la grille (évaluées en plus, C2).
FOREST_DEFAULTS = {"max_depth": None, "min_samples_leaf": 1, "max_features": "sqrt"}


BOOSTING_DEFAULTS = {"learning_rate": 0.1, "max_iter": 100, "max_leaf_nodes": 31, "min_samples_leaf": 20,
                     "l2_regularization": 0.0}


def _pipeline(estimator):
    """Même préprocesseur que `model-v1` (C3) : médiane → RobustScaler, one-hot modèle / ligne (sans la machine,
    M14), criticité ordinale. Pour un arbre, la mise à l'échelle ne change pas les découpages ; elle garde les
    entrées strictement identiques entre les trois modèles."""
    from sklearn.pipeline import Pipeline
    return Pipeline([("prep", gold.make_preprocessor(MODEL_ONE_HOT)), ("model", estimator)])


def make_forest(**params):
    from sklearn.ensemble import RandomForestClassifier
    return _pipeline(RandomForestClassifier(**{**FOREST_FIXED, **FOREST_DEFAULTS, **params}))


def make_boosting(**params):
    from sklearn.ensemble import HistGradientBoostingClassifier
    return _pipeline(HistGradientBoostingClassifier(**{**BOOSTING_FIXED, **BOOSTING_DEFAULTS, **params}))


MAKERS = {"forest": make_forest, "boosting": make_boosting}


SAGA_TOL = 1e-3           # O0 : saga jusqu'à 28 s par ajustement avec la tolérance par défaut (1e-4), 3,7 s ici


SAGA_MAX_ITER = 5000


LOGISTIC_FIXED = {"solver": "saga", "tol": SAGA_TOL, "max_iter": SAGA_MAX_ITER, "random_state": RANDOM_STATE}


def make_logistic(C: float, l1_ratio: float, weight: str = "balanced", w_pos: float | None = None):
    """Même préprocesseur que `model-v1` ; régression logistique elastic net (`saga`)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    cw = "balanced" if weight == "balanced" else {0: 1.0, 1: float(w_pos)}
    fixed = {**LOGISTIC_FIXED, "random_state": config.RANDOM_SEED}     # graine lue à l'appel (option --seed)
    return Pipeline([("prep", gold.make_preprocessor(MODEL_ONE_HOT)),
                     ("model", LogisticRegression(C=C, l1_ratio=l1_ratio, class_weight=cw, **fixed))])


# ---------------------------------------------------------------- XGBoost (B7-1)

# Réglages par défaut de XGBoost 3.4 (écrits explicitement : la baseline ne dépend pas d'un défaut qui changerait)
XGB_DEFAULTS = {"n_estimators": 100, "max_depth": 6, "learning_rate": 0.3, "subsample": 1.0,
                "colsample_bytree": 1.0, "min_child_weight": 1.0, "reg_lambda": 1.0, "reg_alpha": 0.0}
XGB_FIXED = {"tree_method": "hist", "eval_metric": "aucpr"}


def pipeline(estimator):
    """Même préprocesseur que `model-v1` : médiane → RobustScaler, one-hot modèle / ligne, criticité ordinale."""
    from sklearn.pipeline import Pipeline
    return Pipeline([("prep", gold.make_preprocessor(MODEL_ONE_HOT)), ("model", estimator)])


def positive_weight(y) -> float:
    """Rapport négatifs / positifs : poids des positifs qui équilibre les deux classes (`scale_pos_weight`)."""
    y = np.asarray(y)
    return float((y == 0).sum() / max(int(y.sum()), 1))


class XGBoostModel(ClassifierMixin, BaseEstimator):
    """`XGBClassifier` dont le `scale_pos_weight` peut valoir `"auto"` : il est alors calculé **au moment du fit**,
    sur les seules données d'entraînement. Dans la validation croisée, chaque pli a donc son propre rapport, appris sur
    son entraînement (aucune information du pli évalué).

    `callbacks` : rappels XGBoost (pruning par itérations, B7-2), passés tels quels."""

    def __init__(self, params: dict | None = None, scale_pos_weight="auto", random_state: int | None = None,
                 n_jobs: int = config.N_JOBS, callbacks=None):
        self.params = params
        self.scale_pos_weight = scale_pos_weight
        self.random_state = random_state
        self.n_jobs = n_jobs
        self.callbacks = callbacks

    def fit(self, X, y, eval_set=None):
        from xgboost import XGBClassifier

        spw = positive_weight(y) if self.scale_pos_weight == "auto" else float(self.scale_pos_weight)
        self.scale_pos_weight_ = spw
        self.model_ = XGBClassifier(**{**XGB_DEFAULTS, **(self.params or {})}, **XGB_FIXED, scale_pos_weight=spw,
                                    random_state=(config.RANDOM_SEED if self.random_state is None else self.random_state),
                                    n_jobs=self.n_jobs, callbacks=self.callbacks)
        self.model_.fit(X, y, eval_set=eval_set, verbose=False)
        self.classes_ = self.model_.classes_
        return self

    def predict_proba(self, X):
        return self.model_.predict_proba(X)

    def predict(self, X):
        return self.model_.predict(X)


def make_xgboost(params: dict | None = None, scale_pos_weight="auto", callbacks=None):
    """XGBoost dans le pipeline commun. Sans argument : la **baseline** (défauts XGBoost, classes équilibrées)."""
    return pipeline(XGBoostModel(params=params, scale_pos_weight=scale_pos_weight, callbacks=callbacks))


# ---------------------------------------------------------------- recettes figées (B7-6)

# model-v2 : réglage retenu en O3 (essai 31 de l'étude o3-logistic), versionné par DVC (models/logreg_v2).
LOGISTIC_V2 = {"C": 0.014785195463659837, "l1_ratio": 0.01001126375775077, "weight": "libre",
               "w_pos": 1.8354087831446961}

# XGBoost optimisé : réglage retenu en B7-2 (essai 37 de l'étude b7-xgboost), figé pour ne pas dépendre de optuna.db.
XGB_B7 = {"n_estimators": 76, "max_depth": 4, "learning_rate": 0.22670535428356853,
          "subsample": 0.904553703994432, "colsample_bytree": 0.33044421616785544,
          "min_child_weight": 56.92226894416282, "reg_lambda": 1.6514961225806163,
          "reg_alpha": 0.019538263306935024, "scale_pos_weight": 6.860389628296484}

# Familles de modèles du script de pipeline : nom affiché, réglage figé, type d'explainer SHAP.
RECIPES = {"logreg": {"nom": "régression logistique (recette model-v2)", "params": LOGISTIC_V2, "shap": "linear"},
           "xgboost": {"nom": "XGBoost (réglage B7-2)", "params": XGB_B7, "shap": "tree"}}


def make_recipe(kind: str, params: dict | None = None):
    """Pipeline neuf d'une famille du script (`logreg` ou `xgboost`), avec son réglage figé ou `params`."""
    p = dict(RECIPES[kind]["params"] if params is None else params)
    if kind == "logreg":
        return make_logistic(**p)
    spw = p.pop("scale_pos_weight", "auto")
    return make_xgboost(p, scale_pos_weight=spw)
