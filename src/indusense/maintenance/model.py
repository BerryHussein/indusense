"""Fabriques de modèles. Toutes renvoient un `Pipeline` scikit-learn : préprocesseur du Gold (sans le one-hot
machine, M14) → estimateur. Les entrées sont donc strictement les mêmes pour tous les modèles."""

from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin

from indusense import config, gold, ml

# Réglages par défaut de XGBoost 3.4 (écrits explicitement : la baseline ne dépend pas d'un défaut qui changerait)
XGB_DEFAULTS = {"n_estimators": 100, "max_depth": 6, "learning_rate": 0.3, "subsample": 1.0,
                "colsample_bytree": 1.0, "min_child_weight": 1.0, "reg_lambda": 1.0, "reg_alpha": 0.0}
XGB_FIXED = {"tree_method": "hist", "eval_metric": "aucpr"}


def pipeline(estimator):
    """Même préprocesseur que `model-v1` : médiane → RobustScaler, one-hot modèle / ligne, criticité ordinale."""
    from sklearn.pipeline import Pipeline
    return Pipeline([("prep", gold.make_preprocessor(ml.MODEL_ONE_HOT)), ("model", estimator)])


def positive_weight(y) -> float:
    """Rapport négatifs / positifs : poids des positifs qui équilibre les deux classes (`scale_pos_weight`)."""
    y = np.asarray(y)
    return float((y == 0).sum() / max(int(y.sum()), 1))


class XGBoostModel(ClassifierMixin, BaseEstimator):
    """`XGBClassifier` dont le `scale_pos_weight` peut valoir `"auto"` : il est alors calculé **au moment du fit**,
    sur les seules données d'entraînement. Dans la validation croisée, chaque pli a donc son propre rapport, appris sur
    son entraînement (aucune information du pli évalué).

    `callbacks` : rappels XGBoost (pruning par itérations, B7-2), passés tels quels."""

    def __init__(self, params: dict | None = None, scale_pos_weight="auto", random_state: int = config.RANDOM_SEED,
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
                                    random_state=self.random_state, n_jobs=self.n_jobs, callbacks=self.callbacks)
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
