"""Optimisation méthodique des hyperparamètres — logistique (`model-v1`) et gradient boosting.

Plan : docs/PLAN_ML_OPTIMISATION.md — choix : docs/FORMULAIRE_ML_OPTIMISATION.md (rempli le 09/12/2026).

Décisions (formulaire) :
- O1 : Optuna (TPE et élagage), plus une grille de référence de 15 valeurs de `C` pour la logistique ;
- O2 : logistique et gradient boosting ;
- O3 : validation croisée **temporelle** sur le train uniquement, 4 plis en fenêtre croissante, purge de 7 jours,
  au moins 2 arrêts par pli d'évaluation ;
- O4 : PR-AUC moyenne sur les plis (écart-type et ROC-AUC suivis) ;
- O7 : modèle final réentraîné sur tout le train, seuil F2 sur la validation, test lu une fois ;
- O8 : `model-v2` seulement si meilleur que `model-v1` en validation croisée **et** sur la validation.

Phase O1 (ce bloc) : plis de la validation croisée, contrôles, score « avant » des réglages actuels. La validation et
le test ne sont jamais lus ici.
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd

from indusense import gold, ml
from indusense import ml_compare as mc

RANDOM_STATE = 0
N_FOLDS = 4                          # O3 : nombre de plis demandé (réduit si impossible, voir fold_boundaries)
MIN_STOPS_PER_FOLD = 2               # O3 : au moins 2 arrêts dans chaque pli d'évaluation
HORIZON = pd.Timedelta(days=gold.HORIZON_DAYS)     # purge = horizon du label (7 jours)

# Réglages « avant » : ceux de model-v1 (B5, C réglé sur la validation) et du boosting retenu en C2.
BEFORE = {
    "logistic": {"C": 0.001, "class_weight": "balanced", "penalty": "L2 (l1_ratio = 0)"},
    "boosting": dict(mc.CHOSEN["boosting"]),
}
NAMES = {"logistic": "régression logistique", "boosting": "gradient boosting"}


def make_before(key: str):
    """Pipeline des réglages actuels : `model-v1` (non chargé depuis DVC : il faut le réajuster dans chaque pli) ou
    le boosting de C2."""
    if key == "logistic":
        return ml.make_model(C=BEFORE["logistic"]["C"], class_weight="balanced", with_machine=False)
    return mc.make_boosting(**BEFORE["boosting"])


# =============================================================================================
# Phase O1 — Plis temporels sur le train
# =============================================================================================

def stop_table(meta: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    """Un arrêt par ligne : ses journées positives dans le train (première, dernière, nombre)."""
    pos = meta[y.to_numpy() == 1]
    return (pos.groupby("next_stop_incident_id")
            .agg(machine=("machine_code", "first"), stop_at=("next_stop_at", "first"),
                 first_day=("predicted_at", "min"), last_day=("predicted_at", "max"), days=("predicted_at", "size"))
            .sort_values("stop_at").reset_index().rename(columns={"next_stop_incident_id": "arrêt"}))


MIN_STOPS_FIRST_BLOCK = 3            # le premier pli doit pouvoir apprendre sur quelques arrêts


def fold_boundaries(meta: pd.DataFrame, y: pd.Series, n_folds: int = N_FOLDS) -> list[pd.Timestamp] | None:
    """Bornes des plis d'évaluation (instant de prédiction, 00:00 UTC).

    Les arrêts du train sont **inégalement répartis dans le temps** (aucun entre le 10/10 et le 09/11) : des blocs de
    durée égale laisseraient un pli sans arrêt. On place donc les bornes **entre deux arrêts**.

    - **Une borne doit être autorisée** : aucun arrêt ne tombe à moins de 7 jours d'elle. C'est la règle du split
      du Gold (`gold.allowed_boundaries`). Les 7 journées positives d'un arrêt restent toutes du même côté, et
      aucune n'est purgée. Deux arrêts séparés de moins de 14 jours ne peuvent donc pas être séparés.
    - **Parmi les combinaisons possibles**, on retient celle qui répartit les arrêts le plus également entre les
      plis d'évaluation. Contraintes : au moins 2 arrêts par pli d'évaluation, au moins 3 dans le premier bloc.
      À égalité, on prend la combinaison dont le premier bloc est le plus fourni.
    - **Dans l'intervalle choisi**, la borne est la date autorisée la plus proche du milieu.

    Ce découpage n'utilise que le train : les dates des arrêts, jamais les scores d'un modèle. Renvoie `None` si
    aucune combinaison ne respecte les contraintes ; `make_folds` réduit alors le nombre de plis (repli prévu par le
    plan)."""
    from itertools import combinations

    stops = stop_table(meta, y)
    n = len(stops)
    allowed = gold.allowed_boundaries(meta["predicted_at"], meta["next_stop_at"].dropna().drop_duplicates())
    cand = {}                                         # i → bornes possibles entre l'arrêt i − 1 et l'arrêt i
    for i in range(1, n):
        a_, b_ = stops["stop_at"].iloc[i - 1], stops["stop_at"].iloc[i]
        c = allowed[(allowed > a_) & (allowed < b_)]
        if len(c):
            cand[i] = c
    target = (n - MIN_STOPS_FIRST_BLOCK) / n_folds
    best = None
    for cuts in combinations(sorted(cand), n_folds):
        sizes = np.diff([*cuts, n])
        if cuts[0] < MIN_STOPS_FIRST_BLOCK or sizes.min() < MIN_STOPS_PER_FOLD:
            continue
        key = (float(((sizes - target) ** 2).sum()), -cuts[0])
        if best is None or key < best[0]:
            best = (key, cuts)
    if best is None:
        return None
    out = []
    for i in best[1]:
        a_, b_ = stops["stop_at"].iloc[i - 1], stops["stop_at"].iloc[i]
        mid = a_ + (b_ - a_) / 2
        c = cand[i]
        out.append(c[np.argmin(np.abs((c - mid).total_seconds()))])
    return out


def possible_cuts(meta: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    """Pour chaque intervalle entre deux arrêts consécutifs : son écart et le nombre de bornes autorisées."""
    stops = stop_table(meta, y)
    allowed = gold.allowed_boundaries(meta["predicted_at"], meta["next_stop_at"].dropna().drop_duplicates())
    rows = []
    for i in range(1, len(stops)):
        a_, b_ = stops["stop_at"].iloc[i - 1], stops["stop_at"].iloc[i]
        rows.append({"entre": f"{stops['arrêt'].iloc[i - 1]} ({a_:%d/%m})", "et": f"{stops['arrêt'].iloc[i]} ({b_:%d/%m})",
                     "écart (j)": round((b_ - a_).total_seconds() / 86400, 1),
                     "bornes autorisées": int(((allowed > a_) & (allowed < b_)).sum())})
    return pd.DataFrame(rows)


def make_folds(meta: pd.DataFrame, y: pd.Series, n_folds: int = N_FOLDS) -> list[dict]:
    """Plis en fenêtre croissante. Pour le pli k, avec ses bornes b_k et b_{k+1} :
    - entraînement : t ≤ b_k − 7 j, soit tout le passé disponible ;
    - purge : b_k − 7 j < t < b_k. Ces journées ont un label qui regarde au-delà de b_k, dans la période évaluée ;
    - évaluation : b_k ≤ t < b_{k+1}, ou jusqu'à la fin du train pour le dernier pli.
    Les positions sont celles des lignes du train (`iloc`)."""
    k_ = n_folds
    bounds = fold_boundaries(meta, y, k_)
    while bounds is None and k_ > 2:
        k_ -= 1
        bounds = fold_boundaries(meta, y, k_)
    if bounds is None:
        raise ValueError("Impossible de former au moins 2 plis temporels sans couper un arrêt")
    ends = bounds[1:] + [None]
    folds = []
    for k, (b, e) in enumerate(zip(bounds, ends), start=1):
        tr = np.flatnonzero(meta["predicted_at"] <= b - HORIZON)
        purge = np.flatnonzero((meta["predicted_at"] > b - HORIZON) & (meta["predicted_at"] < b))
        ev_mask = meta["predicted_at"] >= b
        if e is not None:
            ev_mask &= meta["predicted_at"] < e
        ev = np.flatnonzero(ev_mask)
        folds.append({"fold": k, "boundary": b, "end": e, "train": tr, "purge": purge, "eval": ev})
    return folds


def fold_table(folds: list[dict], meta: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    yv = y.to_numpy()
    sid = meta["next_stop_incident_id"].fillna("").astype(str).to_numpy()

    def n_stops(idx):
        return len(pd.unique(sid[idx][yv[idx] == 1]))

    rows = []
    for f in folds:
        d = meta["predicted_at"]
        rows.append({
            "pli": f["fold"],
            "entraînement": f"{d.iloc[f['train']].min():%d/%m} → {d.iloc[f['train']].max():%d/%m}",
            "évaluation": f"{d.iloc[f['eval']].min():%d/%m} → {d.iloc[f['eval']].max():%d/%m}",
            "lignes entraînement": len(f["train"]), "arrêts entraînement": n_stops(f["train"]),
            "lignes purgées": len(f["purge"]), "positifs purgés": int(yv[f["purge"]].sum()),
            "lignes évaluation": len(f["eval"]), "arrêts évaluation": n_stops(f["eval"]),
            "taux de positifs (évaluation)": round(float(yv[f["eval"]].mean()), 4),
        })
    return pd.DataFrame(rows)


def fold_checks(folds: list[dict], meta: pd.DataFrame, y: pd.Series, data: dict) -> pd.DataFrame:
    """Contrôles OK / KO du découpage (aucune fuite, purge, arrêts par pli, train seul)."""
    yv = y.to_numpy()
    d = meta["predicted_at"]
    sid = meta["next_stop_incident_id"].fillna("").astype(str).to_numpy()
    rows = []

    def add(label, ok, detail=""):
        rows.append({"contrôle": label, "résultat": "OK" if ok else "KO", "détail": detail})

    add(f"Nombre de plis : {N_FOLDS} demandés, au moins 2", len(folds) >= 2,
        f"{len(folds)} plis" + ("" if len(folds) == N_FOLDS else
        " — réduit : aucune combinaison de 4 bornes ne respecte les règles sans couper un arrêt"))
    add("Entraînement et évaluation disjoints dans chaque pli",
        all(len(np.intersect1d(f["train"], f["eval"])) == 0 for f in folds))
    add("Entraînement entièrement avant l'évaluation, avec au moins 7 jours d'écart (purge)",
        all(d.iloc[f["train"]].max() <= d.iloc[f["eval"]].min() - HORIZON for f in folds),
        " ; ".join(f"pli {f['fold']} : {(d.iloc[f['eval']].min() - d.iloc[f['train']].max()).days} j" for f in folds))
    add("Fenêtre croissante : chaque entraînement contient le précédent",
        all(np.isin(a["train"], b["train"]).all() for a, b in zip(folds, folds[1:])))
    ev = np.concatenate([f["eval"] for f in folds])
    add("Plis d'évaluation disjoints et chronologiques", len(ev) == len(np.unique(ev))
        and all(d.iloc[a["eval"]].max() < d.iloc[b["eval"]].min() for a, b in zip(folds, folds[1:])))
    per = [len(pd.unique(sid[f["eval"]][yv[f["eval"]] == 1])) for f in folds]
    add(f"Au moins {MIN_STOPS_PER_FOLD} arrêts par pli d'évaluation", min(per) >= MIN_STOPS_PER_FOLD,
        " / ".join(map(str, per)))
    add("Aucune journée positive purgée", all(int(yv[f["purge"]].sum()) == 0 for f in folds))
    cut = 0
    for f in folds:
        for part in ("train", "eval"):
            idx = f[part]
            inside = set(sid[idx][yv[idx] == 1])
            for s in inside:
                cut += int((yv[idx][sid[idx] == s] == 1).sum() != int(((sid == s) & (yv == 1)).sum()))
    add("Aucun arrêt coupé : ses journées positives sont toutes dans la même partie", cut == 0, f"{cut} coupé(s)")
    add("Uniquement des lignes du train (validation et test jamais lus)",
        len(meta) == len(data["train"]["X"]) and ev.max() < len(data["train"]["X"]),
        f"{len(meta)} lignes du train ; validation ({len(data['valid']['X'])}) et test ({len(data['test']['X'])}) "
        "non utilisés")
    return pd.DataFrame(rows)


def preprocessing_check(folds: list[dict], data: dict) -> pd.DataFrame:
    """Le préprocesseur est réajusté dans chaque pli : la médiane d'imputation apprise est celle de la partie
    entraînement du pli, différente d'un pli à l'autre et différente de celle de tout le train."""
    X = data["train"]["X"]
    cols = gold.numeric_features()
    full = X[cols].median().to_numpy()
    rows = []
    for f in folds:
        prep = gold.make_preprocessor(ml.MODEL_ONE_HOT).fit(X.iloc[f["train"]])
        stat = prep.named_transformers_["num"].named_steps["impute"].statistics_
        expected = X.iloc[f["train"]][cols].median().to_numpy()
        rows.append({"pli": f["fold"],
                     "médianes = celles de l'entraînement du pli": bool(np.allclose(stat, expected, equal_nan=True)),
                     "différent de tout le train": not np.allclose(stat, full, equal_nan=True),
                     "variables dont la médiane change": int((~np.isclose(stat, full, equal_nan=True)).sum())})
    return pd.DataFrame(rows)


def cross_validate(make, data: dict, folds: list[dict], report=None) -> dict:
    """Ajuste `make()` sur la partie entraînement de chaque pli et le mesure sur la partie évaluation.
    `report(k, score_moyen)` est appelé après chaque pli : Optuna s'en sert pour l'élagage (phase O3)."""
    import warnings
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.metrics import average_precision_score, roc_auc_score

    X, y = data["train"]["X"], data["train"]["y"]
    rows = []
    for f in folds:
        m = make()
        t0 = time.perf_counter()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            m.fit(X.iloc[f["train"]], y.iloc[f["train"]])
        fit_s = time.perf_counter() - t0
        p = m.predict_proba(X.iloc[f["eval"]])[:, 1]
        ye = y.iloc[f["eval"]]
        p_tr = m.predict_proba(X.iloc[f["train"]])[:, 1]
        rows.append({"pli": f["fold"], "PR-AUC": average_precision_score(ye, p), "ROC-AUC": roc_auc_score(ye, p),
                     "plancher": float(ye.mean()), "PR-AUC train du pli": average_precision_score(y.iloc[f["train"]], p_tr),
                     "ajustement (s)": fit_s})
        if report is not None:
            report(f["fold"], float(np.mean([r["PR-AUC"] for r in rows])))
    t = pd.DataFrame(rows)
    t["PR-AUC / plancher"] = t["PR-AUC"] / t["plancher"]
    return {"folds": t, "mean": float(t["PR-AUC"].mean()), "std": float(t["PR-AUC"].std(ddof=1)),
            "roc_mean": float(t["ROC-AUC"].mean()), "ratio_mean": float(t["PR-AUC / plancher"].mean()),
            "fit_s": float(t["ajustement (s)"].sum())}


def before_scores(data: dict, folds: list[dict]) -> tuple[pd.DataFrame, dict]:
    """Score « avant » : les réglages actuels, mesurés avec les mêmes plis que la recherche."""
    res = {k: cross_validate(lambda k=k: make_before(k), data, folds) for k in BEFORE}
    rows = []
    for k, r in res.items():
        rows.append({"modèle": NAMES[k], "réglage": "avant (actuel)",
                     "PR-AUC moyenne (VC)": r["mean"], "écart-type": r["std"],
                     "PR-AUC / plancher (moyenne)": r["ratio_mean"], "ROC-AUC moyenne": r["roc_mean"],
                     "PR-AUC train (moyenne des plis)": float(r["folds"]["PR-AUC train du pli"].mean()),
                     "temps total (s)": r["fit_s"]})
    return pd.DataFrame(rows), res


def plot_folds(folds: list[dict], meta: pd.DataFrame, y: pd.Series):
    """Frise des plis : entraînement, purge, évaluation, et les arrêts du train."""
    import matplotlib.pyplot as plt

    d = meta["predicted_at"]
    fig, ax = plt.subplots(figsize=(11, 3.2))
    for f in folds:
        yk = len(folds) + 1 - f["fold"]
        for part, color, label in (("train", gold.BLUE, "entraînement"), ("purge", "#b2bec3", "purge 7 j"),
                                   ("eval", gold.ORANGE, "évaluation")):
            idx = f[part]
            if len(idx):
                ax.barh(yk, (d.iloc[idx].max() - d.iloc[idx].min()).days + 1, left=d.iloc[idx].min(),
                        color=color, height=0.55, label=label if f["fold"] == 1 else None)
    st = stop_table(meta, y)
    ax.scatter(st["stop_at"], [0.2] * len(st), marker="v", color="#d63031", zorder=3, label="arrêt non planifié")
    ax.set_yticks([len(folds) + 1 - f["fold"] for f in folds] + [0.2],
                  [f"pli {f['fold']}" for f in folds] + ["arrêts"])
    ax.set_title("Validation croisée temporelle sur le train (fenêtre croissante, purge de 7 jours)")
    ax.legend(loc="upper left", ncols=4, fontsize=8, frameon=False, bbox_to_anchor=(0, -0.12))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def run_folds(prepared: dict | None = None) -> dict:
    """Phase O1 : plis, contrôles, vérification du préprocesseur par pli, score « avant »."""
    p = prepared or ml.run_prepare()
    data = p["data"]
    meta, y = data["train"]["meta"], data["train"]["y"]
    folds = make_folds(meta, y)
    checks = fold_checks(folds, meta, y, data)
    prep = preprocessing_check(folds, data)
    checks = pd.concat([checks, pd.DataFrame([{
        "contrôle": "Préprocesseur réajusté dans chaque pli (médianes = celles de l'entraînement du pli)",
        "résultat": "OK" if prep["médianes = celles de l'entraînement du pli"].all()
        and prep["différent de tout le train"].all() else "KO", "détail": ""}])], ignore_index=True)
    before, res = before_scores(data, folds)
    return {"stops": stop_table(meta, y), "cuts": possible_cuts(meta, y), "folds": folds, "fold_table": fold_table(folds, meta, y),
            "preprocessing": prep, "checks": checks, "before": before, "before_detail": res,
            "decision": "GO" if (checks["résultat"] == "OK").all() else "NO-GO"}


# =============================================================================================
# Phase O2 — Méthode et espace de recherche
# =============================================================================================

def method_table() -> pd.DataFrame:
    """Grid Search, Randomized Search et Optuna : principe, avantages, limites, et adéquation à notre cas (O1)."""
    return pd.DataFrame([
        {"méthode": "Grid Search", "principe": "essaie toutes les combinaisons d'une grille fixée à l'avance",
         "avantages": "exhaustif sur la grille ; reproductible ; simple à expliquer",
         "limites": "coût exponentiel avec le nombre d'hyperparamètres (6 pour le boosting → des milliers "
                    "d'essais) ; valeurs discrètes seulement ; beaucoup d'essais sur des paramètres sans effet",
         "notre cas": "gardée comme référence pour `C` seul (15 valeurs) ; impraticable pour le boosting "
                      "(essais d'environ 45 s)"},
        {"méthode": "Randomized Search", "principe": "tire N combinaisons au hasard dans des lois "
                                                     "(uniforme, log-uniforme)",
         "avantages": "budget fixé d'avance ; plages continues ; meilleur qu'une grille quand peu "
                      "d'hyperparamètres comptent",
         "limites": "n'apprend pas des essais passés ; pas d'élagage ; résultat variable d'un tirage à l'autre",
         "notre cas": "possible, mais gaspille des essais coûteux du boosting dans des zones déjà jugées mauvaises"},
        {"méthode": "Optuna (TPE)", "principe": "modèle probabiliste des bons et des mauvais essais (TPE) : propose "
                                                "les zones prometteuses ; élague les essais mauvais en cours de route",
         "avantages": "bon réglage en moins d'essais ; espaces continus et conditionnels (poids libre seulement "
                      "si choisi) ; élagage ; importance des hyperparamètres intégrée ; lien avec MLflow",
         "limites": "dépendance en plus ; plus difficile à expliquer ; peut « sur-optimiser » un score bruité "
                    "(3 plis, 12 arrêts évalués)",
         "notre cas": "**retenue** : 3 hyperparamètres continus et conditionnels pour la logistique, 6 pour un "
                      "boosting coûteux ; élagage et importance demandés par la consigne"},
    ])


SAGA_TOL = 1e-3           # O0 : saga jusqu'à 28 s par ajustement avec la tolérance par défaut (1e-4), 3,7 s ici
SAGA_MAX_ITER = 5000

LOGISTIC_SPACE = [
    {"hyperparamètre": "C", "plage": "log-uniforme [1e-5 ; 10]",
     "rôle": "inverse de la régularisation : petit C = coefficients écrasés, grand C = modèle libre",
     "avant": "0,001"},
    {"hyperparamètre": "l1_ratio", "plage": "uniforme [0 ; 1]",
     "rôle": "0 = L2 (coefficients réduits), 1 = L1 (coefficients mis à 0 : sélection de variables), entre les "
             "deux = elastic net", "avant": "0 (L2)"},
    {"hyperparamètre": "poids des arrêts", "plage": "« balanced » (≈ 23) ou poids libre log-uniforme [1 ; 50]",
     "rôle": "importance d'une journée positive dans la perte : déplace le compromis précision / rappel",
     "avant": "balanced"},
]
LOGISTIC_FIXED = {"solver": "saga", "tol": SAGA_TOL, "max_iter": SAGA_MAX_ITER, "random_state": RANDOM_STATE}

BOOSTING_SPACE = [
    {"hyperparamètre": "learning_rate", "plage": "log-uniforme [0,01 ; 0,3]",
     "rôle": "pas de chaque arbre : petit = apprentissage lent et prudent", "avant": "0,1"},
    {"hyperparamètre": "max_iter", "plage": "entier [50 ; 500]", "rôle": "nombre d'arbres", "avant": "300"},
    {"hyperparamètre": "max_leaf_nodes", "plage": "entier [4 ; 31]",
     "rôle": "taille de chaque arbre, donc ordre des interactions", "avant": "7"},
    {"hyperparamètre": "min_samples_leaf", "plage": "entier log-uniforme [10 ; 300]",
     "rôle": "lignes minimales par feuille : grand = moins de mémorisation", "avant": "50"},
    {"hyperparamètre": "l2_regularization", "plage": "log-uniforme [1e-3 ; 10]",
     "rôle": "pénalise les valeurs extrêmes des feuilles", "avant": "1,0"},
    {"hyperparamètre": "max_features", "plage": "uniforme [0,2 ; 1,0]",
     "rôle": "part des variables tirées à chaque nœud : contre la mémorisation", "avant": "1,0 (toutes)"},
]

N_TRIALS = {"logistic": 200, "boosting": 60}           # O5
N_STARTUP = {"logistic": 20, "boosting": 10}            # essais tirés au hasard avant que TPE ne prenne la main
PRUNE_AFTER_FOLD = 2      # élagage du boosting : décidé sur les plis 1 et 2 (9 arrêts), jamais sur le seul pli 1 (2)
TIE_TOLERANCE = 0.002     # à 0,002 de PR-AUC du meilleur essai près, on retient le réglage le plus simple
C_REF_GRID = [float(c) for c in np.logspace(-6, 1, 15)]   # grille de référence (O1) : C seul (1e-6 à 10, une demi-décade), réglage de model-v1


def space_table(key: str) -> pd.DataFrame:
    return pd.DataFrame(LOGISTIC_SPACE if key == "logistic" else BOOSTING_SPACE)


def suggest(trial, key: str) -> dict:
    """Tirage des hyperparamètres d'un essai. Pour la logistique, le poids libre n'est tiré que si l'essai choisit
    « libre » (espace conditionnel)."""
    if key == "logistic":
        params = {"C": trial.suggest_float("C", 1e-5, 10.0, log=True),
                  "l1_ratio": trial.suggest_float("l1_ratio", 0.0, 1.0),
                  "weight": trial.suggest_categorical("weight", ["balanced", "libre"])}
        if params["weight"] == "libre":
            params["w_pos"] = trial.suggest_float("w_pos", 1.0, 50.0, log=True)
        return params
    return {"learning_rate": trial.suggest_float("learning_rate", 0.01, 0.3, log=True),
            "max_iter": trial.suggest_int("max_iter", 50, 500),
            "max_leaf_nodes": trial.suggest_int("max_leaf_nodes", 4, 31),
            "min_samples_leaf": trial.suggest_int("min_samples_leaf", 10, 300, log=True),
            "l2_regularization": trial.suggest_float("l2_regularization", 1e-3, 10.0, log=True),
            "max_features": trial.suggest_float("max_features", 0.2, 1.0)}


def make_logistic(C: float, l1_ratio: float, weight: str = "balanced", w_pos: float | None = None):
    """Même préprocesseur que `model-v1` ; régression logistique elastic net (`saga`)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    cw = "balanced" if weight == "balanced" else {0: 1.0, 1: float(w_pos)}
    return Pipeline([("prep", gold.make_preprocessor(ml.MODEL_ONE_HOT)),
                     ("model", LogisticRegression(C=C, l1_ratio=l1_ratio, class_weight=cw, **LOGISTIC_FIXED))])


def make_tuned(key: str, params: dict):
    if key == "logistic":
        return make_logistic(**params)
    return mc.make_boosting(**params)


def objective(key: str, data: dict, folds: list[dict], prune: bool):
    """Fonction objectif d'Optuna : PR-AUC moyenne sur les plis (O4). Les détails (écart-type, ROC-AUC, PR-AUC
    train, durée) sont gardés dans l'essai pour l'analyse et MLflow."""
    import optuna

    def f(trial):
        params = suggest(trial, key)

        def report(step, value):
            if not prune:
                return
            trial.report(value, step)
            if trial.should_prune():
                raise optuna.TrialPruned()

        r = cross_validate(lambda: make_tuned(key, params), data, folds, report=report)
        trial.set_user_attr("std", r["std"])
        trial.set_user_attr("roc_mean", r["roc_mean"])
        trial.set_user_attr("ratio_mean", r["ratio_mean"])
        trial.set_user_attr("train_pr_auc", float(r["folds"]["PR-AUC train du pli"].mean()))
        trial.set_user_attr("fit_s", r["fit_s"])
        trial.set_user_attr("folds", [round(float(x), 5) for x in r["folds"]["PR-AUC"]])
        return r["mean"]
    return f


def make_study(key: str, storage: str | None = None, name: str | None = None):
    """Étude Optuna : TPE avec graine fixe ; élagage médian pour le boosting seulement, après le pli 2."""
    import optuna

    sampler = optuna.samplers.TPESampler(seed=RANDOM_STATE, n_startup_trials=N_STARTUP[key])
    pruner = (optuna.pruners.MedianPruner(n_startup_trials=N_STARTUP[key], n_warmup_steps=PRUNE_AFTER_FOLD)
              if key == "boosting" else optuna.pruners.NopPruner())
    return optuna.create_study(direction="maximize", sampler=sampler, pruner=pruner, storage=storage,
                               study_name=name, load_if_exists=storage is not None)


def simplicity(key: str, params: dict) -> float:
    """Plus petit = plus simple. Logistique : régularisation la plus forte (petit C). Boosting : capacité totale
    (nombre d'arbres × feuilles)."""
    if key == "logistic":
        return params["C"]
    return params["max_iter"] * params["max_leaf_nodes"]


def pick_trial(study, key: str):
    """Règle fixée d'avance : meilleure PR-AUC moyenne ; parmi les essais à moins de `TIE_TOLERANCE` du meilleur, le
    plus simple."""
    import optuna
    done = [t for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE]
    best = max(t.value for t in done)
    close = [t for t in done if t.value >= best - TIE_TOLERANCE]
    return min(close, key=lambda t: simplicity(key, t.params))


def reference_grid(data: dict, folds: list[dict]) -> pd.DataFrame:
    """Grille de référence (O1) : `C` seul, avec le réglage de `model-v1` (L2, lbfgs, balanced), mêmes plis."""
    rows = []
    for C in C_REF_GRID:
        r = cross_validate(lambda C=C: ml.make_model(C=C, class_weight="balanced", with_machine=False), data, folds)
        rows.append({"C": C, "PR-AUC moyenne (VC)": r["mean"], "écart-type": r["std"],
                     "PR-AUC train (moyenne des plis)": float(r["folds"]["PR-AUC train du pli"].mean()),
                     "ROC-AUC moyenne": r["roc_mean"]})
    return pd.DataFrame(rows)


def dry_run(key: str, data: dict, folds: list[dict], n: int = 3) -> pd.DataFrame:
    """Essai à blanc : quelques essais en mémoire, pour vérifier l'objectif et mesurer la durée d'un essai."""
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    st = make_study(key)
    t0 = time.perf_counter()
    st.optimize(objective(key, data, folds, prune=key == "boosting"), n_trials=n)
    dt = time.perf_counter() - t0
    return pd.DataFrame([{"modèle": NAMES[key], "essais": n, "durée (s)": round(dt, 1),
                          "par essai (s)": round(dt / n, 1),
                          "estimation du budget complet (min)": round(dt / n * N_TRIALS[key] / 60, 1),
                          "meilleure PR-AUC (VC)": round(st.best_value, 4)}])


def space_checks(grid: pd.DataFrame, dry: pd.DataFrame, data: dict, folds: list[dict]) -> pd.DataFrame:
    rows = []

    def add(label, ok, detail=""):
        rows.append({"contrôle": label, "résultat": "OK" if ok else "KO", "détail": detail})

    import optuna
    st = optuna.create_study(sampler=optuna.samplers.RandomSampler(seed=0))
    tr = st.ask()
    p = suggest(tr, "logistic")
    add("Espace logistique : C, l1_ratio et poids tirés dans leurs plages",
        1e-5 <= p["C"] <= 10 and 0 <= p["l1_ratio"] <= 1, str({k: round(v, 4) if isinstance(v, float) else v
                                                              for k, v in p.items()}))
    m = make_logistic(C=0.001, l1_ratio=0.0)
    add("Logistique en `l1_ratio` seul (pas de `penalty`, déprécié en 1.8)",
        m.named_steps["model"].get_params()["penalty"] == "deprecated", f"solver={m.named_steps['model'].solver}")
    tb = st.ask()
    pb = suggest(tb, "boosting")
    b = mc.make_boosting(**pb).named_steps["model"]
    add("Boosting : 6 hyperparamètres réglés ; pondération et absence d'arrêt anticipé conservées",
        len(pb) == 6 and b.class_weight == "balanced" and b.early_stopping is False)
    i_ref = int(np.argmin(np.abs(np.log10(grid["C"]) - np.log10(1e-3))))
    before = cross_validate(lambda: make_before("logistic"), data, folds)["mean"]
    add("Grille de référence : C = 0,001 redonne le score « avant » de model-v1",
        abs(grid["PR-AUC moyenne (VC)"].iloc[i_ref] - before) < 1e-9,
        f"{grid['PR-AUC moyenne (VC)'].iloc[i_ref]:.4f} = {before:.4f}")
    add("Essai à blanc sans erreur pour les deux modèles", len(dry) == 2 and dry["meilleure PR-AUC (VC)"].notna().all())
    add("Budget du boosting tenable (≤ 90 min estimées, avant élagage)",
        float(dry.loc[dry["modèle"] == NAMES["boosting"], "estimation du budget complet (min)"].iloc[0]) <= 90)
    return pd.DataFrame(rows)


def run_space(prepared: dict | None = None, folds: list[dict] | None = None) -> dict:
    """Phase O2 : méthode, espaces, budgets, grille de référence sur C, essai à blanc. Validation et test non lus."""
    p = prepared or ml.run_prepare()
    data = p["data"]
    folds = folds or make_folds(data["train"]["meta"], data["train"]["y"])
    grid = reference_grid(data, folds)
    dry = pd.concat([dry_run("logistic", data, folds), dry_run("boosting", data, folds)], ignore_index=True)
    checks = space_checks(grid, dry, data, folds)
    budget = pd.DataFrame([{"modèle": NAMES[k], "essais": N_TRIALS[k], "essais au hasard au départ": N_STARTUP[k],
                            "élagage": "médian, après le pli 2" if k == "boosting" else "aucun (essais rapides)",
                            "graine": RANDOM_STATE} for k in N_TRIALS])
    return {"methods": method_table(), "spaces": {k: space_table(k) for k in N_TRIALS}, "budget": budget,
            "grid": grid, "dry_run": dry, "checks": checks,
            "decision": "GO" if (checks["résultat"] == "OK").all() else "NO-GO"}


# =============================================================================================
# Phase O3 — Optimisation (études Optuna enregistrées dans optuna.db, hors de Git)
# =============================================================================================

STORAGE_FILE = "optuna.db"                                   # ignoré par Git (O0)
STUDY_NAMES = {"logistic": "o3-logistic", "boosting": "o3-boosting"}


def storage_url(project_root=None) -> str:
    from pathlib import Path
    from indusense.db import PROJECT_ROOT
    return f"sqlite:///{(Path(project_root or PROJECT_ROOT) / STORAGE_FILE).as_posix()}"


def optimize(key: str, prepared: dict | None = None, project_root=None, progress: bool = False):
    """Lance (ou reprend) l'étude jusqu'à `N_TRIALS[key]` essais terminés ou élagués. Utilise le train seul."""
    import optuna

    optuna.logging.set_verbosity(optuna.logging.INFO if progress else optuna.logging.WARNING)
    p = prepared or ml.run_prepare()
    data = p["data"]
    folds = make_folds(data["train"]["meta"], data["train"]["y"])
    study = make_study(key, storage=storage_url(project_root), name=STUDY_NAMES[key])
    finished = [t for t in study.trials if t.state.is_finished()]
    remaining = N_TRIALS[key] - len(finished)
    if remaining > 0:
        study.optimize(objective(key, data, folds, prune=key == "boosting"), n_trials=remaining,
                       catch=(ValueError,))
    return study


def load_study(key: str, project_root=None):
    import optuna
    return optuna.load_study(study_name=STUDY_NAMES[key], storage=storage_url(project_root))


def trials_table(study) -> pd.DataFrame:
    """Un essai par ligne : état, hyperparamètres, PR-AUC moyenne, écart-type, PR-AUC train, durée."""
    import optuna
    rows = []
    for t in study.trials:
        r = {"essai": t.number, "état": {optuna.trial.TrialState.COMPLETE: "terminé",
                                          optuna.trial.TrialState.PRUNED: "élagué"}.get(t.state, t.state.name.lower()),
             "PR-AUC moyenne (VC)": t.value, "écart-type": t.user_attrs.get("std"),
             "PR-AUC train": t.user_attrs.get("train_pr_auc"), "ROC-AUC moyenne": t.user_attrs.get("roc_mean"),
             "durée (s)": (t.datetime_complete - t.datetime_start).total_seconds() if t.datetime_complete else None,
             "PR-AUC à l'élagage": (t.intermediate_values.get(max(t.intermediate_values))
                                    if t.state == optuna.trial.TrialState.PRUNED and t.intermediate_values else None)}
        r.update(t.params)
        rows.append(r)
    return pd.DataFrame(rows)


def search_summary(key: str, study, before: dict) -> dict:
    """Résumé d'une étude : nombre d'essais, durée, meilleur essai, essai retenu par la règle, comparaison « avant »."""
    tab = trials_table(study)
    picked = pick_trial(study, key)
    done = tab[tab["état"] == "terminé"]
    return {
        "table": tab, "picked": picked,
        "row": {"modèle": NAMES[key], "essais": len(tab), "terminés": len(done),
                "élagués": int((tab["état"] == "élagué").sum()),
                "durée totale (min)": round(tab["durée (s)"].sum() / 60, 1),
                "PR-AUC avant (VC)": before["mean"], "meilleure PR-AUC (VC)": float(done["PR-AUC moyenne (VC)"].max()),
                "essai retenu": picked.number, "PR-AUC retenue (VC)": picked.value,
                "écart-type retenu": picked.user_attrs["std"], "PR-AUC train retenue": picked.user_attrs["train_pr_auc"],
                "gain sur « avant »": picked.value - before["mean"]},
    }


def search_checks(summaries: dict, chosen: dict) -> pd.DataFrame:
    rows = []

    def add(label, ok, detail=""):
        rows.append({"contrôle": label, "résultat": "OK" if ok else "KO", "détail": detail})

    for k, s in summaries.items():
        r = s["row"]
        add(f"{NAMES[k]} : budget atteint ({N_TRIALS[k]} essais)", r["essais"] >= N_TRIALS[k], str(r["essais"]))
        add(f"{NAMES[k]} : essai retenu à moins de {TIE_TOLERANCE} du meilleur",
            r["meilleure PR-AUC (VC)"] - r["PR-AUC retenue (VC)"] <= TIE_TOLERANCE + 1e-12,
            f"essai {r['essai retenu']}")
        same = {a: (round(v, 10) if isinstance(v, float) else v) for a, v in s["picked"].params.items()} == \
               {a: (round(v, 10) if isinstance(v, float) else v) for a, v in chosen.get(k, {}).items()}
        add(f"{NAMES[k]} : réglage figé dans le code = réglage retenu par la règle", same)
    return pd.DataFrame(rows)


def run_search(prepared: dict | None = None, before: dict | None = None, project_root=None) -> dict:
    """Phase O3 : reprend ou relit les deux études (optuna.db), applique la règle de choix, vérifie le réglage figé.
    Si optuna.db est absent, les études sont relancées (environ 1 h) ; la graine fixe redonne les mêmes essais."""
    p = prepared or ml.run_prepare()
    data = p["data"]
    if before is None:
        folds = make_folds(data["train"]["meta"], data["train"]["y"])
        before = before_scores(data, folds)[1]
    summaries = {k: search_summary(k, optimize(k, prepared=p, project_root=project_root), before[k])
                 for k in N_TRIALS}
    checks = search_checks(summaries, CHOSEN)
    return {"summary": pd.DataFrame([s["row"] for s in summaries.values()]),
            "trials": {k: s["table"] for k, s in summaries.items()},
            "picked": {k: s["picked"] for k, s in summaries.items()},
            "studies": {k: load_study(k, project_root) for k in N_TRIALS}, "checks": checks,
            "decision": "GO" if (checks["résultat"] == "OK").all() else "NO-GO"}


def plot_history(search: dict, before: dict):
    """Historique des deux études : score de chaque essai terminé, meilleur score cumulé, niveau « avant »."""
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12, 3.6), sharey=True)
    for ax, k in zip(axes, N_TRIALS):
        t = search["trials"][k]
        done = t[t["état"] == "terminé"]
        ax.scatter(done["essai"], done["PR-AUC moyenne (VC)"], s=14, color=gold.BLUE, alpha=0.6, label="essai terminé")
        pr = t[t["état"] == "élagué"]
        if len(pr):
            ax.scatter(pr["essai"], pr["PR-AUC à l'élagage"], s=14, marker="x", color="#b2bec3",
                       label="essai élagué (moyenne des plis 1-2)")
        best = done.set_index("essai")["PR-AUC moyenne (VC)"].reindex(t["essai"]).cummax().ffill()
        ax.plot(t["essai"], best, color=gold.ORANGE, linewidth=2, label="meilleur jusqu'ici")
        ax.axhline(before[k]["mean"], color="grey", linestyle=":", linewidth=1.2, label="avant (réglage actuel)")
        pk = search["picked"][k]
        ax.scatter([pk.number], [pk.value], s=80, facecolor="none", edgecolor="#d63031", linewidth=1.5,
                   label=f"retenu (essai {pk.number})")
        ax.set_title(f"{NAMES[k]} — {len(t)} essais")
        ax.set_xlabel("essai")
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, fontsize=7, loc="lower right")
    axes[0].set_ylabel("PR-AUC moyenne (validation croisée)")
    fig.tight_layout()
    return fig


# Réglages retenus en O3 par la règle de `pick_trial` (essais 31 et 38), figés ici comme `CHOSEN` en C2 ; vérifiés
# par run_search. La logistique a un poids libre de 1,8 au lieu de « balanced » (≈ 23).
CHOSEN: dict[str, dict] = {
    "logistic": {"C": 0.014785195463659837, "l1_ratio": 0.01001126375775077, "weight": "libre",
                 "w_pos": 1.8354087831446961},
    "boosting": {"learning_rate": 0.15960090298891963, "max_iter": 278, "max_leaf_nodes": 26, "min_samples_leaf": 38,
                 "l2_regularization": 2.5878931845497632, "max_features": 0.8102805482440181},
}


if __name__ == "__main__":       # uv run python -m indusense.ml_optimize logistic|boosting
    import sys
    optimize(sys.argv[1], progress=True)
