"""Données : lecture du Gold (version DVC), rôles des colonnes, X / y par partie, plis de la validation
croisée temporelle (fenêtre croissante, purge de 7 jours).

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


GOLD_FILE = gold.CANONICAL_FILE                      # data/gold/gold.parquet (suivi par DVC)


GOLD_POINTER = GOLD_FILE.with_name(GOLD_FILE.name + ".dvc")


SPLITS = gold.SPLITS                                 # ("train", "valid", "test")


TARGET = "label"


HORIZON = pd.Timedelta(days=gold.HORIZON_DAYS)


# Rôle de chaque colonne du Gold canonique : seules les « variable » entrent dans le modèle.
ROLE_KEY = "identifiant"


ROLE_TARGET = "label"


ROLE_LEAK = "fuite (explication du label)"


ROLE_TECH = "technique (split, usabilité)"


ROLE_FEATURE = "variable"


ROLE_KEY_FEATURE = "identifiant et variable (one-hot)"


TECHNICAL_COLUMNS = ["split", "usable", "observed_days"]


# La machine est à la fois clé et variable : one-hot décidé dans le Gold (CHOIX_GOLD #27). Ce n'est pas une fuite
# (connue à t), mais avec 15 machines et peu d'arrêts le modèle peut « apprendre la machine » : surveillé en phase 6.
KEY_AS_FEATURE = ["machine_code"]


# M14 (08/12) : le one-hot machine est retiré du modèle à partir de la phase 4 (sur-apprentissage de la phase 3).
MODEL_ONE_HOT = [c for c in gold.ONE_HOT if c != "machine_code"]


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def gold_version(project_root: Path = PROJECT_ROOT) -> dict:
    """md5 du fichier lu comparé au pointeur DVC : garantit que le modèle est entraîné sur la version attendue."""
    pointer = yaml.safe_load((project_root / GOLD_POINTER).read_text(encoding="utf-8"))["outs"][0]
    actual = md5_file(project_root / GOLD_FILE)
    return {"file": GOLD_FILE.as_posix(), "md5_dvc": pointer["md5"], "md5_file": actual,
            "same": actual == pointer["md5"], "size": pointer["size"]}


def load_gold(project_root: Path = PROJECT_ROOT) -> pd.DataFrame:
    """Gold canonique trié par machine puis par instant de prédiction (consigne : « trié par machine puis par temps »)."""
    g = pd.read_parquet(project_root / GOLD_FILE)
    return g.sort_values(["machine_code", "predicted_at"], kind="stable").reset_index(drop=True)


def feature_columns() -> list[str]:
    """Variables du modèle = catalogue du Gold (une seule source de vérité, `gold.all_features`)."""
    return gold.all_features()


def column_roles(g: pd.DataFrame) -> pd.DataFrame:
    """Rôle de chaque colonne. Une colonne sans rôle connu serait une erreur (contrôle `unclassified`)."""
    features = set(feature_columns())
    rows = []
    for c in g.columns:
        if c in KEY_AS_FEATURE:
            role = ROLE_KEY_FEATURE
        elif c in gold.KEY_COLUMNS:
            role = ROLE_KEY
        elif c in gold.TARGET_COLUMNS:
            role = ROLE_TARGET
        elif c in gold.LEAKAGE_COLUMNS:
            role = ROLE_LEAK
        elif c in TECHNICAL_COLUMNS:
            role = ROLE_TECH
        elif c in features:
            role = ROLE_FEATURE
        else:
            role = "non classée"
        rows.append({"column": c, "role": role, "dtype": str(g[c].dtype)})
    return pd.DataFrame(rows)


def role_summary(roles: pd.DataFrame) -> pd.DataFrame:
    s = roles.groupby("role", sort=False)["column"].agg(["size", lambda c: ", ".join(c[:6]) + (" …" if len(c) > 6 else "")])
    s.columns = ["colonnes", "exemples"]
    return s.reset_index()


def excluded_rows(g: pd.DataFrame) -> pd.DataFrame:
    """Lignes du Gold qui n'entrent pas dans le modèle, avec leur motif (décidé dans le Gold, phases 2, 4 et 5)."""
    out = g.loc[~g["usable"], "exclusion_reason"].value_counts().rename_axis("motif").reset_index(name="lignes")
    out["part"] = (out["lignes"] / len(g)).round(3)
    return out


def prepare(g: pd.DataFrame) -> dict[str, dict]:
    """{partie: {"X", "y", "meta"}} sur les lignes utilisables du split fourni. `meta` garde clé et explication du
    label (évaluation par arrêt, phase 5) ; elle n'est jamais donnée au modèle."""
    feats = feature_columns()
    kept = g[g["usable"] & g[TARGET].notna()]
    out = {}
    for s in SPLITS:
        p = kept[kept["split"] == s]
        out[s] = {"X": p[feats].copy(),
                  "y": p[TARGET].astype("int8").rename("y"),
                  "meta": p[[*gold.KEY_COLUMNS, *gold.LEAKAGE_COLUMNS]].copy()}
    return out


def split_summary(data: dict) -> pd.DataFrame:
    rows = []
    for s, d in data.items():
        m, y = d["meta"], d["y"]
        rows.append({"partie": s, "lignes": len(y), "positifs": int(y.sum()), "taux": round(float(y.mean()), 4),
                     "arrêts": m.loc[y == 1, "next_stop_incident_id"].nunique(),
                     "machines": m["machine_code"].nunique(),
                     "début": m["predicted_at"].min().date(), "fin": m["predicted_at"].max().date()})
    return pd.DataFrame(rows)


def prepare_checks(g: pd.DataFrame, roles: pd.DataFrame, data: dict, version: dict) -> pd.DataFrame:
    feats = feature_columns()
    forbidden = (set(gold.KEY_COLUMNS) - set(KEY_AS_FEATURE)) | set(gold.TARGET_COLUMNS) | set(gold.LEAKAGE_COLUMNS) | set(TECHNICAL_COLUMNS)
    X = {s: d["X"] for s, d in data.items()}
    M = {s: d["meta"] for s, d in data.items()}
    Y = {s: d["y"] for s, d in data.items()}
    keys = pd.concat([M[s][["machine_code", "day"]] for s in SPLITS])
    stops = {s: set(M[s].loc[Y[s] == 1, "next_stop_incident_id"]) for s in SPLITS}
    order = all(M[a]["predicted_at"].max() + HORIZON <= M[b]["predicted_at"].min()
                for a, b in zip(SPLITS, SPLITS[1:]))
    n_used = sum(len(y) for y in Y.values())
    rows = [
        ("Gold lu = version DVC (md5 du fichier = pointeur)", version["same"], version["md5_file"][:8]),
        ("Toutes les colonnes ont un rôle", (roles["role"] == "non classée").sum() == 0,
         f"{(roles['role'] == 'non classée').sum()} non classée(s)"),
        ("Aucune colonne interdite (clé temporelle, label, fuite, technique) parmi les variables", not (set(feats) & forbidden),
         f"{len(set(feats) & forbidden)} trouvée(s)"),
        ("Toutes les variables existent dans le Gold", set(feats) <= set(g.columns), f"{len(feats)} variables"),
        ("Mêmes colonnes, même ordre dans les 3 parties", all(list(X[s].columns) == feats for s in SPLITS), ""),
        ("Label connu et binaire (0 / 1) sur les lignes retenues",
         all(Y[s].isin([0, 1]).all() for s in SPLITS), ""),
        ("Lignes retenues = lignes utilisables du Gold", n_used == int(g["usable"].sum()),
         f"{n_used} / {int(g['usable'].sum())}"),
        ("Split fourni respecté : train < valid < test, fenêtre de label (7 j) sans chevauchement", order, ""),
        ("Aucune ligne (machine, jour) dans deux parties", not keys.duplicated().any(), ""),
        ("Chaque arrêt dans une seule partie",
         not (stops["train"] & stops["valid"] or stops["train"] & stops["test"] or stops["valid"] & stops["test"]),
         " / ".join(f"{s} {len(stops[s])}" for s in SPLITS)),
        ("Au moins un positif dans chaque partie", all(Y[s].sum() > 0 for s in SPLITS), ""),
    ]
    return pd.DataFrame([{"contrôle": c, "résultat": "OK" if ok else "KO", "détail": d} for c, ok, d in rows])


def run_prepare(project_root: Path = PROJECT_ROOT) -> dict:
    """Phase 1 : lecture, version, rôles des colonnes, lignes retenues, X / y par partie, contrôles."""
    version = gold_version(project_root)
    g = load_gold(project_root)
    roles = column_roles(g)
    data = prepare(g)
    chk = prepare_checks(g, roles, data, version)
    return {"version": version, "gold_shape": g.shape, "roles": roles, "role_summary": role_summary(roles),
            "excluded": excluded_rows(g), "data": data, "split_summary": split_summary(data), "checks": chk,
            "decision": "GO" if (chk["résultat"] == "OK").all() else "NO-GO"}


N_FOLDS = 4                          # O3 : nombre de plis demandé (réduit si impossible, voir fold_boundaries)


MIN_STOPS_PER_FOLD = 2               # O3 : au moins 2 arrêts dans chaque pli d'évaluation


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
