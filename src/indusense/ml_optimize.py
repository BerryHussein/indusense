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
