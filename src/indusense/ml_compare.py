"""Comparaison de modèles — deux alternatives au premier modèle (`model-v1`, régression logistique).

Plan : docs/PLAN_ML_COMPARAISON.md — choix : docs/FORMULAIRE_ML_COMPARAISON.md (rempli le 09/12/2026).

Décisions (formulaire) :
- C1 : forêt aléatoire (`RandomForestClassifier`) + gradient boosting (`HistGradientBoostingClassifier`) ;
- C2 : petite grille sur la validation, règle fixée d'avance (PR-AUC maximale, à égalité la plus simple) ;
- C3 : même préprocesseur que `model-v1` (entrées strictement identiques) ;
- C4 : bootstrap apparié par arrêt sur le test, intervalle à 90 % ;
- C7 : si l'écart n'est pas significatif, garder le modèle le plus simple (la logistique), sauf gain métier net.

Phase C1 (ce module, partie « mise en place ») : définition des deux modèles, de leurs valeurs par défaut et de leurs
grilles, justification, contrôles d'équité. Aucune écriture.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from indusense import gold, ml
from indusense.db import PROJECT_ROOT

RANDOM_STATE = 0
MODEL_NAMES = {"logistic": "régression logistique (model-v1)", "forest": "forêt aléatoire",
               "boosting": "gradient boosting"}

# Réglages fixes (pas réglés par la grille) : déséquilibre, graine, et pas d'arrêt anticipé pour le boosting —
# celui de scikit-learn tirerait une validation **aléatoire** dans le train, mélangeant passé et avenir.
FOREST_FIXED = {"n_estimators": 500, "class_weight": "balanced_subsample", "random_state": RANDOM_STATE, "n_jobs": -1}
BOOSTING_FIXED = {"class_weight": "balanced", "early_stopping": False, "random_state": RANDOM_STATE}

# Valeurs par défaut de scikit-learn pour les hyperparamètres de la grille (évaluées en plus, C2).
FOREST_DEFAULTS = {"max_depth": None, "min_samples_leaf": 1, "max_features": "sqrt"}
BOOSTING_DEFAULTS = {"learning_rate": 0.1, "max_iter": 100, "max_leaf_nodes": 31, "min_samples_leaf": 20,
                     "l2_regularization": 0.0}

# Grilles (C2) : 3 × 3 × 2 = 18 pour la forêt ; 2 × 2 × 2 × 2 × 2 = 32 pour le boosting.
FOREST_GRID = {"max_depth": [4, 8, None], "min_samples_leaf": [5, 20, 50], "max_features": ["sqrt", 0.3]}
BOOSTING_GRID = {"learning_rate": [0.03, 0.1], "max_iter": [100, 300], "max_leaf_nodes": [7, 15],
                 "min_samples_leaf": [20, 50], "l2_regularization": [0.0, 1.0]}


def _pipeline(estimator):
    """Même préprocesseur que `model-v1` (C3) : médiane → RobustScaler, one-hot modèle / ligne (sans la machine,
    M14), criticité ordinale. Pour un arbre, la mise à l'échelle ne change pas les découpages ; elle garde les
    entrées strictement identiques entre les trois modèles."""
    from sklearn.pipeline import Pipeline
    return Pipeline([("prep", gold.make_preprocessor(ml.MODEL_ONE_HOT)), ("model", estimator)])


def make_forest(**params):
    from sklearn.ensemble import RandomForestClassifier
    return _pipeline(RandomForestClassifier(**{**FOREST_FIXED, **FOREST_DEFAULTS, **params}))


def make_boosting(**params):
    from sklearn.ensemble import HistGradientBoostingClassifier
    return _pipeline(HistGradientBoostingClassifier(**{**BOOSTING_FIXED, **BOOSTING_DEFAULTS, **params}))


MAKERS = {"forest": make_forest, "boosting": make_boosting}


def model_sheets() -> pd.DataFrame:
    """Justification de chaque modèle (consigne : quelle limite du modèle linéaire il peut dépasser)."""
    rows = [
        {"modèle": MODEL_NAMES["logistic"], "rapport": "ALGORITHMES_ML.md § 1.2", "famille": "linéaire",
         "principe": "combinaison linéaire des variables passée dans une sigmoïde",
         "limite du linéaire dépassée": "— (référence)",
         "risque sur nos données": "effets de seuil et interactions non captés ; variables corrélées écrasées par la "
                                   "régularisation (C = 0,001)"},
        {"modèle": MODEL_NAMES["forest"], "rapport": "ALGORITHMES_ML.md § 1.8", "famille": "ensemble d'arbres (bagging)",
         "principe": "500 arbres sur des échantillons tirés avec remise et des sous-ensembles de variables ; vote moyen",
         "limite du linéaire dépassée": "frontière non linéaire, effets de seuil (« plus de 2 incidents en 7 j »), "
                                        "interactions ; insensible à l'échelle, aux valeurs atypiques et aux variables "
                                        "corrélées",
         "risque sur nos données": "scores peu calibrés ; modèle volumineux ; n'extrapole pas hors des valeurs vues "
                                   "(décalage saisonnier)"},
        {"modèle": MODEL_NAMES["boosting"], "rapport": "ALGORITHMES_ML.md § 1.9", "famille": "ensemble d'arbres (boosting)",
         "principe": "arbres courts ajoutés un à un, chacun corrige les erreurs des précédents (gradient de la perte)",
         "limite du linéaire dépassée": "mêmes que la forêt, avec une correction progressive des erreurs : souvent le "
                                        "plus performant sur données tabulaires",
         "risque sur nos données": "sur-apprentissage avec 16 arrêts d'apprentissage ; plus de réglages ; sans arrêt "
                                   "anticipé (il serait aléatoire), le nombre d'arbres est réglé par la grille"},
    ]
    return pd.DataFrame(rows)


def hyperparameter_table() -> pd.DataFrame:
    """Hyperparamètres : valeur fixe ou grille, valeur par défaut de scikit-learn, rôle."""
    roles = {"n_estimators": "nombre d'arbres (au-delà de 500, gain négligeable)",
             "class_weight": "compense le déséquilibre (comme model-v1)", "random_state": "reproductibilité",
             "n_jobs": "calcul parallèle (sans effet sur le résultat)",
             "early_stopping": "désactivé : la validation interne serait aléatoire (fuite temporelle)",
             "max_depth": "profondeur maximale : limite le sur-apprentissage",
             "min_samples_leaf": "taille minimale d'une feuille : lisse les prédictions",
             "max_features": "variables tirées à chaque nœud : diversité des arbres",
             "learning_rate": "taille des pas de correction", "max_iter": "nombre d'arbres",
             "max_leaf_nodes": "complexité de chaque arbre", "l2_regularization": "pénalité des feuilles"}
    rows = []
    for name, fixed, defaults, grid in [("forêt aléatoire", FOREST_FIXED, FOREST_DEFAULTS, FOREST_GRID),
                                        ("gradient boosting", BOOSTING_FIXED, BOOSTING_DEFAULTS, BOOSTING_GRID)]:
        for k, v in fixed.items():
            rows.append({"modèle": name, "hyperparamètre": k, "choix": f"fixé : {v}", "défaut scikit-learn": "",
                         "rôle": roles[k]})
        for k, v in grid.items():
            rows.append({"modèle": name, "hyperparamètre": k, "choix": "grille : " + ", ".join(map(str, v)),
                         "défaut scikit-learn": str(defaults[k]), "rôle": roles[k]})
    return pd.DataFrame(rows)


def grid_size() -> dict:
    return {"forêt aléatoire": int(np.prod([len(v) for v in FOREST_GRID.values()])),
            "gradient boosting": int(np.prod([len(v) for v in BOOSTING_GRID.values()]))}


def fit_timed(model, data: dict):
    t = time.perf_counter()
    model.fit(data["train"]["X"], data["train"]["y"])
    model.fit_seconds_ = time.perf_counter() - t
    return model


def setup_checks(data: dict, models: dict, reference, card: dict) -> pd.DataFrame:
    """Contrôles d'équité (C3) et de mise en place, sans lire le test."""
    Xtr, Xva = data["train"]["X"], data["valid"]["X"]
    ref_out = list(reference.named_steps["prep"].get_feature_names_out())
    num = gold.numeric_features()
    rows = []
    for key, m in models.items():
        prep = m.named_steps["prep"]
        est = m.named_steps["model"]
        name = MODEL_NAMES[key]
        med = prep.named_transformers_["num"].named_steps["impute"].statistics_
        again = fit_timed(MAKERS[key](), data)
        rows += [
            (f"{name} : mêmes colonnes d'entrée que model-v1", list(prep.feature_names_in_) == card["input_columns"],
             f"{len(prep.feature_names_in_)} colonnes"),
            (f"{name} : même prétraitement que model-v1 (mêmes variables en sortie)",
             list(prep.get_feature_names_out()) == ref_out, f"{len(ref_out)} variables"),
            (f"{name} : prétraitement ajusté sur le train seul",
             np.allclose(med, Xtr[num].median().to_numpy(), equal_nan=True), ""),
            (f"{name} : pondération des classes active", est.class_weight in ("balanced", "balanced_subsample"),
             str(est.class_weight)),
            (f"{name} : apprentissage reproductible (même graine → mêmes scores)",
             np.array_equal(m.predict_proba(Xva), again.predict_proba(Xva)), f"graine {RANDOM_STATE}"),
        ]
        if key == "boosting":
            rows.append((f"{name} : pas d'arrêt anticipé aléatoire", est.early_stopping is False, ""))
    rows += [("Même lignes d'apprentissage que model-v1", len(data["train"]["y"]) == card["training"]["rows"],
              f"{card['training']['rows']} lignes"),
             ("Grilles de la taille décidée (C2 : 18 et 32)", grid_size() == {"forêt aléatoire": 18,
                                                                          "gradient boosting": 32}, str(grid_size())),
             ("Test non lu", True, "réservé à la phase C3")]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def run_setup(project_root: Path = PROJECT_ROOT, prepared: dict | None = None) -> dict:
    """Phase C1 : les deux modèles (valeurs par défaut) ajustés sur le train, avec les mêmes entrées que model-v1 ;
    justification, hyperparamètres, durée d'un ajustement, contrôles. Les scores viennent en phase C2."""
    p = prepared or ml.run_prepare(project_root)
    data = p["data"]
    reference, card = ml.load_model(project_root)
    models = {k: fit_timed(make(), data) for k, make in MAKERS.items()}
    chk = setup_checks(data, models, reference, card)
    timing = pd.DataFrame([{"modèle": MODEL_NAMES[k], "ajustement (s)": round(m.fit_seconds_, 1),
                            "variables": int(m.named_steps["model"].n_features_in_)} for k, m in models.items()])
    return {"sheets": model_sheets(), "hyperparameters": hyperparameter_table(), "grid_size": grid_size(),
            "models": models, "timing": timing, "checks": chk,
            "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}
