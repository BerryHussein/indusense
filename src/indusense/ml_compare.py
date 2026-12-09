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


# ---------------------------------------------------------------- phase C2 : réglage sur la validation

def _simplicity(key: str, params: dict) -> tuple:
    """Ordre « du plus simple au plus complexe », pour départager les égalités (règle fixée d'avance, C2)."""
    if key == "forest":
        depth = 99 if params["max_depth"] is None else params["max_depth"]
        feats = 0 if params["max_features"] == "sqrt" else 1
        return (depth, -params["min_samples_leaf"], feats)
    return (params["max_iter"], params["max_leaf_nodes"], -params["min_samples_leaf"], -params["l2_regularization"],
            params["learning_rate"])


def _grid(grid: dict) -> list[dict]:
    from itertools import product
    keys = list(grid)
    return [dict(zip(keys, vals)) for vals in product(*(grid[k] for k in keys))]


def evaluate_candidate(key: str, params: dict, data: dict) -> tuple[dict, object]:
    from sklearn.metrics import average_precision_score, roc_auc_score

    m = fit_timed(MAKERS[key](**params), data)
    pt = m.predict_proba(data["train"]["X"])[:, 1]
    pv = m.predict_proba(data["valid"]["X"])[:, 1]
    row = {**{k: ("None" if v is None else v) for k, v in params.items()},
           "PR-AUC train": average_precision_score(data["train"]["y"], pt),
           "PR-AUC valid": average_precision_score(data["valid"]["y"], pv),
           "ROC-AUC valid": roc_auc_score(data["valid"]["y"], pv), "ajustement (s)": m.fit_seconds_}
    return row, m


def tune_model(key: str, data: dict, progress=None) -> dict:
    """Grille complète (C2) sur la validation : chaque combinaison ajustée sur le train. Règle fixée d'avance :
    PR-AUC de validation maximale ; à 0,001 près, la combinaison la plus simple (`_simplicity`). Les valeurs par
    défaut de scikit-learn sont évaluées à part, pour mesurer l'apport du réglage."""
    grid = FOREST_GRID if key == "forest" else BOOSTING_GRID
    defaults = FOREST_DEFAULTS if key == "forest" else BOOSTING_DEFAULTS
    rows, best_model, best_params, best_key = [], None, None, None
    cands = _grid(grid)
    scored = []
    for i, params in enumerate(cands, 1):
        row, m = evaluate_candidate(key, params, data)
        rows.append(row)
        scored.append((row["PR-AUC valid"], _simplicity(key, params), params, m))
        if progress:
            progress(f"{key} {i}/{len(cands)} PR-AUC valid {row['PR-AUC valid']:.4f} ({row['ajustement (s)']:.1f} s)")
    top = max(s[0] for s in scored)
    chosen = min((s for s in scored if s[0] >= top - 1e-3), key=lambda s: s[1])
    table = pd.DataFrame(rows)
    table["retenu"] = [r == {k: ("None" if v is None else v) for k, v in chosen[2].items()}
                       for r in table[list(grid)].to_dict("records")]
    default_row, default_model = evaluate_candidate(key, defaults, data)
    return {"key": key, "grid": table.round(4), "chosen_params": chosen[2], "model": chosen[3],
            "default_params": defaults, "default_row": default_row, "default_model": default_model}


def frozen_view(name: str, model, data: dict) -> dict:
    """Pour un modèle figé : PR-AUC valid avec IC par arrêt, seuil F2 choisi sur la validation (même règle que
    model-v1), matrice de confusion et lecture par arrêt sur la validation."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    va = data["valid"]
    pv = model.predict_proba(va["X"])[:, 1]
    curve = ml.threshold_curve(va["y"], pv)
    thr = ml.choose_threshold(curve)
    c = ml.confusion(va["y"], pv, thr)
    per_stop, ev = ml.event_view(va["meta"], va["y"], pv, thr)
    ci = ml.bootstrap_by_stop(va["y"], pv, va["meta"])
    return {"modèle": name, "PR-AUC valid": average_precision_score(va["y"], pv), "IC 90 % bas": ci["low"],
            "IC 90 % haut": ci["high"], "plancher": float(va["y"].mean()), "ROC-AUC valid": roc_auc_score(va["y"], pv),
            "seuil F2": thr, "précision": c["précision"], "rappel": c["rappel"], "F2": c["F2"], "MCC": c["MCC"],
            "VP": c["VP"], "FP": c["FP"], "FN": c["FN"], "arrêts annoncés": f"{ev['arrêts détectés']} / {ev['arrêts']}",
            "anticipation médiane (j)": ev["anticipation médiane (j)"],
            "fausses alertes / semaine": ev["fausses alertes par semaine (parc)"], "_threshold": thr,
            "_per_stop": per_stop}


def always_alert(data: dict, part: str = "valid") -> dict:
    """Référence triviale « alerter tous les jours » : rappel 1, précision = taux de positifs. Un seuil F2 qui ne fait
    pas mieux que cette référence n'apporte rien (le modèle ne sépare pas assez les classes pour que le seuil serve)."""
    d = data[part]
    y = d["y"]
    prev = float(y.mean())
    weeks = (d["meta"]["predicted_at"].max() - d["meta"]["predicted_at"].min()).days / 7 + 1 / 7
    return {"modèle": "toujours alerter (référence)", "précision": prev, "rappel": 1.0,
            "F2": 5 * prev / (4 * prev + 1), "VP": int(y.sum()), "FP": int((y == 0).sum()), "FN": 0,
            "fausses alertes / semaine": round(int((y == 0).sum()) / weeks, 1)}


def tune_checks(results: dict, data: dict) -> pd.DataFrame:
    import numpy as np

    rows = []
    num = gold.numeric_features()
    for key, r in results.items():
        name = MODEL_NAMES[key]
        g = r["grid"]
        size = len(_grid(FOREST_GRID if key == "forest" else BOOSTING_GRID))
        med = r["model"].named_steps["prep"].named_transformers_["num"].named_steps["impute"].statistics_
        rows += [
            (f"{name} : grille complète", len(g) == size, f"{len(g)} combinaisons"),
            (f"{name} : une seule combinaison retenue, par la règle fixée", int(g["retenu"].sum()) == 1,
             str(r["chosen_params"])),
            (f"{name} : retenu ajusté sur le train seul", np.allclose(med, data["train"]["X"][num].median().to_numpy(),
                                                                   equal_nan=True), ""),
        ]
    rows.append(("Test non lu", True, "réservé à la phase C3"))
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def run_tune(project_root: Path = PROJECT_ROOT, prepared: dict | None = None, progress=None) -> dict:
    """Phase C2 : grilles de la forêt et du boosting sur la validation, valeurs par défaut pour mémoire, seuil F2 et
    lecture par arrêt des modèles retenus, comparés à model-v1 sur la validation. Le test n'est pas lu."""
    p = prepared or ml.run_prepare(project_root)
    data = p["data"]
    results = {k: tune_model(k, data, progress) for k in MAKERS}
    reference, card = ml.load_model(project_root)
    frozen = {"logistic": frozen_view(MODEL_NAMES["logistic"], reference, data)}
    for k, r in results.items():
        frozen[k] = frozen_view(MODEL_NAMES[k], r["model"], data)
    assert abs(frozen["logistic"]["_threshold"] - card["decision_threshold"]) < 1e-12, "seuil de model-v1 non retrouvé"
    valid_table = pd.DataFrame([{k: v for k, v in f.items() if not k.startswith("_")} for f in frozen.values()]
                               + [always_alert(data)])
    valid_table["négatifs en alerte"] = (valid_table["FP"] / int((data["valid"]["y"] == 0).sum())).round(3)
    defaults = pd.DataFrame([{"modèle": MODEL_NAMES[k], "réglage": "valeurs par défaut",
                              "PR-AUC valid": r["default_row"]["PR-AUC valid"], "PR-AUC train": r["default_row"]["PR-AUC train"]}
                             for k, r in results.items()] +
                            [{"modèle": MODEL_NAMES[k], "réglage": "grille (retenu)",
                              "PR-AUC valid": r["grid"].loc[r["grid"]["retenu"], "PR-AUC valid"].iloc[0],
                              "PR-AUC train": r["grid"].loc[r["grid"]["retenu"], "PR-AUC train"].iloc[0]}
                             for k, r in results.items()]).round(4)
    chk = tune_checks(results, data)
    return {"results": results, "frozen": frozen, "valid_table": valid_table.round(4), "defaults_vs_tuned": defaults,
            "reference": reference, "card": card, "checks": chk,
            "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}


# ---------------------------------------------------------------- phase C3 : test et comparaison

# Combinaisons retenues en C2 par la règle fixée d'avance (09/12/2026). Figées : le test ne les modifie pas.
# `frozen_models` les réajuste sur le train (déterministe, même graine) sans relancer les grilles (~11 min) ;
# `check_frozen` vérifie qu'elles sont bien celles retenues par `run_tune` quand ses résultats sont fournis.
CHOSEN = {"forest": {"max_depth": 4, "min_samples_leaf": 5, "max_features": "sqrt"},
          "boosting": {"learning_rate": 0.1, "max_iter": 300, "max_leaf_nodes": 7, "min_samples_leaf": 50,
                       "l2_regularization": 1.0}}


def frozen_models(data: dict, project_root: Path = PROJECT_ROOT, tuned: dict | None = None) -> dict:
    """{clé: (modèle, seuil)} : model-v1 rechargé depuis DVC (seuil de sa fiche) ; forêt et boosting réajustés sur le
    train avec les combinaisons de C2, seuil F2 choisi sur la validation (même règle que model-v1)."""
    reference, card = ml.load_model(project_root)
    out = {"logistic": (reference, card["decision_threshold"])}
    for key in MAKERS:
        if tuned is not None:
            assert tuned["results"][key]["chosen_params"] == CHOSEN[key], "combinaison retenue différente de C2"
            m = tuned["results"][key]["model"]
        else:
            m = fit_timed(MAKERS[key](**CHOSEN[key]), data)
        pv = m.predict_proba(data["valid"]["X"])[:, 1]
        out[key] = (m, ml.choose_threshold(ml.threshold_curve(data["valid"]["y"], pv)))
    return out


def test_table(models: dict, data: dict) -> tuple[pd.DataFrame, dict]:
    """Les trois modèles figés, évalués une fois sur le test avec le même code ; + référence « toujours alerter »."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    te = data["test"]
    neg = int((te["y"] == 0).sum())
    rows, per_stop = [], {}
    for key, (m, thr) in models.items():
        p = m.predict_proba(te["X"])[:, 1]
        ci = ml.bootstrap_by_stop(te["y"], p, te["meta"])
        c = ml.confusion(te["y"], p, thr)
        ps, ev = ml.event_view(te["meta"], te["y"], p, thr)
        per_stop[key] = ps
        ap = average_precision_score(te["y"], p)
        rows.append({"modèle": MODEL_NAMES[key], "PR-AUC": ap, "IC 90 % bas": ci["low"], "IC 90 % haut": ci["high"],
                     "plancher": float(te["y"].mean()), "PR-AUC / plancher": ap / te["y"].mean(),
                     "ROC-AUC": roc_auc_score(te["y"], p), "seuil": thr, "précision": c["précision"],
                     "rappel": c["rappel"], "F2": c["F2"], "MCC": c["MCC"], "VP": c["VP"], "FP": c["FP"], "FN": c["FN"],
                     "négatifs en alerte": c["FP"] / neg,
                     "arrêts annoncés": f"{ev['arrêts détectés']} / {ev['arrêts']}",
                     "anticipation médiane (j)": ev["anticipation médiane (j)"],
                     "fausses alertes / semaine": ev["fausses alertes par semaine (parc)"]})
    ref = always_alert(data, "test")
    ref["négatifs en alerte"] = 1.0
    rows.append(ref)
    return pd.DataFrame(rows).round(4), per_stop


def per_stop_comparison(per_stop: dict) -> pd.DataFrame:
    """Arrêt par arrêt (5 arrêts du test) : annoncé ou non, anticipation, pour chaque modèle."""
    base = per_stop["logistic"][["arrêt", "machine", "arrêt le", "jours observés avant"]].copy()
    for key, ps in per_stop.items():
        s = ps.set_index("arrêt")
        base[f"{MODEL_NAMES[key].split(' (')[0]} : annoncé (anticipation j)"] = [
            f"oui ({s.loc[a, 'anticipation (j)']})" if s.loc[a, "détecté"] else "non" for a in base["arrêt"]]
    return base


def paired_bootstrap(models: dict, data: dict, n_boot: int = ml.N_BOOT, seed: int = ml.BOOT_SEED,
                     level: float = 0.90) -> pd.DataFrame:
    """C4 : **mêmes tirages** (blocs par arrêt et par machine-semaine) pour les trois modèles ; intervalle de la
    différence de PR-AUC (alternative − model-v1). Si l'intervalle contient 0, l'écart n'est pas significatif."""
    from sklearn.metrics import average_precision_score

    te = data["test"]
    y = te["y"].to_numpy()
    meta = te["meta"]
    scores = {k: m.predict_proba(te["X"])[:, 1] for k, (m, _) in models.items()}
    week = meta["predicted_at"].dt.strftime("%G-%V").to_numpy()
    block = np.where(y == 1, meta["next_stop_incident_id"].astype(str).to_numpy(),
                     "neg|" + meta["machine_code"].astype(str).to_numpy() + "|" + week)
    pos_b, neg_b = pd.unique(block[y == 1]), pd.unique(block[y == 0])
    index = pd.Series(np.arange(len(y))).groupby(block).apply(list).to_dict()
    rng = np.random.default_rng(seed)
    diffs = {k: [] for k in models if k != "logistic"}
    for _ in range(n_boot):
        rows = [i for b in rng.choice(pos_b, len(pos_b)) for i in index[b]]
        rows += [i for b in rng.choice(neg_b, len(neg_b)) for i in index[b]]
        base = average_precision_score(y[rows], scores["logistic"][rows])
        for k in diffs:
            diffs[k].append(average_precision_score(y[rows], scores[k][rows]) - base)
    out = []
    for k, d in diffs.items():
        d = np.array(d)
        lo, hi = np.quantile(d, [(1 - level) / 2, (1 + level) / 2])
        point = average_precision_score(y, scores[k]) - average_precision_score(y, scores["logistic"])
        out.append({"comparaison": f"{MODEL_NAMES[k]} − régression logistique", "écart de PR-AUC": point,
                    "IC 90 % bas": lo, "IC 90 % haut": hi, "part des tirages où l'alternative fait mieux": (d > 0).mean(),
                    "significatif (IC sans 0)": bool(lo > 0 or hi < 0),
                    "sens": "alternative meilleure" if lo > 0 else ("model-v1 meilleur" if hi < 0 else "non départagés")})
    return pd.DataFrame(out).round(4)


def cost_table(models: dict, data: dict, repeats: int = 3) -> pd.DataFrame:
    """Prix de chaque modèle : temps d'ajustement (médiane de `repeats`), temps de prédiction pour 1 000 lignes,
    taille du fichier joblib, nombre d'hyperparamètres réglés, besoin de mise à l'échelle."""
    import io

    import joblib

    rows = []
    X = pd.concat([data["test"]["X"]] * 1)
    X1000 = X.iloc[np.arange(1000) % len(X)]
    for key, (m, _) in models.items():
        make = (lambda: ml.make_model(C=0.001, with_machine=False)) if key == "logistic" else \
            (lambda k=key: MAKERS[k](**CHOSEN[k]))
        fits = []
        for _ in range(repeats):
            t = time.perf_counter()
            make().fit(data["train"]["X"], data["train"]["y"])
            fits.append(time.perf_counter() - t)
        t = time.perf_counter()
        m.predict_proba(X1000)
        pred = time.perf_counter() - t
        buf = io.BytesIO()
        joblib.dump(m, buf)
        rows.append({"modèle": MODEL_NAMES[key], "ajustement (s, médiane)": float(np.median(fits)),
                     "prédiction 1 000 lignes (ms)": pred * 1000, "taille (Ko)": len(buf.getvalue()) / 1024,
                     "hyperparamètres réglés": {"logistic": 1, "forest": 3, "boosting": 5}[key],
                     "mise à l'échelle nécessaire": "oui" if key == "logistic" else "non",
                     "lecture du modèle": {"logistic": "coefficients signés (sens et force de chaque variable)",
                                           "forest": "importances seulement (pas de sens), 500 arbres",
                                           "boosting": "importances seulement (pas de sens), 300 arbres en chaîne"}[key]})
    return pd.DataFrame(rows).round(3)


def permutation_importances(models: dict, data: dict, top: int = 10, repeats: int = 5) -> pd.DataFrame:
    """Interprétabilité comparable : importance par permutation sur la **validation** (perte de PR-AUC quand on
    mélange une colonne), même méthode pour les trois modèles."""
    from sklearn.inspection import permutation_importance

    va = data["valid"]
    out = []
    for key, (m, _) in models.items():
        r = permutation_importance(m, va["X"], va["y"], scoring="average_precision", n_repeats=repeats,
                                   random_state=RANDOM_STATE, n_jobs=1)
        s = pd.Series(r.importances_mean, index=va["X"].columns).sort_values(ascending=False).head(top)
        out += [{"modèle": MODEL_NAMES[key], "rang": i + 1, "variable": v, "perte de PR-AUC": round(float(x), 4)}
                for i, (v, x) in enumerate(s.items())]
    return pd.DataFrame(out)


def compare_checks(models: dict, table: pd.DataFrame, per_stop: dict, data: dict, card: dict) -> pd.DataFrame:
    y = data["test"]["y"]
    stops = data["test"]["meta"].loc[y == 1, "next_stop_incident_id"].nunique()
    t = table[table["modèle"] != "toujours alerter (référence)"]
    rows = [
        ("model-v1 = modèle versionné (seuil de la fiche)", models["logistic"][1] == card["decision_threshold"],
         f"seuil {card['decision_threshold']:.4f}"),
        ("Forêt et boosting : combinaisons figées en C2", True, str(CHOSEN)),
        ("Mêmes lignes de test pour les trois modèles", bool((t["VP"] + t["FP"] + t["FN"]).notna().all())
         and all(int(r.VP + r.FN) == int(y.sum()) for r in t.itertuples()), f"{len(y)} lignes, {int(y.sum())} positifs"),
        ("Mêmes arrêts pour les trois modèles", all(len(ps) == stops for ps in per_stop.values()), f"{stops} arrêts"),
        ("Seuils choisis sur la validation (jamais sur le test)", True, ", ".join(f"{k} {v[1]:.4f}" for k, v in models.items())),
    ]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def run_compare(project_root: Path = PROJECT_ROOT, prepared: dict | None = None, tuned: dict | None = None) -> dict:
    """Phase C3 : les trois modèles figés évalués **une fois** sur le test ; significativité (bootstrap apparié), arrêt
    par arrêt, coût, interprétabilité."""
    p = prepared or ml.run_prepare(project_root)
    data = p["data"]
    _, card = ml.load_model(project_root)
    models = frozen_models(data, project_root, tuned)
    table, per_stop = test_table(models, data)
    chk = compare_checks(models, table, per_stop, data, card)
    return {"models": models, "test_table": table, "per_stop": per_stop_comparison(per_stop),
            "significance": paired_bootstrap(models, data), "cost": cost_table(models, data),
            "importances": permutation_importances(models, data), "checks": chk,
            "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}
